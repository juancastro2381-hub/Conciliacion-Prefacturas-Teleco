# PHASE — MIXTO DAY-30 RECONCILIATION ROOT CAUSE REMEDIATION

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Target Comparison:** `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` *(UUID note: prompt referenced `2ee409d2-6f3b-498c-8d9c-a492c3cf9592`; verified authoritative DB & `uploaded_files` UUID is `2ee409d2-6f3b-489c-8d9c-a492c3cf9592`)*  
**Target Provider & Period:** `CW` (Cable & Wireless) — July 2026 → August 2026  
**Target Infrastructure:** `MIXTO` | **Target Marquilla:** `21A04C38`  
**Protected Reference Comparison:** `d710088d-b694-45ca-997e-f04a257662bb` *(prompt referenced `d710088b-...`; verified DB & `uploaded_files` UUID is `d710088d-b694-45ca-997e-f04a257662bb`)*  
**Base Commit:** `74cae9d` (`main`) — uncommitted controlled implementation (no commit/push executed)

---

## 1. Executive Summary

Forensic verification across all 34 active comparisons in `teleco_db`, all four telecom providers (`CW`, `CLARO_FIJO`, `MOVISTAR_FIJO`, `UFINET`), export formulas, and UI components confirmed that:

1. **System Sign Convention:** 100% of calculation paths use the **same-sign** convention (`Delta Real = v_curr - v_prev`, `Delta Motor = i_neto + r_neto + ajuste_tarifario_anual`, residual `= abs(delta_motor - diferencia_real)`). The opposite-sign reading (`+$41,351.64` vs `-$41,351.64`) on `2ee409d2` (`MIXTO`) was an arithmetic coincidence caused by omitting a legitimate `+30 day` (`+$82,703.29 COP`) movement (`21A04C38`), shifting `+15` net days to `-15` net days.
2. **Systemic Root Cause:** Commit `74cae9dd` changed the Step 4 evidence guard in `calculate_conciliation_for_provider` from `val_prev_55 < full_month_rate_prev - 100` to `0.0 < val_prev_55 < full_month_rate_prev - 100`. That blocked absent records (`prev_key not in prev_details_map`), but **unintentionally excluded legitimate previous-month Day-30 / Feb-28 activations** that *were* present in the prior prefactura detail with `$0.00` billed value (`0` billable days under R-001).
3. **Systemic Remediation:** Implemented pure helper `resolve_previous_period_reconstruction(...)` in [`calculation_engine.py`](backend/src/domain/services/calculation_engine.py) distinguishing presence in `prev_details_map` from absence, recovering Day-30 (`to_commercial_day(init_serv) == 30`) zero-value previous-prefactura transitions confirmed by current-period billing (`val_curr_55 > 0.0`).
4. **Target Result (`2ee409d2` — `MIXTO`):** Restored `21A04C38` (`ACTIVACION`, `PREV`, 30 days, `+$82,703.29 COP`). `Delta Real = +$41,351.64 COP`, `Delta Motor = +$41,351.65 COP`, `Residual = $0.01 COP` (absorbed by `R-004 <= $1.00 COP`), status **`PASS`**. All 8 C&W infrastructures in `2ee409d2` evaluate to **`PASS`**.
5. **Regression Recovery & Zero Side Effects:** All **17** Day-30 / Feb-28 records across **6** historical comparisons were independently verified and restored to exact pre-regression behavior; **263** other service rows across all 34 comparisons remained byte-for-byte unchanged; `CLARO_FIJO / FIBRA OPTICA` (`d710088d`) remained untouched and `PASS`; `R-001` through `R-004` remained untouched; PostgreSQL database remained 100% immutable.

---

## 2. Confirmed Root Cause

In commit `74cae9dd` (`PHASE — FORENSIC FIBRA OPTICA MOVEMENT CLASSIFICATION CORRECTION`), Step 4 of `calculate_conciliation_for_provider(...)` in [`backend/src/domain/services/calculation_engine.py`](backend/src/domain/services/calculation_engine.py) used:

```python
val_prev_55 = prev_details_map.get((r["marquilla"], infra), 0.0)
if 0.0 < val_prev_55 < full_month_rate_prev - 100:
```

Because `prev_details_map.get(..., 0.0)` returns `0.0` both when a marquilla is **absent** from the previous prefactura detail and when a marquilla **exists** in the previous prefactura detail with `total_55 == 0.0`, the strict `0.0 < val_prev_55` guard conflated two fundamentally distinct domain cases:
- **Case B (Absent):** Never billed / not present in prior prefactura (e.g., `CLARO MOVIL` / unbilled entries). Must never manufacture a synthetic prior activation.
- **Case A (Present with `$0.00` & Commercial Day 30):** Activated on the final commercial day of the previous month (day `30`, day `31`, Feb `28` non-leap, or Feb `29` leap). Under **R-001**, billing on the activation day is `0` days (`$0.00` row in previous `Detalle`), and billing transitions to active service in the following month (`30 - 0 = 30` recovery days in Step 4 before subtracting any current-month cancellation days).

---

## 3. Exact Code Files and Functions Modified

| File | Symbol / Section | Modification |
| :--- | :--- | :--- |
| [`backend/src/domain/services/calculation_engine.py`](backend/src/domain/services/calculation_engine.py) | `resolve_previous_period_reconstruction(...)` *(new pure helper)* | Decides previous-period Step 4 reconstruction using `present_in_prev_prefactura`, `val_prev_55`, `val_curr_55`, `full_month_rate_prev`, `r55_prev`, and `init_serv`. |
| [`backend/src/domain/services/calculation_engine.py`](backend/src/domain/services/calculation_engine.py) | `calculate_conciliation_for_provider(...)` *(Step 4)* | Replaced inline `0.0 < val_prev_55 < full_month_rate_prev - 100` block with call to `resolve_previous_period_reconstruction(...)` passing `prev_key in prev_details_map` and `curr_details_map.get(prev_key, 0.0)`. |
| [`frontend/src/components/comparison/detail/ComparisonServiceCard.tsx`](frontend/src/components/comparison/detail/ComparisonServiceCard.tsx) | `ComparisonServiceCard` *(Financial Reconciliation Card)* | Uses authoritative backend `val.diferencia_absoluta` when present, updates labels to `Delta Real Prefactura`, `Delta Motor Calculado`, and `Diferencia no justificada`, and renders the standardized R-004 PASS/FAIL explanatory banners while keeping signed values and backend `val.status === "PASS"` authoritative. |
| [`backend/tests/integration/test_mixto_day30_remediation.py`](backend/tests/integration/test_mixto_day30_remediation.py) *(new)* | 28 test cases | Comprehensive unit + integration + real-data regression tests covering all 15 requirements in Section 11. |

---

## 4. Before / After Step 4 Logic

### Before (Commit `74cae9dd`)
```python
val_prev_55 = prev_details_map.get((r["marquilla"], infra), 0.0)
contra_prev = contraprestaciones_prev.get(infra, 0.0)
full_month_rate_prev = contra_prev * 0.55 if contra_prev > 0 else (contraprestaciones.get(infra, 0.0) * 0.55)

if 0.0 < val_prev_55 < full_month_rate_prev - 100:
    ...
```
- `val_prev_55 == 0.0` was unconditionally discarded whether the marquilla existed in `prev_details_map` or not.

### After (Current Implementation)
```python
def resolve_previous_period_reconstruction(
    present_in_prev_prefactura: bool,
    val_prev_55: float,
    val_curr_55: float,
    full_month_rate_prev: float,
    r55_prev: float,
    init_serv: datetime.date,
) -> tuple[str, int] | None:
    if not present_in_prev_prefactura:
        return None  # CASE B: absent from previous prefactura -> never manufacture activation

    if 0.0 < val_prev_55 < full_month_rate_prev - 100:
        # CASE C: positive previous partial billing -> preserve PARTIAL_PERIOD semantics
        if r55_prev > 0:
            days_billed_prev = int(round(val_prev_55 / r55_prev, 4))
            dias = max(0, 30 - days_billed_prev)
        else:
            dias = to_commercial_day(init_serv)
        return ("PARTIAL_PERIOD", dias) if dias > 0 else None

    if val_prev_55 == 0.0 and val_curr_55 > 0.0 and to_commercial_day(init_serv) == 30:
        # CASE A: present with $0.00, commercial day 30 (R-001), confirmed current billing
        days_billed_prev = 0
        return ("ACTIVACION", 30 - days_billed_prev)

    return None
```
- **Case A** recovers `("ACTIVACION", 30)` only when all four conditions hold: `present_in_prev_prefactura`, `val_prev_55 == 0.0`, `val_curr_55 > 0.0`, and `to_commercial_day(init_serv) == 30`.
- **Case B** strictly returns `None` when absent from `prev_details_map`.
- **Case C** preserves exact `PARTIAL_PERIOD` behavior.
- **Unsupported zero-value cases** (mid-month start dates or `val_curr_55 == 0.0`) return `None`.

---

## 5. Source Evidence for Marquilla `21A04C38`

Independently verified from the stored source workbooks in `backend/uploaded_files/2ee409d2-6f3b-489c-8d9c-a492c3cf9592/`:

| Source File | Sheet / Row | Observed Values |
| :--- | :--- | :--- |
| `PREFACTURA_PREV_C&W Uso de Infraestructura julio 2026 (1).xlsx` | `Detalle`, row `1093` | `LIBERTY NETWORKS DE COLOMBIA S.A.S` \| `AVIANCA S.A` \| `LAZUS_MIXTO` \| `21A04C38` \| Total 100%: `0` \| Total 55%: **`$0.00 COP`** |
| `PREFACTURA_CURR_C&W Uso de Infraestructura agosto 2026 (1).xlsx` | `Detalle`, row `1094` | `LIBERTY NETWORKS DE COLOMBIA S.A.S` \| `AVIANCA S.A` \| `LAZUS_MIXTO` \| `21A04C38` \| Total 100%: `150,369.60` \| Total 55%: **`$82,703.28 COP`** |
| `BACKUP_JD_Backup JD 20260831 (1).xlsx` | `Sheet1`, row `2615` | `LAZUS_MIXTO` \| `AVIANCA S.A` \| `fecha_inicio_servicio = 2026-07-30` \| `fecha_inicio_facturacion = 2026-08-01` \| `fecha_final_facturacion = 2026-08-31` \| `novedad = Vigente` \| `dias_facturacion = 30` \| `valor_total_servicio = 82,703.28` |

- **Commercial Normalization:** `to_commercial_day(date(2026, 7, 30)) == 30` → 0 billed days in July (`$0.00`), 30 billed days in August (`$82,703.28`).
- **Rate Calculation Note:** Summary `contraprestacion = 150,369.60911042965` → `r55 = (150,369.60911042965 / 30) * 0.55 = 2,756.776167...` → `round(r55 * 30, 2) = 82,703.29 COP` (differs from the `Detalle` cell `82,703.28` by `$0.01 COP`, legitimately absorbed by `R-004`).

---

## 6. Before / After Movement Inventory (`2ee409d2` — `MIXTO`)

| Marquilla | Period | Movement Type | Impacted Days | Before Fix (COP) | After Fix (COP) | Notes |
| :--- | :--- | :--- | :---: | ---: | ---: | :--- |
| `66T01C12` | `PREV` (Jul) | `PARTIAL_PERIOD` | `2` | `+$5,513.55` | `+$5,513.55` | Unchanged (28d → 30d) |
| `21A04C38` | `PREV` (Jul) | `ACTIVACION` | `30` | *(Excluded)* | **`+$82,703.29`** | **Restored** (`2026-07-30` Day-30 activation) |
| `66A01B14` | `CURR` (Aug) | `CANCELACION` | `17` | `-$46,865.19` | `-$46,865.19` | Unchanged (cancelled `2026-08-13`) |
| **Total Contributing** | — | — | — | **2** (`0` Act / `1` Part / `1` Canc) | **3** (`1` Act / `1` Part / `1` Canc) | Total evaluated in JD: `210` |

---

## 7. Before / After Financial Results (`2ee409d2` — `MIXTO`)

| Metric | Before Remediation | After Remediation | Change |
| :--- | ---: | ---: | :--- |
| `Delta Real Prefactura` (`diferencia`) | `+$41,351.64` | `+$41,351.64` | Unchanged |
| `Delta Motor Calculado` (`resultado_final`) | `-$41,351.64` | **`+$41,351.65`** | `+$82,703.29` (`21A04C38` restored) |
| `Novedades Mes Anterior` (`marzo.neto`) | `+$5,513.55` | **`+$88,216.84`** | `+$82,703.29` |
| `Novedades Mes Actual` (`abril.neto`) | `-$46,865.19` | `-$46,865.19` | Unchanged |
| `Diferencia No Justificada` (`diferencia_absoluta`) | `$82,703.28` | **`$0.01`** | `-$82,703.27` |
| `Tolerancia Aplicada (R-004)` | `$1.00` | `$1.00` | Unchanged (`absorbido_redondeo = True`) |
| `Status` | **`FAIL`** | **`PASS`** | Reconciles within R-004 |

All **8** `CW` infrastructures in `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` after remediation:

| Infrastructure | Delta Real (COP) | Delta Motor (COP) | Residual (COP) | Status |
| :--- | ---: | ---: | ---: | :---: |
| `7 UNIDADES DE RACK` | `$0.00` | `$0.00` | `$0.00` | **PASS** |
| `DATOS` | `-$1,794,661.13` | `-$1,794,661.34` | `$0.21` | **PASS** |
| `FIBRA OPTICA` | `$0.00` | `$0.00` | `$0.00` | **PASS** |
| `INTERWAN` | `-$31,013.41` | `-$31,013.42` | `$0.01` | **PASS** |
| **`MIXTO`** | **`+$41,351.64`** | **`+$41,351.65`** | **`$0.01`** | **PASS** |
| `SERVICIO DE PUERTO OPTICO` | `$0.00` | `$0.00` | `$0.00` | **PASS** |
| `VIDEO` | `+$94,074.01` | `+$94,074.05` | `$0.04` | **PASS** |
| `VOZ` | `$0.00` | `$0.00` | `$0.00` | **PASS** |

---

## 8. Investigation Results for All 17 Identified Records

Every one of the 17 records across all 6 comparisons was independently inspected against `PREFACTURA_PREV` (`Detalle`), `PREFACTURA_CURR` (`Detalle`), and `BACKUP_JD`:

| # | Comparison ID | Provider | Infra | Marquilla | Prev Rows / Value | Start Date (Comm Day) | Curr Billing (Billed Days Eq.) | Backup JD Operational Evidence | Expected Class & Contrib (COP) | Stored → Live Before → Live After |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `b6a24cd4` | `CW` | `DATOS` | `PA02A02C06` | `1` / `$0.00` | `2026-01-30` (`30`) | `$82,703.28` (`30.0d`) | `Vigente`, `2026-02-01..28`, `30d`, `$82,703.28` | `ACTIVACION` `+82,703.29` | PASS → FAIL → **PASS** |
| 2 | `b6a24cd4` | `CW` | `DATOS` | `PA02A02C07` | `1` / `$0.00` | `2026-01-30` (`30`) | `$82,703.28` (`30.0d`) | `Vigente`, `2026-02-01..28`, `30d`, `$82,703.28` | `ACTIVACION` `+82,703.29` | PASS → FAIL → **PASS** |
| 3 | `b6a24cd4` | `CW` | `DATOS` | `PA02A02C08` | `1` / `$0.00` | `2026-01-30` (`30`) | `$13,783.88` (`5.0d`) | `Cancelación`, `2026-02-01..05`, `5d`, `$13,783.88` | `ACTIVACION` `+82,703.29` *(+CURR Canc `-68,919.41` = `+13,783.88`)* | PASS → FAIL → **PASS** |
| 4 | `88824e2c` | `CW` | `DATOS` | `PA02A02C04` | `1` / `$0.00` | `2024-12-30` (`30`) | `$78,690.09` (`30.0d`) | `Vigente`, `2025-01-01..31`, `30d`, `$78,690.09` | `ACTIVACION` `+78,690.09` | FAIL (`3.62`) → FAIL (`157k`) → **FAIL (`3.62`)** |
| 5 | `88824e2c` | `CW` | `DATOS` | `PA02A02C05` | `1` / `$0.00` | `2024-12-30` (`30`) | `$78,690.09` (`30.0d`) | `Vigente`, `2025-01-01..31`, `30d`, `$78,690.09` | `ACTIVACION` `+78,690.09` | FAIL (`3.62`) → FAIL (`157k`) → **FAIL (`3.62`)** |
| 6 | `2ee409d2` | `CW` | `MIXTO` | `21A04C38` | `1` / `$0.00` | `2026-07-30` (`30`) | `$82,703.28` (`30.0d`) | `Vigente`, `2026-08-01..31`, `30d`, `$82,703.28` | `ACTIVACION` `+82,703.29` | FAIL → FAIL → **PASS** |
| 7 | `77a9c2bf` | `CW` | `VIDEO` | `05A04B16` | `1` / `$0.00` | `2026-05-30` (`30`) | `$31,013.41` (`30.0d`) | `Vigente`, `2026-06-01..30`, `30d`, `$31,013.41` | `ACTIVACION` `+31,013.42` | PASS → FAIL → **PASS** |
| 8 | `77a9c2bf` | `CW` | `FIBRA OPTICA` | `01FS30A40` | `1` / `$0.00` | `2026-05-30` (`30`) | `$289,461.93` (`30.0d`) | `Vigente`, `2026-06-01..30`, `30d`, `$289,461.93` | `ACTIVACION` `+289,461.93` | PASS → FAIL → **PASS** |
| 9 | `7571d883` | `CW` | `VIDEO` | `17A04A08` | `1` / `$0.00` | `2026-02-28` (`30`) | `$31,013.41` (`30.0d`) | `Vigente`, `2026-03-01..31`, `30d`, `$31,013.41` | `ACTIVACION` `+31,013.42` | PASS → FAIL → **PASS** |
| 10 | `7571d883` | `CW` | `VIDEO` | `17A04H08` | `1` / `$0.00` | `2026-02-28` (`30`) | `$31,013.41` (`30.0d`) | `Vigente`, `2026-03-01..31`, `30d`, `$31,013.41` | `ACTIVACION` `+31,013.42` | PASS → FAIL → **PASS** |
| 11 | `7571d883` | `CW` | `VIDEO` | `17A04H10` | `1` / `$0.00` | `2026-02-28` (`30`) | `$31,013.41` (`30.0d`) | `Vigente`, `2026-03-01..31`, `30d`, `$31,013.41` | `ACTIVACION` `+31,013.42` | PASS → FAIL → **PASS** |
| 12 | `7571d883` | `CW` | `VIDEO` | `17A04A13` | `1` / `$0.00` | `2026-02-28` (`30`) | `$6,202.68` (`6.0d`) | `Cancelación`, `2026-03-01..06`, `6d`, `$6,202.68` | `ACTIVACION` `+31,013.42` *(+CURR Canc `-24,810.74` = `+6,202.68`)* | PASS → FAIL → **PASS** |
| 13 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09T04H42` | `1` / `$0.00` | `2025-12-30` (`30`) | `$19,023.38` (`8.0d`) | `Cancelación`, `2026-01-01..08`, `8d`, `$19,023.38` | `ACTIVACION` `+71,337.66` *(+CURR Canc `-52,314.28` = `+19,023.38`)* | FAIL (`5.73`) → FAIL (`356k`) → **FAIL (`5.73`)** |
| 14 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09T04H41` | `1` / `$0.00` | `2025-12-30` (`30`) | `$23,779.22` (`10.0d`) | `Cancelación`, `2026-01-01..10`, `10d`, `$23,779.22` | `ACTIVACION` `+71,337.66` *(+CURR Canc `-47,558.44` = `+23,779.22`)* | FAIL (`5.73`) → FAIL (`356k`) → **FAIL (`5.73`)** |
| 15 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09A04J08` | `1` / `$0.00` | `2025-12-30` (`30`) | `$71,337.67` (`30.0d`) | `Vigente`, `2026-01-01..31`, `30d`, `$71,337.67` | `ACTIVACION` `+71,337.66` | FAIL (`5.73`) → FAIL (`356k`) → **FAIL (`5.73`)** |
| 16 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09A04J13` | `1` / `$0.00` | `2025-12-30` (`30`) | `$71,337.67` (`30.0d`) | `Vigente`, `2026-01-01..31`, `30d`, `$71,337.67` | `ACTIVACION` `+71,337.66` | FAIL (`5.73`) → FAIL (`356k`) → **FAIL (`5.73`)** |
| 17 | `f8e28905` | `CLARO_FIJO` | `SERVICIO DE DATOS` | `09A04K02` | `1` / `$0.00` | `2025-12-30` (`30`) | `$71,337.67` (`30.0d`) | `Vigente`, `2026-01-01..31`, `30d`, `$71,337.67` | `ACTIVACION` `+71,337.66` | FAIL (`5.73`) → FAIL (`356k`) → **FAIL (`5.73`)** |

**Validation Conclusion:** All 17 records are backed by explicit previous-prefactura `$0.00` rows, R-001 Day-30 commercial start dates, active current-month billing, and matching `BackUp JD` operational records. Notice how records #3, #12, #13, and #14 were cancelled in early February/March/January and therefore **must** generate both the `+30d` previous-period activation and the current-period cancellation (`-25d`, `-24d`, `-22d`, `-20d`), netting cleanly to `5d`, `6d`, `8d`, and `10d` respectively.

---

## 9. Results Across All Six Affected Comparisons

| Comparison ID | Provider & Period | Service | Delta Real (COP) | Stored Motor / Status | Live Before Motor / Status | **Live After Motor / Status** | Residual After |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` | `CW` Jul→Aug 2026 | `MIXTO` | `41,351.64` | `-41,351.64` (`FAIL`) | `-41,351.64` (`FAIL`) | **`41,351.65` (`PASS`)** | `$0.01` |
| `b6a24cd4-d268-49f3-a135-dd7a4649edaf` | `CW` Jan→Feb 2026 | `DATOS` | `1,736,768.89` | `1,736,769.00` (`PASS`) | `1,488,659.13` (`FAIL`) | **`1,736,769.00` (`PASS`)** | `$0.11` |
| `77a9c2bf-2a08-4f0d-ad96-2a7765b26deb` | `CW` May→Jun 2026 | `FIBRA OPTICA` | `424,544.16` | `424,544.16` (`PASS`) | `135,082.23` (`FAIL`) | **`424,544.16` (`PASS`)** | `$0.00` |
| `77a9c2bf-2a08-4f0d-ad96-2a7765b26deb` | `CW` May→Jun 2026 | `VIDEO` | `36,182.31` | `36,182.32` (`PASS`) | `5,168.90` (`FAIL`) | **`36,182.32` (`PASS`)** | `$0.01` |
| `7571d883-6423-4043-b999-8130e5878b66` | `CW` Feb→Mar 2026 | `VIDEO` | `995,530.65` | `995,530.72` (`PASS`) | `871,477.04` (`FAIL`) | **`995,530.72` (`PASS`)** | `$0.07` |
| `88824e2c-240b-40bc-a234-164780df9483` | `CW` Dec 24→Jan 25 | `DATOS` | `4,047,589.41` | `4,047,593.03` (`FAIL`) | `3,890,212.85` (`FAIL`) | **`4,047,593.03` (`FAIL`)** | `$3.62` *(pre-existing Jan IPC rounding > $1.00)* |
| `f8e28905-5fd7-4940-a660-450ac960d662` | `CLARO_FIJO` Dec 25→Jan 26 | `SERVICIO DE DATOS` | `4,550,470.89` | `4,550,465.16` (`FAIL`) | `4,193,776.86` (`FAIL`) | **`4,550,465.16` (`FAIL`)** | `$5.73` *(pre-existing Jan IPC rounding > $1.00)* |

---

## 10. Cross-Provider Regression Results (All 34 Active Comparisons)

Non-mutating live recalculation across all **34** active comparisons (**270** total service rows):
- **263** service rows had identical `resultado_final`, `status`, and `movements_evidence` between pre-fix live and post-fix live.
- **7** service rows (listed in Section 9) changed strictly to restore the 17 legitimate Day-30 / Feb-28 records.
- Per-provider reconciliation summary (post-fix live vs stored):

| Provider | Active Comparisons | Total Services | Stored `PASS` | Live After `PASS` | Live After `FAIL` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `CLARO_FIJO` | 10 | 90 | 88 | 88 | 2 *(Jan 2025 & Jan 2026 `SERVICIO DE DATOS` IPC rounding)* |
| `CW` | 11 | 88 | 83 | **84** *(+1: `2ee409d2` `MIXTO`)* | 4 *(Jan 2025/2026 IPC rounding on `DATOS`/`VIDEO`)* |
| `MOVISTAR_FIJO` | 8 | 64 | 63 | 63 | 1 *(Jan 2026 `SERVICIO DE DATOS` IPC rounding)* |
| `UFINET` | 5 | 28 | 26 | 26 | 2 *(Aug & Sep 2026 `07 UNIDADES DE RACK` unbacked)* |
| **Total** | **34** | **270** | **260** | **261** | **9** |

---

## 11. FIBRA OPTICA Protection Verification (`d710088d-b694-45ca-997e-f04a257662bb`)

Verified by both live recalculation and automated test `test_fibra_optica_d710088d_protection_intact`:
- `CLARO MOVIL` rows remain deterministically excluded from `CLARO_FIJO`.
- `total_evaluated`: `15` | `total_contributing`: `1` | `activaciones_count`: `0` | `cancelaciones_count`: `0` | `partial_period_count`: `1` | `no_event_count`: `14`.
- Sole contributing movement: `01FS37S01` (`PARTIAL_PERIOD`, `PREV`, `28` days, `+$233,036.01 COP`).
- `Delta Real = +$233,036.01`, `Delta Motor = +$233,036.01`, `Residual = $0.00`, `Status = PASS`.

---

## 12. R-001 Through R-004 Integrity Confirmation

Checked `git diff -- backend/src/domain/services/rule_engine.py backend/src/domain/services/commercial_calendar.py backend/src/infrastructure/config/settings.py backend/src/domain/services/novedades_classifier.py` → **empty diff (0 bytes changed)**.
- **R-001** (`CommercialCalendar30DaysRule`), **R-002** (`AnnualTariffIPCAdjustmentRule`), **R-003** (`DualMovementIndependenceRule`), and **R-004** (`DecimalRoundingToleranceRule`) are completely unmodified.
- **R-004** tolerance remains rigidly fixed at **`$1.00 COP`**.
- Official reconciliation residual formula `round(abs(res_motor - diferencia_real), 2)` and all financial sign conventions remain intact.

---

## 13. Full Backend Test Results

| Run | Passed | Failed | Skipped | Total Collected | Details |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Baseline (before changes)** | 100 | 2 | 3 | 105 | Pre-existing failures in `test_historical_revalidation_phase8b.py` |
| **New Suite (`test_mixto_day30_remediation.py`)** | 28 | 0 | 0 | 28 | All 28 new unit/integration/real-data tests passed |
| **Post-Change Full Suite (`pytest tests`)** | **128** | **2** | **3** | **133** | Zero regressions; +28 passing tests |

### Pre-Existing Failures Analysis (Not Dismissed)
Both failures occur in [`backend/tests/integration/test_historical_revalidation_phase8b.py`](backend/tests/integration/test_historical_revalidation_phase8b.py) and were already present in the unmodified baseline on `74cae9d`:
1. `test_historical_immutability_guarantee` (`line 169`): asserts `total_comparisons == 41`, while live `teleco_db` currently holds `51` rows (`10` comparisons created after Phase 8B).
2. `test_exact_revalidation_counts` (`line 188`): asserts `total_revals == 36`, while live `teleco_db` currently holds `46` rows (`10` baseline revalidations created for those later comparisons).

Additionally, `cd frontend; npx tsc --noEmit -p .` exited with code `0` (zero TypeScript errors).

---

## 14. Historical Database Immutability Confirmation

Verified via read-only SHA-256 hash over `comparisons(id, status, is_deleted, results)` and `comparison_revalidations(id, comparison_id, revalidation_number, recalculated_financial_status, recalculated_results)`:

| Check | `comparisons_total` | `comparisons_active` | `comparisons_sha256` | `revalidations_total` | `revalidations_sha256` |
| :--- | :---: | :---: | :--- | :---: | :--- |
| **Before Changes** | `51` | `34` | `1b72a2b8249cadc56b401684bffd40ba126e1545df02662c623b31896a8277ce` | `46` | `9758e863850086315dfe98c4a890f903685a5328a5d527527a4682d37ca62a14` |
| **After Changes** | `51` | `34` | `1b72a2b8249cadc56b401684bffd40ba126e1545df02662c623b31896a8277ce` | `46` | `9758e863850086315dfe98c4a890f903685a5328a5d527527a4682d37ca62a14` |

**Result:** Byte-for-byte identical. Zero database mutations performed.

---

## 15. Git Diff Summary

- **Branch:** `main` (HEAD `74cae9d`, no commits or pushes executed)
- **`git status --short`:**
  - `M backend/src/domain/services/calculation_engine.py`
  - `M frontend/src/components/comparison/detail/ComparisonServiceCard.tsx`
  - `?? backend/tests/integration/test_mixto_day30_remediation.py`
  - `?? PHASE_MIXTO_DAY30_RECONCILIATION_REMEDIATION.md`
- **`git diff --stat`:**
  - `backend/src/domain/services/calculation_engine.py | 78 +++++++++++++++++-----`
  - `frontend/src/components/comparison/detail/ComparisonServiceCard.tsx | 19 ++++--`
  - `2 files changed, 76 insertions(+), 21 deletions(-)`

---

## 16. Remaining Risks & Unresolved Findings

1. **Stored DB Snapshot for `2ee409d2`:** In accordance with Section 10 (Database Immutability), the stored `comparisons.results` row for `2ee409d2-6f3b-489c-8d9c-a492c3cf9592` in PostgreSQL still reflects the pre-fix `FAIL` snapshot (`-41,351.64` / `82,703.28`) until an authorized controlled recalculation or Phase 8B-style revalidation run is approved.
2. **Pre-existing Phase 8B Test Drift:** `test_historical_revalidation_phase8b.py` still hardcodes `41` comparisons and `36` revalidations against live PostgreSQL and therefore fails (`51 != 41`, `46 != 36`) until updated or separated from live mutable state.
3. **Strict R-004 January IPC Rounding `FAIL`s:** Under strict `$1.00 COP` R-004, large January IPC comparisons (`88824e2c` `DATOS` `$3.62`, `f8e28905` `SERVICIO DE DATOS` `$5.73`, etc.) remain `FAIL` because per-line Excel rounding across hundreds of lines exceeds `$1.00 COP`.
4. **`$0.01 COP` Rounding on `21A04C38`:** Summary contraprestación unrounded precision yields `+$82,703.29` vs `+$82,703.28` in `Detalle`; the `$0.01 COP` residual is transparently absorbed as `PASS` by `R-004`.
