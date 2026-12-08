"""
Settings — Configuración centralizada del backend.
Carga variables de entorno via pydantic-settings.
"""
import json
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración global de la aplicación cargada desde variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # --- Application ---
    APP_NAME: str = "Comparación Prefacturas Teleco API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # --- Database ---
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/teleco_db"

    # --- Conciliation Engine ---
    DECIMAL_TOLERANCE_COP: float = 1.00  # Umbral máximo para tolerancia de redondeo por decimales ($1.00 COP)

    # --- File Upload & XLSX Safety ---
    MAX_UPLOAD_SIZE_MB: int = 50
    MAX_XLSX_UNCOMPRESSED_MB: int = 250

    @property
    def max_upload_size_bytes(self) -> int:
        return int(self.MAX_UPLOAD_SIZE_MB) * 1024 * 1024

    @property
    def max_xlsx_uncompressed_bytes(self) -> int:
        return int(self.MAX_XLSX_UNCOMPRESSED_MB) * 1024 * 1024

    # --- CORS ---
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000"]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v: Any) -> list[str]:
        """Permite pasar ALLOWED_ORIGINS como string JSON o lista."""
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
                return [str(parsed)]
            except json.JSONDecodeError:
                return [v]
        return v


# Instancia global — importar desde aquí en todo el proyecto
settings = Settings()
