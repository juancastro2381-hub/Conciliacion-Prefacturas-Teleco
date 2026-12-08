"""
Inventory Endpoints — Carga masiva de inventario.
"""
import logging
import os
import tempfile
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from src.application.use_cases.comparisons.bulk_import_inventory import BulkImportInventoryUseCase
from src.domain.services.document_validation import DocumentValidationError, DocumentValidationService
from src.infrastructure.config.settings import settings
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
    safe_filename = os.path.basename(file.filename or "")
    if not safe_filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato de archivo no válido. Debe ser un libro de Excel (.xlsx)."
        )

    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)
    temp_fd, temp_file_path = tempfile.mkstemp(dir=temp_dir, prefix="import_", suffix=".xlsx")

    try:
        max_bytes = settings.max_upload_size_bytes
        total_written = 0
        with os.fdopen(temp_fd, "wb") as f:
            while True:
                chunk = file.file.read(64 * 1024)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail={
                            "error_code": "FILE_TOO_LARGE",
                            "message": f"El archivo excede el límite máximo permitido de {settings.MAX_UPLOAD_SIZE_MB} MB.",
                            "max_bytes": max_bytes,
                        },
                    )
                f.write(chunk)

        DocumentValidationService.validate_xlsx_container(
            file_path=temp_file_path,
            max_upload_bytes=max_bytes,
            max_uncompressed_bytes=settings.max_xlsx_uncompressed_bytes,
        )

        # Ejecutar caso de uso con un tenant_id por defecto (multi-tenant preparado para el futuro)
        default_tenant_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
        result = await use_case.execute(
            tenant_id=default_tenant_id,
            file_name=safe_filename,
            file_path=temp_file_path
        )
        return BulkImportResultResponse.model_validate(result)

    except HTTPException:
        raise
    except DocumentValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error_code": e.error_code,
                "message": e.message,
                "details": e.details,
            },
        )
    except Exception as e:
        logger.error(f"import_inventory | Error in bulk import: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno durante la carga masiva de inventario."
        )

    finally:
        # Asegurar remoción del archivo temporal
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except Exception as cleanup_err:
                logger.warning(f"import_inventory | Failed to delete temp file {temp_file_path}: {cleanup_err}")
