# PHASE F — WIN1252 AUDIT LOG COMPATIBILITY, CORS ERROR HANDLING & DUPLICATE CONFLICT UX REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch / Base Commit:** `main` @ `da26186daad2db7c74cd04362fdf3901357e4229`  
**Execution Date:** 2026-12-08 / 2026-12-09 (UTC-5 local)  
**Scope & Governance Compliance:** No Phase E3, no database encoding conversion (`teleco_db` stays `WIN1252`; `teleco_db_utf8_staging` stays `UTF8`), no migrations, no historical data changes, rules `R-001`–`R-004` and `DECIMAL_TOLERANCE_COP = 1.00` untouched, zero commits or pushes.

---

## 1. Root Causes & Exact Execution Paths

### 1.1 Primary Root Cause — `UntranslatableCharacterError` in `comparison_logs.message` (`WIN1252`)
1. Client submits `POST /api/v1/comparisons` -> `create_comparison` (`backend/src/presentation/api/v1/endpoints/comparisons.py`) -> `CreateComparisonUseCase.execute()` (`backend/src/application/use_cases/comparisons/create_comparison.py:66`).
2. Line 66 constructed:
   `log_message = f"Comparación creada en estado BORRADOR: '{dto.name}' | Proveedor={dto.provider.value} | Período={dto.month_previous.isoformat()} → {dto.month_current.isoformat()}"`
3. `ComparisonRepositoryImpl.create_with_audit_log()` (`comparison_repository_impl.py`) flushed `comparisons` and inserted `ComparisonLogModel` into `comparison_logs.message`.
4. Operational PostgreSQL `teleco_db` runs `server_encoding = WIN1252`. Unicode right arrow `→` (`U+2192`, UTF-8 bytes `0xe2 0x86 0x92`) is unrepresentable in `WIN1252`, causing PostgreSQL / `asyncpg` to raise `UntranslatableCharacterError` and roll back the entire creation transaction cleanly (`0` partial rows).

### 1.2 Secondary Root Cause — Missing CORS Headers on Unhandled HTTP 500
1. In Starlette/FastAPI `app.build_middleware_stack()`, Starlette wraps `ServerErrorMiddleware` (the handler bound to `@app.exception_handler(Exception)`) **outside** `user_middleware` (including `CORSMiddleware`).
2. Before Phase F, an unhandled `DBAPIError` / `Exception` escaping the inner router (`POST /api/v1/comparisons`) bypassed `CORSMiddleware` and was serialized by Starlette's outer `ServerErrorMiddleware` without `Access-Control-Allow-Origin`.
3. Chrome therefore rejected the response under CORS policy and threw `TypeError: Failed to fetch` in `frontend/src/lib/api/client.ts`.

### 1.3 Duplicate Comparison UX (`HTTP 409`)
1. `teleco_db` holds restored active comparisons (e.g., `MOVISTAR_FIJO`, `UFINET`, `CLARO_FIJO`, `CW` for Jan–Feb 2026).
2. `ComparisonRepositoryImpl.find_active_by_provider_and_period` + `create_comparison` already enforced HTTP `409` (`DUPLICATE_ACTIVE_COMPARISON`), but:
   - `comparisons.py` omitted `existing_name` from `detail`.
   - `frontend/src/lib/api/client.ts` dropped extra metadata fields from `errBody.detail`.
   - `frontend/src/components/comparison/form/ComparisonForm.tsx` showed only a generic toast without an inline conflict card or link to the existing comparison.

---

## 2. Files & Functions Changed

### Backend
- **Created** [`backend/src/infrastructure/database/audit_encoding.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/infrastructure/database/audit_encoding.py):
  - `normalize_audit_message_for_encoding(message, db_encoding)`
  - `get_session_server_encoding(session)` (`SELECT current_setting('server_encoding')` cached per bind via `WeakKeyDictionary`)
  - `prepare_audit_message(session, message)`
  - `clear_encoding_cache()`
- **Modified** [`backend/src/infrastructure/repositories/comparison_repository_impl.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/infrastructure/repositories/comparison_repository_impl.py) (`create_with_audit_log`): applies `await prepare_audit_message(self.session, log_message)` inside the atomic transaction (`rollback_if_in_transaction` preserved).
- **Modified** [`backend/src/application/use_cases/comparisons/upload_comparison_file.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/upload_comparison_file.py) (`FILE_UPLOADED`), [`calculate_comparison.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/calculate_comparison.py) (`COMPARISON_EXECUTED`), and [`create_inventory_snapshot.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/create_inventory_snapshot.py) (`SNAPSHOT_CREATED`): apply `await prepare_audit_message(self.session, ...)` before `ComparisonLogModel` persistence.
- **Modified** [`backend/main.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/main.py): added pure ASGI `SafeServerErrorMiddleware` inside `CORSMiddleware`.
- **Modified** [`backend/src/presentation/api/v1/endpoints/comparisons.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/presentation/api/v1/endpoints/comparisons.py) (`create_comparison`): added `existing_name` to the HTTP `409` `detail` payload.
- **Created** [`backend/tests/integration/test_phase_f_win1252_audit_cors_409.py`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/tests/integration/test_phase_f_win1252_audit_cors_409.py): `10` unit & integration tests (including real disposable PostgreSQL `WIN1252` DB persistence).

### Frontend
- **Modified** [`frontend/src/lib/api/client.ts`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/frontend/src/lib/api/client.ts): preserves structured `detail` payload in `ApiClientError.data` and parses top-level middleware JSON (`message`, `error_code`).
- **Modified** [`frontend/src/components/comparison/form/ComparisonForm.tsx`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/frontend/src/components/comparison/form/ComparisonForm.tsx): differentiates HTTP `409 DUPLICATE_ACTIVE_COMPARISON` (renders inline warning banner with existing comparison name, period, status, and `<Link href="/comparisons/<id>">Ver comparación existente</Link>`) vs API `submitError` vs connectivity failure.
- **Modified** [`frontend/src/__tests__/ComparisonWizard.test.tsx`](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/frontend/src/__tests__/ComparisonWizard.test.tsx): added tests for HTTP `409` conflict link rendering and sanitized HTTP `500` error display.

---

## 3. Encoding Compatibility Design & Before/After Examples

- **Runtime Server Encoding Lookup:** `get_session_server_encoding(session)` queries `SELECT current_setting('server_encoding')` against the active PostgreSQL connection (returning `"UTF8"` on non-PostgreSQL backends like SQLite) and caches by engine bind.
- **Lossless Native Preservation:** Strings valid in the resolved codec (`cp1252` for `WIN1252`, `utf-8` for `UTF8`) pass through unmodified, preserving all Spanish characters (`á`, `é`, `í`, `ó`, `ú`, `ü`, `ñ`, `Ñ`, `¿`, `¡`, `—`).
- **Deterministic Non-Lossy Fallback Mapping:** Unsupported symbols map explicitly (`→` -> `->`, `←` -> `<-`, `↔` -> `<->`, `≤` -> `<=`, `≥` -> `>=`, `✅` -> `[OK]`, `❌` -> `[X]`, `⚠` -> `[WARN]`, etc.), NFKD base decomposition if encodable, and `[U+XXXX]` for unmapped characters (never silently dropping content).
- **Business Data Untouched:** User-supplied names (`comparisons.name`), prefactura/Excel parsing, infrastructure/provider names, financial values, `R-001`–`R-004`, and calculation snapshots are never modified.

| Scenario / DB Encoding | Input Audit Message | Persisted Audit Message |
| :--- | :--- | :--- |
| Creation (`WIN1252`) **Before** | `... \| Período=2026-07-01 → 2026-08-01` | **FAILED:** `UntranslatableCharacterError` (`0xe2 0x86 0x92` rejected, tx rolled back) |
| Creation (`WIN1252`) **After** | `Comparación creada en estado BORRADOR: 'Validación Fase F — Español Ñandú' \| Proveedor=UFINET \| Período=2026-10-01 → 2026-11-01` | `Comparación creada en estado BORRADOR: 'Validación Fase F — Español Ñandú' \| Proveedor=UFINET \| Período=2026-10-01 -> 2026-11-01` |
| Mixed Symbols (`WIN1252`) **After** | `Tol ≤ $1,00 ✅ 🚀 mixed ESPAÑOL` | `Tol <= $1,00 [OK] [U+1F680] mixed ESPAÑOL` |
| Creation (`UTF8` staging) **After** | `Comparación Español Ñandú \| 2026-03-01 → 2026-04-01 🚀` | Unchanged verbatim (`UTF8` codec) |

---

## 4. CORS Middleware Architecture & HTTP 409 Response Contract

### 4.1 Middleware Wrapping Order (`backend/main.py`)
Registered in LIFO order:
1. `app.add_middleware(SafeServerErrorMiddleware)` (innermost)
2. `app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, allow_credentials=not _allow_wildcard, ...)` (middle)
3. `app.add_middleware(SecurityHeadersMiddleware)` (outermost)

Runtime call flow: `SecurityHeadersMiddleware` -> `CORSMiddleware` -> `SafeServerErrorMiddleware` -> Starlette `ExceptionMiddleware` -> FastAPI router. Because `SafeServerErrorMiddleware` sits **inside** `CORSMiddleware`, any unhandled exception escaping FastAPI routes is converted into a sanitized `500` JSON response (`{"error_code": "INTERNAL_SERVER_ERROR", "message": "Error interno del servidor."}`) before passing back through `CORSMiddleware`, guaranteeing `Access-Control-Allow-Origin` for allowed origins and omitting it for disallowed origins, with zero tracebacks or DB credentials exposed.

### 4.2 HTTP 409 Structured Contract
```json
{
  "detail": {
    "error_code": "DUPLICATE_ACTIVE_COMPARISON",
    "message": "Ya existe una comparación activa para UFINET en el período 2026-10 → 2026-11 (ID: 42f18048-eb4b-4200-95af-fed43e836af7, estado: BORRADOR).",
    "existing_comparison_id": "42f18048-eb4b-4200-95af-fed43e836af7",
    "existing_name": "Validación Fase F — Español Ñandú",
    "provider": "UFINET",
    "month_previous": "2026-10-01",
    "month_current": "2026-11-01",
    "existing_status": "BORRADOR"
  }
}
```

---

## 5. Automated Regression & Integration Test Evidence

- **Focused Phase F Suite (`pytest tests/integration/test_phase_f_win1252_audit_cors_409.py -v`):** **`10 passed in 3.02s`**:
  - Unit encoding normalization (`WIN1252` & `UTF8`): `3/3 passed`
  - Real PostgreSQL `WIN1252` disposable DB (`phase_f_win1252_audit_test`) creation + Spanish/arrow persistence + rollback atomicity: `1/1 passed`
  - Mocked audit failure rollback (`0` orphan comparisons): `1/1 passed`
  - CORS across `OPTIONS`, `201`, `400`, `422`, `409`, handled `500`, unhandled escaping `500`, disallowed origin: `1/1 passed`
  - Duplicate comparison HTTP `409` + independent periods + soft-delete re-creation across all 4 providers (`CLARO_FIJO`, `CW`, `MOVISTAR_FIJO`, `UFINET`): `4/4 passed`
- **Full Backend Suite (`backend\.venv\Scripts\python.exe -m pytest -v`):** **`262 passed, 3 skipped, 0 failed in 122.51s`** (`FULL_PYTEST_EXIT=0`).
  - All `3` skips remain the pre-existing missing Dec 2024 -> Jan 2025 workbook fixtures (`test_real_data_claro_fijo_diciembre_2024_enero_2025`, `test_primary_validation_boundary_on_fail`, `test_cw_dec2024_jan2025_real_data_all_eight_services`).
- **Frontend Validation (`frontend/`):**
  - `npx tsc --noEmit`: **exit `0`**
  - `npm test` (`vitest run`): **`4/4` files passed, `17/17` tests passed** (including HTTP `409` conflict link & HTTP `500` error display)
  - `npm run build` (`next build`): **exit `0`**

---

## 6. Manual Acceptance Test Against Operational `teleco_db` (`WIN1252`)

Executed directly against live `http://127.0.0.1:8000` connected to operational `teleco_db` (`WIN1252`):

1. **Health & DB Identity:** `GET /health` returned `200 OK` (`healthy`, `connected`); `teleco_db` confirmed `WIN1252` (`53` comparisons, `50` revalidations, `143` uploaded_files, `1,005` logs).
2. **Create New Comparison on Unused Period (`UFINET` `2026-10-01` -> `2026-11-01`):**
   - `POST /api/v1/comparisons` (`Origin: http://localhost:3000`, name `"Validación Fase F — Español Ñandú"`): returned **`HTTP 201`**, `Access-Control-Allow-Origin: http://localhost:3000`, ID `42f18048-eb4b-4200-95af-fed43e836af7`, status `BORRADOR`.
3. **Verify Audit Log & Spanish Preservation in `teleco_db` (`asyncpg` exact codepoint inspection):**
   - `comparisons.name`: `'Validación Fase F — Español Ñandú'` (verbatim)
   - `comparison_logs.event_type`: `'COMPARISON_CREATED'`
   - `comparison_logs.message`: `"Comparación creada en estado BORRADOR: 'Validación Fase F — Español Ñandú' | Proveedor=UFINET | Período=2026-10-01 -> 2026-11-01"`
   - Zero PostgreSQL encoding errors.
4. **Duplicate Attempt (`UFINET` `2026-10-01` -> `2026-11-01`):**
   - Returned **`HTTP 409`**, `Access-Control-Allow-Origin: http://localhost:3000`, structured `DUPLICATE_ACTIVE_COMPARISON` payload naming ID `42f18048-eb4b-4200-95af-fed43e836af7`, `existing_status: "BORRADOR"`, `existing_name: "Validación Fase F — Español Ñandú"`.
5. **Disposable Test Cleanup (API Soft Delete):**
   - Executed `DELETE /api/v1/comparisons/42f18048-eb4b-4200-95af-fed43e836af7` (`HTTP 204`) so the active Control Center stays clean at `34` active comparisons.
6. **Historical Access & Attachment Parity:**
   - `/dashboard-summary`: `total_count=34`, `COMPLETADA=34`
   - `/comparisons/d710088d-b694-45ca-997e-f04a257662bb`: `COMPLETADA`, `FIBRA OPTICA.status = PASS`, `resultado_final = 233036.01`
   - `GET /comparisons/d710088d-b694-45ca-997e-f04a257662bb/files/PREFACTURA_CURR`: `HTTP 200`, `93,915` bytes (`PK` header)

---

## 7. Database Integrity, Git Status & Remaining Limitations

- **Operational `teleco_db` (`WIN1252`) Integrity:** `active_comp = 34`, `revalidations = 50`, `uploaded_files = 143` (plus `146` physical files on disk), `original_logs = 1,005` (all `53` historical comparisons untouched; `total_comp = 54` reflects solely the soft-deleted disposable API `BORRADOR` validation record `42f18048-...` with `is_deleted = true`).
- **`teleco_db_utf8_staging` (`UTF8`):** Completely untouched (`total_comp = 0`).
- **Git Working-Tree (`git status --short`, uncommitted pending Product Owner commit authorization):**
  - Modified (`9`): `backend/main.py`, `backend/src/application/use_cases/comparisons/calculate_comparison.py`, `backend/src/application/use_cases/comparisons/create_inventory_snapshot.py`, `backend/src/application/use_cases/comparisons/upload_comparison_file.py`, `backend/src/infrastructure/repositories/comparison_repository_impl.py`, `backend/src/presentation/api/v1/endpoints/comparisons.py`, `frontend/src/__tests__/ComparisonWizard.test.tsx`, `frontend/src/components/comparison/form/ComparisonForm.tsx`, `frontend/src/lib/api/client.ts`
  - Untracked (`3`): `PHASE_B_ROLLBACK_AND_HISTORICAL_DATA_RESTORATION_REPORT.md`, `backend/src/infrastructure/database/audit_encoding.py`, `backend/tests/integration/test_phase_f_win1252_audit_cors_409.py`, plus this report (`PHASE_F_WIN1252_AUDIT_CORS_AND_DUPLICATE_HANDLING_REPORT.md`).
- **Remaining Limitations:**
  - Because `teleco_db` remains on `WIN1252`, PostgreSQL JSON/JSONB decoding queries (`results::jsonb`) on historical rows containing `\u2264` (`≤`) remain incompatible with direct SQL `->` parsing inside `WIN1252` (already safely avoided by backend Python ORM deserialization). Full native UTF-8 support across all PostgreSQL text/JSON operators requires separately authorized Phase E3 cutover.
  - Step 5 manual acceptance used direct HTTP requests + `asyncpg` inspection against operational `teleco_db`, while frontend `409`/`500` rendering and wizard flows were certified via Vitest/RTL (`ComparisonWizard.test.tsx`); a live Chrome UI smoke check on `http://localhost:3000/comparisons/new` can be performed at Product Owner discretion before committing.
