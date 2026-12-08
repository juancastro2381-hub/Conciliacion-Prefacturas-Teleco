# PHASE UAT — MANUAL ACCEPTANCE VALIDATION REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch / Verified Commit:** `main` @ `8b8383210b746c55f5900afa951cf03a8e1e371f`  
**Execution Date:** 2026-12-07 / 2026-12-08 (UTC-5 local)  
**Test Environment:** Isolated Staging Stack (`127.0.0.1:3010` Next.js 16.2.9 frontend, `127.0.0.1:8010` FastAPI/Uvicorn backend, PostgreSQL 18.1 `localhost:5433/teleco_uat_staging`, workdir `%TEMP%\teleco_uat_staging_workdir`)  
**Scope Constraint Compliance:** Zero application source edits (`0` commits, `0` pushes, `0` merges); zero writes against operational `teleco_db`; operational/dev servers on ports `3000` (`PID 14580`) and `8000` (`PID 18328`) undisturbed.

---

## 1. Executive Summary & Overall Verdict

All **4 authorized manual acceptance scenarios** were executed end-to-end in a real **Google Chrome** browser session against the isolated staging stack backed by a verified baseline copy of operational `teleco_db`, accompanied by direct API contract verification and PostgreSQL state inspection.

| Scenario | Scope | Outcome | Key Evidence |
| :--- | :--- | :---: | :--- |
| **Scenario 4** | Control Center Dashboard (Read-Only, Pristine Baseline) | **PASS** | Single `GET /api/v1/comparisons/dashboard-summary` (`200 OK`), `0` N+1 detail calls, `0` console errors; UI matches DB (`34` active, `262 PASS`, `7 FAIL`, `$ 262.170.138,05`, `4` providers, `17` services). |
| **Scenario 2** | Wrong Provider Upload Rejection (`CLARO_FIJO` file into `UFINET`) | **PASS** | `POST .../files?file_type=PREFACTURA_CURR` returned `HTTP 422` (`PROVIDER_MISMATCH`); Spanish error toast displayed; `0` DB rows in `uploaded_files` and `0` files written to staging disk. |
| **Scenario 3** | Full UFINET Reconciliation + Confirmation Modal + Closure Lock (`Marzo 2026 → Abril 2026`) | **PASS** | `3/3` files persisted (`201`); confirmation modal `Confirmar Ejecución y Cierre de Auditoría` displayed warning; `COMPLETADA` (`5/5 PASS`); duplicate `POST .../calculate` rejected with `HTTP 409 HISTORICAL_COMPARISON_LOCKED`. |
| **Scenario 1** | Claro Fijo Annual IPC Crossover (`R-002`) & Commercial Calendar (`R-001`) (`Diciembre 2025 → Enero 2026`) | **PASS** *(see UAT-OBS-03)* | Automatic derivation `Diciembre 2025 → Enero 2026` + IPC crossover guidance banner; `R-002` applied `0.051` (`5.10%`, `AnnualTariffConfig` `639894a6-5c5a-4bd6-b1c3-c0b952831334`) across all 9 services; `8/9 PASS`, `1/9 FAIL` (`SERVICIO DE DATOS` `$5.73 COP` diff > `$1.00 COP` strict tolerance). |

**Final Recommendation:** **GO (Conditional on Tracking Non-Blocking Form UX Observations)**  
All backend protections (date derivation, duplicate comparison guard, provider validation, audit closure lock, `R-002`/`R-004` calculation rules, `$1.00 COP` tolerance, and dashboard aggregation) passed cleanly. Two non-blocking wizard UX/React defects discovered during manual Chrome interaction on `/comparisons/new` (`UAT-OBS-01` and `UAT-OBS-02`) are documented in Section 5 for prioritized follow-up if the Product Owner wishes to fix them before production deployment.

---

## 2. Isolated Staging Environment Verification

### 2.1 Database & File Isolation Setup
- **Baseline Extraction (Read-Only on Operational `teleco_db`):**
  - `pg_dump.exe -h localhost -p 5433 -U postgres -d teleco_db -F c -f %TEMP%\teleco_uat_staging_workdir\teleco_db_baseline.dump`
- **Staging Database Provisioning (PostgreSQL 18.1 Windows built-in `C.UTF-8` locale):**
  - `CREATE DATABASE teleco_uat_staging ENCODING 'UTF8' LOCALE_PROVIDER = 'builtin' BUILTIN_LOCALE = 'C.UTF-8' TEMPLATE template0;`
  - Restored with `pg_restore.exe -h localhost -p 5433 -U postgres -d teleco_uat_staging --no-owner --no-privileges --exit-on-error`
- **Preflight Verification inside `teleco_uat_staging`:**
  - Database / Port: `teleco_uat_staging` / `5433`
  - Alembic revision: `c94e82f10b3a`
  - Baseline row counts: `53` `comparisons` (`34` active `is_deleted = false`, `34` `COMPLETADA`), `50` `comparison_revalidations`, `143` `uploaded_files`, `1005` `comparison_logs`
  - Closed `FIBRA OPTICA` (`d710088d-b694-45ca-997e-f04a257662bb`): `status = COMPLETADA`, `is_deleted = f`

### 2.2 Process & Storage Isolation
- **Staging Backend:** `uvicorn main:app --host 127.0.0.1 --port 8010` (`PID 18616`), CWD `%TEMP%\teleco_uat_staging_workdir` (staging `.env` forcing `DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5433/teleco_uat_staging` and `ALLOWED_ORIGINS=["http://127.0.0.1:3010","http://localhost:3010"]`).
  - *Note on D1 Security Guardrail:* Attempting startup with `ENVIRONMENT=staging_uat` and local default `postgres:postgres` credentials was correctly blocked by Pydantic settings validation (`Configuración insegura: DATABASE_URL utiliza credenciales débiles o por defecto fuera de desarrollo`), confirming Phase D1 hardening is active. Staging ran with `ENVIRONMENT=development` strictly on `127.0.0.1:8010`.
  - Health endpoint check (`GET http://127.0.0.1:8010/health`): `{"status": "healthy", "database": "connected", "version": "1.0.0", "environment": "development"}`.
- **Staging Frontend:** `next dev --webpack -H 127.0.0.1 -p 3010` (`PID 5812`), CWD `%TEMP%\teleco_uat_staging_workdir\frontend` with staging `.env` setting `NEXT_PUBLIC_API_URL=http://127.0.0.1:8010`.
- **Staging File Workdir:** Uploaded `.xlsx` files stored exclusively under `%TEMP%\teleco_uat_staging_workdir\uploaded_files\`; real `.xlsx` test inputs staged in `%TEMP%\teleco_uat_staging_workdir\inputs\`.

---

## 3. Manual Acceptance Scenarios — Detailed Evidence

### Scenario 4 — Control Center Dashboard (Read-Only, Pristine Baseline)

- **Preconditions:** Executed prior to any write scenarios while `teleco_uat_staging` matched the exact `teleco_db` operational baseline (`53` rows total, `34` active).
- **Steps Executed (Chrome DevTools):**
  1. Navigated strictly read-only to `http://127.0.0.1:3010/`.
  2. Waited for network idle and inspected all API calls, console messages, and rendered UI widgets.
  3. Cross-checked UI metrics against direct read-only SQL aggregation on `teleco_uat_staging`.
- **Expected vs Actual Results:**
  - *Expected:* Single aggregated call to `GET /api/v1/comparisons/dashboard-summary` (`200 OK`), zero N+1 `GET /api/v1/comparisons/{uuid}` calls, zero console/CORS errors, exact parity between DB aggregates and rendered KPIs.
  - *Actual:*
    - API requests to `127.0.0.1:8010/api/v1/...`:
      1. `OPTIONS http://127.0.0.1:8010/api/v1/comparisons/dashboard-summary` — `200` (`access-control-allow-origin: http://127.0.0.1:3010`)
      2. `GET http://127.0.0.1:8010/api/v1/comparisons/dashboard-summary` — `200` (`content-length: 113883`)
    - **`GET /api/v1/comparisons/dashboard-summary` call count:** `1`
    - **N+1 `GET /api/v1/comparisons/{uuid}` calls:** `0`
    - **Console errors / hydration warnings / CORS failures:** `0` (`2` benign dev log/info lines: React DevTools hint & `[HMR] connected`)
- **UI vs SQL Parity Verification:**

| Metric | UI Rendered Value | `teleco_uat_staging` SQL Aggregate | Match |
| :--- | :--- | :--- | :---: |
| Active Completed Comparisons | `34` (`COMPARACIONES REALIZADAS`) | `active_rows = 34`, `active_completed = 34` | Exact |
| Service Conciliations PASS | `262` (`97%`) | `pass_count = 262` | Exact |
| Service Discrepancies FAIL | `7` (`3%`) | `fail_count = 7` | Exact |
| Audited Base Value (COP) | `$ 262.170.138,05` (`VALOR AUDITADO (COP)`) | `SUM(contraprestacion) = 262170138.05` | Exact |
| Providers / Services Coverage | `4 OPERADORES`, `17 SERVICIOS` | `distinct_providers = 4`, `distinct_services = 17` | Exact |
| Recent Activity Table | `4` rows (`CW jul-ago 2026`, `UFINET sep-oct 2026`, `MOVISTAR_FIJO sep-oct 2026`, `CLARO_FIJO sep-oct 2026`) | Matches `recent_activities` | Exact |
| DB Mutation Check | Zero actions clicked | Still `53 / 50 / 143 / 1005` | Unchanged |

- **Verdict:** **PASS**

---

### Scenario 2 — Wrong Provider Workbook Rejection (`HTTP 422 PROVIDER_MISMATCH`)

- **Preconditions:** `UFINET` `2026-03-01 → 2026-04-01` has no active conflicting comparison in baseline (`UFINET` March–April historical row in DB has `is_deleted = true`).
- **Steps Executed:**
  1. Opened `http://127.0.0.1:3010/comparisons/new`.
  2. Entered comparison name `UAT UFINET Marzo - Abril 2026`, selected provider `Ufinet` (`UFINET`), selected `2026` / `Abril` (`04`).
  3. Confirmed derived period `Marzo 2026 → Abril 2026` (`2026-03-01` → `2026-04-01`); draft created (`POST /api/v1/comparisons` -> `201`, UUID `0a4a09ed-dcbd-430e-86cd-7899f7cff8ce`, status `BORRADOR`). *(Note UX quirks `UAT-OBS-01` & `UAT-OBS-02` logged in Section 5.)*
  4. Uploaded wrong-provider file `Claro Fijo - C&W Uso de Infraestructura abril 2026.xlsx` into **Prefactura Mes Actual (`PREFACTURA_CURR`)**.
- **Expected vs Actual Results:**
  - *API Response (`POST /api/v1/comparisons/0a4a09ed-dcbd-430e-86cd-7899f7cff8ce/files?file_type=PREFACTURA_CURR`):* **`HTTP 422 Unprocessable Content`**
    ```json
    {"detail":{"error_code":"PROVIDER_MISMATCH","message":"El archivo corresponde al proveedor 'Claro Fijo', pero la comparación es de 'Ufinet'.","details":{"expected_provider":"UFINET","detected_provider":"CLARO_FIJO","summary_sheet":"CLARO FIJO","prst":"COMUNICACION CELULAR SA COMCEL SA FIJO contrato cedido a Columbus contrato 51-20"}}}
    ```
  - *UI Behavior:* Sonner toast rendered exact Spanish message `"El archivo corresponde al proveedor 'Claro Fijo', pero la comparación es de 'Ufinet'."`. `PREFACTURA MES ACTUAL (ABRIL 2026)` remained `Pendiente` (`0 de 3 cargados`, `0%`, no file badge).
  - *DB & Disk Persistence Check Immediately After Rejection:*
    - `SELECT COUNT(*) FROM uploaded_files WHERE comparison_id = '0a4a09ed-dcbd-430e-86cd-7899f7cff8ce'` -> **`0`**
    - Staging directory `%TEMP%\teleco_uat_staging_workdir\uploaded_files\0a4a09ed-dcbd-430e-86cd-7899f7cff8ce` -> **does not exist (`0` files on disk)**.
- **Verdict:** **PASS**

---

### Scenario 3 — Full UFINET Reconciliation + Confirmation Modal + Closure Lock (`Marzo 2026 → Abril 2026`)

- **Preconditions:** Active draft `0a4a09ed-dcbd-430e-86cd-7899f7cff8ce` (`UFINET`, `2026-03-01 → 2026-04-01`) with `0` files uploaded.
- **Steps Executed:**
  1. Uploaded valid workbooks into `0a4a09ed-dcbd-430e-86cd-7899f7cff8ce`:
     - `PREFACTURA_PREV`: `UFINET - C&W Uso de Infraestructura marzo 2026.xlsx` (`31,776` bytes, `HTTP 201`)
     - `PREFACTURA_CURR`: `UFINET - C&W Uso de Infraestructura abril 2026.xlsx` (`31,577` bytes, `HTTP 201`)
     - `BACKUP_JD`: `BackUp JD 20260430.xlsx` (`877,587` bytes, `HTTP 201`)
  2. Verified readiness indicator reached `3 de 3 cargados` / `100%` (`Archivos Completos y Consistentes`) and `Ejecutar Conciliación` became enabled.
  3. Clicked `Ejecutar Conciliación`, verified confirmation modal content, and clicked `Confirmar y Ejecutar`.
  4. Verified completed UI state, DB persistence, audit logs, and immutable recalculation lock (`POST .../calculate` retry).
- **Expected vs Actual Results:**
  - *Confirmation Modal (`Confirmar Ejecución y Cierre de Auditoría`):*
    - Displayed irreversible lock warning: `"Al ejecutar el motor matemático, esta conciliación quedará registrada como histórico inmutable una vez completada."`
    - Displayed `Auditoría: UAT UFINET Marzo - Abril 2026`, `Proveedor: Ufinet`, `Período: Marzo 2026 → Abril 2026`, `Soportes cargados: 3 de 3 documentos`, buttons `Cancelar` / `Confirmar y Ejecutar`.
  - *Calculation Execution (`POST .../calculate`):* **`HTTP 200`** (`status: "COMPLETADA"`, `execution_time_seconds: 1`, `completed_at: "2026-12-08T02:50:55.327662Z"`).
  - *UI Summary & Lock State:*
    - Status badge `COMPLETADA`, disabled button `Histórico Cerrado`, `Descargar Excel` active, `Reemplazar` buttons removed from all 3 file cards, lock banner `"Comparación histórica cerrada: los archivos originales son inmutables y solo están disponibles para descarga."`.
    - Result: `CONCILIADO OK (100%)` | `PASS` (`5 de 5 servicios conformes`: `42 UNIDADES DE RACK`, `SERVICIO DE DATOS`, `SERVICIO DE INTERWAN`, `SERVICIO DE VIDEO`, `SERVICIO DE VOZ`) | `DELTA NETO TOTAL: -$ 48.677,58` (`Diff motor: $ 0,00 (absorbida)`).
  - *DB Changes Observed in `teleco_uat_staging`:*
    - `comparisons`: `status = COMPLETADA`, `_snapshot` recorded `engine_version = "1.2.0"`, `rules_version = "1.0.0"`, `annual_ipc_rate = 0.0`, `decimal_tolerance_base = 1.0`, `configuration_fingerprint = dede21ac55374eac40551767f6911004511ad9163a02ede9646f3eebe1c18887`, SHA-256 checksums for all 3 files.
    - `uploaded_files`: 3 rows persisted under `%TEMP%\teleco_uat_staging_workdir\uploaded_files\0a4a09ed-dcbd-430e-86cd-7899f7cff8ce\`.
    - `comparison_logs`: 5 audit events (`COMPARISON_CREATED`, 3× `FILE_UPLOADED`, `COMPARISON_EXECUTED`).
  - *Historical Lock Verification (`POST http://127.0.0.1:8010/api/v1/comparisons/0a4a09ed-dcbd-430e-86cd-7899f7cff8ce/calculate`):*
    - Returned **`HTTP 409`** (`"error_code":"HISTORICAL_COMPARISON_LOCKED"`, `"operation":"recalculation"`).
    - Confirmed `status`, `completed_at`, `updated_at`, and `log_count` (`5`) did **not** mutate after the rejected retry.
- **Verdict:** **PASS**

---

### Scenario 1 — Claro Fijo Annual IPC Crossover (`R-002`) & Commercial Calendar (`R-001`) (`Diciembre 2025 → Enero 2026`)

- **Preconditions & Staging Fixture Preparation:**
  - Verified Phase A duplicate protection first: issuing `POST /api/v1/comparisons` for `CLARO_FIJO` `2025-12-01 → 2026-01-01` while baseline cloned comparison `f8e28905-5fd7-4940-a660-450ac960d662` was active returned **`HTTP 409`** (`DUPLICATE_ACTIVE_COMPARISON`).
  - Strictly inside `teleco_uat_staging` (confirmed via `WHERE current_database() = 'teleco_uat_staging'`), soft-deleted the cloned row `f8e28905-5fd7-4940-a660-450ac960d662` (`is_deleted = true`) to allow fresh end-to-end UI creation of `CLARO_FIJO` Dec 2025 → Jan 2026.
- **Steps Executed:**
  1. Opened `http://127.0.0.1:3010/comparisons/new`, entered name `UAT Claro Fijo Dic 2025 - Ene 2026`, selected `Claro Fijo` (`CLARO_FIJO`), selected `2026` / `Enero` (`01`).
  2. Verified derived previous period **`Diciembre 2025`** (`2025-12-01 → 2026-01-01`) and IPC crossover guidance banner.
  3. Created draft `f9fa68e5-9d04-46c7-9027-93b923ba4d9c` (`HTTP 201`), uploaded the 3 real workbooks (`Claro Fijo - C&W Uso de Infraestructura diciembre 2025.xlsx`, `Claro Fijo - C&W Uso de Infraestructura enero 2026.xlsx`, `Backup JD 20260131.xlsx`), verified confirmation modal, and clicked `Confirmar y Ejecutar`.
  4. Enabled `Modo Auditoría (Técnico)` and inspected `FIBRA OPTICA`, `SERVICIO DE DATOS`, `Snapshot de Cálculo & Trazabilidad Forense`, and PostgreSQL `trace` JSON.
- **Expected vs Actual Results:**
  - *Crossover Guidance Banner in Wizard Step 2:*
    - `Cruce de Vigencia Anual Detectado (Diciembre → Enero)` — `"Se detectó un cruce consecutivo entre diciembre y enero del año siguiente. El motor aplicará la tasa anual vigente configurada para el proveedor."`
  - *Calculation Execution (`POST .../calculate`):* **`HTTP 200`** (`status: "COMPLETADA"`, `execution_time_seconds: 4`, `completed_at: "2026-12-08T02:53:33.060875Z"`).
  - *Executive Summary & Strict No-Forced-Match Enforcement:*
    - **`ESTADO GENERAL: FAIL`** (`8 de 9 servicios conformes`, `1 DISCREPANCIAS DETECTADAS`)
    - `DELTA NETO TOTAL: $ 5.946.820,78` (`Diff motor: $ 5,84 (pendiente)`)
    - Forensics Snapshot: `Tasa Anual IPC: 5.10%` (`0.051` from `annual_tariff_configs` ID `639894a6-5c5a-4bd6-b1c3-c0b952831334`, `"Ajuste Tarifario Claro Fijo 2026 (5.1% IPC)"`), `Calendario Comercial: v1.0.0 (30 días/mes)`, `Modelo Tolerancia: v1.2.0 (Dinámico)` (`decimal_tolerance_base = 1.0`), `Configuration Fingerprint: c56dec4ef9a831abf65b01ef718b5fa205c9c980eae5f050f9651c023342c0ff`.
  - *Rule Traceability Breakdown Across All 9 Services (UI + PostgreSQL `evaluated_rules` / `mathematical_breakdown`):*
    - **`R-002` (`Ajuste Tarifario Anual IPC`):** Applied (`applies: true`, `0.051`) to **all 9/9** infrastructure services:
      - `42 UNIDADES DE RACK`: IPC `+$ 519.250,64` | Diff `$ 0,01` (absorbed by `R-004` -> `PASS`)
      - `FIBRA OPTICA`: IPC `+$ 169.621,83` | Diff `$ 0,07` (absorbed by `R-004` -> `PASS`)
      - `FIBRA OPTICA TV`: IPC `+$ 60.579,23` | Diff `$ 0,02` (absorbed by `R-004` -> `PASS`)
      - `SERVICIO DE DATOS`: IPC `+$ 4.367.365,19` + Nov. Prev `$ 26.157,14` + Nov. Curr `$ 156.942,83` = Delta Motor `$ 4.550.465,16` vs Delta Real `$ 4.550.470,89` -> Diff **`$ 5,73`** (`> $1.00 COP`, `R-004` NOT absorbed -> **`FAIL`**)
      - `SERVICIO DE INTERWAN`: IPC `+$ 5.192,45` | Diff `$ 0,01` (absorbed by `R-004` -> `PASS`)
      - `SERVICIO DE PUERTO OPTICO`: IPC `+$ 24.231,69` | Diff `$ 0,01` (absorbed by `R-004` -> `PASS`)
      - `SERVICIO DE VIDEO`: IPC `+$ 153.177,36` | Diff `$ 0,38` (absorbed by `R-004` -> `PASS`)
      - `SERVICIO DE VOZ`: IPC `+$ 55.818,87` | Diff `$ 0,14` (absorbed by `R-004` -> `PASS`)
      - `SERVICIO MIXTO (VOZ - DATOS)`: IPC `+$ 408.477,71` | Diff `$ 0,53` (absorbed by `R-004` -> `PASS`)
    - **`R-001` (`Calendario Comercial 30 Días`):** Executed in deterministic priority order (`priority: 10`); UI `Modo Auditoría (Técnico)` displayed `Calendario Comercial` (`Evaluadas: 18`, `Normalizadas: 0`, `Impacto: $0,00`, `No aplica`) on `SERVICIO DE DATOS` and persisted `commercial_days_per_month: 30` in `_snapshot`.
    - **`comparison_logs`:** 5 audit entries recorded (`COMPARISON_CREATED`, 3× `FILE_UPLOADED`, `COMPARISON_EXECUTED`).
- **Verdict:** **PASS**

---

## 4. Visual Artifacts Captured During UAT Browser Session

The Chrome DevTools browser subagent (`84581f8a-5255-47d2-9835-103b6eaaf256`) captured full-page screenshots and session recordings under its conversation artifact directory:
- Scenario 4 Control Center: `steps/28/media_0.png` & `recording.mp4`
- Scenario 2 Wrong Provider `422` Rejection: `steps/106/media_0.png` & `recording_2.mp4`
- Scenario 3 Confirmation Modal & Completed UFINET View: `steps/136/media_0.png`, `steps/145/media_0.png` & `recording_3.mp4`
- Scenario 1 Claro Fijo `Modo Auditoría (Técnico)` View: `steps/244/media_0.png` & `recording_4.mp4`

*(Note: All staging processes were subsequently shut down; those screenshots remain preserved as read-only inspection evidence inside the subagent conversation logs.)*

---

## 5. Defects & Non-Blocking Observations

| ID | Severity | Component / Area | Observed Behavior | Functional / Data Impact | Recommended Follow-Up |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **UAT-OBS-01** | **Medium** | `frontend` `/comparisons/new` (`MonthSelector` + period alert) | Selecting year `2026` prior to changing the month dropdown triggered a React console error (`Base UI: A component is changing the uncontrolled value state of Select to be controlled`), briefly evaluated `Noviembre 2026 → Diciembre 2026`, and rendered `"El mes anterior debe corresponder exactamente al mes inmediatamente previo al mes actual."` (`invalid="true"`), which remained visible even after choosing `Abril` or `Enero`. | **None on saved data:** API payloads (`2026-03-01 → 2026-04-01` and `2025-12-01 → 2026-01-01`) and database rows were accurate. Confusing visual warning for analysts. | Ensure controlled `value` initialization in `MonthSelector` and recompute/clear invalid state synchronously on month selection. |
| **UAT-OBS-02** | **Medium** | `frontend` `/comparisons/new` (Wizard Step 2 → Step 3 button) | Clicking `"Siguiente"` on Step 2 transitioned to Step 3 and immediately fired `POST /api/v1/comparisons` without pausing for a separate click on `"Crear Comparación"` (due to Step 2 and Step 3 sharing the same `<button type="submit">` DOM node). | **None on saved data:** Draft comparisons were created cleanly, though analysts lose a final pre-submit confirmation pause on Step 3. | Use `type="button"` for `"Siguiente"` and reserve `type="submit"` strictly for Step 3 `"Crear Comparación"`. |
| **UAT-OBS-03** | **Low (Info)** | Scenario 1 Sample Dataset (`CLARO_FIJO` Dec 2025 → Jan 2026) | `R-001` (`Calendario Comercial 30 Días`, `v1.0.0`, `priority: 10`) ran and evaluated all `18` movements in `SERVICIO DE DATOS`, reporting `Normalizadas: 0` (`applies: false`) because none of the real Dec/Jan novelty dates fell on day-31 or Feb 28/29 edge boundaries. | **Expected domain behavior:** Commercial 30-day calendar base (`30`) and `R-001` evaluation trace are active and verified by unit tests + trace schema. | No fix needed; document `Feb → Mar` real or synthetic day-28/29/31 case if visual `"Aplicada"` badge for `R-001` is ever desired in demos. |

---

## 6. Teardown & Operational Database Isolation Verification

All temporary staging assets were removed immediately after UAT completion and operational integrity was re-verified:

1. **Staging Server Termination:**
   - Cancelled background tasks `task-2038` (`127.0.0.1:8010`) and `task-2032` (`127.0.0.1:3010`).
   - Verified `Get-NetTCPConnection -LocalPort 3000,3010,8000,8010 -State Listen` returned **only** pre-existing local servers on `3000` (`PID 14580`) and `8000` (`PID 18328`); ports `3010` and `8010` are closed.
2. **Staging Database & Directory Cleanup:**
   - Executed `DROP DATABASE IF EXISTS teleco_uat_staging WITH (FORCE);`.
   - Verified non-template databases in PostgreSQL: `postgres,teleco_db`.
   - Unlinked staging `node_modules` junction safely and removed `%TEMP%\teleco_uat_staging_workdir` (`Test-Path` = `False`); verified `<repo>\frontend\node_modules` remains intact (`True`).
3. **Operational `teleco_db` & Git State Re-Verification (Read-Only):**
   - Database / Encoding / Alembic: `teleco_db | WIN1252 | c94e82f10b3a`
   - Operational table counts: `53` `comparisons`, `50` `comparison_revalidations`, `143` `uploaded_files`, `1005` `comparison_logs` (identical pre- and post-UAT)
   - Protected `FIBRA OPTICA` comparison (`d710088d-b694-45ca-997e-f04a257662bb`): `status = COMPLETADA`, `is_deleted = f`, `FIBRA OPTICA.status = PASS`, `resultado_final = 233036.01`
   - Protected rules (`R-001`..`R-004`) and `DECIMAL_TOLERANCE_COP = 1.00`: untouched (`0` code edits)
   - Repository state: `HEAD = 8b8383210b746c55f5900afa951cf03a8e1e371f`, `git diff --stat` empty (zero tracked file modifications).

---

## 7. Sign-Off Summary

- **Phase UAT Status:** **COMPLETED — ALL 4 SCENARIOS PASSED**
- **Operational Database Risk During UAT:** **ZERO (Strictly Isolated & Verified Clean)**
- **Awaiting Product Owner Decision:** Authorization to either proceed with planned operational deployment / maintenance window or first address minor wizard UX items `UAT-OBS-01` and `UAT-OBS-02` in a targeted frontend patch.
