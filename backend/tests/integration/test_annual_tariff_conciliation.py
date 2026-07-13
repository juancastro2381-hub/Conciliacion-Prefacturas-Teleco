import pytest
import datetime
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.calculation_engine import calculate_conciliation_for_provider

@pytest.mark.asyncio
async def test_annual_tariff_crossover_calculation():
    # Simulamos datos de entrada para una infraestructura 'DATOS'
    # prev = Diciembre (tarifa = 100)
    # curr = Enero (tarifa = 110)
    # allowed_rate = 10% (0.10)
    
    prefactura_prev_services = [
        {"infraestructura": "DATOS", "contraprestacion": 100.0, "total_55": 55.0}
    ]
    prefactura_curr_services = [
        {"infraestructura": "DATOS", "contraprestacion": 110.0, "total_55": 60.5}
    ]
    
    prefactura_prev_details = [
        {"marquilla": "MQ01", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "COLUMBUS", "total_55": 55.0}
    ]
    prefactura_curr_details = [
        {"marquilla": "MQ01", "descripcion_servicio": "LAZUS_DATOS", "nombre_operador": "COLUMBUS", "total_55": 60.5}
    ]
    
    # Backup sin novedades físicas (servicio continuo)
    backup_records = [
        {
            "marquilla": "MQ01",
            "descripcion_servicio": "LAZUS_DATOS",
            "nombre_operador": "COLUMBUS",
            "novedad": "Vigente",
            "dias_facturacion": 30,
            "valor_total_servicio": 60.5,
            "fecha_inicio_servicio": datetime.date(2025, 6, 1)
        }
    ]
    
    # Mes actual: Enero 2026 (mes_anterior = Diciembre 2025)
    month_current = datetime.date(2026, 1, 1)
    
    # Caso 1: allowed_rate = 0.10 (10% autorizado, variación real es 5.5 / 55 = 10%)
    res1 = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prefactura_prev_services,
        prefactura_curr_services=prefactura_curr_services,
        prefactura_prev_details=prefactura_prev_details,
        prefactura_curr_details=prefactura_curr_details,
        backup_records=backup_records,
        month_current=month_current,
        allowed_rate=0.10
    )
    
    datos_res1 = res1.get("DATOS", {})
    assert datos_res1.get("status") == "PASS"
    assert datos_res1.get("ajuste_tarifario_anual") == 5.5 # (60.5 - 55.0 = 5.5)
    assert datos_res1.get("resultado_final") == 5.5
    assert datos_res1.get("diferencia") == 5.5
    
    # Caso 2: allowed_rate = 0.05 (5% autorizado, variación real es 10% -> supera, debe limitar y dar FAIL)
    res2 = calculate_conciliation_for_provider(
        provider=ProviderEnum.CW,
        prefactura_prev_services=prefactura_prev_services,
        prefactura_curr_services=prefactura_curr_services,
        prefactura_prev_details=prefactura_prev_details,
        prefactura_curr_details=prefactura_curr_details,
        backup_records=backup_records,
        month_current=month_current,
        allowed_rate=0.05
    )
    
    datos_res2 = res2.get("DATOS", {})
    assert datos_res2.get("status") == "FAIL" # Excede la tasa permitida
    assert datos_res2.get("ajuste_tarifario_anual") == 2.75 # Limita al 5% (55 * 0.05)
