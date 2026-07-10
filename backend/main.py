"""
main.py — Entry point de la aplicación FastAPI.
Configura logging, middlewares, lifespan y registra los routers.
"""
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.infrastructure.config.settings import settings
from src.infrastructure.database.session import AsyncSessionLocal
from src.infrastructure.seeders.infrastructure_seeder import run_seed
from src.presentation.api.v1.router import api_v1_router
from src.presentation.api.v1.endpoints.health import health_router

# ------------------------------------------------------------------ #
#  Logging                                                             #
# ------------------------------------------------------------------ #

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)-40s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
#  Lifespan — Startup / Shutdown                                       #
# ------------------------------------------------------------------ #

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Acciones de inicio y cierre de la aplicación."""
    logger.info("=" * 60)
    logger.info(f"  {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"  Entorno: {settings.ENVIRONMENT}")
    logger.info(f"  Debug:   {settings.DEBUG}")
    logger.info("=" * 60)

    # Ejecutar seed del catálogo de infraestructuras
    async with AsyncSessionLocal() as session:
        await run_seed(session)

    logger.info("✅ Aplicación lista para recibir requests.")
    yield

    logger.info("👋 Cerrando aplicación...")


# ------------------------------------------------------------------ #
#  FastAPI App                                                         #
# ------------------------------------------------------------------ #

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## Comparación Prefacturas Teleco — API

Sistema de comparación de prefacturas de telecomunicaciones.

### Fase 1 — Infraestructura Base
- CRUD de comparaciones
- Health check con verificación de BD
- Arquitectura Clean Architecture

### Proveedores Soportados
`CLARO_FIJO` | `CW` | `MOVISTAR_FIJO` | `UFINET`
    """,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ------------------------------------------------------------------ #
#  Middlewares                                                         #
# ------------------------------------------------------------------ #

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------ #
#  Routers                                                             #
# ------------------------------------------------------------------ #

app.include_router(health_router)
app.include_router(api_v1_router, prefix="/api/v1")
