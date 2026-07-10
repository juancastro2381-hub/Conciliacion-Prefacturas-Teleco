"""
CreateComparisonUseCase — Caso de uso: Crear nueva comparación.
Fase 1: Solo crea el registro en BD con estado BORRADOR.
"""
import logging
from datetime import datetime, timezone

from src.application.dtos.comparison_dto import ComparisonDTO, CreateComparisonDTO
from src.domain.entities.comparison import Comparison
from src.domain.entities.comparison_log import ComparisonLog
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.repositories.comparison_repository import ComparisonRepository

logger = logging.getLogger(__name__)


class CreateComparisonUseCase:
    """
    Caso de uso: Crear una nueva comparación.
    Estado inicial siempre: BORRADOR.
    Registra evento COMPARISON_CREATED en comparison_logs.
    """

    def __init__(self, repository: ComparisonRepository) -> None:
        self.repository = repository

    async def execute(self, dto: CreateComparisonDTO) -> ComparisonDTO:
        logger.info(
            f"CreateComparisonUseCase | provider={dto.provider} "
            f"| period={dto.month_previous} → {dto.month_current}"
        )

        entity = Comparison(
            name=dto.name,
            provider=dto.provider,
            month_previous=dto.month_previous,
            month_current=dto.month_current,
            status=ComparisonStatusEnum.BORRADOR,
            version=1,
            is_deleted=False,
        )

        created = await self.repository.create(entity)

        logger.info(f"CreateComparisonUseCase | Comparison created | id={created.id}")

        return ComparisonDTO(
            id=created.id,
            name=created.name,
            provider=created.provider,
            month_previous=created.month_previous,
            month_current=created.month_current,
            status=created.status,
            version=created.version,
            is_deleted=created.is_deleted,
            deleted_at=created.deleted_at,
            completed_at=created.completed_at,
            execution_time_seconds=created.execution_time_seconds,
            created_at=created.created_at,
            updated_at=created.updated_at,
        )
