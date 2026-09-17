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
