"""
ComparisonRepositoryImpl — Implementación concreta SQLAlchemy del repositorio.
Todas las queries activas filtran is_deleted = FALSE.
El método delete() es siempre un soft delete.
"""
import logging
import uuid
from datetime import date, datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from src.domain.entities.comparison import Comparison
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.enums.log_event_type_enum import LogEventTypeEnum
from src.domain.enums.log_severity_enum import LogSeverityEnum
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.repositories.comparison_repository import ComparisonRepository
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonLifecyclePolicy,
    comparison_execution_locks,
    lock_and_load_active_comparison,
    rollback_if_in_transaction,
)
from src.infrastructure.database.audit_encoding import prepare_audit_message
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.database.models.comparison_model import ComparisonModel

logger = logging.getLogger(__name__)


class ComparisonRepositoryImpl(ComparisonRepository):
    """Implementación SQLAlchemy 2.x del ComparisonRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------ #
    #  Operaciones CRUD                                                     #
    # ------------------------------------------------------------------ #

    async def create(self, entity: Comparison) -> Comparison:
        model = self._to_model(entity)
        self.session.add(model)
        await self.session.commit()
        await self.session.refresh(model)
        logger.debug(f"ComparisonRepo | created id={model.id}")
        return self._to_entity(model)

    async def find_active_by_provider_and_period(
        self,
        provider: ProviderEnum,
        month_previous: date,
        month_current: date,
    ) -> Comparison | None:
        """Busca una comparación activa (is_deleted = FALSE) para el mismo proveedor y período."""
        result = await self.session.execute(
            select(ComparisonModel)
            .where(
                ComparisonModel.provider == provider.value,
                ComparisonModel.month_previous == month_previous,
                ComparisonModel.month_current == month_current,
                ComparisonModel.is_deleted.is_(False),
            )
            .order_by(ComparisonModel.created_at.desc())
            .limit(1)
        )
        model = result.scalars().first()
        return self._to_entity(model) if model else None

    async def create_with_audit_log(
        self,
        entity: Comparison,
        log_message: str,
    ) -> Comparison:
        """Crea la comparación y persiste COMPARISON_CREATED en una única transacción atómica."""
        model = self._to_model(entity)
        try:
            normalized_message = await prepare_audit_message(self.session, log_message)
            audit_log = ComparisonLogModel(
                id=uuid.uuid4(),
                comparison_id=entity.id,
                event_type=LogEventTypeEnum.COMPARISON_CREATED,
                severity=LogSeverityEnum.INFO,
                message=normalized_message,
            )
            self.session.add(model)
            await self.session.flush()
            self.session.add(audit_log)
            await self.session.commit()
        except Exception:
            await rollback_if_in_transaction(self.session)
            raise

        await self.session.refresh(model)
        logger.debug(f"ComparisonRepo | created id={model.id} with COMPARISON_CREATED audit log")
        return self._to_entity(model)

    async def get_by_id(self, id: UUID) -> Comparison | None:
        """Obtiene por ID sin importar si está eliminado."""
        result = await self.session.execute(
            select(ComparisonModel).where(ComparisonModel.id == id)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_active_by_id(self, id: UUID) -> Comparison | None:
        """Obtiene solo si está activo (is_deleted = FALSE)."""
        from sqlalchemy.orm import selectinload
        from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
        result = await self.session.execute(
            select(ComparisonModel)
            .options(selectinload(ComparisonModel.uploaded_files))
            .where(
                ComparisonModel.id == id,
                ComparisonModel.is_deleted.is_(False),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_all(self, skip: int = 0, limit: int = 100) -> list[Comparison]:
        """Lista todos incluyendo eliminados (uso interno / admin)."""
        result = await self.session.execute(
            select(ComparisonModel)
            .order_by(ComparisonModel.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return [self._to_entity(m) for m in result.scalars().all()]

    async def list_active(
        self, skip: int = 0, limit: int = 100, include_results: bool = True
    ) -> tuple[list[Comparison], int]:
        """Lista activos con conteo total para paginación."""
        base_filter = ComparisonModel.is_deleted.is_(False)

        count_result = await self.session.execute(
            select(func.count()).select_from(ComparisonModel).where(base_filter)
        )
        total = count_result.scalar_one()

        stmt = (
            select(ComparisonModel)
            .where(base_filter)
            .order_by(ComparisonModel.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        if not include_results:
            stmt = stmt.options(defer(ComparisonModel.results))

        data_result = await self.session.execute(stmt)
        items = [
            self._to_entity(m, include_results=include_results)
            for m in data_result.scalars().all()
        ]
        return items, total

    async def update(self, entity: Comparison) -> Comparison:
        """Actualiza una comparación existente validando bloqueo de fila y política del ciclo de vida."""
        with comparison_execution_locks.acquire(entity.id, operation="comparison_update"):
            model = await lock_and_load_active_comparison(
                self.session, entity.id, operation="comparison_update"
            )
            if not model:
                await rollback_if_in_transaction(self.session)
                raise ValueError(f"Comparison {entity.id} not found")

            try:
                ComparisonLifecyclePolicy.assert_can_update(entity.id, model.status)

                model.name = entity.name
                model.provider = entity.provider.value
                model.month_previous = entity.month_previous
                model.month_current = entity.month_current
                model.status = entity.status.value
                model.version = entity.version
                model.is_deleted = entity.is_deleted
                model.deleted_at = entity.deleted_at
                model.completed_at = entity.completed_at
                model.execution_time_seconds = entity.execution_time_seconds

                await self.session.commit()
            except Exception:
                await rollback_if_in_transaction(self.session)
                raise

            await self.session.refresh(model)
            return self._to_entity(model)

    async def delete(self, id: UUID) -> bool:
        """Alias de soft_delete — nunca elimina físicamente."""
        return await self.soft_delete(id)

    async def soft_delete(self, id: UUID) -> bool:
        """
        Marca is_deleted=TRUE y deleted_at=now() únicamente si la comparación es mutable
        (BORRADOR / ERROR). Rechaza COMPLETADA y PROCESANDO bajo bloqueo exclusivo.
        Retorna False si no existe o ya estaba eliminada.
        """
        with comparison_execution_locks.acquire(id, operation="soft_delete"):
            model = await lock_and_load_active_comparison(
                self.session, id, operation="soft_delete"
            )
            if not model:
                await rollback_if_in_transaction(self.session)
                return False

            try:
                ComparisonLifecyclePolicy.assert_can_delete(id, model.status)
                model.is_deleted = True
                model.deleted_at = datetime.now(timezone.utc)
                await self.session.commit()
            except Exception:
                await rollback_if_in_transaction(self.session)
                raise

            logger.debug(f"ComparisonRepo | soft deleted id={id}")
            return True

    # ------------------------------------------------------------------ #
    #  Mappers Entity ↔ Model                                              #
    # ------------------------------------------------------------------ #

    def _to_model(self, entity: Comparison) -> ComparisonModel:
        return ComparisonModel(
            id=entity.id,
            name=entity.name,
            provider=entity.provider.value,
            month_previous=entity.month_previous,
            month_current=entity.month_current,
            status=entity.status.value,
            version=entity.version,
            is_deleted=entity.is_deleted,
            deleted_at=entity.deleted_at,
            completed_at=entity.completed_at,
            execution_time_seconds=entity.execution_time_seconds,
        )

    def _to_entity(self, model: ComparisonModel, include_results: bool = True) -> Comparison:
        uploaded_files = []
        if "uploaded_files" in model.__dict__ and model.uploaded_files is not None:
            from src.domain.entities.uploaded_file import UploadedFile
            from src.domain.enums.storage_type_enum import StorageTypeEnum
            for f in model.uploaded_files:
                uploaded_files.append(
                    UploadedFile(
                        id=f.id,
                        comparison_id=f.comparison_id,
                        file_type=f.file_type,
                        file_name=f.file_name,
                        original_file_name=f.original_file_name,
                        file_path=f.file_path,
                        file_size=f.file_size,
                        mime_type=f.mime_type,
                        checksum=f.checksum,
                        storage_type=StorageTypeEnum(f.storage_type),
                        uploaded_at=f.uploaded_at,
                    )
                )

        return Comparison(
            id=model.id,
            name=model.name,
            provider=ProviderEnum(model.provider),
            month_previous=model.month_previous,
            month_current=model.month_current,
            status=ComparisonStatusEnum(model.status),
            version=model.version,
            is_deleted=model.is_deleted,
            deleted_at=model.deleted_at,
            completed_at=model.completed_at,
            execution_time_seconds=model.execution_time_seconds,
            created_at=model.created_at,
            updated_at=model.updated_at,
            results=model.results if (include_results and "results" in model.__dict__) else None,
            uploaded_files=uploaded_files,
        )

