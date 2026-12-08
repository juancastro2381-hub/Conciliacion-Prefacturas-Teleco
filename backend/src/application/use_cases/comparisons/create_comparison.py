"""
CreateComparisonUseCase — Caso de uso: Crear nueva comparación.
Fase 1: Solo crea el registro en BD con estado BORRADOR.
"""
import logging

from src.application.dtos.comparison_dto import ComparisonDTO, CreateComparisonDTO
from src.domain.entities.comparison import Comparison
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.repositories.comparison_repository import ComparisonRepository
from src.domain.services.period_governance import (
    DuplicateActiveComparisonError,
    validate_comparison_period,
)

logger = logging.getLogger(__name__)


class CreateComparisonUseCase:
    """
    Caso de uso: Crear una nueva comparación.
    Estado inicial siempre: BORRADOR.
    Valida gobernanza de período, unicidad activa (proveedor + período)
    y registra evento COMPARISON_CREATED en comparison_logs.
    """

    def __init__(self, repository: ComparisonRepository) -> None:
        self.repository = repository

    async def execute(self, dto: CreateComparisonDTO) -> ComparisonDTO:
        logger.info(
            f"CreateComparisonUseCase | provider={dto.provider} "
            f"| period={dto.month_previous} → {dto.month_current}"
        )

        validate_comparison_period(dto.month_previous, dto.month_current)

        existing = await self.repository.find_active_by_provider_and_period(
            dto.provider,
            dto.month_previous,
            dto.month_current,
        )
        if existing is not None:
            raise DuplicateActiveComparisonError(
                existing_comparison_id=str(existing.id),
                provider=dto.provider.value,
                month_previous=dto.month_previous,
                month_current=dto.month_current,
                existing_status=existing.status.value,
                existing_name=existing.name,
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

        log_message = (
            f"Comparación creada en estado BORRADOR: '{dto.name}' | "
            f"Proveedor={dto.provider.value} | "
            f"Período={dto.month_previous.isoformat()} → {dto.month_current.isoformat()}"
        )
        created = await self.repository.create_with_audit_log(entity, log_message)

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
