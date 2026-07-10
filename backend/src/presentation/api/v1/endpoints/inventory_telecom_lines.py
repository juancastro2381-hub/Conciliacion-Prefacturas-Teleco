"""
Inventory TelecomLines Endpoints — Gestión de activos individuales de inventario.
"""
import logging
from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.presentation.schemas.telecom_line_schema import (
    TelecomLineCreate,
    TelecomLineUpdate,
    TelecomLineResponse,
    PaginatedTelecomLineResponse,
)
from src.presentation.api.dependencies import (
    get_create_telecom_line_use_case,
    get_get_telecom_line_use_case,
    get_update_telecom_line_use_case,
    get_delete_telecom_line_use_case,
    get_list_telecom_lines_use_case,
)
from src.application.use_cases.inventory.create_telecom_line import CreateTelecomLineUseCase
from src.application.use_cases.inventory.get_telecom_line import GetTelecomLineUseCase
from src.application.use_cases.inventory.update_telecom_line import UpdateTelecomLineUseCase
from src.application.use_cases.inventory.delete_telecom_line import DeleteTelecomLineUseCase
from src.application.use_cases.inventory.list_telecom_lines import ListTelecomLinesUseCase

logger = logging.getLogger(__name__)

telecom_lines_router = APIRouter(prefix="/inventory/telecom-lines", tags=["Inventario - Telecom Lines"])


@telecom_lines_router.post(
    "/",
    response_model=TelecomLineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un activo de inventario",
    description="Registra una nueva línea de telecomunicaciones de forma manual.",
)
async def create_telecom_line(
    payload: TelecomLineCreate,
    use_case: CreateTelecomLineUseCase = Depends(get_create_telecom_line_use_case),
) -> TelecomLineResponse:
    try:
        # Default tenant ID for multi-tenant compliance
        default_tenant_id = UUID("00000000-0000-0000-0000-000000000000")
        result = await use_case.execute(default_tenant_id, payload)
        return TelecomLineResponse.model_validate(result)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@telecom_lines_router.get(
    "/",
    response_model=PaginatedTelecomLineResponse,
    status_code=status.HTTP_200_OK,
    summary="Listar activos de inventario",
    description="Retorna el inventario de líneas de telecomunicaciones activas de manera paginada y filtrada.",
)
async def list_telecom_lines(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(20, ge=1, le=100, description="Tamaño de página"),
    provider: Optional[str] = Query(None, description="Filtrar por proveedor"),
    status_val: Optional[str] = Query(None, alias="status", description="Filtrar por estado (e.g. ACTIVO)"),
    q: Optional[str] = Query(None, description="Búsqueda libre por ID de servicio"),
    use_case: ListTelecomLinesUseCase = Depends(get_list_telecom_lines_use_case),
) -> PaginatedTelecomLineResponse:
    items, total, p, s, pages = await use_case.execute(
        page=page,
        size=size,
        provider=provider,
        status=status_val,
        q=q
    )
    return PaginatedTelecomLineResponse(
        items=[TelecomLineResponse.model_validate(item) for item in items],
        total=total,
        page=p,
        size=s,
        pages=pages,
    )


@telecom_lines_router.get(
    "/{id}",
    response_model=TelecomLineResponse,
    status_code=status.HTTP_200_OK,
    summary="Consultar un activo de inventario",
    description="Recupera el detalle de un activo de telecomunicaciones por su UUID.",
)
async def get_telecom_line(
    id: UUID,
    use_case: GetTelecomLineUseCase = Depends(get_get_telecom_line_use_case),
) -> TelecomLineResponse:
    result = await use_case.execute(id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Línea de telecomunicación {id} no encontrada.",
        )
    return TelecomLineResponse.model_validate(result)


@telecom_lines_router.put(
    "/{id}",
    response_model=TelecomLineResponse,
    status_code=status.HTTP_200_OK,
    summary="Actualizar un activo de inventario",
    description="Modifica selectivamente las propiedades de una línea de telecomunicaciones.",
)
async def update_telecom_line(
    id: UUID,
    payload: TelecomLineUpdate,
    use_case: UpdateTelecomLineUseCase = Depends(get_update_telecom_line_use_case),
) -> TelecomLineResponse:
    result = await use_case.execute(id, payload)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Línea de telecomunicación {id} no encontrada o ya fue dada de baja.",
        )
    return TelecomLineResponse.model_validate(result)


@telecom_lines_router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Dar de baja un activo de inventario",
    description="Realiza la baja lógica (Soft Delete) de una línea de telecomunicaciones.",
)
async def delete_telecom_line(
    id: UUID,
    use_case: DeleteTelecomLineUseCase = Depends(get_delete_telecom_line_use_case),
):
    success = await use_case.execute(id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Línea de telecomunicación {id} no encontrada o ya fue eliminada.",
        )
    return status.HTTP_204_NO_CONTENT
