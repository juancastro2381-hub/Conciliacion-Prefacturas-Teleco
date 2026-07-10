"""
Health Check Endpoint — GET /health
Verifica estado de la aplicación y conectividad con la base de datos.
"""
import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.config.settings import settings
from src.infrastructure.database.session import get_async_session
from src.presentation.schemas.common_schema import HealthResponse

logger = logging.getLogger(__name__)

health_router = APIRouter(tags=["Health"])


@health_router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health Check",
    description="Verifica el estado de la API y la conectividad con PostgreSQL.",
)
async def health_check(
    session: AsyncSession = Depends(get_async_session),
) -> HealthResponse:
    """
    Retorna el estado de salud del sistema.

    - **status**: 'healthy' si todo está bien
    - **database**: estado de la conexión a PostgreSQL
    - **version**: versión de la API
    - **environment**: entorno de ejecución
    """
    try:
        await session.execute(text("SELECT 1"))
        db_status = "connected"
        logger.debug("Health check | DB: OK")
    except Exception as exc:
        db_status = f"error: {str(exc)[:100]}"
        logger.error(f"Health check | DB ERROR: {exc}")

    return HealthResponse(
        status="healthy" if db_status == "connected" else "degraded",
        database=db_status,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
    )
