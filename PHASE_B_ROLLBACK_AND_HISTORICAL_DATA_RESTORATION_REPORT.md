# PHASE B ROLLBACK — HISTORICAL DATABASE & FILES RESTORATION REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch / Verified HEAD:** `main` @ `da26186daad2db7c74cd04362fdf3901357e4229`  
**Execution Date:** 2026-12-08 / 2026-12-09 (UTC-5 local)  
**Scope & Preservation Compliance:** Zero application source edits (`0` files modified in `backend/` or `frontend/`), zero schema/Alembic modifications, Phase E3 **not** executed, `teleco_db` kept in original `WIN1252`, `teleco_db_utf8_staging` preserved intact, all backups and quarantine retained, zero `git commit/push/merge/reset/rebase/stash`.

---

## 1. Executive Summary

The controlled rollback of **Phase B — Historical Comparison Data Reset** has been executed using the verified pre-reset backup (`teleco_db_pre_reset_20261208.dump`, `uploaded_files_pre_reset_20261208.zip`), quarantine verification manifest (`QUARANTINE_SHA256SUMS.txt`), and Git-tracked reference documents (`Doc reales para referencia/`).

- **Historical Data & Files:** **100% Restored and Verified** (`53` comparisons, `50` revalidations, `143` uploaded-file metadata rows, `1,005` audit logs, `1` inventory snapshot with `2` items, `146/146` physical files in `backend/uploaded_files/` matching SHA-256, `12/12` reference documents restored).
- **Regression Suites:** Backend `252 passed, 3 skipped, 0 failed` (`FIBRA OPTICA` historical baseline `d710088d-b694-45ca-997e-f04a257662bb` and all real-data tests `PASSED`); Frontend `npx tsc --noEmit` exit `0`, `vitest run` `4/4 files / 15/15 tests PASSED`.
- **Important Operational Finding (Acceptance Criterion #6):** While historical comparisons, attachments, catalog data, CORS, and read APIs work cleanly, **`POST /api/v1/comparisons` currently returns `HTTP 500`** against restored `teleco_db` (`WIN1252`) because `CreateComparisonUseCase` ([create_comparison.py:66](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/create_comparison.py#L66)) writes the Unicode arrow character `→` (`U+2192`, UTF-8 `0xe2 0x86 0x92`) into `comparison_logs.message`, which has no representation in PostgreSQL server encoding `WIN1252` (`UntranslatableCharacterError`). Per explicit Phase B rollback prohibitions (no backend code changes and no Phase E3 UTF-8 conversion), neither was altered; explicit Product Owner authorization is required to resolve this (Section 9 & 11).

---

## 2. Authoritative Recovery Source Inventory & SHA-256 Verification

| Artifact | Path | Verified Size (bytes) | Verified SHA-256 | Match vs `SHA256SUMS.txt` |
| :--- | :--- | ---: | :--- | :---: |
| Phase B Pre-Reset DB Dump | `C:\Users\juanc\teleco_backups\reset_20261208\teleco_db_pre_reset_20261208.dump` | `720,653` | `69485a16260fd8247527d8ada9f9a2a59d607c21db6cb0fd4e6780bb7317bdf5` | Exact |
| Phase B Pre-Reset Files ZIP | `C:\Users\juanc\teleco_backups\reset_20261208\uploaded_files_pre_reset_20261208.zip` | `43,586,438` | `209c1efe45b21be605471dd0c7e6801b7056a381192c112dfc801d676c55f105` | Exact |
| Phase B Quarantine Directory | `C:\Users\juanc\teleco_backups\quarantine_20261208\` | `147` files (`146` Excel + `QUARANTINE_SHA256SUMS.txt`) | Manifest present (`23,231` bytes) | Intact & Retained |
| Git Reference Documents | `Doc reales para referencia/` | `12` tracked files (`HEAD = da26186`) | Tracked by Git tree `HEAD` | Exact |

`pg_restore.exe --list` on `teleco_db_pre_reset_20261208.dump` exited `0` (PostgreSQL `18.1`, `CUSTOM` gzip dump created `2026-12-08 16:32:16`, `90` TOC entries).

---

## 3. Mandatory Pre-Restoration Safety Backups

Before mutating any database or restoring files, a dedicated timestamped backup directory was created:
- **Directory:** `C:\Users\juanc\teleco_backups\rollback_pre_restore_20261208_195714\`

| Backup File | Source DB | Size (bytes) | SHA-256 | `pg_restore --list` |
| :--- | :--- | ---: | :--- | :---: |
| `teleco_db_post_phase_b.dump` | `teleco_db` (`WIN1252`) | `36,958` | `4330388359f1b3c17c7d4f0afa2ffd611f4082c61b9838cb0af032d1cd79df76` | Exit `0` (`101` TOC lines) |
| `teleco_db_utf8_staging_snapshot.dump` | `teleco_db_utf8_staging` (`UTF8`) | `37,108` | `c5c87922288423698ddbbe98c52499aa9d63bfcfc13e57dfce575451e32e9452` | Exit `0` (`101` TOC lines) |

Metadata manifests saved in `SHA256SUMS.txt` and `PRE_RESTORE_MANIFEST.txt` (capturing Git `HEAD = da26186daad2db7c74cd04362fdf3901357e4229`, `114` deleted tracked files in working tree prior to restoration, DB encodings, and all 17 table row counts).

---

## 4. Isolated Database Restoration & Three-Way Comparison

1. Provisioned disposable verification DB `teleco_db_rollback_verify` matching the original operational configuration (`ENCODING = 'WIN1252'`, `LC_COLLATE = 'Spanish_Colombia.1252'`, `LC_CTYPE = 'Spanish_Colombia.1252'`, `TEMPLATE template0`).
2. Restored `teleco_db_pre_reset_20261208.dump` into `teleco_db_rollback_verify` (`pg_restore.exe --no-owner --no-privileges --exit-on-error`), followed by a dry-run atomic replacement test (`--clean --if-exists --no-owner --no-privileges --single-transaction --exit-on-error`, exit `0`).
3. Validated constraints (`unvalidated_constraints = 0`), referential orphans (`0` across `uploaded_files`, `comparison_revalidations`, `comparison_logs`), and three-way table parity proving **zero** post-reset operational rows existed that would be lost.

### Three-Way Table Counts (Before / Recovered Operational / UTF8 Staging)

| Table | (A) Post-Phase-B `teleco_db` (Pre-Rollback) | (B) Restored Operational `teleco_db` (Verified) | (C) `teleco_db_utf8_staging` (Untouched) |
| :--- | ---: | ---: | ---: |
| `alembic_version` | `1` (`c94e82f10b3a`) | `1` (`c94e82f10b3a`) | `1` (`c94e82f10b3a`) |
| `comparisons` | `0` | **`53`** | `0` |
| `comparison_revalidations` | `0` | **`50`** | `0` |
| `uploaded_files` | `0` | **`143`** | `0` |
| `comparison_logs` | `0` | **`1,005`** | `0` |
| `inventory_snapshots` | `0` | **`1`** | `0` |
| `inventory_snapshot_items` | `0` | **`2`** | `0` |
| `annual_tariff_configs` | `6` | `6` (identical IDs & rates) | `6` |
| `infrastructures` | `8` | `8` | `8` |
| `assets` | `2` | `2` | `2` |
| `sites` | `3` | `3` | `3` |
| `cost_centers` | `3` | `3` | `3` |
| `telecom_lines` | `2` | `2` | `2` |
| `master_catalogs` | `10` | `10` | `10` |
| `import_sessions` | `0` | `0` | `0` |
| `import_jobs` | `0` | `0` | `0` |
| `import_errors` | `0` | `0` | `0` |

### Restored Historical Comparison & Revalidation Breakdown (`teleco_db`)
- **`comparisons` (`53` rows total):**
  - `COMPLETADA`, `is_deleted = false`: **`34`** (`16` with `_snapshot`)
  - `COMPLETADA`, `is_deleted = true`: **`12`** (`1` with `_snapshot`)
  - `BORRADOR`, `is_deleted = true`: **`7`**
- **`comparison_revalidations` (`50` rows total):** `46` distinct comparisons, `revalidation_number` `1..2`, statuses `PASS,FAIL`.
- **`inventory_snapshots` (`1` row):** `60976850-ee20-44aa-a682-a562e8f1f7ed` (`Snapshot Inmutable de Prueba`), `2` snapshot items.
- **Protected `FIBRA OPTICA` Comparison (`d710088d-b694-45ca-997e-f04a257662bb`):** `status = COMPLETADA`, `is_deleted = f`, `FIBRA OPTICA.status = PASS`, `resultado_final = 233036.01`.

After validation, `teleco_db_rollback_verify` was dropped cleanly (`DROP DATABASE IF EXISTS teleco_db_rollback_verify WITH (FORCE)`).

---

## 5. Historical File Recovery & Referential Integrity

1. **`backend/uploaded_files/`:** Extracted directly from `uploaded_files_pre_reset_20261208.zip`.
   - Physical files restored: **`146`** files preserving original UUID subfolders and filenames.
   - Parity vs `C:\Users\juanc\teleco_backups\quarantine_20261208\QUARANTINE_SHA256SUMS.txt`: **`146/146` SHA-256 exact match**, `0` missing, `0` extra, `0` hash mismatches, `0` unreadable `.xlsx` archives.
   - Database-to-Disk referential check (`uploaded_files` = `143` rows): **`143/143` resolved to physical files**, `0` missing, `0` `file_size` mismatches, `1/1` stored DB `checksum` match (`0` mismatches). *(Note: `3` legacy DB rows for `c75d8197-9532-4473-a2f0-5cabf66ccfa4` store `backend\uploaded_files\...` as their `file_path` prefix rather than `uploaded_files\...`; all `3` physical files exist in `backend\uploaded_files\c75d8197-9532-4473-a2f0-5cabf66ccfa4\`.)*
   - *Note on `146` disk files vs `143` DB rows:* Exact match with pre-Phase-B disk state (`146` files in archive/quarantine and `143` active metadata rows in DB).
2. **`Doc reales para referencia/`:** Restored `12/12` Git-tracked files via `git checkout HEAD -- "Doc reales para referencia"` (`0` empty files, `0` unreadable `.xlsx`/`.docx` archives, `0` Git diff vs `HEAD`).
3. **Quarantine & Backup Retention:** `C:\Users\juanc\teleco_backups\quarantine_20261208\` (`147` files) and `C:\Users\juanc\teleco_backups\reset_20261208\` (`3` files) remain intact and untouched.

---

## 6. Controlled Operational Restoration of `teleco_db`

Executed single-transaction atomic replacement against operational `teleco_db` (after terminating only the 2 pooled connections to `teleco_db`, without touching `teleco_db_utf8_staging`):
```powershell
pg_restore.exe -h localhost -p 5433 -U postgres -d teleco_db --clean --if-exists --no-owner --no-privileges --single-transaction --exit-on-error "C:\Users\juanc\teleco_backups\reset_20261208\teleco_db_pre_reset_20261208.dump"
```
**Post-Restore Integrity Checks on `teleco_db`:**
- Database encodings intact (`pg_database` non-template list):
  - `postgres` — `WIN1252` (`locprovider=c`, `Spanish_Colombia.1252`)
  - `teleco_db` — **`WIN1252`** (`locprovider=c`, `Spanish_Colombia.1252`, `12 MB`)
  - `teleco_db_utf8_staging` — **`UTF8`** (`locprovider=b`, `Spanish_Colombia.1252`, `8942 kB`, untouched at `0` comparisons)
- Constraints & Orphans: `unvalidated = 0`, `orphan_files = 0`, `orphan_revals = 0`, `orphan_logs = 0`.
- Alembic revision: `c94e82f10b3a`.

---

## 7. Functional Validation After Restoration

| Check | Endpoint / Operation | Observed Result | Status |
| :--- | :--- | :--- | :---: |
| Backend Health | `GET http://127.0.0.1:8000/health` | `200 OK`: `{"status":"healthy","database":"connected","version":"1.0.0","environment":"development"}` | **PASS** |
| CORS Preflight | `OPTIONS .../dashboard-summary` (`Origin: http://localhost:3000`) | `200 OK`, `Access-Control-Allow-Origin: http://localhost:3000` | **PASS** |
| Historical Dashboard Summary | `GET http://127.0.0.1:8000/api/v1/comparisons/dashboard-summary` | `200 OK`: `total_count=34`, `COMPLETADA=34`, `recent=4`, `last_completed=2ee409d2-6f3b-489c-8d9c-a492c3cf9592` | **PASS** |
| Historical Detail Access | `GET .../comparisons/d710088d-b694-45ca-997e-f04a257662bb` | `200 OK`: `status=COMPLETADA`, `files=3`, `FIBRA OPTICA.status=PASS`, `resultado_final=233036.01` | **PASS** |
| Historical Excel Attachment | `GET .../d710088d-.../files/PREFACTURA_CURR` | `200 OK`: `93,915` bytes, XLSX `PK` header, filename `Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx` | **PASS** |
| Tariff Configs | `GET http://127.0.0.1:8000/api/v1/annual-tariff-configs` | `200 OK`: `6` configured annual tariff rows intact | **PASS** |
| New Comparison Creation (`UFINET` `2026-03`→`2026-04`) | `POST http://127.0.0.1:8000/api/v1/comparisons` | **`HTTP 500`** (`INTERNAL_SERVER_ERROR`); `teleco_db` remained cleanly rolled back at `53|1005|143|50` | **FAIL (WIN1252 Blocker)** |
| Spanish Text in `WIN1252` vs Arrow `→` (`U+2192`) | Direct `asyncpg` parameter test against `teleco_db` | `"España Validación"` succeeded (`SPANISH_WIN1252_READBACK=España Validación`); `"2026-03-01 → 2026-04-01"` failed with `UntranslatableCharacterError` (`0xe2 0x86 0x92` not in `WIN1252`) | **Root Cause Confirmed** |

*(Note: Frontend runtime process on port `3000` remained active and live backend CORS headers for `http://localhost:3000` passed; full React UI click-through in Chrome against `http://localhost:3000` was not separately automated in this rollback pass, as frontend rendering and wizard behavior were already verified against an identical restored baseline in `PHASE_UAT_MANUAL_ACCEPTANCE_REPORT.md` and `UAT_OBS_01_02_FRONTEND_REMEDIATION_REPORT.md`.)*

---

## 8. Regression Test Results (Backend & Frontend)

### Backend (`backend\.venv\Scripts\python.exe -m pytest -v`)
- **Result:** **`252 passed, 3 skipped, 0 failed`** (`exit code 0`, `125.46s`).
- **Protected Historical & `FIBRA OPTICA` Coverage:**
  - `test_fibra_optica_d710088d_protection_intact`: **`PASSED`**
  - `test_target_comparison_claro_fijo_fibra_optica_exact_regression`: **`PASSED`**
  - `test_all_17_day30_feb28_records_restored_across_6_comparisons[...FIBRA OPTICA...]`: **`PASSED`**
  - Previously failing 24 historical-data-dependent tests: **`24/24 RESOLVED / PASSED`** once `backend/uploaded_files/` (`146` files) and `Doc reales para referencia/` (`12` files) were restored.
- **Exact Classification of Remaining `3` Skips (0 Failures):**
  1. `test_calculation_engine_real_data.py::test_real_data_claro_fijo_diciembre_2024_enero_2025` — **Pre-existing Missing Test Fixture**: `"Archivos reales de Claro Fijo Dic 2024 -> Ene 2025 no disponibles en el entorno de pruebas."`
  2. `test_comparison_determinism.py::test_primary_validation_boundary_on_fail` — **Pre-existing Missing Test Fixture**: `"Archivos de C&W Dic 2024 -> Ene 2025 no disponibles."`
  3. `test_systemic_calculation_corrections.py::test_cw_dec2024_jan2025_real_data_all_eight_services` — **Pre-existing Missing Test Fixture**: `"Archivos reales de C&W Dic 2024 -> Ene 2025 no disponibles."`

### Frontend (`npx tsc --noEmit` & `npm test`)
- `npx tsc --noEmit`: **exit `0`** (`0` TypeScript errors).
- `npm test` (`vitest run`): **`4 passed (4)` test files, `15 passed (15)` tests**, `0` failures (`periodGovernance.test.ts` 5, `ComparisonDetailFiles.test.tsx` 2, `movementClassification.test.tsx` 3, `ComparisonWizard.test.tsx` 5).

---

## 9. Unresolved Issue & Authorized Next Options

While historical comparisons and files are 100% restored, **creating a new comparison against operational `teleco_db` (`WIN1252`) remains blocked (`HTTP 500`)** because [create_comparison.py:66](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/create_comparison.py#L66) writes Unicode `→` (`U+2192`) into `comparison_logs.message`, which PostgreSQL rejects in `WIN1252` (`UntranslatableCharacterError`). Note that historical `comparison_logs` only stored `COMPARISON_CREATED` rows before Phase A (legacy rows or UTF-8 staging runs).

**Two Product Owner Authorization Paths to Unblock Creation Safely:**
1. **Option 1 (Recommended — Controlled Phase E3 Cutover):** Separately authorize Phase E3 cutover of `teleco_db` from `WIN1252` to `UTF8` (using the pre-restored `teleco_db_utf8_staging` target / `BUILTIN_LOCALE = 'C.UTF-8'` procedure already audited in `FINAL_OPERATIONAL_SAFETY_GATE_REPORT.md` after restoring data into it), which permanently enables full Unicode/UTF-8 (`→`, `—`, emojis, etc.) across all logs and JSON payloads.
2. **Option 2 (Minimal ASCII Compatibility Patch):** Separately authorize replacing non-WIN1252 Unicode characters (`→` `U+2192` → `->`) in backend `comparison_logs` messages if `teleco_db` must remain on `WIN1252`. *(Note: ordinary Spanish characters like `á`, `é`, `í`, `ó`, `ú`, `ñ` already work in `WIN1252`.)*

*(Related pre-existing minor observation: `3` historical rows for `c75d8197-...` store `backend\uploaded_files\...` prefix in `uploaded_files.file_path`, whereas download endpoints look relative to `uploaded_files\...`; preserved untouched per rollback rules.)*

---

## 10. Final Git Working-Tree & Database State

- **Git Branch & HEAD:** `main` @ `da26186daad2db7c74cd04362fdf3901357e4229`
- **Tracked Modified / Deleted Files:** **`0`** (`git diff --stat` empty; all `12` tracked `Doc reales para referencia/` files restored)
- **Untracked Files in Working Tree:** Only this report (`PHASE_B_ROLLBACK_AND_HISTORICAL_DATA_RESTORATION_REPORT.md`); `backend/uploaded_files/` is gitignored and holds `146` restored files.
- **Exact Databases on PostgreSQL `localhost:5433`:**
  - `postgres` (`WIN1252`, `Spanish_Colombia.1252`)
  - `teleco_db` (`WIN1252`, `Spanish_Colombia.1252`, restored `53` comparisons / `50` revalidations / `143` files / `1,005` logs)
  - `teleco_db_utf8_staging` (`UTF8`, `Spanish_Colombia.1252`, `0` comparisons / untouched)

---

## 11. Final Acceptance Criteria Assessment

| # | Criterion | Status | Evidence |
| :---: | :--- | :---: | :--- |
| **1** | Original historical database records restored & verified | **MET** | `53` comparisons, `50` revalidations, `143` uploaded files, `1,005` logs, `1` snapshot, `6` tariff configs restored in `teleco_db` (`WIN1252`). |
| **2** | Original Excel files restored with matching SHA-256 hashes | **MET** | `146/146` in `backend/uploaded_files/` match `QUARANTINE_SHA256SUMS.txt`; `12/12` in `Doc reales para referencia/` restored from Git `HEAD`. |
| **3** | Historical comparison-to-file associations intact | **MET** | `0` DB orphans; `143/143` `uploaded_files` rows resolve on disk (`0` size/hash mismatches); live attachment download returned `HTTP 200` (`93,915` bytes `PK`). |
| **4** | Existing business rules & application code unchanged | **MET** | `0` edits to calculation engine, rules `R-001`–`R-004`, `DECIMAL_TOLERANCE_COP = 1.00`, backend or frontend source. |
| **5** | Phase E1 and E2 implementations remain intact | **MET** | `teleco_db_utf8_staging` preserved untouched (`UTF8`); Phase E2 CORS & hardened backend code preserved (`OPTIONS` `200 OK` confirmed). |
| **6** | Operational application can create a new comparison | **NOT MET** *(Blocked by `WIN1252` + `U+2192`)* | `POST /api/v1/comparisons` returned `HTTP 500` due to `→` (`U+2192`) in `create_comparison.py:66` failing against `WIN1252` `teleco_db` (Section 9). Requires explicit authorization for Option 1 (UTF-8 cutover) or Option 2 (`->` ASCII log). |
| **7** | Historical comparisons are accessible | **MET** | `/dashboard-summary` (`34` active), `/comparisons/d710088d-...` (`FIBRA OPTICA PASS`), and Excel download all returned `HTTP 200`. |
| **8** | No original backups or quarantine artifacts deleted | **MET** | `C:\Users\juanc\teleco_backups\reset_20261208\`, `quarantine_20261208\` (`147` files), `e1_utf8_pre_staging_20261208\`, and new `rollback_pre_restore_20261208_195714\` all intact. |
| **9** | All remaining test failures documented with actual causes | **MET** | `0` test failures (`252 passed, 3 skipped` backend; `15 passed` frontend); all `3` pre-existing skips documented with exact pytest fixture reasons. |

**Overall Phase B Rollback Classification:** **HISTORICAL DATA & FILES RESTORED (`PASS`); NEW COMPARISON CREATION BLOCKED BY EXISTING `WIN1252` vs `U+2192` (`→`) INCOMPATIBILITY PENDING SEPARATE PRODUCT OWNER AUTHORIZATION (SECTION 9).**
