"""
Excepciones de Dominio para el Sistema de Revalidación Histórica (Fase 8B).
"""


class RevalidationError(Exception):
    """Excepción base para errores de revalidación histórica."""
    pass


class DirtyWorkingTreeError(RevalidationError):
    """
    Excepción levantada cuando se intenta ejecutar la persistencia de revalidación
    con un árbol de trabajo Git que no está 100% limpio (según git status --porcelain).
    Garantiza la suspensión inmediata de cualquier mutación SQL en PostgreSQL.
    """
    pass


class ImmutableRevalidationRecordError(RevalidationError):
    """
    Excepción levantada cuando se intenta modificar (UPDATE) o eliminar (DELETE)
    un registro de revalidación histórica en violación de la gobernanza append-only.
    """
    pass


class ComparisonLifecycleLockError(RevalidationError):
    """
    Excepción base para rechazos autoritativos por estado del ciclo de vida o
    contención concurrente sobre una comparación.
    """

    error_code: str = "COMPARISON_LIFECYCLE_LOCKED"

    def __init__(
        self,
        comparison_id: object,
        current_status: str,
        message: str,
        error_code: str | None = None,
        operation: str = "operation",
    ) -> None:
        self.comparison_id = str(comparison_id)
        self.current_status = str(current_status)
        self.operation = operation
        if error_code is not None:
            self.error_code = error_code
        self.message = message
        super().__init__(self.message)


class HistoricalComparisonLockedError(ComparisonLifecycleLockError):
    """
    Excepción levantada cuando se intenta modificar o recalcular una comparación cuyo ciclo
    de vida ya es COMPLETADA a través de una operación ordinaria.
    La revisión de comparaciones históricas completadas requiere un flujo
    independiente autorizado y append-only de revalidación histórica.
    """

    error_code: str = "HISTORICAL_COMPARISON_LOCKED"

    def __init__(
        self,
        comparison_id: object,
        current_status: str = "COMPLETADA",
        message: str | None = None,
        operation: str = "recalculation",
    ) -> None:
        resolved_message = message or (
            f"La comparación {comparison_id} se encuentra en estado '{current_status}' "
            f"y está bloqueada históricamente (operación '{operation}' prohibida). "
            f"Las comparaciones históricas completadas son inmutables y solo pueden revisarse "
            f"mediante un flujo autorizado e independiente de revalidación histórica append-only."
        )
        super().__init__(
            comparison_id=comparison_id,
            current_status=current_status,
            message=resolved_message,
            error_code=self.error_code,
            operation=operation,
        )


class ComparisonProcessingLockedError(ComparisonLifecycleLockError):
    """
    Excepción levantada cuando se intenta recalcular o modificar archivos/evidencias de una
    comparación que se encuentra en estado PROCESANDO o bloqueada por otra ejecución concurrente.
    """

    error_code: str = "COMPARISON_PROCESSING_LOCKED"

    def __init__(
        self,
        comparison_id: object,
        current_status: str = "PROCESANDO",
        message: str | None = None,
        operation: str = "operation",
    ) -> None:
        resolved_message = message or (
            f"La comparación {comparison_id} se encuentra actualmente bloqueada en estado '{current_status}' "
            f"por otra operación en curso (operación '{operation}' rechazada para preservar integridad "
            f"transaccional y evitar condiciones de carrera)."
        )
        super().__init__(
            comparison_id=comparison_id,
            current_status=current_status,
            message=resolved_message,
            error_code=self.error_code,
            operation=operation,
        )
