"""
CreateInventorySnapshotUseCase — Caso de uso para congelar el estado de inventario para una comparación.
"""
import logging
import uuid
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.dtos.inventory_snapshot_dto import (
    CreateInventorySnapshotDTO,
    InventorySnapshotDTO,
    InventorySnapshotItemDTO,
)
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonLifecyclePolicy,
    comparison_execution_locks,
    lock_and_load_active_comparison,
    rollback_if_in_transaction,
)
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.audit_encoding import prepare_audit_message
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.database.models.telecom_line_model import TelecomLineModel
from src.infrastructure.database.models.inventory_snapshot_model import InventorySnapshotModel
from src.infrastructure.database.models.inventory_snapshot_item_model import InventorySnapshotItemModel

logger = logging.getLogger(__name__)


class CreateInventorySnapshotUseCase:
    """Caso de uso para crear un snapshot inmutable de inventario para una comparación."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, dto: CreateInventorySnapshotDTO) -> InventorySnapshotDTO:
        logger.info(
            f"CreateInventorySnapshotUseCase | Creating snapshot name={dto.snapshot_name!r} "
            f"for comparison={dto.comparison_id}"
        )

        with comparison_execution_locks.acquire(dto.comparison_id, operation="snapshot_association"):
            # 1. Bloquear fila y verificar elegibilidad del ciclo de vida
            comparison = await lock_and_load_active_comparison(
                self.session, dto.comparison_id, operation="snapshot_association"
            )
            if not comparison:
                await rollback_if_in_transaction(self.session)
                raise ValueError(f"Comparación con ID {dto.comparison_id} no encontrada.")

            try:
                ComparisonLifecyclePolicy.assert_can_attach_evidence(
                    comparison_id=comparison.id,
                    status_val=comparison.status,
                    operation="snapshot_association",
                )
            except Exception:
                await rollback_if_in_transaction(self.session)
                raise

            try:
                # 2. Consultar activos de telecomunicaciones activos (no borrados y estado ACTIVO)
                result = await self.session.execute(
                    select(TelecomLineModel).where(
                        TelecomLineModel.is_deleted.is_(False),
                        TelecomLineModel.status == "ACTIVO"
                    )
                )
                active_lines = result.scalars().all()
                logger.info(f"CreateInventorySnapshotUseCase | Found {len(active_lines)} active lines to snapshot.")

                # 3. Crear cabecera de snapshot
                snapshot = InventorySnapshotModel(
                    id=uuid.uuid4(),
                    comparison_id=dto.comparison_id,
                    snapshot_name=dto.snapshot_name
                )
                self.session.add(snapshot)
                await self.session.flush()

                # 4. Crear ítems del snapshot
                items = []
                for line in active_lines:
                    item = InventorySnapshotItemModel(
                        id=uuid.uuid4(),
                        snapshot_id=snapshot.id,
                        asset_id=line.asset_id,
                        asset_type=line.asset_type,
                        service_id=line.service_id,
                        provider=line.provider,
                        monthly_cost=line.monthly_cost,
                        status=line.status,
                        site_code=line.site.code if line.site else None,
                        cost_center_code=line.cost_center.code if line.cost_center else None
                    )
                    self.session.add(item)
                    items.append(item)

                # 5. Agregar log a la comparación
                log_message = await prepare_audit_message(
                    self.session,
                    f"Snapshot de inventario '{dto.snapshot_name}' congelado con {len(items)} líneas.",
                )
                log_entry = ComparisonLogModel(
                    id=uuid.uuid4(),
                    comparison_id=dto.comparison_id,
                    event_type="SNAPSHOT_CREATED",
                    severity="INFO",
                    message=log_message,
                )
                self.session.add(log_entry)

                # 6. Guardar cambios en BD
                await self.session.commit()
                await self.session.refresh(snapshot)
            except Exception:
                await self.session.rollback()
                raise

        # 7. Convertir a DTO y retornar
        item_dtos = [
            InventorySnapshotItemDTO(
                id=item.id,
                snapshot_id=item.snapshot_id,
                asset_id=item.asset_id,
                asset_type=item.asset_type,
                service_id=item.service_id,
                provider=item.provider,
                monthly_cost=float(item.monthly_cost) if item.monthly_cost is not None else None,
                status=item.status,
                site_code=item.site_code,
                cost_center_code=item.cost_center_code
            )
            for item in items
        ]

        logger.info(f"CreateInventorySnapshotUseCase | Snapshot created | id={snapshot.id}")

        return InventorySnapshotDTO(
            id=snapshot.id,
            comparison_id=snapshot.comparison_id,
            snapshot_name=snapshot.snapshot_name,
            created_at=snapshot.created_at,
            items=item_dtos
        )
