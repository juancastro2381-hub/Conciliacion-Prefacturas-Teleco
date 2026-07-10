"""
InfrastructureSeeder — Carga el catálogo inicial de 8 infraestructuras.
Idempotente: usa ON CONFLICT DO NOTHING para ejecutar múltiples veces sin duplicados.
"""
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Catálogo oficial de infraestructuras — Corrección #1 (8 registros)
INFRASTRUCTURE_SEED = [
    {"id": 1, "code": "DATOS",                 "name": "DATOS"},
    {"id": 2, "code": "INTERWAN",              "name": "INTERWAN"},
    {"id": 3, "code": "VIDEO",                 "name": "VIDEO"},
    {"id": 4, "code": "VOZ",                   "name": "VOZ"},
    {"id": 5, "code": "MIXTO",                 "name": "MIXTO"},
    {"id": 6, "code": "SERVICIO_PUERTO_OPTICO","name": "SERVICIO PUERTO ÓPTICO"},
    {"id": 7, "code": "UNIDADES_RACK",         "name": "UNIDADES RACK"},
    {"id": 8, "code": "FIBRA_OPTICA",          "name": "FIBRA ÓPTICA"},
]


async def run_seed(session: AsyncSession) -> None:
    """
    Inserta los 8 registros del catálogo de infraestructuras.
    Idempotente — seguro para ejecutar múltiples veces.
    """
    logger.info("InfrastructureSeeder | Iniciando seed...")

    for item in INFRASTRUCTURE_SEED:
        await session.execute(
            text(
                """
                INSERT INTO infrastructures (id, code, name)
                VALUES (:id, :code, :name)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            item,
        )

    await session.commit()
    logger.info(f"InfrastructureSeeder | Seed completado | {len(INFRASTRUCTURE_SEED)} registros verificados.")
