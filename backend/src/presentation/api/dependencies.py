"""
Dependencies — Inyección de dependencias FastAPI.
Provee instancias de use cases a los endpoints via Depends().
"""
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.use_cases.comparisons.create_comparison import CreateComparisonUseCase
from src.application.use_cases.comparisons.delete_comparison import DeleteComparisonUseCase
from src.application.use_cases.comparisons.get_comparison import GetComparisonUseCase
from src.application.use_cases.comparisons.list_comparisons import ListComparisonsUseCase
from src.application.use_cases.comparisons.create_inventory_snapshot import CreateInventorySnapshotUseCase
from src.infrastructure.database.session import get_async_session
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.infrastructure.repositories.annual_tariff_config_repository_impl import AnnualTariffConfigRepositoryImpl


# ------------------------------------------------------------------ #
#  Repositorios                                                        #
# ------------------------------------------------------------------ #

async def get_comparison_repository(
    session: AsyncSession = Depends(get_async_session),
) -> ComparisonRepositoryImpl:
    """Provee una instancia del repositorio de comparaciones."""
    return ComparisonRepositoryImpl(session)


async def get_annual_tariff_config_repository(
    session: AsyncSession = Depends(get_async_session),
) -> AnnualTariffConfigRepositoryImpl:
    """Provee una instancia del repositorio de configuraciones de tarifas anuales."""
    return AnnualTariffConfigRepositoryImpl(session)


# ------------------------------------------------------------------ #
#  Use Cases                                                           #
# ------------------------------------------------------------------ #

async def get_create_comparison_use_case(
    repo: ComparisonRepositoryImpl = Depends(get_comparison_repository),
) -> CreateComparisonUseCase:
    return CreateComparisonUseCase(repo)


async def get_list_comparisons_use_case(
    repo: ComparisonRepositoryImpl = Depends(get_comparison_repository),
) -> ListComparisonsUseCase:
    return ListComparisonsUseCase(repo)


async def get_comparison_use_case(
    repo: ComparisonRepositoryImpl = Depends(get_comparison_repository),
) -> GetComparisonUseCase:
    return GetComparisonUseCase(repo)


async def get_delete_comparison_use_case(
    repo: ComparisonRepositoryImpl = Depends(get_comparison_repository),
) -> DeleteComparisonUseCase:
    return DeleteComparisonUseCase(repo)


async def get_create_inventory_snapshot_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> CreateInventorySnapshotUseCase:
    return CreateInventorySnapshotUseCase(session)


from src.application.use_cases.comparisons.bulk_import_inventory import BulkImportInventoryUseCase

async def get_bulk_import_inventory_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> BulkImportInventoryUseCase:
    return BulkImportInventoryUseCase(session)


# ------------------------------------------------------------------ #
#  Inventory CRUD Use Cases                                           #
# ------------------------------------------------------------------ #

from src.application.use_cases.inventory.create_telecom_line import CreateTelecomLineUseCase
from src.application.use_cases.inventory.get_telecom_line import GetTelecomLineUseCase
from src.application.use_cases.inventory.update_telecom_line import UpdateTelecomLineUseCase
from src.application.use_cases.inventory.delete_telecom_line import DeleteTelecomLineUseCase
from src.application.use_cases.inventory.list_telecom_lines import ListTelecomLinesUseCase


async def get_create_telecom_line_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> CreateTelecomLineUseCase:
    return CreateTelecomLineUseCase(session)


async def get_get_telecom_line_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> GetTelecomLineUseCase:
    return GetTelecomLineUseCase(session)


async def get_update_telecom_line_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> UpdateTelecomLineUseCase:
    return UpdateTelecomLineUseCase(session)


async def get_delete_telecom_line_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> DeleteTelecomLineUseCase:
    return DeleteTelecomLineUseCase(session)


async def get_list_telecom_lines_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> ListTelecomLinesUseCase:
    return ListTelecomLinesUseCase(session)


# ------------------------------------------------------------------ #
#  Comparison E2E Pipeline Use Cases                                  #
# ------------------------------------------------------------------ #

from src.application.use_cases.comparisons.upload_comparison_file import UploadComparisonFileUseCase
from src.application.use_cases.comparisons.calculate_comparison import CalculateComparisonUseCase
from src.application.use_cases.comparisons.export_conciliation import ExportConciliationUseCase
from src.application.use_cases.comparisons.get_dashboard_summary import GetDashboardSummaryUseCase


async def get_dashboard_summary_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> GetDashboardSummaryUseCase:
    return GetDashboardSummaryUseCase(session)


async def get_upload_comparison_file_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> UploadComparisonFileUseCase:
    return UploadComparisonFileUseCase(session)


async def get_calculate_comparison_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> CalculateComparisonUseCase:
    return CalculateComparisonUseCase(session)


async def get_export_conciliation_use_case(
    session: AsyncSession = Depends(get_async_session),
) -> ExportConciliationUseCase:
    return ExportConciliationUseCase(session)



