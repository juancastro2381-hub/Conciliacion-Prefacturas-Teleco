"""
Registro Centralizado de Reglas de Negocio, Biblioteca de Casos y Gobernanza
de Conocimiento para el Motor de Conciliación Teleco.

Principios de diseño:
1. Determinístico e inmutable (sin aprendizaje autónomo ni mutación silenciosa de reglas).
2. Solo las reglas con approval_status == "APPROVED" pueden ejecutarse en producción.
3. Separa explícitamente definiciones de reglas, casos históricos, evidencia de fuente,
   trazabilidad de ejecución y corpus de regresión.
4. No modifica ni duplica R-001..R-004 ni sustituye a CalculationEngine.
"""
from dataclasses import dataclass, field
import datetime
from types import MappingProxyType
from typing import Any

from src.domain.services.commercial_calendar import to_commercial_day

KNOWLEDGE_REGISTRY_VERSION = "1.1.0"


def _coerce_date(dt: datetime.date | datetime.datetime | None) -> datetime.date | None:
    """Coerce datetime to date safely without mutating the input."""
    if isinstance(dt, datetime.datetime):
        return dt.date()
    return dt


@dataclass(frozen=True)
class KnowledgeRuleDefinition:
    """Definición inmutable y versionada de una regla aprobada del conocimiento del negocio."""
    rule_id: str
    name: str
    business_definition: str
    preconditions: tuple[str, ...]
    required_evidence: tuple[str, ...]
    expected_movement_classification: str
    expected_period_assignment: str
    financial_impact_semantics: str
    known_exceptions: tuple[str, ...]
    rule_version: str
    approval_status: str
    regression_test_refs: tuple[str, ...]
    related_core_rules: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "business_definition": self.business_definition,
            "preconditions": list(self.preconditions),
            "required_evidence": list(self.required_evidence),
            "expected_movement_classification": self.expected_movement_classification,
            "expected_period_assignment": self.expected_period_assignment,
            "financial_impact_semantics": self.financial_impact_semantics,
            "known_exceptions": list(self.known_exceptions),
            "rule_version": self.rule_version,
            "approval_status": self.approval_status,
            "regression_test_refs": list(self.regression_test_refs),
            "related_core_rules": list(self.related_core_rules),
        }


@dataclass(frozen=True)
class ReconciliationCaseRecord:
    """Registro inmutable de un caso forense resuelto en la Biblioteca de Casos."""
    case_id: str
    title: str
    problem_description: str
    root_cause: str
    source_evidence_pattern: str
    correct_business_interpretation: str
    approved_correction: str
    affected_calculation_layer: str
    regression_test_ids: tuple[str, ...]
    related_rule_ids: tuple[str, ...]
    reference_comparisons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "title": self.title,
            "problem_description": self.problem_description,
            "root_cause": self.root_cause,
            "source_evidence_pattern": self.source_evidence_pattern,
            "correct_business_interpretation": self.correct_business_interpretation,
            "approved_correction": self.approved_correction,
            "affected_calculation_layer": self.affected_calculation_layer,
            "regression_test_ids": list(self.regression_test_ids),
            "related_rule_ids": list(self.related_rule_ids),
            "reference_comparisons": list(self.reference_comparisons),
        }


@dataclass(frozen=True)
class BillingCommencementDecision:
    """Resultado inmutable de evaluación determinística sobre inicio de servicio vs. facturación."""
    action: str  # "APPLY_MOVEMENT" | "NO_MOVEMENT" | "FLAG_HUMAN_REVIEW"
    target_period: str | None = None  # "PREV" | "CURR" | None
    tipo_novedad: str | None = None  # "ACTIVACION" | "PARTIAL_PERIOD" | None
    dias_impactados: int = 0
    rule_id: str | None = None
    rule_version: str | None = None
    case_id: str | None = None
    requires_human_review: bool = False
    review_reason: str | None = None
    explanation: str = ""
    source_evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "target_period": self.target_period,
            "tipo_novedad": self.tipo_novedad,
            "dias_impactados": self.dias_impactados,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "case_id": self.case_id,
            "requires_human_review": self.requires_human_review,
            "review_reason": self.review_reason,
            "explanation": self.explanation,
            "source_evidence": dict(self.source_evidence),
        }


@dataclass(frozen=True)
class HumanReviewFlag:
    """Marcación inmutable para revisión humana cuando la evidencia de fechas es ambigua o contradictoria."""
    marquilla: str
    infraestructura: str
    rule_id: str
    rule_version: str
    review_reason: str
    source_evidence: dict[str, Any] = field(default_factory=dict)
    requires_human_review: bool = True
    flag_code: str = "HUMAN_REVIEW_REQUIRED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "flag_code": self.flag_code,
            "marquilla": self.marquilla,
            "infraestructura": self.infraestructura,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "review_reason": self.review_reason,
            "source_evidence": dict(self.source_evidence),
            "requires_human_review": self.requires_human_review,
        }


# =============================================================================
# A. CENTRALIZED BUSINESS RULE REGISTRY (Immutable, Approved Rules Only)
# =============================================================================
_RAW_RULES: dict[str, KnowledgeRuleDefinition] = {
    "KB-R-001": KnowledgeRuleDefinition(
        rule_id="KB-R-001",
        name="Inicio de Facturación vs. Inicio Técnico de Servicio (Día 30 / Feb → Activación CURR)",
        business_definition=(
            "La fecha de existencia técnica del servicio (fecha_inicio_servicio) y la fecha de inicio de "
            "responsabilidad de cobro (fecha_inicio_facturacion) son conceptos distintos. Cuando un servicio "
            "inicia técnicamente en el último día comercial del mes anterior (Día 30, 31, 28 Feb no bisiesto "
            "o 29 Feb bisiesto; R-001) con $0.00 facturado en la prefactura anterior, y su fecha explícita "
            "de inicio de facturación es el día 1 del mes actual con cobro activo en la prefactura actual, "
            "la activación facturable pertenece al período actual (CURR)."
        ),
        preconditions=(
            "present_in_prev_prefactura == True",
            "val_prev_55 == 0.0",
            "to_commercial_day(fecha_inicio_servicio) == 30 (en mes anterior)",
            "fecha_inicio_facturacion corresponde al día 1 del mes actual (CURR)",
            "fecha_inicio_facturacion >= fecha_inicio_servicio",
            "val_curr_55 > 0.0",
        ),
        required_evidence=(
            "Fila existente en DETALLE de prefactura anterior con total_55 == 0.0",
            "Fila existente en DETALLE de prefactura actual con total_55 > 0.0",
            "BackUp JD con fecha_inicio_servicio en mes anterior (día comercial 30) y fecha_inicio_facturacion == día 1 mes actual",
        ),
        expected_movement_classification="ACTIVACION",
        expected_period_assignment="CURR",
        financial_impact_semantics="+30 * r55 COP en mes actual (CURR); $0.00 en mes anterior (PREV).",
        known_exceptions=(
            "Si el servicio se cancela posteriormente dentro del mismo mes CURR, la cancelación se liquida de forma independiente (KB-R-007 / R-003).",
            "Si fecha_inicio_facturacion >= día 2 de CURR, aplica el flujo estándar de activación parcial de Paso 3 sin duplicación.",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r001_july30_service_aug1_billing",
            "tests/integration/test_mixto_day30_remediation.py::test_target_comparison_2ee409d2_cw_mixto_and_all_services",
            "tests/integration/test_mixto_day30_remediation.py::test_all_17_day30_feb28_records_restored_across_6_comparisons",
        ),
        related_core_rules=("R-001", "R-003"),
    ),
    "KB-R-002": KnowledgeRuleDefinition(
        rule_id="KB-R-002",
        name="Continuación de Cobro Parcial del Mes Anterior (PARTIAL_PERIOD)",
        business_definition=(
            "Cuando una marquilla inició en el mes anterior y recibió facturación parcial legítima positiva "
            "en la prefactura anterior (0 < val_prev_55 < tarifa_mes_completo - 100), la transición a cobro "
            "completo representa la recuperación de los días no facturados del período anterior."
        ),
        preconditions=(
            "present_in_prev_prefactura == True",
            "0.0 < val_prev_55 < full_month_rate_prev - 100",
            "fecha_inicio_servicio en mes anterior",
        ),
        required_evidence=(
            "Detalle de prefactura anterior con 0 < total_55 < tarifa completa",
            "Registro en BackUp JD con fecha_inicio_servicio en mes anterior",
        ),
        expected_movement_classification="PARTIAL_PERIOD",
        expected_period_assignment="PREV",
        financial_impact_semantics="+max(0, 30 - round(val_prev_55 / r55_prev)) * r55 COP en PREV.",
        known_exceptions=(
            "Si el registro también presenta cobro parcial en el mes actual (Step 3), la variación neta se consolida en Paso 3 sin duplicar en Paso 4.",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r002_positive_partial_billing",
            "tests/integration/test_mixto_day30_remediation.py::test_fibra_optica_d710088d_protection_intact",
        ),
        related_core_rules=("R-001",),
    ),
    "KB-R-003": KnowledgeRuleDefinition(
        rule_id="KB-R-003",
        name="Guardia de Presencia en Prefactura Anterior (Anti-Activación Sintética)",
        business_definition=(
            "Un valor por defecto de $0.00 obtenido de un diccionario cuando una marquilla no existe en el "
            "detalle de la prefactura anterior no constituye evidencia de facturación previa y nunca debe "
            "manufacturar una activación en el período anterior."
        ),
        preconditions=(
            "present_in_prev_prefactura == False",
        ),
        required_evidence=(
            "Ausencia verificada de la clave (marquilla, infraestructura) en prev_details_map",
        ),
        expected_movement_classification="NO_MOVEMENT",
        expected_period_assignment="NONE",
        financial_impact_semantics="$0.00 COP en Paso 4 (no genera movimiento previo sintético).",
        known_exceptions=(
            "Las activaciones nacidas directamente en el mes actual se evalúan por Paso 3 usando fecha_inicio_facturacion.",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r003_absent_prev_prefactura_no_synthetic_activation",
            "tests/integration/test_systemic_calculation_corrections.py::test_previous_period_reconstruction_guard_requires_billing_evidence",
        ),
        related_core_rules=(),
    ),
    "KB-R-004": KnowledgeRuleDefinition(
        rule_id="KB-R-004",
        name="Escalamiento a Revisión Humana por Fechas Faltantes, Ambiguas o Contradictorias",
        business_definition=(
            "Si la evidencia operativa de inicio de facturación está ausente, contradice la fecha técnica "
            "de inicio de servicio (fecha_inicio_facturacion < fecha_inicio_servicio), o presenta $0.00 en "
            "prefactura anterior sin justificación de Día Comercial 30, el motor nunca infiere ni fuerza un "
            "movimiento financiero: preserva $0.00 de impacto y marca el caso para revisión humana."
        ),
        preconditions=(
            "fecha_inicio_facturacion < fecha_inicio_servicio",
            "OR (present_in_prev_prefactura and val_prev_55 == 0.0 and val_curr_55 > 0.0 and fecha_inicio_facturacion is None)",
            "OR (present_in_prev_prefactura and val_prev_55 == 0.0 and val_curr_55 > 0.0 and to_commercial_day(fecha_inicio_servicio) != 30 and init_fact_day == 1)",
        ),
        required_evidence=(
            "Registro BackUp JD con fecha_inicio_servicio y fecha_inicio_facturacion (o ausencia de ésta)",
        ),
        expected_movement_classification="FLAG_HUMAN_REVIEW",
        expected_period_assignment="NONE",
        financial_impact_semantics="$0.00 COP (sin contribución sintética; requiere inspección manual).",
        known_exceptions=(),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r004_missing_billing_start_date_flags_review",
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r004_contradictory_dates_flags_review",
            "tests/integration/test_mixto_day30_remediation.py::test_ambiguous_or_contradictory_dates_flag_human_review_no_synthetic_impact",
        ),
        related_core_rules=("R-004",),
    ),
    "KB-R-005": KnowledgeRuleDefinition(
        rule_id="KB-R-005",
        name="Inicio de Facturación Explícito en Período Anterior (Día 30 PREV)",
        business_definition=(
            "Cuando tanto fecha_inicio_servicio como fecha_inicio_facturacion corresponden explícitamente al "
            "período anterior (con día comercial 30 y presencia con $0.00 en prefactura anterior, y cobro "
            "activo en mes actual), la activación se atribuye al período anterior (PREV)."
        ),
        preconditions=(
            "present_in_prev_prefactura == True",
            "val_prev_55 == 0.0",
            "val_curr_55 > 0.0",
            "to_commercial_day(fecha_inicio_servicio) == 30",
            "fecha_inicio_facturacion pertenece al período anterior (PREV) y >= fecha_inicio_servicio",
        ),
        required_evidence=(
            "Prefactura anterior con $0.00 y BackUp JD con fecha_inicio_facturacion explícita en PREV",
        ),
        expected_movement_classification="ACTIVACION",
        expected_period_assignment="PREV",
        financial_impact_semantics="+30 * r55 COP en período anterior (PREV).",
        known_exceptions=(),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r005_explicit_prev_billing_start",
            "tests/integration/test_mixto_day30_remediation.py::test_service_and_billing_both_in_prev_period_day30",
        ),
        related_core_rules=("R-001",),
    ),
    "KB-R-006": KnowledgeRuleDefinition(
        rule_id="KB-R-006",
        name="Aislamiento de Infraestructura Móvil frente a Proveedores Fijos",
        business_definition=(
            "Las prefacturas auditadas pertenecen exclusivamente a infraestructura fija. Todo registro que "
            "contenga 'MOVIL' en la descripción del servicio o nombre del operador debe excluirse de los "
            "cuatro proveedores fijos."
        ),
        preconditions=("'MOVIL' in normalize_name(descripcion_servicio) or 'MOVIL' in normalize_name(nombre_operador)",),
        required_evidence=("Campos descripcion_servicio y nombre_operador en BackUp JD / Detalle",),
        expected_movement_classification="EXCLUDED_MOBILE",
        expected_period_assignment="NONE",
        financial_impact_semantics="$0.00 COP (excluido del universo fijo).",
        known_exceptions=(),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_novedades_classifier.py::TestClassifyProvider::test_mobile_infrastructure_isolation",
            "tests/integration/test_mixto_day30_remediation.py::test_fibra_optica_d710088d_protection_intact",
        ),
        related_core_rules=(),
    ),
    "KB-R-007": KnowledgeRuleDefinition(
        rule_id="KB-R-007",
        name="Independencia entre Activación de Inicio de Facturación y Cancelación en el Mismo Mes",
        business_definition=(
            "Si un servicio comienza su facturación el día 1 del mes actual (+30 días activación bajo KB-R-001) "
            "y se cancela antes del último día del mes actual (-(30 - días_facturados) días sin facturar), "
            "ambos movimientos deben registrarse e imputarse de manera independiente en CURR (R-003)."
        ),
        preconditions=(
            "Activación elegible por KB-R-001 (CURR +30d)",
            "Cancelación elegible en CURR por fecha_final_facturacion < último día calendario",
        ),
        required_evidence=("BackUp JD con fecha_inicio_facturacion día 1 CURR y fecha_final_facturacion temprana en CURR",),
        expected_movement_classification="ACTIVACION + CANCELACION",
        expected_period_assignment="CURR",
        financial_impact_semantics="+30*r55 (ACTIVACION CURR) - (30-d)*r55 (CANCELACION CURR) = +d*r55 neto.",
        known_exceptions=(),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/integration/test_mixto_day30_remediation.py::test_day30_prev_service_curr_billing_plus_cancellation_net_consistency",
        ),
        related_core_rules=("R-001", "R-003"),
    ),
    "KB-R-008": KnowledgeRuleDefinition(
        rule_id="KB-R-008",
        name="Convención de Mismo Signo y Tolerancia Rígida R-004 ($1.00 COP)",
        business_definition=(
            "Delta Real (v_curr - v_prev) y Delta Motor (i_neto + r_neto + ajuste_anual) comparten la misma "
            "convención algebraica de signos. El residual oficial es abs(delta_motor - diferencia_real) y "
            "solo concilia PASS cuando residual <= $1.00 COP (R-004). Nunca se fuerza PASS comparando valores absolutos."
        ),
        preconditions=("Evaluación financiera final por infraestructura",),
        required_evidence=("resultado_final", "diferencia"),
        expected_movement_classification="CONCILIATION_VERDICT",
        expected_period_assignment="CURR",
        financial_impact_semantics="PASS si abs(delta_motor - diferencia_real) <= 1.00; FAIL en caso contrario.",
        known_exceptions=(),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/integration/test_mixto_day30_remediation.py::test_same_sign_reconciliation_and_r004_strict_one_peso_boundary",
            "tests/unit/domain/test_rule_engine.py::test_r004_strict_one_cop_tolerance_and_rejection_over_one_cop",
        ),
        related_core_rules=("R-004",),
    ),
    "KB-R-009": KnowledgeRuleDefinition(
        rule_id="KB-R-009",
        name="Resolución Canónica de Identidad de Infraestructura y Capacidad",
        business_definition=(
            "Las variantes nominales entre resumen, detalle y BackUp JD (ej. '07 UNIDADES DE RACK' y '7UR_UFINET') "
            "se resuelven determinísticamente hacia una única identidad canónica interna anclada al nombre exacto del "
            "resumen de prefactura, preservando la descripción bruta en trazabilidad y aislando capacidades de rack (7, 21, 42)."
        ),
        preconditions=(
            "provider válido",
            "descripcion_servicio o infraestructura no vacía",
            "prohibido empatar identidades únicamente por igualdad monetaria total_55",
        ),
        required_evidence=(
            "Texto de infraestructura en resumen de prefactura y descripcion_servicio en detalle/BackUp JD",
        ),
        expected_movement_classification="CANONICAL_IDENTITY_CONSOLIDATION",
        expected_period_assignment="CURR",
        financial_impact_semantics="Consolida resumen tarifario y evidencia BackUp JD bajo una sola categoría sin duplicar ni crear tarjetas fantasma.",
        known_exceptions=(
            "Capacidades numéricas distintas (7UR, 21UR, 42UR) nunca se fusionan entre sí.",
            "Una misma marquilla puede coexistir legítimamente en infraestructuras distintas.",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_infrastructure_identity.py::test_ufinet_07ur_canonical_resolution",
            "tests/integration/test_new_service_recognition.py::test_ufinet_0cd0ae66_consolidated_new_service_pass",
        ),
        related_core_rules=("R-001", "R-004"),
    ),
    "KB-R-010": KnowledgeRuleDefinition(
        rule_id="KB-R-010",
        name="Reconocimiento de Servicio o Unidad Nueva con Inicio Día 1 en CURR",
        business_definition=(
            "Cuando una unidad comercial (marquilla, infraestructura canónica) está ausente de la prefactura anterior, "
            "aparece facturada en la prefactura actual con evidencia BackUp JD cuya fecha_inicio_facturacion es el día 1 "
            "del período actual (y >= fecha_inicio_servicio), se reconoce como ACTIVACION de 30 días en CURR sin fabricar movimiento previo."
        ),
        preconditions=(
            "present_in_prev_prefactura == False",
            "present_in_curr_prefactura == True",
            "val_curr_55 > 0.0",
            "fecha_inicio_facturacion == día 1 de month_current",
            "fecha_inicio_facturacion >= fecha_inicio_servicio (si ambas existen)",
        ),
        required_evidence=(
            "Ausencia de (marquilla, infraestructura) en PREFACTURA_PREV Detalle",
            "Presencia en PREFACTURA_CURR Detalle con total_55 > 0",
            "Registro BackUp JD con fecha_inicio_facturacion en día 1 de CURR",
        ),
        expected_movement_classification="ACTIVACION",
        expected_period_assignment="CURR",
        financial_impact_semantics="+30 * r55 COP en CURR; $0.00 en PREV (protege KB-R-003 y contratos continuos existentes).",
        known_exceptions=(
            "Contratos ya existentes en PREFACTURA_PREV con fecha_inicio_facturacion día 1 (ciclo mensual vigente) no son activaciones nuevas.",
            "Registros con fecha_inicio_servicio a mitad del mes previo sin presencia previa respetan KB-R-003 (NO_MOVEMENT).",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r010_day1_new_service_and_continuing_guard",
            "tests/integration/test_new_service_recognition.py::test_new_infrastructure_day1_activation",
        ),
        related_core_rules=("R-001", "R-003", "R-004"),
    ),
    "KB-R-011": KnowledgeRuleDefinition(
        rule_id="KB-R-011",
        name="Escalamiento de Categorías Sin Mapeo y Evidencia Operativa Insuficiente",
        business_definition=(
            "Prohíbe emitir tarjetas financieras PASS sintéticas para categorías BackUp JD con tarifa $0.00 sin resumen asociado, "
            "y exige adjuntar HumanReviewFlag con requires_human_review=True preservando FAIL cuando exista variación de cantidad "
            "o delta monetario > $1.00 COP sin movimientos evaluados en BackUp JD."
        ),
        preconditions=(
            "(total_evaluated == 0 and (qty_curr > qty_prev or abs(delta_real) > DECIMAL_TOLERANCE_COP))",
            "OR (categoría BackUp JD sin resumen ni tarifa $0.00 con novedad activa o presencia en Detalle)",
        ),
        required_evidence=(
            "Conteo de movimientos evaluados en BackUp JD vs variación de cantidad/valor en resumen de prefacturas",
        ),
        expected_movement_classification="FLAG_HUMAN_REVIEW",
        expected_period_assignment="NONE",
        financial_impact_semantics="$0.00 sintético; preserva FAIL cuando residual > $1.00 COP (R-004).",
        known_exceptions=(
            "Filas históricas de catálogo no facturadas MES_COMPLETO ausentes de Detalle (ej. CLARO FIJO_TV METROS) se conservan en trace sin generar alerta falsa ni tarjeta PASS.",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r011_missing_evidence_and_unmapped_guards",
            "tests/integration/test_new_service_recognition.py::test_missing_backup_evidence_preserves_fail_with_review_flag",
        ),
        related_core_rules=("R-004",),
    ),
    "KB-R-012": KnowledgeRuleDefinition(
        rule_id="KB-R-012",
        name="Guardia Anti-Duplicados y Remapeo entre Períodos por Identidad Comercial",
        business_definition=(
            "Evalúa unicidad operativa estrictamente sobre (proveedor, marquilla, infraestructura_canonica): impide doble conteo "
            "cuando coexisten filas conflictivas de activación y marca remapeos reales entre categorías disjuntas, protegiendo "
            "movimientos duales R-003 y marquillas compartidas legítimamente entre distintas infraestructuras."
        ),
        preconditions=(
            "Múltiples filas de ACTIVACION no complementarias para (proveedor, marquilla, infraestructura_canonica)",
            "OR cambio disjunto de infraestructura_canonica para una marquilla entre PREV y CURR sin coexistencia multi-servicio",
        ),
        required_evidence=(
            "Filas de BackUp JD y detalles PREV/CURR indexados por (proveedor, marquilla, infraestructura_canonica)",
        ),
        expected_movement_classification="DUPLICATE_OR_REMAP_GUARD",
        expected_period_assignment="CURR",
        financial_impact_semantics="Evita doble liquidación conservando el primer movimiento determinístico y preservando la evidencia en HumanReviewFlag.",
        known_exceptions=(
            "Activación + Cancelación simultánea en la misma línea bajo R-003 nunca se marca como duplicado.",
            "Marquillas compartidas en distintas infraestructuras (ej. CW DATOS + MIXTO) son válidas.",
        ),
        rule_version="1.0.0",
        approval_status="APPROVED",
        regression_test_refs=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r012_duplicate_and_remapping_guards",
            "tests/integration/test_new_service_recognition.py::test_duplicate_activations_not_double_counted",
        ),
        related_core_rules=("R-003", "R-004"),
    ),
}

KNOWLEDGE_RULE_REGISTRY: MappingProxyType[str, KnowledgeRuleDefinition] = MappingProxyType(_RAW_RULES)


# =============================================================================
# B. RECONCILIATION CASE LIBRARY (Validated Forensic Cases)
# =============================================================================
_RAW_CASES: dict[str, ReconciliationCaseRecord] = {
    "KB-C-001": ReconciliationCaseRecord(
        case_id="KB-C-001",
        title="Fecha de inicio de servicio vs. fecha de inicio de facturación (21A04C38)",
        problem_description=(
            "En CW Jul→Ago 2026 (MIXTO), marquilla 21A04C38 presentó $0.00 en julio y $82,703.28 en agosto. "
            "Inicialmente se clasificó en PREV (Julio) porque fecha_inicio_servicio=2026-07-30."
        ),
        root_cause=(
            "Paso 4 de calculation_engine.py utilizaba únicamente fecha_inicio_servicio e ignoraba "
            "fecha_inicio_facturacion=2026-08-01, asignando a Julio un cobro cuya obligación inició el 1 de Agosto."
        ),
        source_evidence_pattern=(
            "PREFACTURA_PREV Detalle total_55=0.00 | PREFACTURA_CURR Detalle total_55=82703.28 | "
            "BACKUP_JD fecha_inicio_servicio=2026-07-30 (día 30) & fecha_inicio_facturacion=2026-08-01."
        ),
        correct_business_interpretation=(
            "La activación facturable pertenece a Agosto 2026 (CURR) como ACTIVACION de 30 días (+82,703.29 COP). "
            "Julio (PREV) mantiene únicamente 66T01C12 (PARTIAL_PERIOD, +5,513.55 COP)."
        ),
        approved_correction=(
            "Evaluación conjunta de fecha_inicio_servicio y fecha_inicio_facturacion vía evaluate_billing_commencement_rule "
            "enrutando hacia nov_curr_by_infra (CURR) cuando fecha_inicio_facturacion es día 1 de CURR."
        ),
        affected_calculation_layer="calculation_engine.calculate_conciliation_for_provider (Step 4 -> Step 6)",
        regression_test_ids=(
            "tests/integration/test_mixto_day30_remediation.py::test_target_comparison_2ee409d2_cw_mixto_and_all_services",
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r001_july30_service_aug1_billing",
        ),
        related_rule_ids=("KB-R-001", "KB-R-008"),
        reference_comparisons=("2ee409d2-6f3b-489c-8d9c-a492c3cf9592",),
    ),
    "KB-C-002": ReconciliationCaseRecord(
        case_id="KB-C-002",
        title="Activaciones Día 30 / Feb 28 / Feb 29 con $0.00 en prefactura previa",
        problem_description=(
            "17 registros legítimos iniciados en día 30 (o 28 Feb no bisiesto) fueron excluidos por el filtro "
            "0.0 < val_prev_55, causando falsos FAIL masivos en CW y Claro Fijo."
        ),
        root_cause=(
            "El filtro 0.0 < val_prev_55 no distinguió ausencia en prefactura previa de registros existentes con $0.00, "
            "ni consultó fecha_inicio_facturacion para asignar el período correcto (CURR)."
        ),
        source_evidence_pattern=(
            "Marquilla presente en prev_details_map con total_55=0.00, fecha_inicio_servicio en último día comercial (30 / Feb 28 / Feb 29), "
            "fecha_inicio_facturacion día 1 de CURR, total_55 > 0 en CURR."
        ),
        correct_business_interpretation=(
            "Los 17 registros representan activaciones facturables desde el día 1 de CURR (30 días comerciales), "
            "restaurando la exactitud financiera en las 6 comparaciones afectadas."
        ),
        approved_correction="Regla KB-R-001 + KB-R-005 aplicadas desde evaluate_billing_commencement_rule.",
        affected_calculation_layer="calculation_engine.calculate_conciliation_for_provider (Step 4)",
        regression_test_ids=(
            "tests/integration/test_mixto_day30_remediation.py::test_all_17_day30_feb28_records_restored_across_6_comparisons",
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r001_feb28_feb29_day31_calendar_cases",
        ),
        related_rule_ids=("KB-R-001", "KB-R-005"),
        reference_comparisons=(
            "2ee409d2-6f3b-489c-8d9c-a492c3cf9592",
            "b6a24cd4-d268-49f3-a135-dd7a4649edaf",
            "77a9c2bf-2a08-4f0d-ad96-2a7765b26deb",
            "7571d883-6423-4043-b999-8130e5878b66",
            "88824e2c-240b-40bc-a234-164780df9483",
            "f8e28905-5fd7-4940-a660-450ac960d662",
        ),
    ),
    "KB-C-003": ReconciliationCaseRecord(
        case_id="KB-C-003",
        title="Presencia vs. ausencia en prefactura anterior (anti-activación sintética)",
        problem_description=(
            "Registros con fecha_inicio_servicio en mes anterior ausentes de prev_details_map recibían val_prev_55=0.0 "
            "por defecto y fabricaban activaciones sintéticas en Paso 4."
        ),
        root_cause="Uso de prev_details_map.get(key, 0.0) sin verificar key in prev_details_map.",
        source_evidence_pattern="key not in prev_details_map (0 filas en PREFACTURA_PREV Detalle).",
        correct_business_interpretation="Sin presencia previa en prefactura nunca se fabrica movimiento previo en Paso 4.",
        approved_correction="Verificación explícita present_in_prev_prefactura en KB-R-003.",
        affected_calculation_layer="reconciliation_knowledge.evaluate_billing_commencement_rule",
        regression_test_ids=(
            "tests/integration/test_systemic_calculation_corrections.py::test_previous_period_reconstruction_guard_requires_billing_evidence",
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r003_absent_prev_prefactura_no_synthetic_activation",
        ),
        related_rule_ids=("KB-R-003",),
        reference_comparisons=("d710088d-b694-45ca-997e-f04a257662bb",),
    ),
    "KB-C-004": ReconciliationCaseRecord(
        case_id="KB-C-004",
        title="Continuación de facturación parcial (PARTIAL_PERIOD — 01FS37S01 y 66T01C12)",
        problem_description=(
            "Servicios activados en mes anterior con cobro parcial positivo (ej. 2 días en julio) completan "
            "30 días en el mes actual generando un incremento neto positivo en PREV."
        ),
        root_cause="Distinción entre activación nueva completa y continuación parcial entre meses.",
        source_evidence_pattern="present_in_prev_prefactura=True, 0 < val_prev_55 < full_month_rate - 100.",
        correct_business_interpretation="Clasificar como PARTIAL_PERIOD en PREV recuperando (30 - días facturados previos).",
        approved_correction="Preservación de PARTIAL_PERIOD en KB-R-002.",
        affected_calculation_layer="calculation_engine.calculate_conciliation_for_provider (Step 4 & Step 6)",
        regression_test_ids=(
            "tests/integration/test_mixto_day30_remediation.py::test_fibra_optica_d710088d_protection_intact",
            "tests/integration/test_systemic_calculation_corrections.py::test_target_comparison_claro_fijo_fibra_optica_exact_regression",
        ),
        related_rule_ids=("KB-R-002",),
        reference_comparisons=("d710088d-b694-45ca-997e-f04a257662bb", "2ee409d2-6f3b-489c-8d9c-a492c3cf9592"),
    ),
    "KB-C-005": ReconciliationCaseRecord(
        case_id="KB-C-005",
        title="Prevención de doble conteo y movimientos duplicados entre meses parciales",
        problem_description=(
            "Servicios con cobro parcial consecutivo en ambos meses (ej. 02A34U05: 6d -> 16d) o múltiples filas "
            "en detalle sufrían doble conteo entre Paso 3 y Paso 4."
        ),
        root_cause="Inyección simultánea en nov_curr_by_infra y reconstructed_prev_activations sin consolidación previa.",
        source_evidence_pattern="key in prev_details_map con is_prev_partial y actualización en Step 3.",
        correct_business_interpretation="Consolidar variación neta de días en Paso 3 sin duplicar en Paso 4.",
        approved_correction="Consolidación en Paso 3 + salto explícito de reconstructed_prev_activations.",
        affected_calculation_layer="calculation_engine.calculate_conciliation_for_provider (Step 3)",
        regression_test_ids=(
            "tests/integration/test_systemic_calculation_corrections.py::test_partial_service_continuation_prev_and_curr_net_increase",
        ),
        related_rule_ids=("KB-R-002",),
        reference_comparisons=("88824e2c-240b-40bc-a234-164780df9483",),
    ),
    "KB-C-006": ReconciliationCaseRecord(
        case_id="KB-C-006",
        title="Clasificación de proveedores y aislamiento de infraestructura móvil (CLARO MOVIL)",
        problem_description=(
            "39 filas de CLARO MOVIL_FIBRA OPTICA ingresaron al universo fijo CLARO_FIJO causando discrepancia de $4.6M COP."
        ),
        root_cause="Coincidencia amplia por subcadena 'CLARO' sin excluir 'MOVIL'.",
        source_evidence_pattern="'MOVIL' en descripcion_servicio o nombre_operador.",
        correct_business_interpretation="Excluir determinísticamente cualquier fila móvil de los 4 proveedores fijos.",
        approved_correction="Filtro de exclusión en novedades_classifier.classify_provider (KB-R-006).",
        affected_calculation_layer="novedades_classifier.classify_provider",
        regression_test_ids=(
            "tests/unit/domain/test_novedades_classifier.py::TestClassifyProvider::test_mobile_infrastructure_isolation",
        ),
        related_rule_ids=("KB-R-006",),
        reference_comparisons=("d710088d-b694-45ca-997e-f04a257662bb",),
    ),
    "KB-C-007": ReconciliationCaseRecord(
        case_id="KB-C-007",
        title="Independencia de cancelación tras activación de inicio de facturación",
        problem_description=(
            "Marquillas con servicio en día 30 previo ($0.00), inicio de facturación día 1 actual y cancelación "
            "temprana en el mes actual (ej. PA02A02C08, 17A04A13, 09T04H42, 09T04H41)."
        ),
        root_cause="Necesidad de mantener independientes la activación (+30d) y la cancelación (-(30-d)).",
        source_evidence_pattern="ACTIVACION CURR (KB-R-001) coexistiendo con CANCELACION CURR en la misma marquilla.",
        correct_business_interpretation="Registrar ambos movimientos independientemente en CURR; neto = días facturados reales.",
        approved_correction="Preservación de ambos movimientos en nov_curr_by_infra (KB-R-007 / R-003).",
        affected_calculation_layer="calculation_engine.calculate_conciliation_for_provider (Step 3, Step 4 & Step 6)",
        regression_test_ids=(
            "tests/integration/test_mixto_day30_remediation.py::test_day30_prev_service_curr_billing_plus_cancellation_net_consistency",
        ),
        related_rule_ids=("KB-R-001", "KB-R-007"),
        reference_comparisons=(
            "b6a24cd4-d268-49f3-a135-dd7a4649edaf",
            "7571d883-6423-4043-b999-8130e5878b66",
            "f8e28905-5fd7-4940-a660-450ac960d662",
        ),
    ),
    "KB-C-008": ReconciliationCaseRecord(
        case_id="KB-C-008",
        title="Redondeo monetario, tolerancia estricta R-004 ($1.00 COP) y convención de mismo signo",
        problem_description=(
            "Diferencias de centavos ($0.01 en MIXTO 21A04C38) se absorben bajo R-004; diferencias >$1.00 COP "
            "(ej. $3.62 / $5.73 por redondeo IPC masivo en enero) o signos opuestos permanecen en FAIL."
        ),
        root_cause="Límite rígido oficial de $1.00 COP sin coincidencia forzada.",
        source_evidence_pattern="abs(delta_motor - diferencia_real) <= 1.00 vs > 1.00.",
        correct_business_interpretation="No mutar valores ni signos; aceptar solo dentro de $1.00 COP.",
        approved_correction="Preservación estricta de R-004 y convención algebraica de mismo signo (KB-R-008).",
        affected_calculation_layer="calculation_engine & rule_engine (DecimalRoundingToleranceRule)",
        regression_test_ids=(
            "tests/integration/test_mixto_day30_remediation.py::test_same_sign_reconciliation_and_r004_strict_one_peso_boundary",
            "tests/unit/domain/test_rule_engine.py::test_r004_strict_one_cop_tolerance_and_rejection_over_one_cop",
        ),
        related_rule_ids=("KB-R-008",),
        reference_comparisons=(
            "2ee409d2-6f3b-489c-8d9c-a492c3cf9592",
            "88824e2c-240b-40bc-a234-164780df9483",
            "f8e28905-5fd7-4940-a660-450ac960d662",
        ),
    ),
    "KB-C-009": ReconciliationCaseRecord(
        case_id="KB-C-009",
        title="Identidad dividida UFINET 07 UNIDADES DE RACK / 7UR_UFINET (01A48U06)",
        problem_description=(
            "En UFINET Ago->Sep 2026 (0cd0ae66) y Sep->Oct 2026 (30e7e8be), '07 UNIDADES DE RACK' y '7UR_UFINET' se separaban "
            "en dos categorías: un FAIL ($432,692.63 y $378,606.05) sin movimientos y una tarjeta fantasma '7UR_UFINET' en PASS con $0.00."
        ),
        root_cause="Falta de resolución canónica entre prefijos numéricos UR/Unidades y nombres anclados al resumen en map_infrastructure_type.",
        source_evidence_pattern="Resumen '07 UNIDADES DE RACK' + Detalle/BackUp JD '7UR_UFINET' (marquilla 01A48U06, 16d en Sep / 14d KB-R-002 en Oct).",
        correct_business_interpretation=(
            "Ambas descripciones pertenecen a una sola categoría comercial ('07 UNIDADES DE RACK'); en 0cd0ae66 liquida 16d (+432,692.77, residual $0.14 PASS) "
            "y en 30e7e8be recupera 14d previos (+378,606.18, residual $0.13 PASS), sin tarjeta fantasma."
        ),
        approved_correction="Resolución canónica resumen-anclada vía InfrastructureIdentityResolver (KB-R-009).",
        affected_calculation_layer="infrastructure_identity + calculation_engine + calculate_comparison._build_trace_report",
        regression_test_ids=(
            "tests/unit/domain/test_infrastructure_identity.py::test_ufinet_07ur_canonical_resolution",
            "tests/integration/test_new_service_recognition.py::test_ufinet_0cd0ae66_consolidated_new_service_pass",
            "tests/integration/test_new_service_recognition.py::test_ufinet_30e7e8be_continuation_pass",
        ),
        related_rule_ids=("KB-R-009", "KB-R-002", "KB-R-011"),
        reference_comparisons=("0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9", "30e7e8be-79c3-43bd-9057-0f0892717ed5"),
    ),
    "KB-C-010": ReconciliationCaseRecord(
        case_id="KB-C-010",
        title="Unidad comercial o servicio nuevo con inicio de facturación Día 1 clasificado como MES_COMPLETO",
        problem_description=(
            "Un servicio o marquilla ausente de la prefactura anterior que inicia facturación el día 1 de CURR es clasificado "
            "como MES_COMPLETO y omitido en Paso 3 y Paso 4, produciendo Delta Motor $0.00 y FAIL."
        ),
        root_cause="Falta de evaluación cruzada entre ausencia previa, presencia actual y fecha_inicio_facturacion en día 1 CURR.",
        source_evidence_pattern="(marquilla, canonical_infra) not in prev_details_map, curr_val > 0, fecha_inicio_facturacion == día 1 CURR.",
        correct_business_interpretation="Reconocer ACTIVACION CURR de 30 días sin afectar contratos continuos existentes ni fabricar movimientos previos.",
        approved_correction="Evaluación pura vía evaluate_new_service_day1_commencement (KB-R-010) preservando KB-R-003.",
        affected_calculation_layer="reconciliation_knowledge + calculation_engine.calculate_conciliation_for_provider (Step 3)",
        regression_test_ids=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r010_day1_new_service_and_continuing_guard",
            "tests/integration/test_new_service_recognition.py::test_new_infrastructure_day1_activation",
        ),
        related_rule_ids=("KB-R-010",),
        reference_comparisons=(),
    ),
    "KB-C-011": ReconciliationCaseRecord(
        case_id="KB-C-011",
        title="Variación de servicio nuevo o incremento de cantidad sin respaldo operativo en BackUp JD",
        problem_description=(
            "Cuando una infraestructura reporta cantidad_curr > cantidad_prev o variación monetaria > $1.00 COP sin filas en BackUp JD, "
            "faltaba marcación estructurada de revisión humana explicando la ausencia de evidencia."
        ),
        root_cause="Ausencia de guardia explícito de evidencia insuficiente en Step 6 y manejo de categorías no mapeadas.",
        source_evidence_pattern="total_evaluated == 0 con qty_curr > qty_prev o abs(delta_real) > $1.00 COP.",
        correct_business_interpretation="Preservar el veredicto FAIL y adjuntar HumanReviewFlag (MISSING_OPERATIONAL_EVIDENCE) sin inventar movimientos.",
        approved_correction="Guardia pura vía evaluate_missing_operational_evidence y evaluate_unmapped_backup_record (KB-R-011).",
        affected_calculation_layer="reconciliation_knowledge + calculation_engine (Step 6)",
        regression_test_ids=(
            "tests/unit/domain/test_reconciliation_knowledge.py::test_kb_r011_missing_evidence_and_unmapped_guards",
            "tests/integration/test_new_service_recognition.py::test_missing_backup_evidence_preserves_fail_with_review_flag",
        ),
        related_rule_ids=("KB-R-011",),
        reference_comparisons=(),
    ),
}

RECONCILIATION_CASE_LIBRARY: MappingProxyType[str, ReconciliationCaseRecord] = MappingProxyType(_RAW_CASES)


def get_approved_rule(rule_id: str) -> KnowledgeRuleDefinition:
    """Retorna una regla del registro únicamente si está explícitamente APPROVED."""
    rule = KNOWLEDGE_RULE_REGISTRY.get(rule_id)
    if rule is None:
        raise ValueError(f"Regla de conocimiento '{rule_id}' no encontrada en el registro.")
    if rule.approval_status != "APPROVED":
        raise ValueError(f"Regla '{rule_id}' no está aprobada (estado={rule.approval_status}).")
    return rule


def list_approved_rules() -> list[dict[str, Any]]:
    """Retorna la lista serializable y ordenada de todas las reglas aprobadas."""
    return [
        KNOWLEDGE_RULE_REGISTRY[k].to_dict()
        for k in sorted(KNOWLEDGE_RULE_REGISTRY.keys())
        if KNOWLEDGE_RULE_REGISTRY[k].approval_status == "APPROVED"
    ]


def list_reconciliation_cases() -> list[dict[str, Any]]:
    """Retorna la lista serializable y ordenada de todos los casos documentados."""
    return [
        RECONCILIATION_CASE_LIBRARY[k].to_dict()
        for k in sorted(RECONCILIATION_CASE_LIBRARY.keys())
    ]


def evaluate_billing_commencement_rule(
    present_in_prev_prefactura: bool,
    val_prev_55: float,
    val_curr_55: float,
    full_month_rate_prev: float,
    r55_prev: float,
    init_serv: datetime.date | datetime.datetime | None,
    init_fact: datetime.date | datetime.datetime | None,
    month_current: datetime.date | datetime.datetime,
) -> BillingCommencementDecision:
    """
    Evalúa de forma pura y determinística las reglas aprobadas sobre fecha de inicio de
    servicio vs. fecha de inicio de facturación para registros con fecha_inicio_servicio
    en el período anterior (o fechas contradictorias).

    Nunca infiere fechas faltantes ni fuerza movimientos ante evidencia ambigua: en esos
    casos retorna FLAG_HUMAN_REVIEW con 0 impacto financiero.
    """
    init_s = _coerce_date(init_serv)
    init_f = _coerce_date(init_fact)
    curr_m = _coerce_date(month_current)
    assert curr_m is not None

    prev_m = curr_m.month - 1 if curr_m.month > 1 else 12
    prev_y = curr_m.year if curr_m.month > 1 else curr_m.year - 1
    comm_day_serv = to_commercial_day(init_s) if init_s else None

    evidence = {
        "present_in_prev_prefactura": present_in_prev_prefactura,
        "val_prev_55": round(float(val_prev_55), 2),
        "val_curr_55": round(float(val_curr_55), 2),
        "fecha_inicio_servicio": str(init_s) if init_s else None,
        "fecha_inicio_facturacion": str(init_f) if init_f else None,
        "commercial_day_service": comm_day_serv,
        "month_current": f"{curr_m.year}-{curr_m.month:02d}",
    }

    # 1. Fechas contradictorias: inicio de facturación anterior al inicio técnico del servicio
    if init_s is not None and init_f is not None and init_f < init_s:
        rule = get_approved_rule("KB-R-004")
        reason = (
            f"Fechas contradictorias en BackUp JD: fecha_inicio_facturacion ({init_f}) "
            f"precede a fecha_inicio_servicio ({init_s})."
        )
        return BillingCommencementDecision(
            action="FLAG_HUMAN_REVIEW",
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            requires_human_review=True,
            review_reason=reason,
            explanation=reason,
            source_evidence=evidence,
        )

    # 2. CASE B: Marquilla ausente del detalle de la prefactura anterior -> nunca fabricar activación previa
    if not present_in_prev_prefactura:
        rule = get_approved_rule("KB-R-003")
        return BillingCommencementDecision(
            action="NO_MOVEMENT",
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            case_id="KB-C-003",
            explanation="Marquilla ausente en prefactura anterior; no aplica reconstrucción previa.",
            source_evidence=evidence,
        )

    # 3. CASE C: Facturación parcial positiva en prefactura anterior -> PARTIAL_PERIOD en PREV
    if 0.0 < val_prev_55 < full_month_rate_prev - 100:
        rule = get_approved_rule("KB-R-002")
        if r55_prev > 0:
            days_billed_prev = int(round(val_prev_55 / r55_prev, 4))
            dias = max(0, 30 - days_billed_prev)
        else:
            dias = comm_day_serv if comm_day_serv is not None else 0
        if dias > 0:
            return BillingCommencementDecision(
                action="APPLY_MOVEMENT",
                target_period="PREV",
                tipo_novedad="PARTIAL_PERIOD",
                dias_impactados=dias,
                rule_id=rule.rule_id,
                rule_version=rule.rule_version,
                case_id="KB-C-004",
                explanation=f"Continuación de cobro parcial mes anterior ({dias} días recuperados en PREV).",
                source_evidence=evidence,
            )
        return BillingCommencementDecision(
            action="NO_MOVEMENT",
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            case_id="KB-C-004",
            explanation="Cobro parcial previo sin días faltantes por recuperar.",
            source_evidence=evidence,
        )

    # 4. CASE A / D: Presente con $0.00 en prefactura anterior
    if val_prev_55 == 0.0:
        if val_curr_55 <= 0.0:
            return BillingCommencementDecision(
                action="NO_MOVEMENT",
                explanation="Sin facturación activa en el período actual (val_curr_55 <= 0).",
                source_evidence=evidence,
            )

        if init_f is None:
            rule = get_approved_rule("KB-R-004")
            reason = (
                "Fecha de inicio de facturación ausente para servicio con $0.00 en mes anterior "
                "y facturación activa en mes actual; requiere revisión humana."
            )
            return BillingCommencementDecision(
                action="FLAG_HUMAN_REVIEW",
                rule_id=rule.rule_id,
                rule_version=rule.rule_version,
                requires_human_review=True,
                review_reason=reason,
                explanation=reason,
                source_evidence=evidence,
            )

        is_init_fact_curr = (init_f.year == curr_m.year and init_f.month == curr_m.month)
        is_init_fact_prev = (init_f.year == prev_y and init_f.month == prev_m)

        if is_init_fact_curr:
            if init_f.day >= 2:
                return BillingCommencementDecision(
                    action="NO_MOVEMENT",
                    explanation="Inicio de facturación en día >= 2 del mes actual; manejado por flujo estándar de mes actual.",
                    source_evidence=evidence,
                )
            if comm_day_serv == 30 and init_f.day == 1:
                rule = get_approved_rule("KB-R-001")
                return BillingCommencementDecision(
                    action="APPLY_MOVEMENT",
                    target_period="CURR",
                    tipo_novedad="ACTIVACION",
                    dias_impactados=30,
                    rule_id=rule.rule_id,
                    rule_version=rule.rule_version,
                    case_id="KB-C-001",
                    explanation=(
                        f"Servicio iniciado en día comercial 30 ({init_s}) con $0.00 previo e inicio "
                        f"de facturación el {init_f}: activación facturable asignada a CURR (30 días)."
                    ),
                    source_evidence=evidence,
                )
            rule = get_approved_rule("KB-R-004")
            reason = (
                f"Servicio iniciado el {init_s} (día comercial {comm_day_serv} != 30) registra $0.00 en "
                f"prefactura anterior e inicio de facturación el {init_f}; evidencia ambigua requiere revisión humana."
            )
            return BillingCommencementDecision(
                action="FLAG_HUMAN_REVIEW",
                rule_id=rule.rule_id,
                rule_version=rule.rule_version,
                requires_human_review=True,
                review_reason=reason,
                explanation=reason,
                source_evidence=evidence,
            )

        if is_init_fact_prev:
            if comm_day_serv == 30:
                rule = get_approved_rule("KB-R-005")
                return BillingCommencementDecision(
                    action="APPLY_MOVEMENT",
                    target_period="PREV",
                    tipo_novedad="ACTIVACION",
                    dias_impactados=30,
                    rule_id=rule.rule_id,
                    rule_version=rule.rule_version,
                    case_id="KB-C-002",
                    explanation=(
                        f"Inicio de servicio ({init_s}) y de facturación ({init_f}) explícitos en mes anterior "
                        f"(día comercial 30) con $0.00 previo: activación asignada a PREV (30 días)."
                    ),
                    source_evidence=evidence,
                )
            rule = get_approved_rule("KB-R-004")
            reason = (
                f"Inicio de facturación explícito en mes anterior ({init_f}) con $0.00 en prefactura previa "
                f"y día comercial {comm_day_serv} != 30; requiere revisión humana."
            )
            return BillingCommencementDecision(
                action="FLAG_HUMAN_REVIEW",
                rule_id=rule.rule_id,
                rule_version=rule.rule_version,
                requires_human_review=True,
                review_reason=reason,
                explanation=reason,
                source_evidence=evidence,
            )

        rule = get_approved_rule("KB-R-004")
        reason = (
            f"Fecha de inicio de facturación ({init_f}) fuera de los períodos comparados para servicio "
            f"con $0.00 en prefactura anterior; requiere revisión humana."
        )
        return BillingCommencementDecision(
            action="FLAG_HUMAN_REVIEW",
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            requires_human_review=True,
            review_reason=reason,
            explanation=reason,
            source_evidence=evidence,
        )

    return BillingCommencementDecision(
        action="NO_MOVEMENT",
        explanation="Sin ajuste previo requerido.",
        source_evidence=evidence,
    )


def evaluate_new_service_day1_commencement(
    present_in_prev_prefactura: bool,
    present_in_curr_prefactura: bool,
    infra_in_prev_summary: bool,
    val_curr_55: float,
    init_serv: datetime.date | datetime.datetime | None,
    init_fact: datetime.date | datetime.datetime | None,
    month_current: datetime.date | datetime.datetime,
) -> BillingCommencementDecision:
    """
    Evalúa de forma pura (KB-R-010) si un registro clasificado inicialmente como 'MES_COMPLETO'
    corresponde a una activación legítima nueva de día 1 en el período actual (CURR).

    Salvaguardas estrictas:
    - Contratos ya presentes en PREFACTURA_PREV nunca se reclasifican como nuevos.
    - Registros con inicio de servicio a mitad del mes anterior sin presencia previa respetan KB-R-003.
    - Fechas contradictorias o fecha_inicio_facturacion faltante en servicio iniciado el día 1 de CURR
      generan FLAG_HUMAN_REVIEW sin impacto sintético.
    """
    init_s = _coerce_date(init_serv)
    init_f = _coerce_date(init_fact)
    curr_m = _coerce_date(month_current)
    assert curr_m is not None

    prev_m = curr_m.month - 1 if curr_m.month > 1 else 12
    prev_y = curr_m.year if curr_m.month > 1 else curr_m.year - 1

    evidence = {
        "present_in_prev_prefactura": present_in_prev_prefactura,
        "present_in_curr_prefactura": present_in_curr_prefactura,
        "infra_in_prev_summary": infra_in_prev_summary,
        "val_curr_55": round(float(val_curr_55), 2),
        "fecha_inicio_servicio": str(init_s) if init_s else None,
        "fecha_inicio_facturacion": str(init_f) if init_f else None,
        "month_current": f"{curr_m.year}-{curr_m.month:02d}",
    }

    if init_s is not None and init_f is not None and init_f < init_s:
        rule = get_approved_rule("KB-R-004")
        reason = (
            f"Fechas contradictorias en BackUp JD: fecha_inicio_facturacion ({init_f}) "
            f"precede a fecha_inicio_servicio ({init_s})."
        )
        return BillingCommencementDecision(
            action="FLAG_HUMAN_REVIEW",
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            requires_human_review=True,
            review_reason=reason,
            explanation=reason,
            source_evidence=evidence,
        )

    if present_in_prev_prefactura:
        return BillingCommencementDecision(
            action="NO_MOVEMENT",
            explanation="Contrato continuo ya presente en prefactura anterior; no es activación nueva de Día 1.",
            source_evidence=evidence,
        )

    if not present_in_curr_prefactura or val_curr_55 <= 0.0:
        return BillingCommencementDecision(
            action="NO_MOVEMENT",
            explanation="Sin facturación positiva verificada en prefactura actual.",
            source_evidence=evidence,
        )

    if init_f is None:
        if init_s is not None and init_s.year == curr_m.year and init_s.month == curr_m.month and init_s.day == 1:
            rule = get_approved_rule("KB-R-004")
            reason = (
                "Servicio iniciado el día 1 de CURR presente solo en prefactura actual sin fecha_inicio_facturacion "
                "explícita; requiere revisión humana."
            )
            return BillingCommencementDecision(
                action="FLAG_HUMAN_REVIEW",
                rule_id=rule.rule_id,
                rule_version=rule.rule_version,
                requires_human_review=True,
                review_reason=reason,
                explanation=reason,
                source_evidence=evidence,
            )
        return BillingCommencementDecision(
            action="NO_MOVEMENT",
            explanation="Sin fecha_inicio_facturacion para evaluar activación nueva de Día 1.",
            source_evidence=evidence,
        )

    is_fact_day1_curr = (init_f.year == curr_m.year and init_f.month == curr_m.month and init_f.day == 1)
    if not is_fact_day1_curr:
        return BillingCommencementDecision(
            action="NO_MOVEMENT",
            explanation="fecha_inicio_facturacion no corresponde al día 1 del período actual.",
            source_evidence=evidence,
        )

    is_serv_in_curr = init_s is not None and init_s.year == curr_m.year and init_s.month == curr_m.month
    is_serv_day30_prev_new_infra = (
        not infra_in_prev_summary
        and init_s is not None
        and init_s.year == prev_y
        and init_s.month == prev_m
        and to_commercial_day(init_s) == 30
    )

    if init_s is None or is_serv_in_curr or is_serv_day30_prev_new_infra:
        rule = get_approved_rule("KB-R-010")
        return BillingCommencementDecision(
            action="APPLY_MOVEMENT",
            target_period="CURR",
            tipo_novedad="ACTIVACION",
            dias_impactados=30,
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            case_id="KB-C-010",
            explanation=(
                f"Unidad nueva ausente en prefactura anterior con inicio de facturación {init_f} "
                f"y cobro activo en CURR: activación Día 1 asignada a CURR (30 días)."
            ),
            source_evidence=evidence,
        )

    return BillingCommencementDecision(
        action="NO_MOVEMENT",
        explanation="Registro con inicio de servicio anterior sin elegibilidad de activación Día 1 (protección KB-R-003).",
        source_evidence=evidence,
    )


def evaluate_missing_operational_evidence(
    infra: str,
    qty_prev: int,
    qty_curr: int,
    delta_real: float,
    total_evaluated: int,
    tolerance: float = 1.0,
) -> HumanReviewFlag | None:
    """
    Evalúa (KB-R-011) si existe variación positiva de cantidad o discrepancia monetaria > tolerancia
    con cero movimientos evaluados en BackUp JD. Nunca fuerza PASS ni inventa movimientos.
    """
    if total_evaluated != 0:
        return None
    if qty_curr <= qty_prev and abs(delta_real) <= tolerance:
        return None

    rule = get_approved_rule("KB-R-011")
    return HumanReviewFlag(
        flag_code="MISSING_OPERATIONAL_EVIDENCE",
        marquilla="INFRA_LEVEL",
        infraestructura=infra,
        rule_id=rule.rule_id,
        rule_version=rule.rule_version,
        review_reason=(
            f"Evidencia operativa faltante en BackUp JD para '{infra}': cantidad ({qty_prev} -> {qty_curr}) "
            f"o variación facturada (${delta_real:,.2f} COP) sin registros evaluados (0 movimientos)."
        ),
        source_evidence={
            "cantidad_prev": qty_prev,
            "cantidad_curr": qty_curr,
            "delta_real_cop": round(float(delta_real), 2),
            "total_evaluated_backup_jd": total_evaluated,
            "tolerance_cop": round(float(tolerance), 2),
        },
    )


def evaluate_unmapped_backup_record(
    marquilla: str,
    raw_desc: str,
    canonical_key: str,
    novedades_list: list[str],
    in_prefactura_details: bool,
    valor_total_servicio: float = 0.0,
) -> HumanReviewFlag | None:
    """
    Evalúa (KB-R-011) un registro de BackUp JD no mapeado a ningún resumen de prefactura.
    Solo escala alerta cuando hay novedad activa o presencia en Detalle de prefactura, evitando
    falsos positivos para catálogos históricos no facturados (ej. CLARO FIJO_TV METROS MES_COMPLETO).
    """
    has_active_novedad = any(n in ("ACTIVACION", "CANCELACION") for n in novedades_list)
    if not (has_active_novedad or in_prefactura_details):
        return None

    rule = get_approved_rule("KB-R-011")
    return HumanReviewFlag(
        flag_code="UNMAPPED_ZERO_TARIFF_CATEGORY",
        marquilla=marquilla,
        infraestructura=canonical_key,
        rule_id=rule.rule_id,
        rule_version=rule.rule_version,
        review_reason=(
            f"Registro activo o facturado en Detalle con descripción '{raw_desc}' (canónica '{canonical_key}') "
            f"sin categoría tarifaria coincidente en el resumen de prefactura."
        ),
        source_evidence={
            "raw_descripcion_servicio": raw_desc,
            "canonical_key": canonical_key,
            "novedades": list(novedades_list),
            "in_prefactura_details": in_prefactura_details,
            "valor_total_servicio": round(float(valor_total_servicio), 2),
        },
    )


def evaluate_duplicate_activation_conflict(
    marquilla: str,
    infra: str,
    first_record: dict[str, Any],
    duplicate_record: dict[str, Any],
) -> HumanReviewFlag:
    """
    Genera marcación inmutable (KB-R-012) cuando coexisten dos filas de activación conflictivas
    para la misma identidad comercial (proveedor, marquilla, infraestructura_canonica).
    """
    rule = get_approved_rule("KB-R-012")
    return HumanReviewFlag(
        flag_code="DUPLICATE_ACTIVATION_CONFLICT",
        marquilla=marquilla,
        infraestructura=infra,
        rule_id=rule.rule_id,
        rule_version=rule.rule_version,
        review_reason=(
            f"Evidencia duplicada detectada para ({marquilla}, {infra}): múltiples filas de activación en BackUp JD; "
            f"se conserva una única liquidación para prevenir doble conteo."
        ),
        source_evidence={
            "first_record": {
                "raw_descripcion": first_record.get("descripcion_servicio"),
                "row_num": first_record.get("row_num"),
                "fecha_inicio_servicio": str(_coerce_date(first_record.get("fecha_inicio_servicio"))),
                "fecha_inicio_facturacion": str(_coerce_date(first_record.get("fecha_inicio_facturacion"))),
                "dias_facturacion": first_record.get("dias_facturacion"),
            },
            "duplicate_record": {
                "raw_descripcion": duplicate_record.get("descripcion_servicio"),
                "row_num": duplicate_record.get("row_num"),
                "fecha_inicio_servicio": str(_coerce_date(duplicate_record.get("fecha_inicio_servicio"))),
                "fecha_inicio_facturacion": str(_coerce_date(duplicate_record.get("fecha_inicio_facturacion"))),
                "dias_facturacion": duplicate_record.get("dias_facturacion"),
            },
        },
    )


def evaluate_cross_period_remapping(
    marquilla: str,
    prev_infras: set[str],
    curr_infras: set[str],
    target_infra: str,
) -> HumanReviewFlag | None:
    """
    Detecta cambios disjuntos de categoría para una misma marquilla entre PREV y CURR (KB-R-012).
    Nunca marca como remapeo marquillas multi-servicio que mantienen al menos una infraestructura en común.
    """
    if not prev_infras or not curr_infras:
        return None
    if not prev_infras.isdisjoint(curr_infras):
        return None

    rule = get_approved_rule("KB-R-012")
    return HumanReviewFlag(
        flag_code="CROSS_PERIOD_REMAPPING_DETECTED",
        marquilla=marquilla,
        infraestructura=target_infra,
        rule_id=rule.rule_id,
        rule_version=rule.rule_version,
        review_reason=(
            f"Marquilla '{marquilla}' cambió de categoría sin continuidad entre períodos: "
            f"PREV={sorted(prev_infras)} -> CURR={sorted(curr_infras)}."
        ),
        source_evidence={
            "prev_infrastructures": sorted(prev_infras),
            "curr_infrastructures": sorted(curr_infras),
        },
    )
