# TELECO RECONCILIATION KNOWLEDGE GOVERNANCE

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Knowledge Registry Version:** `1.0.0`  
**Authoritative Implementation:** [`backend/src/domain/services/reconciliation_knowledge.py`](backend/src/domain/services/reconciliation_knowledge.py)  
**Single Calculation Engine:** [`backend/src/domain/services/calculation_engine.py`](backend/src/domain/services/calculation_engine.py)

---

## 1. Governance Architecture & Separation of Concerns

The Reconciliation Knowledge System enforces strict architectural boundaries without duplicating `RuleEngine` (`R-001`..`R-004`) or creating competing calculation paths:

| Layer | Module / Artifact | Responsibility | Mutability |
| :--- | :--- | :--- | :--- |
| **Core Rule Engine (`R-001`..`R-004`)** | [`rule_engine.py`](backend/src/domain/services/rule_engine.py) | Commercial 30-day calendar, IPC adjustment, dual-movement independence, `$1.00 COP` tolerance | Protected, untouched |
| **Business Rule Registry** | `KNOWLEDGE_RULE_REGISTRY` in [`reconciliation_knowledge.py`](backend/src/domain/services/reconciliation_knowledge.py) | Versioned, approved deterministic rules (`KB-R-001`..`KB-R-008`) governing billing vs. service dates, presence, isolation, and escalation | Immutable (`MappingProxyType` + frozen dataclasses) |
| **Reconciliation Case Library** | `RECONCILIATION_CASE_LIBRARY` in [`reconciliation_knowledge.py`](backend/src/domain/services/reconciliation_knowledge.py) | Structured forensic records (`KB-C-001`..`KB-C-008`) linking root cause, evidence pattern, correction, and regression tests | Immutable (`MappingProxyType` + frozen dataclasses) |
| **Source Evidence** | `BackUp JD`, `PREFACTURA_PREV`, `PREFACTURA_CURR` | Read-only inputs parsed by `excel_parser.py`; never mutated | Read-only |
| **Execution & Traceability** | `CalculationEngine` → `knowledge_audit` & `MovementRecord.extra_info` | Evaluates only `APPROVED` rules, logs rule ID/version/evidence, or emits `HumanReviewFlag` | Per-execution deterministic trace |
| **Regression Corpus** | `backend/tests/unit/domain/` & `backend/tests/integration/` | Automated permanent verification gates for every rule and case | Enforced in CI / pytest |

**Core Governance Rule:** The system **never** autonomously learns, infers, or mutates financial rules from historical coincidences or manual corrections. Only explicitly reviewed and approved (`approval_status == "APPROVED"`) rules compiled into the versioned registry may execute.

---

## 2. Centralized Business Rule Registry (`KNOWLEDGE_RULE_REGISTRY` v1.0.0)

| Rule ID | Name | Preconditions | Expected Classification & Period | Financial Impact | Approval & Version | Regression Test Refs |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`KB-R-001`** | Billing Commencement vs. Service Start (Day 30 / Feb → `CURR`) | `present_in_prev_prefactura`, `val_prev_55 == 0.0`, `to_commercial_day(init_serv) == 30` (in `PREV`), `init_fact == Day 1 CURR`, `init_fact >= init_serv`, `val_curr_55 > 0.0` | `ACTIVACION` in `CURR` | `+30 * r55` in `CURR`; `$0` in `PREV` | `APPROVED` `v1.0.0` | `test_kb_r001_july30_service_aug1_billing`, `test_target_comparison_2ee409d2_cw_mixto_and_all_services`, `test_all_17_day30_feb28_records_restored_across_6_comparisons` |
| **`KB-R-002`** | Previous-Period Partial-Billing Continuation (`PARTIAL_PERIOD`) | `present_in_prev_prefactura`, `0.0 < val_prev_55 < full_month - 100`, `init_serv` in `PREV` | `PARTIAL_PERIOD` in `PREV` | `+max(0, 30 - round(val_prev / r55_prev)) * r55` in `PREV` | `APPROVED` `v1.0.0` | `test_kb_r002_positive_partial_billing`, `test_fibra_optica_d710088d_protection_intact` |
| **`KB-R-003`** | Previous-Prefactura Presence Guard (Anti-Synthetic Activation) | `not present_in_prev_prefactura` | `NO_MOVEMENT` (`NONE`) | `$0.00` (never manufacture from default `0.0`) | `APPROVED` `v1.0.0` | `test_kb_r003_absent_prev_prefactura_no_synthetic_activation`, `test_previous_period_reconstruction_guard_requires_billing_evidence` |
| **`KB-R-004`** | Ambiguous / Contradictory Billing Date Human Review Escalation | `init_fact < init_serv`, OR missing `init_fact` (`val_prev==0, val_curr>0`), OR non-Day-30 prev start with `$0.00` prev & Day-1 curr billing | `FLAG_HUMAN_REVIEW` (`NONE`) | `$0.00` (blocks synthetic contribution) | `APPROVED` `v1.0.0` | `test_kb_r004_missing_billing_start_date_flags_review`, `test_kb_r004_contradictory_dates_flags_review`, `test_ambiguous_or_contradictory_dates_flag_human_review_no_synthetic_impact` |
| **`KB-R-005`** | Explicit Previous-Period Day-30 Billing Commencement | `present_in_prev_prefactura`, `val_prev_55 == 0.0`, `val_curr_55 > 0.0`, `to_commercial_day(init_serv) == 30`, `init_fact` in `PREV` (`>= init_serv`) | `ACTIVACION` in `PREV` | `+30 * r55` in `PREV` | `APPROVED` `v1.0.0` | `test_kb_r005_explicit_prev_billing_start`, `test_service_and_billing_both_in_prev_period_day30` |
| **`KB-R-006`** | Mobile Infrastructure Isolation from Fixed Providers | `'MOVIL'` in normalized `descripcion_servicio` or `nombre_operador` | `EXCLUDED_MOBILE` (`NONE`) | `$0.00` (excluded from fixed providers) | `APPROVED` `v1.0.0` | `test_mobile_infrastructure_isolation`, `test_fibra_optica_d710088d_protection_intact` |
| **`KB-R-007`** | Dual-Movement Independence: Billing Commencement + Cancellation | `KB-R-001` (`CURR` `+30d`) + early cancellation in `CURR` (`-(30-d)`) | `ACTIVACION` + `CANCELACION` in `CURR` | `+30*r55 - (30-d)*r55 = +d*r55` net | `APPROVED` `v1.0.0` | `test_day30_prev_service_curr_billing_plus_cancellation_net_consistency` |
| **`KB-R-008`** | Same-Sign Residual & Strict `R-004` `$1.00 COP` Governance | Infrastructure reconciliation evaluation | `CONCILIATION_VERDICT` (`CURR`) | `PASS` iff `abs(delta_motor - diferencia_real) <= 1.00` | `APPROVED` `v1.0.0` | `test_same_sign_reconciliation_and_r004_strict_one_peso_boundary`, `test_r004_strict_one_cop_tolerance_and_rejection_over_one_cop` |

---

## 3. Reconciliation Case Library (`RECONCILIATION_CASE_LIBRARY` v1.0.0)

| Case ID | Domain Category | Reference Case(s) | Root Cause & Approved Resolution | Related Rules |
| :--- | :--- | :--- | :--- | :--- |
| **`KB-C-001`** | Service start vs. billing start date | `2ee409d2` (`MIXTO`, `21A04C38`) | Step 4 ignored `fecha_inicio_facturacion=2026-08-01`; routed via `evaluate_billing_commencement_rule` to `CURR`. | `KB-R-001`, `KB-R-008` |
| **`KB-C-002`** | Day-30 / Feb-28 / Feb-29 commercial calendar | `b6a24cd4`, `88824e2c`, `2ee409d2`, `77a9c2bf`, `7571d883`, `f8e28905` | `0.0 < val_prev_55` blocked legitimate `$0.00` Day-30/Feb-28 rows; restored 17 records in `CURR`. | `KB-R-001`, `KB-R-005` |
| **`KB-C-003`** | Previous-prefactura presence vs. absence | `d710088d` (37 absent rows) | Default `0.0` from missing key treated as partial billing; blocked via `present_in_prev_prefactura`. | `KB-R-003` |
| **`KB-C-004`** | Partial-period billing continuation | `d710088d` (`01FS37S01`), `2ee409d2` (`66T01C12`) | Positive partial prior billing (`2d -> 30d`) classified as `PARTIAL_PERIOD` in `PREV`. | `KB-R-002` |
| **`KB-C-005`** | Duplicate movement / double-counting prevention | `02A34U05`, `27T03C07` | Consolidated multi-month partial variation in Step 3 without double-injecting Step 4. | `KB-R-002` |
| **`KB-C-006`** | Provider classification & mobile isolation | `d710088d` (`CLARO MOVIL`) | Excluded `'MOVIL'` deterministically in `classify_provider`. | `KB-R-006` |
| **`KB-C-007`** | Cancellation & activation independence | `PA02A02C08`, `17A04A13`, `09T04H42`, `09T04H41` | Independent `CURR` `+30d` activation + early `CURR` cancellation per `R-003`. | `KB-R-001`, `KB-R-007` |
| **`KB-C-008`** | Monetary rounding & strict `R-004` `$1.00 COP` | `2ee409d2` (`$0.01`), `88824e2c` (`$3.62`), `f8e28905` (`$5.73`) | Same-sign residual `abs(motor - real)`; `$0.01` absorbed, `>$1.00` remains `FAIL`. | `KB-R-008` |

---

## 4. Future Case Detection, Human Review Escalation & Auditability

When `calculate_conciliation_for_provider` runs on any new comparison:
1. **Detection & Verification:** `evaluate_billing_commencement_rule(...)` inspects `present_in_prev_prefactura`, `val_prev_55`, `val_curr_55`, `fecha_inicio_servicio`, `fecha_inicio_facturacion`, and `month_current`.
2. **Approved Rule Execution:** When all preconditions of `KB-R-001`, `KB-R-002`, or `KB-R-005` hold, the engine applies the rule deterministically, records `kb_rule_id`, `kb_rule_version`, `kb_case_id`, `fecha_inicio_servicio`, and `fecha_inicio_facturacion` inside `MovementRecord.extra_info`, and appends a complete audit entry (including `source_evidence`) to `results[infra]["knowledge_audit"]["applied_rules"]` and `trace.mathematical_breakdown`.
3. **Human Review Escalation:** When evidence is missing, contradictory (`fecha_inicio_facturacion < fecha_inicio_servicio`), or ambiguous (`KB-R-004`), the engine emits **zero** monetary movement and appends a `HumanReviewFlag` to `results[infra]["knowledge_audit"]["human_review_flags"]` with `requires_human_review = True`.
4. **Closure Gate:** Every approved rule or case modification is tied to permanent tests in `test_reconciliation_knowledge.py` and `test_mixto_day30_remediation.py`; no remediation is accepted without passing regression coverage.

---

## 5. Optional Persistent Database Knowledge Registry Proposal *(Proposal Only — Not Migrated)*

Currently, versioned in-code immutable registries (`reconciliation_knowledge.py` + Git + `CalculationSnapshot`) provide strong determinism and zero migration overhead. If Product Owner later authorizes persisting the Knowledge Registry and Case Library in PostgreSQL for UI browsing and formal approval workflows:

- **Proposed Tables:**
  1. `knowledge_rules` (`id UUID PK`, `rule_id VARCHAR(32)`, `rule_version VARCHAR(16)`, `name`, `business_definition`, `preconditions JSONB`, `required_evidence JSONB`, `expected_movement_classification`, `expected_period_assignment`, `financial_impact_semantics`, `known_exceptions JSONB`, `approval_status VARCHAR(16)` CHECK IN `('DRAFT','APPROVED','DEPRECATED')`, `approved_by VARCHAR`, `approved_at TIMESTAMPTZ`, `regression_test_refs JSONB`, `UNIQUE(rule_id, rule_version)`).
  2. `reconciliation_cases` (`id UUID PK`, `case_id VARCHAR(32) UNIQUE`, `title`, `problem_description`, `root_cause`, `source_evidence_pattern`, `correct_business_interpretation`, `approved_correction`, `affected_calculation_layer`, `regression_test_ids JSONB`, `related_rule_ids JSONB`, `reference_comparisons JSONB`, `created_at TIMESTAMPTZ`).
- **Immutability & Ownership Controls:** PostgreSQL `BEFORE UPDATE OR DELETE` trigger (matching Phase 8B `comparison_revalidations` append-only governance) blocking mutations on `APPROVED` rule rows; new behavior requires inserting a new `(rule_id, rule_version)` row reviewed by Domain/Product Owner + Lead Engineer and backed by passing pytest refs.
- **Migration Policy:** Requires explicit Alembic migration approval and zero mutation of historical `comparisons` or `comparison_revalidations`.
