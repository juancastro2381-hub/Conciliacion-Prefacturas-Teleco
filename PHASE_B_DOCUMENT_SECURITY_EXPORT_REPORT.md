# PHASE B — DOCUMENT VALIDATION, PROVIDER CONTEXT & EXPORT SANITIZATION REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch:** `main`  
**Base Commit Before Phase B:** `f6b7402fd98d05fc23befd0e66035cfb6dbc4c03`  
**Execution Date (UTC):** `2026-12-08T01:17Z`  
**Phase Acceptance Decision:** **PASS**

---

## 1. Scope & Findings Addressed

Implemented end-to-end XLSX ingestion security, role/provider/period document validation, duplicate-file protection, provider label consistency, and Excel export sanitization without modifying financial business rules (`R-001`–`R-004`) or existing historical records:

- **`AUD-DOC-01` / `AUD-SEC-07`:** Enforced configurable streaming upload limits (`settings.MAX_UPLOAD_SIZE_MB = 50`, `settings.MAX_XLSX_UNCOMPRESSED_MB = 250`) across `POST /api/v1/comparisons/{id}/files` and `POST /api/v1/inventory/import`, returning structured HTTP `413` (`FILE_TOO_LARGE`) instead of unbounded disk buffering, plus null-safe `os.path.basename` path sanitization.
- **`AUD-DOC-02` / `AUD-SEC-04`:** Added ZIP magic (`PK\x03\x04`), OOXML required-parts check, path-traversal entry blocking, encrypted-ZIP rejection, uncompressed-size bomb limit (`validate_xlsx_zip_safety`), and `DOCTYPE`/`ENTITY` rejection (`_parse_xml_safely`) in `excel_parser.py` and `document_validation.py`. Resolved worksheets via `xl/_rels/workbook.xml.rels` (`resolve_sheet_targets`) and added `t="inlineStr"` cell extraction without altering parser outputs on valid historical workbooks.
- **`AUD-DOC-03`:** Rejected identical SHA-256 uploads reused across distinct slots (`PREFACTURA_PREV` vs `PREFACTURA_CURR` vs `BACKUP_JD`) inside `UploadComparisonFileUseCase` with structured HTTP `422` (`DUPLICATE_FILE_CONTENT`), while continuing to allow idempotent re-uploads to the same slot and keeping lifecycle `409` checks first.
- **`AUD-DOC-04`:** Enforced provider identity matching (evaluating Claro Fijo, Movistar Fijo, and Ufinet before C&W so `"contrato cedido a Columbus"` never causes false positives) and slot period validation (`Fecha Corte` on prefacturas; `Fecha Final Facturación` on BackUp JD), plus strict role segregation (`WRONG_FILE_ROLE` / `INVALID_PREFACTURA_STRUCTURE` / `INVALID_BACKUP_STRUCTURE`).
- **`AUD-DOC-05` / `AUD-DOC-06` / `AUD-DOC-07`:** Persisted canonical XLSX `mime_type` in `uploaded_files` DB rows, `UploadedFileDTO`, and `UploadedFileResponse`; eliminated `inventory/import` raw filename crash/error leaks by validating XLSX containers prior to `openpyxl`.
- **`AUD-PROV-01` / `AUD-PROV-02` / `AUD-PROV-03`:** Unified `"C&W"` provider display naming across `providers.ts`, `types/comparison.ts`, and `layout.tsx`, and added a clear Expected Provider + Expected Cutoff Period context banner and structured error parsing (`413`/`422`/`409`) in `ComparisonDetailFiles.tsx`.
- **`AUD-EXP-01` / `AUD-EXP-02`:** Updated `ExportConciliationUseCase` to filter out internal `_`-prefixed keys (`_snapshot`, `_trace`) from rows/totals and apply apostrophe prefixing (`_sanitize_excel_text`) on untrusted text cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` while keeping numeric cells numeric and intentional Excel formulas intact.

---

## 2. Files Changed / Added

### Backend (`backend/`)
- **Created:** `src/domain/services/document_validation.py` (`DocumentValidationError`, `DocumentValidationService`)
- **Modified:** `src/infrastructure/config/settings.py` (`MAX_UPLOAD_SIZE_MB`, `MAX_XLSX_UNCOMPRESSED_MB`, preserving `DECIMAL_TOLERANCE_COP = 1.00`)
- **Modified:** `src/domain/services/excel_parser.py` (`_parse_xml_safely`, `validate_xlsx_zip_safety`, `resolve_sheet_targets`, `inlineStr` extraction)
- **Modified:** `src/application/dtos/uploaded_file_dto.py` & `src/presentation/schemas/comparison_schema.py` (added `mime_type`)
- **Modified:** `src/application/use_cases/comparisons/upload_comparison_file.py` (duplicate-slot SHA-256 rejection, pre-mutation `DocumentValidationService` invocation, `mime_type` persistence, pre-rollback column extraction avoiding `MissingGreenlet`)
- **Modified:** `src/presentation/api/v1/endpoints/comparisons.py` (chunked `413` size guard, empty file guard, `422 DocumentValidationError` structured response)
- **Modified:** `src/presentation/api/v1/endpoints/inventory.py` (null-safe `basename`, chunked `413` guard, `422` ZIP container validation)
- **Modified:** `src/application/use_cases/comparisons/export_conciliation.py` (`_`-key filtering, `_sanitize_excel_text`)
- **Created Tests:** `tests/unit/domain/test_document_validation.py`, `tests/integration/test_phase_b_upload_and_export.py`

### Frontend (`frontend/`)
- **Modified:** `src/lib/constants/providers.ts`, `src/types/comparison.ts`, `src/app/layout.tsx` (unified `"C&W"` naming)
- **Modified:** `src/components/comparison/detail/ComparisonDetailFiles.tsx` (provider + cutoff month banner, dynamic slot titles/placeholders, structured error parsing)

---

## 3. Exact Verification & Build Results

| Verification | Command | Observed Result |
| :--- | :--- | :--- |
| **Phase B Unit & Integration Tests** | `.venv\Scripts\python.exe -m pytest tests/unit/domain/test_document_validation.py tests/integration/test_phase_b_upload_and_export.py tests/unit/domain/test_excel_parser.py tests/integration/test_export_conciliation.py -v` | **`20 passed, 0 failed`** (`test_phase_b_upload_and_export.py` confirmed `3 passed, 0 skipped`) |
| **Backend Full Regression Suite** | `.venv\Scripts\python.exe -m pytest -q` | **`247 passed, 3 skipped in 282.81s` (`FULL_PYTEST_EXIT=0`)** *(all 3 skips are pre-existing environment real-data skips)* |
| **Frontend TypeScript Check** | `npx tsc --noEmit` | **Exit `0`** |
| **Frontend Production Build** | `npm run build` (`Next.js 16.2.9 Turbopack`) | **Exit `0`** (`Compiled in 22.3s`, `TypeScript in 28.7s`, all 7 routes built) |
| **Protected Modules Diff** | `git diff a18685f -- rule_engine.py commercial_calendar.py novedades_classifier.py calculation_engine.py comparison_lifecycle_policy.py calculation_snapshot.py` | **Empty (`0` edits)** |
| **Live `teleco_db` Immutability** | PostgreSQL `localhost:5433/teleco_db` check | `comparisons=53` (`max updated_at = 2026-12-07 11:38:23.166492-05`), `comparison_revalidations=50` (`max revalidated_at = 2026-12-07 19:42:52.898017-05`), `uploaded_files=143`, FIBRA OPTICA `d710088d-b694-45ca-997e-f04a257662bb` = `COMPLETADA / PASS / 233036.01` (`rev #2 dce8d77c`) **100% unchanged** |

---

## 4. Remaining Risks & Next Phase

- **Phase C (Analyst UX & Usability Decluttering)** will address navigation/header clarity (removing hardcoded fake analyst identity), confirmation dialogs before closing/calculating comparisons, service PASS/FAIL filtering, and tariff page provider/confirmation cleanup.

**Phase B Acceptance Gate:** **PASS**
