# FINAL OPERATIONAL SAFETY GATE REPORT
## LAST PRE-EXECUTION HARDENING & DISPOSABLE VERIFICATION EVIDENCE

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch:** `main`  
**Preserved HEAD SHA:** `8b8383210b746c55f5900afa951cf03a8e1e371f`  
**Reviewed Document:** `FINAL_OPERATIONAL_SAFETY_REVIEW_REPORT.md`  
**Gate Date (UTC):** `2026-12-08T02:27Z`  
**Execution Mode:** STRICT READ-ONLY REVIEW + DISPOSABLE DB SAFETY EXPERIMENTS (`0` edits to code, `0` mutations on `teleco_db`, `0` commits/pushes/merges)

---

## 1. Backup Encryption & Restoration Evidence *(Discrepancy Corrected)*

### 1.1 Discrepancy Corrected
`FINAL_OPERATIONAL_SAFETY_REVIEW_REPORT.md` referenced "Encrypted custom dump" while documenting only plain `pg_dump` and `Get-FileHash`. Plain `pg_dump -F c` compresses data without cryptographic encryption at rest.

### 1.2 Verified Host Encryption Mechanism & Strict Key Separation
Host verification confirmed **GnuPG `2.4.8` (`C:\Program Files\Git\usr\bin\gpg.exe`, `libgcrypt 1.11.2`, symmetric authenticated encryption `AES256` + `SHA256` Modification Detection Code, S2K mode `3`, `65,011,712` iterations)** alongside `OpenSSL 3.5.4`.

**Mandatory Protection Rules:**
1. Generate a high-entropy key externally inside an isolated directory or Enterprise KMS/Secret Vault **strictly separate** from the backup folder (never stored alongside `.gpg` backups and never passed inline via `-p`/`--passphrase`).
2. Restrict NTFS permissions on the external key file to read-only for the authorized operator (`icacls <EXTERNAL_KEY_PATH> /inheritance:r /grant:r "<USER>:(R)"`).
3. Create plaintext PostgreSQL custom dump (`-F c -E UTF8`) + zip/tar of physical `uploaded_files` (capturing all `143` files across `backend\uploaded_files` and legacy `c75d8197` paths), record plaintext SHA-256 checksums (`SHA256SUMS.txt`), encrypt both artifacts with `--symmetric --cipher-algo AES256 --digest-algo SHA256`, and remove plaintext archives immediately after verifying `.gpg` creation.
4. For recovery verification: decrypt into an isolated recovery workspace using the external key → assert SHA-256 parity against `SHA256SUMS.txt` → run `pg_restore --no-owner --no-privileges --exit-on-error` into a temporary verification DB → confirm UTF-8 text and physical file SHA-256 parity before dropping the verification DB.

```powershell
# Verified Backup Encryption + Key Isolation Commands (Run only when authorized):
$PG_BIN      = "C:\Program Files\PostgreSQL\18\bin"
$GPG_BIN     = "C:\Program Files\Git\usr\bin\gpg.exe"
$BACKUP_DIR  = "C:\secure_backups\teleco_2026_12"          # Backup storage location
$KEY_PATH    = "C:\restricted_keyvault\teleco_bak.key"    # Strictly OUTSIDE $BACKUP_DIR

# 1. Pre-create isolated key (once per rotation cycle) & lock ACL:
# icacls $KEY_PATH /inheritance:r /grant:r "$($env:USERNAME):(R)"

# 2. Dump database + archive uploaded_files + record plaintext SHA-256 manifest:
& "$PG_BIN\pg_dump.exe" -h localhost -p 5433 -U postgres -d teleco_db -F c -E UTF8 -f "$BACKUP_DIR\teleco_db.dump"
Compress-Archive -Path .\backend\uploaded_files -DestinationPath "$BACKUP_DIR\uploaded_files.zip" -Force
Get-FileHash "$BACKUP_DIR\teleco_db.dump", "$BACKUP_DIR\uploaded_files.zip" -Algorithm SHA256 | Out-File "$BACKUP_DIR\SHA256SUMS.txt" -Encoding utf8

# 3. Encrypt with AES-256 + SHA-256 integrity protection, then remove plaintext intermediates:
foreach ($plain in @("$BACKUP_DIR\teleco_db.dump", "$BACKUP_DIR\uploaded_files.zip")) {
    & $GPG_BIN --batch --yes --pinentry-mode loopback --passphrase-file $KEY_PATH `
        --symmetric --cipher-algo AES256 --digest-algo SHA256 --s2k-mode 3 --s2k-count 65011712 `
        -o "$plain.gpg" $plain
    if ($LASTEXITCODE -ne 0) { throw "GPG encryption failed for $plain" }
    Remove-Item $plain -Force
}

# 4. Recovery Verification (into disposable verify DB):
# & $GPG_BIN --batch --yes --pinentry-mode loopback --passphrase-file $KEY_PATH --decrypt -o "C:\recovery_tmp\teleco_db.dump" "$BACKUP_DIR\teleco_db.dump.gpg"
# Compare Get-FileHash against SHA256SUMS.txt, then restore into teleco_restore_verify via pg_restore.exe --exit-on-error
```

### 1.3 Observed Disposable Encryption, Tamper-Rejection & Restoration Evidence
Executed end-to-end against isolated disposable databases (`teleco_backup_enc_src_tmp` → `teleco_backup_enc_verify_tmp`, both dropped cleanly afterward):
- **External Key ACL & Isolation:** `KEY_ACL_RESTRICT_EXIT: 0`, `KEY_OUTSIDE_BACKUP_DIR: True`
- **AES-256 Authenticated Encryption:** `ENCRYPT_OK: AES256-GPG` (`dump_gpg_sha16: 4ee63645ad82c28a`, `zip_gpg_sha16: a2c05bac89eccb67`), plaintext files deleted, plaintext marker verified absent from ciphertext bytes.
- **Ciphertext Tamper Detection:** Flipping `1` byte in `.gpg` caused `gpg --decrypt` to fail immediately (`TAMPER_DETECTION_REJECTED: True`, exit code `2`).
- **Decryption & Full Restoration Parity:** `DECRYPT_SHA256_PARITY: True`, `pg_restore` succeeded (`RESTORED_ROW: (1, 'Conciliación FIBRA ÓPTICA — Marzo/Abril', '233036.01')`), extracted workbook hash matched original (`RESTORED_FILE_SHA_PARITY: True`), cleanup complete (`ENC_EXPERIMENT_CLEANUP: OK`).

---

## 2. Hardened Archival Procedure *(With Full Evidence & External PO Authorization Guards)*

### 2.1 Audited Canonical vs Duplicate 64-Hex Baselines *(Verified Read-Only from `teleco_db`)*

| Group (`2026-03-01 → 2026-04-01`) | Canonical ID | Superseded Duplicate ID(s) | Exact `results::jsonb` Parity | Exact `uploaded_files` (`3/3`) Parity | Verified 64-Hex `input_files_digest` | Verified 64-Hex `configuration_fingerprint` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`CLARO_FIJO`** | `a86c4b70-b790-47c8-a314-9ba9b1a68dd9` | `4bd01c9c-7274-4547-b3a5-4a96cc43e498`, `e2f2bd44-50fe-43bd-ad84-ada6369aa041` | `True` | `True` | `207b4fd5651eed5660a127c8e80a7f2648458dac8b2f35d52c1fe3cc07238a15` | `3728a2a314917ed2bfe83d6d69d3d8d191805ebaccdcb8c08be0dcaee5541da2` |
| **`CW`** | `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330` | `546b3437-bcd1-4090-b88c-1573a70c5ac7` | `True` | `True` | `d9c5482bf99250ccf54f7b495353e88686b667ba5ecf32dddc721b07950b3cc9` | `bad1f8d235b3cc11b91f79d6fc76b73b60c949b3d214815403fc17109c7b1580` |
| **`MOVISTAR_FIJO`** | `18b38a8f-139c-47d4-9ba2-5b038d1bb184` | `20d68f3f-3594-41eb-8905-d3a3cd09dca4` | `True` | `True` | `e46382041f96da76f70c3d5f2279f2001a37d2b0eca708be5d93a6f79506fb54` | `f54c5fe37d875e61b67f96245a5ffc31bd4f81d0aa59fbf4e38e6207bc8c79f8` |

### 2.2 Complete Fail-Closed SQL Block *(Do NOT Execute Without Explicit External PO Authorization Reference)*

> Replace `<PO_EXTERNAL_AUTH_REF>` strictly with an authentic Product Owner change/ticket authorization string provided at execution time. Never invent authorization identifiers.

```sql
BEGIN;

SET LOCAL teleco.po_auth_ref = '<PO_EXTERNAL_AUTH_REF>';

DO $$
DECLARE
    v_po_auth_ref       TEXT;
    v_canonical_ok      INTEGER;
    v_already_archived  INTEGER;
    v_existing_logs     INTEGER;
    v_evidence_ok       INTEGER;
    v_updated           INTEGER;
    v_logged            INTEGER;
    v_remaining_dups    INTEGER;
BEGIN
    -- Guard 1: Target database, port & PostgreSQL engine identity
    IF inet_server_port() <> 5433 THEN
        RAISE EXCEPTION 'ABORT [TARGET_GUARD]: Expected port 5433, connected to %', inet_server_port();
    END IF;
    IF current_database() <> 'teleco_db' THEN
        RAISE EXCEPTION 'ABORT [TARGET_GUARD]: Expected operational DB teleco_db, connected to %', current_database();
    END IF;
    IF version() NOT LIKE 'PostgreSQL 18.1%' THEN
        RAISE EXCEPTION 'ABORT [TARGET_GUARD]: Unexpected PostgreSQL version: %', version();
    END IF;

    -- Guard 2: Mandatory external Product Owner authorization reference (no empty/placeholder values)
    v_po_auth_ref := NULLIF(BTRIM(current_setting('teleco.po_auth_ref', true)), '');
    IF v_po_auth_ref IS NULL OR v_po_auth_ref LIKE '<%' OR length(v_po_auth_ref) < 8 THEN
        RAISE EXCEPTION 'ABORT [AUTH_GUARD]: Explicit external Product Owner authorization reference (SET LOCAL teleco.po_auth_ref) is required.';
    END IF;

    -- Guard 3: Verify all 3 canonical records remain active, COMPLETADA, with exact audited 64-hex digests & fingerprints
    WITH expected_canonicals(id, provider, month_previous, month_current, expected_digest, expected_fp) AS (
        VALUES
            ('a86c4b70-b790-47c8-a314-9ba9b1a68dd9'::uuid, 'CLARO_FIJO',    DATE '2026-03-01', DATE '2026-04-01', '207b4fd5651eed5660a127c8e80a7f2648458dac8b2f35d52c1fe3cc07238a15', '3728a2a314917ed2bfe83d6d69d3d8d191805ebaccdcb8c08be0dcaee5541da2'),
            ('0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330'::uuid, 'CW',            DATE '2026-03-01', DATE '2026-04-01', 'd9c5482bf99250ccf54f7b495353e88686b667ba5ecf32dddc721b07950b3cc9', 'bad1f8d235b3cc11b91f79d6fc76b73b60c949b3d214815403fc17109c7b1580'),
            ('18b38a8f-139c-47d4-9ba2-5b038d1bb184'::uuid, 'MOVISTAR_FIJO', DATE '2026-03-01', DATE '2026-04-01', 'e46382041f96da76f70c3d5f2279f2001a37d2b0eca708be5d93a6f79506fb54', 'f54c5fe37d875e61b67f96245a5ffc31bd4f81d0aa59fbf4e38e6207bc8c79f8')
    )
    SELECT count(*) INTO v_canonical_ok
    FROM expected_canonicals ec
    JOIN comparisons c ON c.id = ec.id
    JOIN comparison_revalidations r ON r.comparison_id = c.id AND r.revalidation_number = 1
    WHERE c.provider = ec.provider
      AND c.month_previous = ec.month_previous
      AND c.month_current = ec.month_current
      AND c.status = 'COMPLETADA'
      AND c.is_deleted = false
      AND r.input_files_digest = ec.expected_digest
      AND r.configuration_fingerprint = ec.expected_fp;

    IF v_canonical_ok <> 3 THEN
        RAISE EXCEPTION 'ABORT [CANONICAL_GUARD]: Expected 3 verified active canonical records matching audited digests, found %', v_canonical_ok;
    END IF;

    -- Guard 4: Strict idempotency check
    SELECT count(*) INTO v_already_archived
    FROM comparisons
    WHERE id IN (
        '4bd01c9c-7274-4547-b3a5-4a96cc43e498'::uuid,
        'e2f2bd44-50fe-43bd-ad84-ada6369aa041'::uuid,
        '546b3437-bcd1-4090-b88c-1573a70c5ac7'::uuid,
        '20d68f3f-3594-41eb-8905-d3a3cd09dca4'::uuid
    ) AND is_deleted = true;

    SELECT count(*) INTO v_existing_logs
    FROM comparison_logs
    WHERE comparison_id IN (
        '4bd01c9c-7274-4547-b3a5-4a96cc43e498'::uuid,
        'e2f2bd44-50fe-43bd-ad84-ada6369aa041'::uuid,
        '546b3437-bcd1-4090-b88c-1573a70c5ac7'::uuid,
        '20d68f3f-3594-41eb-8905-d3a3cd09dca4'::uuid
    ) AND event_type = 'LEGACY_DUPLICATE_ARCHIVED';

    SELECT count(*) INTO v_remaining_dups
    FROM (
        SELECT provider, month_previous, month_current
        FROM comparisons WHERE is_deleted = false
        GROUP BY provider, month_previous, month_current HAVING count(*) > 1
    ) d;

    IF v_already_archived = 4 AND v_existing_logs = 4 AND v_remaining_dups = 0 THEN
        RAISE NOTICE 'IDEMPOTENT_NOOP: All 4 duplicates already archived with audit logs and 0 active duplicates remain.';
        RETURN;
    END IF;

    -- Guard 5: Full evidence parity (financial JSONB equality + 3-file metadata equality + audited 64-hex digests & fingerprints)
    WITH target_dups(id, provider, month_previous, month_current, canonical_id, expected_digest, expected_fp) AS (
        VALUES
            ('4bd01c9c-7274-4547-b3a5-4a96cc43e498'::uuid, 'CLARO_FIJO',    DATE '2026-03-01', DATE '2026-04-01', 'a86c4b70-b790-47c8-a314-9ba9b1a68dd9'::uuid, '207b4fd5651eed5660a127c8e80a7f2648458dac8b2f35d52c1fe3cc07238a15', '3728a2a314917ed2bfe83d6d69d3d8d191805ebaccdcb8c08be0dcaee5541da2'),
            ('e2f2bd44-50fe-43bd-ad84-ada6369aa041'::uuid, 'CLARO_FIJO',    DATE '2026-03-01', DATE '2026-04-01', 'a86c4b70-b790-47c8-a314-9ba9b1a68dd9'::uuid, '207b4fd5651eed5660a127c8e80a7f2648458dac8b2f35d52c1fe3cc07238a15', '3728a2a314917ed2bfe83d6d69d3d8d191805ebaccdcb8c08be0dcaee5541da2'),
            ('546b3437-bcd1-4090-b88c-1573a70c5ac7'::uuid, 'CW',            DATE '2026-03-01', DATE '2026-04-01', '0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330'::uuid, 'd9c5482bf99250ccf54f7b495353e88686b667ba5ecf32dddc721b07950b3cc9', 'bad1f8d235b3cc11b91f79d6fc76b73b60c949b3d214815403fc17109c7b1580'),
            ('20d68f3f-3594-41eb-8905-d3a3cd09dca4'::uuid, 'MOVISTAR_FIJO', DATE '2026-03-01', DATE '2026-04-01', '18b38a8f-139c-47d4-9ba2-5b038d1bb184'::uuid, 'e46382041f96da76f70c3d5f2279f2001a37d2b0eca708be5d93a6f79506fb54', 'f54c5fe37d875e61b67f96245a5ffc31bd4f81d0aa59fbf4e38e6207bc8c79f8')
    )
    SELECT count(*) INTO v_evidence_ok
    FROM target_dups t
    JOIN comparisons c_dup ON c_dup.id = t.id
    JOIN comparisons c_can ON c_can.id = t.canonical_id
    JOIN comparison_revalidations r_dup ON r_dup.comparison_id = c_dup.id AND r_dup.revalidation_number = 1
    JOIN comparison_revalidations r_can ON r_can.comparison_id = c_can.id AND r_can.revalidation_number = 1
    WHERE c_dup.provider = t.provider
      AND c_dup.month_previous = t.month_previous
      AND c_dup.month_current = t.month_current
      AND c_dup.status = 'COMPLETADA'
      AND c_dup.is_deleted = false
      AND c_dup.results::jsonb = c_can.results::jsonb
      AND r_dup.input_files_digest = t.expected_digest
      AND r_dup.input_files_digest = r_can.input_files_digest
      AND r_dup.configuration_fingerprint = t.expected_fp
      AND r_dup.configuration_fingerprint = r_can.configuration_fingerprint
      AND (SELECT count(*) FROM uploaded_files uf WHERE uf.comparison_id = c_dup.id) = 3
      AND (
          SELECT jsonb_agg(jsonb_build_object('t', file_type, 'n', file_name, 's', file_size) ORDER BY file_type)
          FROM uploaded_files WHERE comparison_id = c_dup.id
      ) = (
          SELECT jsonb_agg(jsonb_build_object('t', file_type, 'n', file_name, 's', file_size) ORDER BY file_type)
          FROM uploaded_files WHERE comparison_id = c_can.id
      );

    IF v_evidence_ok <> 4 THEN
        RAISE EXCEPTION 'ABORT [EVIDENCE_GUARD]: Only % of 4 duplicates matched canonical financial results, file metadata & audited 64-hex digests. Rolling back.', v_evidence_ok;
    END IF;

    -- Guard 6: Soft-delete only (no physical DELETE) + schema-valid audit logs recording PO authorization ref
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
                'Archivado logico autorizado por Product Owner [Ref: %s] (duplicado historico %s %s..%s). Registro canonico preservado: %s. Evidencia, archivos y revalidaciones intactos.',
                v_po_auth_ref, a.provider, a.month_previous, a.month_current, a.canonical_id
            ),
            NOW()
        FROM archived a
        RETURNING comparison_id
    )
    SELECT (SELECT count(*) FROM archived), (SELECT count(*) FROM logged)
    INTO v_updated, v_logged;

    IF v_updated <> 4 OR v_logged <> 4 THEN
        RAISE EXCEPTION 'ABORT [COUNT_GUARD]: Expected 4 archived + 4 logged, got updated=% logged=%. Rolling back.', v_updated, v_logged;
    END IF;

    SELECT count(*) INTO v_remaining_dups
    FROM (
        SELECT provider, month_previous, month_current
        FROM comparisons WHERE is_deleted = false
        GROUP BY provider, month_previous, month_current HAVING count(*) > 1
    ) d;

    IF v_remaining_dups <> 0 THEN
        RAISE EXCEPTION 'ABORT [UNIQUENESS_GUARD]: Remaining active duplicate groups = %. Rolling back.', v_remaining_dups;
    END IF;
END $$;

COMMIT;
```

---

## 3. Successful Disposable Archival & Idempotency Test Evidence

Tested on disposable real-data clone `teleco_safety_gate_tmp` (`PostgreSQL 18.1`, port `5433`, dropped cleanly after test; `teleco.po_auth_ref` set to test-only marker `DISPOSABLE_TEST_ONLY_NON_OPERATIONAL`):
- **First Execution (`CASE4_SUCCESS`):**
  - `active = 30` (down from `34`, `4` exact duplicates marked `is_deleted = true`)
  - `logs = 4` (`LEGACY_DUPLICATE_ARCHIVED`, `severity = 'WARNING'`, recording PO ref & canonical ID verbatim)
  - `files = 143` (100% preserved)
  - `revs = 50` (100% preserved)
- **Second Execution (`CASE4_IDEMPOTENT_RERUN`):**
  - `active = 30`, `logs = 4` (`0` duplicate audit logs created), notice: `IDEMPOTENT_NOOP: All 4 duplicates already archived with audit logs and 0 active duplicates remain.`

---

## 4. Deliberate Mismatch & Missing-Authorization Rollback Test Evidence

All three negative scenarios aborted with full transaction rollback leaving `active = 34` and `LEGACY_DUPLICATE_ARCHIVED logs = 0`:

1. **Missing External PO Authorization (`CASE1_MISSING_AUTH_ABORT: True`):**
   - `ABORT [AUTH_GUARD]: Explicit external Product Owner authorization reference (SET LOCAL teleco.po_auth_ref) is required.` → `active = 34`, `logs = 0`.
2. **Deliberate Financial Results Mismatch (`CASE2_FINANCIAL_MISMATCH_ROLLBACK: True`):**
   - Altered `4bd01c9c` `results.FIBRA OPTICA.diferencia` to `999999.99` → Aborted with `ABORT [EVIDENCE_GUARD]: Only 3 of 4 duplicates matched canonical financial results, file metadata & audited 64-hex digests. Rolling back.` → `active = 34`, `logs = 0`.
3. **Deliberate Input File Metadata Mismatch (`CASE3_FILE_MISMATCH_ROLLBACK: True`):**
   - Altered `546b3437` `BACKUP_JD.file_size` by `+1` byte → Aborted with `ABORT [EVIDENCE_GUARD]: Only 3 of 4 duplicates matched canonical financial results, file metadata & audited 64-hex digests. Rolling back.` → `active = 34`, `logs = 0`.

---

## 5. Database Target Identity Safeguards (`5432` vs `5433` & Alembic Guard)

### 5.1 Mandatory SQL Identity Preflight (Required Before ANY Future Maintenance Action)
```powershell
$PG_BIN = "C:\Program Files\PostgreSQL\18\bin"
& "$PG_BIN\psql.exe" -h localhost -p 5433 -U postgres -d teleco_db -v ON_ERROR_STOP=1 -c @"
DO \$\$
DECLARE
    v_alembic TEXT;
    v_comps   INTEGER;
    v_revs    INTEGER;
    v_files   INTEGER;
    v_fib_ok  INTEGER;
BEGIN
    IF current_database() <> 'teleco_db' OR inet_server_port() <> 5433 OR current_user <> 'postgres' THEN
        RAISE EXCEPTION 'ABORT: Target mismatch db=%, port=%, user=%', current_database(), inet_server_port(), current_user;
    END IF;
    IF version() NOT LIKE 'PostgreSQL 18.1%' THEN
        RAISE EXCEPTION 'ABORT: Unexpected PG version %', version();
    END IF;
    SELECT version_num INTO v_alembic FROM alembic_version;
    SELECT count(*) INTO v_comps FROM comparisons;
    SELECT count(*) INTO v_revs  FROM comparison_revalidations;
    SELECT count(*) INTO v_files FROM uploaded_files;
    SELECT count(*) INTO v_fib_ok FROM comparisons
     WHERE id = 'd710088d-b694-45ca-997e-f04a257662bb'
       AND status = 'COMPLETADA' AND is_deleted = false
       AND results->'FIBRA OPTICA'->>'status' = 'PASS'
       AND results->'FIBRA OPTICA'->>'resultado_final' = '233036.01';
    IF v_alembic <> 'c94e82f10b3a' OR v_comps <> 53 OR v_revs <> 50 OR v_files <> 143 OR v_fib_ok <> 1 THEN
        RAISE EXCEPTION 'ABORT: Baseline drift alembic=%, comps=%, revs=%, files=%, fib=%', v_alembic, v_comps, v_revs, v_files, v_fib_ok;
    END IF;
    RAISE NOTICE 'IDENTITY_AND_BASELINE_VERIFIED: teleco_db@localhost:5433 PG18.1 c94e82f10b3a (53/50/143)';
END \$\$;
"@
```

### 5.2 Port `5432` vs `5433` Protection & Alembic Environment Guard
Root `.env` defaults to port `5432`, whereas operational `teleco_db` listens on port `5433` (configured in `backend/.env`). Future Alembic execution MUST run strictly from `backend/` with pre-execution verification:
```powershell
Push-Location backend
.\.venv\Scripts\python.exe -c "from urllib.parse import urlparse; from src.infrastructure.config.settings import settings; p=urlparse(settings.DATABASE_URL); assert p.port==5433 and p.path=='/teleco_db', f'WRONG TARGET: {p.hostname}:{p.port}{p.path}'; print('TARGET_OK:', p.hostname, p.port, p.path)"
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Blocked non-5433 target" }
# Only when authorized:
# .\.venv\Scripts\python.exe -m alembic current
# .\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location
```

---

## 6. Remaining Operational Risks

1. **Key Custody Governance:** Host-local GPG AES-256 works reliably with ACL isolation (`icacls`), but production operations should store backup decryption keys in an enterprise secret vault / offline HSM rather than on the application host.
2. **Legacy `uploaded_files` Metadata Gaps:** `3` legacy files (`c75d8197-9532-4473-a2f0-5cabf66ccfa4`) retain `backend\uploaded_files\...` paths (repo-root relative) and `142/143` legacy rows carry `NULL` DB checksums; parity verification must continue checking disk files directly until any future checksum backfill is authorized.
3. **Production Infrastructure Controls Unconfigured:** TLS/HTTPS termination, HSTS, reverse proxy, WAF/rate limits, production `ALLOWED_ORIGINS`/DB credentials, private DB firewall, automated encrypted backups, and monitoring remain pending infrastructure provisioning.
4. **Deferred Phase D2 (Auth & RBAC):** No user login or RBAC controls exist yet by Product Owner directive.

---

## 7. Exact Future GO / NO-GO Conditions

| Stage | Mandatory **GO** Conditions | Automatic **NO-GO / ABORT** Trigger |
| :--- | :--- | :--- |
| **1. Encrypted Backup & Restore Verification** | Identity guard (§5.1) passes; GPG AES-256 + SHA-256 manifest created; external key stored outside backup dir with restricted ACL; decrypt + `pg_restore` into `teleco_restore_verify` passes 100%. | Key placed inside backup dir, GPG verify/restore fails, or any of `143/143` physical files missing. |
| **2. Manual Acceptance Validation (UAT)** | Scenarios 1–3 executed strictly on isolated `teleco_uat_staging`; Scenario 4 read-only verified. | Backend points to `teleco_db` port `5433/teleco_db` during Scenarios 1–3. |
| **3. `WIN1252 → UTF8` Cutover** | FastAPI stopped; Stage 1 verified; target created with `LOCALE_PROVIDER='builtin' BUILTIN_LOCALE='C.UTF-8'`; all 8 parity checks match pre-swap. | Wrong port `5432`, any parity diff (`17` tables / `1005` logs / `53` comps / `50` revs / `143` files), or active backend writers. |
| **4. Alembic Migration `d4f1a2b3c901`** | Executed from `backend/` after target-port assertion (`5433/teleco_db`); `alembic current = c94e82f10b3a`. | `TARGET_OK` fails or port resolves to `5432`. |
| **5. Hardened Duplicate Archival (§2.2)** | Signed external PO authorization ref injected (`SET LOCAL teleco.po_auth_ref`); `CANONICAL_GUARD`, `EVIDENCE_GUARD`, `COUNT_GUARD (=4)`, and `UNIQUENESS_GUARD (=0)` all pass. | Placeholder/missing PO ref, any digest/results/file mismatch (`EVIDENCE_GUARD`), or `v_updated <> 4`. |
| **6. Partial Unique Index & Future Versioned `JSONB` Migration** | `0` active duplicate groups remain; `uq_comparisons_active_provider_period` builds `indisvalid = true`; `JSON → JSONB` packaged as future versioned Alembic migration + ORM update. | Any active duplicate remains or raw manual `ALTER COLUMN TYPE jsonb` attempted outside Alembic. |

---

### Read-Only Post-Gate Attestation
Following all disposable experiments (`teleco_backup_enc_src_tmp`, `teleco_backup_enc_verify_tmp`, `teleco_safety_gate_tmp` all dropped), live `teleco_db` remains **100% unchanged**: `WIN1252`, `alembic_version = c94e82f10b3a`, `comparisons = 53` (`max updated_at = 2026-12-07 11:38:23.166492-05`), `comparison_revalidations = 50` (`max revalidated_at = 2026-12-07 19:42:52.898017-05`), `comparison_logs = 1005`, `uploaded_files = 143`, `FIBRA OPTICA` = `('COMPLETADA', False, 'PASS', '233036.01')`, `DATABASES_PRESENT: ['postgres', 'teleco_db']`.
