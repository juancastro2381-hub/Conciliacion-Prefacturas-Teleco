"""
Unit tests for Deterministic Reconciliation Knowledge Registry, Case Library,
and Billing Commencement Semantics (reconciliation_knowledge.py).
"""
import datetime
import pytest

from src.domain.services.reconciliation_knowledge import (
    KNOWLEDGE_REGISTRY_VERSION,
    KNOWLEDGE_RULE_REGISTRY,
    RECONCILIATION_CASE_LIBRARY,
    BillingCommencementDecision,
    HumanReviewFlag,
    evaluate_billing_commencement_rule,
    evaluate_cross_period_remapping,
    evaluate_duplicate_activation_conflict,
    evaluate_missing_operational_evidence,
    evaluate_new_service_day1_commencement,
    evaluate_unmapped_backup_record,
    get_approved_rule,
    list_approved_rules,
    list_reconciliation_cases,
)


def test_knowledge_registry_immutability_and_metadata():
    assert KNOWLEDGE_REGISTRY_VERSION == "1.1.0"
    assert len(KNOWLEDGE_RULE_REGISTRY) == 12
    assert len(RECONCILIATION_CASE_LIBRARY) == 11

    # MappingProxyType prevents runtime mutation
    with pytest.raises(TypeError):
        KNOWLEDGE_RULE_REGISTRY["KB-R-999"] = None  # type: ignore[index]
    with pytest.raises(TypeError):
        RECONCILIATION_CASE_LIBRARY["KB-C-999"] = None  # type: ignore[index]

    rules = list_approved_rules()
    assert len(rules) == 12
    for r in rules:
        assert r["approval_status"] == "APPROVED"
        assert r["rule_version"] == "1.0.0"
        assert len(r["preconditions"]) >= 1
        assert len(r["required_evidence"]) >= 1
        assert len(r["regression_test_refs"]) >= 1

    cases = list_reconciliation_cases()
    assert len(cases) == 11
    for c in cases:
        assert len(c["regression_test_ids"]) >= 1
        assert len(c["related_rule_ids"]) >= 1
        for rid in c["related_rule_ids"]:
            assert get_approved_rule(rid).approval_status == "APPROVED"

    # Frozen dataclasses prevent silent mutation
    decision = BillingCommencementDecision(action="NO_MOVEMENT")
    with pytest.raises(AttributeError):
        decision.action = "APPLY_MOVEMENT"  # type: ignore[misc]

    flag = HumanReviewFlag(
        marquilla="MQ1",
        infraestructura="MIXTO",
        rule_id="KB-R-004",
        rule_version="1.0.0",
        review_reason="test",
    )
    with pytest.raises(AttributeError):
        flag.requires_human_review = False  # type: ignore[misc]


def test_get_approved_rule_unknown_raises():
    with pytest.raises(ValueError):
        get_approved_rule("KB-R-DOES-NOT-EXIST")


def test_get_approved_rule_rejects_unapproved_status(monkeypatch):
    import src.domain.services.reconciliation_knowledge as rk
    from dataclasses import replace

    draft_rule = replace(rk.KNOWLEDGE_RULE_REGISTRY["KB-R-001"], approval_status="DRAFT")
    patched = dict(rk.KNOWLEDGE_RULE_REGISTRY)
    patched["KB-R-001"] = draft_rule
    monkeypatch.setattr(rk, "KNOWLEDGE_RULE_REGISTRY", patched)

    with pytest.raises(ValueError, match="no está aprobada"):
        rk.get_approved_rule("KB-R-001")


def test_kb_r001_july30_service_aug1_billing():
    """Req 1 & 3: Service starts July 30, billing starts August 1 -> CURR ACTIVACION 30d."""
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=True,
        val_prev_55=0.0,
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=2756.776,
        init_serv=datetime.date(2026, 7, 30),
        init_fact=datetime.date(2026, 8, 1),
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "APPLY_MOVEMENT"
    assert dec.target_period == "CURR"
    assert dec.tipo_novedad == "ACTIVACION"
    assert dec.dias_impactados == 30
    assert dec.rule_id == "KB-R-001"
    assert dec.rule_version == "1.0.0"
    assert dec.case_id == "KB-C-001"
    assert dec.requires_human_review is False


def test_kb_r005_explicit_prev_billing_start():
    """Req 2: Service and billing both start in PREV on Day 30 -> PREV ACTIVACION 30d."""
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=True,
        val_prev_55=0.0,
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=2756.776,
        init_serv=datetime.date(2026, 7, 30),
        init_fact=datetime.date(2026, 7, 30),
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "APPLY_MOVEMENT"
    assert dec.target_period == "PREV"
    assert dec.tipo_novedad == "ACTIVACION"
    assert dec.dias_impactados == 30
    assert dec.rule_id == "KB-R-005"
    assert dec.requires_human_review is False


def test_kb_r002_positive_partial_billing():
    """Req 9: Positive partial billing in previous month -> PREV PARTIAL_PERIOD."""
    r55 = 2756.776
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=True,
        val_prev_55=round(r55 * 2, 2),
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=r55,
        init_serv=datetime.date(2026, 7, 28),
        init_fact=datetime.date(2026, 8, 1),
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "APPLY_MOVEMENT"
    assert dec.target_period == "PREV"
    assert dec.tipo_novedad == "PARTIAL_PERIOD"
    assert dec.dias_impactados == 28
    assert dec.rule_id == "KB-R-002"
    assert dec.case_id == "KB-C-004"


def test_kb_r003_absent_prev_prefactura_no_synthetic_activation():
    """Req 8 & 20: Absent from prev_details_map -> NO_MOVEMENT even with Day-30 / Aug-1."""
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=False,
        val_prev_55=0.0,
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=2756.776,
        init_serv=datetime.date(2026, 7, 30),
        init_fact=datetime.date(2026, 8, 1),
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "NO_MOVEMENT"
    assert dec.dias_impactados == 0
    assert dec.rule_id == "KB-R-003"
    assert dec.requires_human_review is False


def test_kb_r004_missing_billing_start_date_flags_review():
    """Req 5 & 18: Missing billing start date with $0.00 prev and >0 curr -> FLAG_HUMAN_REVIEW."""
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=True,
        val_prev_55=0.0,
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=2756.776,
        init_serv=datetime.date(2026, 7, 30),
        init_fact=None,
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "FLAG_HUMAN_REVIEW"
    assert dec.dias_impactados == 0
    assert dec.rule_id == "KB-R-004"
    assert dec.requires_human_review is True
    assert "ausente" in (dec.review_reason or "").lower()


def test_kb_r004_contradictory_dates_flags_review():
    """Req 6 & 18: fecha_inicio_facturacion < fecha_inicio_servicio -> FLAG_HUMAN_REVIEW."""
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=True,
        val_prev_55=0.0,
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=2756.776,
        init_serv=datetime.date(2026, 7, 30),
        init_fact=datetime.date(2026, 7, 15),
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "FLAG_HUMAN_REVIEW"
    assert dec.dias_impactados == 0
    assert dec.rule_id == "KB-R-004"
    assert dec.requires_human_review is True
    assert "contradictorias" in (dec.review_reason or "").lower()


def test_kb_r004_mid_month_zero_prev_ambiguous_flags_review():
    """Req 7 & 18: Present $0.00 with mid-month service start (day 15 != 30) & Day-1 curr billing -> FLAG_HUMAN_REVIEW."""
    dec = evaluate_billing_commencement_rule(
        present_in_prev_prefactura=True,
        val_prev_55=0.0,
        val_curr_55=82703.28,
        full_month_rate_prev=82703.28,
        r55_prev=2756.776,
        init_serv=datetime.date(2026, 7, 15),
        init_fact=datetime.date(2026, 8, 1),
        month_current=datetime.date(2026, 8, 31),
    )
    assert dec.action == "FLAG_HUMAN_REVIEW"
    assert dec.dias_impactados == 0
    assert dec.rule_id == "KB-R-004"
    assert dec.requires_human_review is True


def test_kb_r001_feb28_feb29_day31_calendar_cases():
    """Req 10 & 11: Feb 28 (non-leap vs leap), Feb 29 (leap), and Day 31."""
    # Non-leap Feb 28 -> Day 30 -> CURR ACTIVACION
    d_nonleap = evaluate_billing_commencement_rule(
        True, 0.0, 31013.41, 31013.41, 1033.78,
        datetime.date(2026, 2, 28), datetime.date(2026, 3, 1), datetime.date(2026, 3, 31),
    )
    assert d_nonleap.action == "APPLY_MOVEMENT"
    assert d_nonleap.target_period == "CURR"
    assert d_nonleap.dias_impactados == 30
    assert d_nonleap.rule_id == "KB-R-001"

    # Leap Feb 28 -> commercial day 28 != 30 -> ambiguous -> FLAG_HUMAN_REVIEW
    d_leap_28 = evaluate_billing_commencement_rule(
        True, 0.0, 31013.41, 31013.41, 1033.78,
        datetime.date(2024, 2, 28), datetime.date(2024, 3, 1), datetime.date(2024, 3, 31),
    )
    assert d_leap_28.action == "FLAG_HUMAN_REVIEW"
    assert d_leap_28.dias_impactados == 0
    assert d_leap_28.rule_id == "KB-R-004"

    # Leap Feb 29 -> commercial day 30 -> CURR ACTIVACION
    d_leap_29 = evaluate_billing_commencement_rule(
        True, 0.0, 31013.41, 31013.41, 1033.78,
        datetime.date(2024, 2, 29), datetime.date(2024, 3, 1), datetime.date(2024, 3, 31),
    )
    assert d_leap_29.action == "APPLY_MOVEMENT"
    assert d_leap_29.target_period == "CURR"
    assert d_leap_29.dias_impactados == 30
    assert d_leap_29.rule_id == "KB-R-001"

    # Calendar day 31 -> commercial day 30 -> CURR ACTIVACION
    d_31 = evaluate_billing_commencement_rule(
        True, 0.0, 82703.28, 82703.28, 2756.776,
        datetime.date(2026, 7, 31), datetime.date(2026, 8, 1), datetime.date(2026, 8, 31),
    )
    assert d_31.action == "APPLY_MOVEMENT"
    assert d_31.target_period == "CURR"
    assert d_31.dias_impactados == 30
    assert d_31.rule_id == "KB-R-001"


def test_kb_r010_day1_new_service_and_continuing_guard():
    """KB-R-010: Unidad nueva en Day-1 CURR activa 30d; contratos continuos o KB-R-003 no fabrican activación."""
    new_curr = evaluate_new_service_day1_commencement(
        present_in_prev_prefactura=False,
        present_in_curr_prefactura=True,
        infra_in_prev_summary=False,
        val_curr_55=400000.0,
        init_serv=datetime.date(2026, 9, 1),
        init_fact=datetime.date(2026, 9, 1),
        month_current=datetime.date(2026, 9, 30),
    )
    assert new_curr.action == "APPLY_MOVEMENT"
    assert new_curr.target_period == "CURR"
    assert new_curr.tipo_novedad == "ACTIVACION"
    assert new_curr.dias_impactados == 30
    assert new_curr.rule_id == "KB-R-010"
    assert new_curr.case_id == "KB-C-010"

    # Continuing contract (UFINET 42UR 02A21U42 pattern) -> NO_MOVEMENT
    continuing = evaluate_new_service_day1_commencement(
        present_in_prev_prefactura=True,
        present_in_curr_prefactura=True,
        infra_in_prev_summary=True,
        val_curr_55=4056497.43,
        init_serv=datetime.date(2020, 1, 30),
        init_fact=datetime.date(2026, 9, 1),
        month_current=datetime.date(2026, 9, 30),
    )
    assert continuing.action == "NO_MOVEMENT"

    # KB-R-003 protection: mid-month PREV service start absent from PREV -> NO_MOVEMENT
    mid_prev = evaluate_new_service_day1_commencement(
        present_in_prev_prefactura=False,
        present_in_curr_prefactura=True,
        infra_in_prev_summary=False,
        val_curr_55=165000.0,
        init_serv=datetime.date(2026, 7, 15),
        init_fact=datetime.date(2026, 8, 1),
        month_current=datetime.date(2026, 8, 31),
    )
    assert mid_prev.action == "NO_MOVEMENT"

    # Missing billing start date on Day-1 new service -> FLAG_HUMAN_REVIEW
    missing_fact = evaluate_new_service_day1_commencement(
        present_in_prev_prefactura=False,
        present_in_curr_prefactura=True,
        infra_in_prev_summary=False,
        val_curr_55=400000.0,
        init_serv=datetime.date(2026, 9, 1),
        init_fact=None,
        month_current=datetime.date(2026, 9, 30),
    )
    assert missing_fact.action == "FLAG_HUMAN_REVIEW"
    assert missing_fact.requires_human_review is True
    assert missing_fact.rule_id == "KB-R-004"


def test_kb_r011_missing_evidence_and_unmapped_guards():
    """KB-R-011: Missing JD evidence escalates flag; non-billed catalog rows do not trigger false alerts."""
    missing = evaluate_missing_operational_evidence(
        infra="07 UNIDADES DE RACK",
        qty_prev=0,
        qty_curr=1,
        delta_real=432692.63,
        total_evaluated=0,
        tolerance=1.0,
    )
    assert missing is not None
    assert missing.flag_code == "MISSING_OPERATIONAL_EVIDENCE"
    assert missing.rule_id == "KB-R-011"
    assert missing.requires_human_review is True

    # Non-billed historical catalog row (CLARO FIJO_TV METROS) -> None
    catalog_only = evaluate_unmapped_backup_record(
        marquilla="TV001",
        raw_desc="CLARO FIJO_TV METROS",
        canonical_key="CLARO FIJO_TV METROS",
        novedades_list=["MES_COMPLETO"],
        in_prefactura_details=False,
        valor_total_servicio=0.0,
    )
    assert catalog_only is None

    # Active unmapped BackUp row -> HumanReviewFlag
    active_unmapped = evaluate_unmapped_backup_record(
        marquilla="XX01",
        raw_desc="SERVICIO ESPECIAL DESCONOCIDO",
        canonical_key="SERVICIO ESPECIAL DESCONOCIDO",
        novedades_list=["ACTIVACION"],
        in_prefactura_details=False,
        valor_total_servicio=100000.0,
    )
    assert active_unmapped is not None
    assert active_unmapped.flag_code == "UNMAPPED_ZERO_TARIFF_CATEGORY"
    assert active_unmapped.rule_id == "KB-R-011"


def test_kb_r012_duplicate_and_remapping_guards():
    """KB-R-012: Conflicting duplicate activation flagged; shared multi-service marquillas preserved."""
    dup = evaluate_duplicate_activation_conflict(
        marquilla="01A48U06",
        infra="07 UNIDADES DE RACK",
        first_record={"descripcion_servicio": "7UR_UFINET", "row_num": 10},
        duplicate_record={"descripcion_servicio": "07 UNIDADES DE RACK", "row_num": 11},
    )
    assert dup.flag_code == "DUPLICATE_ACTIVATION_CONFLICT"
    assert dup.rule_id == "KB-R-012"
    assert dup.requires_human_review is True

    # Legitimate shared CW marquilla (DATOS -> DATOS + MIXTO): NOT flagged
    shared = evaluate_cross_period_remapping(
        marquilla="72A03B15",
        prev_infras={"DATOS"},
        curr_infras={"DATOS", "MIXTO"},
        target_infra="MIXTO",
    )
    assert shared is None

    # Disjoint category shift (VIDEO -> DATOS): flagged
    disjoint = evaluate_cross_period_remapping(
        marquilla="MQ_SHIFT",
        prev_infras={"VIDEO"},
        curr_infras={"DATOS"},
        target_infra="DATOS",
    )
    assert disjoint is not None
    assert disjoint.flag_code == "CROSS_PERIOD_REMAPPING_DETECTED"
    assert disjoint.rule_id == "KB-R-012"
