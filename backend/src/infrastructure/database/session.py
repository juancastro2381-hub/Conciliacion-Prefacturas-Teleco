"""
Sesión asíncrona de SQLAlchemy.
Configura el engine y el session maker para toda la aplicación.
"""
import logging

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.infrastructure.config.settings import settings

logger = logging.getLogger(__name__)

# Engine asíncrono — asyncpg como driver PostgreSQL
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,  # Verifica conexión antes de cada uso
    pool_recycle=3600,   # Recicla conexiones cada hora
)

# Session maker — expire_on_commit=False para evitar lazy loading issues
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_async_session() -> AsyncSession:
    """
    Dependencia FastAPI: provee una sesión de base de datos por request.
    La sesión se cierra automáticamente al finalizar el request.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
