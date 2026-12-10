"""
CalculateComparisonUseCase — Invocación del motor de conciliación y persistencia de resultados.
Incluye trazabilidad completa del flujo de datos desde los archivos hasta el motor.
"""
import copy
import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID


from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.services.excel_parser import parse_prefactura_summary, parse_prefactura_detail, parse_backup_jd, normalize_name
from src.domain.services.novedades_classifier import classify_provider, classify_novedad, classify_novedades
from src.domain.services.calculation_engine import (
    calculate_conciliation_for_provider,
    get_defined_services_for_provider,
    map_infrastructure_type,
)
from src.domain.services.infrastructure_identity import InfrastructureIdentityResolver
from src.domain.services.reconciliation_knowledge import (
    HumanReviewFlag,
    _coerce_date,
    evaluate_unmapped_backup_record,
)
from src.domain.services.calculation_snapshot import build_calculation_snapshot, compute_input_files_digest
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonLifecyclePolicy,
    comparison_execution_locks,
    lock_and_load_active_comparison,
    normalize_lifecycle_status,
    rollback_if_in_transaction,
)
from src.infrastructure.config.settings import settings
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.audit_encoding import prepare_audit_message
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.repositories.comparison_revalidation_repository_impl import ComparisonRevalidationRepositoryImpl
from src.application.dtos.comparison_dto import ComparisonDTO

logger = logging.getLogger(__name__)


def _build_trace_report(
    provider: ProviderEnum,
    prev_summary: list[dict],
    curr_summary: list[dict],
    prev_details: list[dict],
    curr_details: list[dict],
    backup_records: list[dict],
    results_dict: dict
) -> dict:
    """
    Genera un reporte de trazabilidad con métricas del flujo de datos
    desde los archivos de entrada hasta el motor de conciliación.
    """
    resolver = InfrastructureIdentityResolver(
        provider=provider,
        prefactura_prev_services=prev_summary,
        prefactura_curr_services=curr_summary,
        defined_services=get_defined_services_for_provider(provider),
    )

    # Resumen de los servicios detectados en cada archivo (claves ancladas al resumen vía KB-R-009)
    prev_summary_infras = [resolver.resolve(s["infraestructura"]).display_key for s in prev_summary]
    curr_summary_infras = [resolver.resolve(s["infraestructura"]).display_key for s in curr_summary]
    
    # Clasificar registros del backup por proveedor
    backup_for_provider = []
    for r in backup_records:
        prov = classify_provider(r["descripcion_servicio"], r["nombre_operador"])
        if prov == provider:
            backup_for_provider.append(r)

    detail_keys = {
        (d.get("marquilla", ""), resolver.resolve(d.get("descripcion_servicio", "")).canonical_key)
        for d in (prev_details + curr_details)
        if classify_provider(d.get("descripcion_servicio", ""), d.get("nombre_operador", "")) == provider
    }
    
    # Clasificar novedades del backup para el proveedor considerando movimientos duales
    novedades_breakdown = {"MES_COMPLETO": 0, "ACTIVACION": 0, "CANCELACION": 0, "OTRO": 0}
    novedades_by_infra: dict[str, dict] = {}
    identity_resolutions: list[dict] = []
    seen_resolution_pairs: set[tuple[str, str]] = set()
    unmapped_backup_trace: list[dict] = []
    unmapped_review_flags: list[dict] = []
    seen_unmapped_flag_keys: set[tuple[str, str, str]] = set()
    
    for r in backup_for_provider:
        tipos = classify_novedades(r)
        res_inf = resolver.resolve(r["descripcion_servicio"])
        infra_key = res_inf.display_key

        res_pair = (res_inf.raw_description, infra_key)
        if res_pair not in seen_resolution_pairs:
            seen_resolution_pairs.add(res_pair)
            identity_resolutions.append(res_inf.to_dict())

        # W-04: Mismo predicado único autoritativo que CalculationEngine (is_phantom_zero_tariff)
        if resolver.is_phantom_zero_tariff(res_inf):
            raw_serv = _coerce_date(r.get("fecha_inicio_servicio"))
            raw_fact = _coerce_date(r.get("fecha_inicio_facturacion"))
            in_details = (r.get("marquilla", ""), res_inf.canonical_key) in detail_keys

            if raw_serv is not None and raw_fact is not None and raw_fact < raw_serv:
                flag = HumanReviewFlag(
                    flag_code="UNMAPPED_CONTRADICTORY_DATES",
                    marquilla=r.get("marquilla", ""),
                    infraestructura=res_inf.canonical_key,
                    rule_id="KB-R-011",
                    rule_version="1.0.0",
                    review_reason=(
                        f"Registro no mapeado con tarifa $0.00 ('{r['descripcion_servicio']}') presenta fechas "
                        f"contradictorias: facturación ({raw_fact}) precede a servicio ({raw_serv})."
                    ),
                    source_evidence={
                        "raw_descripcion_servicio": r.get("descripcion_servicio"),
                        "canonical_infra": res_inf.canonical_key,
                        "fecha_inicio_servicio": str(raw_serv),
                        "fecha_inicio_facturacion": str(raw_fact),
                        "source_row_num": r.get("row_num"),
                    },
                )
            else:
                flag = evaluate_unmapped_backup_record(
                    marquilla=r.get("marquilla", ""),
                    raw_desc=r["descripcion_servicio"],
                    canonical_key=res_inf.canonical_key,
                    novedades_list=tipos,
                    in_prefactura_details=in_details,
                    valor_total_servicio=float(r.get("valor_total_servicio") or 0.0),
                )

            if flag is not None:
                flag_dict = flag.to_dict()
                dedup_k = (flag_dict["flag_code"], flag_dict["marquilla"], flag_dict["infraestructura"])
                if dedup_k not in seen_unmapped_flag_keys:
                    seen_unmapped_flag_keys.add(dedup_k)
                    unmapped_review_flags.append(flag_dict)
            else:
                flag_dict = None

            unmapped_backup_trace.append({
                "marquilla": r.get("marquilla", ""),
                "raw_descripcion_servicio": r["descripcion_servicio"],
                "canonical_key": res_inf.canonical_key,
                "mapping_method": res_inf.mapping_method,
                "novedades": tipos,
                "row_num": r.get("row_num"),
                "decision": "ESCALATED_FOR_REVIEW" if flag_dict else "RETAINED_IN_TRACE_NON_BILLED_CATALOG",
                "reason": (
                    flag_dict["review_reason"]
                    if flag_dict
                    else "Catálogo histórico no facturado (sin novedad activa ni presencia en Detalle); excluido de categorías financieras."
                ),
                "requires_human_review": flag_dict is not None,
                "review_flag": flag_dict,
            })
            continue

        if infra_key not in novedades_by_infra:
            novedades_by_infra[infra_key] = {"MES_COMPLETO": 0, "ACTIVACION": 0, "CANCELACION": 0, "OTRO": 0, "marquillas": []}
        
        for tipo in tipos:
            novedades_breakdown[tipo] = novedades_breakdown.get(tipo, 0) + 1
            novedades_by_infra[infra_key][tipo] = novedades_by_infra[infra_key].get(tipo, 0) + 1

        marquilla = r.get("marquilla", "")
        if marquilla:
            novedades_by_infra[infra_key]["marquillas"].append(marquilla)
    
    # Contar líneas en hojas DETALLE
    prev_marquillas = {d["marquilla"] for d in prev_details if d.get("marquilla")}
    curr_marquillas = {d["marquilla"] for d in curr_details if d.get("marquilla")}
    
    # Consolidar evidencia de movimientos de Fase 4
    engine_infras = set(results_dict.keys())
    total_eval_all = sum(v.get("movements_evidence", {}).get("total_evaluated", 0) for v in results_dict.values())
    total_contrib_all = sum(v.get("movements_evidence", {}).get("total_contributing", 0) for v in results_dict.values())
    all_movement_records = [
        rec for v in results_dict.values()
        for rec in v.get("movements_evidence", {}).get("records", [])
    ]

    trace = {
        "prefactura_prev": {
            "total_servicios_resumen": len(prev_summary),
            "infraestructuras": prev_summary_infras,
            "total_lineas_detalle": len(prev_details),
            "marquillas_unicas": len(prev_marquillas),
        },
        "prefactura_curr": {
            "total_servicios_resumen": len(curr_summary),
            "infraestructuras": curr_summary_infras,
            "total_lineas_detalle": len(curr_details),
            "marquillas_unicas": len(curr_marquillas),
        },
        "backup_jd": {
            "total_filas": len(backup_records),
            "filas_para_proveedor": len(backup_for_provider),
            "novedades_clasificadas": novedades_breakdown,
            "novedades_por_infraestructura": novedades_by_infra,
            "identity_resolutions": identity_resolutions,
            "unmapped_backup_records": unmapped_backup_trace,
            "unmapped_review_flags": unmapped_review_flags,
            "has_unmapped_review_flags": len(unmapped_review_flags) > 0,
        },
        "motor_conciliacion": {
            "infraestructuras_evaluadas": sorted(engine_infras),
            "total_infraestructuras": len(engine_infras),
            "resultados_por_infraestructura": {
                k: {
                    "status": v.get("status"),
                    "resultado_final": v.get("resultado_final"),
                    "diferencia": v.get("diferencia"),
                    "activaciones_mes_anterior": len(v.get("marzo", {}).get("activaciones", [])),
                    "cancelaciones_mes_anterior": len(v.get("marzo", {}).get("cancelaciones", [])),
                    "activaciones_mes_actual": len(v.get("abril", {}).get("activaciones", [])),
                    "cancelaciones_mes_actual": len(v.get("abril", {}).get("cancelaciones", [])),
                    "movimientos_contribuyentes": v.get("movements_evidence", {}).get("total_contributing", 0)
                }
                for k, v in results_dict.items()
            }
        },
        "evidencia_movimientos_fase4": {
            "source": "BACKUP_JD_CURRENT",
            "total_movimientos_evaluados": total_eval_all,
            "total_movimientos_contribuyentes": total_contrib_all,
            "movimientos_por_infraestructura": {
                k: v.get("movements_evidence", {})
                for k, v in results_dict.items()
            },
            "todos_los_movimientos": all_movement_records
        },
        "validacion_flujo": {
            "servicios_prev_reconocidos": len(prev_summary_infras),
            "servicios_curr_reconocidos": len(curr_summary_infras),
            "lineas_backup_proveedor": len(backup_for_provider),
            "novedades_que_llegan_al_motor": novedades_breakdown.get("ACTIVACION", 0) + novedades_breakdown.get("CANCELACION", 0),
            "total_movimientos_contribuyentes_fase4": total_contrib_all,
            "infraestructuras_en_motor": len(engine_infras),
        }
    }
    return trace


@dataclass(frozen=True)
class OriginalComparisonState:
    """Snapshot inmutable del estado persistido antes de ejecutar un cálculo permitido."""

    comparison_id: str
    original_lifecycle_status: str
    original_financial_status: str
    original_results: Optional[dict[str, Any]]
    original_snapshot: Optional[dict[str, Any]]
    original_engine_version: Optional[str]
    original_configuration_fingerprint: Optional[str]
    original_completed_at: Optional[datetime]
    original_execution_time_seconds: Optional[int]
    had_prior_results: bool


def extract_persisted_financial_status(results: Optional[dict[str, Any]]) -> tuple[str, bool]:
    """
    Deriva el estado financiero consolidado ('PASS', 'FAIL' o 'NOT_CALCULATED')
    estrictamente a partir de resultados ya persistidos antes del cálculo.
    Nunca utiliza resultados recién calculados.
    """
    if not results or not isinstance(results, dict):
        return ("NOT_CALCULATED", False)

    service_statuses: list[str] = []
    for key, val in results.items():
        if str(key).startswith("_"):
            continue
        if isinstance(val, dict) and val.get("status") is not None:
            service_statuses.append(str(val.get("status")).strip().upper())

    if not service_statuses:
        return ("NOT_CALCULATED", False)
    if any(st == "FAIL" for st in service_statuses):
        return ("FAIL", True)
    return ("PASS", True)


def capture_original_comparison_state(comp: ComparisonModel) -> OriginalComparisonState:
    """Captura de forma inmutable el estado persistido de la comparación antes del cálculo."""
    orig_lifecycle = normalize_lifecycle_status(comp.status)
    orig_results = copy.deepcopy(comp.results) if isinstance(comp.results, dict) else None
    orig_fin, had_prior = extract_persisted_financial_status(orig_results)

    raw_snap = orig_results.get("_snapshot") if isinstance(orig_results, dict) else None
    orig_snap = copy.deepcopy(raw_snap) if isinstance(raw_snap, dict) else None

    return OriginalComparisonState(
        comparison_id=str(comp.id),
        original_lifecycle_status=orig_lifecycle,
        original_financial_status=orig_fin,
        original_results=orig_results,
        original_snapshot=orig_snap,
        original_engine_version=orig_snap.get("engine_version") if orig_snap else None,
        original_configuration_fingerprint=orig_snap.get("configuration_fingerprint") if orig_snap else None,
        original_completed_at=comp.completed_at,
        original_execution_time_seconds=comp.execution_time_seconds,
        had_prior_results=had_prior,
    )


def _extract_service_amount(service_payload: dict[str, Any]) -> float:
    """Extrae el monto numérico neto de un servicio desde el payload persistido o recalculado."""
    val = service_payload.get("resultado_final")
    if val is None:
        val = service_payload.get("delta_motor")
    try:
        return float(val) if val is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _compute_differences_versus_original(
    original_state: OriginalComparisonState,
    new_results: dict[str, Any],
    new_financial_status: str,
) -> tuple[bool, bool, dict[str, Any], str]:
    """
    Compara el resultado recalculado contra el estado original capturado previamente.
    Retorna: (has_financial_status_change, has_financial_difference, differences_payload, primary_root_cause).
    """
    if not original_state.had_prior_results:
        payload: dict[str, Any] = {
            "initial_calculation": True,
            "original_comparison_id": original_state.comparison_id,
            "original_lifecycle_status": original_state.original_lifecycle_status,
            "original_financial_status": original_state.original_financial_status,
            "recalculated_financial_status": new_financial_status,
            "original_engine_version": None,
            "original_configuration_fingerprint": None,
            "has_financial_status_change": False,
            "has_financial_difference": False,
            "services_with_differences": {},
        }
        return (False, False, payload, "NO_DIFFERENCE")

    has_status_change = original_state.original_financial_status != new_financial_status
    orig_map = original_state.original_results or {}
    all_keys = sorted(
        {k for k in orig_map.keys() if not str(k).startswith("_") and isinstance(orig_map.get(k), dict)}
        | {k for k in new_results.keys() if not str(k).startswith("_") and isinstance(new_results.get(k), dict)}
    )

    service_diffs: dict[str, Any] = {}
    has_financial_diff = False

    for k in all_keys:
        v_orig = orig_map.get(k)
        v_new = new_results.get(k)
        if not v_orig and v_new:
            has_financial_diff = True
            service_diffs[k] = {
                "action": "SERVICE_ADDED",
                "recalculated_amount": _extract_service_amount(v_new),
                "recalculated_status": v_new.get("status"),
            }
        elif v_orig and not v_new:
            has_financial_diff = True
            service_diffs[k] = {
                "action": "SERVICE_REMOVED",
                "original_amount": _extract_service_amount(v_orig),
                "original_status": v_orig.get("status"),
            }
        elif v_orig and v_new:
            amt_orig = _extract_service_amount(v_orig)
            amt_new = _extract_service_amount(v_new)
            diff_amount = round(amt_new - amt_orig, 2)
            st_orig = str(v_orig.get("status") or "").strip().upper()
            st_new = str(v_new.get("status") or "").strip().upper()
            if abs(diff_amount) > 0.009 or st_orig != st_new:
                if abs(diff_amount) > 0.009:
                    has_financial_diff = True
                service_diffs[k] = {
                    "original_amount": amt_orig,
                    "recalculated_amount": amt_new,
                    "delta_diff_cop": diff_amount,
                    "original_status": st_orig,
                    "recalculated_status": st_new,
                }

    if has_status_change:
        primary_root_cause = "RECALCULATION_STATUS_CHANGE"
    elif has_financial_diff:
        primary_root_cause = "RECALCULATION_FINANCIAL_DIFFERENCE"
    else:
        primary_root_cause = "NO_DIFFERENCE"

    payload = {
        "initial_calculation": False,
        "original_comparison_id": original_state.comparison_id,
        "original_lifecycle_status": original_state.original_lifecycle_status,
        "original_financial_status": original_state.original_financial_status,
        "recalculated_financial_status": new_financial_status,
        "original_engine_version": original_state.original_engine_version,
        "original_configuration_fingerprint": original_state.original_configuration_fingerprint,
        "has_financial_status_change": has_status_change,
        "has_financial_difference": has_financial_diff,
        "services_with_differences": service_diffs,
    }
    return (has_status_change, has_financial_diff, payload, primary_root_cause)


class CalculateComparisonUseCase:
    """Caso de uso para correr de forma transaccional la conciliación extremo a extremo."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, comparison_id: UUID) -> ComparisonDTO:
        logger.info(f"CalculateComparisonUseCase | starting calculation for comparison_id={comparison_id}")
        start_time = datetime.now(timezone.utc)
        with comparison_execution_locks.acquire(comparison_id, operation="recalculation"):
            return await self._execute_locked(comparison_id, start_time)

    async def _execute_locked(self, comparison_id: UUID, start_time: datetime) -> ComparisonDTO:
        # 1. Bloquear fila y recuperar comparación persistida activa
        comp = await lock_and_load_active_comparison(
            self.session, comparison_id, operation="recalculation"
        )
        if not comp:
            await rollback_if_in_transaction(self.session)
            raise ValueError(f"Comparación {comparison_id} no encontrada o fue eliminada.")

        # 2. Validar elegibilidad del ciclo de vida mediante política autoritativa
        try:
            ComparisonLifecyclePolicy.assert_can_calculate(comparison_id, comp.status)

            # Validar archivos requeridos antes de iniciar cualquier procesamiento o mutación
            files_res = await self.session.execute(
                select(UploadedFileModel).where(UploadedFileModel.comparison_id == comparison_id)
            )
            files = files_res.scalars().all()

            file_map = {f.file_type: f.file_path for f in files}
            required_types = ["PREFACTURA_PREV", "PREFACTURA_CURR", "BACKUP_JD"]
            missing = [t for t in required_types if t not in file_map]
            if missing:
                raise ValueError(f"Faltan archivos requeridos para iniciar la conciliación: {', '.join(missing)}")
        except Exception:
            await rollback_if_in_transaction(self.session)
            raise

        # 3. Capturar estado original inmutable antes de ejecutar cálculo o modificar la comparación
        original_state = capture_original_comparison_state(comp)

        try:
            # 4. Parsear archivos usando el motor de excel (con resolución robusta de rutas)
            def _resolve_file_path(p: str) -> str:
                if not p or os.path.exists(p):
                    return p
                candidates = [
                    os.path.join("backend", p),
                    os.path.join("..", p),
                    os.path.abspath(p),
                    os.path.abspath(os.path.join("backend", p))
                ]
                for cand in candidates:
                    if os.path.exists(cand):
                        return cand
                return p

            prev_path = _resolve_file_path(file_map["PREFACTURA_PREV"])
            curr_path = _resolve_file_path(file_map["PREFACTURA_CURR"])
            backup_path = _resolve_file_path(file_map["BACKUP_JD"])

            logger.info(f"CalculateComparisonUseCase | Parsing Excel sheets (prev={prev_path}, curr={curr_path}, backup={backup_path})...")
            prev_summary = parse_prefactura_summary(prev_path)
            curr_summary = parse_prefactura_summary(curr_path)
            prev_details = parse_prefactura_detail(prev_path)
            curr_details = parse_prefactura_detail(curr_path)
            backup_records = parse_backup_jd(backup_path)

            # --- TRAZABILIDAD: Log del modelo interno construido ---
            logger.info(
                f"CalculateComparisonUseCase | TRACE >> Prefactura PREV: "
                f"{len(prev_summary)} servicios en resumen, {len(prev_details)} líneas en detalle"
            )
            for s in prev_summary:
                logger.info(f"  [PREV-RESUMEN] Infra={normalize_name(s['infraestructura'])} | Qty={s['cantidad']} | Contra={s['contraprestacion']} | Total55={s['total_55']}")
            
            logger.info(
                f"CalculateComparisonUseCase | TRACE >> Prefactura CURR: "
                f"{len(curr_summary)} servicios en resumen, {len(curr_details)} líneas en detalle"
            )
            for s in curr_summary:
                logger.info(f"  [CURR-RESUMEN] Infra={normalize_name(s['infraestructura'])} | Qty={s['cantidad']} | Contra={s['contraprestacion']} | Total55={s['total_55']}")
            
            logger.info(f"CalculateComparisonUseCase | TRACE >> Backup JD: {len(backup_records)} filas totales leídas")

            provider_enum = ProviderEnum(comp.provider)
            backup_para_proveedor = [
                r for r in backup_records
                if classify_provider(r["descripcion_servicio"], r["nombre_operador"]) == provider_enum
            ]
            logger.info(f"CalculateComparisonUseCase | TRACE >> Backup para proveedor {provider_enum.value}: {len(backup_para_proveedor)} registros")
            
            for r in backup_para_proveedor:
                tipo = classify_novedad(r)
                logger.info(
                    f"  [BACKUP] Marquilla={r.get('marquilla','')} | Serv={r['descripcion_servicio']} | "
                    f"Novedad='{r['novedad']}' | Dias={r['dias_facturacion']} | Tipo={tipo}"
                )

            # Normalizar fechas para evitar bugs con SQLite
            month_current_date = comp.month_current
            if isinstance(month_current_date, str):
                month_current_date = datetime.strptime(month_current_date[:10], "%Y-%m-%d").date()

            # Consultar tasa de ajuste anual configurada si es cruce de años (Enero) para cualquier año futuro
            allowed_rate = 0.0
            if month_current_date.month == 1:
                from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel
                stmt = select(AnnualTariffConfigModel).where(
                    AnnualTariffConfigModel.provider == provider_enum.value,
                    AnnualTariffConfigModel.year == month_current_date.year
                )
                res_config = await self.session.execute(stmt)
                tariff_config = res_config.scalar_one_or_none()

                if not tariff_config:
                    # Fallback al año más reciente disponible para este proveedor
                    stmt_fallback = select(AnnualTariffConfigModel).where(
                        AnnualTariffConfigModel.provider == provider_enum.value
                    ).order_by(AnnualTariffConfigModel.year.desc())
                    res_fallback = await self.session.execute(stmt_fallback)
                    tariff_config = res_fallback.scalars().first()

                if tariff_config:
                    allowed_rate = tariff_config.annual_adjustment_rate
                    logger.info(f"CalculateComparisonUseCase | Cruce de año {month_current_date.year} detectado: usando allowed_rate={allowed_rate} desde AnnualTariffConfig")
                else:
                    # Tasa predeterminada del contrato (5.1%) para cualquier año futuro no parametrizado expresamente
                    allowed_rate = 0.051
                    logger.info(f"CalculateComparisonUseCase | Cruce de año {month_current_date.year} detectado: usando tasa por defecto 5.1% (0.051)")

            # 5. Ejecutar motor matemático de conciliación primario (100% puro y autocontenido)
            logger.info("CalculateComparisonUseCase | Running primary calculation engine...")
            results_dict = calculate_conciliation_for_provider(
                provider=provider_enum,
                prefactura_prev_services=prev_summary,
                prefactura_curr_services=curr_summary,
                prefactura_prev_details=prev_details,
                prefactura_curr_details=curr_details,
                backup_records=backup_records,
                month_current=month_current_date,
                allowed_rate=allowed_rate
            )

            logger.info(f"CalculateComparisonUseCase | TRACE >> Motor evaluó {len(results_dict)} infraestructuras: {list(results_dict.keys())}")

            for infra, res in results_dict.items():
                logger.info(
                    f"  [MOTOR] {infra} | Status={res['status']} | "
                    f"Resultado={res['resultado_final']} | Diferencia={res['diferencia']} | "
                    f"Acts_Mar={len(res['marzo']['activaciones'])} | Canc_Mar={len(res['marzo']['cancelaciones'])} | "
                    f"Acts_Abr={len(res['abril']['activaciones'])} | Canc_Abr={len(res['abril']['cancelaciones'])}"
                )

            # --- Generar reporte de trazabilidad y agregarlo a los resultados ---
            trace_report = _build_trace_report(
                provider=provider_enum,
                prev_summary=prev_summary,
                curr_summary=curr_summary,
                prev_details=prev_details,
                curr_details=curr_details,
                backup_records=backup_records,
                results_dict=results_dict
            )

            # --- Generar Snapshot de Cálculo Forense Inmutable (Fase 5) ---
            files_dict_list = [
                {
                    "id": f.id,
                    "file_name": f.file_name,
                    "file_type": f.file_type,
                    "file_path": f.file_path,
                    "file_size": f.file_size,
                    "storage_type": f.storage_type,
                    "checksum": f.checksum
                }
                for f in files
            ]
            prev_period_str = comp.month_previous.strftime("%Y-%m") if hasattr(comp.month_previous, "strftime") else str(comp.month_previous)[:7]
            curr_period_str = month_current_date.strftime("%Y-%m") if hasattr(month_current_date, "strftime") else str(month_current_date)[:7]
            
            calc_snapshot = build_calculation_snapshot(
                comparison_id=str(comp.id),
                provider=provider_enum.value,
                previous_period=prev_period_str,
                current_period=curr_period_str,
                annual_ipc_rate=allowed_rate,
                annual_ipc_config_id=str(tariff_config.id) if (month_current_date.month == 1 and tariff_config) else None,
                files=files_dict_list,
                decimal_tolerance_base=settings.DECIMAL_TOLERANCE_COP,
                rounding_scale=0.00
            )

            # 5. Validar el nuevo resultado producido por el motor
            if not isinstance(results_dict, dict):
                raise ValueError("El motor de cálculo retornó una estructura de resultados inválida.")

            service_entries = [
                (k, v) for k, v in results_dict.items()
                if not str(k).startswith("_")
            ]
            for svc_key, svc_val in service_entries:
                if not isinstance(svc_val, dict) or svc_val.get("status") not in {"PASS", "FAIL"}:
                    raise ValueError(
                        f"El servicio '{svc_key}' retornó un estado financiero inválido: {svc_val!r}"
                    )

            new_financial_status = "FAIL" if any(
                svc_val.get("status") == "FAIL" for _, svc_val in service_entries
            ) else "PASS"

            (
                has_status_change,
                has_financial_diff,
                differences_payload,
                primary_root_cause,
            ) = _compute_differences_versus_original(
                original_state=original_state,
                new_results=results_dict,
                new_financial_status=new_financial_status,
            )

            # 6. Persistir resultado permitido de forma atómica con snapshot inmutable
            comp.results = {
                **results_dict,
                "_trace": trace_report,
                "_snapshot": calc_snapshot.to_dict()
            }
            comp.completed_at = datetime.now(timezone.utc)
            comp.execution_time_seconds = int((datetime.now(timezone.utc) - start_time).total_seconds())
            comp.status = ComparisonStatusEnum.COMPLETADA

            # 7. Registrar evidencia de auditoría y línea base append-only usando el estado original capturado
            input_digest = compute_input_files_digest(calc_snapshot.files_snapshot)
            build_id = getattr(settings, "ENGINE_BUILD_ID", "") or os.environ.get("ENGINE_BUILD_ID") or "AUTHORITATIVE_HEAD"

            existing_reval_res = await self.session.execute(
                select(ComparisonRevalidationModel).where(
                    ComparisonRevalidationModel.comparison_id == comp.id,
                    ComparisonRevalidationModel.configuration_fingerprint == calc_snapshot.configuration_fingerprint,
                    ComparisonRevalidationModel.input_files_digest == input_digest,
                )
            )
            existing_reval = existing_reval_res.scalars().first()

            if not existing_reval:
                max_seq_res = await self.session.execute(
                    select(func.max(ComparisonRevalidationModel.revalidation_number)).where(
                        ComparisonRevalidationModel.comparison_id == comp.id
                    )
                )
                max_seq = max_seq_res.scalar() or 0
                next_revalidation_number = int(max_seq) + 1

                if original_state.had_prior_results:
                    reason_text = (
                        f"Recalculation of eligible comparison #{next_revalidation_number}; "
                        f"original_fin={original_state.original_financial_status}, new_fin={new_financial_status}."
                    )[:255]
                else:
                    reason_text = f"Baseline revalidation record #{next_revalidation_number} for newly calculated comparison."

                baseline_reval = ComparisonRevalidationModel(
                    id=uuid.uuid4(),
                    comparison_id=comp.id,
                    revalidation_number=next_revalidation_number,
                    revalidated_at=datetime.now(timezone.utc),
                    engine_version=calc_snapshot.engine_version,
                    engine_build_id=build_id,
                    rules_version=calc_snapshot.rules_version,
                    parser_version=calc_snapshot.parser_version,
                    commercial_calendar_version=calc_snapshot.commercial_calendar_version,
                    movement_contract_version=calc_snapshot.movement_contract_version,
                    tolerance_model_version=calc_snapshot.tolerance_model_version,
                    tolerance_base_cop=calc_snapshot.decimal_tolerance_base,
                    annual_ipc_rate=allowed_rate,
                    annual_ipc_config_id=uuid.UUID(calc_snapshot.annual_ipc_config_id) if calc_snapshot.annual_ipc_config_id else None,
                    configuration_fingerprint=calc_snapshot.configuration_fingerprint,
                    input_files_digest=input_digest,
                    files_snapshot=calc_snapshot.files_snapshot,
                    original_lifecycle_status=original_state.original_lifecycle_status,
                    recalculated_lifecycle_status=ComparisonStatusEnum.COMPLETADA.value,
                    original_financial_status=original_state.original_financial_status,
                    recalculated_financial_status=new_financial_status,
                    has_financial_status_change=has_status_change,
                    has_financial_difference=has_financial_diff,
                    recalculated_results=results_dict,
                    differences_versus_original=differences_payload,
                    primary_root_cause=primary_root_cause,
                    secondary_root_causes=[],
                    revalidation_reason=reason_text,
                    provenance="CALCULATE_COMPARISON_PIPELINE",
                )
                reval_repo = ComparisonRevalidationRepositoryImpl(self.session)
                await reval_repo.create(baseline_reval)

            # Registrar log de éxito con resumen de trazabilidad y fingerprint
            trace_summary = trace_report["validacion_flujo"]
            audit_message = await prepare_audit_message(
                self.session,
                (
                    f"Conciliación calculada exitosamente. "
                    f"Fingerprint: {calc_snapshot.configuration_fingerprint[:12]}... | "
                    f"Engine: v{calc_snapshot.engine_version} | Rules: v{calc_snapshot.rules_version} | "
                    f"Prev: {trace_summary['servicios_prev_reconocidos']} servicios, "
                    f"Curr: {trace_summary['servicios_curr_reconocidos']} servicios, "
                    f"Backup ({provider_enum.value}): {trace_summary['lineas_backup_proveedor']} registros, "
                    f"Novedades al motor: {trace_summary['novedades_que_llegan_al_motor']}, "
                    f"Infraestructuras evaluadas: {trace_summary['infraestructuras_en_motor']}."
                ),
            )
            audit_log = ComparisonLogModel(
                id=uuid.uuid4(),
                comparison_id=comparison_id,
                event_type=LogEventTypeEnum.COMPARISON_EXECUTED,
                severity=LogSeverityEnum.INFO,
                message=audit_message,
            )
            self.session.add(audit_log)
            await self.session.commit()

            logger.info(f"CalculateComparisonUseCase | Finished successfully in {comp.execution_time_seconds}s (Fingerprint: {calc_snapshot.configuration_fingerprint})")

        except Exception as err:
            logger.error(f"CalculateComparisonUseCase | Failed during conciliation (rolling back transaction): {err}")
            await self.session.rollback()
            raise


        await self.session.refresh(comp)
        return ComparisonDTO(
            id=comp.id,
            name=comp.name,
            provider=comp.provider,
            month_previous=comp.month_previous,
            month_current=comp.month_current,
            status=comp.status,
            version=comp.version,
            is_deleted=comp.is_deleted,
            deleted_at=comp.deleted_at,
            completed_at=comp.completed_at,
            execution_time_seconds=comp.execution_time_seconds,
            created_at=comp.created_at,
            updated_at=comp.updated_at,
            results=comp.results
        )
