# PHASE — BILLING START DATE SEMANTICS & RECONCILIATION KNOWLEDGE SYSTEM

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Target Comparison:** `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` (`CW` — July 2026 → August 2026)  
**Target Infrastructure & Marquilla:** `MIXTO` / `21A04C38`  
**Protected Reference Comparison:** `d710088d-b694-45ca-997e-f04a257662bb` (`CLARO_FIJO` — `FIBRA OPTICA`)  
**Branch / Base Commit:** `main` @ `74cae9d` (uncommitted controlled implementation; zero commits/pushes)

---

## 1. Confirmed Business Semantics

Service existence date and billing commencement date are distinct business concepts:

- **`fecha_inicio_servicio`**: Date when the telecom service technically comes into existence.
- **`fecha_inicio_facturacion`**: Date when billing liability begins under the contract and source evidence.

**Authoritative Business Rule (`KB-R-001` v1.0.0):**
When a service technically starts on the final commercial day of the previous month (Day `30`, Day `31`, non-leap Feb `28`, or leap Feb `29` per `R-001`), appears in `PREFACTURA_PREV` (`Detalle`) with `$0.00 COP` billed, and its `BackUp JD` record explicitly establishes `fecha_inicio_facturacion` as Day `1` of the current comparison month with active billing in `PREFACTURA_CURR` (`Detalle`), the billable `ACTIVACION` belongs to the **current period (`CURR`)** — **never** to the previous period (`PREV`).

If billing commencement evidence is missing (`fecha_inicio_facturacion is None`), contradictory (`fecha_inicio_facturacion < fecha_inicio_servicio`), or ambiguous (e.g. non-Day-30 service start with `$0.00` prior billing and Day-1 current billing), the engine never infers dates or creates synthetic financial impacts: it preserves `$0.00 COP` impact and emits a `HumanReviewFlag` (`KB-R-004`).

---

## 2. Exact Root Cause & Lifecycle Trace

Full end-to-end trace:

`BackUp JD raw record` → `excel_parser.parse_backup_jd` → `novedades_classifier.classify_novedades` → `calculation_engine.calculate_conciliation_for_provider` (Step 3 → Step 4 → Step 6) → `MovementRecord` → `API JSON` → `ComparisonServiceCard.tsx`

- **Parser (`excel_parser.py`):** Already preserved `fecha_inicio_servicio` (Col `N`) and `fecha_inicio_facturacion` (Col `O`) as independent fields.
- **Classifier (`novedades_classifier.py`):** Evaluates single-row `fecha_inicio_facturacion or fecha_inicio_servicio`; sees `2026-08-01 .. 2026-08-31` and returns `["MES_COMPLETO"]`.
- **Earliest Incorrect Layer (`calculation_engine.py`, Step 4):** Step 4 filtered solely on `fecha_inicio_servicio` in the previous month and called `resolve_previous_period_reconstruction(...)` **without** consulting `fecha_inicio_facturacion` or `month_current`, unconditionally inserting any recovered zero-value Day-30 activation into `nov_prev_by_infra` (`PREV` / `marzo`).
- **Remediation:** Extracted pure deterministic rule evaluation into [`reconciliation_knowledge.py`](backend/src/domain/services/reconciliation_knowledge.py) (`evaluate_billing_commencement_rule`), updated Step 4 of [`calculation_engine.py`](backend/src/domain/services/calculation_engine.py) to route `KB-R-001` movements to `nov_curr_by_infra` (`CURR` / `abril`), and added contradictory-date protection (`init_fact < init_serv`) at the entry of Step 3 & Step 4.

---

## 3. Original Source Evidence (`2ee409d2` — `21A04C38`)

Verified in `backend/uploaded_files/2ee409d2-6f3b-489c-8d9c-a492c3cf9592/`:

| Source File | Location | Observed Evidence |
| :--- | :--- | :--- |
| `PREFACTURA_PREV_C&W Uso de Infraestructura julio 2026 (1).xlsx` | `Detalle`, row `1093` | `LIBERTY NETWORKS DE COLOMBIA S.A.S` \| `AVIANCA S.A` \| `LAZUS_MIXTO` \| `21A04C38` \| Total 55%: **`$0.00 COP`** |
| `PREFACTURA_CURR_C&W Uso de Infraestructura agosto 2026 (1).xlsx` | `Detalle`, row `1094` | `LIBERTY NETWORKS DE COLOMBIA S.A.S` \| `AVIANCA S.A` \| `LAZUS_MIXTO` \| `21A04C38` \| Total 55%: **`$82,703.28 COP`** |
| `BACKUP_JD_Backup JD 20260831 (1).xlsx` | `Sheet1`, row `2615` | `LAZUS_MIXTO` \| `AVIANCA S.A` \| `fecha_inicio_servicio = 2026-07-30` \| `fecha_inicio_facturacion = 2026-08-01` \| `fecha_final_facturacion = 2026-08-31` \| `novedad = Vigente` \| `dias_facturacion = 30` \| `valor_total_servicio = 82,703.28` |

---

## 4. Before / After Movement Classification (`21A04C38` & `MIXTO`)

| Marquilla | Previous Remediation (Improper Period) | **Current Remediation (Authoritative)** | Monetary Impact | Knowledge Rule |
| :--- | :--- | :--- | ---: | :--- |
| `66T01C12` | `PARTIAL_PERIOD`, `PREV` (Jul), `2d` | `PARTIAL_PERIOD`, **`PREV` (Jul)**, `2d` | `+$5,513.55` | `KB-R-002` v1.0.0 |
| **`21A04C38`** | `ACTIVACION`, `PREV` (Jul), `30d` *(incorrect)* | **`ACTIVACION`, `CURR` (Aug), `30d`, `fecha_original=2026-08-01`** | **`+$82,703.29`** | **`KB-R-001` v1.0.0** |
| `66A01B14` | `CANCELACION`, `CURR` (Aug), `17d` | `CANCELACION`, **`CURR` (Aug)**, `17d` | `-$46,865.19` | Step 3 / R-003 |

- **July (`marzo.activaciones`):** Contains **only** `66T01C12` (`marzo.neto = +$5,513.55 COP`). **Zero** July activation is attributed to `21A04C38`.
- **August (`abril.activaciones` / `abril.cancelaciones`):** Contains `21A04C38` (`+$82,703.29 COP`) and `66A01B14` (`-$46,865.19 COP`) (`abril.neto = +$35,838.10 COP`).

---

## 5. Before / After Financial Calculation (`2ee409d2` — `MIXTO`)

| Metric | Original (`74cae9d`) | Previous Day-30 Fix | **Current Billing-Date Fix** |
| :--- | ---: | ---: | ---: |
| `Delta Real Prefactura` (`diferencia`) | `+$41,351.64` | `+$41,351.64` | **`+$41,351.64`** |
| `Novedades Mes Anterior` (`marzo.neto`) | `+$5,513.55` | `+$88,216.84` | **`+$5,513.55`** |
| `Novedades Mes Actual` (`abril.neto`) | `-$46,865.19` | `-$46,865.19` | **`+$35,838.10`** |
| `Delta Motor Calculado` (`resultado_final`) | `-$41,351.64` | `+$41,351.65` | **`+$41,351.65`** |
| `Diferencia No Justificada` (`diferencia_absoluta`) | `$82,703.28` | `$0.01` | **`$0.01`** |
| `Tolerancia R-004` | `$1.00` | `$1.00` | **`$1.00` (`absorbido_redondeo = True`)** |
| `Status` | `FAIL` | `PASS` | **`PASS`** |

All 8 C&W infrastructures in `2ee409d2` (`DATOS`, `INTERWAN`, `VIDEO`, `MIXTO`, `FIBRA OPTICA`, `VOZ`, `7 UNIDADES DE RACK`, `SERVICIO DE PUERTO OPTICO`) evaluate to **`PASS`**.

---

## 6. Verification of All 17 Historical Records (Categories A–D)

Scanning all 34 active comparisons in `teleco_db`:
- **Category A** (*Service started in `PREV` Day 30, `$0.00` in prev prefactura, `fecha_inicio_facturacion` Day 1 of `CURR`, `> $0.00` in curr prefactura*): **17 records** (all 17 previously identified records).
- **Category B** (*Service & billing both started in `PREV`*): `0` in live DB (validated via synthetic unit & integration tests `test_service_and_billing_both_in_prev_period_day30`).
- **Category C** (*Service & billing both started in `CURR`*): `375` records in live DB (existing Step 3 path, preserved).
- **Category D** (*Billing start date missing or contradictory*): `0` in live DB (validated via unit & integration tests verifying `FLAG_HUMAN_REVIEW` and `$0.00` synthetic impact).

| # | Comparison | Provider | Infra | Marquilla | Service Start | Billing Start | Prev / Curr (COP) | BackUp JD | Period & Class | Contrib (COP) | Residual & Status |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| 1 | `b6a24cd4` | `CW` | `DATOS` | `PA02A02C06` | `2026-01-30` | `2026-02-01` | `$0.00` / `$82,703.28` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$82,703.29` | `$0.11` **PASS** |
| 2 | `b6a24cd4` | `CW` | `DATOS` | `PA02A02C07` | `2026-01-30` | `2026-02-01` | `$0.00` / `$82,703.28` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$82,703.29` | `$0.11` **PASS** |
| 3 | `b6a24cd4` | `CW` | `DATOS` | `PA02A02C08` | `2026-01-30` | `2026-02-01` | `$0.00` / `$13,783.88` | `Cancelación` Feb 5 | **`CURR` `ACTIVACION`** + `CURR` `CANC` | `+$82,703.29` (`-$68,919.41`) | `$0.11` **PASS** |
| 4 | `88824e2c` | `CW` | `DATOS` | `PA02A02C04` | `2024-12-30` | `2025-01-01` | `$0.00` / `$78,690.09` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$78,690.09` | `$3.62` FAIL *(Jan IPC)* |
| 5 | `88824e2c` | `CW` | `DATOS` | `PA02A02C05` | `2024-12-30` | `2025-01-01` | `$0.00` / `$78,690.09` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$78,690.09` | `$3.62` FAIL *(Jan IPC)* |
| 6 | `2ee409d2` | `CW` | `MIXTO` | `21A04C38` | `2026-07-30` | `2026-08-01` | `$0.00` / `$82,703.28` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$82,703.29` | `$0.01` **PASS** |
| 7 | `77a9c2bf` | `CW` | `VIDEO` | `05A04B16` | `2026-05-30` | `2026-06-01` | `$0.00` / `$31,013.41` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$31,013.42` | `$0.01` **PASS** |
| 8 | `77a9c2bf` | `CW` | `FIBRA OPTICA` | `01FS30A40` | `2026-05-30` | `2026-06-01` | `$0.00` / `$289,461.93` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$289,461.93` | `$0.00` **PASS** |
| 9 | `7571d883` | `CW` | `VIDEO` | `17A04A08` | `2026-02-28` | `2026-03-01` | `$0.00` / `$31,013.41` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$31,013.42` | `$0.07` **PASS** |
| 10 | `7571d883` | `CW` | `VIDEO` | `17A04H08` | `2026-02-28` | `2026-03-01` | `$0.00` / `$31,013.41` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$31,013.42` | `$0.07` **PASS** |
| 11 | `7571d883` | `CW` | `VIDEO` | `17A04H10` | `2026-02-28` | `2026-03-01` | `$0.00` / `$31,013.41` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$31,013.42` | `$0.07` **PASS** |
| 12 | `7571d883` | `CW` | `VIDEO` | `17A04A13` | `2026-02-28` | `2026-03-01` | `$0.00` / `$6,202.68` | `Cancelación` Mar 6 | **`CURR` `ACTIVACION`** + `CURR` `CANC` | `+$31,013.42` (`-$24,810.74`) | `$0.07` **PASS** |
| 13 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09T04H42` | `2025-12-30` | `2026-01-01` | `$0.00` / `$19,023.38` | `Cancelación` Jan 8 | **`CURR` `ACTIVACION`** + `CURR` `CANC` | `+$71,337.66` (`-$52,314.28`) | `$5.73` FAIL *(Jan IPC)* |
| 14 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09T04H41` | `2025-12-30` | `2026-01-01` | `$0.00` / `$23,779.22` | `Cancelación` Jan 10 | **`CURR` `ACTIVACION`** + `CURR` `CANC` | `+$71,337.66` (`-$47,558.44`) | `$5.73` FAIL *(Jan IPC)* |
| 15 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09A04J08` | `2025-12-30` | `2026-01-01` | `$0.00` / `$71,337.67` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$71,337.66` | `$5.73` FAIL *(Jan IPC)* |
| 16 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09A04J13` | `2025-12-30` | `2026-01-01` | `$0.00` / `$71,337.67` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$71,337.66` | `$5.73` FAIL *(Jan IPC)* |
| 17 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09A04K02` | `2025-12-30` | `2026-01-01` | `$0.00` / `$71,337.67` | `Vigente` 30d | **`CURR` `ACTIVACION`** (`KB-R-001`) | `+$71,337.66` | `$5.73` FAIL *(Jan IPC)* |

All **17** records explicitly have `fecha_inicio_facturacion` = Day `1` of `CURR`. Reclassifying them from `PREV` to `CURR` produces **0 financial regressions** across all 34 comparisons while correcting period attribution.

---

## 7. Cross-Provider Regression Results

Non-mutating recalculation across all **34** active comparisons (**270** service rows) vs. the prior phase (`live_after.json`):
- **Financial differences (`motor`, `diff`, `status`):** **`0`** across all 270 service rows.
- **`human_review_flags` on real DB comparisons:** **`0`**.
- **Protected `d710088d` (`CLARO_FIJO / FIBRA OPTICA`):** `01FS37S01` (`PARTIAL_PERIOD`, `PREV`, 28d, `+$233,036.01`), `CLARO MOVIL` excluded, `Residual = $0.00`, **`PASS`**.
- **All 4 Providers (`CW`, `CLARO_FIJO`, `MOVISTAR_FIJO`, `UFINET`):** Parameterized & real-data regression suites pass (`261 PASS`, `9` pre-existing structural/IPC `FAIL`s preserved).

---

## 8. Knowledge Registry Architecture Summary

Implemented in [`backend/src/domain/services/reconciliation_knowledge.py`](backend/src/domain/services/reconciliation_knowledge.py) (full specification in [TELECO_RECONCILIATION_KNOWLEDGE_GOVERNANCE.md](TELECO_RECONCILIATION_KNOWLEDGE_GOVERNANCE.md)):
- Pure, deterministic, immutable (`MappingProxyType` + frozen dataclasses), `KNOWLEDGE_REGISTRY_VERSION = "1.0.0"`.
- Zero autonomous rule discovery/mutation; only `"APPROVED"` rules may execute.
- `CalculationEngine` remains the single authoritative calculation engine and attaches per-infrastructure `knowledge_audit` (`registry_version`, `applied_rules`, `human_review_flags`, `requires_human_review`) and `MovementRecord.extra_info` (`fecha_inicio_servicio`, `fecha_inicio_facturacion`, `kb_rule_id`, `kb_rule_version`, `kb_case_id`).

---

## 9. Rule and Case Identifiers

- **Approved Rules:** `KB-R-001`..`KB-R-008` (`v1.0.0`, `approval_status="APPROVED"`).
- **Documented Forensic Cases:** `KB-C-001`..`KB-C-008`.

---

## 10. Regression Corpus References

- [`backend/tests/unit/domain/test_reconciliation_knowledge.py`](backend/tests/unit/domain/test_reconciliation_knowledge.py) (10 unit tests covering registry immutability, all KB rules, Feb 28/29, Day 31, missing/contradictory/ambiguous dates).
- [`backend/tests/integration/test_mixto_day30_remediation.py`](backend/tests/integration/test_mixto_day30_remediation.py) (32 integration & real-data tests covering `2ee409d2`, all 17 records in `CURR`, `d710088d`, all 4 providers, `KB-R-001` future reuse, `KB-R-004` human review flags, `R-004` strict `$1.00 COP` boundary, and determinism).
- Existing regression suites (`test_systemic_calculation_corrections.py`, `test_calculation_engine_real_data.py`, `test_movement_classification_consistency.py`, `test_rule_engine.py`, `test_commercial_calendar.py`, `test_novedades_classifier.py`).

---

## 11. Database Mutation Status

No database writes, migrations, or snapshot modifications were executed by this implementation or its test suite:
- Pre-phase / Post-test DB fingerprint: `comparisons_total = 51`, `comparisons_active = 34`, `comparisons_sha256 = 3f46a5de26020c9711077741966fa3a4358206c6b84050dd5e17c0b5d749e576`, `revalidations_total = 46`, `revalidations_sha256 = 9758e863850086315dfe98c4a890f903685a5328a5d527527a4682d37ca62a14` (byte-for-byte identical before and after testing).
- Note: Between the prior remediation turn and this turn, `2ee409d2` had been recalculated in PostgreSQL (`MIXTO` `marzo` holding `21A04C38` under the prior rule). Consequently, its stored `comparisons.results` still reflects the prior `PREV` placement until an authorized revalidation/recalculation is run.

---

## 12. R-001 Through R-004 Integrity

`git diff -- backend/src/domain/services/rule_engine.py backend/src/domain/services/commercial_calendar.py backend/src/infrastructure/config/settings.py backend/src/domain/services/novedades_classifier.py backend/src/domain/services/calculation_snapshot.py` is **empty**.
- `R-001`, `R-002`, `R-003`, and `R-004` (`$1.00 COP` fixed) and `abs(delta_motor - diferencia_real)` are completely untouched.

---

## 13. Complete Test Results

- **New / Updated Tests:**
  - `pytest tests/unit/domain/test_reconciliation_knowledge.py`: **10 passed, 0 failed** (`0.13s`).
  - `pytest tests/integration/test_mixto_day30_remediation.py`: **32 passed, 0 failed** (`24.01s`).
- **Full Backend Suite (`pytest tests -v --tb=short -p no:cacheprovider`):**
  - **Collected:** `147`
  - **Passed:** **`142`**
  - **Failed:** **`2`** *(pre-existing baseline failures in `test_historical_revalidation_phase8b.py` lines 169 & 188 asserting hardcoded live-DB counts `41` comparisons and `36` revalidations against live DB `51` and `46`)*
  - **Skipped:** **`3`** *(same 3 pre-existing environment/fixture skips as baseline)*
- **Frontend TypeScript Validation (`cd frontend; npx tsc --noEmit -p .`):** Exit code **`0`**.

---

## 14. Git Diff Summary

- **Branch:** `main` @ `74cae9d` (no commit or push performed).
- `git status --short`:
  - `M backend/src/domain/services/calculation_engine.py`
  - `M frontend/src/components/comparison/detail/ComparisonServiceCard.tsx`
  - `?? backend/src/domain/services/reconciliation_knowledge.py`
  - `?? backend/tests/unit/domain/test_reconciliation_knowledge.py`
  - `?? backend/tests/integration/test_mixto_day30_remediation.py`
  - `?? PHASE_MIXTO_DAY30_RECONCILIATION_REMEDIATION.md`
  - `?? PHASE_BILLING_START_DATE_SEMANTICS_REMEDIATION.md`
  - `?? TELECO_RECONCILIATION_KNOWLEDGE_GOVERNANCE.md`
- `git diff --stat`:
  - `backend/src/domain/services/calculation_engine.py | 206 ++++++++++++++++++---`
  - `frontend/src/components/comparison/detail/ComparisonServiceCard.tsx | 19 +-`

---

## 15. Remaining Risks & Recommendations

1. **Stored `2ee409d2` DB Record:** Re-run authorized recalculation/revalidation on `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` after Product Owner acceptance so PostgreSQL stores `21A04C38` in `abril` (`CURR`) and `knowledge_audit`.
2. **Frontend `HumanReviewFlag` Banner (Optional Future Phase):** Surface `knowledge_audit.human_review_flags` visually in `ComparisonServiceCard.tsx` if/when ambiguous dates appear in future uploads.
3. **Phase 8B Test Count Drift:** Align `test_historical_revalidation_phase8b.py` assertions (`41`/`36`) with a dedicated fixture or current baseline count in a separate authorized maintenance commit.
