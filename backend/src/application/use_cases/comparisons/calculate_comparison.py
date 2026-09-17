"""
CalculateComparisonUseCase — Invocación del motor de conciliación y persistencia de resultados.
Incluye trazabilidad completa del flujo de datos desde los archivos hasta el motor.
"""
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from uuid import UUID


from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.services.excel_parser import parse_prefactura_summary, parse_prefactura_detail, parse_backup_jd, normalize_name
from src.domain.services.novedades_classifier import classify_provider, classify_novedad, classify_novedades
from src.domain.services.calculation_engine import calculate_conciliation_for_provider, map_infrastructure_type
from src.domain.services.calculation_snapshot import build_calculation_snapshot, compute_input_files_digest
from src.infrastructure.config.settings import settings
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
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
    # Resumen de los servicios detectados en cada archivo
    prev_summary_infras = [normalize_name(s["infraestructura"]) for s in prev_summary]
    curr_summary_infras = [normalize_name(s["infraestructura"]) for s in curr_summary]
    
    # Clasificar registros del backup por proveedor
    backup_for_provider = []
    for r in backup_records:
        prov = classify_provider(r["descripcion_servicio"], r["nombre_operador"])
        if prov == provider:
            backup_for_provider.append(r)
    
    # Clasificar novedades del backup para el proveedor considerando movimientos duales
    novedades_breakdown = {"MES_COMPLETO": 0, "ACTIVACION": 0, "CANCELACION": 0, "OTRO": 0}
    novedades_by_infra: dict[str, dict] = {}
    
    for r in backup_for_provider:
        tipos = classify_novedades(r)
        infra_key = normalize_name(map_infrastructure_type(provider, r["descripcion_servicio"]))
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


class CalculateComparisonUseCase:
    """Caso de uso para correr de forma transaccional la conciliación extremo a extremo."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, comparison_id: UUID) -> ComparisonDTO:
        logger.info(f"CalculateComparisonUseCase | starting calculation for comparison_id={comparison_id}")
        start_time = datetime.now(timezone.utc)

        # 1. Recuperar comparación
        comp_res = await self.session.execute(
            select(ComparisonModel).where(
                ComparisonModel.id == comparison_id,
                ComparisonModel.is_deleted.is_(False)
            )
        )
        comp = comp_res.scalar_one_or_none()
        if not comp:
            raise ValueError(f"Comparación {comparison_id} no encontrada o fue eliminada.")

        # 2. Cargar los archivos asociados
        files_res = await self.session.execute(
            select(UploadedFileModel).where(UploadedFileModel.comparison_id == comparison_id)
        )
        files = files_res.scalars().all()

        file_map = {f.file_type: f.file_path for f in files}
        required_types = ["PREFACTURA_PREV", "PREFACTURA_CURR", "BACKUP_JD"]
        missing = [t for t in required_types if t not in file_map]
        if missing:
            raise ValueError(f"Faltan archivos requeridos para iniciar la conciliación: {', '.join(missing)}")

        # 3. Colocar en estado PROCESANDO
        comp.status = ComparisonStatusEnum.PROCESANDO
        await self.session.flush()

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

            # 6. Actualizar métricas y resultados de la comparación con snapshot inmutable
            comp.results = {
                **results_dict,
                "_trace": trace_report,
                "_snapshot": calc_snapshot.to_dict()
            }
            comp.completed_at = datetime.now(timezone.utc)
            comp.execution_time_seconds = int((datetime.now(timezone.utc) - start_time).total_seconds())
            comp.status = ComparisonStatusEnum.COMPLETADA

            # 6b. Persistir Revalidación Baseline #1 en transacción atómica (Fase 8B)
            overall_fin = "PASS"
            for k, v in results_dict.items():
                if not k.startswith("_") and isinstance(v, dict) and v.get("status") == "FAIL":
                    overall_fin = "FAIL"
                    break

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
                    original_lifecycle_status=comp.status,
                    recalculated_lifecycle_status="COMPLETADA",
                    original_financial_status=overall_fin,
                    recalculated_financial_status=overall_fin,
                    has_financial_status_change=False,
                    has_financial_difference=False,
                    recalculated_results=results_dict,
                    differences_versus_original={},
                    primary_root_cause="NO_DIFFERENCE",
                    secondary_root_causes=[],
                    revalidation_reason=f"Baseline revalidation record #{next_revalidation_number} for newly calculated comparison.",
                    provenance="CALCULATE_COMPARISON_PIPELINE",
                )
                self.session.add(baseline_reval)

            # 7. Registrar log de éxito con resumen de trazabilidad y fingerprint
            trace_summary = trace_report["validacion_flujo"]
            audit_log = ComparisonLogModel(
                id=uuid.uuid4(),
                comparison_id=comparison_id,
                event_type=LogEventTypeEnum.COMPARISON_EXECUTED,
                severity=LogSeverityEnum.INFO,
                message=(
                    f"Conciliación calculada exitosamente. "
                    f"Fingerprint: {calc_snapshot.configuration_fingerprint[:12]}... | "
                    f"Engine: v{calc_snapshot.engine_version} | Rules: v{calc_snapshot.rules_version} | "
                    f"Prev: {trace_summary['servicios_prev_reconocidos']} servicios, "
                    f"Curr: {trace_summary['servicios_curr_reconocidos']} servicios, "
                    f"Backup ({provider_enum.value}): {trace_summary['lineas_backup_proveedor']} registros, "
                    f"Novedades al motor: {trace_summary['novedades_que_llegan_al_motor']}, "
                    f"Infraestructuras evaluadas: {trace_summary['infraestructuras_en_motor']}."
                )
            )
            self.session.add(audit_log)
            await self.session.commit()

            logger.info(f"CalculateComparisonUseCase | Finished successfully in {comp.execution_time_seconds}s (Fingerprint: {calc_snapshot.configuration_fingerprint})")

        except Exception as err:
            logger.error(f"CalculateComparisonUseCase | Failed during conciliation: {err}")
            comp.status = ComparisonStatusEnum.ERROR
            
            # Registrar log de error
            audit_log = ComparisonLogModel(
                id=uuid.uuid4(),
                comparison_id=comparison_id,
                event_type=LogEventTypeEnum.ERROR,
                severity=LogSeverityEnum.ERROR,
                message=f"Error crítico en el motor de cálculo: {str(err)}"
            )
            self.session.add(audit_log)
            await self.session.commit()
            raise err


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
