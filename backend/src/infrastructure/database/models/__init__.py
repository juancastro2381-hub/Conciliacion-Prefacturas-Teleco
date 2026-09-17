"""
Modelos ORM — Exportaciones centralizadas.
Importar este módulo en Alembic env.py para registrar todos los modelos
y que autogenerate detecte los cambios correctamente.
"""
from src.infrastructure.database.models.comparison_model import ComparisonModel
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel
from src.infrastructure.database.models.infrastructure_model import InfrastructureModel
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.models.master_catalog_model import MasterCatalogModel
from src.infrastructure.database.models.site_model import SiteModel
from src.infrastructure.database.models.cost_center_model import CostCenterModel
from src.infrastructure.database.models.asset_model import AssetModel
from src.infrastructure.database.models.telecom_line_model import TelecomLineModel
from src.infrastructure.database.models.inventory_snapshot_model import InventorySnapshotModel
from src.infrastructure.database.models.inventory_snapshot_item_model import InventorySnapshotItemModel
from src.infrastructure.database.models.import_session_model import ImportSessionModel
from src.infrastructure.database.models.import_job_model import ImportJobModel
from src.infrastructure.database.models.import_error_model import ImportErrorModel
from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel
from src.infrastructure.database.models.comparison_revalidation_model import ComparisonRevalidationModel

__all__ = [
    "ComparisonModel",
    "ComparisonLogModel",
    "ComparisonRevalidationModel",
    "InfrastructureModel",
    "UploadedFileModel",
    "MasterCatalogModel",
    "SiteModel",
    "CostCenterModel",
    "AssetModel",
    "TelecomLineModel",
    "InventorySnapshotModel",
    "InventorySnapshotItemModel",
    "ImportSessionModel",
    "ImportJobModel",
    "ImportErrorModel",
    "AnnualTariffConfigModel",
]
