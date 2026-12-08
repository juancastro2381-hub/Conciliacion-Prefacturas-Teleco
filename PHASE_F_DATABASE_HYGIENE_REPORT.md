# PHASE F — DATABASE HYGIENE, SCHEMA HARDENING & ENCODING GOVERNANCE REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch:** `main`  
**Base Commit Before Phase F:** `f39410abf7dd3b6ab174b0f4ba724a8fd811fc0c`  
**Execution Date (UTC):** `2026-12-08T01:35Z`  
**Phase Acceptance Decision:** **PASS** *(Operational `teleco_db` strictly untouched; migration verified end-to-end against disposable PostgreSQL database)*

---

## 1. Read-Only Audit Findings on Live `teleco_db` (`localhost:5433`)

Zero DDL or DML statements were executed against operational `teleco_db`. Read-only inspection established:

1. **Encoding Drift (`AUD-DB-01`):**
   - `server_encoding = WIN1252` while `client_encoding = UTF8` (with `comparison_revalidations.files_snapshot` in `jsonb` and `comparisons.results` in legacy `json`).
2. **Alembic Baseline (`alembic_version`):**
   - Live `teleco_db` remains on `c94e82f10b3a` (`create_comparison_revalidations_table`), with `17` public tables and `comparisons.results` typed `json`.
   - `backend/alembic/env.py` omitted `ComparisonRevalidationModel` from model imports and previously overwrote programmatic/override SQLAlchemy URLs with `settings.DATABASE_URL`.
3. **Legacy Duplicate Active Comparisons (`AUD-DB-02`):**
   - `3` active (`is_deleted = false`) duplicate groups (`7` total rows across `2026-03-01 → 2026-04-01`, created `2026-07-11` / `2026-07-13`, all `COMPLETADA`):
     - `CLARO_FIJO` (`3` rows): `a86c4b70-b790-47c8-a314-9ba9b1a68dd9`, `4bd01c9c-7274-4547-b3a5-4a96cc43e498`, `e2f2bd44-50fe-43bd-ad84-ada6369aa041`
     - `CW` (`2` rows): `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330`, `546b3437-bcd1-4090-b88c-1573a70c5ac7`
     - `MOVISTAR_FIJO` (`2` rows): `18b38a8f-139c-47d4-9ba2-5b038d1bb184`, `20d68f3f-3594-41eb-8905-d3a3cd09dca4`
   - Because active duplicates remain under historical immutability, creating an unconditional unique index directly on `teleco_db` would fail until Product Owner archival sign-off.
4. **Legacy Non-Day-1 Records (`AUD-DB-03`):**
   - Exactly `2` rows contain `EXTRACT(DAY FROM month_current) <> 1`: `4013d8a0-5f6c-4a4a-a827-4cb95cf255be` (`COMPLETADA`, `is_deleted = true`, `2026-04-30`) and `9b4081d5-5cdd-4b06-92e8-a78edee740e8` (`BORRADOR`, `is_deleted = true`, `2026-04-30`).
   - Using PostgreSQL `CHECK (...) NOT VALID` enforces period integrity on all new `INSERT`/`UPDATE` operations without rewriting or failing on archived legacy rows.

---

## 2. Schema Hardening Implemented & Verified on Disposable DB

- **Modified `backend/alembic/env.py`:** Added `ComparisonRevalidationModel` import and prioritized `config.attributes["sqlalchemy_url"]` / `ALEMBIC_DATABASE_URL` ahead of `settings.DATABASE_URL` so automated/disposable DB runs never touch operational `teleco_db`.
- **Created `backend/alembic/versions/d4f1a2b3c901_phase_f_schema_hygiene_and_indexes.py` (`down_revision = 'c94e82f10b3a'`):**
  - Partial & composite lookup indexes:
    - `ix_comparisons_active_created_at` on `comparisons (created_at DESC) WHERE is_deleted = false`
    - `ix_comparisons_active_provider_period` on `comparisons (provider, month_previous, month_current) WHERE is_deleted = false`
    - `ix_uploaded_files_comp_type` on `uploaded_files (comparison_id, file_type)`
    - `ix_comparison_logs_comp_created` on `comparison_logs (comparison_id, created_at DESC)`
    - `ix_annual_tariff_provider_year` on `annual_tariff_configs (provider, year)`
  - Forward-enforced `NOT VALID` constraints on `comparisons`:
    - `ck_comparisons_period_day_one`: `(EXTRACT(DAY FROM month_previous) = 1 AND EXTRACT(DAY FROM month_current) = 1) NOT VALID`
    - `ck_comparisons_period_order`: `(month_previous < month_current) NOT VALID`
  - Clean reversible `downgrade()` removing both constraints and all 5 indexes.
- **Created `backend/tests/integration/test_phase_f_disposable_migration.py`:**
  - Verified on isolated disposable database `teleco_phase_f_migration_test` (`ENCODING 'UTF8' TEMPLATE template0`, dropped cleanly afterward): full `alembic upgrade head` (`c94e82f10b3a → d4f1a2b3c901`), index presence verification, `IntegrityError` rejection of `day != 1` and inverted period inserts, `downgrade c94e82f10b3a`, and re-`upgrade head`.

---

## 3. Product Owner Maintenance-Window Cutover Runbook (Operational `teleco_db`)

When an authorized maintenance window opens:

1. **Pre-Maintenance Snapshot & Backup:**
   - Capture row counts, table checksums, and full `pg_dump --format=custom --encoding=UTF8 -f teleco_db_pre_phase_f.dump teleco_db`.
2. **Apply Safe Migration `d4f1a2b3c901`:**
   - Run `.venv\Scripts\python.exe -m alembic upgrade head` from `backend/`. Verify `alembic_version = d4f1a2b3c901`.
3. **`WIN1252 → UTF8` Database Cutover & `results JSON → JSONB` (Requires Downtime):**
   - Stop FastAPI workers; restore `teleco_db_pre_phase_f.dump` into a newly initialized `ENCODING='UTF8' TEMPLATE=template0` database (`teleco_db_utf8`), verify zero character/row drift across all 17 tables (`SHOW server_encoding` = `UTF8`), and run a subsequent PO-authorized migration altering `comparisons.results` from `JSON` to `JSONB` (preserving binary payload equivalence).
4. **Partial Unique Index `uq_comparisons_active_provider_period` (Requires PO Archival Sign-Off):**
   - Only after PO review of the `3` active legacy duplicate groups (`7` rows listed in §1.3), soft-delete the superseded duplicate rows cleanly with audit log attribution (`COMPARISON_REVALIDATED`/`ARCHIVED`), then create `CREATE UNIQUE INDEX uq_comparisons_active_provider_period ON comparisons (provider, month_previous, month_current) WHERE is_deleted = false;`.

---

## 4. Exact Verification Results

| Verification | Command | Observed Result |
| :--- | :--- | :--- |
| **Disposable PG Alembic Test** | `.venv\Scripts\python.exe -m pytest tests/integration/test_phase_f_disposable_migration.py -v` | **`1 passed in 4.89s`** (`upgrade`, `CHECK` enforcement, `downgrade`, re-`upgrade`, DB dropped cleanly) |
| **Backend Full Regression Suite** | `.venv\Scripts\python.exe -m pytest -q` | **`252 passed, 3 skipped in 126.73s` (`PHASE_F_FULL_PYTEST_EXIT=0`)** |
| **Protected Modules Diff** | `git diff a18685f -- ...` | **Empty (`0` edits)** |
| **Live `teleco_db` Immutability** | PostgreSQL `localhost:5433/teleco_db` check | `alembic_version = c94e82f10b3a`, `comparisons=53`, `comparison_revalidations=50`, `uploaded_files=143`, FIBRA OPTICA `d710088d-b694-45ca-997e-f04a257662bb` = `COMPLETADA / PASS / 233036.01` (`rev #2 = dce8d77c`) **100% untouched** |

---

## 5. Next Phase

- **Phase G (Automated Frontend Testing & Final Certification):** Configure Vitest + React Testing Library in `frontend/`, execute full backend + frontend test & build verification plus final historical immutability checks, and issue `PHASE_G_FINAL_CERTIFICATION_REPORT.md`.

**Phase F Acceptance Gate:** **PASS**
