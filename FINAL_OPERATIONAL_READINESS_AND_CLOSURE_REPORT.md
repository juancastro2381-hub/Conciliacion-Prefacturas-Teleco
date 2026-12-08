# FINAL OPERATIONAL READINESS & CONTROLLED CLOSURE REPORT
## FACTURACION TELECO — POST-CERTIFICATION ASSESSMENT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Repository:** `Comparacion_Prefacturas_Teleco`  
**Branch:** `main`  
**Preserved HEAD SHA:** `8b8383210b746c55f5900afa951cf03a8e1e371f`  
**Previous Code Certification:** `COMPREHENSIVE SYSTEM CERTIFICATION: PASS` (`PHASE_G_FINAL_CERTIFICATION_REPORT.md`)  
**Review Date (UTC):** `2026-12-08T01:55Z`  
**Review Mode:** STRICT READ-ONLY CLOSURE DELIVERABLE (`0` code edits, `0` DB DDL/DML, `0` commits/pushes/merges)

---

## 1. Executive Summary & Readiness Boundary

This controlled operational readiness review separates completed engineering and automated verification from operational activities that intentionally remain pending Product Owner execution, maintenance-window scheduling, and production infrastructure provisioning:

| Domain | Current Status | Summary |
| :--- | :--- | :--- |
| **Application Code (Phases A, B, C, D1, E, F, G)** | **COMPLETED & LOCALLY COMMITTED** | All 7 remediation phases + FIBRA OPTICA closure committed sequentially on local `main` (`8b83832`). Zero `git push` or branch merges performed. |
| **Automated Test & Build Suites** | **COMPLETED (`PASS`)** | Backend `pytest`: `252 passed, 3 skipped` (`EXIT=0`); Frontend `Vitest + RTL`: `3/3` files, `10/10` tests (`VITEST=0`); `tsc --noEmit`: `0`; `next build`: `0` (`7/7` routes). |
| **Manual Acceptance Validation (4 PO Scenarios)** | **PENDING** | Playbook defined below in §3; **has NOT yet been executed manually by the Product Owner**. |
| **Operational Database Cutover (`teleco_db`)** | **PENDING** | Live `teleco_db` (`PostgreSQL 18.1`, `13 MB`, `WIN1252`, `alembic=c94e82f10b3a`) remains 100% untouched (`53` comparisons, `50` revalidations, `143` uploaded files). Cutover steps remain gated on an approved maintenance window (§4–§5). |
| **Production Infrastructure Provisioning** | **PENDING** | Code-side security guards are active (Phase D1), whereas TLS/HTTPS, HSTS, reverse proxy, WAF, rate limiting, production CORS/secrets, DB network firewall, backup drills, and monitoring remain unconfigured infrastructure tasks (§6). |
| **Authentication & RBAC (Phase D2)** | **STRICTLY DEFERRED** | Zero login screens, registration flows, role selectors, artificial user identities, or blocking auth middleware exist anywhere in the codebase. |

### Protected Invariants Attestation
- **Business Rules & Calculation Engine:** Zero modifications to `R-001`–`R-004`, `DECIMAL_TOLERANCE_COP = 1.00`, `rule_engine.py`, `commercial_calendar.py`, `novedades_classifier.py`, `calculation_engine.py`, `comparison_lifecycle_policy.py`, or `calculation_snapshot.py`.
- **Operational Database State (`localhost:5433/teleco_db`):** Verified read-only at `alembic_version = c94e82f10b3a`, `comparisons = 53` (`max updated_at = 2026-12-07 11:38:23.166492-05`), `comparison_revalidations = 50` (`max revalidated_at = 2026-12-07 19:42:52.898017-05`), `uploaded_files = 143` (`max uploaded_at = 2026-12-07 11:15:03.888175-05`), and closed FIBRA OPTICA baseline `d710088d-b694-45ca-997e-f04a257662bb` = `COMPLETADA / PASS / $233,036.01 COP` (`rev #2 = dce8d77c-c411-48b0-80b8-9e175b8e0240`).

---

## 2. Verified Implementation Status

### 2.1 Local Commit Ledger (`main`, Preserved Unpushed)

| Commit | Phase / Scope | Report Artifact |
| :--- | :--- | :--- |
| `5f15686` | FIBRA OPTICA canonical movement classification & closure staging | `FIBRA_OPTICA_CONTROLLED_CLOSURE_REPORT.md` |
| `a18685f` | Workstream 0 baseline closure & execution log initialization | `COMPREHENSIVE_IMPLEMENTATION_EXECUTION_LOG.md` |
| `f6b7402` | **Phase A:** Date & Period Governance Hardening (`AUD-DATE-01..06`, atomic `COMPARISON_CREATED`, `409` active duplicate guard) | `PHASE_A_DATE_GOVERNANCE_REPORT.md` |
| `9ba98b5` | **Phase B:** Document Validation, `413`/`422` Upload Limits, ZIP/XML Safety, Provider `"C&W"` & Export Sanitization | `PHASE_B_DOCUMENT_SECURITY_EXPORT_REPORT.md` |
| `1a011d8` | **Phase C:** Analyst UX Decluttering, Execution Confirmation Modal, Service Filter & Lifecycle Guardrails | `PHASE_C_UX_HARDENING_REPORT.md` |
| `d3cf125` | **Phase D1:** Non-Dev Fail-Fast Settings, Security Headers, CORS Restriction, Download Confinement & 500/Health Error Masking *(D2 Deferred)* | `PHASE_D1_SECURITY_HARDENING_REPORT.md` |
| `f39410a` | **Phase E:** `GET /api/v1/comparisons/dashboard-summary` Aggregation & `include_results=false` Deferred Loading | `PHASE_E_PERFORMANCE_MAINTAINABILITY_REPORT.md` |
| `f0b20e0` | **Phase F:** Reversible Alembic Migration `d4f1a2b3c901` Tested on Disposable PostgreSQL + Maintenance Runbook | `PHASE_F_DATABASE_HYGIENE_REPORT.md` |
| `8b83832` | **Phase G:** Vitest + React Testing Library Suites & Comprehensive System Certification | `PHASE_G_FINAL_CERTIFICATION_REPORT.md` |

### 2.2 Verification Ledger Distinction

- **Automated Backend Suite (`pytest -q`):** **PASSED** — `252 passed, 3 skipped, 3 warnings in 141.59s` (`FINAL_FULL_PYTEST_EXIT=0`).
- **Automated Frontend Tests (`npm test`):** **PASSED** — `3 passed test files, 10 passed tests` (`VITEST=0`, covering `periodGovernance.ts`, `movementClassification.ts` + `ComparisonServiceCard.tsx`, `Header.tsx`, and `ComparisonDetailFiles.tsx`).
- **Frontend Static Typing & Production Bundle (`npx tsc --noEmit`, `npm run build`):** **PASSED** — `TSC=0`, `FINAL_BUILD_EXIT=0` (`7/7` Next.js 16.2.9 routes built cleanly).
- **Manual UI Acceptance Testing:** **PENDING** — Not yet executed by Product Owner against live runtime UI (§3 below).

---

## 3. Manual Acceptance Validation Guide *(Status: PENDING PO EXECUTION)*

> [!IMPORTANT]
> **Operational Data Hygiene Note:** Operational `teleco_db` already has active `2026-01-01` comparisons for `CLARO_FIJO`, `CW`, and `MOVISTAR_FIJO` (whereas `UFINET` has a `2026` IPC tariff `5.10%` configured and no active `2026-01-01` record), and `MAX(month_current)` across providers is `2026-10-01`. To keep `teleco_db` clean of test artifacts, Scenarios 1–3 should be executed against a staging clone (`teleco_db_staging`) OR, if tested in operational UI, stopped cleanly before completing irreversible calculations unless intended for real retention.

### Scenario 1 — December-to-January Crossover & IPC Guidance
- **Status:** **PENDING**
- **Preconditions:**
  - Frontend (`http://localhost:3000`) and Backend (`http://localhost:8000`) running.
  - At least one annual tariff configured for target year `2026` (verified present: `UFINET 2026 @ 5.10%`, `effective_from = 2026-01-01`).
  - Use `UFINET` (no active `2026-01-01` record in `teleco_db`) or test on staging clone (`CLARO_FIJO`/`CW`/`MOVISTAR_FIJO` will accurately return `409 DUPLICATE_ACTIVE_COMPARISON` if already active in `teleco_db`).
- **Exact Navigation Steps:**
  1. Navigate to **`Nueva Comparación`** (`/comparisons/new`).
  2. Step 1: Select provider **`Ufinet`**; enter title **`Validación Manual Ufinet Dic 2025 - Ene 2026`**; click **`Siguiente`**.
  3. Step 2: Select **`Mes Actual a Auditar`** → Year **`2026`**, Month **`Enero`**. Observe the automatically derived **`Mes Anterior`** box and crossover alert banner, then proceed to Step 3 review and submit.
- **Expected Result:**
  - UI automatically derives **`Mes Anterior = Diciembre 2025 (2025-12-01)`** strictly 1 calendar month before **`Enero 2026 (2026-01-01)`**.
  - Annual crossover alert appears cleanly notifying that Diciembre → Enero crosses annual tariff periods (IPC).
  - Step 2 `"Aplicar al nombre"` helper aligns title cleanly with selected period without any hardcoded `"2025"` default.
  - Future years (`> currentYear`) and future months are disabled/blocked.
  - Submitting persists a `BORRADOR` comparison (HTTP `201`) and writes a `COMPARISON_CREATED` entry in `comparison_logs`.
- **Failure Indicators:**
  - User can manually select non-consecutive months or future periods.
  - Crossover banner fails to appear for `Diciembre → Enero` OR triggers falsely for non-January months (e.g. `Marzo → Abril`).
  - HTTP `422` or `500` on valid `2025-12-01 → 2026-01-01`.
- **Evidence PO Should Capture:**
  - Screenshot of Step 2 showing derived `Diciembre 2025`, crossover IPC banner, and enabled submit preview; DevTools `POST /api/v1/comparisons` response payload (`month_previous: "2025-12-01"`, `month_current: "2026-01-01"`).

### Scenario 2 — Cross-Provider Workbook Upload Rejection (HTTP `422`)
- **Status:** **PENDING**
- **Preconditions:**
  - An active `BORRADOR` comparison for provider **`C&W`** (`CW`) with period `Marzo 2026 → Abril 2026` (or matching April cutoff).
  - Real test file from different provider on hand: `Doc reales para referencia/Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx`.
- **Exact Navigation Steps:**
  1. Open the **`C&W`** `BORRADOR` comparison detail page (`/comparisons/<id>`).
  2. Verify the Gestor Documental context banner displays **`Contexto esperado: C&W`** and **`Prefactura Mes Actual (Abril 2026)`**.
  3. Click **`Subir Archivo`** on the **`Prefactura Mes Actual`** slot and select `Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx`.
  4. Observe Browser DevTools Network response and UI notification toast.
- **Expected Result:**
  - Backend returns HTTP **`422 Unprocessable Content`** with structured JSON body:
    - `detail.error_code = "PROVIDER_MISMATCH"`
    - `detail.message = "El archivo corresponde al proveedor 'Claro Fijo', pero la comparación es de 'C&W'."`
  - UI renders a readable Spanish error toast (never `[object Object]`), slot badge remains **`Pendiente`** (`0 de 3 cargados`), and zero corrupted metadata/files are saved.
- **Failure Indicators:**
  - File is accepted (`201 Created`) because PRST contains `"cedido a Columbus"`.
  - Toast renders `[object Object]` or raw Python traceback.
  - Backend returns HTTP `500`.
- **Evidence PO Should Capture:**
  - Screenshot of error toast alongside `0 de 3 cargados` Gestor Documental state + DevTools Network response JSON showing `422` `PROVIDER_MISMATCH`.

### Scenario 3 — Reconciliation Execution & Immutable-Closure Confirmation Modal
- **Status:** **PENDING**
- **Preconditions:**
  - A `BORRADOR` comparison with **`3 de 3`** valid documents uploaded (`PREFACTURA_PREV`, `PREFACTURA_CURR`, `BACKUP_JD`) matching provider and period.
- **Exact Navigation Steps:**
  1. Open `/comparisons/<id>` where preparation diagnostic shows **`100%`** and **`Ejecutar Conciliación`** button is enabled in the top header.
  2. Click **`Ejecutar Conciliación`**.
  3. Inspect the modal dialog that opens before confirming (`Confirmar Ejecución y Cierre de Auditoría`).
  4. Either click **`Confirmar y Ejecutar`** *(staging/disposable environment)* to execute end-to-end, or click **`Cancelar`** *(if verifying modal only on operational environment)*.
- **Expected Result:**
  - Clicking **`Ejecutar Conciliación`** does **NOT** immediately dispatch `POST /calculate`.
  - In-app confirmation modal appears displaying: comparison name, provider label, full `Month YYYY` period (`formatPeriodRange`), **`3 de 3 documentos`**, and explicit warning that once completed the comparison becomes a closed, immutable historical record.
  - Clicking **`Cancelar`** aborts cleanly without firing `POST /calculate`.
  - Confirming triggers `POST /api/v1/comparisons/{id}/calculate`, updates status to `COMPLETADA`, locks uploads/recalculation (`Histórico Cerrado`), and preserves canonical backend movement labels inside `ComparisonServiceCard`.
- **Failure Indicators:**
  - Clicking **`Ejecutar Conciliación`** immediately runs calculation with zero confirmation dialog.
  - Modal shows wrong period/provider or missing immutability warning.
- **Evidence PO Should Capture:**
  - Screenshot of open confirmation modal + post-execution `COMPLETADA` header badge (`Histórico Cerrado`) and Network `POST /calculate` status `200`.

### Scenario 4 — Control Center Dashboard Aggregation (`dashboard-summary`)
- **Status:** **PENDING**
- **Preconditions:**
  - Backend connected to `teleco_db` (or representative populated database) and Browser DevTools Network tab open (filtered by `comparisons`).
- **Exact Navigation Steps:**
  1. Navigate directly to **`/`** (`Centro de Control`).
  2. Inspect every XHR/Fetch request issued during initial load in DevTools Network.
  3. Verify the 4 top KPI cards, Recent Activities table, Última Auditoría card, and click each KPI drawer (`Comparaciones`, `PASS`, `FAIL`, `Valor Auditado`).
- **Expected Result:**
  - Frontend issues **exactly 1** summary API request: `GET /api/v1/comparisons/dashboard-summary` (HTTP `200`).
  - Zero N+1 fan-out requests to `GET /api/v1/comparisons/{id}`.
  - Response payload contains no `_snapshot`, `_trace`, or row-level movement arrays (`marzo`/`abril` row lists).
  - Pre-archival live `teleco_db` KPIs match observed baseline: **`34`** active comparisons (`34 COMPLETADA`, `0 BORRADOR`), **`269`** service items (**`262 PASS`**, **`7 FAIL`**), **`4`** providers, **`17`** unique service categories, **`$262,170,138.05`** total contraprestación, **`$22.25`** reclaimable discrepancy sum. *(Note: counts will decrease cleanly if PO later archives the 4 legacy duplicate rows in §4.)*
- **Failure Indicators:**
  - Browser fires `GET /api/v1/comparisons/{id}` for each completed comparison (`34+` calls).
  - Dashboard KPIs show `0` or disagree with `dashboard-summary` aggregates.
- **Evidence PO Should Capture:**
  - DevTools Network waterfall screenshot showing single `200 GET /dashboard-summary` request (<1s) + screenshots of main KPI grid and opened PASS/FAIL drawers.

---

## 4. Seven-Record Legacy Duplicate Archival Proposal *(Read-Only — Pending PO Decision)*

> [!WARNING]
> **Strict No-Mutation Attestation:** All 7 records below remain **`is_deleted = False` (`COMPLETADA`)** in `teleco_db`. Zero archival or soft-delete action has been decided or executed automatically.

### 4.1 Complete Forensic Inventory (`Marzo 2026 → Abril 2026`)

#### Group 1 — `CLARO_FIJO` (`3` Active Records, Identical Results & Inputs)
*All 3 records share identical files (`BackUp JD 20260430.xlsx` `877,587 B`, `Claro Fijo marzo 2026.xlsx` `93,738 B`, `Claro Fijo abril 2026.xlsx` `94,274 B`, all present on disk), identical revalidation digest (`input_files_digest = 207b4fd5651e...`, `configuration_fingerprint = 3728a2a31491...`), `0` inventory snapshots, `9/9 PASS` services, Total Contraprestación `$8,252,458.48 COP`, Delta Real `$210,445.72 COP`, Delta Motor `$210,445.72 COP` (net gap `$0.00`), `_snapshot = None` (legacy v1.0.0).*

| Field | Record 1 (Candidate Canonical) | Record 2 (Candidate Duplicate A) | Record 3 (Candidate Duplicate B) |
| :--- | :--- | :--- | :--- |
| **Comparison ID** | `a86c4b70-b790-47c8-a314-9ba9b1a68dd9` | `4bd01c9c-7274-4547-b3a5-4a96cc43e498` | `e2f2bd44-50fe-43bd-ad84-ada6369aa041` |
| **Name** | `Comparacion Claro fijo marzo-abril 2026` | `Comparacion Claro fijo marzo-abril 2026` | `Caomparacion Claro fijo marzo abril 2026` *(typo)* |
| **Provider & Period** | `CLARO_FIJO` / `2026-03-01 → 2026-04-01` | `CLARO_FIJO` / `2026-03-01 → 2026-04-01` | `CLARO_FIJO` / `2026-03-01 → 2026-04-01` |
| **Lifecycle / Soft-Delete** | `COMPLETADA` / `is_deleted = False` | `COMPLETADA` / `is_deleted = False` | `COMPLETADA` / `is_deleted = False` |
| **Created / Completed** | `2026-07-11 09:40:25-05` / `2026-08-11 03:10:09-05` | `2026-07-11 12:01:06-05` / `2026-08-11 03:09:53-05` | `2026-07-13 11:56:11-05` / `2026-08-11 03:08:08-05` |
| **Files / Logs / Revals** | `3/3` on disk / `38` logs / `1` rev (`6ffff7a9`, `PASS/PASS`) | `3/3` on disk / `37` logs / `1` rev (`5ae73898`, `PASS/PASS`) | `3/3` on disk / `36` logs / `1` rev (`86db9e6e`, `PASS/PASS`) |
| **Financial Status & Totals** | `9/9 PASS` / `$8,252,458.48` / `$210,445.72` / `$0.00` gap | Identical | Identical |
| **Evidence Preserved?** | **Yes** (files + logs + rev #1 intact) | **Yes** (files + logs + rev #1 intact) | **Yes** (files + logs + rev #1 intact) |

- **Recommended Canonical Record & Rationale:** **`a86c4b70-b790-47c8-a314-9ba9b1a68dd9`** — earliest original creation (`2026-07-11 09:40:25-05`), clean spelling without typo (`Caomparacion...` in `e2f2bd44`), highest audit-log trail (`38`), and financially/cryptographically identical (`207b4fd5651e...`) to the other two copies.
- **Proposed PO Decision (Group 1):** *Approve soft-delete archival (`is_deleted = TRUE`) of `4bd01c9c-7274-4547-b3a5-4a96cc43e498` and `e2f2bd44-50fe-43bd-ad84-ada6369aa041`, preserving `a86c4b70-b790-47c8-a314-9ba9b1a68dd9` as active canonical and retaining all files/logs/revalidation rows untouched.*

---

#### Group 2 — `CW` (`2` Active Records, Identical Results & Inputs)
*Both records share identical files (`BackUp JD 20260430.xlsx` `877,587 B`, `C&W marzo 2026.xlsx` `112,363 B`, `C&W abril 2026.xlsx` `112,231 B`, all present on disk), identical revalidation digest (`input_files_digest = d9c5482bf992...`, `configuration_fingerprint = bad1f8d235b3...`), `0` inventory snapshots, `8/8 PASS` services, Total Contraprestación `$3,026,191.23 COP`, Delta Real `$787,748.41 COP`, Delta Motor `$787,748.44 COP` (net gap `-$0.03 COP`, `PASS` under R-004), `_snapshot = None`.*

| Field | Record 4 (Candidate Canonical) | Record 5 (Candidate Duplicate) |
| :--- | :--- | :--- |
| **Comparison ID** | `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330` | `546b3437-bcd1-4090-b88c-1573a70c5ac7` |
| **Name** | `Comparacion C&W marzo - abril 2026` | `Comparacion C&W marzo abril 2026` |
| **Provider & Period** | `CW` / `2026-03-01 → 2026-04-01` | `CW` / `2026-03-01 → 2026-04-01` |
| **Lifecycle / Soft-Delete** | `COMPLETADA` / `is_deleted = False` | `COMPLETADA` / `is_deleted = False` |
| **Created / Completed** | `2026-07-11 09:52:39-05` / `2026-08-11 03:10:04-05` | `2026-07-11 13:45:15-05` / `2026-08-11 03:09:33-05` |
| **Files / Logs / Revals** | `3/3` on disk / `48` logs / `1` rev (`5f1a2c09`, `PASS/PASS`) | `3/3` on disk / `56` logs / `1` rev (`dafdd4d7`, `PASS/PASS`) |
| **Financial Status & Totals** | `8/8 PASS` / `$3,026,191.23` / `$787,748.41` vs `$787,748.44` | Identical |
| **Evidence Preserved?** | **Yes** (files + logs + rev #1 intact) | **Yes** (files + logs + rev #1 intact) |

- **Recommended Canonical Record & Rationale:** **`0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330`** — earliest original creation (`2026-07-11 09:52:39-05`), standard hyphenated naming consistent with Movistar/Claro, identical input digest (`d9c5482bf992...`) and financial output (`$3,026,191.23` / `8/8 PASS`). *(Alternative: keep `546b3437` if PO prefers the larger 56-log run.)*
- **Proposed PO Decision (Group 2):** *Approve soft-delete archival (`is_deleted = TRUE`) of `546b3437-bcd1-4090-b88c-1573a70c5ac7`, preserving `0bd66ae9-3b6c-45c2-b63b-89ce0ffb4330` as active canonical and keeping all underlying files, logs, and revalidation rows intact.*

---

#### Group 3 — `MOVISTAR_FIJO` (`2` Active Records, Identical Results & Inputs)
*Both records share identical files (`BackUp JD 20260430.xlsx` `877,587 B`, `Movistar Fijo marzo 2026.xlsx` `47,485 B`, `Movistar Fijo abril 2026.xlsx` `47,681 B`, all present on disk), identical revalidation digest (`input_files_digest = e46382041f96...`, `configuration_fingerprint = f54c5fe37d87...`), `0` inventory snapshots, `8/8 PASS` services, Total Contraprestación `$13,251,350.16 COP`, Delta Real `-$209,514.96 COP`, Delta Motor `-$209,514.99 COP` (net gap `$0.03 COP`, `PASS` under R-004), `_snapshot = None`.*

| Field | Record 6 (Candidate Canonical) | Record 7 (Candidate Duplicate) |
| :--- | :--- | :--- |
| **Comparison ID** | `18b38a8f-139c-47d4-9ba2-5b038d1bb184` | `20d68f3f-3594-41eb-8905-d3a3cd09dca4` |
| **Name** | `Comparacion Movistar Fijo marzo-abril 2026` | `Comparacion Movistar Fijo marzo - abril 2026` |
| **Provider & Period** | `MOVISTAR_FIJO` / `2026-03-01 → 2026-04-01` | `MOVISTAR_FIJO` / `2026-03-01 → 2026-04-01` |
| **Lifecycle / Soft-Delete** | `COMPLETADA` / `is_deleted = False` | `COMPLETADA` / `is_deleted = False` |
| **Created / Completed** | `2026-07-11 12:07:28-05` / `2026-08-11 03:09:48-05` | `2026-07-11 15:31:42-05` / `2026-08-11 03:09:21-05` |
| **Files / Logs / Revals** | `3/3` on disk / `37` logs / `1` rev (`6ffcb026`, `PASS/PASS`) | `3/3` on disk / `40` logs / `1` rev (`c2a9e098`, `PASS/PASS`) |
| **Financial Status & Totals** | `8/8 PASS` / `$13,251,350.16` / `-$209,514.96` vs `-$209,514.99` | Identical |
| **Evidence Preserved?** | **Yes** (files + logs + rev #1 intact) | **Yes** (files + logs + rev #1 intact) |

- **Recommended Canonical Record & Rationale:** **`18b38a8f-139c-47d4-9ba2-5b038d1bb184`** — earliest original creation (`2026-07-11 12:07:28-05`), identical financial totals and file inputs (`e46382041f96...`) to `20d68f3f`.
- **Proposed PO Decision (Group 3):** *Approve soft-delete archival (`is_deleted = TRUE`) of `20d68f3f-3594-41eb-8905-d3a3cd09dca4`, preserving `18b38a8f-139c-47d4-9ba2-5b038d1bb184` as active canonical and retaining all underlying files/logs/revalidations intact.*

> **KPI Aggregation Impact Note:** Archiving the 4 duplicate rows reduces active comparisons from `34 → 30` and removes `$32,782,458.35 COP` (`2 × $8,252,458.48 + $3,026,191.23 + $13,251,350.16`) and `34` redundant `PASS` service rows from dashboard inflation while losing **zero** evidence (`uploaded_files`, `comparison_logs`, and `comparison_revalidations` remain linked and preserved on disk/DB via soft-delete).

---

## 5. Controlled Database Maintenance Runbook *(NOT EXECUTED ON `teleco_db`)*

### 5.1 Tested vs Pending Verification Boundary
- **Already Tested on Disposable PostgreSQL (`teleco_phase_f_migration_test` on `localhost:5433`):**
  - Full Alembic chain through `d4f1a2b3c901` (`upgrade head`, `NOT VALID` `CHECK` constraint rejection of `day != 1` and `month_previous >= month_current`, `downgrade c94e82f10b3a`, re-`upgrade head`) passed in `test_phase_f_disposable_migration.py`.
- **NOT Yet Executed Against Operational `teleco_db`:**
  - All 6 operational steps below (`0` DDL/DML run on `teleco_db`).

### 5.2 Sequential Operations Plan

#### Step 5.2.1 — Pre-Maintenance Backup & Restore Verification
- **Preconditions:** Application stopped / quiet maintenance window declared; `teleco_postgres` healthy on `localhost:5433`; baseline counts recorded (`53` comparisons, `50` revalidations, `143` uploaded files).
- **Expected Impact:** Zero downtime if taken prior to cutover; creates verified full physical recovery point (`~13 MB`).
- **Exact Commands:**
  ```powershell
  docker exec teleco_postgres pg_dump -U postgres -d teleco_db -F c -E UTF8 -f /tmp/teleco_db_pre_cutover.dump
  docker cp teleco_postgres:/tmp/teleco_db_pre_cutover.dump .\backups\teleco_db_pre_cutover.dump
  # Restore verification on temporary verify DB:
  docker exec teleco_postgres psql -U postgres -c "CREATE DATABASE teleco_restore_verify ENCODING 'UTF8' TEMPLATE template0;"
  docker exec teleco_postgres pg_restore -U postgres -d teleco_restore_verify /tmp/teleco_db_pre_cutover.dump
  ```
- **Validation Queries:**
  ```sql
  SELECT (SELECT count(*) FROM comparisons) AS comps,
         (SELECT count(*) FROM comparison_revalidations) AS revs,
         (SELECT count(*) FROM uploaded_files) AS files,
         (SELECT version_num FROM alembic_version) AS alembic_ver;
  -- Must return comps=53, revs=50, files=143, alembic_ver='c94e82f10b3a'
  ```
- **Rollback / Recovery:** Drop `teleco_restore_verify`; keep `teleco_db_pre_cutover.dump` offline in immutable backup storage.
- **Required Downtime:** `0 min` (verification only), then drop `teleco_restore_verify`.
- **Go / No-Go:** **NO-GO** for any subsequent maintenance step unless `pg_restore` succeeds with exact `53 / 50 / 143` parity and `0` errors.

#### Step 5.2.2 — `WIN1252 → UTF8` Encoding Cutover *(Optional Combined with Maintenance Window)*
- **Preconditions:** Step 5.2.1 passed; backend FastAPI server stopped (write freeze).
- **Expected Impact:** Recreates operational DB with `server_encoding = UTF8`, eliminating `WIN1252` character encoding drift for multi-byte UTF-8 audit descriptions/filenames.
- **Exact Commands:**
  ```powershell
  docker exec teleco_postgres psql -U postgres -c "CREATE DATABASE teleco_db_utf8 ENCODING 'UTF8' LC_COLLATE='C.UTF-8' LC_CTYPE='C.UTF-8' TEMPLATE template0;"
  docker exec teleco_postgres pg_restore -U postgres -d teleco_db_utf8 /tmp/teleco_db_pre_cutover.dump
  # Terminate active sessions & atomic rename swap during maintenance window:
  docker exec teleco_postgres psql -U postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('teleco_db','teleco_db_utf8') AND pid <> pg_backend_pid();"
  docker exec teleco_postgres psql -U postgres -c "ALTER DATABASE teleco_db RENAME TO teleco_db_win1252_bak;"
  docker exec teleco_postgres psql -U postgres -c "ALTER DATABASE teleco_db_utf8 RENAME TO teleco_db;"
  ```
- **Validation Queries:**
  ```sql
  SHOW server_encoding; -- Expected: UTF8
  SELECT id, results->'FIBRA OPTICA'->>'status', results->'FIBRA OPTICA'->>'resultado_final'
  FROM comparisons WHERE id = 'd710088d-b694-45ca-997e-f04a257662bb';
  -- Expected: ('d710088d-...', 'PASS', '233036.01')
  ```
- **Rollback / Recovery:** Rename `teleco_db → teleco_db_failed_utf8` and `teleco_db_win1252_bak → teleco_db`.
- **Required Downtime:** `5–10 min`.
- **Go / No-Go:** Any `pg_restore` error or row/hash mismatch triggers immediate **NO-GO** and database rename rollback.

#### Step 5.2.3 — Apply Alembic Migration `d4f1a2b3c901` (`teleco_db`)
- **Preconditions:** Step 5.2.1 (and 5.2.2 if combined) verified; `alembic_version = c94e82f10b3a`.
- **Expected Impact:** Adds 5 composite/partial lookup indexes and 2 forward-enforced `NOT VALID` `CHECK` constraints (`ck_comparisons_period_day_one`, `ck_comparisons_period_order`) without touching historical rows.
- **Exact Commands:**
  ```powershell
  Push-Location backend
  .\.venv\Scripts\python.exe -m alembic upgrade head
  Pop-Location
  ```
- **Validation Queries:**
  ```sql
  SELECT version_num FROM alembic_version; -- Expected: d4f1a2b3c901
  SELECT conname, convalidated FROM pg_constraint WHERE conrelid = 'comparisons'::regclass AND conname LIKE 'ck_comparisons_period%';
  ```
- **Rollback / Recovery:** `.\.venv\Scripts\python.exe -m alembic downgrade c94e82f10b3a`.
- **Required Downtime:** `< 1 min` (metadata locks).
- **Go / No-Go:** `alembic upgrade head` must exit `0`; `alembic_version = d4f1a2b3c901`.

#### Step 5.2.4 — Convert `comparisons.results` from `JSON` to `JSONB`
- **Preconditions:** UTF8 encoding confirmed (Step 5.2.2) + pre-migration dump verified + FastAPI stopped.
- **Expected Impact:** Rewrites `comparisons.results` column storage to binary `JSONB` for faster key/path indexing (`results->'FIBRA OPTICA'`), matching `comparison_revalidations.recalculated_results` (`jsonb`).
- **Exact Commands:**
  ```sql
  -- Execute via an explicit PO-approved Alembic migration or controlled transaction:
  BEGIN;
  ALTER TABLE comparisons ALTER COLUMN results TYPE jsonb USING results::jsonb;
  COMMIT;
  ```
- **Validation Queries:**
  ```sql
  SELECT data_type FROM information_schema.columns WHERE table_name = 'comparisons' AND column_name = 'results'; -- Expected: jsonb
  SELECT count(*), sum((results->'FIBRA OPTICA'->>'resultado_final')::numeric) FROM comparisons WHERE id = 'd710088d-b694-45ca-997e-f04a257662bb'; -- Expected: 1, 233036.01
  ```
- **Rollback / Recovery:** `ALTER TABLE comparisons ALTER COLUMN results TYPE json USING results::json;` or restore dump from Step 5.2.1.
- **Required Downtime:** `1–2 min` (`13 MB` table rewrite).
- **Go / No-Go:** Confirm `results` key structure & numeric equivalence before opening traffic.

#### Step 5.2.5 — PO-Approved Duplicate Archival (Soft-Delete Only)
- **Preconditions:** Explicit signed PO selection for each of the 3 groups in §4 (must keep canonical rows `a86c4b70`, `0bd66ae9`, `18b38a8f` or PO-chosen alternatives active, and soft-delete only the 4 superseded copies).
- **Expected Impact:** Marks `is_deleted = true, deleted_at = NOW()` on the 4 chosen duplicate `comparisons` rows and writes an explanatory audit row into `comparison_logs`; zero physical row deletions (`uploaded_files` & `comparison_revalidations` untouched).
- **Exact Commands:**
  ```sql
  BEGIN;
  UPDATE comparisons
  SET is_deleted = true, deleted_at = NOW()
  WHERE id IN (
    '4bd01c9c-7274-4547-b3a5-4a96cc43e498',
    'e2f2bd44-50fe-43bd-ad84-ada6369aa041',
    '546b3437-bcd1-4090-b88c-1573a70c5ac7',
    '20d68f3f-3594-41eb-8905-d3a3cd09dca4'
  ) AND is_deleted = false;
  -- Insert corresponding audit rows in comparison_logs documenting PO authorization.
  COMMIT;
  ```
- **Validation Queries:**
  ```sql
  SELECT provider, month_previous, month_current, count(*)
  FROM comparisons WHERE is_deleted = false
  GROUP BY provider, month_previous, month_current HAVING count(*) > 1;
  -- Expected: 0 rows
  ```
- **Rollback / Recovery:** Restore `is_deleted = false, deleted_at = NULL` inside rollback transaction or from dump.
- **Required Downtime:** `< 1 min`.
- **Go / No-Go:** Must return **exact** `4` updated rows and **0** remaining active duplicate groups.

#### Step 5.2.6 — Create Partial Unique Index `uq_comparisons_active_provider_period`
- **Preconditions:** Step 5.2.5 returned `0` active duplicates (`Go` verified).
- **Expected Impact:** Enforces one active `(provider, month_previous, month_current)` comparison globally at PostgreSQL level while still permitting historical soft-deleted rows and re-creation after soft-delete of drafts.
- **Exact Commands:**
  ```sql
  CREATE UNIQUE INDEX CONCURRENTLY uq_comparisons_active_provider_period
  ON comparisons (provider, month_previous, month_current)
  WHERE is_deleted = false;
  ```
- **Validation Queries:**
  ```sql
  SELECT indexdef FROM pg_indexes WHERE tablename = 'comparisons' AND indexname = 'uq_comparisons_active_provider_period';
  ```
- **Rollback / Recovery:** `DROP INDEX CONCURRENTLY IF EXISTS uq_comparisons_active_provider_period;`.
- **Required Downtime:** `0 min` (`CONCURRENTLY`).
- **Go / No-Go:** Index build completes cleanly with zero duplicate-key errors and `pg_index.indisvalid = true`.

---

## 6. Production Infrastructure Readiness Checklist

| Control Area | Code-Enforced Status | Infrastructure / Deployment Action Required *(Currently Unconfigured)* |
| :--- | :--- | :--- |
| **HTTPS / TLS** | Not enforced in FastAPI code (terminated upstream) | Provision TLS 1.2+/1.3 certificates (ACM / Let's Encrypt / internal PKI) and redirect HTTP → HTTPS. |
| **HSTS (`Strict-Transport-Security`)** | Intentionally omitted in HTTP app middleware to avoid breaking local HTTP dev | Enable `Strict-Transport-Security: max-age=31536000; includeSubDomains` at reverse proxy once HTTPS is verified. |
| **Reverse Proxy** | Security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `no-store`) enforced in `main.py` | Deploy Nginx / Caddy / ALB fronting Next.js (`:3000`) & FastAPI (`:8000`) with `client_max_body_size 55M`. |
| **WAF & Rate Limiting** | Streaming `50 MB` upload & `250 MB` ZIP guards in backend | Enable edge WAF rules + per-IP rate limiting on `/api/v1/comparisons/*/files`, `/calculate`, and `/inventory/import`. |
| **CORS Production Origins** | Enforced in `settings.py` (`validate_runtime_security` rejects `*` / empty outside dev) | Set `ALLOWED_ORIGINS=["https://<production-domain>"]` via environment secrets. |
| **Production Secrets** | `settings.validate_runtime_security()` rejects `DEBUG=True` & default `postgres:postgres@` credentials outside dev | Provision least-privilege PostgreSQL user/password and inject `DATABASE_URL` via Secret Manager / encrypted `.env`. |
| **Database Network Isolation** | `localhost:5433` in local Docker setup | Restrict PostgreSQL port (`5432`/`5433`) to private VPC/subnet & application security group only; disable public binding. |
| **Firewall & Least-Privilege Access** | OS path confinement on `uploaded_files` downloads & staging uploads | Run containers/services as non-root OS accounts with minimal filesystem permissions (`uploaded_files` RW only). |
| **Backups & Restoration Drills** | Verified dump/restore commands in §5.2.1 | Automate encrypted daily PostgreSQL snapshots + `uploaded_files/` volume backups with scheduled quarterly restore drills. |
| **Logging & Monitoring** | Structured server logs + masked 500/health error responses in `main.py` / `health.py` | Configure centralized log shipping, `/health` synthetic uptime probe, 5xx alert thresholds, and disk space alerts (`uploaded_files/`). |

---

## 7. Remaining Risks & Open Decisions Requiring Product Owner Input

1. **Product Owner Manual QA Execution:** Four core functional flows (§3) require analyst/PO sign-off in a running UI session.
2. **Legacy Duplicate Canonical Selection:** Three duplicate groups (`7` records total in §4) need explicit PO sign-off before soft-deletion during maintenance.
3. **Database Cutover Window:** `teleco_db` remains on `WIN1252`, `alembic=c94e82f10b3a`, and `results JSON` until a formal maintenance window executes §5.
4. **Future Phase D2 (Authentication & RBAC):** Remains deferred (`ANALYST`, `AUDITOR`, `ADMIN` over OIDC/OAuth 2.0) — system currently operates in local unauthenticated workspace mode as directed.

---

## 8. Final Readiness Classification

- **`CODE CERTIFIED`** — Complete across Workstream 0 and Phases A, B, C, D1, E, F, and G (`252 passed, 3 skipped` backend pytest; `10/10` Vitest/RTL tests; `tsc` & `next build` exit `0`; protected calculation rules and `teleco_db` untouched).
- **`OPERATIONAL VALIDATION PENDING`** — Four manual acceptance scenarios (§3) awaiting Product Owner execution and evidence capture.
- **`DATABASE CUTOVER PENDING`** — Legacy duplicate archival (§4), Alembic `d4f1a2b3c901`, `WIN1252 → UTF8`, `JSON → JSONB`, and `uq_comparisons_active_provider_period` awaiting authorized maintenance window (§5).
- **`PRODUCTION INFRASTRUCTURE PENDING`** — TLS/HSTS, reverse proxy, WAF/rate limiting, production CORS/secrets, DB network firewall, backup automation, and monitoring unconfigured (§6).
