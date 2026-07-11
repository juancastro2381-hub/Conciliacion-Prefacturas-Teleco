"""
Motor de Conciliación y Cálculo Matemático de Doble Mes.
Implementa las fórmulas RN-08 a RN-16 para validar la conciliación.
"""
import datetime
import math
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import parse_prefactura_summary, parse_backup_jd, parse_prefactura_detail, excel_date_to_date, normalize_name
from src.domain.services.novedades_classifier import classify_provider, classify_novedad


def map_infrastructure_type(provider: ProviderEnum, backup_desc: str) -> str:
    """
    Normaliza y mapea la descripción del servicio del Backup a los nombres
    de infraestructura de las prefacturas.
    """
    desc = backup_desc.upper()
    if provider == ProviderEnum.CLARO_FIJO:
        if "DATOS" in desc:
            return "SERVICIO DE DATOS"
        if "VOZ" in desc:
            return "SERVICIO DE VOZ"
        if "MIXTO" in desc:
            return "SERVICIO MIXTO (VOZ - DATOS)"
        if "VIDEO" in desc:
            return "SERVICIO DE VIDEO"
        if "INTERWAN" in desc:
            return "SERVICIO DE INTERWAN"
        if "PUERTO" in desc:
            return "SERVICIO DE PUERTO ÓPTICO"
        if "RACK" in desc:
            return "42 UNIDADES DE RACK"
        if "FIBRA" in desc and "TV" in desc:
            return "FIBRA ÓPTICA TV"
        if "FIBRA" in desc:
            return "FIBRA ÓPTICA"
    elif provider == ProviderEnum.CW:
        if "DATOS" in desc:
            return "DATOS"
        if "INTERWAN" in desc:
            return "INTERWAN"
        if "VIDEO" in desc:
            return "VIDEO"
        if "VOZ" in desc:
            return "VOZ"
        if "MIXTO" in desc:
            return "MIXTO"
        if "PUERTO" in desc:
            return "SERVICIO DE PUERTO ÓPTICO"
        if "RACK" in desc:
            return "7 UNIDADES DE RACK"
        if "FIBRA" in desc:
            return "FIBRA ÓPTICA"
    elif provider == ProviderEnum.MOVISTAR_FIJO:
        if "DATOS" in desc:
            return "SERVICIO DE DATOS"
        if "INTERWAN" in desc:
            return "SERVICIO DE INTERWAN"
        if "VIDEO" in desc:
            return "SERVICIO DE VIDEO"
        if "VOZ" in desc:
            return "SERVICIO DE VOZ"
        if "MIXTO" in desc:
            return "SERVICIO MIXTO (VOZ - DATOS)"
        if "RACK" in desc:
            if "21" in desc:
                return "21 UNIDADES DE RACK"
            if "42" in desc:
                return "42 UNIDADES DE RACK"
            return "7 UNIDADES DE RACK"
    elif provider == ProviderEnum.UFINET:
        if "DATOS" in desc:
            return "SERVICIO DE DATOS"
        if "INTERWAN" in desc:
            return "SERVICIO DE INTERWAN"
        if "VIDEO" in desc:
            return "SERVICIO DE VIDEO"
        if "VOZ" in desc:
            return "SERVICIO DE VOZ"
        if "RACK" in desc:
            return "42 UNIDADES DE RACK"
            
    return backup_desc


def get_defined_services_for_provider(provider: ProviderEnum) -> list[str]:
    """Retorna la lista completa de servicios (catálogo) definidos para cada proveedor."""
    if provider == ProviderEnum.CLARO_FIJO:
        return [
            "SERVICIO DE DATOS",
            "SERVICIO DE VOZ",
            "SERVICIO MIXTO (VOZ - DATOS)",
            "SERVICIO DE VIDEO",
            "SERVICIO DE INTERWAN",
            "SERVICIO DE PUERTO ÓPTICO",
            "42 UNIDADES DE RACK",
            "FIBRA ÓPTICA TV",
            "FIBRA ÓPTICA",
        ]
    elif provider == ProviderEnum.CW:
        return [
            "DATOS",
            "INTERWAN",
            "VIDEO",
            "VOZ",
            "MIXTO",
            "SERVICIO DE PUERTO ÓPTICO",
            "7 UNIDADES DE RACK",
            "FIBRA ÓPTICA",
        ]
    elif provider == ProviderEnum.MOVISTAR_FIJO:
        return [
            "SERVICIO DE DATOS",
            "SERVICIO DE INTERWAN",
            "SERVICIO DE VIDEO",
            "SERVICIO DE VOZ",
            "SERVICIO MIXTO (VOZ - DATOS)",
            "7 UNIDADES DE RACK",
            "21 UNIDADES DE RACK",
            "42 UNIDADES DE RACK",
        ]
    elif provider == ProviderEnum.UFINET:
        return [
            "SERVICIO DE DATOS",
            "SERVICIO DE INTERWAN",
            "SERVICIO DE VIDEO",
            "SERVICIO DE VOZ",
            "42 UNIDADES DE RACK",
        ]
    return []


def calculate_conciliation_for_provider(
    provider: ProviderEnum,
    prefactura_prev_services: list[dict],
    prefactura_curr_services: list[dict],
    prefactura_prev_details: list[dict],
    prefactura_curr_details: list[dict],
    backup_records: list[dict],
    month_current: datetime.date
) -> dict:
    """
    Calcula el resultado de la conciliación de doble mes para un proveedor específico.
    """
    # 1. Obtener las contraprestaciones del mes actual
    contraprestaciones = {}
    prev_totals = {}
    curr_totals = {}

    for s in prefactura_prev_services:
        infra = normalize_name(s["infraestructura"])
        prev_totals[infra] = s["total_55"]

    for s in prefactura_curr_services:
        infra = normalize_name(s["infraestructura"])
        contraprestaciones[infra] = s["contraprestacion"]
        curr_totals[infra] = s["total_55"]

    # Si hay servicios en la prefactura anterior que no están en la actual, tomamos su contraprestación anterior
    for s in prefactura_prev_services:
        infra = normalize_name(s["infraestructura"])
        if infra not in contraprestaciones:
            contraprestaciones[infra] = s["contraprestacion"]

    # 2. Filtrar los registros del backup pertenecientes a este proveedor
    provider_records = []
    for r in backup_records:
        rec_prov = classify_provider(r["descripcion_servicio"], r["nombre_operador"])
        if rec_prov == provider:
            provider_records.append(r)

    # 3. Clasificar los registros del backup del mes actual (Abril)
    # También mapeamos los detalles del mes anterior para comprobar reactivaciones/cambios de tarifa
    prev_details_map = {}
    for d in prefactura_prev_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            infra_key = normalize_name(map_infrastructure_type(provider, d["descripcion_servicio"]))
            key = (d["marquilla"], infra_key)
            prev_details_map[key] = prev_details_map.get(key, 0.0) + d["total_55"]

    curr_details_map = {}
    for d in prefactura_curr_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            infra_key = normalize_name(map_infrastructure_type(provider, d["descripcion_servicio"]))
            key = (d["marquilla"], infra_key)
            curr_details_map[key] = curr_details_map.get(key, 0.0) + d["total_55"]

    nov_curr_by_infra = {}  # infra -> list of records
    reconstructed_prev_activations = {}  # infra -> list of records
    
    for r in provider_records:
        tipo_nov = classify_novedad(r)
        if tipo_nov in ("ACTIVACION", "CANCELACION"):
            infra = normalize_name(map_infrastructure_type(provider, r["descripcion_servicio"]))
            key = (r["marquilla"], infra)
            
            # Si se clasifica como ACTIVACIÓN en el mes actual pero ya venía facturando en el mes anterior:
            # Representa que el servicio ya existía y tuvo un cambio o re-activación.
            # Lo tratamos como una CANCELACIÓN del mes actual para ajustar sus días inactivos,
            # y reconstruimos su ACTIVACIÓN en el mes anterior para cuadrar la historia.
            # IMPORTANTE: Solo hacemos esto si en el mes anterior facturó de forma PARCIAL (menos que el mes completo)
            # y los valores facturados difieren entre ambos meses (evita ruido con mocks de pruebas).
            if tipo_nov == "ACTIVACION" and key in prev_details_map:
                val_prev = prev_details_map[key]
                val_curr = curr_details_map.get(key, 0.0)
                contra = contraprestaciones.get(infra, 0.0)
                full_month_rate = contra * 0.55
                
                if val_prev < full_month_rate - 100 and abs(val_prev - val_curr) > 0.01:
                    tipo_nov = "CANCELACION"
                    r55 = full_month_rate / 30.0
                    
                    if r55 > 0:
                        days_billed_prev = int(round(val_prev / r55))
                        dia_inicio_prev = 30 - days_billed_prev
                    else:
                        dia_inicio_prev = 1
                    
                    if infra not in reconstructed_prev_activations:
                        reconstructed_prev_activations[infra] = []
                        
                    reconstructed_rec = r.copy()
                    reconstructed_rec["tipo_novedad"] = "ACTIVACION"
                    reconstructed_rec["dia_inicio_prev"] = dia_inicio_prev
                    # Establecer la fecha de inicio estimada en el mes anterior
                    prev_month = month_current.month - 1 if month_current.month > 1 else 12
                    prev_year = month_current.year if month_current.month > 1 else month_current.year - 1
                    reconstructed_rec["fecha_inicio_servicio"] = datetime.date(prev_year, prev_month, max(1, min(30, dia_inicio_prev)))
                    reconstructed_prev_activations[infra].append(reconstructed_rec)

            if infra not in nov_curr_by_infra:
                nov_curr_by_infra[infra] = []
            
            r_classified = r.copy()
            r_classified["tipo_novedad"] = tipo_nov
            nov_curr_by_infra[infra].append(r_classified)

    # 4. Clasificar los registros del mes anterior (Marzo) - ACTIVACIONES
    # Buscamos en el backup registros que comenzaron en el mes anterior (Col N) y que siguen activos
    nov_prev_by_infra = {}
    for r in provider_records:
        init_serv: datetime.date = r.get("fecha_inicio_servicio")
        novedad_tecn = r["novedad"]
        days = r["dias_facturacion"]

        if init_serv:
            # Si comenzó el mes anterior y en este mes factura completo (30 días)
            is_prev_month = (init_serv.year == month_current.year and init_serv.month == month_current.month - 1)
            if month_current.month == 1:
                is_prev_month = (init_serv.year == month_current.year - 1 and init_serv.month == 12)

            is_activation_novedad = "VIGENTE" in normalize_name(novedad_tecn)
            
            if is_prev_month and days == 30 and is_activation_novedad:
                infra = normalize_name(map_infrastructure_type(provider, r["descripcion_servicio"]))
                if infra not in nov_prev_by_infra:
                    nov_prev_by_infra[infra] = []
                
                r_classified = r.copy()
                r_classified["tipo_novedad"] = "ACTIVACION"
                # Guardar el día de la fecha de inicio de servicio para multiplicar en el prorrateo de mes anterior
                r_classified["dia_inicio_prev"] = init_serv.day
                nov_prev_by_infra[infra].append(r_classified)

    # Inyectar las activaciones previas reconstruidas sin duplicados
    for infra, recs in reconstructed_prev_activations.items():
        if infra not in nov_prev_by_infra:
            nov_prev_by_infra[infra] = []
        existing_marqs = {x["marquilla"] for x in nov_prev_by_infra[infra]}
        for rec in recs:
            if rec["marquilla"] not in existing_marqs:
                nov_prev_by_infra[infra].append(rec)

    # 5. Detección de CANCELACIONES del mes anterior (Marzo)
    # Marquillas y servicios presentes en prefactura anterior pero NO en la actual
    curr_marquillas = {
        (d["marquilla"], normalize_name(map_infrastructure_type(provider, d["descripcion_servicio"])))
        for d in prefactura_curr_details
        if classify_provider(d["descripcion_servicio"], d["nombre_operador"]) == provider
    }
    
    # Agrupar cancelaciones previas detectadas por infraestructura
    prev_cancelations_detected = {}
    for d in prefactura_prev_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            infra = normalize_name(map_infrastructure_type(provider, d["descripcion_servicio"]))
            if (d["marquilla"], infra) not in curr_marquillas:
                if infra not in prev_cancelations_detected:
                    prev_cancelations_detected[infra] = []
                prev_cancelations_detected[infra].append(d)

    # 6. Realizar el cálculo por tipo de infraestructura
    results = {}
    
    # Consolidar todos los tipos de infraestructura involucrados, incluyendo el catálogo completo del proveedor
    all_infras = set(
        list(prev_totals.keys()) + 
        list(curr_totals.keys()) + 
        list(nov_curr_by_infra.keys()) + 
        list(nov_prev_by_infra.keys()) +
        list(prev_cancelations_detected.keys()) +
        [normalize_name(s) for s in get_defined_services_for_provider(provider)]
    )
    
    for infra in sorted(all_infras):
        c = contraprestaciones.get(infra, 0.0)
        r55 = (c / 30.0) * 0.55

        # --- LADO IZQUIERDO: MES ANTERIOR (Marzo) ---
        prev_novs = nov_prev_by_infra.get(infra, [])
        i_activaciones = []
        i_cancelaciones = []
        
        # Activaciones Marzo
        for rn in prev_novs:
            day = rn.get("dia_inicio_prev", 1)
            val_calc = r55 * 1 * day
            i_activaciones.append({
                "marquilla": rn["marquilla"],
                "dia": day,
                "valor": round(val_calc, 2)
            })

        # Cancelaciones Marzo (detectadas por diferencias de detalle)
        cancelations_prev_list = prev_cancelations_detected.get(infra, [])
        for cd in cancelations_prev_list:
            # Reconstruir el día a partir del valor facturado prorrateado en Marzo
            val_prev_55 = cd["total_55"]
            if r55 > 0:
                day = int(round(val_prev_55 / r55))
            else:
                day = 0
            val_calc = r55 * 1 * day
            i_cancelaciones.append({
                "marquilla": cd["marquilla"],
                "dia": day,
                "valor": round(val_calc, 2)
            })

        # --- LADO DERECHO: MES ACTUAL (Abril) ---
        curr_novs = nov_curr_by_infra.get(infra, [])
        r_activaciones = []
        r_cancelaciones = []

        # Activaciones Abril
        for rn in curr_novs:
            if rn["tipo_novedad"] == "ACTIVACION":
                days = rn["dias_facturacion"]
                val_calc = r55 * 1 * days
                r_activaciones.append({
                    "marquilla": rn["marquilla"],
                    "dias": days,
                    "valor": round(val_calc, 2)
                })
            elif rn["tipo_novedad"] == "CANCELACION":
                # Cancelaciones Abril: multiplican por los días sin facturar en Abril
                days_sin_facturar = 30 - rn["dias_facturacion"]
                val_calc = r55 * 1 * days_sin_facturar
                r_cancelaciones.append({
                    "marquilla": rn["marquilla"],
                    "dias_sin_facturar": days_sin_facturar,
                    "valor": round(val_calc, 2)
                })

        # Sumar los subtotales
        sum_i_act = sum(item["valor"] for item in i_activaciones)
        sum_i_canc = sum(item["valor"] for item in i_cancelaciones)
        i_neto = sum_i_act - sum_i_canc

        sum_r_act = sum(item["valor"] for item in r_activaciones)
        sum_r_canc = sum(item["valor"] for item in r_cancelaciones)
        r_neto = sum_r_act - sum_r_canc

        resultado_final = r_neto + i_neto

        # Totales reales de las prefacturas
        v_prev = prev_totals.get(infra, 0.0)
        v_curr = curr_totals.get(infra, 0.0)
        diferencia = v_curr - v_prev

        # Si hay diferencias de centavos por redondeo de Excel
        is_pass = abs(diferencia - resultado_final) <= 0.05

        results[infra] = {
            "contraprestacion": c,
            "r55": r55,
            "marzo": {
                "activaciones": i_activaciones,
                "cancelaciones": i_cancelaciones,
                "neto": round(i_neto, 2)
            },
            "abril": {
                "activaciones": r_activaciones,
                "cancelaciones": r_cancelaciones,
                "neto": round(r_neto, 2)
            },
            "resultado_final": round(resultado_final, 2),
            "diferencia": round(diferencia, 2),
            "status": "PASS" if is_pass else "FAIL"
        }

    return results
