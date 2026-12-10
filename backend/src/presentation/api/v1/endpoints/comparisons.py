"""
Comparisons Endpoints — CRUD básico Fase 1.

GET    /api/v1/comparisons          → Listar (paginado, sin eliminados)
POST   /api/v1/comparisons          → Crear (estado BORRADOR)
GET    /api/v1/comparisons/{id}     → Obtener por ID (404 si eliminado)
DELETE /api/v1/comparisons/{id}     → Soft delete (204 o 404)
"""
import logging
import os
import shutil
import tempfile
from typing import NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from src.application.use_cases.comparisons.create_comparison import CreateComparisonUseCase
from src.application.use_cases.comparisons.delete_comparison import DeleteComparisonUseCase
from src.application.use_cases.comparisons.get_comparison import GetComparisonUseCase
from src.application.use_cases.comparisons.get_dashboard_summary import GetDashboardSummaryUseCase
from src.application.use_cases.comparisons.list_comparisons import ListComparisonsUseCase
from src.application.dtos.comparison_dto import CreateComparisonDTO
from src.domain.exceptions.revalidation_exceptions import ComparisonLifecycleLockError
from src.domain.services.period_governance import (
    DuplicateActiveComparisonError,
    PeriodValidationError,
    derive_previous_month,
)
from src.presentation.api.dependencies import (
    get_comparison_use_case,
    get_create_comparison_use_case,
    get_dashboard_summary_use_case,
    get_delete_comparison_use_case,
    get_list_comparisons_use_case,
)
from src.presentation.schemas.comparison_schema import (
    ComparisonCreate,
    ComparisonResponse,
    DashboardSummaryResponse,
    PaginatedComparisonResponse,
)

logger = logging.getLogger(__name__)

comparisons_router = APIRouter(prefix="/comparisons", tags=["Comparaciones"])


def _raise_lifecycle_conflict(exc: ComparisonLifecycleLockError) -> NoReturn:
    """Serializa errores autoritativos de bloqueo del ciclo de vida como HTTP 409 Conflict."""
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "error_code": exc.error_code,
            "message": exc.message,
            "comparison_id": exc.comparison_id,
            "status": exc.current_status,
            "operation": exc.operation,
        },
    )


# ------------------------------------------------------------------ #
#  GET /comparisons — Listar comparaciones activas                     #
# ------------------------------------------------------------------ #

@comparisons_router.get(
    "",
    response_model=PaginatedComparisonResponse,
    summary="Listar comparaciones",
    description="Retorna la lista paginada de comparaciones activas (sin eliminadas).",
)
async def list_comparisons(
    page: int = Query(default=1, ge=1, description="Número de página"),
    size: int = Query(default=20, ge=1, le=500, description="Registros por página"),
    include_results: bool = Query(
        default=True,
        description="Si es False, difiere el blob 'results' en consulta SQL para listados ligeros.",
    ),
    use_case: ListComparisonsUseCase = Depends(get_list_comparisons_use_case),
) -> PaginatedComparisonResponse:
    result = await use_case.execute(page=page, size=size, include_results=include_results)
    return PaginatedComparisonResponse(
        items=[ComparisonResponse.model_validate(item.__dict__) for item in result.items],
        total=result.total,
        page=result.page,
        size=result.size,
        pages=result.pages,
    )


@comparisons_router.get(
    "/dashboard-summary",
    response_model=DashboardSummaryResponse,
    summary="Resumen agregado del Centro de Control",
    description="Retorna KPIs globales y resumen por servicio en una única consulta sin N+1 ni blobs de trazabilidad.",
)
async def get_dashboard_summary(
    use_case: GetDashboardSummaryUseCase = Depends(get_dashboard_summary_use_case),
) -> DashboardSummaryResponse:
    summary = await use_case.execute()
    return DashboardSummaryResponse.model_validate(summary)


# ------------------------------------------------------------------ #
#  POST /comparisons — Crear comparación                               #
# ------------------------------------------------------------------ #

@comparisons_router.post(
    "",
    response_model=ComparisonResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear comparación",
    description="Crea una nueva comparación en estado BORRADOR.",
)
async def create_comparison(
    payload: ComparisonCreate,
    use_case: CreateComparisonUseCase = Depends(get_create_comparison_use_case),
) -> ComparisonResponse:
    month_previous = payload.month_previous or derive_previous_month(payload.month_current)
    dto = CreateComparisonDTO(
        name=payload.name,
        provider=payload.provider,
        month_previous=month_previous,
        month_current=payload.month_current,
    )
    try:
        result = await use_case.execute(dto)
        return ComparisonResponse.model_validate(result.__dict__)
    except PeriodValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "INVALID_COMPARISON_PERIOD",
                "message": str(exc),
            },
        ) from exc
    except DuplicateActiveComparisonError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_code": "DUPLICATE_ACTIVE_COMPARISON",
                "message": str(exc),
                "existing_comparison_id": exc.existing_comparison_id,
                "existing_name": exc.existing_name,
                "provider": exc.provider,
                "month_previous": exc.month_previous.isoformat(),
                "month_current": exc.month_current.isoformat(),
                "existing_status": exc.existing_status,
            },
        ) from exc


# ------------------------------------------------------------------ #
#  GET /comparisons/{id} — Obtener por ID                              #
# ------------------------------------------------------------------ #

@comparisons_router.get(
    "/{comparison_id}",
    response_model=ComparisonResponse,
    summary="Obtener comparación",
    description="Obtiene una comparación por su ID. Retorna 404 si no existe o fue eliminada.",
)
async def get_comparison(
    comparison_id: UUID,
    use_case: GetComparisonUseCase = Depends(get_comparison_use_case),
) -> ComparisonResponse:
    result = await use_case.execute(comparison_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comparación {comparison_id} no encontrada o fue eliminada.",
        )
    return ComparisonResponse.model_validate(result.__dict__)


# ------------------------------------------------------------------ #
#  DELETE /comparisons/{id} — Soft delete                              #
# ------------------------------------------------------------------ #

@comparisons_router.delete(
    "/{comparison_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar comparación (soft delete)",
    description="Marca la comparación como eliminada. No elimina físicamente el registro.",
)
async def delete_comparison(
    comparison_id: UUID,
    use_case: DeleteComparisonUseCase = Depends(get_delete_comparison_use_case),
) -> None:
    try:
        deleted = await use_case.execute(comparison_id)
    except ComparisonLifecycleLockError as e:
        _raise_lifecycle_conflict(e)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comparación {comparison_id} no encontrada o ya fue eliminada.",
        )


# ------------------------------------------------------------------ #
#  POST /comparisons/{id}/snapshots — Crear snapshot de inventario    #
# ------------------------------------------------------------------ #

from src.application.dtos.inventory_snapshot_dto import CreateInventorySnapshotDTO
from src.presentation.schemas.inventory_snapshot_schema import (
    InventorySnapshotCreate,
    InventorySnapshotResponse,
)
from src.presentation.api.dependencies import get_create_inventory_snapshot_use_case
from src.application.use_cases.comparisons.create_inventory_snapshot import CreateInventorySnapshotUseCase


@comparisons_router.post(
    "/{comparison_id}/snapshots",
    response_model=InventorySnapshotResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear snapshot del inventario",
    description="Congela y asocia el inventario activo de líneas actual a la comparación.",
)
async def create_inventory_snapshot(
    comparison_id: UUID,
    payload: InventorySnapshotCreate,
    use_case: CreateInventorySnapshotUseCase = Depends(get_create_inventory_snapshot_use_case),
) -> InventorySnapshotResponse:
    try:
        dto = CreateInventorySnapshotDTO(
            comparison_id=comparison_id,
            snapshot_name=payload.snapshot_name,
        )
        result = await use_case.execute(dto)
        return InventorySnapshotResponse.model_validate(result)
    except ComparisonLifecycleLockError as e:
        _raise_lifecycle_conflict(e)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# ------------------------------------------------------------------ #
#  POST /comparisons/{id}/files — Cargar archivo de comparación      #
# ------------------------------------------------------------------ #

from src.presentation.schemas.comparison_schema import UploadedFileResponse
from src.presentation.api.dependencies import get_upload_comparison_file_use_case
from src.application.use_cases.comparisons.upload_comparison_file import UploadComparisonFileUseCase
from src.domain.services.document_validation import DocumentValidationError
from src.infrastructure.config.settings import settings

XLSX_CANONICAL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@comparisons_router.post(
    "/{comparison_id}/files",
    response_model=UploadedFileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cargar archivo para la comparación",
    description="Carga una prefactura o backup para asociarlo al proceso de conciliación.",
)
async def upload_comparison_file(
    comparison_id: UUID,
    file_type: str = Query(..., description="Tipo de archivo: PREFACTURA_PREV | PREFACTURA_CURR | BACKUP_JD"),
    file: UploadFile = File(..., description="Archivo Excel (.xlsx)"),
    use_case: UploadComparisonFileUseCase = Depends(get_upload_comparison_file_use_case),
) -> UploadedFileResponse:
    safe_filename = os.path.basename(file.filename or "")
    if not safe_filename.endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato de archivo no válido. Debe ser un libro de Excel (.xlsx)."
        )

    # Validar tipo de archivo
    valid_types = ["PREFACTURA_PREV", "PREFACTURA_CURR", "BACKUP_JD"]
    if file_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipo de archivo '{file_type}' no válido. Valores permitidos: {', '.join(valid_types)}"
        )

    # Ruta destino autoritativa (no se crea directorio ni se toca disco antes de validar ciclo de vida)
    upload_dir = os.path.join("uploaded_files", str(comparison_id))
    file_path = os.path.join(upload_dir, f"{file_type}_{safe_filename}")
    staging_fd, staging_path = tempfile.mkstemp(prefix="teleco_stage_", suffix=".xlsx")

    try:
        # Guardar carga en archivo temporal aislado respetando límite máximo configurable
        max_bytes = settings.max_upload_size_bytes
        total_written = 0
        with os.fdopen(staging_fd, "wb") as tmp_f:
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
                tmp_f.write(chunk)

        if total_written == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo cargado está vacío (0 bytes).",
            )

        file_size = os.path.getsize(staging_path)

        result = await use_case.execute(
            comparison_id=comparison_id,
            file_type=file_type,
            file_name=safe_filename,
            file_path=file_path,
            file_size=file_size,
            staging_file_path=staging_path,
            mime_type=XLSX_CANONICAL_MIME,
            validate_document=True,
        )
        return UploadedFileResponse.model_validate(result)

    except HTTPException:
        raise
    except ComparisonLifecycleLockError as e:
        _raise_lifecycle_conflict(e)
    except DocumentValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error_code": e.error_code,
                "message": e.message,
                "details": e.details,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception:
        logger.exception("upload_comparison_file | Error inesperado al guardar archivo")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno al guardar el archivo.",
        )
    finally:
        if staging_path and os.path.exists(staging_path):
            try:
                os.remove(staging_path)
            except Exception as cleanup_err:
                logger.warning(f"upload_comparison_file | Failed to remove staging file {staging_path}: {cleanup_err}")


# ------------------------------------------------------------------ #
#  POST /comparisons/{id}/calculate — Ejecutar motor de conciliación  #
# ------------------------------------------------------------------ #

from src.presentation.api.dependencies import get_calculate_comparison_use_case
from src.application.use_cases.comparisons.calculate_comparison import CalculateComparisonUseCase


@comparisons_router.post(
    "/{comparison_id}/calculate",
    response_model=ComparisonResponse,
    status_code=status.HTTP_200_OK,
    summary="Ejecutar motor matemático de conciliación",
    description="Dispara los prorrateos y clasificaciones de novedades sobre los archivos cargados.",
)
async def calculate_comparison(
    comparison_id: UUID,
    use_case: CalculateComparisonUseCase = Depends(get_calculate_comparison_use_case),
) -> ComparisonResponse:
    try:
        result = await use_case.execute(comparison_id)
        # Convert dictionary to schema manually as Pydantic models require exact attribute or dict layout
        return ComparisonResponse.model_validate(result)
    except ComparisonLifecycleLockError as e:
        _raise_lifecycle_conflict(e)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception:
        logger.exception(f"calculate_comparison | Falla crítica en comparación {comparison_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno en el motor de conciliación.",
        )

# ------------------------------------------------------------------ #
#  GET /comparisons/{id}/export — Exportar reporte Excel conciliado   #
# ------------------------------------------------------------------ #

from fastapi.responses import StreamingResponse
from src.presentation.api.dependencies import get_export_conciliation_use_case
from src.application.use_cases.comparisons.export_conciliation import ExportConciliationUseCase


def _sanitize_content_disposition_filename(raw_name: str, fallback: str = "archivo.xlsx") -> str:
    """Sanea el nombre de archivo para evitar inyección de cabeceras Content-Disposition."""
    base = os.path.basename((raw_name or "").replace("\\", "/"))
    cleaned = "".join(
        ch for ch in base if ch.isprintable() and ch not in ('"', "'", ";", "\r", "\n", "/", "\\")
    ).strip()
    return cleaned or fallback


@comparisons_router.get(
    "/{comparison_id}/export",
    summary="Exportar reporte de conciliación en Excel",
    description="Descarga el Excel homologado al del analista con fórmulas y formato completo.",
)
async def export_comparison(
    comparison_id: UUID,
    use_case: ExportConciliationUseCase = Depends(get_export_conciliation_use_case),
) -> StreamingResponse:
    try:
        file_stream, filename = await use_case.execute(comparison_id)
        safe_filename = _sanitize_content_disposition_filename(filename, "Resultado_Conciliacion.xlsx")
        headers = {
            "Content-Disposition": f'attachment; filename="{safe_filename}"'
        }
        return StreamingResponse(
            file_stream,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers=headers
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception:
        logger.exception(f"export_comparison | Error exportando comparación {comparison_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno al generar la exportación Excel.",
        )

# ------------------------------------------------------------------ #
#  GET /comparisons/{id}/files/{file_type} — Descargar archivo cargado#
# ------------------------------------------------------------------ #
from fastapi.responses import FileResponse

@comparisons_router.get(
    "/{comparison_id}/files/{file_type}",
    summary="Descargar archivo cargado de comparación",
    description="Descarga el archivo Excel de entrada cargado en el proceso.",
)
async def download_comparison_file(
    comparison_id: UUID,
    file_type: str,
) -> FileResponse:
    # Validar tipo de archivo
    valid_types = ["PREFACTURA_PREV", "PREFACTURA_CURR", "BACKUP_JD"]
    if file_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipo de archivo '{file_type}' no válido."
        )

    base_dir = os.path.abspath("uploaded_files")
    upload_dir = os.path.abspath(os.path.join(base_dir, str(comparison_id)))
    if os.path.commonpath([base_dir, upload_dir]) != base_dir or not os.path.isdir(upload_dir):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Directorio de archivos no encontrado para esta comparación."
        )

    # Buscar el archivo en disco que comience por el tipo de archivo dentro de upload_dir
    prefix = f"{file_type}_"
    target_file = None
    original_name = None
    for f in sorted(os.listdir(upload_dir)):
        if f.startswith(prefix):
            candidate = os.path.abspath(os.path.join(upload_dir, f))
            if os.path.commonpath([upload_dir, candidate]) != upload_dir or os.path.islink(candidate):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Ruta de archivo fuera del directorio permitido.",
                )
            if os.path.isfile(candidate):
                target_file = candidate
                original_name = f[len(prefix):]
                break

    if not target_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Archivo de tipo '{file_type}' no encontrado."
        )

    safe_name = _sanitize_content_disposition_filename(original_name or f"{file_type}.xlsx", f"{file_type}.xlsx")
    return FileResponse(
        path=target_file,
        filename=safe_name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )

