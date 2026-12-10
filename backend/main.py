"""
main.py — Entry point de la aplicación FastAPI.
Configura logging, middlewares, lifespan y registra los routers.
"""
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders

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
    settings.validate_runtime_security()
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
    docs_url="/docs" if settings.is_dev_or_test else None,
    redoc_url="/redoc" if settings.is_dev_or_test else None,
    openapi_url="/openapi.json" if settings.is_dev_or_test else None,
)


# ------------------------------------------------------------------ #
#  Global Safe Error Handler                                           #
# ------------------------------------------------------------------ #


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Evita exponer tracebacks o rutas internas en errores 500 no controlados."""
    logger.exception(f"Unhandled exception during {request.method} {request.url.path}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error_code": "INTERNAL_SERVER_ERROR",
            "message": "Error interno del servidor.",
        },
    )


# ------------------------------------------------------------------ #
#  Middlewares                                                         #
# ------------------------------------------------------------------ #


class SafeServerErrorMiddleware:
    """
    Captures any unhandled exception escaping FastAPI's inner router/exception handlers
    inside CORSMiddleware's scope so CORS headers are always applied to HTTP 500 JSON errors.
    """

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.asgi_app(scope, receive, send)
            return

        response_started = False

        async def send_wrapper(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.asgi_app(scope, receive, send_wrapper)
        except Exception:
            logger.exception(
                "Unhandled exception during %s %s",
                scope.get("method", "HTTP"),
                scope.get("path", ""),
            )
            if response_started:
                raise
            response = JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error_code": "INTERNAL_SERVER_ERROR",
                    "message": "Error interno del servidor.",
                },
            )
            await response(scope, receive, send)


class SecurityHeadersMiddleware:
    """Inyecta cabeceras HTTP defensivas estándar y Cache-Control en rutas API."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.asgi_app(scope, receive, send)
            return

        path = scope.get("path", "")

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
                headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
                headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
                if path.startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        await self.asgi_app(scope, receive, send_wrapper)


# LIFO registration order: outer SecurityHeaders -> middle CORS -> inner SafeServerError -> FastAPI app
_allow_wildcard = any(o.strip() == "*" for o in settings.ALLOWED_ORIGINS)
app.add_middleware(SafeServerErrorMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=not _allow_wildcard,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "Authorization", "X-Request-ID"],
    expose_headers=["Content-Disposition"],
)
app.add_middleware(SecurityHeadersMiddleware)

# ------------------------------------------------------------------ #
#  Routers                                                             #
# ------------------------------------------------------------------ #

app.include_router(health_router)
app.include_router(api_v1_router, prefix="/api/v1")
