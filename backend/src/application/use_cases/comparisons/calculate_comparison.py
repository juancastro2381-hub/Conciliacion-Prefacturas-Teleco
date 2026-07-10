"""
CalculateComparisonUseCase — Invocación del motor de conciliación y persistencia de resultados.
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
from src.domain.services.excel_parser import parse_prefactura_summary, parse_prefactura_detail, parse_backup_jd
from src.domain.services.calculation_engine import calculate_conciliation_for_provider
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.application.dtos.comparison_dto import ComparisonDTO

logger = logging.getLogger(__name__)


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

            # Normalizar fechas para evitar bugs con SQLite
            month_current_date = comp.month_current
            if isinstance(month_current_date, str):
                month_current_date = datetime.strptime(month_current_date[:10], "%Y-%m-%d").date()

            provider_enum = ProviderEnum(comp.provider)

            # 5. Ejecutar motor matemático de conciliación
            logger.info("CalculateComparisonUseCase | Running calculation engine...")
            results_dict = calculate_conciliation_for_provider(
                provider=provider_enum,
                prefactura_prev_services=prev_summary,
                prefactura_curr_services=curr_summary,
                prefactura_prev_details=prev_details,
                prefactura_curr_details=curr_details,
                backup_records=backup_records,
                month_current=month_current_date
            )

            # 6. Actualizar métricas y resultados de la comparación
            comp.results = results_dict
            comp.completed_at = datetime.now(timezone.utc)
            comp.execution_time_seconds = int((datetime.now(timezone.utc) - start_time).total_seconds())
            comp.status = ComparisonStatusEnum.COMPLETADA

            # 7. Registrar log de éxito
            audit_log = ComparisonLogModel(
                comparison_id=comparison_id,
                event_type=LogEventTypeEnum.COMPARISON_EXECUTED,
                severity=LogSeverityEnum.INFO,
                message="Conciliación calculada exitosamente por el motor matemático."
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
