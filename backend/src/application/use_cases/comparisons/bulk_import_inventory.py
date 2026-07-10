"""
BulkImportInventoryUseCase — Caso de uso transaccional para cargar activos desde Excel.
"""
import logging
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.dtos.import_inventory_dto import BulkImportResultDTO, ImportErrorDTO
from src.infrastructure.database.models.import_session_model import ImportSessionModel
from src.infrastructure.database.models.import_job_model import ImportJobModel
from src.infrastructure.database.models.import_error_model import ImportErrorModel
from src.infrastructure.database.models.site_model import SiteModel
from src.infrastructure.database.models.cost_center_model import CostCenterModel
from src.infrastructure.database.models.master_catalog_model import MasterCatalogModel
from src.infrastructure.database.models.telecom_line_model import TelecomLineModel
from src.infrastructure.services.inventory_import_parser import InventoryImportParser

logger = logging.getLogger(__name__)


class BulkImportInventoryUseCase:
    """Caso de uso para la importación masiva de activos con auditoría y trazabilidad."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, tenant_id: UUID, file_name: str, file_path: str) -> BulkImportResultDTO:
        logger.info(f"BulkImportInventoryUseCase | Starting import for file={file_name!r}")

        # 1. Crear sesión de importación y trabajo en base de datos
        import_session = ImportSessionModel(tenant_id=tenant_id, status="PROCESANDO")
        self.session.add(import_session)
        await self.session.flush()

        import_job = ImportJobModel(session_id=import_session.id, file_name=file_name)
        self.session.add(import_job)
        await self.session.flush()

        # 2. Parsear el archivo Excel
        try:
            valid_rows, parser_errors = InventoryImportParser.parse(file_path)
        except Exception as e:
            logger.error(f"BulkImportInventoryUseCase | Failed to parse Excel: {e}")
            import_session.status = "ERROR"
            import_job.rows_total = 0
            import_job.rows_error = 1
            
            db_error = ImportErrorModel(
                job_id=import_job.id,
                row_number=1,
                column_name="archivo",
                error_message=f"Error crítico al leer el archivo Excel: {str(e)}"
            )
            self.session.add(db_error)
            await self.session.commit()
            
            return BulkImportResultDTO(
                session_id=import_session.id,
                status="ERROR",
                rows_total=0,
                rows_success=0,
                rows_error=1,
                errors=[ImportErrorDTO(1, "archivo", str(e))]
            )

        total_rows = len(valid_rows) + len(parser_errors)
        import_job.rows_total = total_rows

        # Guardar errores del parser inmediatamente
        for err in parser_errors:
            db_error = ImportErrorModel(
                job_id=import_job.id,
                row_number=err["row_number"],
                column_name=err["column_name"],
                error_message=err["error_message"]
            )
            self.session.add(db_error)

        success_count = 0
        error_count = len(parser_errors)

        # 3. Procesar las filas válidas e insertarlas
        for row in valid_rows:
            # VALIDACIÓN DE DUPLICADOS EN BASE DE DATOS (service_id)
            existing_line_res = await self.session.execute(
                select(TelecomLineModel).where(
                    TelecomLineModel.service_id == row["service_id"],
                    TelecomLineModel.is_deleted.is_(False)
                )
            )
            if existing_line_res.scalar_one_or_none():
                error_count += 1
                db_error = ImportErrorModel(
                    job_id=import_job.id,
                    row_number=row["row_number"],
                    column_name="service_id",
                    error_message=f"El ID de servicio '{row['service_id']}' ya existe en el inventario activo de líneas."
                )
                self.session.add(db_error)
                continue

            # a. Resolver o Crear Sitio dinámicamente
            site_res = await self.session.execute(
                select(SiteModel).where(SiteModel.code == row["site_code"])
            )
            site_model = site_res.scalar_one_or_none()
            if not site_model:
                site_model = SiteModel(code=row["site_code"], name=row["site_name"])
                self.session.add(site_model)
                await self.session.flush()

            # b. Resolver o Crear Centro de Costo dinámicamente
            cc_res = await self.session.execute(
                select(CostCenterModel).where(CostCenterModel.code == row["cost_center_code"])
            )
            cc_model = cc_res.scalar_one_or_none()
            if not cc_model:
                cc_model = CostCenterModel(code=row["cost_center_code"], name=row["cost_center_name"])
                self.session.add(cc_model)
                await self.session.flush()

            # c. Resolver tecnología
            tech_id = None
            if row["technology"]:
                tech_res = await self.session.execute(
                    select(MasterCatalogModel).where(
                        MasterCatalogModel.domain == "TECHNOLOGY",
                        MasterCatalogModel.code == row["technology"].upper().strip()
                    )
                )
                tech_model = tech_res.scalar_one_or_none()
                if tech_model:
                    tech_id = tech_model.id

            # d. Crear TelecomLine (automáticamente hereda y crea el Asset base)
            telecom_line = TelecomLineModel(
                tenant_id=tenant_id,
                site_id=site_model.id,
                cost_center_id=cc_model.id,
                status="ACTIVO",
                service_id=row["service_id"],
                provider=row["provider"],
                technology_id=tech_id,
                monthly_cost=row["monthly_cost"]
            )
            self.session.add(telecom_line)
            success_count += 1

        # 4. Actualizar contadores del trabajo y estado de sesión
        import_job.rows_success = success_count
        import_job.rows_error = error_count
        import_session.status = "PROCESADO" if error_count == 0 else "PROCESADO_CON_ERRORES"
        if success_count == 0 and total_rows > 0:
            import_session.status = "ERROR"

        # Guardar todos los cambios transaccionalmente
        await self.session.commit()
        await self.session.refresh(import_job)

        # 5. Mapear respuesta DTO
        result_errors = [
            ImportErrorDTO(
                row_number=err.row_number,
                column_name=err.column_name,
                error_message=err.error_message
            )
            for err in import_job.errors
        ]

        logger.info(
            f"BulkImportInventoryUseCase | Finished | Session ID={import_session.id} | "
            f"Success={success_count} | Errors={error_count}"
        )

        return BulkImportResultDTO(
            session_id=import_session.id,
            status=import_session.status,
            rows_total=total_rows,
            rows_success=success_count,
            rows_error=error_count,
            errors=result_errors
        )
