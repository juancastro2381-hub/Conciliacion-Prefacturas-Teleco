# FINAL OPERATIONAL SAFETY REVIEW REPORT
## POST-CERTIFICATION PROCEDURAL VERIFICATION & HARDENED CUTOVER PLAN

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch:** `main`  
**Preserved HEAD SHA:** `8b8383210b746c55f5900afa951cf03a8e1e371f`  
**Document Reviewed:** `FINAL_OPERATIONAL_READINESS_AND_CLOSURE_REPORT.md`  
**Review Date (UTC):** `2026-12-08T02:05Z`  
**Execution Mode:** STRICT READ-ONLY TECHNICAL REVIEW + DISPOSABLE DB DRY-RUN (`0` code changes, `0` `teleco_db` mutations, `0` commits/pushes/merges)

---

## 1. Findings from This Second Technical Safety Review

Six concrete procedural and environmental gaps were discovered in `FINAL_OPERATIONAL_READINESS_AND_CLOSURE_REPORT.md` through read-only host inspection and an end-to-end disposable dry-run against PostgreSQL 18.1:

| Gap ID | Severity | Finding in Previous Report | Verified Reality & Correction |
| :--- | :--- | :--- | :--- |
| **GAP-01** | **CRITICAL** | §5 cutover commands invoked `docker exec teleco_postgres ...`, assuming a Linux Docker container is serving `localhost:5433`. | Docker Desktop daemon is **not running**; `localhost:5433/teleco_db` is hosted by native Windows service **`postgresql-x64-18` (PostgreSQL 18.1 `x86_64-windows`)** with client binaries at `C:\Program Files\PostgreSQL\18\bin\`. Corrected runbook uses native host binaries targeting `-h localhost -p 5433 -U postgres` (§3). |
| **GAP-02** | **CRITICAL** | §5.2.2 used `CREATE DATABASE ... ENCODING 'UTF8' LC_COLLATE='C.UTF-8' LC_CTYPE='C.UTF-8'`, which **fails** on Windows PostgreSQL 18.1. | Empirical test confirmed `LC_COLLATE='C.UTF-8'` raises `WrongObjectTypeError: nombre de configuración regional LC_COLLATE no válido: «C.UTF-8»`. Empirical test confirmed PG 18's native cross-platform provider `CREATE DATABASE ... ENCODING 'UTF8' LOCALE_PROVIDER = 'builtin' BUILTIN_LOCALE = 'C.UTF-8' TEMPLATE template0;` **succeeds** (`server_encoding = UTF8`, `datlocprovider = 'b'`, `datlocale = 'C.UTF-8'`). |
| **GAP-03** | **HIGH** | §5.2.5 proposed a bare `UPDATE comparisons SET is_deleted = true WHERE id IN (...)` without provider/period/status/canonical checks, `ROW_COUNT = 4` assertion, idempotency, or schema-valid audit `INSERT`. | Replaced with a fail-closed, idempotent `DO $$ ... $$` transaction block checking all `3` canonical records, guarding all `4` updates by `(id, provider, month_previous, month_current, status = 'COMPLETADA', is_deleted = false)`, inserting `4` schema-valid `comparison_logs` rows (`severity = 'WARNING'`), and raising an exception (full rollback) on any deviation (§2). |
| **GAP-04** | **HIGH** | §5.2.4 proposed altering `comparisons.results` (`JSON → JSONB`) via untracked manual SQL outside Alembic. | Untracked manual DDL causes schema drift against `ComparisonModel.results` (`JSON`). Corrected recommendation: cast `JSON → JSONB` **only** via a future PO-authorized versioned Alembic migration updating `ComparisonModel.results` (`JSONB`) in lockstep (§5). |
| **GAP-05** | **MEDIUM** | Legacy `uploaded_files` assumptions ignored mixed relative path roots and `NULL` DB checksums on `142/143` legacy rows. | Read-only audit confirmed `140` files resolve from `backend/` (`uploaded_files\...`), `3` legacy files (`c75d8197-9532-4473-a2f0-5cabf66ccfa4`) store `backend\uploaded_files\...` (existing relative to repo root; **`143/143` physical files exist**), and `142/143` rows have `NULL` in `uploaded_files.checksum`. Parity must verify physical file existence + SHA-256 directly on disk and match `comparison_revalidations.input_files_digest` (§4). |
| **GAP-06** | **MEDIUM** | Manual acceptance scenarios did not strictly isolate Scenarios 1–3 from `teleco_db`, and Alembic `.env` loading differs between repo root and `backend/`. | Scenarios 1–3 create drafts/calculations and **must run exclusively against disposable `teleco_uat_staging`**, never operational `teleco_db` (§6). Alembic commands must run from `backend/` after confirming `ALEMBIC_DATABASE_URL` / `inet_server_port() = 5433` and `current_database() = 'teleco_db'`. |

---

## 2. Hardened & Idempotent Duplicate Archival SQL Procedure *(NOT Executed on `teleco_db`)*

### 2.1 Complete Verified Group Inventory & Evidence Matrix

| Group (`2026-03-01 → 2026-04-01`) | Role | Comparison ID | Status / Soft-Delete | Files on Disk (`3/3`) & SHA-256 Prefix (`16 hex`) | Logs / Revs | Financial Totals |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`CLARO_FIJO`** | **Canonical** | `a86c4b70-b790-47c8-a314-9ba9b1a68dd9` | `COMPLETADA` / `False` | `BackUp 9ab7c045c1396e95` · `Curr 30ce421c3a74f808` · `Prev fba893573711a136` | `38` / `1` (`PASS/PASS`, digest `207b4fd5651e`) | `9/9 PASS` · `$8,252,458.48` · Delta `$210,445.72` |
| **`CLARO_FIJO`** | Duplicate 1 | `4bd01c9c-7274-4547-b3a5-4a96cc43e498` | `COMPLETADA` / `False` | Identical (`9ab7c045c1396e95`, `30ce421c3a74f808`, `fba893573711a136`) | `37` / `1` (`PASS/PASS`, digest `207b4fd5651e`) | Identical |
| **`CLARO_FIJO`** | Duplicate 2 | `e2f2bd44-50fe-43bd-ad84-ada6369aa041` | `COMPLETADA` / `False` | Identical (`9ab7c045c1396e95`, `30ce421c3a74f808`, `fba893573711a136`) | `36` / `1` (`PASS/PASS`, digest `207b4fd5651e`) | Identical |
| **`CW`** | **Canonical** | `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330` | `COMPLETADA` / `False` | `BackUp 9ab7c045c1396e95` · `Curr 90517a222ebc8ced` · `Prev 0d6afc5f1116d5c5` | `48` / `1` (`PASS/PASS`, digest `d9c5482bf992`) | `8/8 PASS` · `$3,026,191.23` · Gap `-$0.03` |
| **`CW`** | Duplicate 1 | `546b3437-bcd1-4090-b88c-1573a70c5ac7` | `COMPLETADA` / `False` | Identical (`9ab7c045c1396e95`, `90517a222ebc8ced`, `0d6afc5f1116d5c5`) | `56` / `1` (`PASS/PASS`, digest `d9c5482bf992`) | Identical |
| **`MOVISTAR_FIJO`** | **Canonical** | `18b38a8f-139c-47d4-9ba2-5b038d1bb184` | `COMPLETADA` / `False` | `BackUp 9ab7c045c1396e95` · `Curr e6acf74a06a52d85` · `Prev f2b106abc80f2dfa` | `37` / `1` (`PASS/PASS`, digest `e46382041f96`) | `8/8 PASS` · `$13,251,350.16` · Gap `+$0.03` |
| **`MOVISTAR_FIJO`** | Duplicate 1 | `20d68f3f-3594-41eb-8905-d3a3cd09dca4` | `COMPLETADA` / `False` | Identical (`9ab7c045c1396e95`, `e6acf74a06a52d85`, `f2b106abc80f2dfa`) | `40` / `1` (`PASS/PASS`, digest `e46382041f96`) | Identical |

### 2.2 Exact Fail-Closed & Idempotent SQL Procedure

> **Verified Execution Behavior (Dry-Run on `teleco_safety_review_utf8_tmp`):** Archived exact `4` rows (`active = 34 → 30`), inserted `4` `LEGACY_DUPLICATE_ARCHIVED` logs (`severity = 'WARNING'`), preserved all `143` `uploaded_files` and `50` `comparison_revalidations`, and allowed `CREATE UNIQUE INDEX uq_comparisons_active_provider_period`.

```sql
BEGIN;

DO $$
DECLARE
    v_canonical_active  INTEGER;
    v_already_archived  INTEGER;
    v_existing_logs     INTEGER;
    v_updated           INTEGER;
    v_logged            INTEGER;
    v_remaining_dups    INTEGER;
BEGIN
    -- Safeguard 1: Preflight identity — abort if not connected to intended database
    IF current_database() NOT IN ('teleco_db', 'teleco_safety_review_utf8_tmp') THEN
        RAISE EXCEPTION 'ABORT: Unexpected database %', current_database();
    END IF;

    -- Safeguard 2: Verify all 3 canonical records remain active & COMPLETADA
    SELECT count(*) INTO v_canonical_active
    FROM comparisons
    WHERE (id, provider, month_previous, month_current) IN (
        ('a86c4b70-b790-47c8-a314-9ba9b1a68dd9'::uuid, 'CLARO_FIJO',    DATE '2026-03-01', DATE '2026-04-01'),
        ('0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330'::uuid, 'CW',            DATE '2026-03-01', DATE '2026-04-01'),
        ('18b38a8f-139c-47d4-9ba2-5b038d1bb184'::uuid, 'MOVISTAR_FIJO', DATE '2026-03-01', DATE '2026-04-01')
    )
      AND status = 'COMPLETADA'
      AND is_deleted = false;

    IF v_canonical_active <> 3 THEN
        RAISE EXCEPTION 'ABORT: Canonical prerequisite failed (found % active canonical rows, expected 3)', v_canonical_active;
    END IF;

    -- Safeguard 3: Idempotency — if all 4 duplicates were already archived with audit logs and 0 active dups remain, exit cleanly
    SELECT count(*) INTO v_already_archived
    FROM comparisons
    WHERE id IN (
        '4bd01c9c-7274-4547-b3a5-4a96cc43e498'::uuid,
        'e2f2bd44-50fe-43bd-ad84-ada6369aa041'::uuid,
        '546b3437-bcd1-4090-b88c-1573a70c5ac7'::uuid,
        '20d68f3f-3594-41eb-8905-d3a3cd09dca4'::uuid
    )
      AND is_deleted = true;

    SELECT count(*) INTO v_existing_logs
    FROM comparison_logs
    WHERE comparison_id IN (
        '4bd01c9c-7274-4547-b3a5-4a96cc43e498'::uuid,
        'e2f2bd44-50fe-43bd-ad84-ada6369aa041'::uuid,
        '546b3437-bcd1-4090-b88c-1573a70c5ac7'::uuid,
        '20d68f3f-3594-41eb-8905-d3a3cd09dca4'::uuid
    )
      AND event_type = 'LEGACY_DUPLICATE_ARCHIVED';

    SELECT count(*) INTO v_remaining_dups
    FROM (
        SELECT provider, month_previous, month_current
        FROM comparisons WHERE is_deleted = false
        GROUP BY provider, month_previous, month_current HAVING count(*) > 1
    ) d;

    IF v_already_archived = 4 AND v_existing_logs = 4 AND v_remaining_dups = 0 THEN
        RAISE NOTICE 'IDEMPOTENT NO-OP: All 4 duplicates already archived with audit attribution and 0 active duplicates remain.';
        RETURN;
    END IF;

    -- Safeguard 4: Exact 5-tuple predicate per row + fail-closed count assertions
    WITH target_dups(id, provider, month_previous, month_current, canonical_id) AS (
        VALUES
            ('4bd01c9c-7274-4547-b3a5-4a96cc43e498'::uuid, 'CLARO_FIJO',    DATE '2026-03-01', DATE '2026-04-01', 'a86c4b70-b790-47c8-a314-9ba9b1a68dd9'::uuid),
            ('e2f2bd44-50fe-43bd-ad84-ada6369aa041'::uuid, 'CLARO_FIJO',    DATE '2026-03-01', DATE '2026-04-01', 'a86c4b70-b790-47c8-a314-9ba9b1a68dd9'::uuid),
            ('546b3437-bcd1-4090-b88c-1573a70c5ac7'::uuid, 'CW',            DATE '2026-03-01', DATE '2026-04-01', '0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330'::uuid),
            ('20d68f3f-3594-41eb-8905-d3a3cd09dca4'::uuid, 'MOVISTAR_FIJO', DATE '2026-03-01', DATE '2026-04-01', '18b38a8f-139c-47d4-9ba2-5b038d1bb184'::uuid)
    ),
    archived AS (
        UPDATE comparisons c
        SET is_deleted = true,
            deleted_at = NOW(),
            updated_at = NOW()
        FROM target_dups t
        WHERE c.id = t.id
          AND c.provider = t.provider
          AND c.month_previous = t.month_previous
          AND c.month_current = t.month_current
          AND c.status = 'COMPLETADA'
          AND c.is_deleted = false
        RETURNING c.id, c.provider, c.month_previous, c.month_current, t.canonical_id
    ),
    logged AS (
        INSERT INTO comparison_logs (id, comparison_id, event_type, severity, message, created_at)
        SELECT
            gen_random_uuid(),
            a.id,
            'LEGACY_DUPLICATE_ARCHIVED',
            'WARNING',
            format(
                'Archivado logico autorizado por Product Owner (duplicado historico %s %s..%s). Registro canonico preservado: %s. Archivos y revalidaciones intactos.',
                a.provider, a.month_previous, a.month_current, a.canonical_id
            ),
            NOW()
        FROM archived a
        RETURNING comparison_id
    )
    SELECT (SELECT count(*) FROM archived), (SELECT count(*) FROM logged)
    INTO v_updated, v_logged;

    IF v_updated <> 4 OR v_logged <> 4 THEN
        RAISE EXCEPTION 'ABORT: Partial or mismatched archival (updated=%, logged=%, expected=4). Rolling back.', v_updated, v_logged;
    END IF;

    -- Safeguard 5: Verify zero active duplicates remain anywhere in comparisons
    SELECT count(*) INTO v_remaining_dups
    FROM (
        SELECT provider, month_previous, month_current
        FROM comparisons WHERE is_deleted = false
        GROUP BY provider, month_previous, month_current HAVING count(*) > 1
    ) d;

    IF v_remaining_dups <> 0 THEN
        RAISE EXCEPTION 'ABORT: Active duplicate groups still exist (%) after archival. Rolling back.', v_remaining_dups;
    END IF;
END $$;

COMMIT;
```

### 2.3 Safeguard Explanation
1. **Constrained 5-Tuple Predicate:** Each `UPDATE` matches `(id, provider, month_previous, month_current, status='COMPLETADA', is_deleted=false)` — preventing any wrong-ID typo or cross-provider mutation.
2. **Exact Count = 4 Assertion:** Checks both `v_updated = 4` and `v_logged = 4`; any mismatch raises an unhandled PL/pgSQL exception inside the single transaction, forcing PostgreSQL rollback.
3. **Schema-Valid Audit Attribution:** `comparison_logs` enforces `ck_comparison_logs_severity CHECK (severity IN ('INFO', 'WARNING', 'ERROR'))` and `NOT NULL` on `id, comparison_id, event_type, severity, message, created_at`. Using `'WARNING'` and `'LEGACY_DUPLICATE_ARCHIVED'` satisfies all constraints with explicit Product Owner attribution and canonical UUID traceability.
4. **Full Evidence Preservation:** Zero `DELETE` statements are used (`comparison_logs` and `uploaded_files` carry `ON DELETE CASCADE`; soft-delete preserves every row, disk file, and `comparison_revalidations` record via `RESTRICT`).
5. **Strict Idempotency:** Re-running the script after successful archival detects `(v_already_archived = 4 AND v_existing_logs = 4 AND v_remaining_dups = 0)` and returns as a safe no-op without duplicating audit log entries.

---

## 3. Corrected PostgreSQL `WIN1252 → UTF8` Cutover Runbook *(NOT Executed on `teleco_db`)*

> **Empirical Evidence Notice:** Tested end-to-end against disposable `teleco_safety_review_utf8_tmp` (`PostgreSQL 18.1` on Windows port `5433`): `PG_DUMP_EXIT=0` (`722,735 B`), `PG_RESTORE_EXIT=0`, `17/17` table parity, `1,005/1,005` log parity, `53/53` comparison parity, `50/50` revalidation parity, and `FIBRA OPTICA = ('COMPLETADA', False, 'PASS', '233036.01')`.

### Step 3.1 — Preflight Host, Port, Encoding & Session Identity
```powershell
$PG_BIN = "C:\Program Files\PostgreSQL\18\bin"
& "$PG_BIN\psql.exe" -h localhost -p 5433 -U postgres -d teleco_db -c "SELECT current_database(), inet_server_port(), current_user, pg_encoding_to_char(encoding) AS server_encoding, datlocprovider, datcollate, datctype FROM pg_database WHERE datname = 'teleco_db';"
```
- **Required Output:** `current_database = teleco_db`, `inet_server_port = 5433`, `current_user = postgres`, `server_encoding = WIN1252`. Stop Uvicorn/FastAPI backend workers before dump to guarantee quiesced write-freeze state.

### Step 3.2 — Encrypted/Verified Custom Dump & Physical File Snapshot
```powershell
New-Item -ItemType Directory -Force -Path .\backups\cutover_2026_12 | Out-Null
& "$PG_BIN\pg_dump.exe" -h localhost -p 5433 -U postgres -d teleco_db -F c -E UTF8 -f .\backups\cutover_2026_12\teleco_db_pre_cutover.dump
Get-FileHash .\backups\cutover_2026_12\teleco_db_pre_cutover.dump -Algorithm SHA256
# File-system snapshot of uploaded workbooks (preserve paths):
robocopy .\backend\uploaded_files .\backups\cutover_2026_12\uploaded_files_backup /E /COPY:DAT
```

### Step 3.3 — Create Target `UTF8` Database Using Verified PG18 Builtin Locale & Restore
```powershell
& "$PG_BIN\psql.exe" -h localhost -p 5433 -U postgres -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE teleco_db_utf8 ENCODING 'UTF8' LOCALE_PROVIDER = 'builtin' BUILTIN_LOCALE = 'C.UTF-8' TEMPLATE template0;"
& "$PG_BIN\pg_restore.exe" -h localhost -p 5433 -U postgres -d teleco_db_utf8 --no-owner --no-privileges --exit-on-error .\backups\cutover_2026_12\teleco_db_pre_cutover.dump
```
- **Ownership / Privilege Check:** Verify all tables and sequences in `teleco_db_utf8` are owned by `postgres` (`SELECT tablename, tableowner FROM pg_tables WHERE schemaname='public';`). Adjust explicit `GRANT`s only if an alternate non-superuser app role is provisioned in production.
- **Linux Container Note:** Only if deployed on Linux PostgreSQL in future cloud environments, verify `locale -a | grep -i C.UTF-8` first or use identical `LOCALE_PROVIDER='builtin' BUILTIN_LOCALE='C.UTF-8'`.

### Step 3.4 — Parity Verification Against `teleco_db_utf8` BEFORE Database Rename Swap
Execute every query in §4 comparing `teleco_db` (read-only) vs `teleco_db_utf8`. **Only proceed on 100% parity.**

### Step 3.5 — Atomic Database Rename Swap & Recovery Strategy
```sql
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE datname IN ('teleco_db', 'teleco_db_utf8') AND pid <> pg_backend_pid();

ALTER DATABASE teleco_db RENAME TO teleco_db_win1252_bak;
ALTER DATABASE teleco_db_utf8 RENAME TO teleco_db;
```
- **Rollback:** Terminate connections and execute inverse renames (`teleco_db → teleco_db_failed_utf8`, `teleco_db_win1252_bak → teleco_db`), or restore `teleco_db_pre_cutover.dump`. Keep `teleco_db_win1252_bak` read-only until PO post-cutover sign-off (`48h`+ retention).

---

## 4. Exhaustive Database & File Parity Verification Matrix

Zero reliance on row counts alone; all `8` parity dimensions must report `PASS`:

| Check Category | Exact Verification Method | Verified Baseline in `teleco_db` / Disposable Dry-Run |
| :--- | :--- | :--- |
| **1. All 17 Table Row Counts** | Count every `public` table in source vs target (`pg_tables`). | `17/17` tables matched, `0` mismatches (`comparisons=53`, `revalidations=50`, `logs=1005`, `uploaded_files=143`). |
| **2. PK / FK & Orphan Integrity** | Query `pg_constraint` (`convalidated = true`) + `LEFT JOIN` orphan checks on `uploaded_files`, `comparison_logs`, `comparison_revalidations`, `inventory_snapshots`. | All constraints validated; `0` orphan children. |
| **3. Financial Totals Per Comparison** | Compare aggregated `(contraprestacion, diferencia, resultado_final)` and per-service `status` across all `34` active / `53` total rows. | `100%` structural & numerical JSON equality (`53/53` rows matched). |
| **4. Revalidation Provenance** | Compare `(id, comparison_id, revalidation_number, configuration_fingerprint, input_files_digest, original_financial_status, recalculated_financial_status, recalculated_results::text)` for all rows. | `50/50` exact match (`REVALIDATIONS_PARITY: True`). |
| **5. Audit Log Integrity** | Compare exact ordered `(id, message)` strings across `comparison_logs`. | `1,005/1,005` exact match (`LOGS_EXACT_TEXT_PARITY: True`). |
| **6. Physical File & SHA-256 Parity** | Resolve `uploaded_files.file_path` relative to `backend/` (and repo root for `3` legacy `c75d8197` paths), verify file exists (`size > 0`) and compute on-disk SHA-256 pre/post cutover. | **`143/143` files present on disk** (`140` under `backend/`, `3` legacy `backend\uploaded_files\...` under repo root). |
| **7. Critical UTF-8 Text Samples** | Inspect all rows matching `[^\x20-\x7E]` (`5` in `comparisons.name`, `856` Spanish accented/unicode strings in `comparison_logs.message`). | Exact accented character preservation (`Conciliación`, `Activación`, `ó`, `é`, `→`). |
| **8. FIBRA OPTICA Canonical Baseline** | Query `comparisons WHERE id = 'd710088d-b694-45ca-997e-f04a257662bb'` and its latest `comparison_revalidations` (`rev #2`). | `('COMPLETADA', False, 'PASS', '233036.01')` & `rev #2 = dce8d77c-c411-48b0-80b8-9e175b8e0240`. |

---

## 5. Alembic (`d4f1a2b3c901`) & `JSON → JSONB` Migration Recommendations

1. **Migration Ordering (Strict Linear Chain):**
   - `c94e82f10b3a` *(current live `teleco_db` head)* → `d4f1a2b3c901` *(Phase F composite indexes + `NOT VALID` period `CHECK` constraints)* → **Future Migration #1** (`JSON → JSONB` + `ComparisonModel.results` ORM change) → **Future Migration #2** (`uq_comparisons_active_provider_period`, **strictly after** PO-authorized execution of §2 archival SQL).
2. **Alembic Database URL Resolution Safeguard:**
   - `backend/alembic/env.py` resolves `ALEMBIC_DATABASE_URL` > `settings.DATABASE_URL` (`backend/.env` → `localhost:5433/teleco_db`). Operators MUST `cd backend` and confirm `psql`/`alembic current` resolves port `5433` and `teleco_db` before running `alembic upgrade head`. (Running from repo root loads root `.env` pointing to `5432`.)
3. **Transaction & Lock Behavior:**
   - `d4f1a2b3c901` runs inside Alembic's transactional DDL block; creating `CHECK (...) NOT VALID` avoids full-table scan lock contention while rejecting invalid new rows.
   - `ALTER TABLE comparisons ALTER COLUMN results TYPE jsonb` acquires `ACCESS EXCLUSIVE` while rewriting the `13 MB` table (`<1s` locally) and **must run during stopped-worker maintenance**.
   - `CREATE UNIQUE INDEX CONCURRENTLY uq_comparisons_active_provider_period` (or standalone post-archival DDL) executes outside a transaction (`autocommit_block`).
4. **Downgrade & Numeric/JSON Fidelity:**
   - Verified empirically on cloned real `teleco_db` data: `upgrade c94e82f10b3a → d4f1a2b3c901 → downgrade c94e82f10b3a → re-upgrade d4f1a2b3c901` succeeded cleanly.
   - Verified empirically across all `53` comparisons: casting `results::jsonb` and deserializing via Python produced **`0` diffs (`RESULTS_JSON_VS_JSONB_PARITY: True`)** and preserved exact numeric totals (including `FIBRA OPTICA = 233036.01`).
   - **Formal Recommendation:** Replace raw manual `ALTER TABLE ... TYPE jsonb` SQL with a **versioned Alembic migration** + corresponding update to `ComparisonModel.results` (`postgresql.JSONB`) once PO authorizes that follow-up maintenance PR.

---

## 6. Manual Acceptance Testing Safety Matrix *(Preventing Operational Pollution)*

| Scenario | Classification | Allowed Target Environment | Mutation Risk to Operational `teleco_db` | Required Safety Protocol |
| :--- | :--- | :--- | :--- | :--- |
| **Scenario 4:** Control Center `dashboard-summary` verification | **Read-Only Check** | Live `teleco_db` OR `teleco_uat_staging` | **None** (`GET` only) | Safe directly in read-only UI session with Network inspector open. |
| **Scenario 1:** Create Dec→Jan comparison + IPC guidance | **Persistent Draft Creation** *(Reversible via soft-delete of draft, pollutes log/ID sequence if done on prod)* | **`teleco_uat_staging` ONLY** | Creates `BORRADOR` row + `COMPARISON_CREATED` log if run on prod | Clone `teleco_db` → `teleco_uat_staging`, point temporary backend `DATABASE_URL` to staging, run Scenario 1, then drop staging DB. |
| **Scenario 2:** Upload wrong-provider workbook (`422`) | **Reversible / Zero-Write Validation Check** *(Requires `BORRADOR` parent comparison)* | **`teleco_uat_staging` ONLY** | Depends on Scenario 1 draft row | Run against the `C&W` or `Ufinet` `BORRADOR` comparison inside `teleco_uat_staging` (`0` active drafts exist in `teleco_db`). |
| **Scenario 3:** Execute reconciliation + confirmation modal | **Irreversible Financial Execution & Historical Closure** | **`teleco_uat_staging` ONLY** | **IRREVERSIBLE** (`COMPLETADA` rows & snapshots are permanently locked) | **NEVER execute against `teleco_db`**. Execute end-to-end exclusively inside `teleco_uat_staging` with isolated temporary `uploaded_files` folder, then drop staging DB. |

---

## 7. Remaining Risks & Open Governance Items

1. **Host Portability (`localhost:5433` Windows PG18 vs Docker):** Scripts/docs must explicitly detect native PostgreSQL 18 (`C:\Program Files\PostgreSQL\18\bin\`) vs Docker container targets.
2. **Legacy File Path Resolution (`c75d8197`):** `3` legacy records store `backend\uploaded_files\...` while `140` store `uploaded_files\...` and `142/143` have `NULL` DB checksums. Consider backfilling `uploaded_files.checksum` (via controlled script during maintenance) if DB-level file integrity auditing is desired later.
3. **Production Infrastructure Controls Unconfigured:** TLS/HTTPS, HSTS, reverse proxy, WAF/rate limits, production CORS origins, DB least-privilege role & firewall, and automated backup drills remain pending infrastructure setup.
4. **Phase D2 Deferred:** Authentication & RBAC (`ANALYST`, `AUDITOR`, `ADMIN`) remain unimplemented by design until authorized.

---

## 8. Explicit GO / NO-GO Criteria Per Future Operational Action

| Future Operational Action | Explicit **GO** Criteria | Automatic **NO-GO / ABORT** Trigger |
| :--- | :--- | :--- |
| **1. Pre-Cutover Backup & Restore Drill** | `pg_dump` exit `0`, SHA-256 recorded, test restore on `teleco_restore_verify` passes `17/17` table & financial parity, `143/143` disk files copied cleanly. | Any dump/restore warning/error, missing physical file, or row/baseline mismatch. |
| **2. Staging Manual UAT (Scenarios 1–3)** | Isolated `teleco_uat_staging` clone active, backend `DATABASE_URL` verified pointing away from `teleco_db` (`current_database() = 'teleco_uat_staging'`). | `DATABASE_URL` resolves to `teleco_db`, or any test attempts Scenario 3 on operational DB. |
| **3. `WIN1252 → UTF8` Cutover (§3)** | FastAPI workers stopped, Step 1 backup drill `GO`, `teleco_db_utf8` created with `LOCALE_PROVIDER='builtin' BUILTIN_LOCALE='C.UTF-8'`, all `8` parity checks in §4 pass **before** swap. | Unsupported locale error, non-ASCII string corruption, any §4 parity diff, or active backend writers connected. |
| **4. Alembic Migration `d4f1a2b3c901`** | Run from `backend/`, confirmed target `localhost:5433/teleco_db`, `alembic current = c94e82f10b3a`, Step 1 backup verified. | Wrong port (`5432`) or wrong DB name, unexpected `alembic_version`, or missing backup. |
| **5. PO Duplicate Archival (§2)** | Signed PO authorization choosing canonical IDs (`a86c4b70`, `0bd66ae9`, `18b38a8f`), hardened `DO $$` block passes with exact `v_updated = 4`, `v_logged = 4`, `v_remaining_dups = 0`. | `v_canonical_active <> 3`, `v_updated <> 4`, `v_remaining_dups <> 0`, or lack of signed PO approval. |
| **6. Partial Unique Index (`uq_comparisons_active_provider_period`)** | Post-archival active duplicate query returns `0` groups; index builds with `pg_index.indisvalid = true`. | `1+` active duplicate groups remain or `indisvalid = false`. |
| **7. Future `JSON → JSONB` Migration** | Packaged as a **versioned Alembic migration** + `ComparisonModel.results` `JSONB` update, UTF-8 cutover complete, verified with `0` diffs on staging clone first. | Proposed as untracked manual SQL or before UTF-8 + backup readiness. |
