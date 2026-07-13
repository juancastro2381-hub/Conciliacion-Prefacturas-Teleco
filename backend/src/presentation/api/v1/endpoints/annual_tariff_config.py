"""
Endpoints API v1 — Configuraciones de Tarifas Anuales.
CRUD de configuraciones tarifarias.
"""
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from src.domain.entities.annual_tariff_config import AnnualTariffConfig
from src.domain.enums.provider_enum import ProviderEnum
from src.infrastructure.repositories.annual_tariff_config_repository_impl import AnnualTariffConfigRepositoryImpl
from src.presentation.api.dependencies import get_annual_tariff_config_repository
from src.presentation.schemas.annual_tariff_config_schema import (
    AnnualTariffConfigCreate,
    AnnualTariffConfigResponse,
    AnnualTariffConfigUpdate,
)

router = APIRouter(prefix="/annual-tariff-configs", tags=["Configuraciones Tarifarias Anuales"])

@router.post(
    "",
    response_model=AnnualTariffConfigResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear configuración tarifaria"
)
async def create_config(
    payload: AnnualTariffConfigCreate,
    repo: AnnualTariffConfigRepositoryImpl = Depends(get_annual_tariff_config_repository)
):
    """Crea una nueva configuración anual de ajuste de tarifa para un proveedor y año específicos."""
    existing = await repo.get_by_provider_and_year(payload.provider, payload.year)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ya existe una configuración configurada para {payload.provider.value} en el año {payload.year}"
        )
    
    entity = AnnualTariffConfig(
        provider=payload.provider,
        year=payload.year,
        annual_adjustment_rate=payload.annual_adjustment_rate,
        effective_from=payload.effective_from,
        description=payload.description
    )
    return await repo.create(entity)

@router.get(
    "",
    response_model=list[AnnualTariffConfigResponse],
    summary="Listar configuraciones tarifarias"
)
async def list_configs(
    skip: int = 0,
    limit: int = 100,
    repo: AnnualTariffConfigRepositoryImpl = Depends(get_annual_tariff_config_repository)
):
    """Retorna una lista de todas las configuraciones tarifarias ordenadas por año."""
    return await repo.list_all(skip=skip, limit=limit)

@router.get(
    "/{id}",
    response_model=AnnualTariffConfigResponse,
    summary="Obtener configuración por ID"
)
async def get_config(
    id: UUID,
    repo: AnnualTariffConfigRepositoryImpl = Depends(get_annual_tariff_config_repository)
):
    """Busca y retorna una configuración tarifaria específica por su UUID."""
    config = await repo.get_by_id(id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró configuración tarifaria con id {id}"
        )
    return config

@router.put(
    "/{id}",
    response_model=AnnualTariffConfigResponse,
    summary="Actualizar configuración tarifaria"
)
async def update_config(
    id: UUID,
    payload: AnnualTariffConfigUpdate,
    repo: AnnualTariffConfigRepositoryImpl = Depends(get_annual_tariff_config_repository)
):
    """Actualiza los campos de una configuración tarifaria anual específica."""
    config = await repo.get_by_id(id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró configuración tarifaria con id {id}"
        )
    
    if payload.annual_adjustment_rate is not None:
        config.annual_adjustment_rate = payload.annual_adjustment_rate
    if payload.effective_from is not None:
        config.effective_from = payload.effective_from
    if payload.description is not None:
        config.description = payload.description
        
    return await repo.update(config)

@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar configuración tarifaria"
)
async def delete_config(
    id: UUID,
    repo: AnnualTariffConfigRepositoryImpl = Depends(get_annual_tariff_config_repository)
):
    """Elimina permanentemente una configuración tarifaria específica por su UUID."""
    success = await repo.delete(id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró configuración tarifaria con id {id}"
        )
    return None
