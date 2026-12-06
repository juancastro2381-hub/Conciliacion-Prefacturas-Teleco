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
    get_approved_rule,
    list_approved_rules,
    list_reconciliation_cases,
)


def test_knowledge_registry_immutability_and_metadata():
    assert KNOWLEDGE_REGISTRY_VERSION == "1.0.0"
    assert len(KNOWLEDGE_RULE_REGISTRY) == 8
    assert len(RECONCILIATION_CASE_LIBRARY) == 8

    # MappingProxyType prevents runtime mutation
    with pytest.raises(TypeError):
        KNOWLEDGE_RULE_REGISTRY["KB-R-999"] = None  # type: ignore[index]
    with pytest.raises(TypeError):
        RECONCILIATION_CASE_LIBRARY["KB-C-999"] = None  # type: ignore[index]

    rules = list_approved_rules()
    assert len(rules) == 8
    for r in rules:
        assert r["approval_status"] == "APPROVED"
        assert r["rule_version"] == "1.0.0"
        assert len(r["preconditions"]) >= 1
        assert len(r["required_evidence"]) >= 1
        assert len(r["regression_test_refs"]) >= 1

    cases = list_reconciliation_cases()
    assert len(cases) == 8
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
