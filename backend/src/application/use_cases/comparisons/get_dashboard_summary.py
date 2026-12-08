"""
GetDashboardSummaryUseCase — Agregación ligera del Centro de Control.
Elimina el patrón N+1 en el dashboard evitando transferir blobs completos
(_trace, _snapshot y arreglos detallados por fila) desde /comparisons/{id}.
"""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.infrastructure.database.models.comparison_model import ComparisonModel

logger = logging.getLogger(__name__)


class GetDashboardSummaryUseCase:
    """Agrega KPIs, estados recientes y resumen de servicios para el Centro de Control."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _serialize_lightweight_item(row: ComparisonModel) -> dict[str, Any]:
        return {
            "id": row.id,
            "name": row.name,
            "provider": row.provider,
            "month_previous": row.month_previous,
            "month_current": row.month_current,
            "status": row.status,
            "created_at": row.created_at,
            "completed_at": row.completed_at,
        }

    async def execute(self) -> dict[str, Any]:
        result = await self.session.execute(
            select(ComparisonModel)
            .where(ComparisonModel.is_deleted.is_(False))
            .order_by(ComparisonModel.created_at.desc())
        )
        rows = result.scalars().all()

        status_counts = {st.value: 0 for st in ComparisonStatusEnum}

        lightweight_all = []
        completed_lightweight = []
        service_items = []
        unique_providers: set[str] = set()
        unique_services: set[str] = set()

        pass_count = 0
        fail_count = 0
        total_conciliated_value = 0.0
        total_pass_value = 0.0
        total_fail_value = 0.0
        valor_reclamable = 0.0

        for row in rows:
            status_val = str(row.status)
            status_counts[status_val] = status_counts.get(status_val, 0) + 1
            item = self._serialize_lightweight_item(row)
            lightweight_all.append(item)

            if status_val == ComparisonStatusEnum.COMPLETADA.value:
                completed_lightweight.append(item)
                unique_providers.add(str(row.provider))
                raw_results = row.results or {}
                if isinstance(raw_results, dict):
                    for infra, val in raw_results.items():
                        if str(infra).startswith("_") or not isinstance(val, dict):
                            continue
                        svc_status = "PASS" if val.get("status") == "PASS" else "FAIL"
                        delta_motor = float(val.get("resultado_final") or 0.0)
                        delta_prefactura = float(val.get("diferencia") or 0.0)
                        diferencia = delta_prefactura - delta_motor
                        contraprestacion = float(val.get("contraprestacion") or 0.0)

                        unique_services.add(str(infra))
                        total_conciliated_value += contraprestacion
                        if svc_status == "PASS":
                            pass_count += 1
                            total_pass_value += contraprestacion
                        else:
                            fail_count += 1
                            total_fail_value += contraprestacion
                            valor_reclamable += abs(diferencia)

                        service_items.append(
                            {
                                "infra": str(infra),
                                "provider": str(row.provider),
                                "comparison_id": row.id,
                                "comparison_name": row.name,
                                "status": svc_status,
                                "delta_motor": delta_motor,
                                "delta_prefactura": delta_prefactura,
                                "diferencia": diferencia,
                                "fecha": row.created_at,
                                "month_prev": row.month_previous,
                                "month_curr": row.month_current,
                                "contraprestacion": contraprestacion,
                            }
                        )

        return {
            "total_count": len(rows),
            "status_counts": status_counts,
            "last_execution_at": rows[0].created_at if rows else None,
            "recent_activities": lightweight_all[:4],
            "last_ten_comparisons": lightweight_all[:10],
            "last_completed": completed_lightweight[0] if completed_lightweight else None,
            "completed_comparisons": completed_lightweight,
            "unique_providers": sorted(unique_providers),
            "unique_services": sorted(unique_services),
            "kpis": {
                "pass_count": pass_count,
                "fail_count": fail_count,
                "unique_providers_count": len(unique_providers),
                "unique_services_count": len(unique_services),
                "total_conciliated_value": total_conciliated_value,
                "total_pass_value": total_pass_value,
                "total_fail_value": total_fail_value,
                "valor_reclamable": valor_reclamable,
            },
            "service_items": service_items,
        }
