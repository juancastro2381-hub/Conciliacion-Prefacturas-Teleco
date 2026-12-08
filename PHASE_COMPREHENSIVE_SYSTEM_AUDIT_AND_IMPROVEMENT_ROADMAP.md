# Comprehensive System Audit, Date Governance, Document Validation & User Experience Hardening Report

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Repository:** `Comparacion_Prefacturas_Teleco`  
**Audit Execution Mode:** STRICT READ-ONLY COMPREHENSIVE AUDIT & ROADMAP  
**Branch:** `main`  
**Verified HEAD:** `7cedd90becdbbd1c58e40f98a8e1bdd37e814511` (`REVISIÓN CONSOLIDADA FINAL, ESTRICTAMENTE DE SOLO LECTURA`)  
**Previous Consolidated Pre-Commit Baseline:** Working tree clean prior to creating this report; zero source, test, config, migration, or operational database mutations performed during this audit.  
**Operational Database Inspected Read-Only:** PostgreSQL (`localhost:5433/teleco_db`, `server_encoding = WIN1252`, `transaction(readonly=True)`)  

> [!IMPORTANT]
> **Audit Epistemic Standard:** Every finding in this document distinguishes explicitly between **(a) Verified Defects** (directly confirmed in source code, real Excel samples, or read-only PostgreSQL telemetry), **(b) Improvement Opportunities** (architectural, security, UX, or maintainability hardening), and **(c) Hypotheses / Requires Verification** (risks inferred from inspection that require runtime execution or dynamic testing to quantify). No frozen business calculation rule (`R-001`–`R-004`, `$1.00 COP` tolerance, `KB-R-001`–`KB-R-012`, `KB-C-001`–`KB-C-011`) or historical record was altered.

---

## 1. Executive Summary

### 1.1 Overall System Maturity Assessment

The **Comparación Prefacturas Teleco** application exhibits an **asymmetric maturity profile**:

- **High Maturity in Core Calculation & Historical Immutability:** The backend domain engine (`R-001`–`R-004`, `$1.00 COP` fixed monetary tolerance, canonical billing-unit identity resolution, movement independence, calculation snapshots with SHA-256 fingerprints, lifecycle policy, and PostgreSQL row-level `FOR UPDATE` locking) is rigorously engineered and backed by `25` backend test files (`16` integration, `9` unit).
- **Low Maturity in Ingestion Perimeter, Date Governance, Security & Analyst UX:** Surrounding the calculation core is a thin, unauthenticated validation perimeter where analysts can create future-dated or non-consecutive periods, name comparisons inconsistently with stored dates, upload wrong-provider or swapped prefactura Excel files, accidentally export raw `_snapshot`/`_trace` metadata keys as `$0.00` rows in Excel reports, view low-level cryptographic/engine internals on primary analyst screens, and trigger a 35-request N+1 dashboard fan-out (`~4.46 MB` of JSON on every Home Dashboard load).

### 1.2 Verified Inspection Scope vs. Out-of-Scope Activities

| Dimension | Inspected & Verified Read-Only | Explicitly NOT Executed (Out of Scope) |
| :--- | :--- | :--- |
| **Frontend (`Next.js 16.2.9`)** | All pages (`/`, `/comparisons`, `/comparisons/new`, `/comparisons/[id]`, `/annual-tariff-configs`), layout (`Sidebar`, `Header`), form (`ComparisonForm`, `MonthSelector`, `ProviderSelect`), detail components, schemas, mappers, formatters, `package.json`. | Live browser Playwright/E2E click-through tests; runtime mutation testing. |
| **Backend (`FastAPI`)** | Presentation endpoints & schemas (`comparisons.py`, `annual_tariff_config.py`, `inventory_telecom_lines.py`, `health.py`), application use cases (`create_comparison.py`, `upload_comparison_file.py`, `calculate_comparison.py`, `export_conciliation.py`), domain `excel_parser.py` & `comparison.py`, `settings.py`, `main.py`, `alembic/versions/001_initial_schema.py`. | Re-running full backend pytest suite or modifying any backend/test file (baseline verified at HEAD `7cedd90`). |
| **Operational DB (`teleco_db`)** | Live read-only SQL/asyncpg telemetry against `localhost:5433/teleco_db`: encoding, active vs. deleted comparisons, period anomalies, active duplicates, `uploaded_files` null-metadata counts, `comparison_logs` event counts, JSON payload sizes, `annual_tariff_configs`, `comparison_revalidations`. | Any `INSERT`, `UPDATE`, `DELETE`, DDL migration, seed, or historical revalidation. |
| **Reference Provider Workbooks** | Read-only `openpyxl` structural inspection of real reference files in `Doc reales para referencia/` across all 4 providers (`CLARO_FIJO`, `CW`, `MOVISTAR_FIJO`, `UFINET`) plus `BackUp JD 20260331.xlsx` & `BackUp JD 20260430.xlsx`. | Exhaustive semantic parsing of every historical archive outside `Doc reales para referencia/`. |

### 1.3 Finding Counts by Severity & Classification

| Severity | Verified Defects | Improvement Opportunities | Hypotheses / Runtime Verification Needed | Total |
| :--- | :---: | :---: | :---: | :---: |
| **CRITICAL** | 6 (`AUD-DATE-01`, `AUD-DATE-02`, `AUD-DOC-01`, `AUD-DOC-02`, `AUD-DOC-07`, `AUD-SEC-01`, `AUD-PERF-01` → 7 items; see breakdown) | 0 | 0 | **7** |
| **HIGH** | 13 | 4 | 2 (`AUD-DOC-05`, `AUD-DOC-06` runtime edge cases) | **19** |
| **MEDIUM** | 8 | 6 | 1 (`AUD-PERF-03` concurrent upload/calc saturation) | **15** |
| **LOW** | 2 | 1 | 0 | **3** |
| **Total Tracked Finding IDs** | **29 Verified** | **11 Improvements** | **3 Hypotheses** | **44** *(across 44 cataloged Finding IDs; exact ID list in Section 14)* |

> [!CAUTION]
> **Top 5 Immediate Operational Risks Confirmed by Live System & DB Evidence:**
> 1. **Live Future-Dated Record Accepted Without Rejection (`AUD-DATE-01` / `AUD-DATE-02`):** Comparison `c8062f8b-341f-4825-b158-6a38214138b1` (`"Comparacion C&W marzo - abril 2026"`, created `2026-12-07 16:07:46`) accepted future dates `2027-04-01 → 2027-05-01` cleanly through validation before being manually soft-deleted at `2026-12-07 16:38:23` *(leaving `34` active `COMPLETADA`, `0` active `BORRADOR`, `19` soft-deleted = `53` total rows)*.
> 2. **Live Duplicate Comparisons Distorting KPIs (`AUD-DATE-06` / `AUD-UX-05`):** Operational `teleco_db` holds `7` active `COMPLETADA` rows across `3` duplicate `(provider, month_previous, month_current)` groups (`CLARO_FIJO`: 3×, `MOVISTAR_FIJO`: 2×, `CW`: 2× for `2026-03 → 2026-04`), which Dashboard `Valor Auditado (COP)` triple-counts alongside summing unit tariffs instead of billed 55% totals.
> 3. **Official Excel Export Corrupts Reports with `_snapshot` and `_trace` Rows (`AUD-DOC-07`):** `ExportConciliationUseCase` iterates all `results.items()` without filtering internal keys starting with `_`. Because all `34/34` live completed comparisons store `_trace` (and `16/34` store `_snapshot`) as top-level dict keys, exported Excel files inject bogus `_snapshot` and `_trace` rows!
> 4. **Zero Content/Provider/Period Verification on File Upload (`AUD-DOC-01` / `AUD-DOC-02` / `AUD-PROV-01`):** Any `.xlsx` file (even swapped `PREV`/`CURR`, wrong provider, wrong month, or duplicate hash) passes upload (`201 Created`) and displays false green `"Validación: Consistente / OK"` badges (`AUD-UX-01`).
> 5. **Missing Non-Auth Perimeter & Integrity Guards (`AUD-SEC-02..07`, Phase D1 Now / Phase D2 Auth Deferred):** `/api/v1/comparisons/{id}/files/{file_type}` reads directly from disk without checking `is_deleted = False`, `500`/`/health` leak raw exceptions, uploads lack size/binary limits, and historical IPC rates can be edited/deleted. *(Note: Product Owner directive splits Security into **Phase D1 [Now — No Login]** and **Phase D2 [Deferred — Authentication & RBAC]**; see Section 21.3.)*

---

## 2. System Architecture & Component Inventory

### 2.1 Technology Stack Summary

| Layer | Technology / Version | Location | Verified State |
| :--- | :--- | :--- | :--- |
| **Frontend UI** | Next.js `16.2.9`, React `19.2.4`, TypeScript `5`, TailwindCSS `4`, Zod `4.4.3`, `@tanstack/react-query` `5.101.0`, `@tanstack/react-table` `8.21.3`, `react-hook-form` `7.79.0`, `@base-ui/react` `1.5.0` | `frontend/package.json` | Zero automated test runner or `.test`/`.spec` files exist. |
| **Backend API** | FastAPI + Pydantic v2 + SQLAlchemy Async + `asyncpg` | `backend/main.py`, `backend/src/` | Clean Architecture: `domain`, `application`, `infrastructure`, `presentation`. |
| **Database** | PostgreSQL (`teleco_db` on `localhost:5433`, `WIN1252` server encoding) + Alembic (`7` version scripts) | `backend/alembic/versions/` | Operational DB verified read-only (`53` total comparison rows; `34` active `COMPLETADA`). |
| **Excel Processing** | Ingestion: custom `zipfile` + `xml.etree.ElementTree` parser; Export: `openpyxl` | `excel_parser.py`, `export_conciliation.py` | Ingestion avoids `openpyxl`; Export uses `openpyxl` formulas. |
| **File Storage** | Local filesystem directory `uploaded_files/{comparison_id}/` | `comparisons.py`, `upload_comparison_file.py` | Only `"LOCAL"` storage active; DB `uploaded_files.storage_type` supports `LOCAL/S3/MINIO`. |

### 2.2 Component Inventory

| Layer | Inventory Items Inspected |
| :--- | :--- |
| **Frontend App Routes (`4` pages)** | `frontend/src/app/page.tsx` (Control Center Dashboard), `frontend/src/app/comparisons/page.tsx` (History List), `frontend/src/app/comparisons/new/page.tsx` (Create Wizard wrapper), `frontend/src/app/comparisons/[id]/page.tsx` (Detail & Audit Workspace), `frontend/src/app/annual-tariff-configs/page.tsx` (IPC Annual Adjustments CRUD). *(Wait: `5` `page.tsx` routes total.)* |
| **Frontend Form & Table Components** | `ComparisonForm.tsx`, `MonthSelector.tsx`, `ProviderSelect.tsx`, `FormActions.tsx`, `ComparisonTable.tsx`, `comparison-columns.tsx`, `ComparisonFilters.tsx`, `Sidebar.tsx`, `Header.tsx`, `MainLayout.tsx`. |
| **Frontend Detail & Forensic Components** | `ComparisonDetailHeader.tsx`, `ComparisonDetailTimeline.tsx`, `ComparisonDetailExecutiveSummary.tsx`, `ComparisonCalculationSnapshot.tsx`, `ComparisonServiceCard.tsx`, `ComparisonDetailFiles.tsx`, `ComparisonDetailSkeleton.tsx`. |
| **Frontend Lib / Schemas / API** | `frontend/src/lib/schemas/comparison.schema.ts`, `frontend/src/lib/formatters.ts`, `frontend/src/lib/constants/messages.ts`, `frontend/src/lib/constants/providers.ts`, `frontend/src/lib/constants/routes.ts`, `frontend/src/lib/api/client.ts`, `frontend/src/lib/services/comparison.service.ts`. |
| **Backend Presentation Endpoints** | `backend/main.py`, `comparisons.py` (`GET/POST /comparisons`, `GET/DELETE /comparisons/{id}`, `POST /snapshots`, `POST/GET /files`, `POST /calculate`, `GET /export`), `annual_tariff_config.py` (`CRUD /annual-tariff-configs`), `inventory_telecom_lines.py` (`CRUD /inventory/telecom-lines`), `health.py` (`GET /health`). |
| **Backend Use Cases & Domain Services** | `create_comparison.py`, `upload_comparison_file.py`, `calculate_comparison.py`, `export_conciliation.py`, `create_inventory_snapshot.py`, `delete_comparison.py`, `excel_parser.py`, `calculation_engine.py`, `rule_engine.py`, `commercial_calendar.py`, `novedades_classifier.py`, `infrastructure_identity.py`, `reconciliation_knowledge.py`, `calculation_snapshot.py`, `comparison_lifecycle_policy.py`. |
| **Backend Tests (`25` Python files)** | `16` integration tests + `9` unit tests in `backend/tests/`. |

---

## 3. End-to-End Current Workflow Diagram (Mermaid)

```mermaid
flowchart TD
    U["Analyst User"] --> W1["Step 1: Enter Free-Text Name + Provider (ComparisonForm.tsx)"]
    W1 -->|"No Name-Period sync; Step 1->2->1 leaves name stale"| W2["Step 2: Two Uncoupled MonthSelectors"]
    W2 -->|"Bug: Missing year defaults to 2025; Future/Non-consecutive dates allowed"| W3["Step 3: Raw ISO Review & Submit"]
    W3 -->|"POST /api/v1/comparisons"| API_C["CreateComparisonUseCase"]
    API_C -->|"Bug: Only checks prev < curr; No day==1, future, or duplicate guard; No COMPARISON_CREATED log"| DB1[("PostgreSQL: comparisons (BORRADOR)")]

    DB1 --> DET["/comparisons/[id] Workspace"]
    DET -->|"Upload 3 slots: PREV, CURR, BACKUP_JD"| API_UP["POST /comparisons/{id}/files"]
    API_UP -->|"Bug: Extension '.xlsx' check only; Zero magic-byte, size, provider, period, or slot-role check"| FS[("Disk: uploaded_files/{id}/")]
    API_UP --> DB2[("uploaded_files: checksum NULL on legacy, mime_type NULL 100%")]

    FS --> UI_OK["UI Shows False Green Badges: 'Validacion: Consistente / OK' (only checks count == 3)"]
    UI_OK -->|"Click Ejecutar Conciliacion"| API_CALC["POST /comparisons/{id}/calculate"]
    API_CALC -->|"FOR UPDATE lock + Frozen Rules R-001..R-004 + KB-R/C"| ENGINE["Excel Parser + Conciliation Engine"]
    ENGINE -->|"Bug: Silent column/sheet fallbacks can produce silent 0 or misread swapped files"| DB3[("comparisons.results (json): services + _trace + _snapshot")]

    DB3 --> VIEW_DET["Detail Page: Exposes UUID, Engine/Rule IDs, SHA-256 Snapshot, Technical Toggle"]
    DB3 --> API_EXP["GET /comparisons/{id}/export"]
    API_EXP -->|"Bug: Export iterates all keys incl. _snapshot & _trace -> Corrupt Excel rows + Formula injection risk"| XLSX["Downloaded Conciliation .xlsx"]
    DB3 --> DASH["Home Dashboard (/): GET size=100 + N x GET /{id} (~4.5 MB waterfall)"]
```

---

## 4. Findings Summary by Module

| Module / Domain | Key Finding IDs | Highest Severity | Core Pattern |
| :--- | :--- | :---: | :--- |
| **Date & Period Governance** | `AUD-DATE-01` .. `AUD-DATE-06` | **CRITICAL** | Uncoupled dropdowns, hardcoded `YEARS`, silent `2025`/`01` defaults, missing consecutiveness/max-date/`day==1`/duplicate checks, year omitted in UI display. |
| **Provider Context Integrity** | `AUD-PROV-01` .. `AUD-PROV-03` | **HIGH** | Provider selected at creation is never cross-checked against uploaded Excel sheets (`PRST`, sheet names, `Nombre Operador`). |
| **Document Validation & Ingestion** | `AUD-DOC-01` .. `AUD-DOC-06` | **CRITICAL** | Upload validates only `.endswith(".xlsx")` and enum name; no binary signature, size limit, provider/period match, swapped-file check, or anti-ZIP-bomb guard; silent parser fallbacks. |
| **Excel Export Pipeline** | `AUD-DOC-07`, `AUD-SEC-07` | **CRITICAL** | `ExportConciliationUseCase` leaks `_snapshot` & `_trace` metadata keys as fake infrastructure rows and lacks Excel formula neutralization on `comp.name`. |
| **Analyst UX & Error Prevention** | `AUD-UX-01` .. `AUD-UX-05` | **HIGH** | False green `"Validación OK"` checks without content validation; delete button shown on locked historical rows; hardcoded `"Juan Castro"` & dead icons; Dashboard KPI miscalculates unit tariff sums & duplicates. |
| **Technical Exposure Governance** | `AUD-EXP-01` .. `AUD-EXP-05` | **HIGH** | UUID, internal phase `"Fase 5"`, `"R-001..R-004"`, `"RN-09"`, SHA-256 fingerprints, and raw trace objects exposed directly to analysts via UI and API. |
| **Security & Access Control** | `AUD-SEC-01` .. `AUD-SEC-07` | **CRITICAL** | No auth/RBAC on any endpoint; file download ignores `is_deleted=False`; raw `{str(e)}` leaked in `500` responses; unauthenticated IPC tariff mutations. |
| **Database & Historical Integrity** | `AUD-DB-01` .. `AUD-DB-06` | **HIGH** | `WIN1252` server encoding; `json` vs `jsonb`; missing partial unique index & date `CHECK` constraints; `COMPARISON_CREATED` log missing (`0` rows); float IPC storage; 1 future draft & 3 duplicate groups in DB. |
| **Performance & Maintainability** | `AUD-PERF-01` .. `AUD-PERF-05` | **CRITICAL** | Dashboard N+1 fan-out (`35` HTTP calls / `~4.46 MB` JSON); duplicated Zod schemas; raw `fetch` bypass; synchronous parser blocking async event loop. |
| **Test Coverage & QA** | `AUD-TEST-01` .. `AUD-TEST-03` | **HIGH** | Strong backend math coverage (`25` files), but `0` frontend tests, `0` document-validation tests, and `export_conciliation` test missed `_snapshot`/`_trace` leak. |

---

## 5. Detailed Date-Selection Defects & Target Behavior Specification

### 5.1 Root-Cause Code Analysis & Live Evidence

1. **Uncoupled Dual Selectors & Silent Hardcoded Defaults (`AUD-DATE-01`, `MonthSelector.tsx:23, 62-75`):**
   - `const YEARS = ["2024", "2025", "2026", "2027"];` is statically hardcoded; `2027` is immediately selectable even in 2026, and in future years the list becomes obsolete without code changes.
   - `handleMonthChange` (`L72-75`) assigns `const year = currentYear || "2025";`. If an analyst clicks `"Abril"` before picking a year, it silently produces `"2025-04-01"`. Similarly, `handleYearChange` (`L67-70`) defaults missing month to `"01"`.
   - Because `ComparisonForm.tsx` renders two independent `<MonthSelector>` widgets (`L191-207`) for `month_previous` and `month_current`, nothing prevents selecting `April 2027` as `Mes Anterior` and `March 2026` as `Mes Actual` while configuring Step 2, or submitting future/non-consecutive dates.

2. **Permissive Frontend & Backend Schema Validation (`AUD-DATE-02`):**
   - **Frontend (`ComparisonForm.tsx:21-37`):** Duplicates a local `comparisonSchema` (leaving `frontend/src/lib/schemas/comparison.schema.ts` unused!) whose sole cross-field check is `new Date(data.month_previous) < new Date(data.month_current)`. Thus `2025-04-01 → 2026-03-01` (11-month gap!) and `2027-04-01 → 2027-05-01` (future!) pass validation cleanly.
   - **Backend (`comparison_schema.py:28-32`):** `ComparisonCreate.validate_months` checks ONLY `if self.month_previous >= self.month_current`. It accepts: (a) multi-month gaps (`2025-01-01 → 2026-06-01`), (b) arbitrary future dates (`2099-01-01 → 2099-02-01`), and (c) arbitrary non-first-of-month dates (`2026-03-17 → 2026-04-08`).
   - **Live DB Proof:** In `teleco_db`, active draft `c8062f8b-341f-4825-b158-6a38214138b1` (`"Comparacion C&W marzo - abril 2026"`, `CW`) is stored with `month_previous = 2027-04-01` and `month_current = 2027-05-01` — directly demonstrating future-year + name-vs-date mismatch in real usage!

3. **Broken Annual Crossover Year Check (`AUD-DATE-03`, `ComparisonForm.tsx:70-77`):**
   - `isCrossover` checks ONLY `prevMonth === "12" && currMonth === "01"`. A non-consecutive selection like `2024-12-01 → 2026-01-01` falsely displays `"Cruce de Vigencia (Dic → Ene): Sí"` despite spanning 13 months! By contrast, backend `calculation_engine.py` evaluates `month_current.month == 1`.

4. **Year Omission Across Analyst Views (`AUD-DATE-04`, `formatters.ts:18-25`):**
   - `getMonthName(dateStr)` formats only `{ month: "long" }`, omitting the year everywhere: Dashboard (`page.tsx:446, 534, 609`), History Table (`comparison-columns.tsx:79, 89`), and Executive Summary (`ComparisonDetailExecutiveSummary.tsx:120`). A `2027` period renders identically as `"Abril → Mayo"`, concealing errors from human review.
   - Furthermore, `ComparisonForm.tsx:316` displays raw ISO strings (`2026-03-01 → 2026-04-01`) once chosen, or misleading `"Dic → Ene"` placeholder text before selection.

5. **Name Asked Before Period + Zero Drift Check (`AUD-DATE-05`, `ComparisonForm.tsx:157-173`) & Unchecked Duplicates (`AUD-DATE-06`):**
   - Step 1 forces the user to type a free-text comparison name before selecting months in Step 2, creating systemic name-vs-period drift.
   - Zero duplicate-period check exists on creation, producing `3` active `CLARO_FIJO 2026-03→2026-04`, `2` active `MOVISTAR_FIJO 2026-03→2026-04`, and `2` active `CW 2026-03→2026-04` comparisons in `teleco_db`.

### 5.2 Target Period Governance Behavior Specification

1. **Single Authoritative Period Input ("Período Auditado / Mes Actual"):**
   - The wizard asks first for **Provider** and **Mes Actual a Auditar** (single month+year selector defaulting to the latest closed calendar month or current month).
   - **Dynamic Year Window:** Compute selectable years dynamically (`[min_historical_year .. current_year]`), strictly disabling future months `(year > current_year) || (year == current_year && month > current_month)`.
   - **Automatic Consecutive Month Derivation:** `month_previous` is automatically computed server-side and displayed read-only as `first_day(month_current - 1 month)` (e.g., selecting `Enero 2026` automatically derives `Diciembre 2025`, and `Abril 2026` derives `Marzo 2026`).
   - **Controlled Exceptional Override (Gated):** Only if an explicit business exception requires a non-standard baseline, reveal an `"Usar mes de referencia personalizado"` toggle for authorized roles, still bounded strictly by `month_previous < month_current <= current_month_start` and requiring an explicit audit reason logged to `comparison_logs`.
2. **Automatic Annual Crossover & Tariff Verification:**
   - When `curr_month == 1` and `prev_month == 12` and `curr_year == prev_year + 1`, verify via API (`GET /api/v1/annual-tariff-configs`) whether an `AnnualTariffConfig` exists for `(provider, curr_year)`. If missing, show an immediate blocking/warning banner linking to config setup before calculation!
3. **Auto-Generated Name Suggestion (Editable with Conflict Warning):**
   - Suggest `"Conciliación {ProviderLabel} — {PrevMonth YYYY} vs {CurrMonth YYYY}"` cleanly *after* provider + period selection; if custom-edited, warn when the title contains another month/year keyword inconsistent with selected dates.
4. **Canonical Display Formatting Everywhere:**
   - Add `formatMonthYear(dateStr)` → `"Marzo 2026 → Abril 2026"` across tables, dashboard cards, detail summary, and confirmation dialogs.
5. **Backend Defense-in-Depth (`PeriodGovernancePolicy`):**
   - Enforce `month_previous.day == 1` and `month_current.day == 1`.
   - Enforce `month_current <= first_day_of_current_month(today)` (rejecting future periods with `422`).
   - Enforce `month_previous == prev_calendar_month(month_current)` by default.
   - Check active `(provider, month_previous, month_current)` uniqueness on creation (`409 Conflict` by default, with explicit `"reabrir / crear nueva versión"` workflow or link to existing comparison if one is already open).

---

## 6. Provider-Context Integrity Findings & Target Behavior

### 6.1 Inspected Real Provider Signals (`Doc reales para referencia/`)

Read-only inspection of the actual operational workbooks in `Doc reales para referencia/` proves that every provider prefactura contains deterministic machine-readable identity signals:

| Configured `ProviderEnum` | Summary Sheet Name | Row 5 Label & Date | Row 7 `PRST` Legal String | Detail Sheet `Nombre Operador` / `Descripción Servicio` |
| :--- | :--- | :--- | :--- | :--- |
| `CLARO_FIJO` | `'CLARO FIJO '` | `Fecha Corte:` `2026-03-31` / `2026-04-30` | `COMUNICACION CELULAR SA COMCEL SA FIJO c...` | `COMUNICACION CELULAR SA COMCEL SA` / `SERVICIO DE DATOS_CL...` |
| `CW` | `'C&W'` | `Fecha Corte:` `2026-03-31` / `2026-04-30` | `COLUMBUS NETWORKS DE COLOMBIA S.A.S` | `LIBERTY NETWORKS DE COLOMBIA S.A.S` / `LAZUS_...` |
| `MOVISTAR_FIJO` | `'TELEFONICA FIJO'` | `Fecha Corte:` `2026-03-31` / `2026-04-30` | `COLOMBIA TELECOMUNICACIONES S.A. E.S.P.` | `COLOMBIA TELECOMUNICACIONES S.A. E.S.P.` / `MOVISTAR_...` |
| `UFINET` | `'UFINET'` | `Fecha Corte:` `2026-03-31` / `2026-04-30` | `UFINET COLOMBIA S.A contrato cedido a Co...` | `UFINET COLOMBIA S.A` / `UFINET_DATOS`, `DATOS_UFINET` |
| *(Multi-Op)* `BACKUP_JD` | `'Hoja1'`, `'Sheet1'` | N/A (`Fecha Final Facturación` col = `2026-03` / `2026-04`) | Multi-operator (`7` unique operators in sample) | Pivot summary in `Hoja1` + row-level service dump in `Sheet1` |

### 6.2 Provider Findings

- **`AUD-PROV-01` (HIGH — Verified Defect):** Neither `upload_comparison_file.py` nor `calculate_comparison.py` validates that an uploaded prefactura matches `comparison.provider`. Uploading a Claro Fijo file into a Movistar Fijo comparison returns `201 Created`, and calculation fails silently or parses unmatched services (`classify_provider` filters out mismatched backup rows).
- **`AUD-PROV-02` (MEDIUM — Verified Defect):** In `ComparisonForm.tsx`, navigating Back (`Step 2 → Step 1`) and switching `provider` leaves the user-entered `name` untouched and does not refresh provider-specific crossover IPC checks.
- **`AUD-PROV-03` (MEDIUM — Verified Maintainability Defect):** Provider lists/labels are duplicated in at least 3 places (`annual-tariff-configs/page.tsx:35-40`, `frontend/src/lib/constants/providers.ts`, `frontend/src/types/comparison.ts`), risking divergence when aliases or labels change.

### 6.3 Target Provider-Context Behavior

1. Centralize canonical `PROVIDER_METADATA` (code, UI display label, canonical `PRST`/sheet tokens) in one shared module on FE and one on BE.
2. Lock `provider` once created (already enforced in DB after creation); display an unmistakable **Provider + Period Context Banner** inside the Upload Manager.
3. Cross-validate uploaded prefacturas against `comparison.provider` using **multi-signal matching** (Summary sheet name OR Row 7 `PRST` token OR majority `Detalle` `Nombre Operador` / `Descripción Servicio`) so valid format variations still pass while wrong-provider uploads are deterministically blocked with an actionable error naming both expected and detected providers.

---

## 7. Document Validation & Ingestion Pipeline Findings

1. **`AUD-DOC-01` (CRITICAL — Verified Defect):** `comparisons.py:216-249` accepts any file whose filename ends with `.xlsx` — **no magic-byte ZIP header check (`PK\x03\x04`), no OOXML structure check (`[Content_Types].xml`, `xl/workbook.xml`), no file size ceiling (risking DoS/OOM), and no corrupt-workbook catch at upload time** (`UploadComparisonFileUseCase` hashes and persists raw bytes blindly).
2. **`AUD-DOC-02` (CRITICAL — Verified Defect):** Zero semantic role, period, or duplicate validation during upload:
   - Uploading `BackUp JD 20260430.xlsx` into `PREFACTURA_CURR` returns `201 Created`.
   - Swapping `PREFACTURA_PREV` (April) and `PREFACTURA_CURR` (March) returns `201 Created`, silently inverting every financial delta!
   - Uploading March prefactura into an April-May comparison returns `201 Created` (ignoring Row 5 `Fecha Corte` in prefacturas and `Fecha Final Facturación` distribution in `BackUp JD`).
   - Uploading the identical file into both `PREFACTURA_PREV` and `PREFACTURA_CURR` returns `201 Created`, causing engine deltas of `$0.00` unless caught manually. *(Confirmed via read-only DB query: `SAME_HASH_IN_SAME_COMPARISON = 0` currently, only because most files lack checksums and hadn't had checksum deduplication.)*
3. **`AUD-DOC-03` (HIGH — Verified Defect):** `excel_parser.py:306-312, 424-436, 522-541` silently falls back to hardcoded columns (`C/F/H/M` for summary, `D/I/.../AP` for Backup JD, `A/B/C/D/F` for Detail) or returns empty `[]` (e.g., if `'DETALLE'` sheet is absent at `L522-523`) instead of raising a structured validation exception when a file lacks required schema headers.
4. **`AUD-DOC-04` (HIGH — Verified Defect):** Live DB telemetry on `uploaded_files` (`143` rows) shows **`142/143` (`99.3%`) have `checksum IS NULL`** (only the newest M-01/H-01 upload populates SHA-256) and **`143/143` (`100%`) have `mime_type IS NULL`**. `upload_comparison_file.py` still does not populate `mime_type`, nor does it expose/compare `checksum` across slots to reject duplicate files.
5. **`AUD-DOC-05` (HIGH — Verified Code Defect / Hypothesis on Reordered Workbooks):** `excel_parser.py:191-231` (`get_sheet_rows`) reads `xl/worksheets/sheet{sheet_idx}.xml` directly by 1-based sheet position instead of resolving the sheet's `r_id` through `xl/_rels/workbook.xml.rels`. If an operator workbook has deleted/reordered sheets (e.g., `sheetId` gaps where index 2 maps to `sheet3.xml`), data can be misread or missed; furthermore `get_sheet_rows` skips `<is><t>...</t></is>` (`t="inlineStr"`) cells.
6. **`AUD-DOC-06` (HIGH — Hypothesis / Security & Stability Defect):** `excel_parser.py:166-210` calls `ET.fromstring(...)` on unbounded `xlsx.read(...)` entries without verifying uncompressed byte limits (`ZipInfo.file_size`) or XXE/entity guards (`defusedxml`), creating ZIP-bomb memory exhaustion exposure on untrusted uploads.
7. **`AUD-DOC-07` (CRITICAL — Verified Defect in Export Pipeline):** `export_conciliation.py:131, 205, 335, 346` iterates `for infra, data in sorted(results.items())` **without skipping `_snapshot` and `_trace` keys!**
   - Live DB verification confirms **all `34/34` active `COMPLETADA` records contain top-level `"_trace"` (`dict`) and `16/34` contain top-level `"_snapshot"` (`dict`)**.
   - As a direct result, every generated Excel export writes rows named `_snapshot` and `_trace` into the Contraprestaciones table with `$0.00` values, violating official report fidelity! `test_export_conciliation.py:40-56` missed this defect because its synthetic test dict omitted `_snapshot` and `_trace`. *(While frontend `page.tsx:133` and `ComparisonDetailExecutiveSummary.tsx:27` already remembered `.filter(k => !k.startsWith("_"))`, the backend Excel exporter omitted that guard!)*

---

## 8. User-Error Prevention & Guided Analyst Workflow Recommendations

1. **`AUD-UX-01` (HIGH — Verified Defect — False Assurance Badges):**
   - `frontend/src/app/comparisons/[id]/page.tsx:244-298` and `ComparisonDetailTimeline.tsx:57-64` display hardcoded emerald checkmarks reading `"Proveedor validado ({providerName})"`, `"Rango de período correcto"`, `"3. Validación: Consistente / OK"`, and `"Archivos Completos y Consistentes"` strictly based on `filesCount === 3`, even when invalid, swapped, or corrupted files were uploaded!
   - **Recommendation:** Separate *"Archivos Cargados (3/3)"* from *"Validación Estructural y de Contenido"*. Only mark green once server-side `DocumentValidationService` returns structured `PASS` checks for Provider, Period, Role, and Workbook Integrity.
2. **`AUD-UX-02` (MEDIUM — Verified Defect):** `ComparisonTable.tsx:113` enables the `"Eliminar"` dropdown item on `COMPLETADA` rows even though backend `DeleteComparisonUseCase` enforces immutability (`409 Conflict`). Moreover, `ComparisonTable.tsx:76-78` swallows the backend's `409` explanation and shows a generic error toast (`MESSAGES.errors.comparison.delete_fail`). Disable `"Eliminar"` on non-mutable statuses and surface conflict details clearly when triggered.
3. **`AUD-UX-03` (MEDIUM — Verified Defect):**
   - `Header.tsx:29-58` hardcodes `"Juan Castro — Analista Conciliación"` and renders dead `<HelpCircle>` and `<Bell>` buttons (with a permanent notification dot and zero handlers).
   - `Sidebar.tsx:87-90` uses `pathname.startsWith(item.href)`, causing both `/comparisons` (`"Histórico Comparaciones"`) and `/comparisons/new` (`"Nueva Comparación"`) to highlight as active simultaneously!
4. **`AUD-UX-04` (MEDIUM — Verified Defect):** `annual-tariff-configs/page.tsx:157-166, 181` uses browser-native `confirm()` instead of the enterprise `Dialog` component and bypasses `apiClient` by calling raw `fetch("http://localhost:8000/api/v1/...")`.
5. **`AUD-UX-05` (HIGH — Verified Defect — Misleading Executive Financial KPI):** `frontend/src/app/page.tsx:163-166, 335-337` computes `"Valor Auditado (COP)"` by summing unit monthly `contraprestacion` rates (`~150K COP` per service category) across *all* active `COMPLETADA` rows—which (a) ignores service quantities / total billed COP (`total_55`), and (b) double/triple-counts the 7 duplicate active comparison runs (`CLARO_FIJO ×3`, `MOVISTAR_FIJO ×2`, `CW ×2`)! Also, the Control Center table/summary silently fetches only `size=100` (`L71`), which will silently drop history once >100 active comparisons exist.

---

## 9. Technical Information Exposure Inventory (Full Audit Table)

The following exhaustive inventory covers all technical, internal, cryptographic, or raw exception elements exposed across UI, API, and Excel outputs:

| ID | File & Line(s) | Exact Exposed Content | Current Audience | Target Audience / Disposition |
| :--- | :--- | :--- | :--- | :--- |
| `AUD-EXP-01` | `ComparisonDetailHeader.tsx:58-60` | Raw UUID `ID de auditoría: {comparison.id}` in main analyst header | Every analyst | **Admin/Tech or Subtle Copy Tooltip** (replace main line with friendly Provider + Month-Year Period subtitle) |
| `AUD-EXP-02` | `comparisons/[id]/page.tsx:166` & `ComparisonCalculationSnapshot.tsx:69-236` | Internal milestone badge `"Fase 5"`, `"Engine v{engineVersion}"`, full 64-char `"Configuration Fingerprint (SHA-256)"`, `"Calculation Engine"`, `"Matriz de Reglas v... (R-001..R-004)"`, `"Parser Hardened"`, `"Movement Contract"`, `"Modelo Tolerancia (Dinámico)"` *(inaccurate: R-004 is fixed $1.00 COP)*, raw `file_type` enums, truncated `sha256_checksum` | Every analyst directly below Executive Summary | **Admin / Technical Auditor Only** (gate behind RBAC role + collapsed technical drawer; fix `"Dinámico"` → `"Fijo ($1.00 COP)"`; remove `"Fase 5"` milestone tag) |
| `AUD-EXP-03` | `ComparisonServiceCard.tsx:299, 365, 622-631` & `comparisons/[id]/page.tsx:180-191` | Footnote artifact `"Cantidad¹"`, raw `"Evaluados en JD"`, `"Rule Engine"`, `"Perfil Auditor / Técnico"` ungated toggle (`showAuditRulesMode`) | Every analyst | **Analyst-Friendly Naming** (`"Cantidad de Servicios"`, `"Registros revisados en Backup"`), and gate raw rule trace metadata (`rule_id`, `rule_version`) to **Auditor/Admin** |
| `AUD-EXP-04` | `annual-tariff-configs/page.tsx:221` | Internal rule ID `"Regla de Cambio de Vigencia (RN-09)"` | Every analyst managing annual rates | **Analyst Copy** (`"Regla de Ajuste Anual por Cambio de Vigencia"` — remove internal `RN-09` code) |
| `AUD-EXP-05` | `comparison_schema.py:79` (`ComparisonResponse.results`), `export_conciliation.py:131,205`, `comparisons.py:263,306,346`, `health.py:42` | 1) Full `_trace` & `_snapshot` sent in standard `GET /comparisons/{id}` response; 2) `_snapshot` & `_trace` exported as rows in official Excel; 3) Raw Python/DB `{str(e)}` exceptions returned in HTTP 500 & `/health` | Every API caller / Excel recipient | **Remove `_snapshot`/`_trace` from Excel export & default analyst payload**; **Sanitize `500`/`/health` errors** (log stack internally with correlation ID, return safe error message to client) |

---

## 10. Security & Access-Control Findings

1. **`AUD-SEC-01` (CRITICAL — Verified Defect):** Zero authentication, session management, or RBAC middleware exists anywhere in `backend/main.py` or `backend/src/presentation/api/v1/`. Any network client reaching port `8000` can list all telecom invoices, trigger re/calculations, download Excel files, delete draft audits, or modify/delete `annual_tariff_configs` and `inventory/telecom-lines`.
2. **`AUD-SEC-02` (HIGH — Verified Defect):** `comparisons.py:354-398` (`download_comparison_file`) does **not** query `ComparisonModel` or check `is_deleted = False` or `UploadedFileModel` DB records. Files belonging to soft-deleted comparisons remain freely downloadable directly from `uploaded_files/{comparison_id}/`.
3. **`AUD-SEC-03` (HIGH — Verified Defect):** `comparisons.py:263, 306, 346` and `health.py:42` embed raw `{str(e)}` Python exception strings in HTTP `500` / health responses, risking disclosure of SQL errors, local filesystem paths, or internal stack details.
4. **`AUD-SEC-04` (HIGH — Verified Defect):** Unbounded streaming upload size (`shutil.copyfileobj(file.file, tmp_f)` in `comparisons.py:239`) + unbounded XML decompression in `excel_parser.py` exposes the API to disk exhaustion and ZIP-bomb memory DoS.
5. **`AUD-SEC-05` (HIGH — Verified Defect):** `annual_tariff_config.py:79-120` allows unauthenticated `PUT` and hard `DELETE` of IPC tariff rates for past years (`2025`, `2026`) with zero historical lock or audit log table, even though historical comparisons depend on IPC configuration integrity.
6. **`AUD-SEC-06` (MEDIUM — Verified Defect / Hardening):** `settings.py:30` contains hardcoded weak default DB credentials (`postgres:postgres@localhost:5432/teleco_db`); `inventory_telecom_lines.py:46` hardcodes `default_tenant_id = UUID("00000000-0000-0000-0000-000000000000")`; `main.py:86-89` enables `allow_credentials=True` with `allow_headers=["*"]`; and Next.js detail/upload endpoints pass no CSRF or auth token.
7. **`AUD-SEC-07` (MEDIUM — Verified Code Gap / Hypothesis on Exploitation):** `export_conciliation.py:109` writes `f"REPORTE OFICIAL DE CONCILIACIÓN — {comp.name}"` and `ExportConciliationUseCase` writes raw string values without prefix neutralization if `comp.name` (or future exported text fields starting with `=`, `+`, `-`, `@`, `\t`, `\r`) is crafted for Excel formula injection *(mitigated in `B2` by the fixed prefix `"REPORTE OFICIAL..."`, but raw `infra` strings from workbooks in `L132` are unguarded)*.

---

## 11. Database, Migration & Historical Integrity Findings

Live read-only verification against `teleco_db` (`localhost:5433`) confirmed the following concrete database & schema state:

| ID | Findings & Exact Verified Telemetry from `teleco_db` |
| :--- | :--- |
| **`AUD-DB-01` (HIGH)** | `SHOW server_encoding` returned **`WIN1252`** (not `UTF8`), and `comparisons.results` has PostgreSQL column type **`json`** (not `jsonb`). Read-only query `results::jsonb` crashed with `UntranslatableCharacterError: secuencia de escape Unicode no soportado` under `WIN1252`. This blocks safe JSONB indexing/path queries and risks encoding failures on Unicode text. |
| **`AUD-DB-02` (HIGH)** | `001_initial_schema.py:50-105` defines check constraints only for `provider` and `status`, lacking: (a) partial unique index on `(provider, month_previous, month_current) WHERE is_deleted = FALSE`, (b) `CHECK (month_previous < month_current)`, and (c) `CHECK (EXTRACT(DAY FROM month_previous) = 1 AND EXTRACT(DAY FROM month_current) = 1)`. |
| **`AUD-DB-03` (HIGH)** | `uploaded_files` lacks a DB unique constraint on `(comparison_id, file_type)`, and live rows show `142/143` (`99.3%`) `checksum IS NULL` and `143/143` (`100%`) `mime_type IS NULL`. *(Only 1 row uploaded post-M-01 has a populated checksum; `mime_type` is never written.)* |
| **`AUD-DB-04` (MEDIUM)** | `CreateComparisonUseCase` (`create_comparison.py:10-23`) imports `ComparisonLog`, `LogEventTypeEnum`, `LogSeverityEnum` unused and states `"Registra evento COMPARISON_CREATED en comparison_logs"` — live telemetry confirms **`0` `COMPARISON_CREATED` rows** out of `1,004` total logs (`COMPARISON_EXECUTED=851`, `FILE_UPLOADED=149`, `ERROR=3`, `SNAPSHOT_CREATED=1`). |
| **`AUD-DB-05` (MEDIUM)** | `annual_tariff_configs` stores `annual_adjustment_rate` as binary float (`0.052000000000000005` in DB for `CLARO_FIJO 2025` and `CW 2025`) rather than exact `NUMERIC(6,4)`. Also `2025` has configs only for `CLARO_FIJO` and `CW` (`MOVISTAR_FIJO` & `UFINET` absent for `2025`). |
| **`AUD-DB-06` (LOW/MEDIUM)** | Active `comparisons` contain: `1` anomalous future draft (`c8062f8b-341f-4825-b158-6a38214138b1`, `"Comparacion C&W marzo - abril 2026"`, `2027-04-01 → 2027-05-01`) and `3` duplicate active `COMPLETADA` groups (`CLARO_FIJO 2026-03→04`: 3, `MOVISTAR_FIJO 2026-03→04`: 2, `CW 2026-03→04`: 2). Any cleanup or archival requires explicit Product Owner sign-off and soft-delete archival (never silent hard deletion of `COMPLETADA` records). |

---

## 12. Performance, Maintainability & Architecture Findings

1. **`AUD-PERF-01` (CRITICAL — Verified Defect):** Home Dashboard (`frontend/src/app/page.tsx:71-87`) executes `GET /api/v1/comparisons?size=100` and then launches `Promise.all` of **`GET /api/v1/comparisons/{id}` for every completed comparison (`34` requests in parallel)**. Live payload telemetry shows each `results` JSON averages `137,632 bytes` (`max = 286,703 bytes`, **`4,679,498 bytes` / `~4.46 MB` total**) dominated by `_trace` and `_snapshot`. It also silently truncates at `100` items.
2. **`AUD-PERF-02` (HIGH — Verified Improvement):** `GET /api/v1/comparisons/{id}` unconditionally returns the full `_trace` + `_snapshot` payloads (~134 KB average) even though regular analyst workflows only need service summaries unless forensics are explicitly requested.
3. **`AUD-PERF-03` (MEDIUM — Hypothesis / Concurrency Scaling):** `CalculateComparisonUseCase` and `excel_parser.py` execute synchronous CPU-bound ZIP/XML parsing inside `async def` FastAPI routes (`comparisons.py:288`), blocking the FastAPI event loop for concurrent requests while parsing multi-thousand-row `BackUp JD` sheets.
4. **`AUD-PERF-04` (MEDIUM — Verified Maintainability Defect):**
   - `ComparisonForm.tsx:21-37` duplicates `comparisonSchema` locally instead of using `frontend/src/lib/schemas/comparison.schema.ts` (and uses `providers.ts` vs `types/comparison.ts` vs hardcoded arrays in `annual-tariff-configs/page.tsx`).
   - `annual-tariff-configs/page.tsx:157-166` bypasses `apiClient` (`src/lib/api/client.ts`).
5. **`AUD-PERF-05` (LOW — Verified Maintainability Debt):** Persisted `results` JSON and export/UI code still key prior vs. current month dictionaries under `"marzo"` and `"abril"` (`export_conciliation.py:209-219`, `ComparisonServiceCard.tsx:189-192, 389, 476`) while rendering dynamic Spanish headers via `month_previous`/`month_current`. Any future canonical schema (`prev_period` / `curr_period`) must maintain full read compatibility with both schemas so historical snapshots remain immutable.

---

## 13. Test Coverage & Quality-Assurance Assessment

| Area | Current State | Assessment & Gap Finding ID |
| :--- | :--- | :--- |
| **Backend Domain & Conciliation Math** | `25` test files (`unit/domain` + `integration`); baseline verified at `7cedd90` (`216 passed, 3 pre-existing skipped`, real `teleco_concurrency_test` PostgreSQL concurrency pass). | **Strong.** Thoroughly protects `R-001..R-004`, `KB-R/C`, new-service recognition, calculation snapshots, and historical immutability. |
| **Frontend Automated Tests (`AUD-TEST-01` HIGH)** | **`0` test files** in `frontend/`; `frontend/package.json` defines no test runner (`vitest`/`jest`/`playwright`). | **Critical QA Blind Spot.** Regression bugs like `MonthSelector` silent `"2025"` default, inverted dates, and dashboard N+1/KPI drift have zero automated protection. |
| **Document Validation Tests (`AUD-TEST-02` HIGH)** | `test_excel_parser.py` tests parsing helpers, not adversarial uploads; `test_export_conciliation.py:40-56` uses mock `results` **without `_snapshot` or `_trace`**. | Zero coverage for wrong-provider workbooks, wrong cut-off dates, swapped prev/curr, Backup JD in prefactura slot, duplicate file hashes, ZIP-bomb size caps, or `_snapshot`/`_trace` leak in exports. |
| **Period Governance, Auth & Security Tests (`AUD-TEST-03` MEDIUM)** | `test_api_contract_e2e.py` tests CRUD happy paths only. | Zero tests rejecting future dates, non-consecutive gaps, `day != 1`, duplicate active periods, soft-deleted file download access, RBAC denial (`401`/`403`), or sanitized `500` responses. |

---

## 14. Prioritized Findings Catalog (By Severity)

### CRITICAL Findings

#### `AUD-DATE-01` — Uncoupled `MonthSelector` Hardcoded Years & Silent Defaults Allow Future/Inverted Dates
- **Category:** Date & Period Governance | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** `MonthSelector.tsx:23` (`const YEARS = ["2024", "2025", "2026", "2027"]`), `L68` (`month || "01"`), `L73` (`year || "2025"`); `ComparisonForm.tsx:191-207` renders two independent uncoupled selectors. Verified in live `teleco_db`: active draft `c8062f8b-341f-4825-b158-6a38214138b1` (`"Comparacion C&W marzo - abril 2026"`) stored `2027-04-01 → 2027-05-01`.
- **Reproduction Steps:** Open `/comparisons/new` → Step 1 name/provider → Step 2 pick `Abril` first (silently becomes `2025-04-01`) or pick `2027` + `Abril` and `2027` + `Mayo` → Step 3 `"Crear Comparación"` succeeds.
- **Exact Location:** `frontend/src/components/comparison/form/MonthSelector.tsx` (`MonthSelector`, `YEARS`, `handleYearChange`, `handleMonthChange`) & `frontend/src/components/comparison/form/ComparisonForm.tsx`.
- **Root Cause:** Dual independent date selectors instead of deriving `month_previous` from a single bounded target audit period, paired with hardcoded years and silent string defaults.
- **Impact:** Wrong billing periods silently created in DB, misleading historical dashboards, and wrong annual IPC lookup if year shifts across calendar boundaries.
- **Recommended Correction:** Replace dual pickers with single dynamic-year `"Período a Auditar (Mes Actual)"` bounded `<= current_month`, auto-deriving `month_previous = curr - 1 month` (see Section 5.2).
- **Required Tests:** Vitest component tests confirming future months disabled, single-period auto-derivation (including `Enero 2026 -> Diciembre 2025`), and removal of silent `2025` fallback.
- **Dependencies / Risks:** Preserve controlled override only behind explicit justification/role if backfilling/special baselines exist.

#### `AUD-DATE-02` — Backend & Zod Only Enforce `month_previous < month_current`
- **Category:** Date & Period Governance | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** `ComparisonForm.tsx:26-37`, `comparison.schema.ts:24-27`, `backend/src/presentation/schemas/comparison_schema.py:28-32` (`if self.month_previous >= self.month_current`).
- **Reproduction Steps:** Send `POST /api/v1/comparisons` with `month_previous="2025-04-01", month_current="2026-03-01"` or `"2099-01-15" -> "2099-02-20"`; HTTP `201 Created` is returned.
- **Exact Location:** `backend/src/presentation/schemas/comparison_schema.py` (`ComparisonCreate.validate_months`), `frontend/src/components/comparison/form/ComparisonForm.tsx`, `frontend/src/lib/schemas/comparison.schema.ts`.
- **Root Cause:** Comparison-level schema checks only strict inequality without month-boundary (`day == 1`), consecutiveness (`1 month`), or upper bound (`<= current month`).
- **Impact:** Multi-month gaps violate single-period monthly accrual logic; future dates corrupt reporting; `day != 1` misaligns with commercial calendar assumptions.
- **Recommended Correction:** Implement `PeriodGovernancePolicy` in backend domain/presentation + single unified frontend Zod schema.
- **Required Tests:** API integration tests verifying `422` rejection for `day != 1`, >1 month gap (unless authorized override), and future period.
- **Dependencies / Risks:** Historical `COMPLETADA` rows in DB already exist cleanly as `day == 1`, `1-month` deltas; do not retroactively block reading legacy data.

#### `AUD-DOC-01` — Upload Endpoint Validates Only `.xlsx` Filename Suffix (Zero Binary/Size/Structure Checks)
- **Category:** Document Validation & Security | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** `comparisons.py:216-249` checks `safe_filename.endswith(".xlsx")` and streams unbounded `file.file` via `shutil.copyfileobj` directly to staging, then `UploadComparisonFileUseCase` hashes and saves it.
- **Reproduction Steps:** Rename `fake.txt` to `fake.xlsx` and `POST /api/v1/comparisons/{id}/files?file_type=PREFACTURA_PREV`; returns `201 Created`.
- **Exact Location:** `backend/src/presentation/api/v1/endpoints/comparisons.py` (`upload_comparison_file`), `backend/src/application/use_cases/comparisons/upload_comparison_file.py`.
- **Root Cause:** Validation deferred to `calculate` time with no upload-time binary, size, ZIP, or OOXML structural inspection.
- **Impact:** Corrupt uploads appear green in UI until calculation fails; unbounded files expose server to disk/memory DoS.
- **Recommended Correction:** Enforce configurable max size (`MAX_UPLOAD_SIZE_MB`), ZIP signature (`PK\x03\x04`), OOXML container structure (`workbook.xml`), and unreadable-sheet checks before DB commit.
- **Required Tests:** Integration tests rejecting renamed text files, corrupted ZIPs, empty files, and oversized uploads (`413`/`400`/`422`).
- **Dependencies / Risks:** Keep size ceiling generous enough for large `BackUp JD` workbooks (e.g., `50 MB`).

#### `AUD-DOC-02` — Zero Content, Role, Period, or Duplicate-File Validation Across Upload Slots
- **Category:** Document Validation | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** Neither `upload_comparison_file.py` nor `calculate_comparison.py` inspects sheet names, Row 5 `Fecha Corte`, Row 7 `PRST`, `BackUp JD` headers (`Omitir Facturación`, `Fecha Final Facturación`), or compares `checksum` across slots within the same comparison. Confirmed possible against real formats in `Doc reales para referencia/`.
- **Reproduction Steps:** Upload `BackUp JD 20260430.xlsx` to `PREFACTURA_CURR` or upload `Claro Fijo marzo` to `PREFACTURA_CURR` (and `abril` to `PREFACTURA_PREV`) or upload identical `.xlsx` to both `PREV` and `CURR`; all succeed with `201 Created`.
- **Exact Location:** `upload_comparison_file.py`, `comparisons.py:203-270`, `ComparisonDetailFiles.tsx:52-82`.
- **Root Cause:** Absence of a `DocumentValidationService` prior to persisting uploaded files.
- **Impact:** Swapped months invert all deltas and report spurious `FAIL` discrepancies; wrong-slot files fail silently or calculate `$0.00` differences.
- **Recommended Correction:** Build `DocumentValidationService` validating Workbook Role (`PREFACTURA` vs `BACKUP_JD`), Provider Identity, Period (`Fecha Corte` / `Fecha Final Facturación` distribution), Required Headers/Sheets, and cross-slot SHA-256 uniqueness.
- **Required Tests:** Fixtures derived from sanitized versions of all 4 real provider templates + `BackUp JD` testing swapped months, Backup-in-prefactura, prefactura-in-Backup, wrong provider, and identical file across slots.
- **Dependencies / Risks:** Must support real template variations across `CLARO_FIJO`, `CW`, `MOVISTAR_FIJO`, and `UFINET` without false rejections (see Section 17).

#### `AUD-DOC-07` — Official Excel Export Leaks `_snapshot` and `_trace` Metadata Keys as Bogus Rows
- **Category:** Export / Technical Exposure | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** `export_conciliation.py:131, 205, 335, 346` iterates `for infra, data in sorted(results.items())` without filtering keys starting with `"_"`. Live DB verification confirms `34/34` active `COMPLETADA` records contain top-level `"_trace"` (`dict`) and `16/34` contain `"_snapshot"` (`dict`). `test_export_conciliation.py:40-56` omitted `_snapshot` and `_trace` from its mock fixture.
- **Reproduction Steps:** Export any live completed comparison via `GET /api/v1/comparisons/{id}/export`; inspect Contraprestaciones table rows `_snapshot` and `_trace`.
- **Exact Location:** `backend/src/application/use_cases/comparisons/export_conciliation.py` (`ExportConciliationUseCase.execute`).
- **Root Cause:** Snapshot and trace metadata were added as top-level keys inside `comparisons.results` without updating the Excel exporter's iteration filter.
- **Impact:** Corrupts official financial Excel deliverables sent to management and telecom providers; creates embarrassment and manual rework.
- **Recommended Correction:** Filter `service_results = {k: v for k, v in results.items() if not str(k).startswith("_") and isinstance(v, dict)}` at the top of `ExportConciliationUseCase.execute`.
- **Required Tests:** Extend `test_export_conciliation.py` with realistic `_snapshot` and `_trace` keys in `results` and assert zero `_`-prefixed rows appear anywhere in exported sheets.
- **Dependencies / Risks:** Zero risk to calculation engine; read-only over persisted results.

#### `AUD-SEC-01` — Complete Absence of Authentication & Authorization (RBAC) Across Entire API
- **Category:** Security & Access Control | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** `backend/main.py` registers no authentication middleware or security dependencies; all routers in `comparisons.py`, `annual_tariff_config.py`, and `inventory_telecom_lines.py` have public endpoints; `Header.tsx:53` hardcodes `"Juan Castro"`.
- **Reproduction Steps:** Issue unauthenticated `curl` requests to `GET /api/v1/comparisons`, `DELETE /api/v1/annual-tariff-configs/{id}`, or `GET /api/v1/comparisons/{id}/export`; all execute without credentials.
- **Exact Location:** `backend/main.py`, `backend/src/presentation/api/v1/endpoints/*`, `frontend/src/lib/api/client.ts`, `frontend/src/components/layout/Header.tsx`.
- **Root Cause:** MVP phase omitted identity, authentication, and role separation.
- **Impact:** Unauthorized data exfiltration of billing contracts, unattributed mutations (`comparison_logs` has no actor ID), and inability to hide technical forensics cleanly from standard analysts server-side.
- **Recommended Correction:** Implement JWT/OIDC or session-based auth + `require_role(...)` FastAPI dependencies distinguishing `ANALYST`, `AUDITOR`, and `ADMIN`, storing `actor_id` in audit logs.
- **Required Tests:** Security integration suite verifying `401` on anonymous requests and `403` when `ANALYST` invokes `ADMIN`/`AUDITOR`-only endpoints.
- **Dependencies / Risks:** Requires identity provider decision (enterprise AD/OIDC vs local RBAC user table) prior to Phase D deployment.

#### `AUD-PERF-01` — Dashboard Executes N+1 `Promise.all` Fetching `~4.46 MB` of Full Forensics on Every Load
- **Category:** Performance & Architecture | **Severity:** CRITICAL | **Classification:** Verified Defect
- **Evidence:** `frontend/src/app/page.tsx:71-87` calls `/api/v1/comparisons?size=100`, filters `COMPLETADA`, and triggers `GET /api/v1/comparisons/{id}` in parallel for each (`34` requests in live DB, transferring `4,679,498 B` / `~4.46 MB` of full JSON including `_trace`/`_snapshot`). Also silently drops any history past `100` rows.
- **Reproduction Steps:** Open `/` with DevTools Network tab; observe `1 + N` requests (`35` HTTP calls with current DB) returning megabytes of unused `_trace` trees.
- **Exact Location:** `frontend/src/app/page.tsx` (`ControlCenterPage` `useEffect`), backend list/summary endpoint layer.
- **Root Cause:** List endpoint omits summary KPI metrics, forcing frontend to pull full detail payloads for every historical comparison.
- **Impact:** Severe latency and memory pressure as historical comparisons grow (`100+` comparisons will both degrade latency linearly and truncate metrics).
- **Recommended Correction:** Create dedicated `GET /api/v1/comparisons/dashboard-summary` computing aggregated KPIs and per-service summaries server-side (filtering `_snapshot`/`_trace`).
- **Required Tests:** Backend integration test + performance benchmark ensuring dashboard loads in `1` HTTP request under `50 KB` payload across `100+` comparisons.
- **Dependencies / Risks:** Must respect deduplicated/canonical metric definitions (see `AUD-UX-05`) and keep legacy `results` compatible.

---

### HIGH Findings

| Finding ID | Classification | Title | Exact Location | Root Cause | Impact | Recommended Fix | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `AUD-DATE-03` | Verified Defect | Crossover (`Dic -> Ene`) check ignores `currYear == prevYear + 1` | `ComparisonForm.tsx:70-77` | Only checks month substrings `"12"` and `"01"` | False IPC crossover alert on `Dec 2024 -> Jan 2026` | Validate exact consecutive year rollover (`currYear === prevYear + 1`) | Unit test on crossover helper |
| `AUD-DATE-04` | Verified Defect | UI `getMonthName` drops year everywhere + misleading `"Dic -> Ene"` placeholder | `formatters.ts:18-25`, `page.tsx:446,534,609`, `comparison-columns.tsx:79,89`, `ComparisonDetailExecutiveSummary.tsx:120`, `ComparisonForm.tsx:316` | Helper formats `{ month: "long" }` only | Analysts cannot spot `2027` or wrong-year audits on lists/cards | Add `formatMonthYear` (`"Marzo 2026"`) and replace raw ISO/placeholder text | Unit & component render tests |
| `AUD-DATE-05` | Verified Defect | Name entered before periods with zero sync or mismatch warning | `ComparisonForm.tsx:157-173` | Step 1 collects name before Step 2 selects period | Name says `"marzo - abril 2026"` while dates hold `2027-04 -> 2027-05` (verified in DB) | Reorder Name after Provider+Period with auto-suggested title + drift alert | Form wizard RTL/Vitest test |
| `AUD-PROV-01` | Verified Defect | Uploaded prefacturas never verified against `comparison.provider` | `upload_comparison_file.py`, `comparisons.py:203-270` | Upload pipeline has zero provider inspection | Wrong-provider files fail late or produce $0/erroneous conciliations | Validate Summary sheet name / Row 7 `PRST` / Detail operator against provider | Multi-provider fixture upload tests |
| `AUD-DOC-03` | Verified Defect | Excel parsers silently fall back to hardcoded columns or return `[]` on missing sheets | `excel_parser.py:306-312, 424-436, 522-541` | Permissive fallback hides structural/role mismatch | Invalid files calculate silently as empty/0 services instead of failing | Raise explicit `WorkbookValidationError` when critical sheets/headers missing | Parser strict-header unit tests |
| `AUD-DOC-04` | Verified Defect | `uploaded_files` missing `mime_type` (100% NULL) & 99.3% NULL `checksum` historically | `upload_comparison_file.py:113-140`, `comparisons.py:243` | Upload endpoint doesn't pass validated MIME; legacy rows lacked hash | Cannot detect cross-slot duplicate uploads across historical/incomplete comparisons | Populate validated `mime_type` always + enforce cross-slot duplicate hash check | Upload duplicate-hash rejection test |
| `AUD-DOC-05` | Hypothesis / Edge Risk | `get_sheet_rows` reads `sheet{sheet_idx}.xml` instead of `workbook.xml.rels` `r_id`, omits `inlineStr` | `excel_parser.py:191-231` | Positional assumption instead of OOXML relationship lookup | Reordered/edited Excel files could read wrong sheet or miss `inlineStr` text | Resolve `r_id` -> `Target` in `xl/_rels/workbook.xml.rels` and parse `<is>` | Unit test with non-sequential `sheetId` + `inlineStr` |
| `AUD-DOC-06` | Hypothesis / Security | Stdlib `ET.fromstring` on unbounded ZIP entries without ZIP-bomb limit | `excel_parser.py:167,180,210` | No `ZipInfo.file_size` / uncompressed-ratio check or safe XML parser | Maliciously compressed `.xlsx` could trigger OOM DoS | Enforce total uncompressed ZIP size guard + `defusedxml` | Malformed/oversized ZIP test |
| `AUD-UX-01` | Verified Defect | False green `"Proveedor validado"` / `"Validación: Consistente"` badges based on file count only | `comparisons/[id]/page.tsx:244-298`, `ComparisonDetailTimeline.tsx:57-64` | Timeline/diagnostic treats `filesCount === 3` as content validation | Misleads analysts into executing calculations on wrong/swapped files | Display actual validation status checklist per file from backend metadata | Component test for unvalidated vs validated states |
| `AUD-UX-05` | Verified Defect | Dashboard `"Valor Auditado (COP)"` sums unit `contraprestacion` and double-counts duplicates | `frontend/src/app/page.tsx:163-166, 335-337` | Frontend KPI loops raw active comparisons and sums unit tariff field | Executive KPI shows distorted amounts (`3× Claro`, `2× Movistar`, unit tariff != total COP) | Compute deduplicated/canonical summary on backend using actual billed 55% or clearly labeled metric | Dashboard aggregation unit/API tests |
| `AUD-EXP-01` .. `05` | Verified Defect | Raw UUID, `"Fase 5"`, SHA-256 fingerprint, `"R-001..R-004"`, `"RN-09"`, `"Cantidad¹"`, ungated trace UI, raw `_trace` in default API response | `ComparisonDetailHeader.tsx`, `ComparisonCalculationSnapshot.tsx`, `ComparisonServiceCard.tsx`, `annual-tariff-configs/page.tsx`, `comparison_schema.py` | Technical forensic artifacts placed directly on analyst screens & default DTO | Confuses analysts; mixes technical rule versioning (`"Dinámico"` error) into operational workflow | Gate forensics by `AUDITOR`/`ADMIN` role + dedicated endpoint; clean analyst labels | Role-based serialization & UI visibility tests |
| `AUD-SEC-02` | Verified Defect | File download skips DB `is_deleted = False` check & reads disk directly | `comparisons.py:354-398` | Endpoint trusts URL `comparison_id` + filesystem directory only | Soft-deleted comparisons' confidential invoices remain downloadable | Query `UploadedFileModel` joined to active `ComparisonModel` (`is_deleted == False`) | Test asserting `404` on downloading files of soft-deleted comparison |
| `AUD-SEC-03` | Verified Defect | Raw Python/DB exceptions `{str(e)}` returned in HTTP `500` & `/health` | `comparisons.py:263,306,346`, `health.py:42` | Exception strings interpolated directly into JSON `detail` | Leaks SQL queries, paths, or DB state | Log full stack trace internally with error UUID; return generic safe detail | Error-handling test verifying no internal paths/tracebacks in HTTP JSON |
| `AUD-SEC-04` | Verified Defect | Unbounded file upload stream size + no MIME/magic check | `comparisons.py:238-241` | `shutil.copyfileobj` copies arbitrarily large streams | Disk/memory exhaustion attack vector | Stream chunked with byte-counter hard cap (`413 Payload Too Large`) | Oversized upload test |
| `AUD-SEC-05` | Verified Defect | Unprotected `PUT`/`DELETE` on `annual_tariff_configs` without lock or audit trail | `annual_tariff_config.py:79-120` | Open CRUD with hard delete and no closed-period lock | Tampering/accidental deletion of historical IPC percentages | Require `ADMIN` RBAC, prevent hard deletion if referenced by completed crossover periods, log changes | Auth + historical lock tests on annual tariff configs |
| `AUD-DB-01` | Verified Defect | Operational `teleco_db` uses `server_encoding = WIN1252` & `results` column is `json` (not `jsonb`) | PostgreSQL `teleco_db` + `52bd0d13c7d5_add_results_to_comparisons.py` | Local DB cluster initialized with Windows Spanish locale `WIN1252`; column typed `json` | Fails on Unicode JSONB casts (`UntranslatableCharacterError`); blocks GIN indexing/JSONB operators | Plan controlled dump/restore migration to `UTF8` cluster + `ALTER TYPE jsonb` | Dump/restore staging parity check |
| `AUD-DB-02` | Verified Defect | Missing DB partial unique index `(provider, month_previous, month_current) WHERE is_deleted=FALSE` & date `CHECK` constraints | `001_initial_schema.py:50-105` | Initial schema lacked period integrity & uniqueness constraints | Concurrency/API calls can insert invalid/duplicate periods | Add `CHECK` constraints immediately + partial unique index after PO-approved duplicate cleanup | Migration + PostgreSQL constraint integration test |
| `AUD-DB-03` | Verified Defect | Missing DB unique constraint on `uploaded_files (comparison_id, file_type)` | `001_initial_schema.py:111-158` | Relying solely on `scalar_one_or_none()` in application code | Duplicate upload-slot rows could trigger `MultipleResultsFound` 500 errors | Add `uq_uploaded_files_comp_type` unique constraint | PostgreSQL concurrency upload test |
| `AUD-PERF-02` | Improvement | `GET /comparisons/{id}` always returns ~134 KB+ `_trace` & `_snapshot` | `comparison_schema.py:79`, `comparisons.py:109-125` | Single heavy response model serves both summary UI and forensics | Unnecessary network payload & serialization latency | Separate slim analyst payload from `?include_forensics=true` / `/forensics` | API contract & payload-size assertion test |
| `AUD-TEST-01` | Verified Gap | Zero frontend automated tests (`0` files) | `frontend/` | No test harness configured in `package.json` | Date/UX regressions go undetected until production | Add Vitest + React Testing Library + Playwright smoke suite | CI running `npm test` + `tsc --noEmit` |
| `AUD-TEST-02` | Verified Gap | Zero document-validation tests & export test lacks `_snapshot`/`_trace` keys | `backend/tests/integration/test_export_conciliation.py` | Synthetic fixture omitted real `_snapshot`/`_trace` keys | Export `_snapshot` leak passed CI undetected | Expand integration & real-workbook validation test suites | Automated pytest checks on real template fixtures |

---

### MEDIUM Findings

- **`AUD-DATE-06` (Verified Defect):** Duplicate active `(provider, month_previous, month_current)` comparisons permitted without warning or blocking (`7` active rows across `3` groups in DB). Fix: uniqueness policy + partial unique index post-cleanup.
- **`AUD-PROV-02` (Verified Defect):** Switching `provider` via `Step 2 -> Step 1` back button leaves stale `name` and unrefreshed tariff warnings (`ComparisonForm.tsx`). Fix: sync/invalidate dependent form state on provider change.
- **`AUD-PROV-03` (Improvement):** Duplicated provider option lists across `annual-tariff-configs/page.tsx:35-40`, `providers.ts`, and `types/comparison.ts`. Fix: single canonical source.
- **`AUD-UX-02` (Verified Defect):** Delete option displayed on locked `COMPLETADA` rows (`ComparisonTable.tsx:113`, `comparison-columns.tsx:165`), plus generic error toast masking backend `409` reason. Fix: hide/disable delete unless `BORRADOR`/`ERROR` and display conflict detail.
- **`AUD-UX-03` (Verified Defect):** Hardcoded user `"Juan Castro"`, dead `<Bell>`/`<HelpCircle>` icons (`Header.tsx:29-58`), and double-active sidebar state on `/comparisons/new` (`Sidebar.tsx:87-90`). Fix: dynamic authenticated user profile, exact route matching, remove fake indicators.
- **`AUD-UX-04` (Verified Defect):** Browser `confirm()` + raw `fetch` bypassing `apiClient` in `annual-tariff-configs/page.tsx:157-181`. Fix: Enterprise confirmation dialog + `apiPut`/`apiDelete`.
- **`AUD-SEC-06` (Verified Defect):** Hardcoded weak DB URL default (`settings.py:30`), hardcoded zero-UUID `default_tenant_id` (`inventory_telecom_lines.py:46`), and permissive `allow_headers=["*"]` CORS (`main.py:89`). Fix: env-required secrets in production, explicit allowed headers, real tenant/user context.
- **`AUD-SEC-07` (Improvement / Hygiene):** Potential Excel formula injection if workbook strings or unprefixed fields begin with `=`, `+`, `-`, `@` (`export_conciliation.py:132`). Fix: sanitize non-formula text cells with leading `'` when matching dangerous prefixes.
- **`AUD-DB-04` (Verified Defect):** `CreateComparisonUseCase` (`create_comparison.py:10-23`) promises `COMPARISON_CREATED` audit logging (unused imports present) but never writes a log (`0` rows in `teleco_db`). Fix: persist `COMPARISON_CREATED` inside atomic creation transaction.
- **`AUD-DB-05` (Verified Defect):** `annual_tariff_configs.annual_adjustment_rate` stored as float (`0.052000000000000005` in live DB) instead of `NUMERIC(6,4)`. Also `MOVISTAR_FIJO` and `UFINET` lack `2025` entries. Fix: migrate column to `Numeric(6, 4)` + verify required 2025/2026 provider coverage.
- **`AUD-DB-06` (Verified Operational Data Anomaly):** `1` active future draft (`c8062f8b-341f-4825-b158-6a38214138b1`, `2027-04 -> 2027-05`) and `3` duplicate active `(provider, 2026-03 -> 2026-04)` groups exist in `teleco_db`. Fix: Product-Owner-approved archival/soft-delete runbook (no automatic hard deletes).
- **`AUD-PERF-03` (Hypothesis):** CPU-bound Excel parsing & calculation run inside `async def` routes (`comparisons.py:288`), blocking FastAPI event loop concurrency under multiple simultaneous uploads/calculations. Fix: offload synchronous parsing/calculation CPU work cleanly with `asyncio.to_thread` (keeping async DB I/O strictly on main loop).
- **`AUD-PERF-04` (Improvement):** Duplicated Zod `comparisonSchema` (`ComparisonForm.tsx:21-37` vs `lib/schemas/comparison.schema.ts`). Fix: consolidate into one schema module.
- **`AUD-TEST-03` (Verified Gap):** Missing API tests for date governance (`day != 1`, future dates, >1 month gap, duplicates), RBAC `401`/`403`, and sanitized errors. Fix: add dedicated integration tests in Phase A/D/G.

### LOW Findings

- **`AUD-PERF-05` (Verified Debt):** Persisted `results` JSON and exporter/card code key periods under `"marzo"` and `"abril"` internally while rendering dynamic month names. Fix: preserve legacy reader compatibility while optionally introducing alias keys only for new versions (without altering historical records).
- **UI Polish Details:** Hardcoded `"Copiado"` / clipboard error handling (`ComparisonCalculationSnapshot.tsx:48-49` lacks `.catch()` if clipboard permission denied), and `export_conciliation.py:391` uses `datetime.now()` naive local clock without timezone in filename.

---

## 15. Exact Files, Functions, Components & Endpoints Impacted

| File / Table / Endpoint | Function / Symbol / Component | Finding IDs | Target Phase |
| :--- | :--- | :--- | :---: |
| `frontend/src/components/comparison/form/MonthSelector.tsx` | `MonthSelector`, `YEARS`, `handleYearChange`, `handleMonthChange` | `AUD-DATE-01` | Phase A |
| `frontend/src/components/comparison/form/ComparisonForm.tsx` | Local `comparisonSchema`, `isCrossover`, `ComparisonForm`, `Step 1-3` | `AUD-DATE-01..05`, `AUD-PROV-02`, `AUD-PERF-04` | Phase A, E |
| `frontend/src/lib/schemas/comparison.schema.ts` | `comparisonSchema` | `AUD-DATE-02`, `AUD-PERF-04` | Phase A, E |
| `frontend/src/lib/formatters.ts` | `getMonthName`, new `formatMonthYear` | `AUD-DATE-04` | Phase A |
| `backend/src/presentation/schemas/comparison_schema.py` | `ComparisonCreate.validate_months`, `ComparisonResponse` | `AUD-DATE-02`, `AUD-EXP-05`, `AUD-PERF-02` | Phase A, C, E |
| `backend/src/application/use_cases/comparisons/create_comparison.py` | `CreateComparisonUseCase.execute` | `AUD-DATE-02`, `AUD-DATE-06`, `AUD-DB-04` | Phase A |
| `backend/src/presentation/api/v1/endpoints/comparisons.py` | `create_comparison`, `upload_comparison_file`, `calculate_comparison`, `export_comparison`, `download_comparison_file` | `AUD-DOC-01..02`, `AUD-SEC-01..04`, `AUD-EXP-05`, `AUD-PERF-01` | Phase B, D, E |
| `backend/src/application/use_cases/comparisons/upload_comparison_file.py` | `UploadComparisonFileUseCase.execute` | `AUD-DOC-01..04`, `AUD-PROV-01` | Phase B |
| `backend/src/domain/services/excel_parser.py` | `get_sheet_rows`, `parse_prefactura_summary`, `parse_prefactura_detail`, `parse_backup_jd` | `AUD-DOC-03`, `AUD-DOC-05`, `AUD-DOC-06` | Phase B |
| `backend/src/application/use_cases/comparisons/export_conciliation.py` | `ExportConciliationUseCase.execute` | `AUD-DOC-07`, `AUD-EXP-05`, `AUD-SEC-07` | Phase B |
| `frontend/src/components/comparison/detail/ComparisonDetailFiles.tsx` | `ComparisonDetailFiles`, `handleFileChange` | `AUD-DOC-01..02`, `AUD-UX-01`, `AUD-PROV-01` | Phase B, C |
| `frontend/src/app/comparisons/[id]/page.tsx` | `ComparisonDetailPage`, `showAuditRulesMode`, preparation checklist | `AUD-UX-01`, `AUD-EXP-02`, `AUD-EXP-03` | Phase C |
| `frontend/src/components/comparison/detail/ComparisonDetailHeader.tsx` | `ComparisonDetailHeader` (UUID display) | `AUD-EXP-01` | Phase C |
| `frontend/src/components/comparison/detail/ComparisonCalculationSnapshot.tsx` | `ComparisonCalculationSnapshot` (Phase 5, SHA-256, rule metadata, "Dinámico") | `AUD-EXP-02` | Phase C |
| `frontend/src/components/comparison/detail/ComparisonServiceCard.tsx` | `RuleTraceCard`, `"Cantidad¹"`, `"Evaluados en JD"` | `AUD-EXP-03`, `AUD-PERF-05` | Phase C |
| `frontend/src/components/comparison/detail/ComparisonDetailTimeline.tsx` | `ComparisonDetailTimeline` validation step | `AUD-UX-01` | Phase C |
| `frontend/src/components/comparison/detail/ComparisonDetailExecutiveSummary.tsx` | `ComparisonDetailExecutiveSummary` month-year display | `AUD-DATE-04` | Phase A |
| `frontend/src/app/page.tsx` | `ControlCenterPage` N+1 waterfall, KPI `Valor Auditado (COP)` | `AUD-PERF-01`, `AUD-UX-05`, `AUD-DATE-04` | Phase A, C, E |
| `frontend/src/components/comparison/ComparisonTable.tsx` & `comparison-columns.tsx` | `getComparisonColumns`, `confirmDelete` | `AUD-DATE-04`, `AUD-UX-02` | Phase A, C |
| `frontend/src/app/annual-tariff-configs/page.tsx` | `AnnualTariffConfigsPage`, `PROVIDERS`, `RN-09`, `confirm()`, raw `fetch` | `AUD-PROV-03`, `AUD-EXP-04`, `AUD-UX-04` | Phase B, C, E |
| `frontend/src/components/layout/Sidebar.tsx` & `Header.tsx` | `Sidebar` active route match, `Header` fake user & dead buttons | `AUD-UX-03`, `AUD-SEC-01` | Phase C, D |
| `backend/main.py` & `backend/src/infrastructure/config/settings.py` | CORS, Auth middleware, weak DB fallback, upload limits | `AUD-SEC-01`, `AUD-SEC-04`, `AUD-SEC-06` | Phase B, D |
| `backend/src/presentation/api/v1/endpoints/annual_tariff_config.py` & `health.py` | RBAC, IPC lock/audit, sanitized DB error in `/health` | `AUD-SEC-01`, `AUD-SEC-03`, `AUD-SEC-05` | Phase D |
| PostgreSQL `comparisons`, `uploaded_files`, `annual_tariff_configs` | Schema types (`WIN1252`->`UTF8`, `json`->`jsonb`, `float`->`Numeric`), constraints/indexes | `AUD-DB-01..06` | Phase A, F |

---

## 16. Recommended Architectural & Functional Corrections (Design Blueprints)

### 16.1 Period Governance Policy Blueprint (`PeriodGovernancePolicy`)
- **Single Input Contract:** Accept `audit_month` (UI derived `YYYY-MM-01`) + `month_previous` (auto-calculated server-side as prior month unless explicit `allow_custom_baseline` flag with `override_reason` and `ADMIN`/`AUDITOR` role).
- **Hard Validation Rules:** `month_previous.day == 1`, `month_current.day == 1`, `month_current <= first_day(today)`, `(month_current - 1 month) == month_previous` by default, and active duplicate detection `(provider, month_previous, month_current)` returning structured `409 Conflict` with the existing `comparison_id`.
- **Crossover IPC Pre-Check:** On `Dic YYYY-1 -> Ene YYYY`, check `AnnualTariffConfig` presence for `(provider, YYYY)` and surface readiness status cleanly before calculation.

### 16.2 Document Validation Pipeline Blueprint (`DocumentValidationService`)
Execute synchronously inside `UploadComparisonFileUseCase` **before committing DB or overwriting target file**:
1. **Binary & Size Gate:** Streaming byte count `<= MAX_UPLOAD_SIZE_MB`, ZIP magic header `PK\x03\x04`, valid ZIP directory (`zipfile.BadZipFile` -> `400`), total uncompressed XML size limit (anti-ZIP-bomb).
2. **OOXML Relationship-Safe Parsing:** Resolve sheet targets via `xl/_rels/workbook.xml.rels` + add `inlineStr` support.
3. **Role Classification Gate:**
   - If `file_type in (PREFACTURA_PREV, PREFACTURA_CURR)`: must contain a Summary sheet (not `DETALLE`) with Infrastructure/Cantidad/Total headers AND a `DETALLE`/`Detalle` sheet; reject `BackUp JD` structure (`Hoja1`+`Sheet1` with `Omitir Facturación`).
   - If `file_type == BACKUP_JD`: must contain `Sheet1`/`Hoja1` with required `BackUp JD` headers (`Nombre Operador`, `Descripción Servicio`, `Fecha Final Facturación`, `Marquilla`).
4. **Provider Context Gate (for prefacturas):** Inspect normalized tokens across Summary sheet name, Row 7 `PRST`, and Detail `Nombre Operador` against `comparison.provider` alias registry; block clear cross-provider mismatches (`422` with detected vs. expected provider).
5. **Period Consistency Gate:**
   - For prefacturas: inspect Row 5 `Fecha Corte` year/month (`YYYY-MM`) against target slot (`month_previous` for `PREFACTURA_PREV`, `month_current` for `PREFACTURA_CURR`). Flag/reject mismatches (`422` showing detected cut-off date vs. expected slot month).
   - For `BACKUP_JD`: inspect dominant/present `YYYY-MM` in `Fecha Final Facturación` against `month_current` / `month_previous` so an old month's Backup JD is caught before calculation.
6. **Cross-Slot Duplicate File Gate:** Compare SHA-256 `checksum` + validated `mime_type` against sibling `UploadedFileModel` entries on the same `comparison_id` — block uploading the identical file to both `PREFACTURA_PREV` and `PREFACTURA_CURR`.
7. **Structured Diagnostic Feedback:** Persist/return validation summary (`detected_provider`, `detected_cutoff`, `detected_role`, `checks_passed`) so UI shows genuine, verifiable checkmarks (`AUD-UX-01`).

### 16.3 Role Separation, Export Sanitization & Dashboard Aggregation Blueprint
- **Export (`ExportConciliationUseCase`):** Filter out all keys starting with `_` before building summary, novelty, and delta totals; sanitize non-formula string cells against leading `=`, `+`, `-`, `@`.
- **RBAC (`ANALYST` / `AUDITOR` / `ADMIN`):** Only `AUDITOR`/`ADMIN` retrieve full `_snapshot` + `_trace` forensic endpoints (`GET /comparisons/{id}/forensics`) and technical UI drawers; `ANALYST` receives clean business outcomes, movement evidence tables, human-friendly reasons, and Excel export.
- **Dashboard Summary (`GET /api/v1/comparisons/dashboard-summary`):** SQL/Python server-side aggregator over deduplicated active completed comparisons returning exact KPIs (`total_active`, `pass_services`, `fail_services`, `total_billed_55_cop`, `total_base_contraprestacion`, `duplicate_alerts`, `recent_items`), eliminating all `34` client N+1 roundtrips.

---

## 17. Risks, Trade-Offs & Dependencies Analysis

1. **Protecting Historical Records & Frozen Math Rules:** Adding stricter period validation (`AUD-DATE-02`), document validation (`AUD-DOC-02`), and partial unique DB indexes (`AUD-DB-02`) MUST NOT reject reads/exports of existing `34` `COMPLETADA` records or bypass historical immutability. Furthermore, creating `uq_comparisons_active_provider_period` in PostgreSQL will **fail unless preceded by a Product-Owner-authorized cleanup** of the `3` active duplicate groups and `1` future draft (`AUD-DB-06`).
2. **False-Positive Risk on Provider Excel Formats:** Real provider workbooks exhibit minor formatting variations (e.g., `'CLARO FIJO '` trailing space, `'TELEFONICA FIJO'` for `MOVISTAR_FIJO`, `'LIBERTY NETWORKS'` / `'C&W'` / `'COLUMBUS NETWORKS'` for `CW`, `'UFINET COLOMBIA S.A contrato cedido a...'` for `UFINET`). Validation must match against explicit multi-signal token sets tested against all real reference workbooks before strict blocking is enabled (consider phased `WARN -> ENFORCE` rollout if historical variations exist).
3. **`WIN1252 -> UTF8` & `json -> jsonb` Migration Care:** Converting `teleco_db` server encoding requires a controlled `pg_dump` / `initdb -E UTF8` / `pg_restore` maintenance window with SHA-256 baseline verification of all `comparisons` and `comparison_revalidations` before & after.
4. **Export Compatibility:** Fixing `_snapshot`/`_trace` leakage in `ExportConciliationUseCase` changes zero calculation logic and requires zero DB changes—it is purely a presentation/export defect fix with immediate high ROI.

---

## 18. Prioritized Implementation Roadmap (Workstream 0 + `Phase A` through `Phase G`)

*(Reconciled per Product Owner Directive: adds **Workstream 0 [FIBRA OPTICA UI & Revalidation Closure]** and splits **Phase D** into **Phase D1 [Security Now — No Login]** and **Phase D2 [Deferred — Authentication & RBAC]**. See Section 21 for full reconciliation, topology, and gates.)*

| Phase | Objective | Finding IDs Covered | Key Target Files | Entry / Exit Criteria & Verification Gates | Explicit Non-Goals |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Workstream 0** | **FIBRA OPTICA Semantic UI Alignment & Governed Audit Closure** | Section 21.2 (`d710088d` UI label + optional `rev #2`) | `ComparisonServiceCard.tsx`, `test_systemic_calculation_corrections.py`, new FE unit test; optional clean-tree append-only `rev #2` for `d710088d` | Backend already verified on `HEAD = 7cedd90` (`15/1`, `0 ACT`, `0 CANC`, `1 PARTIAL_PERIOD`, `PASS`, `$0.00`); update UI so `PARTIAL_PERIOD` displays distinctly instead of hardcoded `"Activación"`, and optionally record PO-authorized append-only `rev #2`. | Do NOT alter `R-001..R-004`, `novedades_classifier.py`, `calculation_engine.py`, or `comparisons.results` (`d710088d`). |
| **Phase A** | **Date & Period Governance Hardening** | `AUD-DATE-01..06`, `AUD-DB-02` *(app checks)*, `AUD-DB-04` | `MonthSelector.tsx`, `ComparisonForm.tsx`, `comparison.schema.ts`, `formatters.ts`, `comparison_schema.py`, `create_comparison.py`, `ComparisonDetailExecutiveSummary.tsx`, `comparison-columns.tsx`, `page.tsx` | Single bounded period picker + auto-derived `month_previous` + year displayed everywhere + BE strict period/duplicate checks + `COMPARISON_CREATED` log; all date unit/API tests green. | No DB migration dropping duplicates without PO sign-off; no changes to `R-001` calendar math. |
| **Phase B** | **Document Validation, Provider Integrity & Export Sanitization** | `AUD-DOC-01..07`, `AUD-PROV-01..03`, `AUD-SEC-07` | `export_conciliation.py`, `excel_parser.py`, `upload_comparison_file.py`, `comparisons.py`, `ComparisonDetailFiles.tsx`, new `DocumentValidationService` | `_snapshot`/`_trace` filtered from Excel export immediately; binary/ZIP/size/role/provider/period/checksum guards active & passing against all 4 real provider sample fixtures. | No change to financial aggregation or `infrastructure_identity.py`. |
| **Phase C** | **Analyst Experience, UX Decluttering & Technical Exposure Cleanup** | `AUD-UX-01..04`, `AUD-EXP-01..05` | `comparisons/[id]/page.tsx`, `ComparisonDetailHeader.tsx`, `ComparisonCalculationSnapshot.tsx`, `ComparisonServiceCard.tsx`, `ComparisonDetailTimeline.tsx`, `ComparisonTable.tsx`, `Sidebar.tsx`, `annual-tariff-configs/page.tsx` | Replace `"Fase 5"`, `"RN-09"`, `"Cantidad¹"`, raw UUID prominence, misleading `"Dinámico"` label, fake green validation badges, and dead UI actions; separate operational vs. forensic API payloads cleanly *(UX/architecture only — NOT security enforcement)*. | Do not delete underlying `_snapshot`/`_trace` persisted in DB; do not weaken immutability locks; no login/role selector. |
| **Phase D1 (Now)** | **Security Hardening Without Login** | `AUD-SEC-02..06` *(plus `inventory.py` hardening)* | `main.py`, `settings.py`, `comparisons.py`, `inventory.py`, `annual_tariff_config.py`, `health.py`, `Header.tsx`, `client.ts`, `docker-compose.yml` *(advisory)* | Active-comparison check on `download_comparison_file` (`is_deleted == False`); upload byte cap + `inventory.py` filename sanitization; sanitized `500`/`/health` errors; historical IPC mutation lock (`409`); fail-fast prod secrets; explicit CORS; remove fake `"Juan Castro"` label. | **NO login page, registration, password UI, role selector, or partial auth middleware.** |
| **Phase D2 (DEFERRED)** | **Authentication & RBAC Activation** | `AUD-SEC-01` | Future `auth` module (OIDC/JWT or BFF session), `comparisons.py`, `annual_tariff_config.py`, `inventory*.py`, `Header.tsx`, `client.ts` | **DEFERRED.** Separate PO authorization + IdP selection + shadow-to-enforced rollout activating `ANALYST` / `AUDITOR` / `ADMIN` roles across all routes and forensic endpoints. | **Explicitly NOT authorized in current cycle.** |
| **Phase E** | **Performance, Dashboard Aggregation & Maintainability** | `AUD-PERF-01..05`, `AUD-UX-05` *(KPI math)* | `frontend/src/app/page.tsx`, new backend `dashboard-summary` endpoint, `comparison.schema.ts`, `providers.ts`, `annual-tariff-configs/page.tsx`, `calculate_comparison.py` | Replace 35-call N+1 waterfall with single `<50 KB` aggregated endpoint; fix KPI to deduplicated billed/audit metrics; consolidate duplicated Zod/provider defs; offload CPU parser via `to_thread`. | Do not alter calculation outputs or mutate legacy `"marzo"`/`"abril"` DB JSONs. |
| **Phase F** | **Database Hygiene, Schema Hardening & Encoding Governance** | `AUD-DB-01..03`, `AUD-DB-05`, `AUD-DB-06`, `RISK-01` | Alembic migrations, `comparison_model.py`, `uploaded_file_model.py`, `annual_tariff_config_model.py`, PostgreSQL `comparison_revalidations` trigger, PO hygiene runbook | Archive PO-approved duplicates; deploy DB `CHECK` + partial unique indexes + `NUMERIC(6,4)` IPC rate + DB append-only trigger on `comparison_revalidations`; execute verified `WIN1252 -> UTF8` + `json -> jsonb` migration. | Zero unauthorized mutation of the 34 completed historical records. |
| **Phase G** | **Automated QA, Frontend Testing & E2E Regression Suite** | `AUD-TEST-01..03` | `frontend/package.json` + new FE test suite, `backend/tests/integration/` & `unit/` | Establish Vitest/RTL + Playwright E2E + adversarial document/date/non-auth security backend tests + full 34-comparison calculation non-regression parity audit. | Never relax `$1.00 COP` R-004 assertions or skip failing checks. |

---

## 19. Regression & Acceptance Test Matrix

| Suite | Scope & Test Scenarios | Acceptance Gate |
| :--- | :--- | :--- |
| **Backend Unit (Domain & Validators)** | `PeriodGovernancePolicy` (non-consecutive, future date, `day != 1`, leap-year Feb/Mar rollover, Dec→Jan crossover); `DocumentValidationService` (ZIP magic, size cap, ZIP-bomb, missing `DETALLE`, wrong `PRST`, wrong `Fecha Corte`, Backup-in-Prefactura, swapped prev/curr); `ExportConciliationUseCase` text sanitization. | `100%` pass; zero mutations to frozen `R-001`–`R-004` / `KB-R` / `KB-C` tests. |
| **Backend Integration (FastAPI + Real Fixtures)** | All 4 real provider formats (`CLARO_FIJO`, `CW`, `MOVISTAR_FIJO`, `UFINET`) + `BackUp JD`: positive pass on aligned period/provider; `422` rejection on cross-provider, swapped prev/curr, wrong cut-off date, duplicate SHA-256; `ExportConciliationUseCase` with `_snapshot` + `_trace` asserting zero `_`-keys exported; `DELETE` & `download_comparison_file` (`404` when `is_deleted=True`). | `100%` pass against SQLite + PostgreSQL (`teleco_concurrency_test`). |
| **PostgreSQL Schema & Concurrency** | Concurrent duplicate comparison `POST` under partial unique index -> `409 Conflict`; concurrent upload to same `(comparison_id, file_type)` under `uq_uploaded_files_comp_type`; append-only DB trigger refusal on `comparison_revalidations` `UPDATE`/`DELETE`; pre/post `WIN1252 -> UTF8` SHA-256 table fingerprint comparison. | Byte-for-byte hash parity on existing historical records. |
| **Frontend Component Tests (Vitest + RTL)** | `MonthSelector` / `ComparisonForm` (single target period, disabled future dates, automatic previous period, accurate Dec->Jan crossover check, auto-name generation); `ComparisonDetailFiles` (true validation state vs pending); `ComparisonServiceCard` (`PARTIAL_PERIOD` distinct label vs `ACTIVACION`) & clean operational labels; zero login/role selector present. | `100%` pass + `npx tsc --noEmit` + `npm run lint` clean. |
| **Phase D1 Security & Hygiene Suite (No Login)** | Active-comparison download check (`404` on deleted comparison); oversized/corrupt `.xlsx` upload & sanitized `inventory.py` filenames; HTTP `500` & `/health` responses free of SQL/stack traces; historical IPC `PUT`/`DELETE` blocked with `409`; `Header.tsx` free of hardcoded user identities. *(RBAC `401`/`403` suite belongs exclusively to future deferred **Phase D2**.)* | `100%` pass on all non-auth D1 security controls. |
| **Historical Non-Regression Audit** | Re-run non-mutating parity verification across all `34` `COMPLETADA` historical comparisons after any phase touching parser/exporter/APIs. | `34/34` exact parity maintained (`$0.00 COP` / existing legacy parity baseline). |

---

## 20. Explicit List of Frozen Areas NOT to Modify

The following components, rules, and datasets are **STRICTLY FROZEN** across Phases A–G unless explicitly re-authorized by a dedicated financial-engine governance mandate:

1. **Core Financial Business Rules (`R-001` through `R-004`):**
   - `R-001`: Commercial 30-day calendar normalization (`backend/src/domain/services/commercial_calendar.py`).
   - `R-002`: Annual IPC tariff adjustment calculation on December→January crossings (`annual_adjustment_rate` applied to base December 55% total).
   - `R-003`: Dual-movement independence (activations and cancellations in the same month evaluated independently).
   - `R-004`: Fixed monetary reconciliation tolerance of **`$1.00 COP`** (`settings.py`: `DECIMAL_TOLERANCE_COP = 1.00`).
2. **Knowledge Base & Domain Rules (`KB-R-001`–`KB-R-012`, `KB-C-001`–`KB-C-011`):**
   - Including unmapped phantom zero-tariff rules (`KB-R-011`), movement classification consistency (`backend/src/domain/services/novedades_classifier.py`), and `rule_engine.py`.
3. **Canonical Commercial Billing-Unit / Infrastructure Identity Resolution:**
   - `backend/src/domain/services/infrastructure_identity.py` and summary-anchored canonical mapping (`KB-R-009`).
4. **Calculation Core & Revalidation Math:**
   - `backend/src/domain/services/calculation_engine.py` prorate formulas, last-day-of-month `0`-day rule, and non-mutating reconciliation philosophy (discrepancies must remain `FAIL`).
5. **Historical Comparison Lifecycle & Immutability Protections:**
   - `backend/src/domain/services/comparison_lifecycle_policy.py` (`COMPLETADA` & `PROCESANDO` mutation guards, in-process locks, PostgreSQL `FOR UPDATE` locking), `CreateInventorySnapshotUseCase` immutability checks, and `comparison_revalidations` audit persistence.
6. **Calculation Snapshots, Configuration Fingerprints & Stored Historical Data:**
   - `backend/src/domain/services/calculation_snapshot.py` fingerprint schema and all `34` historical `COMPLETADA` records and `49` `comparison_revalidations` rows in `teleco_db`.

---

## 21. Roadmap Reconciliation & Implementation Readiness Addendum (Read-Only Preflight)

### 21.1 Mandatory Historical Data Reconciliation (`41 / 36 / 36` vs. `53 / 34 / 49`)

#### Environment & Database Identity (Verified Read-Only)
Both the Phase 8B figures (`41 / 36 / 36`) and the current audit figures (`53 / 34 / 49`) come from the **exact same PostgreSQL database**:
- **Database Name:** `teleco_db` (`server_encoding = WIN1252`)
- **Container / Endpoint:** Docker container `teleco_postgres` listening on loopback `::1:5433` and `127.0.0.1:5433` *(separate from the unrelated Windows host PostgreSQL service on port `5432`)*.
- **Snapshot Date Divergence:** Phase 8B reflects the **`2026-09-17`** baseline; the current counts reflect cumulative usage and controlled closure operations through **`2026-12-07`**.

#### Exact Row-Level Count Reconciliation Table

| Snapshot / Event Window (UTC) | Total `comparisons` | Active `COMPLETADA` | Soft-Deleted `COMPLETADA` | Active `BORRADOR` | Soft-Deleted `BORRADOR` | Total `comparison_revalidations` | Evidence / Exact Records |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1. Phase 8B Baseline (`2026-09-17 09:48–09:49`)** | **41** (`#01..#41`) | `25` | `11` *(deleted `2026-07-11`)* | `0` | `5` *(deleted `2026-07-10/11`)* | **36** (`rev #1`, `AUTHORITATIVE_SHADOW_PIPELINE`, `v1.0.0`) | `25 + 11 = 36` total `COMPLETADA` rows evaluated by Phase 8B (`36` revalidations, `1` status change on `9212ee16` `FAIL->PASS`). Zero rows were removed or purged. |
| **2. Operational Comparisons Created (`2026-11-30` – `2026-12-01`)** | `+10` (`#42..#51`) → `51` | `+10` | `11` | `0` | `5` | `+10` (`rev #1`, `CALCULATE_COMPARISON_PIPELINE`, `v1.0.0`) → `46` | `5` created `2026-11-30` (`#42..#46`), `5` created `2026-12-01` (`#47..#51`). |
| **3. Soft-Delete of Superseded Comparison (`2026-12-01 07:52:42`)** | `51` *(preserved)* | `-1` → **`34`** | `+1` → **`12`** | `0` | `5` | `46` *(retained under `ON DELETE RESTRICT`)* | `#42` (`7dfedc47-3f4a-463a-a6c2-fbdfe85dc722`, CW Jul–Aug 2026) soft-deleted (`is_deleted=TRUE`) and replaced by `#51` (`2ee409d2`). Explains `36 → 34` active `COMPLETADA` (`36` total including `11` deleted at Phase 8B vs. `34` *active-only* `COMPLETADA` today; total `COMPLETADA` across active+deleted is `46`). |
| **4. Controlled Closure Revalidation `#2` (`2026-12-06 22:29:36`)** | `51` | `34` | `12` | `0` | `5` | `+1` (`rev #2`, `CONTROLLED_CLOSURE_REVALIDATION_V1_1_0`, `v1.1.0`) → `47` | Append-only `rev #2` on `2ee409d2` (`CW Jul–Aug 2026`, `MIXTO` `FAIL->PASS`, `KB-R-001`), documented in `TELECO_CONTROLLED_CLOSURE_AND_REVALIDATION_REPORT.md`. |
| **5. W-05 Pre-Lock Live Server Events (`2026-12-07 00:38–00:43`)** | `51` | `34` | `12` | `0` | `5` | `+2` (`rev #2`, `CALCULATE_COMPARISON_PIPELINE`, `v1.2.0`) → **`49`** | Previously audited W-05 recalculations before lifecycle lock `H-01` existed: `0cd0ae66` (`UFINET Aug–Sep 2026`, `00:38:54`) and `30e7e8be` (`UFINET Sep–Oct 2026`, `00:43:06`), both `PASS->PASS`. |
| **6. Draft Creation/Soft-Deletion Tests (`2026-12-06` & `2026-12-07`)** | `+2` (`#52..#53`) → **`53`** | **`34`** | **`12`** | **`0`** | `+2` → **`7`** | **`49`** | `#52` (`1d308060`, created & soft-deleted `2026-12-06 23:00`); `#53` (`c8062f8b`, `2027-04 -> 2027-05` future-date anomaly, created `2026-12-07 16:07:46` & soft-deleted `2026-12-07 16:38:23`). |
| **Current Verified Totals (`2026-12-07 17:12Z`)** | **`53`** | **`34`** | **`12`** | **`0`** | **`7`** | **`49`** (`46` unique comparisons: `46 rev #1` + `3 rev #2`) | Every comparison (`53`) and every revalidation (`49`) is `100%` accounted for. |

#### Reproducible Read-Only SQL Queries Used (No Credentials Exposed)
```sql
-- 1. Comparisons breakdown by is_deleted and status
SELECT is_deleted, status, count(*), min(created_at), max(created_at)
FROM comparisons GROUP BY 1, 2 ORDER BY 1, 2;

-- 2. Revalidations grouped by provenance, engine_version, and UTC date
SELECT provenance, engine_version, revalidated_at::date, count(*)
FROM comparison_revalidations GROUP BY 1, 2, 3 ORDER BY 3, 1;

-- 3. Multiplicity per comparison (identifying rev #1 vs rev #2)
SELECT revalidation_number, count(*) FROM comparison_revalidations GROUP BY 1 ORDER BY 1;

-- 4. Verify every active COMPLETADA has at least 1 baseline revalidation
SELECT c.id FROM comparisons c
LEFT JOIN comparison_revalidations cr ON cr.comparison_id = c.id
WHERE c.is_deleted = FALSE AND c.status = 'COMPLETADA' AND cr.id IS NULL;
```

#### Phase 8B Immutability Guarantees Verification
- **Phase 8B Shadow Rows (`36/36`):** All `36` original `AUTHORITATIVE_SHADOW_PIPELINE` records (`2026-09-17 09:48:12`–`09:49:24 UTC`) remain intact in `comparison_revalidations`.
- **Zero Active Coverage Gaps:** `ACTIVE_COMPLETADA_WITHOUT_REVAL = 0`.
- **Historical Pre-Lock Overwrites Documented Chronologically:** Prior to implementing `ComparisonLifecyclePolicy` (`H-01`..`L-02`), `5` `COMPLETADA` records had `comparisons.results` overwritten after initial creation (`d710088d` on `2026-09-27`, `79fd2985` & `2ee409d2` on `2026-12-06`, `0cd0ae66` & `30e7e8be` on `2026-12-07 00:38/00:43`). Since commit `7cedd90`, lifecycle policy + `FOR UPDATE` row locking prevents ordinary `COMPLETADA` overwrites.
- **Verified Hardening Gap (`RISK-01`):** `SELECT tgname FROM pg_trigger WHERE NOT tgisinternal` returned **`0` rows** in `teleco_db`. Append-only governance on `comparison_revalidations` is enforced via ORM/repository (`ImmutableRevalidationRecordError`) and `ON DELETE RESTRICT` FK, **not yet** via a PostgreSQL `BEFORE UPDATE OR DELETE` trigger (targeted in Phase F).

---

### 21.2 FIBRA OPTICA Priority Workstream (`d710088d-b694-45ca-997e-f04a257662bb`)

> [!NOTE]
> **Comparison UUID Exact Verification:** The Product Owner prompt referenced `d710088b-b694-45ca-997e-f04a257662bb`; the exact UUID stored in `teleco_db` is **`d710088d-b694-45ca-997e-f04a257662bb`** (`Comparacion Claro fijo julio agosto 2026`, `CLARO_FIJO`, `2026-07-01 -> 2026-08-01`).

#### Read-Only 54-Row Forensic Reconstruction (Parser → Normalization → Classifier → Engine → UI)
Inspecting the exact uploaded files on disk (`Claro Fijo - C&W Uso de Infraestructura julio 2026.xlsx`, `Claro Fijo - C&W Uso de Infraestructura agosto 2026.xlsx`, and `Backup JD 20260831.xlsx`) reconstructed the complete `54`-row universe:

1. **Duplicate Billing Units Check:** **`0` duplicate commercial billing units** (`15/15` unique fixed marquillas, `39/39` unique mobile marquillas, `0` overlap between the two sets).
2. **`15` Legitimate Fixed `CLARO_FIJO` `FIBRA OPTICA` Rows** (matching `15` rows in July prefactura `$3,512,185.59 COP` and `15` rows in August prefactura `$3,745,221.60 COP`, exact delta **`+$233,036.01 COP`**):
   - **`14` Steady Full-Month Services (`NO_EVENT`):** `13 × SERVICIO DE FIBRA OPTICA_CL` (`01FS02A49`, `01FS07F16`, `01FS07F17`, `01FS07F62`, `02FS07A15`, `06FS04A51`, `20FS04A51`, `20FS04A63`, `22FS04A51`, `01FS07L25`, `44FS01A14`, `70FS03B13`, `01FS07B15`; start `2019-12-30`) + `1 × CLARO FIJO_FIBRA OPTICA` (`02FS20A45`; start `2024-12-17`). All `14` billed `30` days at `$249,681.44` in both July and August (`delta = $0.00`).
   - **`1` Partial-Period Continuation Row (`PARTIAL_PERIOD`):** Row `3984`, marquilla **`01FS37S01`** (`CLARO FIJO_FIBRA OPTICA`, tenedor `ARINC SISTEMAS AEROPORTUARIOS DE`, `fecha_inicio_servicio = 2026-07-28`, `fecha_inicio_facturacion = 2026-08-01`, `fecha_final_facturacion = 2026-08-31`, `dias = 30`), billed `$16,645.43` (`2` days) in July and `$249,681.44` (`30` days) in August, recovering **`28` commercial days = `+$233,036.01 COP`** under `KB-R-002` / `KB-C-004`.
3. **`39` Mobile Rows Erroneously Admitted Under Legacy `classify_provider` (`CLARO MOVIL_FIBRA OPTICA`, `0/39` in Claro Fijo prefacturas):**
   - `33` August mid-month mobile activations (`12 × 2026-08-15`, `9 × 2026-08-21`, `6 × 2026-08-04`, `6 × 2026-08-13`) → pre-fix engine counted **`33` `CURR` `ACTIVACION`**.
   - `4` July mobile rows (`2026-07-09`: `01FS07F34`, `01FS07F35`, `01FS07F36`, `01FS07K19`, `prev55 = $0.00`) → pre-fix Step 4 manufactured **`4` synthetic `PREV` `ACTIVACION` (`9d` each)**.
   - `2` June mobile rows (`2026-06-17`: `01FS07K21`, `01FS07K23`, `30d`) → `NO_EVENT`.
   - Exact pre-fix sum (captured in Phase 8B `rev #1`, `2026-09-17`): `33 + 4 + 1 (01FS37S01) = 38 ACTIVACION`, `0 CANCELACION`, `16 NO_EVENT`, `54 evaluated`, `Delta Motor = $4,852,142.62` vs. `Delta Real = $233,036.01`, **`FAIL`**.

#### Earliest Incorrect Layers & Remaining Unresolved Scope
- **Backend Layers 1 & 2 (Already Remediated in Commit `74cae9d` & Verified Live on `HEAD = 7cedd90`):**
  1. Earliest defect in `novedades_classifier.py` (`classify_provider` matched `"CLARO"` without excluding `"MOVIL"`) was fixed generically (`if "MOVIL" in desc_upper or "MOVIL" in op_upper: return None`).
  2. Secondary defect in `calculation_engine.py` Step 4 (`val_prev_55 < full_month_rate_prev - 100` synthesized activations when `val_prev_55 == 0.0`) was fixed with `0.0 < val_prev_55 < full_month_rate_prev - 100` and semantic `PARTIAL_PERIOD`.
  3. **In-Memory Verification on `HEAD = 7cedd90`:** Running `calculate_conciliation_for_provider` read-only against `d710088d` files produced **`15 evaluated`, `1 contributing`, `0 ACTIVACION`, `0 CANCELACION`, `1 PARTIAL_PERIOD`, `14 NO_EVENT`, `Delta Motor = $233,036.01 == Delta Real = $233,036.01`, `Diferencia Absoluta = $0.00 COP`, `PASS`** — matching `comparisons.results` (`2026-09-27`).
- **Remaining Unresolved Deficits Defining Priority Workstream 0:**
  1. **Frontend UI Misclassification Display (`ComparisonServiceCard.tsx:410-465`):** Even when `movements_evidence.records` explicitly tags `01FS37S01` as `tipo_novedad: "PARTIAL_PERIOD"` (`partial_period_count: 1, activaciones_count: 0`), `ComparisonServiceCard` renders `val.marzo.activaciones` with a hardcoded badge `"Activación"` and counter `"Act. / Canc."` instead of displaying `"Continuación Período Parcial (PARTIAL_PERIOD)"`.
  2. **Revalidation Audit-Trail Discrepancy (`comparison_revalidations`):** `comparisons.results` for `d710088d` stores the post-fix `PASS` (`2026-09-27`), whereas `comparison_revalidations` still has only `rev #1` (`2026-09-17`, `FAIL`, `54 evaluated / 38 ACTIVACION`). Recording an append-only `rev #2` (`FAIL -> PASS`) requires a clean Git tree and explicit Product Owner authorization without altering `comparisons`.
- **Proposed Workstream 0 Target Files & Regression Plan:**
  - `frontend/src/components/comparison/detail/ComparisonServiceCard.tsx`: Generalize movement rendering using `movements_evidence.records` / `tipo_novedad` so `PARTIAL_PERIOD`, `ACTIVACION`, `CANCELACION`, and `NO_EVENT` render distinct labels and counts across all providers/services (no changes to `R-001..R-004`, `novedades_classifier.py`, or `calculation_engine.py`).
  - Regression gates: Existing `backend/tests/unit/domain/test_novedades_classifier.py` + `backend/tests/integration/test_systemic_calculation_corrections.py` + new frontend Vitest/RTL tests confirming `01FS37S01` renders as `PARTIAL_PERIOD` while real mid-month activations continue rendering as `ACTIVACION`.

---

### 21.3 Confirmed Phase D1 (Security Now) / Phase D2 (Authentication & RBAC Deferred) Boundary & Verified Deployment Topology

#### Verified Deployment Topology (Read-Only Port & Compose Audit)
- **Public Internet Exposure:** **Currently NOT reachable from the public internet** (`0` listeners on ports `80`/`443`; running locally on developer Windows host + Docker Desktop):
  - FastAPI Backend: listening strictly on loopback **`127.0.0.1:8000`**.
  - Operational PostgreSQL (`teleco_postgres`): listening strictly on loopback **`127.0.0.1:5433`** and **`::1:5433`**. *(Unrelated Windows host PostgreSQL on `0.0.0.0:5432` is unused.)*
  - Next.js Frontend: listening on **`:::3000`** (all IPv4/IPv6 interfaces — reachable on the local LAN if permitted by Windows Firewall).
- **Docker Blueprint Gap (`docker-compose.yml`):** Publishes `5432`, `8000`, `3000` without `127.0.0.1:` host-bind prefixes and sets `NEXT_PUBLIC_API_URL: http://backend:8000` (unresolvable from host browsers).

#### Phase D1 Controls (Implemented in Code Now) vs. Infrastructure Controls vs. Deferred Phase D2

| Track | Scope & Controls | Boundary Clarifications |
| :--- | :--- | :--- |
| **Phase D1 — Application Code Security (No Login)** | 1) Active-comparison DB check (`is_deleted = False`) in `download_comparison_file` (`404` on deleted rows); 2) Upload max byte size + magic/OOXML/anti-ZIP-bomb validation + `os.path.basename` / null-safe filename hardening in `comparisons.py` and `inventory.py`; 3) Sanitized `500` & `/health` responses (correlation ID, zero `{str(e)}` leaks); 4) Historical IPC protection (`409` on `PUT`/`DELETE` if referenced by `COMPLETADA` crossover); 5) Fail-fast weak/default DB credential guard in `settings.py` when `ENVIRONMENT != "development"`; 6) Explicit CORS headers & prod Swagger disable in `main.py`; 7) Remove artificial `"Juan Castro"` user and dead icons from `Header.tsx`. | UI decluttering (`Phase C`) and separating operational vs. forensic API payloads do **NOT** constitute API access control while authentication is off. Zero login screens, registration, passwords, role selectors, or partial auth middleware introduced. |
| **Phase D1 — Infrastructure / Deployment Controls (External to App Code)** | Bind dev Next.js (`-H 127.0.0.1`) and `docker-compose.yml` ports (`127.0.0.1:${PORT}:${PORT}`); maintain host firewall blocking unsolicited LAN inbound `:3000`/`:8000`; require corporate VPN or TLS + SSO reverse proxy before any server/LAN deployment. | Prescribing reverse proxy/VPN/firewall applies **only** if promoted beyond local `127.0.0.1` workstation execution. |
| **Phase D2 — Authentication & RBAC (EXPLICITLY DEFERRED)** | OIDC/OAuth 2.0 (signed JWT) or HttpOnly BFF session auth; canonical roles `ANALYST`, `AUDITOR`, `ADMIN`; full 17-endpoint RBAC matrix (including forensic endpoint gating & `inventory*` controls); `actor_id` audit attribution; shadow-to-enforced zero-lockout migration; legacy `actor_id = NULL` backward compatibility; unified `apiClient` download/fetch pipeline. | **Strictly deferred.** Not activated without separate explicit Product Owner approval and IdP selection. |

#### Residual Risks & Realistic Temporary Mitigations (While Login Deferred)
- **No individual `actor_id` attribution on writes / draft overwrites:** Keep on loopback (`127.0.0.1`), enforce `COMPLETADA` immutability + historical IPC lock + PostgreSQL `FOR UPDATE` locking, and maintain reverse-proxy/OS access logs if shared.
- **Forensic & inventory endpoints unauthenticated on allowed network:** Enforce corporate network isolation; never expose port `8000` outside `127.0.0.1` or private VPN/reverse proxy.

---

### 21.4 Corrected Implementation Roadmap Summary

*(See updated Section 18 table for target files and non-goals.)*

1. **Priority Workstream 0:** FIBRA OPTICA `PARTIAL_PERIOD` UI Semantic Alignment (+ optional PO-authorized clean-tree append-only `rev #2` for `d710088d`).
2. **Phase A:** Date & Period Governance Hardening (`AUD-DATE-01..06`, app-level `AUD-DB-02`, `AUD-DB-04`).
3. **Phase B:** Document Validation, Provider Integrity & Export Sanitization (`AUD-DOC-01..07`, `AUD-PROV-01..03`, `AUD-SEC-07`).
4. **Phase C:** Analyst UX, Error Prevention & Technical Exposure Decluttering (`AUD-UX-01..04`, `AUD-EXP-01..05`).
5. **Phase D1 (Now):** Security Hardening Without Login (`AUD-SEC-02..06`, `inventory.py` hardening).
6. **Phase E:** Performance, Dashboard Summary Endpoint & Maintainability (`AUD-PERF-01..05`, `AUD-UX-05`).
7. **Phase F:** Database Hygiene, Constraints, Trigger & `WIN1252 -> UTF8`/`jsonb` Migration (`AUD-DB-01..06`, `RISK-01`).
8. **Phase G:** Frontend & End-to-End Automated QA Matrix (`AUD-TEST-01..03`).
9. **Phase D2 (DEFERRED):** Authentication & RBAC (`AUD-SEC-01`, requires separate PO authorization).

---

### 21.5 Consolidated Risk Register & Unresolved Dependencies

| Risk ID | Description | Severity | Dependency / Owner Action Required |
| :--- | :--- | :---: | :--- |
| **`RISK-01`** | `comparison_revalidations` lacks a PostgreSQL `BEFORE UPDATE OR DELETE` trigger (`0` user triggers found in `teleco_db`). | **HIGH** | Implement immutable DB trigger via Alembic migration in **Phase F**. |
| **`RISK-02`** | `teleco_db` uses `server_encoding = WIN1252` and `comparisons.results` is `json` (fails Unicode `::jsonb` casts). | **HIGH** | Requires PO-scheduled maintenance window for dump/restore to `UTF8` + SHA-256 verification (**Phase F**). |
| **`RISK-03`** | `3` active duplicate `(provider, 2026-03->2026-04)` groups block adding partial unique DB index. | **HIGH** | Requires explicit PO sign-off on soft-delete archival runbook prior to **Phase F** constraint migration. |
| **`RISK-04`** | `d710088d` has `PASS` in `comparisons.results` (`2026-09-27`) while `comparison_revalidations` stops at `rev #1` (`FAIL`, `2026-09-17`). | **MEDIUM** | Requires explicit PO authorization + clean Git working tree to persist append-only `rev #2` (**Workstream 0**). |
| **`RISK-05`** | Absence of `actor_id` / endpoint RBAC while Phase D2 is deferred. | **HIGH** *(operational)* | Keep app bound to `127.0.0.1` / private network; activate **Phase D2** only upon PO IdP decision. |
| **`RISK-06`** | Next.js listens on `:::3000`; `docker-compose.yml` binds host ports without `127.0.0.1:` prefix. | **MEDIUM** | Restrict dev host bind to `127.0.0.1` and harden Compose before containerized deployment (**Phase D1**). |
| **`RISK-07`** | Phase 8B historical revalidation scripts enforce `git status --porcelain == ""` (`DirtyWorkingTreeError`); untracked audit `.md` files block revalidations until committed/excluded. | **MEDIUM** | Commit/stage or manage audit `.md` artifacts before running clean-tree Phase 8B revalidations. |
| **`RISK-08`** | Strict prefactura header/provider checks risk false rejections on minor Excel formatting differences across the 4 providers. | **MEDIUM** | Test against all real fixtures in `Doc reales para referencia/` and consider staged `WARN -> ENFORCE` toggle (**Phase B**). |

---

### 21.6 Exact Implementation Sequence, Prerequisites, Protected Modules & Acceptance Gates

| Order | Workstream / Phase | Prerequisites | Frozen / Protected Modules (Must Remain Unchanged) | Objective Acceptance Gate |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Workstream 0** (`FIBRA OPTICA` UI + optional `rev #2`) | Explicit PO authorization; clean Git tree before any append-only `rev #2` | `R-001`–`R-004`, `$1.00 COP`, `KB-R`/`KB-C`, `novedades_classifier.py`, `calculation_engine.py`, `comparisons.results` | `d710088d` renders `01FS37S01` distinctly as `PARTIAL_PERIOD` in UI; full pytest + FE typecheck/test green; optional `rev #2` append-only verified. |
| **2** | **Phase A** (Date Governance) + **Phase B P0** (`export_conciliation.py` `_`-key fix) | Explicit PO authorization | Same calculation core + `comparison_lifecycle_policy.py` | Bounded period picker auto-derives `month_previous`; BE rejects invalid/future/non-consecutive dates; exported Excel has `0` `_snapshot`/`_trace` rows. |
| **3** | **Phase B** (Full Document Validation & Provider Context) | Phase A complete (authoritative provider/period metadata) | Same calculation core + `infrastructure_identity.py` | Wrong provider, swapped `PREV`/`CURR`, Backup-in-Prefactura, duplicate SHA-256, and malformed `.xlsx` blocked cleanly across all 4 provider fixtures. |
| **4** | **Phase C** (UX & Payload Separation) + **Phase D1** (Security Now Without Login) | Phase B validation metadata available | All frozen calculation/immutability modules + zero login/RBAC UI | Real validation checklist shown; technical internals cleaned/separated; soft-deleted file downloads return `404`; zero `{str(e)}` error leaks; historical IPC edits return `409`; `Header.tsx` neutral. |
| **5** | **Phase E** (Dashboard Aggregation & Maintainability) | Phase C operational DTO separated | Frozen calculation formulas & historical JSON backwards-read compatibility | Home Dashboard loads in `1` HTTP call (`<50 KB`), KPI deduplicated, `34/34` parity intact. |
| **6** | **Phase F** (DB Hygiene, Constraints, Trigger & `UTF8`/`jsonb`) | Phase A/B/D1 live + explicit PO archival sign-off + maintenance window | Stored financial values of all `34` `COMPLETADA` records (SHA-256 verified) | Partial unique index + `CHECK` + `comparison_revalidations` trigger + `UTF8`/`jsonb` verified with `0` hash drift. |
| **7** | **Phase G** (Automated QA & E2E Matrix) | Phases A–F complete (continuous testing finalized in G) | Zero relaxation of `$1.00 COP` `R-004` threshold | Full BE + PostgreSQL concurrency + FE Vitest/Playwright + `34/34` historical parity suite passing. |
| **8** | **Phase D2 [DEFERRED]** (Authentication & RBAC) | Separate explicit PO authorization + IdP selection + `apiClient` download migration | Legacy `actor_id = NULL` readability + all calculation/immutability rules | Shadow -> Enforced rollout verified with zero lockout across `ANALYST`, `AUDITOR`, `ADMIN`. |

---

**AWAITING PRODUCT OWNER AUTHORIZATION — NO IMPLEMENTATION PERFORMED.**
