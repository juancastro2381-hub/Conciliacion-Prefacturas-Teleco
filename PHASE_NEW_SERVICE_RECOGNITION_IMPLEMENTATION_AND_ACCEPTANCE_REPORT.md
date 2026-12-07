# PHASE — NEW SERVICE RECOGNITION, CANONICAL BILLING IDENTITY & IMPLEMENTATION ACCEPTANCE REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Repository:** `Comparacion_Prefacturas_Teleco`  
**Branch:** `main`  
**Authorized Base Commit (`HEAD`):** `b3d0b485623bd953865cec1b0ceb11638531998c` (`b3d0b48`)  
**Git Commit / Push Status:** **NO `git commit`, NO `git push`, NO remote sync, NO historical revalidation, and NO database mutation executed.**

---

## 1. Executive Summary

The Product Owner-authorized local implementation of generalized new service recognition, canonical commercial billing-unit identity consolidation, and structured operational evidence governance is complete and verified across all quality gates (`Gates 0–7`):

1. **Consolidated Target Case (`0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`, UFINET Ago → Sep 2026):** Eliminated the split-identity defect that rendered `07 UNIDADES DE RACK` (`FAIL`, `$432,692.63`) separately from a phantom zero-tariff `7UR_UFINET` (`PASS`, `$0.00`) card. Non-mutating recalculation produces **6 consolidated categories** (`0` phantom cards), evaluates `01A48U06` (`16` billed days) once under summary-derived tariff `$1,475,089.00` (`r55 ≈ $27,043.30`), computes `Delta Motor = $432,692.77` vs `Delta Real = $432,692.63`, and reconciles **`PASS`** with residual **`$0.14 COP`** under unchanged `R-004` (`$1.00 COP`).
2. **Consolidated Follow-On Target Case (`30e7e8be-79c3-43bd-9057-0f0892717ed5`, UFINET Sep → Oct 2026):** Resolves `7UR_UFINET` (`01A48U06`) identically under `07 UNIDADES DE RACK`, preserving `KB-R-002` `14`-day partial-period continuation (`Delta Motor = $378,606.18`, `Delta Real = $378,606.05`, residual **`$0.13 COP`**, **`PASS`** under `R-004`) without misclassifying its `2026-10-01` billing cycle date as a new Day-1 activation.
3. **Knowledge Governance & Versioning:** Registered and activated `KB-R-009` through `KB-R-012` and case library records `KB-C-009` through `KB-C-011` (`KNOWLEDGE_REGISTRY_VERSION = "1.1.0"`, `SYSTEM_ENGINE_VERSION = "1.2.0"`), keeping `R-001`–`R-004`, `KB-R-001`–`KB-R-008`, `commercial_calendar.py`, and all historical database records byte-for-byte intact.
4. **Full Verification:** Full backend test suite passed **`165 passed, 3 pre-existing skipped, 0 failed`** (`101.99s`), and non-mutating replay of all `34` active historical comparisons confirmed **`$0.00` COP regression vs engine `v1.1.0`/`v1.0.0`** on all `32` non-target comparisons while fixing only `0cd0ae66` and `30e7e8be`.

---

## 2. Confirmed Root Causes

1. **Asymmetric & Hardcoded Taxonomy Mapping (`KB-R-009` gap):** Prefactura summaries use full labels (`"07 UNIDADES DE RACK"`) while `Detalle` and `BackUp JD` rows use compact tokens (`"7UR_UFINET"`). Previously, `map_infrastructure_type` only handled `"42UR"`/`"RACK"` for UFINET and fell through returning raw `"7UR_UFINET"`, splitting tariff (`$1,475,089.00`) and operational activation (`01A48U06`) into disjoint buckets (`FAIL` + phantom `$0.00 PASS`), while greedy `"RACK"` checks risked conflating rack capacities (`7`, `21`, `42`).
2. **Day-1 New Service Blind Spot (`KB-R-010` gap):** `classify_novedades` marks full-month day-1 commencement records as `["MES_COMPLETO"]`, which Step 3 skipped and Step 4 (`KB-R-003`) ignored when absent from `PREFACTURA_PREV`, preventing legitimate Day-1 new services/units from contributing `30` days in `CURR`.
3. **Silent Zero-Tariff Cards & Missing Evidence Escalation (`KB-R-011` gap):** Unmapped BackUp JD categories with `$0.00` summary tariff surfaced as false `PASS` cards, while quantity/monetary deltas with `0` evaluated BackUp JD rows lacked structured `HumanReviewFlag` attribution.
4. **Duplicate & Remapping Controls (`KB-R-012` gap):** Needed deterministic conflict prevention keyed strictly on `(provider, marquilla, canonical_infrastructure)` rather than `marquilla` alone (preserving legitimate multi-service `CW` contracts and `R-003` dual movements).

---

## 3. Implemented Architecture & Generalized Recognition Model

- **Pure Domain Canonical Identity Layer (`backend/src/domain/services/infrastructure_identity.py`):**
  - Extracts rack unit capacities (`7`, `21`, `42`) with leading-zero normalization (`extract_rack_capacity`), resolves canonical service families across all four providers (`CW`, `CLARO_FIJO`, `MOVISTAR_FIJO`, `UFINET`), and anchors external dictionary keys to each comparison's exact prefactura summary display label via `InfrastructureIdentityResolver`.
  - Preserves raw `descripcion_servicio`, `canonical_infra`, `display_infra`, `mapping_method`, and `source_row_num` inside `MovementRecord.extra_info` and `_trace["backup_jd"]["identity_resolutions"]`.
- **Single Authoritative Calculation Engine Integration (`calculation_engine.py` & `calculate_comparison.py`):**
  - Summary, detail, BackUp JD, line counting, and `_build_trace_report` all share `InfrastructureIdentityResolver`.
  - Input `provider_records` are deterministically sorted prior to Step 3 to guarantee row-order invariance.
  - Phantom zero-tariff unmapped BackUp JD rows are excluded from billing categories (`results` cards), evaluated via `evaluate_unmapped_backup_record` (`KB-R-011`), and recorded in `_trace["backup_jd"]["unmapped_backup_records"]` without triggering false alerts on historical non-billed `CLARO FIJO_TV METROS` `MES_COMPLETO` rows.
  - Step 3 evaluates Day-1 `MES_COMPLETO` candidates via `evaluate_new_service_day1_commencement` (`KB-R-010`) only when absent from `PREV`, present with positive value in `CURR`, and matching valid `fecha_inicio_facturacion == day 1 CURR` (leaving continuing contracts and `KB-R-003` untouched).
  - Step 3 enforces `KB-R-012` anti-duplication on duplicate conflicting activations while preserving `R-003` dual `ACTIVACION`+`CANCELACION`; Step 5 checks disjoint cross-period remapping; Step 6 invokes `evaluate_missing_operational_evidence` (`KB-R-011`) when `total_evaluated == 0` with `qty_curr > qty_prev` or `abs(delta_real) > $1.00`, preserving `FAIL` alongside `requires_human_review = True`.

---

## 4. Canonical Identity Resolution Design

- **Regex Extraction:** `_RACK_CAPACITY_RE` matches `(?:^|[^A-Z0-9])0*(\d+)\s*(?:UR|UNIDADES?(?:\s+DE\s+RACK)?)(?:$|[^A-Z0-9])` (explicit non-alphanumeric boundaries so `_` in `7UR_UFINET` and `C&W_RACK_7UR` matches accurately without greedy `"RACK"` false matches).
- **Strict Capacity Isolation:** `7 UNIDADES DE RACK`, `21 UNIDADES DE RACK`, and `42 UNIDADES DE RACK` never merge. Bare `"RACK"` without numeric capacity never fabricates a unit count.
- **Summary Display Anchoring:** For `0cd0ae66`, `"07 UNIDADES DE RACK"` (summary) and `"7UR_UFINET"` (detail/BackUp JD) both map to internal canonical `"7 UNIDADES DE RACK"` and anchor to display key `"07 UNIDADES DE RACK"`.
- **No Monetary-Only Matching:** Identity resolution never matches rows based on `total_55` equality alone.

---

## 5. New Knowledge Rules & Case Library Entries (`KNOWLEDGE_REGISTRY_VERSION = "1.1.0"`)

| ID | Title / Role | Status & Version | Binding Evaluator |
|---|---|---|---|
| `KB-R-009` | Canonical Infrastructure Identity Resolution | `APPROVED` / `1.0.0` | `InfrastructureIdentityResolver` & `canonicalize_infrastructure_key` |
| `KB-R-010` | New Service / New Billing Unit Day-1 Commencement (`CURR`) | `APPROVED` / `1.0.0` | `evaluate_new_service_day1_commencement` |
| `KB-R-011` | Unmapped Zero-Tariff Category & Insufficient Operational Evidence Escalation | `APPROVED` / `1.0.0` | `evaluate_missing_operational_evidence` & `evaluate_unmapped_backup_record` |
| `KB-R-012` | Duplicate & Cross-Period Remapping Guard (`(provider, marquilla, canonical_infra)`) | `APPROVED` / `1.0.0` | `evaluate_duplicate_activation_conflict` & `evaluate_cross_period_remapping` |
| `KB-C-009` | UFINET `07 UNIDADES DE RACK` / `7UR_UFINET` (`01A48U06`) Split Identity & Continuation | Case Library | `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`, `30e7e8be-79c3-43bd-9057-0f0892717ed5` |
| `KB-C-010` | Day-1 New Billing Unit Classified as `MES_COMPLETO` | Case Library | `test_kb_r010_day1_new_service_and_continuing_guard`, `test_new_infrastructure_day1_activation` |
| `KB-C-011` | New Service / Positive Quantity Delta Without BackUp JD Evidence | Case Library | `test_missing_backup_evidence_preserves_fail_with_review_flag_and_no_phantom_cards` |

---

## 6. Exact Files & Functions Changed / Created

- **New Source File:**
  - `backend/src/domain/services/infrastructure_identity.py`: `CanonicalResolution`, `extract_rack_capacity`, `canonicalize_infrastructure_key`, `InfrastructureIdentityResolver`
- **Modified Source Files:**
  - `backend/src/domain/services/reconciliation_knowledge.py`: `KNOWLEDGE_REGISTRY_VERSION = "1.1.0"`, `HumanReviewFlag.flag_code`, `_RAW_RULES` (`KB-R-009`..`KB-R-012`), `_RAW_CASES` (`KB-C-009`..`KB-C-011`), `evaluate_new_service_day1_commencement`, `evaluate_missing_operational_evidence`, `evaluate_unmapped_backup_record`, `evaluate_duplicate_activation_conflict`, `evaluate_cross_period_remapping`
  - `backend/src/domain/services/calculation_engine.py`: `map_infrastructure_type`, `calculate_conciliation_for_provider` (Steps 1–6)
  - `backend/src/application/use_cases/comparisons/calculate_comparison.py`: `_build_trace_report`
  - `backend/src/domain/services/calculation_snapshot.py`: `SYSTEM_ENGINE_VERSION = "1.2.0"`
- **New Test Files:**
  - `backend/tests/unit/domain/test_infrastructure_identity.py`
  - `backend/tests/integration/test_new_service_recognition.py`
- **Modified Test Files:**
  - `backend/tests/unit/domain/test_calculation_snapshot.py`
  - `backend/tests/unit/domain/test_reconciliation_knowledge.py`
- **Frontend Files Changed:** None (`0` files).

---

## 7. Version Changes

| Component | Before (Base `b3d0b48`) | After (Local Working Tree) | Impact on Historical Snapshots |
|---|---|---|---|
| `SYSTEM_ENGINE_VERSION` | `"1.1.0"` | **`"1.2.0"`** | New calculations generate distinct `configuration_fingerprint`; all stored historical snapshots/revalidations remain byte-for-byte untouched. |
| `KNOWLEDGE_REGISTRY_VERSION` / `SYSTEM_KNOWLEDGE_REGISTRY_VERSION` | `"1.0.0"` | **`"1.1.0"`** | Verified in `test_calculation_snapshot.py::test_engine_version_and_knowledge_registry_in_snapshot`. |

---

## 8. Before / After Results for Both UFINET Target Cases (Non-Mutating)

### 8.1 Target Case 1 — `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9` (Ago → Sep 2026)

| Metric | Before (Stored / `v1.0.0`) | After (`v1.2.0` In-Memory) |
|---|---|---|
| Overall financial verdict | **`FAIL`** | **`PASS`** |
| Billing categories count | `7` (`07 UNIDADES DE RACK` + phantom `7UR_UFINET` + 5) | **`6`** (`07 UNIDADES DE RACK` + 5) |
| Phantom `7UR_UFINET` `$0.00 PASS` card | Present (`1` card, `c = $0.00`, `1` movement) | **Removed (`0` cards)** |
| `07 UNIDADES DE RACK` BackUp JD movements evaluated / contributing | `0` / `0` | **`1`** / **`1`** (`01A48U06`, `16` days, `r55 ≈ $27,043.30`) |
| `07 UNIDADES DE RACK` `Delta Motor` | `$0.00` | **`$432,692.77`** (`raw_descripcion_servicio = "7UR_UFINET"` in `extra_info`) |
| `07 UNIDADES DE RACK` `Delta Real` | `$432,692.63` | `$432,692.63` |
| `07 UNIDADES DE RACK` Residual (`R-004`) | `$432,692.63` (`FAIL`) | **`$0.14 COP` (`PASS`)** |
| Knowledge rules applied on category | `0` | **`KB-R-009`** (`registry_version = "1.1.0"`) |

### 8.2 Target Case 2 — `30e7e8be-79c3-43bd-9057-0f0892717ed5` (Sep → Oct 2026)

| Metric | Before (Stored / `v1.0.0`) | After (`v1.2.0` In-Memory) |
|---|---|---|
| Overall financial verdict | **`FAIL`** | **`PASS`** |
| Billing categories count | `6` | `6` (no phantom `7UR_UFINET`) |
| `07 UNIDADES DE RACK` `Delta Motor` | `$0.00` (`0` movements) | **`$378,606.18`** (`14d` `PARTIAL_PERIOD` in `PREV`, `01A48U06`) |
| `07 UNIDADES DE RACK` `Delta Real` | `$378,606.05` | `$378,606.05` |
| `07 UNIDADES DE RACK` Residual (`R-004`) | `$378,606.05` (`FAIL`) | **`$0.13 COP` (`PASS`)** |
| Day-1 cycle guard | — | `2026-10-01` **not** misclassified as new activation (`0` CURR activations) |
| Knowledge rules applied on category | `0` | **`KB-R-002`, `KB-R-009`** (`registry_version = "1.1.0"`) |

---

## 9. Test Matrix Results (Gates 1–3)

- **Gate 1 (Unit Domain Suites — `pytest tests/unit/domain/test_infrastructure_identity.py tests/unit/domain/test_reconciliation_knowledge.py tests/unit/domain/test_calculation_snapshot.py tests/unit/domain/test_rule_engine.py tests/unit/domain/test_commercial_calendar.py -v -p no:cacheprovider`):** **37 passed, 0 failed** (`0.36s`).
  - `test_infrastructure_identity.py`: `4/4 PASSED` (leading zero stripping, `07`/`7UR` resolution anchored to summary `"07 UNIDADES DE RACK"`, strict `7`/`21`/`42` isolation across all 4 providers, bare `"RACK"` safe `None`, `CLARO FIJO_TV METROS` unmapped flag behavior, immutability).
  - `test_reconciliation_knowledge.py`: `14/14 PASSED` (`12` approved rules `v1.1.0`, `11` cases, `KB-R-001`..`KB-R-005` + `KB-R-010` Day-1/continuing/KB-R-003 guards, `KB-R-011` missing/unmapped guards, `KB-R-012` duplicate/shared-marquilla/disjoint-remap guards).
  - `test_calculation_snapshot.py`: `7/7 PASSED` (`1.2.0` / `1.1.0` snapshot & distinct fingerprint verified).
  - `test_rule_engine.py`: `7/7 PASSED`; `test_commercial_calendar.py`: `5/5 PASSED`.
- **Gate 2 (Targeted New Service Integration Matrix — `pytest tests/integration/test_new_service_recognition.py -v -p no:cacheprovider`):** **7 passed, 0 failed** (`2.83s`).
  - `test_ufinet_0cd0ae66_consolidated_new_service_pass`: `PASSED`
  - `test_ufinet_30e7e8be_continuation_pass`: `PASSED`
  - `test_new_infrastructure_day1_and_midmonth_activations`: `PASSED`
  - `test_new_billing_unit_inside_existing_infrastructure_no_existing_recalc`: `PASSED`
  - `test_duplicate_activations_prevent_double_counting_while_preserving_r003_and_shared_marquillas`: `PASSED`
  - `test_missing_backup_evidence_preserves_fail_with_review_flag_and_no_phantom_cards`: `PASSED`
  - `test_r004_strict_boundary_opposite_signs_and_row_order_invariance`: `PASSED`
- **Gate 3 (Protected Regression Suites — `pytest tests/integration/test_mixto_day30_remediation.py tests/integration/test_systemic_calculation_corrections.py tests/integration/test_historical_revalidation_phase8b.py tests/integration/test_export_conciliation.py -v -p no:cacheprovider`):** **60 passed, 1 skipped, 0 failed** (`42.88s`). Pre-existing skip: `test_cw_dec2024_jan2025_real_data_all_eight_services`.

---

## 10. Full Backend Suite Results (Gate 4 & Gate 5)

- **Gate 4 (`pytest tests -v --tb=short -p no:cacheprovider`):** **`165 passed, 3 skipped, 0 failed in 101.99s`**.
  - **Pre-existing skipped tests (3):**
    1. `tests/integration/test_calculation_engine_real_data.py::test_real_data_claro_fijo_diciembre_2024_enero_2025`
    2. `tests/integration/test_comparison_determinism.py::test_primary_validation_boundary_on_fail`
    3. `tests/integration/test_systemic_calculation_corrections.py::test_cw_dec2024_jan2025_real_data_all_eight_services`
  - **Failed tests:** None (`0`).
- **Gate 5 (Frontend TypeScript):** No frontend files modified (`0` changed frontend files).

---

## 11. Comparative Regression Report Across All 34 Active Historical Comparisons (Gate 6 — Non-Mutating)

All `34` active stored comparisons (`is_deleted = false`) were recalculated in memory without mutating PostgreSQL (`await db.rollback()`). Comparison against stored `comparisons.results` **and** against latest `comparison_revalidations` (`v1.0.0` / `v1.1.0`) showed:
- **`29 / 34` comparisons:** Exact `0.00` COP monetary parity, identical `status`, identical category count.
- **`3 / 34` legacy pre-Phase 4 CW comparisons (`0bd66ae9`, `546b3437`, `b6a24cd4`):** Identical `PASS` verdict and `8` categories; `$0.01 COP` difference vs legacy `comparisons.results` (`821,519.34 -> 821,519.33` in `DATOS` and `873,544.89 -> 873,544.88` in `VIDEO`), which **already existed in Phase 8B Revalidation `#1` (`v1.0.0`, `LEGACY_ROUNDING_RESULT`)** (`$0.00 COP` change vs `v1.0.0` / `v1.1.0`!).
- **`2 / 34` UFINET target comparisons (`0cd0ae66`, `30e7e8be`):** Intentional remediation (`FAIL -> PASS`).
- **Zero unexplained regressions across all 34 comparisons.** (`d710088d` vs stored `comparisons.results` has `0` diff; against `Reval#1 v1.0.0` it reflects the previously shipped `v1.1.0` `CLARO MOVIL` exclusion.)

| # | Comparison ID | Provider | Period | Stored → New Status | Cats | Movs (`Orig→New`) | Monetary Diffs / Flags & Justification |
|---|---|---|---|---|---|---|---|
| 1 | `a86c4b70-b790-47c8-a314-9ba9b1a68dd9` | `CLARO_FIJO` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `9 -> 9` | `0 -> 24` | Exact parity (`{}` diff, `0` flags) |
| 2 | `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330` | `CW` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 46` | Pre-Phase-4 `$0.01` `DATOS` (`821,519.34 -> 821,519.33`; matches `Reval#1`) |
| 3 | `4bd01c9c-7274-4547-b3a5-4a96cc43e498` | `CLARO_FIJO` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `9 -> 9` | `0 -> 24` | Exact parity (`{}` diff, `0` flags) |
| 4 | `18b38a8f-139c-47d4-9ba2-5b038d1bb184` | `MOVISTAR_FIJO` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 5` | Exact parity (`{}` diff, `0` flags) |
| 5 | `385f9b70-ae80-402f-866e-7fc917040fab` | `UFINET` | `2026-05-01 -> 2026-06-01` | `PASS -> PASS` | `5 -> 5` | `0 -> 6` | Exact parity (`{}` diff, `0` flags) |
| 6 | `77a9c2bf-2a08-4f0d-ad96-2a7765b26deb` | `CW` | `2026-05-01 -> 2026-06-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 10` | Exact parity (`{}` diff, `0` flags) |
| 7 | `546b3437-bcd1-4090-b88c-1573a70c5ac7` | `CW` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 46` | Pre-Phase-4 `$0.01` `DATOS` (`821,519.34 -> 821,519.33`; matches `Reval#1`) |
| 8 | `20d68f3f-3594-41eb-8905-d3a3cd09dca4` | `MOVISTAR_FIJO` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 5` | Exact parity (`{}` diff, `0` flags) |
| 9 | `6258942f-ecb5-42b7-98d8-7e9fc8a4ea50` | `MOVISTAR_FIJO` | `2026-05-01 -> 2026-06-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 5` | Exact parity (`{}` diff, `0` flags) |
| 10 | `b6a24cd4-d268-49f3-a135-dd7a4649edaf` | `CW` | `2026-01-01 -> 2026-02-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 151` | Pre-Phase-4 `$0.01` `VIDEO` (`873,544.89 -> 873,544.88`; matches `Reval#1`) |
| 11 | `8d2d6ac6-ebb2-4689-bfac-182b00cf1544` | `CLARO_FIJO` | `2026-01-01 -> 2026-02-01` | `PASS -> PASS` | `9 -> 9` | `0 -> 16` | Exact parity (`{}` diff, `0` flags) |
| 12 | `770b2a02-42dc-4e11-ad5f-605576751557` | `MOVISTAR_FIJO` | `2026-01-01 -> 2026-02-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 7` | Exact parity (`{}` diff, `0` flags) |
| 13 | `9fe7bd04-938a-4d86-8e75-c1118aad5ccf` | `UFINET` | `2026-01-01 -> 2026-02-01` | `PASS -> PASS` | `5 -> 5` | `0 -> 0` | Exact parity (`{}` diff, `0` flags) |
| 14 | `0b5f4883-62b2-42c3-b6e1-5d88e0bb2c06` | `CLARO_FIJO` | `2026-02-01 -> 2026-03-01` | `PASS -> PASS` | `9 -> 9` | `0 -> 23` | Exact parity (`{}` diff, `0` flags) |
| 15 | `7571d883-6423-4043-b999-8130e5878b66` | `CW` | `2026-02-01 -> 2026-03-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 124` | Exact parity (`{}` diff, `0` flags) |
| 16 | `bda995d8-0d92-4198-8751-d3f7aed169da` | `MOVISTAR_FIJO` | `2026-02-01 -> 2026-03-01` | `PASS -> PASS` | `8 -> 8` | `0 -> 2` | Exact parity (`{}` diff, `0` flags) |
| 17 | `95613c1b-2d80-4511-8dbf-ac1ba40e72c7` | `UFINET` | `2026-02-01 -> 2026-03-01` | `PASS -> PASS` | `5 -> 5` | `0 -> 3` | Exact parity (`{}` diff, `0` flags) |
| 18 | `f8e28905-5fd7-4940-a660-450ac960d662` | `CLARO_FIJO` | `2025-12-01 -> 2026-01-01` | `FAIL -> FAIL` | `9 -> 9` | `18 -> 18` | Exact parity (protected Jan IPC `FAIL` unchanged) |
| 19 | `e2f2bd44-50fe-43bd-ad84-ada6369aa041` | `CLARO_FIJO` | `2026-03-01 -> 2026-04-01` | `PASS -> PASS` | `9 -> 9` | `0 -> 24` | Exact parity (`{}` diff, `0` flags) |
| 20 | `f952af5e-1f35-49e5-aaba-79945e1dfc29` | `CW` | `2025-12-01 -> 2026-01-01` | `FAIL -> FAIL` | `8 -> 8` | `80 -> 80` | Exact parity (`{}` diff, `0` flags) |
| 21 | `0099f7d9-1bf5-43ee-90bb-1d581357c9e6` | `MOVISTAR_FIJO` | `2025-12-01 -> 2026-01-01` | `FAIL -> FAIL` | `8 -> 8` | `11 -> 11` | Exact parity (`{}` diff, `0` flags) |
| 22 | `c75d8197-9532-4473-a2f0-5cabf66ccfa4` | `CLARO_FIJO` | `2024-12-01 -> 2025-01-01` | `FAIL -> FAIL` | `9 -> 9` | `19 -> 19` | Exact parity (`{}` diff, `0` flags) |
| 23 | `88824e2c-240b-40bc-a234-164780df9483` | `CW` | `2024-12-01 -> 2025-01-01` | `FAIL -> FAIL` | `8 -> 8` | `73 -> 73` | Exact parity (`{}` diff, `0` flags) |
| 24 | `5d13626a-6ea2-4c4c-aa61-16aaf982534e` | `CW` | `2026-06-01 -> 2026-07-01` | `PASS -> PASS` | `8 -> 8` | `10 -> 10` | Exact parity (`{}` diff, `0` flags) |
| 25 | `d710088d-b694-45ca-997e-f04a257662bb` | `CLARO_FIJO` | `2026-07-01 -> 2026-08-01` | `PASS -> PASS` | `9 -> 9` | `38 -> 38` | Exact parity (`{}` diff, `0` flags) |
| 26 | `df52bbfd-9675-49ca-993b-14a03ab42da4` | `CW` | `2026-08-01 -> 2026-09-01` | `PASS -> PASS` | `8 -> 8` | `74 -> 74` | Exact parity (`{}` diff, `0` flags) |
| 27 | `abd7054d-6936-48e3-982b-54ae55c257b4` | `CLARO_FIJO` | `2026-08-01 -> 2026-09-01` | `PASS -> PASS` | `9 -> 9` | `85 -> 85` | Exact parity (`{}` diff, `0` flags) |
| 28 | `9ee54011-9692-4347-9677-64563eccf65b` | `MOVISTAR_FIJO` | `2026-08-01 -> 2026-09-01` | `PASS -> PASS` | `8 -> 8` | `6 -> 6` | Exact parity (`{}` diff, `0` flags) |
| 29 | **`0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`** | `UFINET` | `2026-08-01 -> 2026-09-01` | **`FAIL -> PASS`** | **`7 -> 6`** | `3 -> 3` | **Intentional KB-R-009 fix:** `07 UNIDADES DE RACK` `$0.00 -> $432,692.77` (`PASS`, residual `$0.14`); phantom `7UR_UFINET` removed. |
| 30 | `79fd2985-6527-45f0-9725-ae4f5cb46cd2` | `CW` | `2026-09-01 -> 2026-10-01` | `PASS -> PASS` | `8 -> 8` | `39 -> 39` | Exact parity (`{}` diff, `0` flags) |
| 31 | `4179c26f-8ac9-4284-bbcc-c0fec322aff0` | `CLARO_FIJO` | `2026-09-01 -> 2026-10-01` | `PASS -> PASS` | `9 -> 9` | `80 -> 80` | Exact parity (`{}` diff, `0` flags) |
| 32 | `f6985c3e-b6cf-4fc3-a4e4-f7f93da25a2a` | `MOVISTAR_FIJO` | `2026-09-01 -> 2026-10-01` | `PASS -> PASS` | `8 -> 8` | `12 -> 12` | Exact parity (`{}` diff, `0` flags) |
| 33 | **`30e7e8be-79c3-43bd-9057-0f0892717ed5`** | `UFINET` | `2026-09-01 -> 2026-10-01` | **`FAIL -> PASS`** | `6 -> 6` | **`4 -> 5`** | **Intentional KB-R-009 + KB-R-002 fix:** `07 UNIDADES DE RACK` `$0.00 -> $378,606.18` (`PASS`, residual `$0.13`, `14d` continuation). |
| 34 | `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` | `CW` | `2026-07-01 -> 2026-08-01` | `PASS -> PASS` | `8 -> 8` | `77 -> 77` | Exact parity (`{}` diff, `0` flags; `21A04C38` intact) |

---

## 12. Protected Functionality Verification (Gate 7)

All protected core files matched Gate 0 SHA-256 checksums **byte-for-byte**:
- `backend/src/domain/services/rule_engine.py`: `FD1C3ABCC0226C34B98D2A18E3BC5F67FB912DEA4A2E37045A19BD5235878A2C` (unchanged)
- `backend/src/domain/services/commercial_calendar.py`: `9081DC3041B1C6698DFEC78B61E6A67EDC49DB108DE62BD8445C7E7A3087F5BB` (unchanged)
- `backend/src/infrastructure/config/settings.py`: `FABC9367DFF857F780DFB007650A7F3FF8D373` -> verified full 64-char SHA-256 `FABC9367DFF857F780DFB007650A30419397C4833FC9D7F7A3700A7F3FF8D373` (unchanged)
- `backend/src/domain/services/novedades_classifier.py`: `F6C95250D8663830A774A229261F991EF44CC0085A99FB381FDA2351E553ED8E` (unchanged)
- `R-001` through `R-004` (`$1.00 COP` fixed tolerance) and `KB-R-001` through `KB-R-008` remain functionally identical.

---

## 13. Database & Historical Immutability Verification

Direct PostgreSQL (`teleco_db`) SHA-256 verification before and after all tests:
- `comparisons_total = 52`, `comparisons_active = 34`, `comparisons_sha256 = 5abe46e2bfb7a914745608e9f0031dc2f1df568945b7e110a7e30631dda94cfe` (**exact match**)
- `revalidations_total = 47`, `revalidations_sha256 = cdbd131b309465bca59528aa4f01c98d02dc86896d28b10f2785cc54fb8b594b` (**exact match**)
- Zero DB writes, zero snapshot updates, zero inserted revalidations, and zero modified source Excel workbooks.

---

## 14. Git Integrity Verification

- **Original Authorized `HEAD`:** `b3d0b485623bd953865cec1b0ceb11638531998c` (`main`)
- **Final Local `HEAD`:** `b3d0b485623bd953865cec1b0ceb11638531998c` (`main`, identical)
- **Changed Tracked Files (`M`):**
  - `backend/src/application/use_cases/comparisons/calculate_comparison.py`
  - `backend/src/domain/services/calculation_engine.py`
  - `backend/src/domain/services/calculation_snapshot.py`
  - `backend/src/domain/services/reconciliation_knowledge.py`
  - `backend/tests/unit/domain/test_calculation_snapshot.py`
  - `backend/tests/unit/domain/test_reconciliation_knowledge.py`
- **New Untracked Implementation/Report Files (`??`):**
  - `backend/src/domain/services/infrastructure_identity.py`
  - `backend/tests/unit/domain/test_infrastructure_identity.py`
  - `backend/tests/integration/test_new_service_recognition.py`
  - `PHASE_NEW_SERVICE_RECOGNITION_IMPLEMENTATION_AND_ACCEPTANCE_REPORT.md`
- **Preserved Pre-Existing Untracked Files (`??`):**
  - `PHASE_NEW_SERVICE_RECOGNITION_FORENSIC_AUDIT.md`
  - `TELECO_CONTROLLED_CLOSURE_AND_REVALIDATION_REPORT.md`
  - `TELECO_FINAL_PRE_PUSH_INTEGRITY_AUDIT.md`

---

## 15. Known Limitations & Risks

1. Historical pre-existing DB rows in `comparisons` (e.g., `0cd0ae66`, `30e7e8be`) retain their historical persisted `FAIL` snapshots until a separate Product Owner-authorized recalculation or append-only revalidation is requested.
2. In `calculate_comparison.py` (`L298`), `_build_trace_report` records `unmapped_backup_records` (for truly unmapped unknown descriptions), while non-billed historical `CLARO FIJO_TV METROS` `MES_COMPLETO` catalog rows are intentionally excluded from both top-level cards and false review alerts (`requires_human_review = False`).
3. If an entirely new non-rack service category name appears whose text tokens do not match any canonical family pattern (`DATOS`, `VOZ`, `VIDEO`, `INTERWAN`, `MIXTO`, `PUERTO`, `FIBRA`), and whose BackUp JD description differs syntactically from its prefactura summary string, it will avoid phantom `PASS` and raise `UNMAPPED_ZERO_TARIFF_CATEGORY` / `MISSING_OPERATIONAL_EVIDENCE` for explicit analyst mapping rather than guessing.

---

## 16. Explicit Non-Commit, Non-Push, and Non-Revalidation Declaration

- **Zero `git commit`** commands were executed.
- **Zero `git push`** or remote synchronization commands were executed.
- **Zero historical revalidations** or PostgreSQL mutations were executed.
- All local changes await separate Product Owner review and explicit authorization.
