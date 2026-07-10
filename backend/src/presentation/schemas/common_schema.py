"""
Common Schemas — Schemas de respuesta genéricos.
Usados en health check y manejo de errores.
"""
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Respuesta del endpoint /health."""

    status: str
    database: str
    version: str
    environment: str


class ErrorResponse(BaseModel):
    """Respuesta estándar de error."""

    detail: str
    code: str = "INTERNAL_ERROR"


class MessageResponse(BaseModel):
    """Respuesta genérica de mensaje."""

    message: str
