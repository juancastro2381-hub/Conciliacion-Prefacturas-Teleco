"""
ComparisonLifecyclePolicy — Política autoritativa del ciclo de vida y control
de concurrencia para comparaciones históricas.

Matriz oficial del ciclo de vida (operaciones ordinarias):
- BORRADOR: Recálculo permitido | Reemplazo/carga/desasociación de archivos permitido
- ERROR: Recálculo permitido | Reemplazo/carga/desasociación de archivos permitido
- PROCESANDO: Recálculo bloqueado | Modificación externa de archivos bloqueada
- COMPLETADA: Recálculo bloqueado | Modificación/reemplazo/eliminación de archivos bloqueado
"""
from contextlib import contextmanager
import threading
from typing import Any, Iterator, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.exceptions.revalidation_exceptions import (
    ComparisonProcessingLockedError,
    HistoricalComparisonLockedError,
)
from src.infrastructure.database.models.comparison_model import ComparisonModel


def normalize_lifecycle_status(status_val: Any) -> str:
    """Normaliza ComparisonStatusEnum o cadena de estado del ciclo de vida."""
    if isinstance(status_val, ComparisonStatusEnum):
        return status_val.value
    if hasattr(status_val, "value"):
        return str(status_val.value).strip().upper()
    return str(status_val or "").strip().upper()


class ComparisonLifecyclePolicy:
    """Guardia centralizada autoritativa sobre operaciones permitidas por estado."""

    ELIGIBLE_MUTABLE_STATUSES = frozenset(
        {
            ComparisonStatusEnum.BORRADOR.value,
            ComparisonStatusEnum.ERROR.value,
        }
    )

    @classmethod
    def _assert_mutable_lifecycle(
        cls,
        comparison_id: object,
        status_val: Any,
        operation: str,
        historical_message: Optional[str] = None,
        processing_message: Optional[str] = None,
    ) -> str:
        status_norm = normalize_lifecycle_status(status_val)
        if status_norm == ComparisonStatusEnum.COMPLETADA.value:
            raise HistoricalComparisonLockedError(
                comparison_id=comparison_id,
                current_status=status_norm,
                message=historical_message,
                operation=operation,
            )
        if status_norm not in cls.ELIGIBLE_MUTABLE_STATUSES:
            raise ComparisonProcessingLockedError(
                comparison_id=comparison_id,
                current_status=status_norm or ComparisonStatusEnum.PROCESANDO.value,
                message=processing_message,
                operation=operation,
            )
        return status_norm

    @classmethod
    def assert_can_calculate(cls, comparison_id: object, status_val: Any) -> str:
        """Valida que la comparación sea elegible para recálculo ordinario."""
        return cls._assert_mutable_lifecycle(
            comparison_id=comparison_id,
            status_val=status_val,
            operation="recalculation",
        )

    @classmethod
    def assert_can_mutate_files(
        cls,
        comparison_id: object,
        status_val: Any,
        operation: str = "file_mutation",
    ) -> str:
        """Valida que los archivos de evidencia puedan cargarse o reemplazarse."""
        return cls._assert_mutable_lifecycle(
            comparison_id=comparison_id,
            status_val=status_val,
            operation=operation,
            historical_message=(
                f"La comparación {comparison_id} se encuentra en estado 'COMPLETADA'. "
                f"Los archivos originales de evidencia son inmutables y no pueden cargarse, "
                f"reemplazarse, asociarse ni eliminarse ({operation})."
            ),
            processing_message=(
                f"La comparación {comparison_id} se encuentra actualmente en procesamiento. "
                f"Las modificaciones externas de archivos ({operation}) están bloqueadas hasta "
                f"finalizar el cálculo en curso."
            ),
        )

    @classmethod
    def assert_can_delete_or_detach_file(
        cls, comparison_id: object, status_val: Any
    ) -> str:
        """Valida si un archivo de evidencia podría eliminarse o desasociarse."""
        return cls.assert_can_mutate_files(
            comparison_id=comparison_id,
            status_val=status_val,
            operation="file_deletion",
        )

    @classmethod
    def assert_can_attach_evidence(
        cls,
        comparison_id: object,
        status_val: Any,
        operation: str = "snapshot_association",
    ) -> str:
        """Valida que pueda asociarse nueva evidencia o snapshot de inventario."""
        return cls._assert_mutable_lifecycle(
            comparison_id=comparison_id,
            status_val=status_val,
            operation=operation,
            historical_message=(
                f"La comparación {comparison_id} se encuentra en estado 'COMPLETADA'. "
                f"No es posible asociar nuevas evidencias o snapshots sobre una comparación "
                f"histórica cerrada ({operation})."
            ),
            processing_message=(
                f"La comparación {comparison_id} se encuentra en estado '{normalize_lifecycle_status(status_val)}'. "
                f"La asociación concurrente de evidencias ({operation}) está bloqueada."
            ),
        )

    @classmethod
    def assert_can_delete(cls, comparison_id: object, status_val: Any) -> str:
        """Valida que la comparación pueda eliminarse lógicamente (soft delete)."""
        return cls._assert_mutable_lifecycle(
            comparison_id=comparison_id,
            status_val=status_val,
            operation="soft_delete",
            historical_message=(
                f"La comparación {comparison_id} se encuentra en estado 'COMPLETADA'. "
                f"Las comparaciones históricas cerradas son inmutables y no pueden eliminarse."
            ),
            processing_message=(
                f"La comparación {comparison_id} se encuentra en estado '{normalize_lifecycle_status(status_val)}'. "
                f"No es posible eliminar una comparación mientras se encuentra en procesamiento."
            ),
        )

    @classmethod
    def assert_can_update(cls, comparison_id: object, status_val: Any) -> str:
        """Valida que los metadatos/estado de la comparación puedan actualizarse."""
        return cls._assert_mutable_lifecycle(
            comparison_id=comparison_id,
            status_val=status_val,
            operation="comparison_update",
            historical_message=(
                f"La comparación {comparison_id} se encuentra en estado 'COMPLETADA'. "
                f"No es posible modificar una comparación histórica cerrada."
            ),
            processing_message=(
                f"La comparación {comparison_id} se encuentra en estado '{normalize_lifecycle_status(status_val)}'. "
                f"No es posible modificar una comparación mientras se encuentra en procesamiento."
            ),
        )


class ComparisonExecutionLockRegistry:
    """
    Registro de exclusión mutua no bloqueante por comparison_id dentro del proceso.
    Complementa el bloqueo pesimista PostgreSQL FOR UPDATE NOWAIT (y protege también
    entornos SQLite donde FOR UPDATE no es soportado a nivel de fila).
    """

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._active_operations: dict[str, str] = {}

    @contextmanager
    def acquire(self, comparison_id: object, operation: str) -> Iterator[None]:
        key = str(comparison_id)
        with self._guard:
            existing_op = self._active_operations.get(key)
            if existing_op is not None:
                raise ComparisonProcessingLockedError(
                    comparison_id=comparison_id,
                    current_status=ComparisonStatusEnum.PROCESANDO.value,
                    operation=operation,
                    message=(
                        f"La comparación {comparison_id} tiene actualmente una operación activa "
                        f"('{existing_op}'). Se rechaza operación concurrente '{operation}'."
                    ),
                )
            self._active_operations[key] = operation
        try:
            yield
        finally:
            with self._guard:
                if self._active_operations.get(key) == operation:
                    self._active_operations.pop(key, None)


comparison_execution_locks = ComparisonExecutionLockRegistry()


def is_db_lock_not_available_error(err: Exception) -> bool:
    """Detecta contención de bloqueo de fila (PostgreSQL SQLSTATE 55P03 / NOWAIT)."""
    cur: Optional[BaseException] = err
    visited: set[int] = set()
    while cur is not None and id(cur) not in visited:
        visited.add(id(cur))
        sqlstate = getattr(cur, "sqlstate", None) or getattr(cur, "pgcode", None)
        if str(sqlstate or "").upper() == "55P03":
            return True
        cls_name = type(cur).__name__
        msg = str(cur).lower()
        if "LockNotAvailable" in cls_name or "could not obtain lock" in msg or "55p03" in msg:
            return True
        cur = getattr(cur, "orig", None) or getattr(cur, "__cause__", None)
    return False


async def rollback_if_in_transaction(session: AsyncSession) -> None:
    """
    Revierte explícitamente cualquier transacción abierta en la sesión SQLAlchemy.
    Garantiza la liberación inmediata de bloqueos PostgreSQL FOR UPDATE y deja
    la sesión reutilizable para llamadores Python directos tras cualquier rechazo.
    """
    if session.in_transaction():
        await session.rollback()


async def lock_and_load_active_comparison(
    session: AsyncSession,
    comparison_id: UUID,
    operation: str,
) -> Optional[ComparisonModel]:
    """
    Carga una comparación activa adquiriendo bloqueo exclusivo de fila en PostgreSQL
    (`SELECT ... FOR UPDATE NOWAIT`) para serializar recálculos y reemplazos de archivos.
    Ante contención de bloqueo de BD (SQLSTATE 55P03), revierte y levanta
    ComparisonProcessingLockedError inmediatamente sin bloquear la solicitud.
    """
    stmt = (
        select(ComparisonModel)
        .where(
            ComparisonModel.id == comparison_id,
            ComparisonModel.is_deleted.is_(False),
        )
        .with_for_update(nowait=True)
    )
    try:
        res = await session.execute(stmt)
        return res.scalar_one_or_none()
    except (OperationalError, DBAPIError) as err:
        if is_db_lock_not_available_error(err):
            await session.rollback()
            raise ComparisonProcessingLockedError(
                comparison_id=comparison_id,
                current_status=ComparisonStatusEnum.PROCESANDO.value,
                operation=operation,
                message=(
                    f"La comparación {comparison_id} se encuentra bloqueada en base de datos "
                    f"por otra transacción concurrente ({operation} rechazada)."
                ),
            ) from err
        raise
