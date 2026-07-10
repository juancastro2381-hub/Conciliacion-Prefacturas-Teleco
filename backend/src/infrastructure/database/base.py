"""
Base declarativa de SQLAlchemy 2.x.
Todos los modelos ORM deben heredar de esta clase.
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base declarativa para todos los modelos ORM del proyecto."""
    pass
