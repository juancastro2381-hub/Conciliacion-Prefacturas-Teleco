import datetime
import pytest
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.services.rule_engine import (
    RuleEngine,
    RuleContext,
    RuleResult,
    BaseRule,
    CommercialCalendar30DaysRule,
    AnnualTariffIPCAdjustmentRule,
    DualMovementIndependenceRule
)


def test_rule_engine_deterministic_priority():
    engine = RuleEngine()
    
    # Custom dummy rule with priority 5 (should run before CommercialCalendar30DaysRule priority 10)
    class HighPriorityRule(BaseRule):
        rule_id = "R-TEST-HIGH"
        rule_version = "1.0.0"
        name = "High Priority Test"
        description = "Runs first"
        priority = 5

        def applies(self, context: RuleContext) -> bool:
            return True

        def evaluate(self, context: RuleContext) -> RuleResult:
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                explanation="High priority test"
            )

    engine.register_rule(HighPriorityRule())

    ctx = RuleContext(
        record={"fecha_inicio_facturacion": datetime.date(2026, 2, 28), "tipo_novedad": "ACTIVACION"},
        provider=ProviderEnum.CW,
        month_current=datetime.date(2026, 2, 1)
    )

    results, trace = engine.evaluate(ctx)
    
    # Verify deterministic execution order sorted by priority (5 then 10 then 20...)
    priorities = [r["priority"] for r in trace.evaluated_rules]
    assert priorities == sorted(priorities)
    assert trace.evaluated_rules[0]["rule_id"] == "R-TEST-HIGH"


def test_rule_conflict_detection():
    engine = RuleEngine()

    class RuleA(BaseRule):
        rule_id = "R-A"
        rule_version = "1.0.0"
        name = "Rule A"
        description = "Affects target_attr"
        priority = 10

        def applies(self, context: RuleContext) -> bool:
            return True

        def evaluate(self, context: RuleContext) -> RuleResult:
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                target_attribute="target_attr",
                value_impact=100.0
            )

    class RuleB(BaseRule):
        rule_id = "R-B"
        rule_version = "1.0.0"
        name = "Rule B"
        description = "Also affects target_attr with lower priority"
        priority = 20

        def applies(self, context: RuleContext) -> bool:
            return True

        def evaluate(self, context: RuleContext) -> RuleResult:
            return RuleResult(
                rule_id=self.rule_id,
                rule_version=self.rule_version,
                name=self.name,
                priority=self.priority,
                applied=True,
                target_attribute="target_attr",
                value_impact=200.0
            )

    engine.register_rule(RuleA())
    engine.register_rule(RuleB())

    ctx = RuleContext(
        record={},
        provider=ProviderEnum.CLARO_FIJO,
        month_current=datetime.date(2026, 3, 1)
    )

    results, trace = engine.evaluate(ctx)

    assert len(trace.conflicts_resolved) == 1
    conflict = trace.conflicts_resolved[0]
    assert conflict["target_attribute"] == "target_attr"
    assert conflict["applied_rule_id"] == "R-A"
    assert len(conflict["discarded_rules"]) == 1
    assert conflict["discarded_rules"][0]["rule_id"] == "R-B"


def test_rule_context_immutability():
    rec = {"marquilla": "TEST01", "dias_facturacion": 28}
    ctx = RuleContext(
        record=rec,
        provider=ProviderEnum.CW,
        month_current=datetime.date(2026, 2, 1)
    )

    # Attempting to mutate RuleContext raises AttributeError because it's a frozen dataclass
    with pytest.raises(AttributeError):
        ctx.allowed_rate = 0.10


def test_six_step_explanation_architecture_all_rules():
    engine = RuleEngine()
    
    ctx = RuleContext(
        record={"novedades": ["ACTIVACION", "CANCELACION"]},
        provider=ProviderEnum.CW,
        month_current=datetime.date(2026, 1, 1),
        allowed_rate=0.051,
        extra_data={
            "base_dec_55": 1000000.0,
            "diferencia_absoluta": 0.50,
            "tolerance": 1.00
        }
    )

    results, trace = engine.evaluate(ctx)
    assert len(trace.evaluated_rules) >= 4

    required_steps = ["conclusion", "found", "evaluated", "evidence", "decided", "result"]

    for rule_data in trace.evaluated_rules:
        metadata = rule_data.get("metadata", {})
        assert "structured_explanation" in metadata, f"Regla {rule_data['rule_id']} no incluye structured_explanation"
        
        struct_exp = metadata["structured_explanation"]
        for step in required_steps:
            assert step in struct_exp, f"Paso '{step}' no encontrado en {rule_data['rule_id']}"
            assert len(struct_exp[step]) > 0, f"El paso '{step}' está vacío en {rule_data['rule_id']}"

        # Verificar que el texto plano explicativo contiene los 6 pasos numerados
        explanation_text = rule_data.get("explanation", "")
        assert "1. Conclusión:" in explanation_text
        assert "2. Qué encontró el motor:" in explanation_text
        assert "3. Qué condición evaluó:" in explanation_text
        assert "4. Qué evidencia utilizó:" in explanation_text
        assert "5. Qué decisión tomó:" in explanation_text
        assert "6. Resultado final:" in explanation_text


def test_r004_zero_lines_tolerance():
    """R-004: All services adhere to the strict 1.00 COP fixed tolerance limit."""
    from src.domain.services.rule_engine import DecimalRoundingToleranceRule

    rule = DecimalRoundingToleranceRule()
    ctx = RuleContext(
        record={"infraestructura": "SERVICIO VACIO"},
        provider=ProviderEnum.CLARO_FIJO,
        month_current=datetime.date(2026, 4, 1),
        extra_data={
            "diferencia_absoluta": 1.50,
            "base_tolerance": 1.00,
            "tolerance": 1.00,
            "contributing_lines": 0
        }
    )
    res = rule.evaluate(ctx)
    assert res.applied is False
    assert res.metadata["absorbed_by_rounding"] is False
    assert res.metadata["tolerance"] == 1.00
    assert res.metadata["contributing_lines"] == 0


def test_r004_small_volume_base_tolerance():
    """R-004: Small-volume services retain base tolerance of $1.00 COP."""
    from src.domain.services.rule_engine import DecimalRoundingToleranceRule

    rule = DecimalRoundingToleranceRule()
    # 50 lines -> 0.005 * 50 = 0.25 COP -> max(1.00, 0.25) = 1.00 COP
    ctx_pass = RuleContext(
        record={"infraestructura": "SERVICIO DE VOZ"},
        provider=ProviderEnum.CLARO_FIJO,
        month_current=datetime.date(2026, 4, 1),
        extra_data={
            "diferencia_absoluta": 0.45,
            "base_tolerance": 1.00,
            "tolerance": 1.00,
            "contributing_lines": 50
        }
    )
    res_pass = rule.evaluate(ctx_pass)
    assert res_pass.applied is True
    assert res_pass.metadata["absorbed_by_rounding"] is True

    # 50 lines with genuine discrepancy of $2.50 COP -> FAIL
    ctx_fail = RuleContext(
        record={"infraestructura": "SERVICIO DE VOZ"},
        provider=ProviderEnum.CLARO_FIJO,
        month_current=datetime.date(2026, 4, 1),
        extra_data={
            "diferencia_absoluta": 2.50,
            "base_tolerance": 1.00,
            "tolerance": 1.00,
            "contributing_lines": 50
        }
    )
    res_fail = rule.evaluate(ctx_fail)
    assert res_fail.applied is False
    assert res_fail.metadata["absorbed_by_rounding"] is False


def test_r004_strict_one_cop_tolerance_and_rejection_over_one_cop():
    """
    R-004: Strict fixed tolerance of $1.00 COP maximum.
    Differences <= $1.00 COP are absorbed as PASS.
    Differences > $1.00 COP (e.g. $4.13 COP or $10.00 COP) are rejected as FAIL.
    """
    from src.domain.services.rule_engine import DecimalRoundingToleranceRule

    rule = DecimalRoundingToleranceRule()

    # Case A: Difference of $0.45 COP <= $1.00 COP -> PASS
    ctx_pass = RuleContext(
        record={"infraestructura": "SERVICIO DE VOZ"},
        provider=ProviderEnum.CLARO_FIJO,
        month_current=datetime.date(2025, 1, 1),
        extra_data={
            "diferencia_absoluta": 0.45,
            "base_tolerance": 1.00,
            "tolerance": 1.00,
            "contributing_lines": 50
        }
    )
    res_pass = rule.evaluate(ctx_pass)
    assert res_pass.applied is True
    assert res_pass.metadata["absorbed_by_rounding"] is True

    # Case B: Difference of $4.13 COP > $1.00 COP -> FAIL (supera umbral máximo rígido de $1.00 COP)
    ctx_fail = RuleContext(
        record={"infraestructura": "SERVICIO DE DATOS"},
        provider=ProviderEnum.CLARO_FIJO,
        month_current=datetime.date(2025, 1, 1),
        extra_data={
            "diferencia_absoluta": 4.13,
            "base_tolerance": 1.00,
            "tolerance": 1.00,
            "contributing_lines": 1297
        }
    )
    res_fail = rule.evaluate(ctx_fail)
    assert res_fail.applied is False
    assert res_fail.metadata["absorbed_by_rounding"] is False


