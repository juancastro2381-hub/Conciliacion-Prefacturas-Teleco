"""
Router v1 — Agrega todos los routers de la API v1.
"""
from fastapi import APIRouter

from src.presentation.api.v1.endpoints.comparisons import comparisons_router
from src.presentation.api.v1.endpoints.inventory import inventory_router
from src.presentation.api.v1.endpoints.inventory_telecom_lines import telecom_lines_router
from src.presentation.api.v1.endpoints.annual_tariff_config import router as annual_tariff_config_router

api_v1_router = APIRouter()

api_v1_router.include_router(comparisons_router)
api_v1_router.include_router(inventory_router)
api_v1_router.include_router(telecom_lines_router)
api_v1_router.include_router(annual_tariff_config_router)
