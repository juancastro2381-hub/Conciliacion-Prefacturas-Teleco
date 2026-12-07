# PHASE — HISTORICAL LIFECYCLE FINDINGS REMEDIATION ACCEPTANCE

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Repository:** `Comparacion_Prefacturas_Teleco`  
**Branch:** `main`  
**Authorized Base `HEAD`:** `b3d0b485623bd953865cec1b0ceb11638531998c` (`b3d0b48`)  
**Git Commit / Push / Revalidation Status:** **STRICTLY NONE EXECUTED** (`0` commits, `0` pushes, `0` historical revalidations, `0` database migrations, `0` mutations against operational `teleco_db`)  

---

## 1. Original Findings

Remediated all six findings documented in [PHASE_HISTORICAL_LIFECYCLE_INDEPENDENT_FINAL_REVIEW.md](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/PHASE_HISTORICAL_LIFECYCLE_INDEPENDENT_FINAL_REVIEW.md):

| ID | Severity | Original Finding Summary | Resolution Status |
|---|---|---|---|
| **`H-01`** | **High** | `DELETE /api/v1/comparisons/{id}`, `DeleteComparisonUseCase`, `ComparisonRepositoryImpl.soft_delete()`, and `ComparisonRepositoryImpl.update()` bypassed `ComparisonLifecyclePolicy`, `FOR UPDATE NOWAIT`, and `comparison_execution_locks`. | **RESOLVED (`PASS`)** |
| **`M-01`** | **Medium** | `await self.session.refresh(db_file)` ran inside the pre-commit disk-revert `try/except` block in `UploadComparisonFileUseCase`, risking file revert/deletion after DB commit succeeded. | **RESOLVED (`PASS`)** |
| **`M-02`** | **Medium** | Lifecycle/validation rejections after acquiring row locks relied on FastAPI's session teardown rather than explicit rollback inside use cases/repositories, leaving direct Python sessions open. | **RESOLVED (`PASS`)** |
| **`M-03`** | **Medium** | Real cross-process PostgreSQL `SELECT ... FOR UPDATE NOWAIT` (`SQLSTATE 55P03`) contention had not been executed against two real independent PostgreSQL connections. | **RESOLVED & EXECUTED (`PASS`)** |
| **`L-01`** | **Low** | Partial failure inside `shutil.copyfile()` left `placed_new_file = False`, skipping recovery/backup cleanup on `file_path`. | **RESOLVED (`PASS`)** |
| **`L-02`** | **Low** | Replacing an existing `UploadedFileModel` row left `checksum` un-updated/stale relative to newly stored file bytes. | **RESOLVED (`PASS`)** |

---

## 2. Root Causes

- **`H-01`:** `ComparisonRepositoryImpl.soft_delete()` and `.update()` queried `ComparisonModel` directly without row-level locking or lifecycle validation, `DeleteComparisonUseCase` delegated blindly, and `delete_comparison` lacked `ComparisonLifecycleLockError` -> `409 Conflict` mapping.
- **`M-01` & `L-01`:** `UploadComparisonFileUseCase.execute()` conflated pre-commit staging/swapping/commit with post-commit cleanup and `session.refresh()`, and wrote directly onto `file_path` inside `shutil.copyfile()` before setting `placed_new_file = True`.
- **`M-02`:** Calling `SELECT ... FOR UPDATE NOWAIT` inside `lock_and_load_active_comparison()` implicitly starts a SQLAlchemy transaction; raising before entering `try/except` skipped `session.rollback()` for direct callers reusing `AsyncSession`.
- **`M-03`:** Earlier verification ran under isolated in-memory SQLite + mocked `OperationalError` rather than two independent PostgreSQL backend PIDs.
- **`L-02`:** `UploadComparisonFileUseCase` omitted `compute_file_sha256()` calculation and assignment to `UploadedFileModel.checksum` on initial upload and replacement.

---

## 3. Exact Files and Functions Changed

### Modified in This Remediation Phase
- [comparison_lifecycle_policy.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/comparison_lifecycle_policy.py)
  - Added `ComparisonLifecyclePolicy.assert_can_delete()` and `ComparisonLifecyclePolicy.assert_can_update()`, plus async helper `rollback_if_in_transaction(session)`.
- [comparison_repository_impl.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/infrastructure/repositories/comparison_repository_impl.py)
  - Hardened `soft_delete()` and `update()` with `comparison_execution_locks.acquire()`, `lock_and_load_active_comparison()`, `ComparisonLifecyclePolicy.assert_can_delete()` / `.assert_can_update()`, and `rollback_if_in_transaction()` on every not-found, locked, or exception path.
- [delete_comparison.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion Prefacturas Teleco/backend/src/application/use_cases/comparisons/delete_comparison.py)
  - Enforced `ComparisonLifecyclePolicy.assert_can_delete()` + `comparison_execution_locks` at the application boundary (atomic delegation for `ComparisonRepositoryImpl`; explicit pre-check guard for custom repositories).
- [comparisons.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/presentation/api/v1/endpoints/comparisons.py)
  - Added `except ComparisonLifecycleLockError as e: _raise_lifecycle_conflict(e)` in `delete_comparison()` (`DELETE /api/v1/comparisons/{comparison_id}`).
- [calculate_comparison.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/calculate_comparison.py)
  - Added `await rollback_if_in_transaction(self.session)` on not-found, lifecycle-locked, and missing-files rejections in `_execute_locked()`.
- [create_inventory_snapshot.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/create_inventory_snapshot.py)
  - Added `await rollback_if_in_transaction(self.session)` on not-found and lifecycle-locked rejections in `execute()`.
- [upload_comparison_file.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/upload_comparison_file.py)
  - Re-architected `execute()` into explicit Pre-Commit (`compute_file_sha256` on same-filesystem `temp_dest_path`, atomic `os.replace` backup/swap, `checksum` & `uploaded_at` update, `rollback_if_in_transaction` + atomic restore on pre-commit failure) and Post-Commit phases (`committed = True`, non-fatal cleanup, `session.refresh(db_file)` failure never rolls back or removes committed file).

### Tests Added / Updated
- [test_comparison_lifecycle_policy.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/unit/domain/test_comparison_lifecycle_policy.py) *(new — 18 unit tests)*
- [test_historical_lifecycle_full_protection.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_historical_lifecycle_full_protection.py) *(extended with 8 new tests covering `H-01`, `M-01`, `M-02`, `L-01`, `L-02`)*
- [test_postgres_concurrency_m03.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_postgres_concurrency_m03.py) *(new — Gate 3 live two-connection PostgreSQL concurrency test on disposable `teleco_concurrency_test`)*
- [test_historical_immutability_governance.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_historical_immutability_governance.py) *(updated 3 test helpers to capture scalar `comp_id` before rollback-triggering rejections)*

---

## 4. Implementation Details

1. **`H-01` Soft-Delete & Update Protection:** `DELETE /api/v1/comparisons/{id}`, `DeleteComparisonUseCase.execute()`, `ComparisonRepositoryImpl.soft_delete()`, and `ComparisonRepositoryImpl.update()` reject `COMPLETADA` (`409 HISTORICAL_COMPARISON_LOCKED`) and `PROCESANDO` / concurrent in-flight comparisons (`409 COMPARISON_PROCESSING_LOCKED`), preserving soft delete for `BORRADOR` and `ERROR`.
2. **`M-01` Pre-Commit vs. Post-Commit Boundary:** `committed = True` and `dto_snapshot` are captured immediately after `await self.session.commit()`. Any error during post-commit `cleanup` or `await self.session.refresh(db_file)` logs a warning and returns `dto_snapshot`, never calling `rollback()` and never deleting or restoring the committed file.
3. **`M-02` Clean Session Exit:** Every pre-execution exit across `CalculateComparisonUseCase`, `UploadComparisonFileUseCase`, `CreateInventorySnapshotUseCase`, and `ComparisonRepositoryImpl` runs `await rollback_if_in_transaction(self.session)` so row locks release immediately and direct callers can reuse the session safely without leaving open transactions.
4. **`L-01` Mid-Copy Safety & Same-Filesystem Atomic Swap:** Staging bytes copy into `.teleco_tmp_*.xlsx` in `dest_dir` first; only after copy + SHA-256 succeed is an existing file copied to `.teleco_bak_*.xlsx` and swapped via atomic `os.replace()`. A mid-copy exception leaves `file_path` completely untouched and deletes only `.teleco_tmp_*.xlsx`.
5. **`L-02` Authoritative SHA-256 Checksum Consistency:** `compute_file_sha256()` computes the digest of the actual written file bytes prior to DB persistence and writes it into `UploadedFileModel.checksum`; failed replacements revert DB & disk bytes together, and subsequent `CalculationSnapshot` generation records the updated checksum.

---

## 5. Before / After Behavior

| Scenario | Before Remediation | After Remediation |
|---|---|---|
| `DELETE /comparisons/{id}` on `COMPLETADA` / `PROCESANDO` | Succeeded (`204 No Content`), hiding historical/processing records | **Rejected (`409 HISTORICAL_COMPARISON_LOCKED` / `COMPARISON_PROCESSING_LOCKED`)**, 0 DB mutations/logs; `BORRADOR`/`ERROR` still `204` |
| Direct `ComparisonRepositoryImpl.soft_delete()` / `.update()` on locked state | Bypassed lifecycle policy completely | **Rejected (`HistoricalComparisonLockedError` / `ComparisonProcessingLockedError`)** under row & execution lock |
| Concurrent `DELETE` during active `/calculate` or `/files` | Allowed soft-deleting active comparison mid-flight | **Blocked (`409 COMPARISON_PROCESSING_LOCKED`)** |
| `session.refresh(db_file)` failure after `commit()` on upload | Caught by `except:` block that reverted/deleted committed disk file | **Logged warning only**; committed disk file, new checksum, and DB metadata remain intact |
| Rejected `/calculate`, `/files`, `/snapshots`, `soft_delete` in Python session | Left implicit transaction open on direct `AsyncSession` callers | **Explicit `rollback_if_in_transaction()`** (`not session.in_transaction()`), lock released immediately |
| `shutil.copyfile()` mid-write failure on same-filename replacement | Could corrupt target bytes & leak `teleco_bak_*` because `placed_new_file` stayed `False` | Writes to temp file first + `os.replace()`; original file untouched byte-for-byte, zero orphan files |
| `UploadedFileModel.checksum` on replacement upload | Retained stale previous checksum | Updated deterministically from actual newly stored file SHA-256 & propagated into `_snapshot` |

---

## 6. Regression Tests and Exact Results (Gates 1, 2, 4, 5)

- **Gate 1 — Targeted Unit Tests (`test_comparison_lifecycle_policy.py`):** **`18 passed, 0 failed in 0.09s`**.
- **Gate 2 — Targeted Integration Tests (`test_historical_lifecycle_full_protection.py`, `test_historical_immutability_governance.py`, `test_comparison_determinism.py`, `test_comparison_repository.py`):** **`35 passed, 1 pre-existing skipped, 0 failed in 55.95s`**.
- **Gate 4 — Full Backend Pytest Suite (`pytest tests -v --tb=short -p no:cacheprovider`):** **`216 passed, 3 pre-existing skipped, 0 failed in 123.89s`**.
  - Pre-existing environment skips (3, unchanged from prior baselines):
    1. `tests/integration/test_calculation_engine_real_data.py::test_real_data_claro_fijo_diciembre_2024_enero_2025`
    2. `tests/integration/test_comparison_determinism.py::test_primary_validation_boundary_on_fail`
    3. `tests/integration/test_systemic_calculation_corrections.py::test_cw_dec2024_jan2025_real_data_all_eight_services`
- **Gate 5 — Frontend Integrity:** Zero additional frontend modifications beyond `PHASE_HISTORICAL_LIFECYCLE_FULL_PROTECTION`; `npx tsc --noEmit` exited with code **`0`** (`0` TypeScript errors).

---

## 7. Real PostgreSQL Two-Connection Concurrency Evidence (`M-03`, Gate 3)

Executed [test_postgres_concurrency_m03.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_postgres_concurrency_m03.py) against explicitly isolated disposable database **`teleco_concurrency_test`** on `localhost:5433` (runtime guard `assert_disposable_db()` verified `current_database() == 'teleco_concurrency_test'` and `!= 'teleco_db'`):

- **PostgreSQL Server:** `PostgreSQL 18.1 on x86_64-windows, compiled by msvc-19.44.35221, 64-bit` (listening on `localhost:5433`)
- **Driver:** `asyncpg 0.31.0` via `SQLAlchemy 2.x` two independent async engines (`engine_a` / `engine_b`)
- **Observed Backend PIDs:** Connection A `pid = 26296` vs. Connection B `pid = 17688` (`pid_a != pid_b`)
- **Verified Runtime Sequence (`1 passed in 2.54s`):**
  1. Connection A acquired exclusive `SELECT ... FOR UPDATE NOWAIT` on `comparisons`.
  2. Raw Connection B `SELECT ... FOR UPDATE NOWAIT` raised `DBAPIError` wrapping `asyncpg.exceptions.LockNotAvailableError` with `SQLSTATE == '55P03'` (Spanish localized server message: `no se pudo bloquear un “lock” en la fila de la relación «comparisons»`).
  3. `lock_and_load_active_comparison(session_b, ...)` caught `DBAPIError`, matched `55P03`, rolled back Connection B cleanly (`not session_b.in_transaction()`), and raised `ComparisonProcessingLockedError`.
  4. FastAPI `POST /api/v1/comparisons/{id}/calculate` and `DELETE /api/v1/comparisons/{id}` backed by Connection B returned **HTTP `409 Conflict`** (`error_code = "COMPARISON_PROCESSING_LOCKED"`) while Connection A held the row lock.
  5. Connection A committed and released the lock; Connection B subsequently acquired the lock cleanly.
  6. Rejection on `COMPLETADA` (`M-02`) rolled back Connection A (`not session_a.in_transaction()`) so Connection B immediately acquired `soft_delete` lock and rejected with `HistoricalComparisonLockedError` without `55P03`.
  7. Cleanup in `finally:` dropped `teleco_concurrency_test` completely (`DATABASES = ['postgres', 'teleco_db']`).

*(Earlier isolated SQLite mocked `55P03` unit/integration tests remain complementary coverage for non-PostgreSQL CI runs.)*

---

## 8. File-System & Non-Mutating Historical Audit Evidence (Gate 6)

- **Filesystem & DB Consistency (`M-01`, `L-01`, `L-02`):** Verified via `test_m01_post_commit_refresh_failure_preserves_committed_file_and_metadata`, `test_upload_db_commit_failure_rolls_back_metadata_and_restores_disk_file`, `test_l01_mid_copy_failure_restores_original_bytes_without_orphans`, and `test_l02_checksum_updated_on_replacement_preserved_on_failure_and_used_in_snapshot`.
- **Gate 6 — Non-Mutating 34-Comparison Historical Audit (`scratch/run_34_comp_regression.py`):**
  - `total_evaluated = 34`, `changed_count = 3`:
    - `31 / 34` active comparisons matched stored state to `$0.00 COP` (identical status & category counts).
    - `3 / 34` documented legacy pre-Phase-4 CW comparisons (`0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330`, `546b3437-bcd1-4090-b88c-1573a70c5ac7`, `b6a24cd4-d268-49f3-a135-dd7a4649edaf`) exhibited only the known `$0.01 COP` rounding difference matching Phase 8B `Revalidation #1`.

---

## 9. Protected Business-Rule SHA-256 Results (Gate 7)

| Protected File | Gate 0 Baseline SHA-256 | Gate 7 Final SHA-256 | Status |
|---|---|---|---|
| `backend/src/domain/services/rule_engine.py` | `FD1C3ABCC0226C34B98D2A18E3BC5F67FB912DEA4A2E37045A19BD5235878A2C` | `FD1C3ABCC0226C34B98D2A18E3BC5F67FB912DEA4A2E37045A19BD5235878A2C` | **EXACT MATCH** |
| `backend/src/domain/services/commercial_calendar.py` | `9081DC3041B1C6698DFEC78B61E6A67EDC49DB108DE62BD8445C7E7A3087F5BB` | `9081DC3041B1C6698DFEC78B61E6A67EDC49DB108DE62BD8445C7E7A3087F5BB` | **EXACT MATCH** |
| `backend/src/infrastructure/config/settings.py` | `FABC9367DFF857F780DFB007650A30419397C4833FC9D7F7A3700A7F3FF8D373` | `FABC9367DFF857F780DFB007650A30419397C4833FC9D7F7A3700A7F3FF8D373` | **EXACT MATCH** |
| `backend/src/domain/services/novedades_classifier.py` | `F6C95250D8663830A774A229261F991EF44CC0085A99FB381FDA2351E553ED8E` | `F6C95250D8663830A774A229261F991EF44CC0085A99FB381FDA2351E553ED8E` | **EXACT MATCH** |

`R-001`–`R-004` (`$1.00 COP`), `KB-R-001`–`KB-R-012`, `KB-C-001`–`KB-C-011`, canonical identity rules, and new-service recognition semantics remain completely untouched.

---

## 10. Operational Database (`teleco_db`) Before / After Fingerprints (Gate 7)

| Metric | Gate 0 Baseline | Gate 7 Final | Status |
|---|---|---|---|
| **Server / DB Identity** | `localhost:5433/teleco_db` | `localhost:5433/teleco_db` (`DATABASES = ['postgres', 'teleco_db']`) | **UNCHANGED** |
| `comparisons_total` | `52` | `52` | **UNCHANGED** |
| `comparisons_active` | `34` | `34` | **UNCHANGED** |
| `comparisons_sha256` | `7397d20ddba97dad7b9f6b8b556c6ced3918842e72917a839a01eee8e6d26d94` | `7397d20ddba97dad7b9f6b8b556c6ced3918842e72917a839a01eee8e6d26d94` | **EXACT MATCH** |
| `revalidations_total` | `49` | `49` | **UNCHANGED** |
| `revalidations_sha256` | `22e46be3c0f68ea41df1d07837454b0fc885a1f32e545d42ef88c6f385fe7e31` | `22e46be3c0f68ea41df1d07837454b0fc885a1f32e545d42ef88c6f385fe7e31` | **EXACT MATCH** |

*(Environment observation: `localhost:5433` is served locally by PostgreSQL 18.1 PID `20360` holding the exact operational `teleco_db` baseline; `docker ps` reported no Linux-engine pipe, and port `5432` was never touched.)*

---

## 11. Full Git Change Inventory

- **Branch & `HEAD`:** `main` @ `b3d0b485623bd953865cec1b0ceb11638531998c` (`0` commits, `0` pushes).
- **Modified Tracked Files (`M` — 18 total across approved local phases):**
  - *Current remediation phase (`H-01`, `M-01`, `M-02`, `L-01`, `L-02`):* `delete_comparison.py`, `comparison_repository_impl.py`, `upload_comparison_file.py`, `calculate_comparison.py`, `create_inventory_snapshot.py`, `comparisons.py`.
  - *Prior approved local phases:* `revalidation_exceptions.py`, `__init__.py`, `calculation_engine.py`, `calculation_snapshot.py`, `reconciliation_knowledge.py`, `test_comparison_determinism.py`, `test_calculation_snapshot.py`, `test_reconciliation_knowledge.py`, `frontend/src/app/comparisons/[id]/page.tsx`, `ComparisonDetailFiles.tsx`, `ComparisonDetailHeader.tsx`, `frontend/src/lib/api/client.ts`.
- **Untracked Files (`??` — 17 total):**
  - *New in this remediation phase:* `backend/tests/unit/domain/test_comparison_lifecycle_policy.py`, `backend/tests/integration/test_postgres_concurrency_m03.py`, `PHASE_HISTORICAL_LIFECYCLE_FINDINGS_REMEDIATION_ACCEPTANCE.md`.
  - *Preserved from prior local phases:* `comparison_lifecycle_policy.py` *(updated with `assert_can_delete`/`assert_can_update`/`rollback_if_in_transaction`)*, `infrastructure_identity.py`, `test_historical_lifecycle_full_protection.py` *(extended)*, `test_historical_immutability_governance.py` *(scalar ID fix)*, `test_new_service_recognition.py`, `test_infrastructure_identity.py`, plus all 8 prior `.md` reports.

---

## 12. Remaining Risks and Limitations

1. **Direct Caller `AsyncSession` Object Expiration on Rollback:** By standard SQLAlchemy design, `await rollback_if_in_transaction(self.session)` expires ORM attributes loaded in that same session (`expire_on_commit` does not apply to `rollback()`). FastAPI HTTP endpoints are unaffected (per-request sessions); direct Python callers reusing a session after catching a rejection should hold primitive UUIDs (`comp_id`) rather than dereferencing expired ORM attributes without an async reload.
2. **Hard Process Crash Window Between `os.replace()` and `commit()`:** An abrupt `SIGKILL`/power loss during the sub-millisecond window between `os.replace(temp_dest_path, file_path)` and `await self.session.commit()` on an eligible `BORRADOR`/`ERROR` upload preserves the previous bytes in `.teleco_bak_*.xlsx` for manual recovery while PostgreSQL rolls back metadata.
3. **PostgreSQL Port `5433` Service Hosting Note:** In this session, `localhost:5433` responded on native PostgreSQL 18.1 rather than the Docker Linux-engine container; operational `teleco_db` identity and SHA-256 baseline matched Gate 0 byte-for-byte.

---

## 13. Final Recommendation

**`ACCEPT`** — All six audit findings (`H-01`, `M-01`, `M-02`, `M-03`, `L-01`, `L-02`) are remediated and verified across Gates `1` through `7`, including live two-connection PostgreSQL `SQLSTATE 55P03` concurrency testing on disposable `teleco_concurrency_test`, **`216 passed, 3 pre-existing skipped, 0 failed`** in the full backend suite, **`0`** frontend TypeScript errors, clean **`34/34`** non-mutating historical regression audit, and exact Gate 0-to-Gate 7 SHA-256 parity on protected rules and operational `teleco_db`. **Stopped at Product Owner review gate with zero commits, zero pushes, and zero historical revalidations executed.**
