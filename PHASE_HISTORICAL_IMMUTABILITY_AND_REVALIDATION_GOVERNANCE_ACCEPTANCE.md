# PHASE — HISTORICAL COMPARISON IMMUTABILITY & REVALIDATION GOVERNANCE ACCEPTANCE

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Repository:** `Comparacion_Prefacturas_Teleco`  
**Branch:** `main`  
**Authorized Base `HEAD`:** `b3d0b485623bd953865cec1b0ceb11638531998c` (`b3d0b48`)  
**Git Commit / Push / Revalidation Status:** **STRICTLY NONE EXECUTED** (`0` commits, `0` pushes, `0` historical revalidations, `0` Alembic migrations, `0` database mutations)  

---

## 1. Executive Summary

- **Historical Immutability Lock Implemented:** Ordinary recalculation (`CalculateComparisonUseCase.execute()` and `POST /api/v1/comparisons/{comparison_id}/calculate`) now strictly enforces a lifecycle guard rejecting any `COMPLETADA` comparison with `HistoricalComparisonLockedError` mapped to **HTTP `409 Conflict`** (`error_code = "HISTORICAL_COMPARISON_LOCKED"`) **before** file parsing, engine calculation, status mutation, snapshot updates, log creation, or revalidation inserts.
- **Original State Preservation Defect Remediated:** Before executing any calculation permitted on an eligible non-completed comparison (e.g., `BORRADOR` or `ERROR`), the pipeline captures an immutable `OriginalComparisonState` snapshot (`original_lifecycle_status`, `original_financial_status`, prior results, prior `_snapshot`, engine version, and configuration fingerprint) and never mutates `comp.status` to `PROCESANDO` mid-flight.
- **Atomic Rollback Integrity Restored:** Any failure during calculation, result validation, or persistence triggers `await self.session.rollback()`, leaving persisted comparison state, results, revalidations, and audit logs completely unchanged.
- **Validation Status:** Targeted governance and regression suite **64 passed, 1 skipped, 0 failed**; full backend pytest suite **181 passed, 3 skipped, 0 failed** (`113.15s`); non-mutating 34-comparison historical comparative audit **34/34 clean**; all protected SHA-256 checksums and operational `teleco_db` rows match Gate 0 byte-for-byte.
- **Final Recommendation:** **`ACCEPT`** — Historical immutability and original-state preservation safeguards are verified locally and ready for Product Owner commit/revalidation authorization.

---

## 2. Exact Root Cause of the Original-State Capture Defect

In the previous implementation of [calculate_comparison.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/calculate_comparison.py):

1. **No Lifecycle Guard on `COMPLETADA` Comparisons:** `CalculateComparisonUseCase.execute()` loaded `ComparisonModel` without checking whether `comp.status == ComparisonStatusEnum.COMPLETADA`, allowing ordinary `POST /api/v1/comparisons/{comparison_id}/calculate` requests to re-run calculations on closed historical periods.
2. **Pre-Capture Status & Result Overwrite:** The pipeline immediately set `comp.status = ComparisonStatusEnum.PROCESANDO` with `flush()`, then overwrote `comp.results` (`L438-442`) and `comp.status = ComparisonStatusEnum.COMPLETADA` (`L445`) **before** evaluating or persisting `ComparisonRevalidationModel` (`L448-506`).
3. **Self-Referential `original_financial_status`:** Inside step `6b`, `original_lifecycle_status=comp.status` and `original_financial_status=overall_fin` were both read **from the newly overwritten state and newly computed `results_dict`**, with `recalculated_financial_status=overall_fin` and `has_financial_status_change=False` hardcoded. Consequently, recalculating an already historical `FAIL` comparison whose new engine verdict was `PASS` falsely recorded `original_financial_status = "PASS"` and `recalculated_financial_status = "PASS"`.
4. **Non-Atomic Failure Mutation:** The `except Exception:` block set `comp.status = ComparisonStatusEnum.ERROR`, added a failure log, and called `await self.session.commit()` rather than rolling back prior mutations.

---

## 3. Files and Functions Changed

- [revalidation_exceptions.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/exceptions/revalidation_exceptions.py)
  - Added `HistoricalComparisonLockedError(RevalidationError)` (`error_code = "HISTORICAL_COMPARISON_LOCKED"`, storing `comparison_id`, `current_status`, `message`).
- [__init__.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/exceptions/__init__.py)
  - Exported `HistoricalComparisonLockedError` in `__all__`.
- [calculate_comparison.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/calculate_comparison.py)
  - Added `OriginalComparisonState`, `_normalize_lifecycle_status()`, `extract_persisted_financial_status()`, `capture_original_comparison_state()`, `_extract_service_amount()`, and `_compute_differences_versus_original()`.
  - Refactored `CalculateComparisonUseCase.execute()` into the strict 7-step lifecycle-guarded, state-preserving, transactionally atomic sequence and converted failure handling to full `await self.session.rollback()`.
- [comparisons.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/presentation/api/v1/endpoints/comparisons.py)
  - Added explicit `except HistoricalComparisonLockedError` handler on `POST /api/v1/comparisons/{comparison_id}/calculate` returning **HTTP `409 Conflict`** with structured payload `{"error_code": "HISTORICAL_COMPARISON_LOCKED", "message": ..., "comparison_id": ..., "status": "COMPLETADA"}`.
- [test_comparison_determinism.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_comparison_determinism.py)
  - Updated `test_idempotency_same_comparison_repeated_runs` to validate determinism across three fresh `BORRADOR` comparisons and explicitly assert `HistoricalComparisonLockedError` (`HISTORICAL_COMPARISON_LOCKED`) on attempting to re-execute an already `COMPLETADA` comparison.
- [test_historical_immutability_governance.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_historical_immutability_governance.py) (new)
  - Added 13 isolated integration/unit governance tests covering all Gate 4 scenarios (`A`–`D`).

*(All approved `W-01`–`W-04` domain changes in `infrastructure_identity.py`, `calculation_engine.py`, `reconciliation_knowledge.py`, `calculation_snapshot.py`, and their unit/integration tests were preserved intact without modification.)*

---

## 4. Historical Lock Implementation Details

- **Enforcement Point:** Server-side application layer inside `CalculateComparisonUseCase.execute()`, immediately after verifying the comparison record exists (`is_deleted = False`).
- **Rule Scope:** Applies uniformly to **every** comparison whose normalized lifecycle status equals `ComparisonStatusEnum.COMPLETADA.value` (`"COMPLETADA"`), regardless of provider, period, comparison ID, or presence/absence of prior revalidations.
- **No Bypass Surface:** `CalculateComparisonUseCase.execute(comparison_id: UUID)` and `calculate_comparison(comparison_id: UUID)` accept **no** `force`, `override`, or `allow_recalculation` query/body flags; query params or JSON bodies attempting to supply bypass flags are ignored and still return `409 Conflict`.
- **Zero Pre-Lock Side Effects:** When locked, no file parsing runs, `calculate_conciliation_for_provider()` is never invoked (`call_count == 0`), `comp.status` and `comp.results` remain untouched, and zero rows are inserted into `comparison_revalidations` or `comparison_logs`.

---

## 5. Original-State Preservation Sequence

For eligible non-completed comparisons (`BORRADOR`, `ERROR`, `PROCESANDO`), `CalculateComparisonUseCase.execute()` enforces this strict sequence:

1. **Load Persisted Record:** Select active `ComparisonModel` (`is_deleted = False`).
2. **Validate Eligibility & Inputs:** Reject `COMPLETADA` with `HistoricalComparisonLockedError` (`409 Conflict`); validate all 3 required `UploadedFileModel` entries exist before calculation.
3. **Capture Immutable Original State:** Call `capture_original_comparison_state(comp)` using `copy.deepcopy()` before any parsing or in-memory mutation, freezing `original_lifecycle_status`, `original_financial_status` (`"PASS"`, `"FAIL"`, or `"NOT_CALCULATED"`), `original_results`, `original_snapshot`, `original_engine_version`, `original_configuration_fingerprint`, `original_completed_at`, and `original_execution_time_seconds`.
4. **Execute Primary Engine:** Parse files, fetch applicable `AnnualTariffConfigModel`, compute `results_dict`, `_trace`, and `calc_snapshot`.
5. **Validate New Result & Compute Deltas:** Verify every non-`_` service entry is a dictionary containing `status in {"PASS", "FAIL"}`; compute `new_financial_status` and `_compute_differences_versus_original(original_state, results_dict, new_financial_status)` (`RECALCULATION_STATUS_CHANGE`, `RECALCULATION_FINANCIAL_DIFFERENCE`, or `NO_DIFFERENCE`).
6. **Persist Atomically:** Update `comp.results`, `comp.completed_at`, `comp.execution_time_seconds`, and `comp.status = ComparisonStatusEnum.COMPLETADA`.
7. **Append Audit Evidence & Commit:** Insert `ComparisonRevalidationModel` via append-only `ComparisonRevalidationRepositoryImpl.create(...)` using the genuinely captured `original_lifecycle_status` and `original_financial_status` plus `ComparisonLogModel` (`COMPARISON_EXECUTED`), then execute `await self.session.commit()`. On any exception, execute `await self.session.rollback()` and re-raise.

---

## 6. Ordinary Calculation vs. Historical Revalidation Separation

| Dimension | A. Ordinary Calculation (`POST /api/v1/comparisons/{id}/calculate`) | B. Historical Revalidation (`persist_historical_revalidation_phase8b.py` / Future Dedicated Pipeline) |
|---|---|---|
| **Allowed Lifecycle State** | Non-completed comparisons only (`BORRADOR`, `ERROR`) | Completed historical comparisons (`COMPLETADA`) |
| **Behavior on `COMPLETADA`** | Strictly blocked (`409 Conflict` / `HISTORICAL_COMPARISON_LOCKED`) | Permitted only through explicit Product Owner authorization & clean Git tree (`DirtyWorkingTreeError` otherwise) |
| **Mutability of `comparisons.results` / `status`** | Transitions eligible calculation to `COMPLETADA` once | Strictly forbidden (`0 UPDATEs` to original historical comparison) |
| **Revalidation Persistence** | Writes baseline record through `ComparisonRevalidationRepositoryImpl.create(...)` capturing pre-calc original state | Strictly append-only `comparison_revalidations` row (`revalidation_number = N + 1`, `uq_comparison_revalidations_provenance`, `ON DELETE RESTRICT`) |
| **Metadata Provenance** | Captures snapshot + `CALCULATE_COMPARISON_PIPELINE` provenance | Captures verified clean-tree `HEAD` SHA (`engine_build_id`), `engine_version`, `knowledge_registry_version`, `configuration_fingerprint`, `input_files_digest` |

*(No dedicated runtime HTTP endpoint for historical revalidation exists in `backend/src/presentation/api/`; creating or exposing an operational historical revalidation workflow remains out of scope for this phase and requires separate Product Owner authorization.)*

---

## 7. Regression Tests and Exact Results

Command run after final edits (isolated `sqlite+aiosqlite:///:memory:`, zero writes to `teleco_db`):
`pytest tests/integration/test_historical_immutability_governance.py tests/integration/test_comparison_determinism.py tests/integration/test_historical_revalidation_phase8b.py tests/integration/test_new_service_recognition.py tests/unit/domain/test_infrastructure_identity.py tests/unit/domain/test_reconciliation_knowledge.py tests/unit/domain/test_calculation_snapshot.py -v --tb=short -p no:cacheprovider`

- **Result:** **`64 passed, 1 skipped, 0 failed in 52.31s`** (`test_historical_immutability_governance.py`: `13/13 passed`).
- **Pre-existing Skip (1):** `tests/integration/test_comparison_determinism.py::test_primary_validation_boundary_on_fail` (legacy Dec 2024 / Jan 2025 fixture files absent locally).
- **Gate 4 Coverage Mapping (Cases 1–26):**
  - **A (1–8):** `test_completed_comparison_rejected_across_all_providers_and_api[CLARO_FIJO|CW|MOVISTAR_FIJO|UFINET]` (`409 Conflict`, engine spy `call_count == 0`, bypass param rejection, unchanged `results`/`status`/`_snapshot`/revalidations/logs).
  - **B (9–11):** `test_eligible_borrador_executes_then_locks_and_missing_files_rejected` & `test_failed_calculation_rolls_back_all_writes`.
  - **C (12–17):** `test_extract_and_capture_original_state_unit`, `test_original_state_preserved_across_all_status_transitions` (`FAIL->PASS`, `PASS->FAIL`, `PASS->PASS`, `FAIL->FAIL`), and `test_failed_persistence_transaction_rolls_back_comparison_state`.
  - **D (18–20):** `test_revalidation_repository_append_only_and_sequence_preserved` & `test_historical_revalidation_phase8b.py`.
  - **E (21–26):** `test_new_service_recognition.py` (`9/9 passed`), `test_infrastructure_identity.py` (`5/5 passed`), `test_reconciliation_knowledge.py` (`14/14 passed`), `test_calculation_snapshot.py` (`7/7 passed`).

---

## 8. Full Backend Test Results & Frontend Check

- **Full Backend Pytest (`pytest tests -v --tb=short -p no:cacheprovider`):** **`181 passed, 3 pre-existing skipped, 0 failed in 113.15s`**.
  - Pre-existing environment skips (3):
    1. `tests/integration/test_calculation_engine_real_data.py::test_real_data_claro_fijo_diciembre_2024_enero_2025`
    2. `tests/integration/test_comparison_determinism.py::test_primary_validation_boundary_on_fail`
    3. `tests/integration/test_systemic_calculation_corrections.py::test_cw_dec2024_jan2025_real_data_all_eight_services`
- **Frontend Verification:** `git diff --stat -- frontend/` is empty; `npx tsc --noEmit` inside `frontend/` exited cleanly with code `0`.

---

## 9. Non-Mutating 34-Comparison Historical Audit Results (Gate 5)

Executed `scratch/run_34_comp_regression.py` in strictly non-mutating rollback mode (`await db.rollback()`, `0` SQL writes):

- **`total_evaluated`:** `34` active historical comparisons (`is_deleted = False`).
- **`changed_count`:** `3` (`31/34` matched stored state to `$0.00 COP` with identical status and category counts):
  - `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330` (`CW`, `2026-03-01 -> 2026-04-01`): `PASS -> PASS`, `8` categories, `DATOS` `821519.34 -> 821519.33` (legacy pre-Phase-4 `$0.01 COP` rounding parity).
  - `546b3437-bcd1-4090-b88c-1573a70c5ac7` (`CW`, `2026-03-01 -> 2026-04-01`): `PASS -> PASS`, `8` categories, `DATOS` `821519.34 -> 821519.33` (legacy pre-Phase-4 `$0.01 COP` rounding parity).
  - `b6a24cd4-d268-49f3-a135-dd7a4649edaf` (`CW`, `2026-01-01 -> 2026-02-01`): `PASS -> PASS`, `8` categories, `VIDEO` `873544.89 -> 873544.88` (legacy pre-Phase-4 `$0.01 COP` rounding parity).
- Zero unexplained financial, status, or category regressions observed.

---

## 10. Protected File SHA-256 Comparison

| File | Gate 0 SHA-256 | Gate 6 SHA-256 | Status |
|---|---|---|---|
| `backend/src/domain/services/rule_engine.py` | `FD1C3ABCC0226C34B98D2A18E3BC5F67FB912DEA4A2E37045A19BD5235878A2C` | `FD1C3ABCC0226C34B98D2A18E3BC5F67FB912DEA4A2E37045A19BD5235878A2C` | **MATCH** |
| `backend/src/domain/services/commercial_calendar.py` | `9081DC3041B1C6698DFEC78B61E6A67EDC49DB108DE62BD8445C7E7A3087F5BB` | `9081DC3041B1C6698DFEC78B61E6A67EDC49DB108DE62BD8445C7E7A3087F5BB` | **MATCH** |
| `backend/src/infrastructure/config/settings.py` | `FABC9367DFF857F780DFB007650A30419397C4833FC9D7F7A3700A7F3FF8D373` | `FABC9367DFF857F780DFB007650A30419397C4833FC9D7F7A3700A7F3FF8D373` | **MATCH** |
| `backend/src/domain/services/novedades_classifier.py` | `F6C95250D8663830A774A229261F991EF44CC0085A99FB381FDA2351E553ED8E` | `F6C95250D8663830A774A229261F991EF44CC0085A99FB381FDA2351E553ED8E` | **MATCH** |

`R-001`–`R-004` (`DECIMAL_TOLERANCE_COP = 1.00`), `KB-R-001`–`KB-R-012`, `KB-C-001`–`KB-C-011`, and `W-01`–`W-04` remain untouched and intact.

---

## 11. PostgreSQL Before/After Integrity Comparison (`teleco_db`)

| Metric | Gate 0 Baseline | Gate 6 Final | Status |
|---|---|---|---|
| `comparisons_total` | `52` | `52` | **UNCHANGED** |
| `comparisons_active` | `34` | `34` | **UNCHANGED** |
| `comparisons_sha256` | `7397d20ddba97dad7b9f6b8b556c6ced3918842e72917a839a01eee8e6d26d94` | `7397d20ddba97dad7b9f6b8b556c6ced3918842e72917a839a01eee8e6d26d94` | **EXACT MATCH** |
| `revalidations_total` | `49` | `49` | **UNCHANGED** |
| `revalidations_sha256` | `22e46be3c0f68ea41df1d07837454b0fc885a1f32e545d42ef88c6f385fe7e31` | `22e46be3c0f68ea41df1d07837454b0fc885a1f32e545d42ef88c6f385fe7e31` | **EXACT MATCH** |

---

## 12. Confirmation on Protected UFINET Historical Records

Verified byte-for-byte identical between Gate 0 and Gate 6:

- **`0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`:**
  - Comparison row SHA-256: `cf314b14a5d12b51b500584289a3277d38ef64cda86520452b5623792e043a97` (**EXACT MATCH**)
  - Revalidation `#1` (`91d43c64-19c5-45ec-bce7-0023ba4ab6d7`): `6c0e8bd69a3d8d96855d616f8a582cf12c140e917f93fdde1115946ad73aba48` (**EXACT MATCH**)
  - Revalidation `#2` (`749fb1aa-d971-4e89-a03f-fc791167b15a`): `628e738c712d53e8c8f3ce132da7fa753ee65ff926768dbf1fbe7019f0ba9b92` (**EXACT MATCH**)
- **`30e7e8be-79c3-43bd-9057-0f0892717ed5`:**
  - Comparison row SHA-256: `bada5803b2d90217d63cac120d05bc72c9bc5ac2d2960ed887840fa437b01fcf` (**EXACT MATCH**)
  - Revalidation `#1` (`fe0ae31c-73e7-4127-8159-1465cb722a11`): `b09e5b3f84e85918209e37fc459ae1fe795d5377c817f86693bd91e1f78eab19` (**EXACT MATCH**)
  - Revalidation `#2` (`0aca519f-2041-497f-9a67-62b58c8239f5`): `6a4f0c20dfcfc230720b020a7297ac06d522c8c521a5f1db38cdd196ddfcd211` (**EXACT MATCH**)

---

## 13. Final Git Status

- **Branch:** `main`
- **`HEAD`:** `b3d0b485623bd953865cec1b0ceb11638531998c` (unchanged; zero commits, zero pushes)
- **Modified Tracked Files (`M`):**
  - `backend/src/application/use_cases/comparisons/calculate_comparison.py`
  - `backend/src/domain/exceptions/__init__.py`
  - `backend/src/domain/exceptions/revalidation_exceptions.py`
  - `backend/src/presentation/api/v1/endpoints/comparisons.py`
  - `backend/tests/integration/test_comparison_determinism.py`
  - *(Plus previously approved `W-01`–`W-04` changes in `calculation_engine.py`, `calculation_snapshot.py`, `reconciliation_knowledge.py`, `test_calculation_snapshot.py`, `test_reconciliation_knowledge.py`)*
- **Untracked Files (`??`):**
  - `backend/tests/integration/test_historical_immutability_governance.py`
  - `PHASE_HISTORICAL_IMMUTABILITY_AND_REVALIDATION_GOVERNANCE_ACCEPTANCE.md`
  - *(Plus previously approved `infrastructure_identity.py`, `test_new_service_recognition.py`, `test_infrastructure_identity.py`, and prior `.md` reports)*

---

## 14. Remaining Limitations and Operational Risks

1. **Frontend UX Handling of `409 Conflict` (`frontend/` untouched per scope):** The backend now enforces `409 HISTORICAL_COMPARISON_LOCKED` server-side regardless of client UI state. Until a separate authorized frontend phase updates `ComparisonDetailHeader.tsx` / `page.tsx`, clicking an active `"Recalcular"` button on a `COMPLETADA` comparison in the UI will safely be blocked by the API with HTTP `409` rather than corrupting data, though a dedicated historical-lock UI banner/disable state is not yet added.
2. **File Upload Endpoint on Completed Comparisons:** `UploadComparisonFileUseCase` was out of scope for this phase; if file replacement on `COMPLETADA` comparisons is to be restricted similarly, that requires a separate Product Owner task.
3. **Prior Dev-Server Rows (`Revalidation #2` on `0cd0ae66` & `30e7e8be`):** As documented in Gate 0 and the prior phase, those pre-existing `W-05` rows remain preserved byte-for-byte; governing them before any future authorized clean-tree historical revalidation (`#3` vs superseding dev rows) remains a separate Product Owner decision.
4. **Local Development Backend Process:** Any pre-existing running dev server process should be restarted cleanly once changes are committed so it loads the new `CalculateComparisonUseCase` guard.

---

## 15. Explicit Final Recommendation

**`ACCEPT`** — All Gates `0` through `6` passed cleanly with recorded evidence. The historical immutability guard (`409 Conflict` / `HISTORICAL_COMPARISON_LOCKED`), pre-calculation original-state preservation, transactional rollback safety, full backend test suite (`181 passed, 3 pre-existing skipped, 0 failed`), and non-mutating 34-comparison audit all pass with zero mutations to protected rules, historical `teleco_db` rows, or Git history. **Stopped and awaiting separate Product Owner authorization before any commit or clean-tree historical revalidation.**
