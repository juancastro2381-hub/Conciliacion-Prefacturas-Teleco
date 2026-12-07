# PHASE — FINAL HARDENING, DATABASE INTEGRITY INVESTIGATION & ACCEPTANCE

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Repository:** `Comparacion_Prefacturas_Teleco`  
**Branch:** `main`  
**Authorized Base `HEAD`:** `b3d0b485623bd953865cec1b0ceb11638531998c` (`b3d0b48`)  
**Git Commit / Push / Revalidation Status:** **STRICTLY NONE EXECUTED** (`0` commits, `0` pushes, `0` historical revalidations, `0` database mutations)

---

## 1. Executive Summary

- **Remediation of `W-01` through `W-04`:** All four code-hardening findings identified in [PHASE_NEW_SERVICE_RECOGNITION_FINAL_SOURCE_CODE_REVIEW.md](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/PHASE_NEW_SERVICE_RECOGNITION_FINAL_SOURCE_CODE_REVIEW.md) have been resolved cleanly in the local working tree and verified with targeted regression tests and the full backend suite (**168 passed, 3 pre-existing skipped, 0 failed** in `105.33s`).
- **Forensic Resolution of `W-05` (Read-Only):** The two post-implementation PostgreSQL recalculations on `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9` (`2026-12-07 00:38:45 UTC`) and `30e7e8be-79c3-43bd-9057-0f0892717ed5` (`2026-12-07 00:43:01 UTC`) were traced to manual executions of `POST /comparisons/{comparison_id}/calculate` via the UI `"Recalcular"` button against the live local backend running modified `v1.2.0` code (`CALCULATE_COMPARISON_PIPELINE`). Page loading, navigation, and browser refreshes **cannot** trigger persisted recalculation (`GET`-only). Immutable `Revalidation #1` baselines (`v1.0.0`, `FAIL -> FAIL`) remain intact.
- **Final Recommendation:** **`ACCEPT WITH CONDITIONS`** — Code implementation (`W-01`–`W-04`), protected rules (`R-001`–`R-004`, `KB-R-001`–`KB-R-012`), tests, and Git state cleanly **`PASS`** (`ACCEPT` on code); operational handling of the live dev-server `W-05` `revalidation_number = 2` rows on `0cd0ae66` and `30e7e8be` must be decided by the Product Owner prior to running separate clean-tree historical revalidations.

---

## 2. Gate-by-Gate Summary

| Gate | Scope | Result | Evidence |
|---|---|---|---|
| **Gate 0** | Branch, `HEAD`, protected SHA-256 & DB baseline | **`PASS`** | `main` @ `b3d0b485623bd953865cec1b0ceb11638531998c`; all 4 protected hashes & DB hashes captured |
| **Gate 1** | `W-01` Rack Capacity Regex hardening | **`PASS`** | `_RACK_CAPACITY_RE` requires `UR` or `UNIDAD(?:ES)?\s+DE\s+RACK`; generic `"10 UNIDADES ENLACE"` -> `None` |
| **Gate 2** | `W-02` Complete `MovementRecord` provenance | **`PASS`** | `_build_movement_extra_info` & `_attach_provenance` cover all Step 3, 4, 5, and remap paths |
| **Gate 3** | `W-03` Zero-tariff & date validation order | **`PASS`** | `resolver.is_phantom_zero_tariff(res)` runs before `CONTRADICTORY_DATES` & consistently across Steps 3, 4, 5, 6 |
| **Gate 4** | `W-04` Unified unmapped evidence & trace parity | **`PASS`** | Authoritative `is_phantom_zero_tariff` shared with `_build_trace_report`; no category-level flag replication |
| **Gate 5** | `W-05` Read-only DB forensic investigation | **`PASS` (`WARNING` recorded)** | Exact IDs, timestamps, fingerprints, log/API origin established; zero DB mutations |
| **Gate 6** | Knowledge registry governance (`1.1.0`) | **`PASS`** | `KB-R-001`–`KB-R-012` (`APPROVED`), `KB-C-001`–`KB-C-011`, immutable `MappingProxyType` intact |
| **Gate 7** | Financial & historical invariants | **`PASS`** | `R-001`–`R-004` (`$1.00 COP`), `commercial_calendar.py`, rounding, frontend untouched |
| **Gate 8** | Unit, integration, full pytest & 34-comp audit | **`PASS`** | Targeted `35/35 PASSED`; full backend `168 passed, 3 skipped`; `34/34` non-mutating check clean |
| **Gate 9** | Final SHA-256, DB & Git integrity verification | **`PASS`** | Exact byte-for-byte match on all protected files, W-05 rows, and `teleco_db` fingerprints |

---

## 3. Exact Files & Functions Modified

- `backend/src/domain/services/infrastructure_identity.py`
  - `_RACK_CAPACITY_RE` (`L22-24`): tightened pattern to `(?:^|[^A-Z0-9])0*(\d+)\s*(?:UR|UNIDAD(?:ES)?\s+DE\s+RACK)(?:$|[^A-Z0-9])`
  - `InfrastructureIdentityResolver.__init__` & `is_phantom_zero_tariff(self, resolution)`: added authoritative `summary_positive_tariff_keys` tracking and single shared zero-tariff phantom predicate.
- `backend/src/domain/services/calculation_engine.py`
  - `calculate_conciliation_for_provider`: unified `resolver.is_phantom_zero_tariff(...)` ordering before `CONTRADICTORY_DATES`, added `prev_raw_desc_by_marquilla` / `curr_raw_desc_by_marquilla` to `CROSS_PERIOD_REMAPPING_DETECTED` evidence, propagated `_attach_provenance` across Step 3 partial continuations/cancellations and Step 5 previous-period removals/cancellations, added `_build_movement_extra_info(...)` across all 4 `MovementRecord` construction loops, excluded phantom zero-tariff rows from Step 6 `total_eval_infra`, and removed global `unmapped_backup_flags` replication from `results[infra]["knowledge_audit"]`.
- `backend/src/application/use_cases/comparisons/calculate_comparison.py`
  - `_build_trace_report`: switched from `defined_canonical_keys` check to `resolver.is_phantom_zero_tariff(res_inf)`, added `UNMAPPED_CONTRADICTORY_DATES` handling parity, explicit `decision` + `reason` fields on `unmapped_backup_records`, and deduplicated global `backup_jd.unmapped_review_flags` + `has_unmapped_review_flags`.
- `backend/tests/unit/domain/test_infrastructure_identity.py`
  - Added `test_w01_generic_unidades_not_rack_capacity_and_phantom_predicate_parity`.
- `backend/tests/integration/test_new_service_recognition.py`
  - Added `test_w02_full_provenance_across_continuations_cancellations_and_remapping` and `test_w03_w04_zero_tariff_order_trace_parity_and_no_category_flag_duplication`.

---

## 4. `W-01` Through `W-04` Root Causes & Corrections

- **`W-01` — Optional `"DE RACK"` Regex:** Previously `UNIDADES?(?:\s+DE\s+RACK)?` allowed `"10 UNIDADES ENLACE"` or `"10 UNIDADES"` to match as rack capacity, and `UNIDADES?` missed singular `"1 UNIDAD DE RACK"`. Corrected to `(?:UR|UNIDAD(?:ES)?\s+DE\s+RACK)` so explicit UR formats (`7UR_UFINET`, `42UR`) and `UNIDAD`/`UNIDADES DE RACK` (`07 UNIDADES DE RACK`, `21 UNIDADES DE RACK`, `1 UNIDAD DE RACK`) resolve deterministically while generic `"10 UNIDADES ENLACE"` and `"10 UNIDADES"` stay unmapped (`None`).
- **`W-02` — Incomplete Movement Provenance:** Step 3 partial continuation (`is_prev_partial` positive/negative variations) and cancellation loops did not invoke `_attach_provenance` or serialize `raw_descripcion_servicio`, `canonical_infra`, `display_infra`, `mapping_method`, `source_row_num`, or `fecha_final_facturacion`, and Step 5 `prev_cancelations_detected` missed raw detail provenance and `fecha_final_facturacion` on BackUp JD cancellations. Centralized into `_attach_provenance` + `_build_movement_extra_info(...)` across all four `MovementRecord` loops (preserving existing behavior without fabricating missing fields) and added `prev_raw_descriptions` / `curr_raw_descriptions` to `CROSS_PERIOD_REMAPPING_DETECTED`.
- **`W-03` — Zero-Tariff Eligibility & Date Validation Ordering:** In Step 3, `CONTRADICTORY_DATES` executed before `is_phantom_zero_tariff`, and Step 5 `prefactura_prev_details` did not check zero-tariff exclusion while Step 4/Step 5 repeated inline tariff checks. Unified all stages onto `resolver.is_phantom_zero_tariff(res)` evaluated before `CONTRADICTORY_DATES` (escalating unmapped contradictory dates globally as `UNMAPPED_CONTRADICTORY_DATES` while keeping genuine billed categories under `CONTRADICTORY_DATES`).
- **`W-04` — Replicated Unmapped Flags & Trace Divergence:** `_build_trace_report` used `defined_canonical_keys` instead of tariff-based `is_phantom_zero_tariff`, and `results[infra]["knowledge_audit"]` copied `unmapped_backup_flags` identically onto every infrastructure card. Removed category-level replication from `knowledge_audit`, unified `_build_trace_report` on `resolver.is_phantom_zero_tariff(res_inf)`, and published deduplicated global flags in `_trace["backup_jd"]["unmapped_review_flags"]` with explicit per-row `decision` and `reason`.

---

## 5. `W-05` Read-Only Forensic Findings & Preventive Safeguard Recommendations

| Attribute | Target Case 1 (`0cd0ae66`) | Target Case 2 (`30e7e8be`) |
|---|---|---|
| **Comparison ID** | `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9` | `30e7e8be-79c3-43bd-9057-0f0892717ed5` |
| **Recoverable Original Baseline (`Revalidation #1`)** | `id = 91d43c64-19c5-45ec-bce7-0023ba4ab6d7`, `rev_num = 1`, `v1.0.0`, `FAIL -> FAIL`, `7` categories (incl. `7UR_UFINET`), `07 UNIDADES DE RACK = $0.00` vs `$432,692.63`, `fp = bd62d718cacf453ef367e1c4c27044d6a4e00e41c379cde7c70bf73fe237c21a`, `digest = cd88a5bae85f059d08ae921ee165182acebc2c8c72f42341d8ac0ac9e23602ae`, `2026-11-30 08:58:49.839208+00:00` | `id = fe0ae31c-73e7-4127-8159-1465cb722a11`, `rev_num = 1`, `v1.0.0`, `FAIL -> FAIL`, `6` categories, `07 UNIDADES DE RACK = $0.00` vs `$378,606.05`, `fp = 223534faea9cd807b1b8be1595cba65d95f442c13674e6d90f23b103e5ad7639`, `digest = b6c5c4ada60b7d54520f28d07cbe60bb37affe10fb4479c2c20cda2318b91c0f`, `2026-12-01 07:32:17.914055+00:00` |
| **Current `comparisons.results`** | `status = COMPLETADA`, updated `2026-12-07 00:38:45.938764+00:00` (`snapshot 2026-12-07T00:38:54.558879+00:00`, `v1.2.0` / `KB v1.1.0`), `6` categories, `07 UNIDADES DE RACK = $432,692.77 PASS` (`$0.14` residual) | `status = COMPLETADA`, updated `2026-12-07 00:43:01.002237+00:00` (`snapshot 2026-12-07T00:43:06.708749+00:00`, `v1.2.0` / `KB v1.1.0`), `6` categories, `07 UNIDADES DE RACK = $378,606.18 PASS` (`$0.13` residual) |
| **Live Recalculation (`Revalidation #2`)** | `id = 749fb1aa-d971-4e89-a03f-fc791167b15a`, `rev_num = 2`, `v1.2.0`, `engine_build_id = AUTHORITATIVE_HEAD`, `fp = 6dd5b2344dee85461e66029b4897fc40bd88103d78b4acc2208380afe877aaed`, `digest = cd88a5ba...`, `provenance = CALCULATE_COMPARISON_PIPELINE`, `orig_fin = PASS -> recalc_fin = PASS`, `2026-12-07 00:38:45.938764+00:00` | `id = 0aca519f-2041-497f-9a67-62b58c8239f5`, `rev_num = 2`, `v1.2.0`, `engine_build_id = AUTHORITATIVE_HEAD`, `fp = cc2c257824d88a6e188e54dd6d242c63f0039e1aa3f095fb1ec7809a8349a6e2`, `digest = b6c5c4ad...`, `provenance = CALCULATE_COMPARISON_PIPELINE`, `orig_fin = PASS -> recalc_fin = PASS`, `2026-12-07 00:43:01.002237+00:00` |
| **Audit Log Evidence** | Log `8db4e2dc-cb1c-42af-9bf9-84c81073c361` (`COMPARISON_EXECUTED`, `00:38:45.938764+00:00`): `Fingerprint: 6dd5b2344dee... \| Engine: v1.2.0 \| Rules: v1.0.0 \| Infraestructuras evaluadas: 6` | Log `80b451bc-c85d-445e-a949-cfcf3b12a7b4` (`COMPARISON_EXECUTED`, `00:43:01.002237+00:00`): `Fingerprint: cc2c257824d8... \| Engine: v1.2.0 \| Rules: v1.0.0 \| Infraestructuras evaluadas: 6` |

- **Origin & Trigger Analysis:** Static inspection of `frontend/src` (`page.tsx:105-109`, `ComparisonDetailHeader.tsx:64-76`, `comparison.service.ts:57-58`) and `backend/src` (`comparisons.py:257-265`) proves `CalculateComparisonUseCase.execute(...)` is bound **exclusively** to `POST /comparisons/{comparison_id}/calculate`, which is triggered **only** by clicking the explicit `"Recalcular"` / `"Ejecutar Conciliación"` button. Ordinary page load, navigation, refresh, and React rendering issue read-only `GET` requests only and **cannot** trigger persisted recalculation. The two `00:38/00:43 UTC` writes (`19:38/19:43 -05:00`, after Gate 7 ended at `18:53`) came from explicit `"Recalcular"` API calls hitting the running local development backend server while it had the uncommitted `v1.2.0` Python modules loaded.
- **Why `CalculateComparisonUseCase` Persisted `PASS -> PASS` Without Separate Historical Revalidation Authorization:** `calculate_comparison.py:393-461` unconditionally overwrites `comp.results` first (`L393`), then computes `overall_fin` of the new result and writes a `CALCULATE_COMPARISON_PIPELINE` row to `comparison_revalidations` (`L450-459`) marking `original_financial_status = overall_fin` when that `(comparison_id, configuration_fingerprint, input_files_digest)` pair does not yet exist — with no historical lock check on already `COMPLETADA` comparisons and no clean-tree lock.
- **Recommended Preventive Safeguards (for future authorization):**
  1. Add a server-side immutability guard (`is_historically_locked` or explicit confirmation gate on `COMPLETADA` comparisons with existing revalidations) so manual `"Recalcular"` clicks on locked historical periods are rejected unless explicitly unlocked/authorized.
  2. Never run `CalculateComparisonUseCase` write actions from UI against the production/historical `teleco_db` during local branch development; point local UI/dev servers at an isolated scratch/dev database (`teleco_db_dev`).
  3. Capture `pre_existing_fin_status` from the prior `comparisons.results` / `Revalidation #1` **before** overwriting `comp.results` if recalculation is explicitly permitted, rather than setting `original_financial_status = overall_fin`.

---

## 6. Before / After Behavior Summary

| Scenario | Before Hardening (`v1.2.0` initial) | After Hardening (`W-01`–`W-04`) |
|---|---|---|
| `"10 UNIDADES ENLACE"` / `"10 UNIDADES"` | Matched `(\d+)\s*UNIDADES` as `10 UNIDADES DE RACK` | Unmapped (`extract_rack_capacity` -> `None`, `FALLBACK_UNMAPPED`) |
| `"1 UNIDAD DE RACK"`, `"07 UNIDADES DE RACK"`, `"7UR_UFINET"` | Matched `07`/`7UR`; `"1 UNIDAD DE RACK"` failed `UNIDADES?` | All resolve deterministically (`1`, `7`, `7` respectively) |
| Partial continuations & cancellations (`MovementRecord.extra_info`) | Missing `raw_descripcion_servicio`, `source_row_num`, `fecha_final_facturacion` | Full authentic provenance attached uniformly via `_attach_provenance` & `_build_movement_extra_info` |
| Disjoint remapping `HumanReviewFlag` | Only normalized bucket names | Also preserves `prev_raw_descriptions` & `curr_raw_descriptions` |
| Unmapped zero-tariff row with `init_fact < init_serv` | Logged `CONTRADICTORY_DATES` into un-emitted category dict | Caught first by `resolver.is_phantom_zero_tariff` -> `UNMAPPED_CONTRADICTORY_DATES` in global `_trace` |
| `results[infra]["knowledge_audit"]` | Replicated `unmapped_backup_flags` onto every card | Strictly scoped per infrastructure; global unmapped flags live in `_trace["backup_jd"]["unmapped_review_flags"]` |
| `_build_trace_report` vs Engine phantom test | Checked `defined_canonical_keys` (could diverge at `$0` defined tariff) | Shares single `resolver.is_phantom_zero_tariff(res_inf)` method + explicit `decision` & `reason` |

---

## 7. New Regression Tests & Full Test Results (Gate 8)

- **Targeted Suites (`pytest tests/unit/domain/test_infrastructure_identity.py tests/unit/domain/test_reconciliation_knowledge.py tests/unit/domain/test_calculation_snapshot.py tests/integration/test_new_service_recognition.py -v -p no:cacheprovider`):** **`35 passed, 0 failed in 3.45s`**.
  - Verified all required coverage items A–E: valid vs generic `"10 UNIDADES ENLACE"` / `"10 UNIDADES"`, `7`/`21`/`42` & provider isolation, provenance across activations/cancellations/partial periods/continuations/remappings/missing provenance (`None` never fabricated), zero-tariff contradictory dates vs billed contradictory dates, `prefactura_prev_details` zero-tariff exclusion, `_build_trace_report` parity, global vs category flags (`0` duplication), `CLARO FIJO_TV METROS` quiet retention, `0cd0ae66`, `30e7e8be`, `2ee409d2`, `d710088d`, C&W Day-30 / Feb-28, shared CW marquillas, and all 4 providers.
- **Full Backend Suite (`pytest tests -v --tb=short -p no:cacheprovider`):** **`168 passed, 3 skipped, 0 failed in 105.33s`**.
  - Pre-existing environment skips (3):
    1. `tests/integration/test_calculation_engine_real_data.py::test_real_data_claro_fijo_diciembre_2024_enero_2025`
    2. `tests/integration/test_comparison_determinism.py::test_primary_validation_boundary_on_fail`
    3. `tests/integration/test_systemic_calculation_corrections.py::test_cw_dec2024_jan2025_real_data_all_eight_services`
- **Frontend Check:** Untouched (`git diff -- frontend/` is empty).

---

## 8. Historical Comparison Regression Results (34 Active Comparisons — Non-Mutating)

- Executed `scratch/run_34_comp_regression.py` across all `34` active stored comparisons (`is_deleted = false`, `await db.rollback()`):
  - **`31 / 34` comparisons:** Exact `0.00 COP` monetary parity, identical status, identical category counts (`including 0cd0ae66 -> PASS 6 cats $432,692.77/$0.14 and 30e7e8be -> PASS 6 cats $378,606.18/$0.13` matching their stored `v1.2.0` state and Revalidation matrix expectations).
  - **`3 / 34` legacy pre-Phase-4 CW comparisons (`0bd66ae9`, `546b3437`, `b6a24cd4`):** Identical `PASS` status and `8` categories; documented `$0.01 COP` rounding parity difference vs pre-Phase-4 `comparisons.results` matching Phase 8B Revalidation `#1` (`LEGACY_ROUNDING_RESULT`).
  - Zero unexplained changes across any active comparison.

---

## 9. Protected Rule, Database & Git Integrity Verification (Gate 9)

- **Protected Source SHA-256 Hashes (Gate 0 == Gate 9 Exact Match):**
  - `rule_engine.py`: `FD1C3ABCC0226C34B98D2A18E3BC5F67FB912DEA4A2E37045A19BD5235878A2C`
  - `commercial_calendar.py`: `9081DC3041B1C6698DFEC78B61E6A67EDC49DB108DE62BD8445C7E7A3087F5BB`
  - `settings.py`: `FABC9367DFF857F780DFB007650A30419397C4833FC9D7F7A3700A7F3FF8D373`
  - `novedades_classifier.py`: `F6C95250D8663830A774A229261F991EF44CC0085A99FB381FDA2351E553ED8E`
  - `R-001`–`R-004` (`DECIMAL_TOLERANCE_COP = 1.00`) and `KB-R-001`–`KB-R-012` / `KB-C-001`–`KB-C-011` (`KNOWLEDGE_REGISTRY_VERSION = "1.1.0"`) unchanged.
- **PostgreSQL Baseline (Gate 0 == Gate 9 Byte-for-Byte Match):**
  - `comparisons_total = 52`, `comparisons_active = 34`, `comparisons_sha256 = 7397d20ddba97dad7b9f6b8b556c6ced3918842e72917a839a01eee8e6d26d94`
  - `revalidations_total = 49`, `revalidations_sha256 = 22e46be3c0f68ea41df1d07837454b0fc885a1f32e545d42ef88c6f385fe7e31`
  - W-05 Target Hashes Unchanged: `0cd0ae66` comp `0ae9534082691fcd09bffbab878fbbb409c8bcf7eac8482248ea3831eb7bb922` / Rev#1 `d0ae05d666f0807678538b04f4d7e9e8657788e61a978f5c7cfd9b2d613c173f` / Rev#2 `54e6c50ed24658546552c3070dfe2ab31864079fde493c9cd195f0a80c752c5c`; `30e7e8be` comp `c96d4153a7dc8b3fe7e2ea687cae11f0f580b1b3256369d86a023eeec5995dec` / Rev#1 `757efc8e8caeeead1bd59c7e13a9ae68ddc2c4c508178c7729be38cacaae0f74` / Rev#2 `74d900867860c5b992d138c1e667fdfdbe924952797fc6828bff670a92a97647`.
- **Git State:** Branch `main`, `HEAD = b3d0b485623bd953865cec1b0ceb11638531998c` (`origin/main = 74cae9dd22709386be7f01a9d9ccb856e122bb53` `[ahead 1]`), zero commits, zero pushes, zero destructive operations.

---

## 10. Remaining Warnings, Limitations & Final Recommendation

- **Code Hardening Status:** Zero remaining defects from `W-01`–`W-04`.
- **Operational Condition (`W-05`):** Two `CALCULATE_COMPARISON_PIPELINE` (`AUTHORITATIVE_HEAD`, `v1.2.0`) `revalidation_number = 2` rows already exist on `0cd0ae66` (`749fb1aa`) and `30e7e8be` (`0aca519f`) due to the live manual recalculations at `00:38/00:43 UTC`. Under `uq_comparison_revalidations_provenance` and `uq_comparison_revalidations_seq`, any future authoritative clean-tree closure revalidation for `0cd0ae66` or `30e7e8be` will require an explicit Product Owner decision (e.g., whether to supersede/clean those live dev rows vs append `revalidation_number = 3` under an incremented metadata/patch version after adding historical lock protections).
- **Final Recommendation:** **`ACCEPT WITH CONDITIONS`** (code ready for commit once Product Owner authorizes local commit and decides how to govern the `W-05` dev-server rows before historical revalidation).
