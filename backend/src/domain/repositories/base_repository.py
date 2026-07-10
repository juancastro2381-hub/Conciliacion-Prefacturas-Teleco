"""
BaseRepository — Contrato abstracto genérico para todos los repositorios.
Define el protocolo mínimo que toda implementación concreta debe cumplir.
"""
from abc import ABC, abstractmethod
from typing import Generic, Optional, TypeVar

T = TypeVar("T")
ID = TypeVar("ID")


class BaseRepository(ABC, Generic[T, ID]):
    """
    Repositorio base genérico.

    T  = tipo de la entidad de dominio
    ID = tipo del identificador (UUID, int, etc.)
    """

    @abstractmethod
    async def create(self, entity: T) -> T:
        """Persiste una nueva entidad y la retorna con datos generados por la BD."""
        ...

    @abstractmethod
    async def get_by_id(self, id: ID) -> Optional[T]:
        """Obtiene una entidad por su ID. Retorna None si no existe."""
        ...

    @abstractmethod
    async def list_all(self, skip: int = 0, limit: int = 100) -> list[T]:
        """Lista todas las entidades con paginación básica (offset/limit)."""
        ...

    @abstractmethod
    async def update(self, entity: T) -> T:
        """Actualiza una entidad existente y la retorna."""
        ...

    @abstractmethod
    async def delete(self, id: ID) -> bool:
        """
        Elimina una entidad por su ID.
        Para comparaciones, aplica soft delete.
        Retorna True si se eliminó, False si no existía.
        """
        ...
