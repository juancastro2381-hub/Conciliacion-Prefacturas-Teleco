"""
ListTelecomLinesUseCase — Listar de forma paginada y filtrada las líneas de telecomunicaciones activas.
"""
import logging
import math
from typing import Optional, Tuple, List
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.telecom_line_model import TelecomLineModel

logger = logging.getLogger(__name__)


class ListTelecomLinesUseCase:
    """Caso de uso para listar las líneas activas de inventario."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(
        self,
        page: int = 1,
        size: int = 20,
        provider: Optional[str] = None,
        status: Optional[str] = None,
        q: Optional[str] = None
    ) -> Tuple[List[TelecomLineModel], int, int, int, int]:
        logger.info(
            f"ListTelecomLinesUseCase | page={page} size={size} provider={provider} "
            f"status={status} q={q!r}"
        )

        # 1. Construir query con filtros básicos
        query_filter = [TelecomLineModel.is_deleted.is_(False)]

        if provider:
            query_filter.append(TelecomLineModel.provider == provider)
        if status:
            query_filter.append(TelecomLineModel.status == status)
        if q:
            query_filter.append(TelecomLineModel.service_id.ilike(f"%{q}%"))

        # 2. Consultar total de coincidencias
        count_stmt = select(func.count()).select_from(TelecomLineModel).where(*query_filter)
        count_res = await self.session.execute(count_stmt)
        total = count_res.scalar_one()

        # 3. Consultar datos paginados
        skip = (page - 1) * size
        data_stmt = (
            select(TelecomLineModel)
            .where(*query_filter)
            .order_by(TelecomLineModel.created_at.desc())
            .offset(skip)
            .limit(size)
        )
        data_res = await self.session.execute(data_stmt)
        items = list(data_res.scalars().all())

        pages = math.ceil(total / size) if total > 0 else 0

        return items, total, page, size, pages
