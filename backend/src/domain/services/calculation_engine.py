"""
Motor de Conciliación y Cálculo Matemático de Doble Mes.
Implementa las fórmulas RN-08 a RN-16 para validar la conciliación.
"""
import calendar
import datetime
import math
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.excel_parser import normalize_name
from src.domain.services.novedades_classifier import classify_provider, classify_novedades, MovementRecord
from src.infrastructure.config.settings import settings
from src.domain.services.commercial_calendar import (
    is_last_calendar_day,
    to_commercial_day,
    calculate_activation_billed_days,
    calculate_cancellation_unbilled_days,
    CommercialCalendarNormalizationRecord,
    CommercialCalendarEvidence,
    format_commercial_calendar_motive
)
from src.domain.services.rule_engine import default_rule_engine, RuleContext, CalculationTrace
from src.domain.services.reconciliation_knowledge import (
    BillingCommencementDecision,
    HumanReviewFlag,
    KNOWLEDGE_REGISTRY_VERSION,
    _coerce_date,
    evaluate_billing_commencement_rule,
    evaluate_cross_period_remapping,
    evaluate_duplicate_activation_conflict,
    evaluate_missing_operational_evidence,
    evaluate_new_service_day1_commencement,
    evaluate_unmapped_backup_record,
)
from src.domain.services.infrastructure_identity import (
    InfrastructureIdentityResolver,
    canonicalize_infrastructure_key,
)


def map_infrastructure_type(provider: ProviderEnum, backup_desc: str) -> str:
    """
    Normaliza y mapea la descripción del servicio del Backup hacia la identidad
    canónica de infraestructura (KB-R-009), aislando capacidades de rack (7, 21, 42 UR).
    """
    canonical_key, method, _ = canonicalize_infrastructure_key(provider, backup_desc)
    if method in ("CANONICAL_RACK_CAPACITY", "CANONICAL_SERVICE_FAMILY"):
        return canonical_key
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


def resolve_previous_period_reconstruction(
    present_in_prev_prefactura: bool,
    val_prev_55: float,
    val_curr_55: float,
    full_month_rate_prev: float,
    r55_prev: float,
    init_serv: datetime.date,
    init_fact: datetime.date | None = None,
    month_current: datetime.date | None = None,
) -> BillingCommencementDecision:
    """
    Step 4 — Evalúa de forma pura la relación entre fecha_inicio_servicio,
    fecha_inicio_facturacion y la evidencia de prefacturas previa/actual delegando
    al registro determinístico de conocimiento (reconciliation_knowledge.py).
    """
    ref_month = month_current
    if ref_month is None:
        # Fallback determinístico al mes siguiente a init_serv si no se pasa month_current
        init_d = _coerce_date(init_serv)
        assert init_d is not None
        next_m = init_d.month + 1 if init_d.month < 12 else 1
        next_y = init_d.year if init_d.month < 12 else init_d.year + 1
        ref_month = datetime.date(next_y, next_m, 1)

    return evaluate_billing_commencement_rule(
        present_in_prev_prefactura=present_in_prev_prefactura,
        val_prev_55=val_prev_55,
        val_curr_55=val_curr_55,
        full_month_rate_prev=full_month_rate_prev,
        r55_prev=r55_prev,
        init_serv=init_serv,
        init_fact=init_fact,
        month_current=ref_month,
    )


def calculate_conciliation_for_provider(
    provider: ProviderEnum,
    prefactura_prev_services: list[dict],
    prefactura_curr_services: list[dict],
    prefactura_prev_details: list[dict],
    prefactura_curr_details: list[dict],
    backup_records: list[dict],
    month_current: datetime.date,
    allowed_rate: float = 0.0,
    surgical_prev_records: list[dict] | None = None
) -> dict:
    """
    Calcula el resultado de la conciliación de doble mes para un proveedor específico.
    """
    # 1. Obtener las contraprestaciones del mes actual y anterior (ancladas al resumen vía KB-R-009)
    resolver = InfrastructureIdentityResolver(
        provider=provider,
        prefactura_prev_services=prefactura_prev_services,
        prefactura_curr_services=prefactura_curr_services,
        defined_services=get_defined_services_for_provider(provider),
    )

    contraprestaciones = {}
    contraprestaciones_prev = {}
    prev_totals = {}
    curr_totals = {}
    prev_quantities = {}
    curr_quantities = {}
    prev_summary_infras_set: set[str] = set()
    curr_summary_infras_set: set[str] = set()

    for s in prefactura_prev_services:
        infra = resolver.resolve(s["infraestructura"]).display_key
        prev_summary_infras_set.add(infra)
        prev_totals[infra] = s["total_55"]
        contraprestaciones_prev[infra] = s["contraprestacion"]
        prev_quantities[infra] = s.get("cantidad", 0)

    for s in prefactura_curr_services:
        infra = resolver.resolve(s["infraestructura"]).display_key
        curr_summary_infras_set.add(infra)
        contraprestaciones[infra] = s["contraprestacion"]
        curr_totals[infra] = s["total_55"]
        curr_quantities[infra] = s.get("cantidad", 0)

    # Si hay servicios en la prefactura anterior que no están en la actual, tomamos su contraprestación anterior
    for s in prefactura_prev_services:
        infra = resolver.resolve(s["infraestructura"]).display_key
        if infra not in contraprestaciones:
            contraprestaciones[infra] = s["contraprestacion"]

    # 2. Filtrar los registros del backup pertenecientes a este proveedor (orden determinístico)
    def _record_sort_key(rec: dict) -> tuple:
        return (
            str(rec.get("marquilla") or ""),
            normalize_name(rec.get("descripcion_servicio") or ""),
            str(_coerce_date(rec.get("fecha_inicio_servicio")) or ""),
            str(_coerce_date(rec.get("fecha_inicio_facturacion")) or ""),
            str(_coerce_date(rec.get("fecha_final_facturacion")) or ""),
            normalize_name(rec.get("novedad") or ""),
            int(rec.get("row_num") or 0),
        )

    provider_records = sorted(
        [
            r for r in backup_records
            if classify_provider(r["descripcion_servicio"], r["nombre_operador"]) == provider
        ],
        key=_record_sort_key,
    )

    # 3. Clasificar los registros del backup del mes actual y validar detalles previos/actuales
    prev_details_map = {}
    prev_by_marquilla: dict[str, set[str]] = {}
    prev_raw_desc_by_marquilla: dict[str, set[str]] = {}
    unmapped_detail_keys: set[tuple[str, str]] = set()
    for d in prefactura_prev_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            res_d = resolver.resolve(d["descripcion_servicio"])
            infra_key = res_d.display_key
            key = (d["marquilla"], infra_key)
            prev_details_map[key] = prev_details_map.get(key, 0.0) + d["total_55"]
            prev_by_marquilla.setdefault(d["marquilla"], set()).add(infra_key)
            prev_raw_desc_by_marquilla.setdefault(d["marquilla"], set()).add(str(d["descripcion_servicio"]))
            if not res_d.is_mapped_to_summary:
                unmapped_detail_keys.add((d["marquilla"], res_d.canonical_key))

    curr_details_map = {}
    curr_by_marquilla: dict[str, set[str]] = {}
    curr_raw_desc_by_marquilla: dict[str, set[str]] = {}
    for d in prefactura_curr_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            res_d = resolver.resolve(d["descripcion_servicio"])
            infra_key = res_d.display_key
            key = (d["marquilla"], infra_key)
            curr_details_map[key] = curr_details_map.get(key, 0.0) + d["total_55"]
            curr_by_marquilla.setdefault(d["marquilla"], set()).add(infra_key)
            curr_raw_desc_by_marquilla.setdefault(d["marquilla"], set()).add(str(d["descripcion_servicio"]))
            if not res_d.is_mapped_to_summary:
                unmapped_detail_keys.add((d["marquilla"], res_d.canonical_key))

    nov_curr_by_infra = {}  # infra -> list of records
    reconstructed_prev_activations = {}  # infra -> list of records
    human_review_flags_by_infra: dict[str, list[dict]] = {}
    kb_applied_by_infra: dict[str, list[dict]] = {}
    flagged_contradictory_keys: set[tuple[str, str]] = set()
    unmapped_backup_flags: list[dict] = []

    def _record_kb_application(target_infra: str, entry: dict) -> None:
        bucket = kb_applied_by_infra.setdefault(target_infra, [])
        if not any(e.get("marquilla") == entry.get("marquilla") and e.get("rule_id") == entry.get("rule_id") for e in bucket):
            bucket.append(entry)

    def _attach_provenance(rec_copy: dict, res_obj) -> dict:
        rec_copy["_raw_descripcion_servicio"] = rec_copy.get("descripcion_servicio")
        rec_copy["_canonical_infra"] = res_obj.canonical_key
        rec_copy["_display_infra"] = res_obj.display_key
        rec_copy["_mapping_method"] = res_obj.mapping_method
        return rec_copy

    for r in provider_records:
        res_inf = resolver.resolve(r["descripcion_servicio"])
        infra = res_inf.display_key
        key = (r["marquilla"], infra)

        raw_serv_s3 = _coerce_date(r.get("fecha_inicio_servicio"))
        raw_fact_s3 = _coerce_date(r.get("fecha_inicio_facturacion"))
        novedades_list = classify_novedades(r)

        # W-03: Guardia unificada anti-tarjetas fantasma ($0.00 sin categoría en resúmenes) antes de evaluación por categoría
        if resolver.is_phantom_zero_tariff(res_inf):
            in_details = (r["marquilla"], res_inf.canonical_key) in unmapped_detail_keys or key in curr_details_map or key in prev_details_map
            if raw_serv_s3 is not None and raw_fact_s3 is not None and raw_fact_s3 < raw_serv_s3:
                unmapped_backup_flags.append(
                    HumanReviewFlag(
                        flag_code="UNMAPPED_CONTRADICTORY_DATES",
                        marquilla=r["marquilla"],
                        infraestructura=res_inf.canonical_key,
                        rule_id="KB-R-011",
                        rule_version="1.0.0",
                        review_reason=(
                            f"Registro no mapeado con tarifa $0.00 ('{r['descripcion_servicio']}') presenta fechas "
                            f"contradictorias: facturación ({raw_fact_s3}) precede a servicio ({raw_serv_s3})."
                        ),
                        source_evidence={
                            "raw_descripcion_servicio": r.get("descripcion_servicio"),
                            "canonical_infra": res_inf.canonical_key,
                            "fecha_inicio_servicio": str(raw_serv_s3),
                            "fecha_inicio_facturacion": str(raw_fact_s3),
                            "source_row_num": r.get("row_num"),
                        },
                    ).to_dict()
                )
            else:
                unmapped_flag = evaluate_unmapped_backup_record(
                    marquilla=r["marquilla"],
                    raw_desc=r["descripcion_servicio"],
                    canonical_key=res_inf.canonical_key,
                    novedades_list=novedades_list,
                    in_prefactura_details=in_details,
                    valor_total_servicio=float(r.get("valor_total_servicio") or 0.0),
                )
                if unmapped_flag is not None:
                    unmapped_backup_flags.append(unmapped_flag.to_dict())
            continue

        if raw_serv_s3 is not None and raw_fact_s3 is not None and raw_fact_s3 < raw_serv_s3:
            if key not in flagged_contradictory_keys:
                flagged_contradictory_keys.add(key)
                human_review_flags_by_infra.setdefault(infra, []).append(
                    HumanReviewFlag(
                        flag_code="CONTRADICTORY_DATES",
                        marquilla=r["marquilla"],
                        infraestructura=infra,
                        rule_id="KB-R-004",
                        rule_version="1.0.0",
                        review_reason=(
                            f"Fechas contradictorias en BackUp JD: fecha_inicio_facturacion ({raw_fact_s3}) "
                            f"precede a fecha_inicio_servicio ({raw_serv_s3})."
                        ),
                        source_evidence={
                            "raw_descripcion_servicio": r.get("descripcion_servicio"),
                            "canonical_infra": res_inf.canonical_key,
                            "fecha_inicio_servicio": str(raw_serv_s3),
                            "fecha_inicio_facturacion": str(raw_fact_s3),
                            "val_prev_55": round(prev_details_map.get(key, 0.0), 2),
                            "val_curr_55": round(curr_details_map.get(key, 0.0), 2),
                        },
                    ).to_dict()
                )
            continue

        if novedades_list == ["MES_COMPLETO"]:
            day1_decision = evaluate_new_service_day1_commencement(
                present_in_prev_prefactura=key in prev_details_map,
                present_in_curr_prefactura=key in curr_details_map,
                infra_in_prev_summary=infra in prev_summary_infras_set,
                val_curr_55=curr_details_map.get(key, 0.0),
                init_serv=raw_serv_s3,
                init_fact=raw_fact_s3,
                month_current=month_current,
            )
            if day1_decision.action == "APPLY_MOVEMENT":
                existing_acts = [
                    x for x in nov_curr_by_infra.get(infra, [])
                    if x.get("marquilla") == r["marquilla"] and x.get("tipo_novedad") == "ACTIVACION"
                ]
                if existing_acts:
                    dup_flag = evaluate_duplicate_activation_conflict(r["marquilla"], infra, existing_acts[0], r)
                    human_review_flags_by_infra.setdefault(infra, []).append(dup_flag.to_dict())
                else:
                    r_classified = _attach_provenance(r.copy(), res_inf)
                    r_classified["tipo_novedad"] = "ACTIVACION"
                    r_classified["dias_calculados"] = day1_decision.dias_impactados
                    r_classified["motivo_calculo"] = day1_decision.explanation
                    r_classified["kb_rule_id"] = day1_decision.rule_id
                    r_classified["kb_rule_version"] = day1_decision.rule_version
                    r_classified["kb_case_id"] = day1_decision.case_id
                    nov_curr_by_infra.setdefault(infra, []).append(r_classified)
                    _record_kb_application(
                        infra,
                        {
                            "marquilla": r["marquilla"],
                            "rule_id": day1_decision.rule_id,
                            "rule_version": day1_decision.rule_version,
                            "case_id": day1_decision.case_id,
                            "target_period": "CURR",
                            "tipo_novedad": "ACTIVACION",
                            "dias_impactados": day1_decision.dias_impactados,
                            "explanation": day1_decision.explanation,
                            "source_evidence": day1_decision.source_evidence,
                        },
                    )
                    if res_inf.mapping_method == "CANONICAL_RACK_CAPACITY" and normalize_name(r["descripcion_servicio"]) != infra:
                        _record_kb_application(
                            infra,
                            {
                                "marquilla": r["marquilla"],
                                "rule_id": "KB-R-009",
                                "rule_version": "1.0.0",
                                "case_id": "KB-C-009",
                                "target_period": "CURR",
                                "tipo_novedad": "CANONICAL_IDENTITY_CONSOLIDATION",
                                "dias_impactados": day1_decision.dias_impactados,
                                "explanation": f"Resolución canónica: '{r['descripcion_servicio']}' consolidado en '{infra}'.",
                                "source_evidence": res_inf.to_dict(),
                            },
                        )
            elif day1_decision.action == "FLAG_HUMAN_REVIEW":
                human_review_flags_by_infra.setdefault(infra, []).append(
                    HumanReviewFlag(
                        flag_code="AMBIGUOUS_DAY1_COMMENCEMENT",
                        marquilla=r["marquilla"],
                        infraestructura=infra,
                        rule_id=day1_decision.rule_id or "KB-R-004",
                        rule_version=day1_decision.rule_version or "1.0.0",
                        review_reason=day1_decision.review_reason or day1_decision.explanation,
                        source_evidence=day1_decision.source_evidence,
                    ).to_dict()
                )
            continue

        for tipo_nov in novedades_list:
            if tipo_nov in ("ACTIVACION", "CANCELACION"):
                # Verificar pertenencia al mes actual
                init_f = r.get("fecha_inicio_facturacion") or r.get("fecha_inicio_servicio")
                end_f = r.get("fecha_final_facturacion") or r.get("fecha_final_servicio")
                if isinstance(init_f, datetime.datetime):
                    init_f = init_f.date()
                if isinstance(end_f, datetime.datetime):
                    end_f = end_f.date()

                is_curr_activation = (tipo_nov == "ACTIVACION" and (init_f is None or (init_f.month == month_current.month and init_f.year == month_current.year)))
                is_curr_cancellation = (tipo_nov == "CANCELACION" and (end_f is None or (end_f.month == month_current.month and end_f.year == month_current.year)))

                if not (is_curr_activation or is_curr_cancellation):
                    continue

                if tipo_nov == "ACTIVACION" and key in prev_details_map:
                    val_prev = prev_details_map[key]
                    val_curr = curr_details_map.get(key, 0.0)
                    contra_prev = contraprestaciones_prev.get(infra, 0.0)
                    full_month_rate_prev = contra_prev * 0.55
                    contra_curr = contraprestaciones.get(infra, 0.0)
                    full_month_rate_curr = contra_curr * 0.55

                    is_prev_partial = (val_prev < full_month_rate_prev - 100)
                    is_curr_partial = (val_curr < full_month_rate_curr - 100)

                    if is_prev_partial and is_curr_partial:
                        # Ambos períodos presentan cobro parcial (continuación de servicio entre meses)
                        r55_prev = (contra_prev * 0.55) / 30.0 if contra_prev > 0 else (contra_curr * 0.55) / 30.0
                        days_billed_prev = int(round(val_prev / r55_prev, 4)) if r55_prev > 0 else 0
                        days_billed_curr = calculate_activation_billed_days(init_f, r.get("dias_facturacion"))

                        delta_days = days_billed_curr - days_billed_prev

                        if delta_days > 0:
                            r_classified = _attach_provenance(r.copy(), res_inf)
                            r_classified["tipo_novedad"] = "ACTIVACION"
                            r_classified["dias_calculados"] = delta_days
                            r_classified["motivo_calculo"] = (
                                f"Continuación parcial de servicio: variación neta positiva de {delta_days} días facturados"
                            )
                            if infra not in nov_curr_by_infra:
                                nov_curr_by_infra[infra] = []
                            nov_curr_by_infra[infra].append(r_classified)
                        elif delta_days < 0:
                            # Variación neta negativa de días facturados
                            has_canc_evidence = bool(
                                ("CANCELAC" in normalize_name(r.get("novedad", "")))
                                or (end_f and not is_last_calendar_day(end_f))
                            )
                            r_classified = _attach_provenance(r.copy(), res_inf)
                            if has_canc_evidence:
                                # Cancelación con evidencia técnica: duración derivada de fechas comerciales
                                unbilled_canc_days = calculate_cancellation_unbilled_days(end_f, r.get("dias_facturacion"))
                                r_classified["tipo_novedad"] = "CANCELACION"
                                r_classified["dias_calculados"] = unbilled_canc_days
                                r_classified["motivo_calculo"] = (
                                    f"Cancelación con evidencia técnica liquidada por {unbilled_canc_days} días sin facturar"
                                )
                            else:
                                # Continuación de servicio con reducción de días (sin cancelación comercial)
                                r_classified["tipo_novedad"] = "VARIACION_DIAS_CONTINUACION"
                                r_classified["dias_calculados"] = abs(delta_days)
                                r_classified["motivo_calculo"] = (
                                    f"Continuación parcial con reducción de facturación ({abs(delta_days)} días netos)"
                                )

                            if infra not in nov_curr_by_infra:
                                nov_curr_by_infra[infra] = []
                            nov_curr_by_infra[infra].append(r_classified)
                        else:
                            # delta_days == 0: sin variación neta por concepto de días
                            pass

                        # Evitar duplicar registros ni inyectar en reconstructed_prev_activations
                        continue

                    elif is_prev_partial and not is_curr_partial:
                        # Previo parcial y actual mes completo: incremento neto es 30 - days_billed_prev
                        r55_prev = (contra_prev * 0.55) / 30.0 if contra_prev > 0 else (contra_curr * 0.55) / 30.0
                        days_billed_prev = int(round(val_prev / r55_prev, 4)) if r55_prev > 0 else 0
                        delta_days = max(0, 30 - days_billed_prev)
                        if delta_days > 0:
                            r_classified = _attach_provenance(r.copy(), res_inf)
                            r_classified["tipo_novedad"] = "ACTIVACION"
                            r_classified["dias_calculados"] = delta_days
                            r_classified["motivo_calculo"] = (
                                f"Paso de cobro parcial a mes completo (+{delta_days} días facturados)"
                            )
                            if infra not in nov_curr_by_infra:
                                nov_curr_by_infra[infra] = []
                            nov_curr_by_infra[infra].append(r_classified)
                        continue

                if infra not in nov_curr_by_infra:
                    nov_curr_by_infra[infra] = []

                if tipo_nov == "ACTIVACION":
                    existing_acts = [
                        x for x in nov_curr_by_infra[infra]
                        if x.get("marquilla") == r["marquilla"] and x.get("tipo_novedad") == "ACTIVACION"
                    ]
                    if existing_acts:
                        dup_flag = evaluate_duplicate_activation_conflict(r["marquilla"], infra, existing_acts[0], r)
                        human_review_flags_by_infra.setdefault(infra, []).append(dup_flag.to_dict())
                        continue

                r_classified = _attach_provenance(r.copy(), res_inf)
                r_classified["tipo_novedad"] = tipo_nov
                nov_curr_by_infra[infra].append(r_classified)
                if res_inf.mapping_method == "CANONICAL_RACK_CAPACITY" and normalize_name(r["descripcion_servicio"]) != infra:
                    _record_kb_application(
                        infra,
                        {
                            "marquilla": r["marquilla"],
                            "rule_id": "KB-R-009",
                            "rule_version": "1.0.0",
                            "case_id": "KB-C-009",
                            "target_period": "CURR",
                            "tipo_novedad": "CANONICAL_IDENTITY_CONSOLIDATION",
                            "dias_impactados": calculate_activation_billed_days(init_f, r.get("dias_facturacion")) if tipo_nov == "ACTIVACION" else 0,
                            "explanation": f"Resolución canónica: '{r['descripcion_servicio']}' consolidado en '{infra}'.",
                            "source_evidence": res_inf.to_dict(),
                        },
                    )

    # 4. Clasificar los registros del mes anterior / transición de inicio de facturación
    nov_prev_by_infra = {}
    for r in provider_records:
        init_serv = _coerce_date(r.get("fecha_inicio_servicio"))
        init_fact = _coerce_date(r.get("fecha_inicio_facturacion"))

        if init_serv:
            is_prev_month = (init_serv.year == month_current.year and init_serv.month == month_current.month - 1)
            if month_current.month == 1:
                is_prev_month = (init_serv.year == month_current.year - 1 and init_serv.month == 12)

            if is_prev_month:
                res_prev = resolver.resolve(r["descripcion_servicio"])
                infra = res_prev.display_key
                prev_key = (r["marquilla"], infra)
                if prev_key in flagged_contradictory_keys:
                    continue
                if resolver.is_phantom_zero_tariff(res_prev):
                    continue

                contra_prev = contraprestaciones_prev.get(infra, 0.0)
                full_month_rate_prev = contra_prev * 0.55 if contra_prev > 0 else (contraprestaciones.get(infra, 0.0) * 0.55)
                r55_prev_step4 = (contra_prev * 0.55) / 30.0 if contra_prev > 0 else (contraprestaciones.get(infra, 0.0) * 0.55) / 30.0

                decision = resolve_previous_period_reconstruction(
                    present_in_prev_prefactura=prev_key in prev_details_map,
                    val_prev_55=prev_details_map.get(prev_key, 0.0),
                    val_curr_55=curr_details_map.get(prev_key, 0.0),
                    full_month_rate_prev=full_month_rate_prev,
                    r55_prev=r55_prev_step4,
                    init_serv=init_serv,
                    init_fact=init_fact,
                    month_current=month_current,
                )

                if decision.action == "APPLY_MOVEMENT":
                    _record_kb_application(infra, {
                        "marquilla": r["marquilla"],
                        "rule_id": decision.rule_id,
                        "rule_version": decision.rule_version,
                        "case_id": decision.case_id,
                        "target_period": decision.target_period,
                        "tipo_novedad": decision.tipo_novedad,
                        "dias_impactados": decision.dias_impactados,
                        "explanation": decision.explanation,
                        "source_evidence": decision.source_evidence,
                    })
                    if res_prev.mapping_method == "CANONICAL_RACK_CAPACITY" and normalize_name(r["descripcion_servicio"]) != infra:
                        _record_kb_application(infra, {
                            "marquilla": r["marquilla"],
                            "rule_id": "KB-R-009",
                            "rule_version": "1.0.0",
                            "case_id": "KB-C-009",
                            "target_period": decision.target_period,
                            "tipo_novedad": "CANONICAL_IDENTITY_CONSOLIDATION",
                            "dias_impactados": decision.dias_impactados,
                            "explanation": f"Resolución canónica: '{r['descripcion_servicio']}' consolidado en '{infra}'.",
                            "source_evidence": res_prev.to_dict(),
                        })

                    if decision.target_period == "PREV":
                        if infra not in nov_prev_by_infra:
                            nov_prev_by_infra[infra] = []
                        r_classified = _attach_provenance(r.copy(), res_prev)
                        r_classified["tipo_novedad"] = decision.tipo_novedad
                        r_classified["dia_inicio_prev"] = decision.dias_impactados
                        r_classified["kb_rule_id"] = decision.rule_id
                        r_classified["kb_rule_version"] = decision.rule_version
                        r_classified["kb_case_id"] = decision.case_id
                        nov_prev_by_infra[infra].append(r_classified)

                    elif decision.target_period == "CURR":
                        if infra not in nov_curr_by_infra:
                            nov_curr_by_infra[infra] = []
                        already_curr_act = any(
                            x.get("marquilla") == r["marquilla"] and x.get("tipo_novedad") == "ACTIVACION"
                            for x in nov_curr_by_infra[infra]
                        )
                        if not already_curr_act:
                            r_classified = _attach_provenance(r.copy(), res_prev)
                            r_classified["tipo_novedad"] = "ACTIVACION"
                            r_classified["dias_calculados"] = decision.dias_impactados
                            r_classified["motivo_calculo"] = (
                                f"Activación facturable mes actual (inicio servicio {init_serv}, "
                                f"inicio facturación {init_fact}) liquidada por {decision.dias_impactados} días activos."
                            )
                            r_classified["kb_rule_id"] = decision.rule_id
                            r_classified["kb_rule_version"] = decision.rule_version
                            r_classified["kb_case_id"] = decision.case_id
                            nov_curr_by_infra[infra].append(r_classified)

                elif decision.action == "FLAG_HUMAN_REVIEW":
                    human_review_flags_by_infra.setdefault(infra, []).append(
                        HumanReviewFlag(
                            marquilla=r["marquilla"],
                            infraestructura=infra,
                            rule_id=decision.rule_id or "KB-R-004",
                            rule_version=decision.rule_version or "1.0.0",
                            review_reason=decision.review_reason or decision.explanation,
                            source_evidence=decision.source_evidence,
                        ).to_dict()
                    )

    # Inyectar las activaciones previas reconstruidas sin duplicados
    for infra, recs in reconstructed_prev_activations.items():
        if infra not in nov_prev_by_infra:
            nov_prev_by_infra[infra] = []
        existing_marqs = {x["marquilla"] for x in nov_prev_by_infra[infra]}
        for rec in recs:
            if rec["marquilla"] not in existing_marqs:
                nov_prev_by_infra[infra].append(rec)

    # 5. Detección de CANCELACIONES del mes anterior y verificación de remapeo entre períodos
    curr_marquillas = {
        (d["marquilla"], resolver.resolve(d["descripcion_servicio"]).display_key)
        for d in prefactura_curr_details
        if classify_provider(d["descripcion_servicio"], d["nombre_operador"]) == provider
    }

    for mq in sorted(set(prev_by_marquilla.keys()) & set(curr_by_marquilla.keys())):
        target_inf = next(iter(sorted(curr_by_marquilla[mq])))
        remap_flag = evaluate_cross_period_remapping(
            marquilla=mq,
            prev_infras=prev_by_marquilla[mq],
            curr_infras=curr_by_marquilla[mq],
            target_infra=target_inf,
        )
        if remap_flag is not None:
            remap_dict = remap_flag.to_dict()
            remap_dict["source_evidence"]["prev_raw_descriptions"] = sorted(prev_raw_desc_by_marquilla.get(mq, set()))
            remap_dict["source_evidence"]["curr_raw_descriptions"] = sorted(curr_raw_desc_by_marquilla.get(mq, set()))
            human_review_flags_by_infra.setdefault(target_inf, []).append(remap_dict)

    prev_m = month_current.month - 1 if month_current.month > 1 else 12
    prev_y = month_current.year if month_current.month > 1 else month_current.year - 1

    prev_detail_row_counts = {}
    for d in prefactura_prev_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            infra = resolver.resolve(d["descripcion_servicio"]).display_key
            k = (d["marquilla"], infra)
            prev_detail_row_counts[k] = prev_detail_row_counts.get(k, 0) + 1

    prev_cancelations_detected = {}
    for d in prefactura_prev_details:
        d_prov = classify_provider(d["descripcion_servicio"], d["nombre_operador"])
        if d_prov == provider:
            res_d = resolver.resolve(d["descripcion_servicio"])
            if resolver.is_phantom_zero_tariff(res_d):
                continue
            infra = res_d.display_key
            k = (d["marquilla"], infra)

            # Un detalle del mes anterior solo es cancelación si la unidad no existe en la prefactura actual
            is_not_in_curr = k not in curr_marquillas

            if is_not_in_curr:
                if infra not in prev_cancelations_detected:
                    prev_cancelations_detected[infra] = []
                prev_cancelations_detected[infra].append(_attach_provenance(d.copy(), res_d))


    for r in provider_records:
        end_f: datetime.date = r.get("fecha_final_facturacion")
        nov_norm = normalize_name(r.get("novedad", ""))
        if end_f and end_f.month == prev_m and end_f.year == prev_y and (not is_last_calendar_day(end_f)) and ("CANCELAC" in nov_norm):
            res_c = resolver.resolve(r["descripcion_servicio"])
            infra = res_c.display_key
            if resolver.is_phantom_zero_tariff(res_c):
                continue
            if infra not in prev_cancelations_detected:
                prev_cancelations_detected[infra] = []

            existing = {x["marquilla"] for x in prev_cancelations_detected[infra]}
            if r["marquilla"] not in existing:
                canc_entry = _attach_provenance(r.copy(), res_c)
                canc_entry["total_55"] = r["valor_total_servicio"]
                canc_entry["dia"] = to_commercial_day(end_f)
                prev_cancelations_detected[infra].append(canc_entry)

    # Procesar registros quirúrgicos específicos de mes anterior (si existen)
    if surgical_prev_records:
        for r in surgical_prev_records:
            rec_prov = classify_provider(r.get("descripcion_servicio", ""), r.get("nombre_operador", ""))
            if rec_prov == provider:
                res_s = resolver.resolve(r["descripcion_servicio"])
                infra = res_s.display_key
                init_serv: datetime.date = r.get("fecha_inicio_servicio")
                end_f: datetime.date = r.get("fecha_final_facturacion")
                nov_norm = normalize_name(r.get("novedad", ""))
                mq = r.get("marquilla", "").strip()

                if init_serv and init_serv.month == prev_m and init_serv.year == prev_y:
                    if infra not in nov_prev_by_infra:
                        nov_prev_by_infra[infra] = []
                    # Reemplazar cualquier cálculo previo para esta marquilla quirúrgica
                    nov_prev_by_infra[infra] = [x for x in nov_prev_by_infra[infra] if x.get("marquilla") != mq]
                    dia_prev_calc = to_commercial_day(init_serv)
                    r_classified = _attach_provenance(r.copy(), res_s)
                    r_classified["tipo_novedad"] = "ACTIVACION"
                    r_classified["dia_inicio_prev"] = dia_prev_calc
                    nov_prev_by_infra[infra].append(r_classified)

                if end_f and end_f.month == prev_m and end_f.year == prev_y and (not is_last_calendar_day(end_f)) and ("CANCELAC" in nov_norm or r.get("dias_facturacion", 30) < 30):
                    if infra not in prev_cancelations_detected:
                        prev_cancelations_detected[infra] = []
                    prev_cancelations_detected[infra] = [x for x in prev_cancelations_detected[infra] if x.get("marquilla") != mq]
                    canc_s = _attach_provenance(r.copy(), res_s)
                    canc_s["marquilla"] = mq
                    canc_s["total_55"] = r.get("valor_total_servicio")
                    canc_s["dia"] = to_commercial_day(end_f)
                    prev_cancelations_detected[infra].append(canc_s)

    # 6. Realizar el cálculo por tipo de infraestructura consumiendo el RuleEngine
    results = {}

    tenedor_by_marquilla = {}
    if surgical_prev_records:
        for r in surgical_prev_records:
            mq = r.get("marquilla", "").strip()
            ten = r.get("nombre_tenedor", "").strip()
            if mq and ten:
                tenedor_by_marquilla[mq] = ten
    for r in backup_records:
        mq = r.get("marquilla", "").strip()
        ten = r.get("nombre_tenedor", "").strip()
        if mq and ten:
            tenedor_by_marquilla[mq] = ten
    for d in prefactura_prev_details:
        mq = d.get("marquilla", "").strip()
        ten = d.get("nombre_tenedor", "").strip() or d.get("tenedor", "").strip()
        if mq and ten and mq not in tenedor_by_marquilla:
            tenedor_by_marquilla[mq] = ten
    for d in prefactura_curr_details:
        mq = d.get("marquilla", "").strip()
        ten = d.get("nombre_tenedor", "").strip() or d.get("tenedor", "").strip()
        if mq and ten and mq not in tenedor_by_marquilla:
            tenedor_by_marquilla[mq] = ten

    all_infras = set(
        list(prev_totals.keys()) +
        list(curr_totals.keys()) +
        list(nov_curr_by_infra.keys()) +
        list(nov_prev_by_infra.keys()) +
        list(prev_cancelations_detected.keys()) +
        [resolver.resolve(s).display_key for s in get_defined_services_for_provider(provider)]
    )

    for infra in sorted(all_infras):
        c_curr = contraprestaciones.get(infra, 0.0)
        c_prev = contraprestaciones_prev.get(infra, 0.0)
        c = c_curr if c_curr > 0.0 else c_prev
        r55 = (c / 30.0) * 0.55 if c > 0.0 else 0.0

        # --- LADO IZQUIERDO: MES ANTERIOR ---
        prev_novs = nov_prev_by_infra.get(infra, [])
        i_activaciones = []
        i_cancelaciones = []
        evidence_records: list[CommercialCalendarNormalizationRecord] = []

        r55_prev = (c_prev / 30.0) * 0.55 if c_prev > 0.0 else r55

        for rn in prev_novs:
            mq = rn["marquilla"]
            day_calc = rn.get("dia_inicio_prev", 1)
            val_calc = r55 * 1 * day_calc
            m_tipo = rn.get("tipo_novedad", "ACTIVACION")

            i_activaciones.append({
                "marquilla": mq,
                "nombre_tenedor": rn.get("nombre_tenedor") or tenedor_by_marquilla.get(mq, "N/A"),
                "dia": day_calc,
                "valor": round(val_calc, 2),
                "tipo_novedad": m_tipo
            })

            init_f_prev = rn.get("fecha_inicio_facturacion")
            comm_day = to_commercial_day(init_f_prev) if init_f_prev else day_calc
            dia_orig = init_f_prev.day if init_f_prev else None
            es_trans = bool(dia_orig is not None and dia_orig != comm_day)

            motivo, es_norm = format_commercial_calendar_motive(
                tipo_novedad=m_tipo,
                dt=init_f_prev,
                dia_orig=dia_orig,
                comm_day=comm_day,
                dias_impactados=day_calc
            )

            evidence_records.append(CommercialCalendarNormalizationRecord(
                marquilla=mq,
                tipo_novedad=m_tipo,
                fecha_original=init_f_prev,
                dia_original=dia_orig,
                dia_comercial_resultante=comm_day,
                dias_impactados=day_calc,
                motivo_normalizacion=motivo,
                es_transformacion_efectiva=es_trans,
                es_normalizacion_comercial=es_norm
            ))

        cancelations_prev_list = prev_cancelations_detected.get(infra, [])
        for cd in cancelations_prev_list:
            mq = cd["marquilla"]
            if "dia" in cd:
                day = cd["dia"]
            else:
                val_prev_55 = cd["total_55"]
                if r55_prev > 0:
                    day = int(round(val_prev_55 / r55_prev, 4))
                else:
                    day = 0
            val_calc = r55 * 1 * day
            i_cancelaciones.append({
                "marquilla": mq,
                "nombre_tenedor": cd.get("nombre_tenedor") or tenedor_by_marquilla.get(mq, "N/A"),
                "dia": day,
                "valor": round(val_calc, 2)
            })

            end_f_prev = cd.get("fecha_final_facturacion")
            if end_f_prev:
                comm_day = to_commercial_day(end_f_prev)
                dia_orig = end_f_prev.day
                es_trans = bool(dia_orig != comm_day)
            else:
                end_f_prev = None
                comm_day = 30
                dia_orig = None
                es_trans = False

            motivo, es_norm = format_commercial_calendar_motive(
                tipo_novedad="CANCELACION",
                dt=end_f_prev,
                dia_orig=dia_orig,
                comm_day=comm_day,
                dias_impactados=day
            )

            evidence_records.append(CommercialCalendarNormalizationRecord(
                marquilla=cd["marquilla"],
                tipo_novedad="CANCELACION",
                fecha_original=end_f_prev,
                dia_original=dia_orig,
                dia_comercial_resultante=comm_day,
                dias_impactados=day,
                motivo_normalizacion=motivo,
                es_transformacion_efectiva=es_trans,
                es_normalizacion_comercial=es_norm
            ))

        # --- LADO DERECHO: MES ACTUAL ---
        curr_novs = nov_curr_by_infra.get(infra, [])
        r_activaciones = []
        r_cancelaciones = []

        for rn in curr_novs:
            mq = rn["marquilla"]
            if rn["tipo_novedad"] == "ACTIVACION":
                init_f = rn.get("fecha_inicio_facturacion")
                dias_f = rn.get("dias_facturacion")
                if "dias_calculados" in rn:
                    days = rn["dias_calculados"]
                else:
                    days = calculate_activation_billed_days(init_f, dias_f)

                val_calc = r55 * 1 * days
                r_activaciones.append({
                    "marquilla": mq,
                    "nombre_tenedor": rn.get("nombre_tenedor") or tenedor_by_marquilla.get(mq, "N/A"),
                    "dias": days,
                    "valor": round(val_calc, 2),
                    "motivo_calculo": rn.get("motivo_calculo")
                })

                comm_day = to_commercial_day(init_f) if init_f else 1
                dia_orig = init_f.day if init_f else None
                es_trans = bool(dia_orig is not None and dia_orig != comm_day)

                motivo, es_norm = format_commercial_calendar_motive(
                    tipo_novedad="ACTIVACION",
                    dt=init_f,
                    dia_orig=dia_orig,
                    comm_day=comm_day,
                    dias_impactados=days
                )

                evidence_records.append(CommercialCalendarNormalizationRecord(
                    marquilla=mq,
                    tipo_novedad="ACTIVACION",
                    fecha_original=init_f,
                    dia_original=dia_orig,
                    dia_comercial_resultante=comm_day,
                    dias_impactados=days,
                    motivo_normalizacion=motivo,
                    es_transformacion_efectiva=es_trans,
                    es_normalizacion_comercial=es_norm
                ))

            elif rn["tipo_novedad"] in ("CANCELACION", "VARIACION_DIAS_CONTINUACION"):
                end_f = rn.get("fecha_final_facturacion")
                dias_f = rn.get("dias_facturacion")
                if "dias_calculados" in rn:
                    days_sin_facturar = rn["dias_calculados"]
                else:
                    days_sin_facturar = calculate_cancellation_unbilled_days(end_f, dias_f)

                if days_sin_facturar > 0:
                    val_calc = r55 * 1 * days_sin_facturar
                    r_cancelaciones.append({
                        "marquilla": mq,
                        "nombre_tenedor": rn.get("nombre_tenedor") or tenedor_by_marquilla.get(mq, "N/A"),
                        "dias_sin_facturar": days_sin_facturar,
                        "valor": round(val_calc, 2),
                        "motivo_calculo": rn.get("motivo_calculo"),
                        "es_continuacion_sin_cancelacion": rn["tipo_novedad"] == "VARIACION_DIAS_CONTINUACION"
                    })

                    comm_day = to_commercial_day(end_f) if end_f else 30
                    dia_orig = end_f.day if end_f else None
                    es_trans = bool(dia_orig is not None and dia_orig != comm_day)

                    motivo, es_norm = format_commercial_calendar_motive(
                        tipo_novedad="CANCELACION",
                        dt=end_f,
                        dia_orig=dia_orig,
                        comm_day=comm_day,
                        dias_impactados=days_sin_facturar
                    )

                    evidence_records.append(CommercialCalendarNormalizationRecord(
                        marquilla=mq,
                        tipo_novedad="CANCELACION",
                        fecha_original=end_f,
                        dia_original=dia_orig,
                        dia_comercial_resultante=comm_day,
                        dias_impactados=days_sin_facturar,
                        motivo_normalizacion=motivo,
                        es_transformacion_efectiva=es_trans,
                        es_normalizacion_comercial=es_norm
                    ))

        # Sumar subtotales
        sum_i_act = sum(item["valor"] for item in i_activaciones)
        sum_i_canc = sum(item["valor"] for item in i_cancelaciones)
        i_neto = sum_i_act - sum_i_canc

        sum_r_act = sum(item["valor"] for item in r_activaciones)
        sum_r_canc = sum(item["valor"] for item in r_cancelaciones)
        r_neto = sum_r_act - sum_r_canc

        # --- AJUSTE TARIFARIO ANUAL (Diciembre -> Enero) ---
        ajuste_tarifario_anual = 0.0
        exceso_tarifa_detectado = False
        base_dec_55 = prev_totals.get(infra, 0.0)

        if month_current.month == 1 and allowed_rate > 0.0 and base_dec_55 > 0.0:
            ajuste_tarifario_anual = round(base_dec_55 * allowed_rate, 2)

            c_curr_jan = contraprestaciones.get(infra, 0.0)
            if c_curr_jan > 0 and c_prev > 0:
                jan_55 = c_curr_jan * 0.55
                base_dec_unit_55 = c_prev * 0.55
                incremento_real = jan_55 - base_dec_unit_55
                if incremento_real > round(base_dec_unit_55 * allowed_rate, 2) + 0.01:
                    exceso_tarifa_detectado = True

        res_motor = round(i_neto + r_neto + ajuste_tarifario_anual, 2)

        # Totales reales de las prefacturas
        v_prev = prev_totals.get(infra, 0.0)
        v_curr = curr_totals.get(infra, 0.0)
        diferencia_real = round(v_curr - v_prev, 2)

        # Conteo de líneas monetarias contribuyentes reales para el cálculo de tolerancia de redondeo
        lines_prev_count = sum(
            1 for d in prefactura_prev_details
            if classify_provider(d.get("descripcion_servicio", ""), d.get("nombre_operador", "")) == provider
            and resolver.resolve(d.get("descripcion_servicio", "")).display_key == infra
            and (d.get("total_55", 0.0) > 0.0 or d.get("total", 0.0) > 0.0)
        )
        lines_curr_count = sum(
            1 for d in prefactura_curr_details
            if classify_provider(d.get("descripcion_servicio", ""), d.get("nombre_operador", "")) == provider
            and resolver.resolve(d.get("descripcion_servicio", "")).display_key == infra
            and (d.get("total_55", 0.0) > 0.0 or d.get("total", 0.0) > 0.0)
        )

        qty_prev = prev_quantities.get(infra, 0)
        qty_curr = curr_quantities.get(infra, 0)
        qty_diff = qty_curr - qty_prev

        # Si no hay detalle granular cargado para este servicio, usar la cantidad del resumen si tiene valor facturado
        effective_lines_prev = lines_prev_count if lines_prev_count > 0 else (qty_prev if v_prev > 0 else 0)
        effective_lines_curr = lines_curr_count if lines_curr_count > 0 else (qty_curr if v_curr > 0 else 0)
        contributing_lines = max(effective_lines_prev, effective_lines_curr)

        # --- EVALUACIÓN DE DISCREPANCIA Y REGLA DE TOLERANCIA POR REDONDEO (R-004) ---
        diferencia_absoluta = round(abs(res_motor - diferencia_real), 2)
        base_tolerance = settings.DECIMAL_TOLERANCE_COP  # 1.00 COP

        # Umbral oficial de tolerancia: umbral fijo rígido de $1.00 COP máximo para todos los servicios sin excepción
        tolerance = base_tolerance

        # RuleEngine evaluation for this infrastructure including rounding tolerance R-004
        rule_ctx = RuleContext(
            record={"infraestructura": infra},
            provider=provider,
            month_current=month_current,
            prefactura_prev_services=prefactura_prev_services,
            prefactura_curr_services=prefactura_curr_services,
            prefactura_prev_details=prefactura_prev_details,
            prefactura_curr_details=prefactura_curr_details,
            allowed_rate=allowed_rate,
            extra_data={
                "base_dec_55": base_dec_55,
                "diferencia_absoluta": diferencia_absoluta,
                "base_tolerance": base_tolerance,
                "tolerance": tolerance,
                "contributing_lines": contributing_lines,
                "commercial_calendar_evidence": CommercialCalendarEvidence(normalizaciones=evidence_records)
            }
        )
        rule_eval_results, trace = default_rule_engine.evaluate(rule_ctx)

        absorbido_redondeo = False
        if diferencia_absoluta <= 0.00:
            status = "PASS"
            motivo_status = "Coincidencia matemática exacta entre la variación real de la prefactura ($0,00 COP) y el valor liquidado por el motor."
        elif diferencia_absoluta <= tolerance:
            status = "PASS"
            absorbido_redondeo = True
            motivo_status = (
                f"El delta real facturado (${diferencia_real:,.2f} COP) coincide con el delta del motor (${res_motor:,.2f} COP) "
                f"bajo el umbral oficial de tolerancia por redondeo de centavos (<= ${tolerance:,.2f} COP). "
                f"La diferencia residual de ${diferencia_absoluta:,.2f} COP corresponde a variaciones de centavos absorbidas como PASS."
            )
        else:
            status = "FAIL"
            if contributing_lines > 200 and month_current.month == 1:
                motivo_status = (
                    f"Discrepancia monetaria no absorbida de ${diferencia_absoluta:,.2f} COP supera el umbral máximo estricto de tolerancia de ${tolerance:,.2f} COP. "
                    f"Origen técnico: En este servicio masivo ({contributing_lines:,} líneas) con ajuste de tarifa IPC (+{(allowed_rate * 100):.2f}%), "
                    f"el operador facturó ${diferencia_real:,.2f} COP (redondeando individualmente cada línea a 2 decimales en Excel, acumulando ~${(diferencia_absoluta / contributing_lines):.4f} COP/línea), "
                    f"mientras que el motor liquidó ${res_motor:,.2f} COP sobre el consolidado. Al superar el límite de $1,00 COP, se marca como FAIL para revisión del analista."
                )
            else:
                motivo_status = (
                    f"Discrepancia monetaria no justificada de ${diferencia_absoluta:,.2f} COP supera el umbral máximo oficial de tolerancia (${tolerance:,.2f} COP). "
                    f"El operador facturó un delta de ${diferencia_real:,.2f} COP, pero el motor solo justifica ${res_motor:,.2f} COP en novedades auditadas, "
                    f"generando una diferencia de ${diferencia_absoluta:,.2f} COP que requiere reclamación formal (FAIL)."
                )

        # Construcción estandarizada de MovementRecord para la evidencia de Fase 4 (W-02)
        def _build_movement_extra_info(orig: dict, base: dict | None = None) -> dict:
            info = dict(base) if base else {}
            if orig.get("fecha_inicio_servicio"):
                info["fecha_inicio_servicio"] = str(_coerce_date(orig.get("fecha_inicio_servicio")))
            if orig.get("fecha_inicio_facturacion"):
                info["fecha_inicio_facturacion"] = str(_coerce_date(orig.get("fecha_inicio_facturacion")))
            if orig.get("fecha_final_facturacion"):
                info["fecha_final_facturacion"] = str(_coerce_date(orig.get("fecha_final_facturacion")))
            if orig.get("kb_rule_id"):
                info["kb_rule_id"] = orig["kb_rule_id"]
                info["kb_rule_version"] = orig.get("kb_rule_version")
                info["kb_case_id"] = orig.get("kb_case_id")
            if orig.get("_raw_descripcion_servicio"):
                info["raw_descripcion_servicio"] = orig["_raw_descripcion_servicio"]
                info["canonical_infra"] = orig.get("_canonical_infra")
                info["display_infra"] = orig.get("_display_infra")
                info["mapping_method"] = orig.get("_mapping_method")
            if orig.get("row_num") is not None:
                info["source_row_num"] = orig["row_num"]
            return info

        movement_records: list[dict] = []
        prov_name = provider.value if hasattr(provider, "value") else str(provider)

        for act in i_activaciones:
            orig_rec = next((r for r in prev_novs if r.get("marquilla") == act["marquilla"]), {})
            f_orig = orig_rec.get("fecha_inicio_facturacion") or orig_rec.get("fecha_inicio_servicio")
            d_orig = f_orig.day if f_orig else None
            comm_d = to_commercial_day(f_orig) if f_orig else act["dia"]
            m_tipo = act.get("tipo_novedad") or orig_rec.get("tipo_novedad", "ACTIVACION")
            if m_tipo == "PARTIAL_PERIOD":
                motivo = f"Continuación de cobro parcial mes anterior por {act['dia']} días facturados (+${act['valor']:,.2f} COP)."
            else:
                motivo = f"Activación mes anterior liquidada por {act['dia']} días facturados (+${act['valor']:,.2f} COP)."
            prev_extra = _build_movement_extra_info(orig_rec)

            m_rec = MovementRecord(
                marquilla=act["marquilla"],
                nombre_tenedor=act.get("nombre_tenedor") or tenedor_by_marquilla.get(act["marquilla"], "N/A"),
                tipo_novedad=m_tipo,
                fecha_original=f_orig,
                mes_periodo="PREV",
                dia_original=d_orig,
                dia_comercial=comm_d,
                infraestructura=infra,
                proveedor=prov_name,
                valor_monetario=act["valor"],
                dias_impactados=act["dia"],
                source="BACKUP_JD_CURRENT",
                contributes_to_calculation=True,
                motivo_calculo=motivo,
                extra_info=prev_extra
            )
            movement_records.append(m_rec.to_dict())

        for canc in i_cancelaciones:
            orig_rec = next((r for r in cancelations_prev_list if r.get("marquilla") == canc["marquilla"]), {})
            f_orig = orig_rec.get("fecha_final_facturacion")
            d_orig = f_orig.day if f_orig else None
            comm_d = to_commercial_day(f_orig) if f_orig else 30
            m_rec = MovementRecord(
                marquilla=canc["marquilla"],
                nombre_tenedor=canc.get("nombre_tenedor") or tenedor_by_marquilla.get(canc["marquilla"], "N/A"),
                tipo_novedad="CANCELACION",
                fecha_original=f_orig,
                mes_periodo="PREV",
                dia_original=d_orig,
                dia_comercial=comm_d,
                infraestructura=infra,
                proveedor=prov_name,
                valor_monetario=canc["valor"],
                dias_impactados=canc["dia"],
                source="BACKUP_JD_CURRENT",
                contributes_to_calculation=True,
                motivo_calculo=f"Cancelación mes anterior descontada por {canc['dia']} días (-${canc['valor']:,.2f} COP).",
                extra_info=_build_movement_extra_info(orig_rec),
            )
            movement_records.append(m_rec.to_dict())

        for act in r_activaciones:
            orig_rec = next((r for r in curr_novs if r.get("marquilla") == act["marquilla"] and r.get("tipo_novedad") == "ACTIVACION"), {})
            f_orig = orig_rec.get("fecha_inicio_facturacion") or orig_rec.get("fecha_inicio_servicio")
            d_orig = f_orig.day if f_orig else None
            comm_d = to_commercial_day(f_orig) if f_orig else (30 - act["dias"] if act["dias"] < 30 else 1)
            custom_motive = act.get("motivo_calculo")
            default_motive = f"Activación mes actual liquidada por {act['dias']} días activos (+${act['valor']:,.2f} COP)."
            curr_extra = _build_movement_extra_info(orig_rec)

            m_rec = MovementRecord(
                marquilla=act["marquilla"],
                nombre_tenedor=act.get("nombre_tenedor") or tenedor_by_marquilla.get(act["marquilla"], "N/A"),
                tipo_novedad="ACTIVACION",
                fecha_original=f_orig,
                mes_periodo="CURR",
                dia_original=d_orig,
                dia_comercial=comm_d,
                infraestructura=infra,
                proveedor=prov_name,
                valor_monetario=act["valor"],
                dias_impactados=act["dias"],
                source="BACKUP_JD_CURRENT",
                contributes_to_calculation=True,
                motivo_calculo=custom_motive or default_motive,
                extra_info=curr_extra
            )
            movement_records.append(m_rec.to_dict())

        for canc in r_cancelaciones:
            orig_rec = next((r for r in curr_novs if r.get("marquilla") == canc["marquilla"] and r.get("tipo_novedad") in ("CANCELACION", "VARIACION_DIAS_CONTINUACION")), {})
            f_orig = orig_rec.get("fecha_final_facturacion")
            d_orig = f_orig.day if f_orig else None
            comm_d = to_commercial_day(f_orig) if f_orig else 30
            custom_motive = canc.get("motivo_calculo")
            default_motive = f"Cancelación mes actual liquidada por {canc['dias_sin_facturar']} días sin facturar (-${canc['valor']:,.2f} COP)."
            m_rec = MovementRecord(
                marquilla=canc["marquilla"],
                nombre_tenedor=canc.get("nombre_tenedor") or tenedor_by_marquilla.get(canc["marquilla"], "N/A"),
                tipo_novedad="CANCELACION",
                fecha_original=f_orig,
                mes_periodo="CURR",
                dia_original=d_orig,
                dia_comercial=comm_d,
                infraestructura=infra,
                proveedor=prov_name,
                valor_monetario=canc["valor"],
                dias_impactados=canc["dias_sin_facturar"],
                source="BACKUP_JD_CURRENT",
                contributes_to_calculation=True,
                motivo_calculo=custom_motive or default_motive,
                extra_info=_build_movement_extra_info(
                    orig_rec,
                    {"es_continuacion_sin_cancelacion": bool(canc.get("es_continuacion_sin_cancelacion"))},
                ),
            )
            movement_records.append(m_rec.to_dict())

        total_eval_infra = len([
            r for r in provider_records
            if not resolver.is_phantom_zero_tariff(resolver.resolve(r.get("descripcion_servicio", "")))
            and resolver.resolve(r.get("descripcion_servicio", "")).display_key == infra
        ])

        missing_evidence_flag = evaluate_missing_operational_evidence(
            infra=infra,
            qty_prev=qty_prev,
            qty_curr=qty_curr,
            delta_real=diferencia_real,
            total_evaluated=total_eval_infra,
            tolerance=tolerance,
        )
        if missing_evidence_flag is not None:
            human_review_flags_by_infra.setdefault(infra, []).append(missing_evidence_flag.to_dict())

        trace.mathematical_breakdown.append(
            f"Infraestractura: {infra} | NovedadesPrev: {i_neto:.2f} | NovedadesCurr: {r_neto:.2f} | "
            f"AjusteAnual: {ajuste_tarifario_anual:.2f} | DeltaMotor: {res_motor:.2f} | "
            f"DeltaReal: {diferencia_real:.2f} | Diff: {diferencia_absoluta:.2f} | "
            f"Tol: {tolerance:.2f} (Líneas: {contributing_lines}) | "
            f"Status: {status} ({motivo_status})"
        )

        kb_applied_records = kb_applied_by_infra.get(infra, [])
        human_review_flags = human_review_flags_by_infra.get(infra, [])
        if kb_applied_records or human_review_flags:
            trace.mathematical_breakdown.append(
                f"KnowledgeAudit: {infra} | AppliedRules={len(kb_applied_records)} | "
                f"HumanReviewFlags={len(human_review_flags)}"
            )

        results[infra] = {
            "status": status,
            "absorbido_redondeo": absorbido_redondeo,
            "motivo_status": motivo_status,
            "tolerancia_aplicada": tolerance,
            "base_tolerance": base_tolerance,
            "contributing_lines": contributing_lines,
            "tolerance": tolerance,
            "diferencia_absoluta": diferencia_absoluta,
            "contraprestacion": round(c, 2),
            "contraprestacion_prev": round(c_prev, 2),
            "r55": round(r55, 2),
            "contraprestacion_base": round(c, 2),
            "tarifa_diaria_55": round(r55, 2),
            "cantidad_prev": qty_prev,
            "cantidad_curr": qty_curr,
            "diferencia_cantidad": qty_diff,
            "diferencia": diferencia_real,
            "resultado_final": res_motor,
            "gap": round(res_motor - diferencia_real, 2),
            "exceso_tarifa_detectado": exceso_tarifa_detectado,
            "ajuste_tarifario_anual": ajuste_tarifario_anual,
            "tasa_ajuste": allowed_rate if month_current.month == 1 else 0.0,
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
            "movements_evidence": {
                "total_evaluated": total_eval_infra,
                "total_contributing": len(movement_records),
                "activaciones_count": sum(1 for m in movement_records if m.get("tipo_novedad") == "ACTIVACION"),
                "cancelaciones_count": sum(1 for m in movement_records if m.get("tipo_novedad") == "CANCELACION"),
                "partial_period_count": sum(1 for m in movement_records if m.get("tipo_novedad") == "PARTIAL_PERIOD"),
                "no_event_count": max(0, total_eval_infra - len(movement_records)),
                "records": movement_records
            },
            "trace": trace.to_dict(),
            "knowledge_audit": {
                "registry_version": KNOWLEDGE_REGISTRY_VERSION,
                "applied_rules": kb_applied_records,
                "human_review_flags": human_review_flags,
                "requires_human_review": len(human_review_flags) > 0,
            },
        }

    return results

