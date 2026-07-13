"""
CalculateComparisonUseCase — Invocación del motor de conciliación y persistencia de resultados.
Incluye trazabilidad completa del flujo de datos desde los archivos hasta el motor.
"""
import logging
import time
from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.services.excel_parser import parse_prefactura_summary, parse_prefactura_detail, parse_backup_jd, normalize_name
from src.domain.services.novedades_classifier import classify_provider, classify_novedad
from src.domain.services.calculation_engine import calculate_conciliation_for_provider, map_infrastructure_type
from src.infrastructure.database.models.comparison_model import ComparisonModel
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
    
    # Clasificar novedades del backup para el proveedor
    novedades_breakdown = {"MES_COMPLETO": 0, "ACTIVACION": 0, "CANCELACION": 0, "OTRO": 0}
    novedades_by_infra: dict[str, dict] = {}
    
    for r in backup_for_provider:
        tipo = classify_novedad(r)
        novedades_breakdown[tipo] = novedades_breakdown.get(tipo, 0) + 1
        infra_key = normalize_name(map_infrastructure_type(provider, r["descripcion_servicio"]))
        if infra_key not in novedades_by_infra:
            novedades_by_infra[infra_key] = {"MES_COMPLETO": 0, "ACTIVACION": 0, "CANCELACION": 0, "OTRO": 0, "marquillas": []}
        novedades_by_infra[infra_key][tipo] += 1
        marquilla = r.get("marquilla", "")
        if marquilla:
            novedades_by_infra[infra_key]["marquillas"].append(marquilla)
    
    # Contar líneas en hojas DETALLE
    prev_marquillas = {d["marquilla"] for d in prev_details if d.get("marquilla")}
    curr_marquillas = {d["marquilla"] for d in curr_details if d.get("marquilla")}
    
    # Verificar qué infraestructuras del catálogo llegaron al motor vs. las detectadas
    engine_infras = set(results_dict.keys())
    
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
                }
                for k, v in results_dict.items()
            }
        },
        "validacion_flujo": {
            "servicios_prev_reconocidos": len(prev_summary_infras),
            "servicios_curr_reconocidos": len(curr_summary_infras),
            "lineas_backup_proveedor": len(backup_for_provider),
            "novedades_que_llegan_al_motor": novedades_breakdown.get("ACTIVACION", 0) + novedades_breakdown.get("CANCELACION", 0),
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
            # 4. Parsear archivos usando el motor de excel
            prev_path = file_map["PREFACTURA_PREV"]
            curr_path = file_map["PREFACTURA_CURR"]
            backup_path = file_map["BACKUP_JD"]

            logger.info("CalculateComparisonUseCase | Parsing Excel sheets...")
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

            # Consultar tasa de ajuste anual configurada si es cruce de años (Enero)
            allowed_rate = 0.0
            if month_current_date.month == 1:
                from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel
                stmt = select(AnnualTariffConfigModel).where(
                    AnnualTariffConfigModel.provider == provider_enum.value,
                    AnnualTariffConfigModel.year == month_current_date.year
                )
                res_config = await self.session.execute(stmt)
                tariff_config = res_config.scalar_one_or_none()
                if tariff_config:
                    allowed_rate = tariff_config.annual_adjustment_rate
                    logger.info(f"CalculateComparisonUseCase | Cruce de año detectado: usando allowed_rate={allowed_rate} desde AnnualTariffConfig")

            # 5. Ejecutar motor matemático de conciliación
            logger.info("CalculateComparisonUseCase | Running calculation engine...")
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

            # 6. Actualizar métricas y resultados de la comparación
            comp.results = {**results_dict, "_trace": trace_report}
            comp.completed_at = datetime.now(timezone.utc)
            comp.execution_time_seconds = int((datetime.now(timezone.utc) - start_time).total_seconds())
            comp.status = ComparisonStatusEnum.COMPLETADA

            # 7. Registrar log de éxito con resumen de trazabilidad
            trace_summary = trace_report["validacion_flujo"]
            audit_log = ComparisonLogModel(
                comparison_id=comparison_id,
                event_type=LogEventTypeEnum.COMPARISON_EXECUTED,
                severity=LogSeverityEnum.INFO,
                message=(
                    f"Conciliación calculada exitosamente. "
                    f"Prev: {trace_summary['servicios_prev_reconocidos']} servicios, "
                    f"Curr: {trace_summary['servicios_curr_reconocidos']} servicios, "
                    f"Backup ({provider_enum.value}): {trace_summary['lineas_backup_proveedor']} registros, "
                    f"Novedades al motor: {trace_summary['novedades_que_llegan_al_motor']}, "
                    f"Infraestructuras evaluadas: {trace_summary['infraestructuras_en_motor']}."
                )
            )
            self.session.add(audit_log)
            await self.session.commit()

            logger.info(f"CalculateComparisonUseCase | Finished successfully in {comp.execution_time_seconds}s")

        except Exception as err:
            logger.error(f"CalculateComparisonUseCase | Failed during conciliation: {err}")
            comp.status = ComparisonStatusEnum.ERROR
            
            # Registrar log de error
            audit_log = ComparisonLogModel(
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
