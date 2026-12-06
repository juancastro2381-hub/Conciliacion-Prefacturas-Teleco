# TELECO KNOWLEDGE SYSTEM FINAL INTEGRITY AUDIT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Target Comparison:** `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` (`CW`, July 2026 → August 2026, `MIXTO`, Marquilla `21A04C38`)  
**Protected Reference Comparison:** `d710088d-b694-45ca-997e-f04a257662bb` (`CLARO_FIJO`, `FIBRA OPTICA`)  
**Audited Documents:** `PHASE_BILLING_START_DATE_SEMANTICS_REMEDIATION.md`, `TELECO_RECONCILIATION_KNOWLEDGE_GOVERNANCE.md`  
**Branch / Base Commit:** `main` @ `74cae9d` (no commit, push, reset, or persistent revalidation executed)

---

## 1. Implementation Verification

Audited all source files, call sites, and data contracts:

| File | Verified State & Role |
| :--- | :--- |
| [`backend/src/domain/services/reconciliation_knowledge.py`](backend/src/domain/services/reconciliation_knowledge.py) | Pure immutable module (`KNOWLEDGE_REGISTRY_VERSION = "1.0.0"`), `MappingProxyType` registries `KNOWLEDGE_RULE_REGISTRY` (`KB-R-001`..`KB-R-008`) and `RECONCILIATION_CASE_LIBRARY` (`KB-C-001`..`KB-C-008`), frozen dataclasses (`KnowledgeRuleDefinition`, `ReconciliationCaseRecord`, `BillingCommencementDecision`, `HumanReviewFlag`), `get_approved_rule`, and `evaluate_billing_commencement_rule`. Zero DB access, zero competing calculation engine. |
| [`backend/src/domain/services/calculation_engine.py`](backend/src/domain/services/calculation_engine.py) | Single authoritative calculation engine. `resolve_previous_period_reconstruction(...)` delegates directly to `evaluate_billing_commencement_rule(...)`. Step 3 checks contradictory dates (`fecha_inicio_facturacion < fecha_inicio_servicio`) before classifying current-month movements; Step 4 routes `CURR` activations (`KB-R-001`) to `nov_curr_by_infra` and `PREV` movements (`KB-R-002`, `KB-R-005`) to `nov_prev_by_infra`; Step 6 emits `MovementRecord.extra_info` (`fecha_inicio_servicio`, `fecha_inicio_facturacion`, `kb_rule_id`, `kb_rule_version`, `kb_case_id`) and `results[infra]["knowledge_audit"]`. |
| [`backend/tests/unit/domain/test_reconciliation_knowledge.py`](backend/tests/unit/domain/test_reconciliation_knowledge.py) | 11 unit tests covering registry immutability, `APPROVED`-only enforcement, `KB-R-001`..`KB-R-005`, Feb 28/29, Day 31, missing/contradictory/ambiguous dates. |
| [`backend/tests/integration/test_mixto_day30_remediation.py`](backend/tests/integration/test_mixto_day30_remediation.py) | 32 integration & real-data tests covering `2ee409d2`, all 17 historical records in `CURR`, all 4 providers, `d710088d` Fibra Óptica protection, future reuse of `KB-R-001`, `KB-R-004` human review flags, `R-004` `$1.00 COP` strict boundary, and order determinism. |
| [`backend/tests/integration/test_historical_revalidation_phase8b.py`](backend/tests/integration/test_historical_revalidation_phase8b.py) | Actual path located under `tests/integration/`. Updated `test_historical_immutability_guarantee` and `test_exact_revalidation_counts` to assert against Phase 8B provenance (`AUTHORITATIVE_SHADOW_PIPELINE`) + added isolated `db_session` immutability test. |
| [`frontend/src/components/comparison/detail/ComparisonServiceCard.tsx`](frontend/src/components/comparison/detail/ComparisonServiceCard.tsx) | Displays authoritative `val.diferencia_absoluta`, `val.status === "PASS"`, signed deltas, labels (`Delta Real Prefactura`, `Delta Motor Calculado`, `Diferencia no justificada`), and R-004 verdict messages. |

---

## 2. Billing Date Semantics Verification (`2ee409d2` / `21A04C38`)

End-to-end source-to-result trace verified against raw Excel files and non-mutating engine execution:
- **Source Evidence:**
  - `PREFACTURA_PREV` (`Detalle` row `1093`): `21A04C38`, `total_55 = $0.00 COP`.
  - `PREFACTURA_CURR` (`Detalle` row `1094`): `21A04C38`, `total_55 = $82,703.28 COP`.
  - `BACKUP_JD` (`Sheet1` row `2615`): `LAZUS_MIXTO`, `fecha_inicio_servicio = 2026-07-30`, `fecha_inicio_facturacion = 2026-08-01`, `fecha_final_facturacion = 2026-08-31`, `novedad = Vigente`, `dias_facturacion = 30`, `valor_total_servicio = 82,703.28`.
- **Engine Execution:**
  - July (`marzo` / `PREV`): `66T01C12` only (`PARTIAL_PERIOD`, `2d`, `+$5,513.55 COP`); `marzo.neto = +$5,513.55`. **Zero** July contribution for `21A04C38`.
  - August (`abril` / `CURR`): `21A04C38` (`ACTIVACION`, `CURR`, `30d`, `+$82,703.29 COP`, `fecha_original = 2026-08-01`, `kb_rule_id = KB-R-001`) + `66A01B14` (`CANCELACION`, `CURR`, `17d`, `-$46,865.19 COP`); `abril.neto = +$35,838.10`.
  - Reconciliation: `Delta Real = +$41,351.64`, `Delta Motor = +$41,351.65`, `Residual = $0.01 COP`, Status **`PASS`** (`R-004`).
- **Generalization & Future Reuse:** Verified zero hardcoded marquilla, date, provider, infrastructure, or COP amounts; `test_reuse_of_approved_rule_kb_r001_in_future_equivalent_comparison` proves deterministic reuse on 2027 dates (`MOVISTAR_FIJO` and `UFINET`).

---

## 3. Knowledge Registry Integrity

- **Runtime Immutability:** `KNOWLEDGE_RULE_REGISTRY` and `RECONCILIATION_CASE_LIBRARY` are wrapped in `MappingProxyType`, and all definitions/decisions/flags are `frozen=True` dataclasses (verified by `test_knowledge_registry_immutability_and_metadata`).
- **`APPROVED`-Only Execution Gate:** `get_approved_rule(rule_id)` verifies `approval_status == "APPROVED"` and raises `ValueError` otherwise (verified by `test_get_approved_rule_unknown_raises` and `test_get_approved_rule_rejects_unapproved_status`).
- **Audit Traceability & Human Review Escalation:** `knowledge_audit` records `registry_version`, `applied_rules` (with `rule_id`, `rule_version`, `case_id`, `source_evidence`), and `human_review_flags` (`KB-R-004`). Missing/contradictory/ambiguous dates produce `$0.00` financial contribution.
- **Regression Ref Integrity:** Automated verification collected all `tests/` nodes and checked all **19** unique node IDs referenced in `regression_test_refs` / `regression_test_ids` → **19/19 verified `[OK]`, 0 missing**.

---

## 4. All Eight Approved Rules (`KB-R-001`..`KB-R-008`)

| Rule ID | Code Enforcement Location | Preconditions Enforced | Test Coverage | Audit Status |
| :--- | :--- | :--- | :--- | :---: |
| `KB-R-001` | `reconciliation_knowledge.evaluate_billing_commencement_rule` → `calculation_engine` Step 4→`CURR` | `present_in_prev_prefactura`, `val_prev==0`, `comm_day==30`, `init_fact==Day 1 CURR`, `val_curr>0` | `test_kb_r001_*`, `test_target_comparison_2ee409d2_*`, `test_all_17_*` | **VERIFIED** |
| `KB-R-002` | `evaluate_billing_commencement_rule` → `calculation_engine` Step 4→`PREV` | `present_in_prev_prefactura`, `0 < val_prev < full_month - 100` | `test_kb_r002_positive_partial_billing`, `test_fibra_optica_d710088d_protection_intact` | **VERIFIED** |
| `KB-R-003` | `evaluate_billing_commencement_rule` (Check 2) | `not present_in_prev_prefactura` → `NO_MOVEMENT` | `test_kb_r003_*`, `test_previous_period_reconstruction_guard_requires_billing_evidence` | **VERIFIED** |
| `KB-R-004` | `calculation_engine` Step 3 (`init_fact < init_serv`) & `evaluate_billing_commencement_rule` | Missing `init_fact`, `init_fact < init_serv`, or ambiguous non-Day-30 zero-prev | `test_kb_r004_*`, `test_ambiguous_or_contradictory_dates_flag_human_review_no_synthetic_impact` | **VERIFIED** |
| `KB-R-005` | `evaluate_billing_commencement_rule` → `calculation_engine` Step 4→`PREV` | `present_in_prev_prefactura`, `val_prev==0`, `comm_day==30`, `init_fact` in `PREV`, `val_curr>0` | `test_kb_r005_explicit_prev_billing_start`, `test_service_and_billing_both_in_prev_period_day30` | **VERIFIED** |
| `KB-R-006` | `novedades_classifier.classify_provider` | `'MOVIL'` in normalized description/operator → `None` | `test_mobile_infrastructure_isolation`, `test_fibra_optica_d710088d_protection_intact` | **VERIFIED** |
| `KB-R-007` | `calculation_engine` Step 3 + Step 4 `nov_curr_by_infra` (independent `ACTIVACION` + `CANCELACION`) | Day-1 `CURR` activation + early `CURR` cancellation coexist | `test_day30_prev_service_curr_billing_plus_cancellation_net_consistency` | **VERIFIED** |
| `KB-R-008` | `calculation_engine` lines 760–815 & `rule_engine.DecimalRoundingToleranceRule` | `abs(res_motor - diferencia_real) <= 1.00` (same-sign convention) | `test_same_sign_reconciliation_and_r004_strict_one_peso_boundary`, `test_r004_strict_one_cop_tolerance_and_rejection_over_one_cop` | **VERIFIED** |

---

## 5. All Eight Documented Cases (`KB-C-001`..`KB-C-008`)

| Case ID | Domain Scenario | Evidence & Reference Comparison(s) | Verification |
| :--- | :--- | :--- | :---: |
| `KB-C-001` | Service start vs. billing start date | `2ee409d2` (`MIXTO`, `21A04C38`: Jul 30 service vs Aug 1 billing → `CURR`) | **VERIFIED** |
| `KB-C-002` | Day-30 / Feb-28 / Feb-29 transitions | `b6a24cd4`, `88824e2c`, `2ee409d2`, `77a9c2bf`, `7571d883`, `f8e28905` (all 17 records) | **VERIFIED** |
| `KB-C-003` | Previous-prefactura presence vs. absence | `d710088d` (37 absent rows blocked; `0.0` default never manufactures activation) | **VERIFIED** |
| `KB-C-004` | Partial-period billing continuation | `d710088d` (`01FS37S01`, `28d`), `2ee409d2` (`66T01C12`, `2d`) | **VERIFIED** |
| `KB-C-005` | Duplicate movement prevention | `02A34U05` (`6d -> 16d = +10d` net in Step 3 without Step 4 duplication) | **VERIFIED** |
| `KB-C-006` | Provider & mobile isolation | `d710088d` (`39` `CLARO MOVIL` rows excluded from `CLARO_FIJO`) | **VERIFIED** |
| `KB-C-007` | Cancellation after activation independence | `PA02A02C08`, `17A04A13`, `09T04H42`, `09T04H41` (`CURR +30d` & `CURR -canc`) | **VERIFIED** |
| `KB-C-008` | Monetary rounding & strict `R-004` `$1.00` | `2ee409d2` (`$0.01 PASS`), `88824e2c` (`$3.62 FAIL`), `f8e28905` (`$5.73 FAIL`) | **VERIFIED** |

---

## 6. Historical 17-Record Verification

All 17 records across the 6 comparisons (`b6a24cd4`, `88824e2c`, `2ee409d2`, `77a9c2bf`, `7571d883`, `f8e28905`) were verified both in non-mutating full-DB recalculation (`live_billing_semantics_after.json`) and in `test_all_17_day30_feb28_records_restored_across_6_comparisons`:
- **All 17** carry `fecha_inicio_facturacion = Day 1` of `CURR`.
- **All 17** classify as `ACTIVACION` in `CURR` (`abril`), `30` days, `kb_rule_id = KB-R-001`, with **0** entries in `PREV` (`marzo`).
- **0** financial regressions across the 6 comparisons (`b6a24cd4` `PASS`, `2ee409d2` `PASS`, `77a9c2bf` `PASS`, `7571d883` `PASS`; `88824e2c` `$3.62` & `f8e28905` `$5.73` preserve exact pre-existing January IPC multi-line rounding `FAIL`s).

---

## 7. Phase 8B Test Failure Analysis and Correction

- **Root Cause:** `test_historical_immutability_guarantee` and `test_exact_revalidation_counts` in [`backend/tests/integration/test_historical_revalidation_phase8b.py`](backend/tests/integration/test_historical_revalidation_phase8b.py) previously asserted hardcoded global table counts (`total_comparisons == 41` and `total_revals == 36`). Live `teleco_db` now contains `51` comparisons (`46` `COMPLETADA`) and `46` revalidations: `36` from Phase 8B (`provenance = 'AUTHORITATIVE_SHADOW_PIPELINE'`) plus `10` created subsequently by the standard pipeline (`provenance = 'CALCULATE_COMPARISON_PIPELINE'`).
- **Controlled Correction:**
  1. Scoped the Phase 8B immutability and count assertions (`36` completed comparisons, `36` revalidations, `1` status change `9212ee16`) to `ComparisonRevalidationModel.provenance == "AUTHORITATIVE_SHADOW_PIPELINE"`, while asserting that all `COMPLETADA` comparisons (`>= 36`) have baseline revalidation coverage.
  2. Added `test_isolated_revalidation_preserves_original_comparison_immutability(db_session)` using the isolated in-memory SQLite fixture so append-only immutability is verified with zero dependence on mutable production DB counts.
- **Outcome:** Failures dropped from `2` to **`0`**.

---

## 8. Period Label Audit (`marzo` / `abril`)

Searched all occurrences of `marzo` / `abril` across `backend/src` and `frontend/src`:

| Layer | Finding | User-Facing Leak? |
| :--- | :--- | :---: |
| `calculation_engine.py`, `calculate_comparison.py`, `ComparisonServiceCard.tsx`, `comparison.ts` | `"marzo"` and `"abril"` are legacy internal JSON dictionary keys representing `PREV` and `CURR` respectively; the UI renders dynamic `{prevMonthName}` (`Julio`) and `{currMonthName}` (`Agosto`). | No (internal key only) |
| `comparison_snapshots` (`_snapshot`), `knowledge_audit`, `MovementRecord` | Use explicit ISO periods (`previous_period: "2026-07"`, `current_period: "2026-08"`, `mes_periodo: "PREV" \| "CURR"`). | No |
| `frontend/src/app/page.tsx`, `MonthSelector.tsx` | Month dropdown options (`03 -> Marzo`, `04 -> Abril`). | No (calendar selector) |
| **`export_conciliation.py` lines `129` & `135`** | Hardcodes Excel worksheet section headers `"Mes Anterior (Marzo)"` and `"Mes Actual (Abril)"` regardless of `comp.month_previous` / `comp.month_current`. | **YES (Confirmed Excel Export Leak)** |

- **Smallest Safe Proposed Fix (Pending PO Approval — Not Applied):** In `export_conciliation.py:129,135`, derive Spanish month names from `comp.month_previous` and `comp.month_current` (e.g., `"Mes Anterior (Julio)"` / `"Mes Actual (Agosto)"`) without altering any JSON keys (`marzo`/`abril`) or Excel cell formulas.

---

## 9. Financial Precision Explanation (`$82,703.28` vs `$82,703.29`)

Verified directly from `PREFACTURA_CURR_C&W Uso de Infraestructura agosto 2026 (1).xlsx`:
- **`C&W` Summary Sheet Row `19` (`MIXTO`):** `contraprestacion` = `150,369.60911042965` (average unit contraprestación across the 209 MIXTO lines, where total 100% is `=ROUND(M19/0.55, 2)`).
- **Motor Formula:**
  $$r_{55} = \frac{150,369.60911042965}{30} \times 0.55 = 2,756.7761670245436\text{ COP/day}$$
  $$\text{round}(r_{55} \times 30, 2) = \text{round}(82,703.28501073631, 2) = \$82,703.29\text{ COP}$$
- **`Detalle` Sheet Row `1094` (`21A04C38`):** Stores literal `total_55 = 82,703.28` (`100% = 150,369.59999999998`, formula `=F1094/0.55`).
- **Residual:** `abs(41,351.65 - 41,351.64) = $0.01 COP`, which sits strictly inside `R-004` (`<= $1.00 COP`) and evaluates to `PASS` without modifying any pricing formula or hardcoding values.

---

## 10. Cross-Provider Regression Results

Non-mutating recalculation across all **34** active comparisons (**270** service rows):
- **`CW`:** 11 comparisons, 88 services → `84 PASS`, `4 FAIL` (pre-existing Jan 2025/2026 IPC rounding > `$1.00`). All 8 services in `2ee409d2` are `PASS`.
- **`CLARO_FIJO`:** 10 comparisons, 90 services → `88 PASS`, `2 FAIL` (pre-existing Jan 2025/2026 `SERVICIO DE DATOS` IPC rounding > `$1.00`). Protected `d710088d` (`FIBRA OPTICA`, `01FS37S01`) remains `PASS` (`diff = $0.00`).
- **`MOVISTAR_FIJO`:** 8 comparisons, 64 services → `63 PASS`, `1 FAIL` (pre-existing Jan 2026 IPC rounding).
- **`UFINET`:** 5 comparisons, 28 services → `26 PASS`, `2 FAIL` (pre-existing Aug/Sep 2026 `07 UNIDADES DE RACK`).
- **Zero** new financial regressions; **zero** `human_review_flags` on real DB comparisons.

---

## 11. Database Immutability Evidence

- **Zero SQL writes** were executed by this audit, its test scripts, or the full pytest suite (test suite uses isolated in-memory SQLite `db_session` for write tests and `pg_session` with rollback/read-only queries for PostgreSQL invariants).
- **`comparison_revalidations` (`46` rows):** `revalidations_sha256 = 9758e863850086315dfe98c4a890f903685a5328a5d527527a4682d37ca62a14` — unchanged throughout all phases.
- **Important Audit Observation on `comparisons` (`51` rows / `34` active):**
  - Between the prior remediation turn (`21:25Z`) and this audit (`21:55Z`), an external recalculation via the running application (`completed_at = 2026-12-06 21:31:15.240860+00:00`) updated the stored `comparisons.results` JSON of `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` to the new `CURR` placement + `knowledge_audit` (`comparisons_sha256 = 749bdf29c56855f9ef65cdcce14ba535eb94194dcaabd02e23e25858c2760fc2`).
  - Crucially, `comparison_revalidations` row `#1` for `2ee409d2` remains intact (`orig=FAIL`, `recalc=FAIL`, `motor=-41351.64`), proving append-only revalidation history was NOT overwritten.

---

## 12. Revalidation Proposal & Expected Effect for `2ee409d2`

Read-only dry-run verification against `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` revealed an important constraint:
- Existing `revalidation_number = 1` has `configuration_fingerprint = 565681fe3eb965ed6a3e4303d9d0ffe0f4a970ef1485501c22fd912e0f985bd1` and `input_files_digest = d80bd01ba6e43f440a61fbcd28e73826ea68be1bf61686b68e52626a8bd93dea`.
- Because `SYSTEM_ENGINE_VERSION` in `calculation_snapshot.py` is still `"1.0.0"`, `build_calculation_snapshot(...)` currently produces the **identical** `configuration_fingerprint` (`565681fe...`). Under the unique provenance constraint `uq_revalidation_provenance(comparison_id, configuration_fingerprint, input_files_digest)`, inserting `revalidation_number = 2` with the same fingerprint is blocked (`IntegrityError` / skipped).
- **Controlled Revalidation Proposal (Awaiting PO Authorization):**
  1. Authorize and commit the approved code (`git status --porcelain == ""` required by Phase 8B provenance lock) alongside bumping `SYSTEM_ENGINE_VERSION` (e.g. `"1.1.0"`) or adding `knowledge_registry_version` to `compute_configuration_fingerprint`.
  2. Insert **one** append-only `ComparisonRevalidationModel` row (`revalidation_number = 2`) for `2ee409d2` recording:
     - `original_financial_status` = historical `FAIL` (from baseline / revalidation `#1`),
     - `recalculated_financial_status` = `PASS`,
     - `has_financial_status_change = True`,
     - `recalculated_results["MIXTO"]` with `21A04C38` in `abril` (`CURR`, `KB-R-001`) and `knowledge_audit`.
  3. Zero mutation to `revalidation_number = 1`, historical snapshots, or source files.

---

## 13. Complete Test Results

- **Full Backend Suite (`cd backend; .\.venv\Scripts\python.exe -m pytest tests -v --tb=short -p no:cacheprovider`):**
  - **`146 passed, 0 failed, 3 skipped` in `84.11s`** (`149` collected).
  - *3 Pre-existing Environment/Fixture Skips:*
    1. `test_calculation_engine_real_data.py::test_real_data_claro_fijo_diciembre_2024_enero_2025` (expects `backend/uploaded_files/...` relative to repo root instead of `backend/` cwd).
    2. `test_comparison_determinism.py::test_primary_validation_boundary_on_fail` (expects relative `backend/uploaded_files/...` path).
    3. `test_systemic_calculation_corrections.py` (`line 434`: same relative `backend/uploaded_files/...` path guard).
- **Frontend TypeScript (`cd frontend; npx tsc --noEmit -p .`):** Exit code **`0`**.

---

## 14. Git Diff Summary

- **Branch / HEAD:** `main` @ `74cae9d` (uncommitted; no commit, push, reset, or stash executed).
- `git status --short`:
  - `M backend/src/domain/services/calculation_engine.py`
  - `M backend/tests/integration/test_historical_revalidation_phase8b.py`
  - `M frontend/src/components/comparison/detail/ComparisonServiceCard.tsx`
  - `?? backend/src/domain/services/reconciliation_knowledge.py`
  - `?? backend/tests/unit/domain/test_reconciliation_knowledge.py`
  - `?? backend/tests/integration/test_mixto_day30_remediation.py`
  - `?? PHASE_MIXTO_DAY30_RECONCILIATION_REMEDIATION.md`
  - `?? PHASE_BILLING_START_DATE_SEMANTICS_REMEDIATION.md`
  - `?? TELECO_RECONCILIATION_KNOWLEDGE_GOVERNANCE.md`
  - `?? TELECO_KNOWLEDGE_SYSTEM_FINAL_INTEGRITY_AUDIT.md`
- `git diff --stat`:
  - `backend/src/domain/services/calculation_engine.py | 206 ++++++++++++++++++---`
  - `backend/tests/integration/test_historical_revalidation_phase8b.py | 139 ++++++++++++--`
  - `frontend/src/components/comparison/detail/ComparisonServiceCard.tsx | 19 +-`
- Protected files (`rule_engine.py`, `commercial_calendar.py`, `settings.py`, `novedades_classifier.py`, `calculation_snapshot.py`, `export_conciliation.py`): **empty `git diff`**.

---

## 15. Remaining Risks & Explicit Acceptance Recommendation

### Remaining Risks
1. **Excel Export Month Headers (`export_conciliation.py:129,135`):** Still emit hardcoded `"Mes Anterior (Marzo)"` / `"Mes Actual (Abril)"` in exported `.xlsx` headers.
2. **Revalidation `#2` Fingerprint Gate:** `SYSTEM_ENGINE_VERSION` remains `"1.0.0"`, so appending `revalidation_number = 2` for `2ee409d2` requires an authorized version/fingerprint bump before execution.
3. **Frontend `HumanReviewFlag` Visibility:** Backend populates `knowledge_audit.human_review_flags`, while frontend UI does not yet render an escalation alert banner if a future file triggers `KB-R-004`.

### Explicit Acceptance Recommendation (STOP GATE Active)
**RECOMMENDATION: APPROVE IMPLEMENTATION FOR ACCEPTANCE**, subject to explicit Product Owner authorization for the next controlled closure steps:
1. *(Optional, small safe fix)* Approve updating `export_conciliation.py:129,135` to format dynamic month names (`comp.month_previous` / `comp.month_current`) instead of `"Marzo"` / `"Abril"`.
2. Approve bumping `SYSTEM_ENGINE_VERSION` (e.g. `"1.1.0"`) so `CalculationSnapshot` distinguishes the new billing-start-date + knowledge-registry engine semantics.
3. Authorize staging and committing the approved changes on `main` (required clean tree before Phase 8B revalidation).
4. Authorize executing the single-comparison append-only revalidation `#2` for `2ee409d2-6f3b-489c-8d9c-a492c3cf9592`.

**No persistent revalidation, commit, or push has been executed.**
