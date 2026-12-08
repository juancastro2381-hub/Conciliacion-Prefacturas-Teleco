"""
Settings — Configuración centralizada del backend.
Carga variables de entorno via pydantic-settings.
"""
import json
import re
from typing import Any

from pydantic import field_validator, model_validator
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


    @property
    def is_dev_or_test(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in ("development", "dev", "test", "testing")

    def validate_runtime_security(self) -> None:
        """
        Falla rápido fuera de entornos development/test si existen configuraciones
        inseguras (DEBUG=True, CORS wildcard o credenciales DB por defecto).
        """
        if self.is_dev_or_test:
            return

        if self.DEBUG:
            raise ValueError(
                "Configuración insegura: DEBUG no puede estar activo en entornos no locales."
            )

        if not self.ALLOWED_ORIGINS or any(
            not origin or origin.strip() == "*" for origin in self.ALLOWED_ORIGINS
        ):
            raise ValueError(
                "Configuración insegura: ALLOWED_ORIGINS no puede incluir '*' ni estar vacío fuera de desarrollo."
            )

        db_url_lower = (self.DATABASE_URL or "").lower()
        if re.search(r"://postgres:(?:postgres|admin|password|123456)?@", db_url_lower):
            raise ValueError(
                "Configuración insegura: DATABASE_URL utiliza credenciales débiles o por defecto fuera de desarrollo."
            )

    @model_validator(mode="after")
    def _validate_security_on_load(self) -> "Settings":
        self.validate_runtime_security()
        return self


# Instancia global — importar desde aquí en todo el proyecto
settings = Settings()
