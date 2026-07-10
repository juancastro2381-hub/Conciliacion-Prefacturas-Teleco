"""
Inventory Endpoints — Carga masiva de inventario.
"""
import logging
import os
import uuid
import shutil
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from src.application.use_cases.comparisons.bulk_import_inventory import BulkImportInventoryUseCase
from src.presentation.api.dependencies import get_bulk_import_inventory_use_case
from src.presentation.schemas.import_inventory_schema import BulkImportResultResponse

logger = logging.getLogger(__name__)

inventory_router = APIRouter(prefix="/inventory", tags=["Inventario"])


@inventory_router.post(
    "/import",
    response_model=BulkImportResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Carga masiva de inventario",
    description="Carga y procesa un archivo Excel (.xlsx) para poblar el Inventario Maestro de activos.",
)
async def import_inventory(
    file: UploadFile = File(..., description="Archivo Excel de inventario (.xlsx)"),
    use_case: BulkImportInventoryUseCase = Depends(get_bulk_import_inventory_use_case),
) -> BulkImportResultResponse:
    # Validar extensión del archivo
    if not file.filename.endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato de archivo no válido. Debe ser un libro de Excel (.xlsx)."
        )

    # Crear directorio temporal si no existe
    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)
    temp_file_path = os.path.join(temp_dir, f"import_{uuid.uuid4().hex}_{file.filename}")

    try:
        # Guardar archivo UploadFile localmente
        with open(temp_file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        # Ejecutar caso de uso con un tenant_id por defecto (multi-tenant preparado para el futuro)
        default_tenant_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
        result = await use_case.execute(
            tenant_id=default_tenant_id,
            file_name=file.filename,
            file_path=temp_file_path
        )
        return BulkImportResultResponse.model_validate(result)

    except Exception as e:
        logger.error(f"import_inventory | Error in bulk import: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno durante la carga masiva: {str(e)}"
        )

    finally:
        # Asegurar remoción del archivo temporal
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except Exception as cleanup_err:
                logger.warning(f"import_inventory | Failed to delete temp file {temp_file_path}: {cleanup_err}")
