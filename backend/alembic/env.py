"""
Alembic env.py — Configuración para migraciones asíncronas.
Usa asyncpg + SQLAlchemy async engine con run_sync().
"""
import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path

# Agrega el directorio backend al path para importar src.*
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# Importa Base y todos los modelos para que Alembic los detecte
from src.infrastructure.database.base import Base
from src.infrastructure.database.models import (  # noqa: F401
    ComparisonModel,
    ComparisonLogModel,
    ComparisonRevalidationModel,
    InfrastructureModel,
    UploadedFileModel,
    AnnualTariffConfigModel,
)
from src.infrastructure.config.settings import settings

# Configuración Alembic
config = context.config

# Logging de Alembic
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override de la URL: prioriza atributo programático/env (p.ej. tests desechables) sobre settings.DATABASE_URL
target_url = (
    config.attributes.get("sqlalchemy_url")
    or os.environ.get("ALEMBIC_DATABASE_URL")
    or settings.DATABASE_URL
)
config.set_main_option("sqlalchemy.url", target_url)

# Metadata de todos los modelos registrados
target_metadata = Base.metadata


# ------------------------------------------------------------------ #
#  Modo Offline (sin conexión real)                                    #
# ------------------------------------------------------------------ #

def run_migrations_offline() -> None:
    """Genera SQL sin conectar a la base de datos."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# ------------------------------------------------------------------ #
#  Modo Online (con conexión asyncpg)                                  #
# ------------------------------------------------------------------ #

def do_run_migrations(connection: Connection) -> None:
    """Ejecuta migraciones en una conexión síncrona (llamada via run_sync)."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=False,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Crea el engine asyncpg y ejecuta migraciones via run_sync."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Entry point para modo online."""
    asyncio.run(run_async_migrations())


# ------------------------------------------------------------------ #
#  Dispatch                                                            #
# ------------------------------------------------------------------ #

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
