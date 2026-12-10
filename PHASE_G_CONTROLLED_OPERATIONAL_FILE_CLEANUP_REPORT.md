# PHASE G — CONTROLLED OPERATIONAL FILE CLEANUP REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch / Verified HEAD:** `main` @ `da26186daad2db7c74cd04362fdf3901357e4229`  
**Execution Date:** 2026-12-08 / 2026-12-09 (UTC-5 local)  
**Scope & Governance Compliance:** Data/file cleanup ONLY (`0` source edits, `0` schema/Alembic modifications, `teleco_db` remains `WIN1252`, `teleco_db_utf8_staging` untouched in `UTF8`, `R-001`–`R-004` & `DECIMAL_TOLERANCE_COP = 1.00` unchanged, `0` Git commits/pushes).

---

## 1. Initial Git SHA & Final Git State

- **Initial & Final Branch / HEAD:** `main` @ `da26186daad2db7c74cd04362fdf3901357e4229`
- **Existing Uncommitted Phase F Changes Preserved Untouched:**
  - `M`: `backend/main.py`, `backend/src/application/use_cases/comparisons/calculate_comparison.py`, `backend/src/application/use_cases/comparisons/create_inventory_snapshot.py`, `backend/src/application/use_cases/comparisons/upload_comparison_file.py`, `backend/src/infrastructure/repositories/comparison_repository_impl.py`, `backend/src/presentation/api/v1/endpoints/comparisons.py`, `frontend/src/__tests__/ComparisonWizard.test.tsx`, `frontend/src/components/comparison/form/ComparisonForm.tsx`, `frontend/src/lib/api/client.ts`
  - `??`: `PHASE_B_ROLLBACK_AND_HISTORICAL_DATA_RESTORATION_REPORT.md`, `PHASE_F_WIN1252_AUDIT_CORS_AND_DUPLICATE_HANDLING_REPORT.md`, `backend/src/infrastructure/database/audit_encoding.py`, `backend/tests/integration/test_phase_f_win1252_audit_cors_409.py`, plus this report (`PHASE_G_CONTROLLED_OPERATIONAL_FILE_CLEANUP_REPORT.md`).
- **Additional Working-Tree Deletions (`D`) Resulting Directly from Authorized Cleanup:**
  Six formerly Git-tracked sample files belonging to confirmed orphan directory `067c7b41-...` and draft `BORRADOR` comparison `9b4081d5-...` appear as unstaged `D` (left uncommitted awaiting Product Owner commit authorization):
  - `D backend/uploaded_files/067c7b41-dc47-4c70-89ed-7454e5beb957/BACKUP_JD_backup.xlsx`
  - `D backend/uploaded_files/067c7b41-dc47-4c70-89ed-7454e5beb957/PREFACTURA_CURR_abril.xlsx`
  - `D backend/uploaded_files/067c7b41-dc47-4c70-89ed-7454e5beb957/PREFACTURA_PREV_marzo.xlsx`
  - `D backend/uploaded_files/9b4081d5-5cdd-4b06-92e8-a78edee740e8/BACKUP_JD_backup.xlsx`
  - `D backend/uploaded_files/9b4081d5-5cdd-4b06-92e8-a78edee740e8/PREFACTURA_CURR_abril.xlsx`
  - `D backend/uploaded_files/9b4081d5-5cdd-4b06-92e8-a78edee740e8/PREFACTURA_PREV_marzo.xlsx`

---

## 2. Initial Database & Filesystem Inventory (Pre-Cleanup)

| Layer | Before Cleanup | After Cleanup |
| :--- | ---: | ---: |
| Active Storage (`backend/uploaded_files/`) Physical Files | **`149`** | **`141`** |
| Active Storage Total Bytes | **`51,116,829`** | **`48,943,709`** |
| DB `uploaded_files` Rows | **`146`** | **`141`** |
| DB `comparisons` Total (`active COMPLETADA` / `soft-deleted COMPLETADA` / `soft-deleted BORRADOR`) | `55` (`35` / `12` / `8`) | `55` (`35` / `12` / `8`) *(note: live API test created & soft-deleted 1 `BORRADOR` afterwards during Phase D)* |
| DB `comparison_revalidations` Rows | **`51`** | **`51`** |
| DB `comparison_logs` Original Pre-Cleanup Rows | **`1,011`** | **`1,011`** *(preserved; live Phase D API test added 1 log entry on new test draft)* |
| Reference Docs (`Doc reales para referencia/`) | `12` | `12` (untouched) |

---

## 3. Complete File Classification Totals

| Classification | Files | Total Bytes | DB Rows Involved | Disposition |
| :--- | ---: | ---: | ---: | :--- |
| `PRESERVE_COMPLETED_HISTORY` | **`141`** | `48,943,709` | `141` (`105` active `COMPLETADA` + `36` soft-deleted `COMPLETADA`) | **Preserved 100%** |
| `DELETE_TEMPORARY` | `0` | `0` | `0` | N/A |
| `DELETE_CONFIRMED_ORPHAN` | **`3`** | `1,065,599` | `0` | **Quarantined & Deleted** |
| `DELETE_DRAFT_ATTACHMENT` | **`5`** | `1,107,521` | `5` | **Quarantined & Deleted** |
| `UNRESOLVED_REQUIRES_PRESERVATION` | `0` | `0` | `0` | N/A |
| **Total Pre-Cleanup Inventory** | **`149`** | **`51,116,829`** | **`146`** | **141 Preserved / 8 Deleted (`2,173,120` B)** |

---

## 4. Files & Bytes Preserved

- **`141` files** (`48,943,709` bytes) linked to `COMPLETADA` comparisons (`105` from active comparisons + `36` from soft-deleted `COMPLETADA` comparisons) were preserved byte-for-byte in `backend/uploaded_files/`.
- Re-computing SHA-256 across all `141` remaining physical files after cleanup produced **`141/141` exact matches** against `PRE_CLEANUP_FULL_INVENTORY.json` (`0` size mismatches, `0` hash mismatches).

---

## 5. Files & Bytes Deleted (Separated by Category)

### Category A — `DELETE_CONFIRMED_ORPHAN` (`3` files, `1,065,599` bytes, `0` DB rows)
Directory `067c7b41-dc47-4c70-89ed-7454e5beb957` had `0` references in `comparisons`, `uploaded_files`, `comparison_revalidations`, `comparison_logs`, `inventory_snapshots`, tests, or scripts:

| # | Relative Path (`backend/uploaded_files/...`) | Size (bytes) | SHA-256 |
| :---: | :--- | ---: | :--- |
| 1 | `067c7b41-dc47-4c70-89ed-7454e5beb957/BACKUP_JD_backup.xlsx` | `877,587` | `9ab7c045c1396e956e303382d1500d6e727fe0b3606026d1399558450ab5b04f` |
| 2 | `067c7b41-dc47-4c70-89ed-7454e5beb957/PREFACTURA_CURR_abril.xlsx` | `94,274` | `30ce421c3a74f808a4d96150438ee13936b86e03f65ed2437768f6e74655f8e6` |
| 3 | `067c7b41-dc47-4c70-89ed-7454e5beb957/PREFACTURA_PREV_marzo.xlsx` | `93,738` | `fba893573711a136b55c1e6eef43fc86197518488454deef9d675ad8855ae1ea` |

### Category B — `DELETE_DRAFT_ATTACHMENT` (`5` files, `1,107,521` bytes, `5` `uploaded_files` DB rows)
Exclusively associated with `BORRADOR` comparisons (`has_results = false`, `0` revalidations, `0` snapshots):

| # | Relative Path (`backend/uploaded_files/...`) | DB `uploaded_files.id` | Comparison ID (`status`) | Size (bytes) | SHA-256 |
| :---: | :--- | :--- | :--- | ---: | :--- |
| 4 | `1d308060-91a8-4f04-8657-07d187dfbe26/PREFACTURA_PREV_UFINET - C&W Uso de Infraestructura agosto 2026.xlsx` | `1a3835a3-8d45-4a38-9654-c8a03c5b6ed5` | `1d308060-91a8-4f04-8657-07d187dfbe26` (`BORRADOR`, `del=t`) | `31,390` | `c2fba8940d9fc72389b1ab17c0c8dd0c652c8c0c8ff99c9429b07f05b8d4ca5a` |
| 5 | `9b4081d5-5cdd-4b06-92e8-a78edee740e8/BACKUP_JD_backup.xlsx` | `4d82c341-243a-4682-ba0d-d9063bd4789c` | `9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`BORRADOR`, `del=t`) | `877,587` | `9ab7c045c1396e956e303382d1500d6e727fe0b3606026d1399558450ab5b04f` |
| 6 | `9b4081d5-5cdd-4b06-92e8-a78edee740e8/PREFACTURA_CURR_abril.xlsx` | `a313bdb4-3249-4099-863b-646b55d56d07` | `9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`BORRADOR`, `del=t`) | `94,274` | `30ce421c3a74f808a4d96150438ee13936b86e03f65ed2437768f6e74655f8e6` |
| 7 | `9b4081d5-5cdd-4b06-92e8-a78edee740e8/PREFACTURA_PREV_marzo.xlsx` | `701864f7-b83a-4682-bd9b-2e79e739b561` | `9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`BORRADOR`, `del=t`) | `93,738` | `fba893573711a136b55c1e6eef43fc86197518488454deef9d675ad8855ae1ea` |
| 8 | `c8062f8b-341f-4825-b158-6a38214138b1/PREFACTURA_PREV_plantila_pyp.xlsx` | `ddd09850-456b-4a81-8689-4cf5062f5a23` | `c8062f8b-341f-4825-b158-6a38214138b1` (`BORRADOR`, `del=t`) | `10,532` | `f68cbeebd7d536aa131a72101ba0a1ce7abf0af659f5766ce54dac0351915b95` |

All `4` now-empty UUID folders (`067c7b41-...`, `1d308060-...`, `9b4081d5-...`, `c8062f8b-...`) were pruned after staging & committing the DB cleanup.

---

## 6. External Backup Location, SHA-256 Verification & Restoration Test

- **External Backup Folder:** `C:\Users\juanc\teleco_backups\cleanup_backup_20261208_205621\`
- **Artifacts Preserved:**
  - `teleco_db_pre_cleanup.dump` (`733,616` bytes, SHA-256 `5ff78ffa41b5154cac678b6618f5a76df85da0b1f71d83195ef6e73b6b97a981`, `pg_restore --list` exit `0`, `101` TOC lines)
  - `deleted_files_backup.zip` (`1,948,405` bytes, SHA-256 `c234c602f46316263a992adbea34fb66ff7ddcdf19a17f01e252f87961a4d7c5`)
  - `files_backup/` (`8` uncompressed copies matching SHA-256 `8/8`)
  - `quarantine_staged/` (staging folder containing the moved `8` files)
  - `PRE_CLEANUP_FULL_INVENTORY.json` (SHA-256 `f93cdd2f38e8d41edad1f7bd90fff24e4e6da0f6fc8cd7c978162fa2610d71eb`)
  - `DELETION_MANIFEST.json` (SHA-256 `6acbd3b162d9c07c3dcf0ea5b6f7afe645597a5951fc8966629db7a5157199f4`)
  - `RESTORE_UPLOADED_FILES_ROWS.sql` (SHA-256 `7f58fc8632c00cffa129fd2c3e3e43ede1e2ee8a6420feb8e38cec1b47a6f59f`)
  - `SHA256SUMS.txt`
- **Verified Restoration Drill:** Extracted `deleted_files_backup.zip` to isolated `%TEMP%\teleco_cleanup_restore_drill` prior to any removal; confirmed **`8/8` files**, **`2,173,120` bytes**, and **`8/8` SHA-256 parity** against live sources (`BACKUP_AND_DRILL_VERIFIED: files=8 bytes=2173120`), then removed the temporary drill folder.

---

## 7. Database Records Deleted (Exact IDs & Relationships)

Only the `5` `uploaded_files` metadata rows belonging to `BORRADOR` comparisons were deleted inside an explicit `asyncpg` transaction (`0` `comparisons`, `0` `comparison_revalidations`, `0` `comparison_logs`, `0` `inventory_snapshots` deleted):

- `1a3835a3-8d45-4a38-9654-c8a03c5b6ed5` → `comparison_id = 1d308060-91a8-4f04-8657-07d187dfbe26` (`PREFACTURA_PREV`, `31,390` B)
- `4d82c341-243a-4682-ba0d-d9063bd4789c` → `comparison_id = 9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`BACKUP_JD`, `877,587` B)
- `a313bdb4-3249-4099-863b-646b55d56d07` → `comparison_id = 9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`PREFACTURA_CURR`, `94,274` B)
- `701864f7-b83a-4682-bd9b-2e79e739b561` → `comparison_id = 9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`PREFACTURA_PREV`, `93,738` B)
- `ddd09850-456b-4a81-8689-4cf5062f5a23` → `comparison_id = c8062f8b-341f-4825-b158-6a38214138b1` (`PREFACTURA_PREV`, `10,532` B)

All `8` `BORRADOR` `comparisons` rows themselves were preserved (and existing `audit_logs` remain untouched).

---

## 8. Historical Comparison Preservation & Live Functional Evidence

- **`teleco_db` Encoding / Schema:** `WIN1252`, Alembic `c94e82f10b3a` (unchanged); `teleco_db_utf8_staging` intact (`UTF8`, `comps = 0`).
- **Protected `FIBRA OPTICA` (`d710088d-b694-45ca-997e-f04a257662bb`):** `status = COMPLETADA`, `is_deleted = False`, `FIBRA OPTICA.status = PASS`, `resultado_final = 233036.01`.
- **Live Operational API Verification (`http://127.0.0.1:8000`):**
  - `GET /health`: `healthy / connected`
  - `OPTIONS /api/v1/comparisons/dashboard-summary` (`Origin: http://localhost:3000`): `200`, `Access-Control-Allow-Origin: http://localhost:3000`
  - `GET /api/v1/comparisons/dashboard-summary`: `total_count=35`, `COMPLETADA=35`
  - `GET /api/v1/comparisons/d710088d-b694-45ca-997e-f04a257662bb` & `GET /api/v1/comparisons/c997064b-a987-408f-9f08-d71670a7ca73`: `COMPLETADA`, `3` files each
  - `GET /api/v1/comparisons/d710088d-b694-45ca-997e-f04a257662bb/files/PREFACTURA_CURR`: `200 OK`, `93,915` bytes (`PK` header)
  - Controlled Creation + 409 Check (`MOVISTAR_FIJO` `2026-10-01` → `2026-11-01`, `"Validación Post-Limpieza — España Ñandú"`): `POST` (`201`, ID `3ef87613-2d05-48cf-902d-cd8a5fe5eaea`) -> Duplicate `POST` (`409 DUPLICATE_ACTIVE_COMPARISON` + `Access-Control-Allow-Origin: http://localhost:3000`) -> API `DELETE` (`204` soft delete).

---

## 9. Referential Integrity & 1:1 Bijection Verification

Post-cleanup Python/PostgreSQL parity verification confirmed:
- `DB_INTEGRITY_OK`: `unvalidated = 0`, `orphan_uf = 0`, `non_completed_uf = 0` (`0` rows in `uploaded_files` belong to non-`COMPLETADA` comparisons).
- `DB_FS_BIJECTION_OK`: **100% 1:1 bijection between `141` `uploaded_files` DB rows and `141` active physical files on disk** (`0` missing DB targets, `0` unreferenced disk files, `0` size mismatches, `0` SHA-256 mismatches).

---

## 10. Backend & Frontend Regression Results

- **Backend Full Suite (`backend\.venv\Scripts\python.exe -m pytest -v`):** **`262 passed, 3 skipped, 0 failed in 128.72s`** (`PYTEST_EXIT=0`).
  - All `3` skips remain pre-existing missing Dec 2024 → Jan 2025 workbook fixtures (`test_real_data_claro_fijo_diciembre_2024_enero_2025`, `test_primary_validation_boundary_on_fail`, `test_cw_dec2024_jan2025_real_data_all_eight_services`).
- **Frontend Validation (`frontend/`):**
  - `npx tsc --noEmit`: exit **`0`**
  - `npm test` (`vitest run`): **`4/4` files passed, `17/17` tests passed**
  - `npm run build`: exit **`0`**
- **Protected Business Rules:** `R-001`–`R-004`, `DECIMAL_TOLERANCE_COP = 1.00`, CalculationEngine, Phase F `WIN1252` audit compatibility, CORS error handling, and HTTP `409` duplicate protection remain intact and verified passing.

---

## 11. Unresolved Items & Final Operational Storage Status

- **Unresolved Items:** `0` (`UNRESOLVED_REQUIRES_PRESERVATION = 0`).
- **Final Active Storage (`backend/uploaded_files/`):** Clean **`141` files** (`48,943,709` bytes), `0` empty directories, `0` orphans, `0` draft attachments, `100%` 1:1 parity with `uploaded_files` table (`141` rows).

---

## 12. Recovery Instructions (Full Rollback Procedure if Needed)

All `8` removed files and all `5` deleted `uploaded_files` metadata rows remain permanently recoverable from `C:\Users\juanc\teleco_backups\cleanup_backup_20261208_205621\`:

1. **Restore physical files:**
   Extract `C:\Users\juanc\teleco_backups\cleanup_backup_20261208_205621\deleted_files_backup.zip` into `<repo>\backend\uploaded_files\`, restoring exact UUID subdirectories (`067c7b41-...`, `1d308060-...`, `9b4081d5-...`, `c8062f8b-...`), filenames, and SHA-256 hashes (verify against `SHA256SUMS.txt`).
2. **Restore DB metadata rows (for the 5 `BORRADOR` attachments):**
   Execute `RESTORE_UPLOADED_FILES_ROWS.sql` against `teleco_db` (`localhost:5433`):
   ```powershell
   & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -p 5433 -U postgres -d teleco_db -v ON_ERROR_STOP=1 -f "C:\Users\juanc\teleco_backups\cleanup_backup_20261208_205621\RESTORE_UPLOADED_FILES_ROWS.sql"
   ```
3. **Full DB Point-in-Time Recovery (if ever required):**
   `teleco_db_pre_cleanup.dump` provides an exact full PostgreSQL custom backup of `teleco_db` immediately prior to cleanup.
