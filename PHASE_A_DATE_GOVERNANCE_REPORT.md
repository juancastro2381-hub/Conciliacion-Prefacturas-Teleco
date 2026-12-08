# PHASE A — DATE & PERIOD GOVERNANCE HARDENING REPORT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Branch:** `main`  
**Base Commit Before Phase A:** `a18685fac349f1919b6fdc6247f7760e668c9cb9`  
**Execution Date (UTC):** `2026-12-08T01:04Z`  
**Phase Acceptance Decision:** **PASS**

---

## 1. Scope & Findings Addressed

Implemented end-to-end date and period governance hardening across domain, API schema/use-case/repository, and frontend UI without altering any financial calculation rules (`R-001`–`R-004`) or existing historical records:

- **`AUD-DATE-01` (CRITICAL):** Replaced hardcoded `YEARS = ["2024", "2025", "2026", "2027"]` and silent `"2025"`/`"01"` defaults in `MonthSelector.tsx` with dynamic bounded years (`2020..currentYear`) and disabled future months.
- **`AUD-DATE-02` (CRITICAL):** Replaced weak `month_previous < month_current` checks in both Pydantic `ComparisonCreate` and Zod `comparisonSchema` with authoritative `period_governance` enforcement requiring `day == 1`, consecutive calendar months (`derive_previous_month`), `year >= 2020`, and non-future upper bound (`<= current_billing_month_start`).
- **`AUD-DATE-03` (HIGH):** Fixed `isCrossover` check (`ComparisonForm.tsx`) via `isAnnualCrossoverPeriod(...)` so only consecutive December `YYYY` → January `YYYY+1` transitions trigger annual IPC adjustment alerts.
- **`AUD-DATE-04` (HIGH):** Added `formatMonthYear` and `formatPeriodRange` in `formatters.ts` and updated Dashboard (`page.tsx` table, latest card, comparison drawer, and FAIL drawer), History Table (`comparison-columns.tsx`), Wizard Review (`ComparisonForm.tsx`), and Executive Summary (`ComparisonDetailExecutiveSummary.tsx`) to display full `Month YYYY` everywhere.
- **`AUD-DATE-05` (HIGH):** Replaced dual uncoupled date dropdowns in Step 2 of `ComparisonForm.tsx` with a single bounded primary audit-month selector (`month_current`) that automatically derives `month_previous`, adds an inline `"Aplicar al nombre"` suggested-title control, and flags year mismatches between custom comparison names and selected period dates.
- **`AUD-DATE-06` / `AUD-DB-02` (app-level):** Enforced active duplicate-period protection (`find_active_by_provider_and_period`) returning HTTP `409 Conflict` (`error_code = "DUPLICATE_ACTIVE_COMPARISON"`, `existing_comparison_id`), while still permitting recreation after soft-delete of a draft (`BORRADOR`/`ERROR`).
- **`AUD-DB-04` (MEDIUM):** Implemented atomic `COMPARISON_CREATED` logging in `comparison_logs` via `ComparisonRepositoryImpl.create_with_audit_log(...)` inside `CreateComparisonUseCase`.

---

## 2. Root Causes Eliminated

1. Uncoupled `month_previous` / `month_current` selectors combined with hardcoded year arrays and silent fallback `"2025"` allowed analysts to create future-dated (`2027-04 → 2027-05`), inverted, or multi-month-gap comparisons.
2. Duplicate local Zod schema inside `ComparisonForm.tsx` diverged from `frontend/src/lib/schemas/comparison.schema.ts`, and neither frontend nor backend validated consecutive months, `day == 1`, or future caps.
3. `CreateComparisonUseCase` imported `ComparisonLog` enums unused without inserting `COMPARISON_CREATED` rows or checking active duplicates.
4. UI formatters omitted years across summary and table columns, hiding cross-year mistakes.

---

## 3. Architecture & Files Changed

### Backend (`backend/`)
- **Created:** `src/domain/services/period_governance.py` (`MIN_SUPPORTED_PERIOD_YEAR`, `PeriodValidationError`, `DuplicateActiveComparisonError`, `current_billing_month_start`, `derive_previous_month`, `is_annual_crossover`, `validate_comparison_period`)
- **Modified:** `src/presentation/schemas/comparison_schema.py` (optional auto-derived `month_previous`, trimmed non-blank `name`, `validate_months` delegating to `period_governance`)
- **Modified:** `src/domain/repositories/comparison_repository.py` (added `find_active_by_provider_and_period` and `create_with_audit_log`)
- **Modified:** `src/infrastructure/repositories/comparison_repository_impl.py` (implemented atomic comparison + `COMPARISON_CREATED` log persistence and active duplicate lookup)
- **Modified:** `src/application/use_cases/comparisons/create_comparison.py` (enforces `validate_comparison_period`, duplicate rejection, and atomic audit logging)
- **Modified:** `src/presentation/api/v1/endpoints/comparisons.py` (maps `PeriodValidationError` → HTTP `422` and `DuplicateActiveComparisonError` → HTTP `409`)
- **Created Tests:** `tests/unit/domain/test_period_governance.py`, `tests/integration/test_phase_a_date_governance.py`

### Frontend (`frontend/`)
- **Created:** `src/lib/periodGovernance.ts` (mirrored pure TS period governance helpers)
- **Modified:** `src/lib/formatters.ts` (`formatMonthYear`, `formatPeriodRange`, calendar-safe `getMonthName`)
- **Modified:** `src/lib/constants/messages.ts` (explicit period validation error copy)
- **Modified:** `src/lib/schemas/comparison.schema.ts` (unified Zod schema enforcing `YYYY-MM-01`, non-future, and consecutive months)
- **Modified:** `src/components/comparison/form/MonthSelector.tsx` (dynamic non-future years & bounded months, zero `"2025"` default)
- **Modified:** `src/components/comparison/form/ComparisonForm.tsx` (single audit-month workflow with auto-derived `month_previous`, unified schema, crossover fix, suggested name & year-mismatch warning, full `Month YYYY` review)
- **Modified:** `src/components/comparison/comparison-columns.tsx`, `src/components/comparison/detail/ComparisonDetailExecutiveSummary.tsx`, `src/app/page.tsx` (consistent `Month YYYY` period rendering across all views)

---

## 4. Database Changes & Immutability Verification

- **Migrations Added in Phase A:** None (DB `CHECK` & partial unique constraints intentionally belong to Phase F post-PO archival sign-off).
- **Live `teleco_db` (`localhost:5433`) Verification:**
  - `comparisons`: `53` rows unchanged, SHA-256 `16549516183557f7ac39fc8176006fae3a0d25f986753bc6af1e27494ae9965b` (exact match).
  - `comparison_revalidations`: `50` rows unchanged, SHA-256 `427fa1b5f66b62ef344618f0614a297e975bc4cc18b8332ddbdb810bf3bd08c9` (exact match).

---

## 5. Before / After Evidence

- **Before Phase A:** `POST /api/v1/comparisons` accepted `2027-04-01 → 2027-05-01`, `2025-04-01 → 2026-03-01`, `2026-03-02 → 2026-04-30`, duplicate active `(provider, period)` rows, and wrote `0` `COMPARISON_CREATED` audit logs. Frontend `MonthSelector` defaulted missing years to `"2025"` and allowed `2027` selection.
- **After Phase A:**
  - Frontend Step 2 exposes a single non-future `"Mes Actual a Auditar"` selector and derives `month_previous` automatically (`2026-01-01` → `2025-12-01`; leap-year `2024-03-01` → `2024-02-01`).
  - Backend rejects `day != 1`, non-consecutive gaps, inverted ranges, and future dates with HTTP `422`, rejects duplicate active `(provider, month_previous, month_current)` with HTTP `409 DUPLICATE_ACTIVE_COMPARISON`, auto-derives `month_previous` when omitted, and persists `COMPARISON_CREATED` atomically.

---

## 6. Exact Test & Build Results

| Suite | Command | Result |
| :--- | :--- | :--- |
| **Backend Full Suite** (`pytest`, incl. `test_period_governance.py` & `test_phase_a_date_governance.py`) | `.\.venv\Scripts\python.exe -m pytest tests -v --tb=short -p no:cacheprovider` | **`239 passed, 3 skipped in 345.83s`** (`FULL_PYTEST_EXIT=0`) *(the 3 skips are pre-existing environment real-data skips)* |
| **Frontend TypeScript Check** | `npx tsc --noEmit` | **Exit `0`** |
| **Frontend Production Build** | `npm run build` (`Next.js 16.2.9 Turbopack`) | **Exit `0`** (`Compiled in 18.6s`, `TypeScript in 26.3s`, all routes built cleanly) |
| **Frontend Period Governance Unit Assertions** (`Node v24.12.0`) | `node --input-type=module -e "..."` (`periodGovernance.ts`) | **`PHASE_A_FRONTEND_UNIT_ASSERTIONS: PASS`** (dynamic years, future checks, leap-year Feb↔Mar, Dec→Jan crossover, gap rejection, name-year mismatch) |
| **Protected Rules Diff** | `git diff a18685f -- rule_engine.py commercial_calendar.py novedades_classifier.py calculation_engine.py settings.py comparison_lifecycle_policy.py calculation_snapshot.py` | **Empty (`0` edits)** |

---

## 7. Remaining Risks & Limitations

1. Database-level partial unique index and `CHECK` constraints remain deferred to **Phase F** (pending PO-approved cleanup of the `3` legacy duplicate active groups already stored in `teleco_db`).
2. Document ingestion and Excel export `_`-key filtering belong to **Phase B** (next phase).

---

**Phase A Acceptance Gate:** **PASS** — Ready to proceed to **Phase B (Document Validation, Provider Context & Export Sanitization)**.
