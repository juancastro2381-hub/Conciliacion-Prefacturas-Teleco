# PHASE — NEW SERVICE & BILLING UNIT RECOGNITION FORENSIC AUDIT

**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Execution Mode:** Strict Read-Only Forensic Audit (`IMPLEMENTATION: STRICTLY NOT AUTHORIZED` | `DATABASE MUTATIONS: STRICTLY PROHIBITED`)  
**Audit Date (Local):** `2026-12-06`  
**Target Comparison:** `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9` (`UFINET`, Agosto → Septiembre 2026)  
**Target Infrastructure:** `07 UNIDADES DE RACK` (`7UR_UFINET` / marquilla `01A48U06`)

---

## 1. Executive Findings

1. **The target UFINET service is NOT failing because operational evidence is missing.** In comparison `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`, the new billing unit (`marquilla = 01A48U06`, `INMACULADA GUADALUPE Y AMIGOS EN CIA`, `7UR_UFINET`) is present in **both** the September 2026 prefactura (`Detalle` row `13`, `total_55 = $432,692.63 COP`, corresponding to summary row `25` `07 UNIDADES DE RACK`) and the September 2026 `BackUp JD` (`row 3357`, `fecha_inicio_servicio = 2026-09-14`, `fecha_inicio_facturacion = 2026-09-14`, `dias_facturacion = 16`, `valor_total_servicio = $432,692.63`). `classify_provider` identifies `UFINET` and `classify_novedades` classifies it as `["ACTIVACION"]`.
2. **Primary Defect — Split-Identity / Asymmetric Infrastructure Mapping:** When `calculation_engine.py` maps `"7UR_UFINET"` through `map_infrastructure_type(ProviderEnum.UFINET, ...)` (`L90-102`), `"07 UNIDADES DE RACK"` / `"7UR"` is absent from the UFINET hardcoded branch, causing it to fall through as the raw literal `"7UR_UFINET"`. Meanwhile, summary ingestion (`L217`) normalizes the summary row `"07 UNIDADES DE RACK"` with its leading zero intact. One commercial service is split into **two disconnected buckets**:
   - `"07 UNIDADES DE RACK"`: holds tariff (`$1,475,089.00`), `cantidad_prev = 0`, `cantidad_curr = 1`, `diferencia = +$432,692.63`, but **`0` evaluated movements** → `resultado_final = $0.00` → **`FAIL`** (`gap = -$432,692.63`).
   - `"7UR_UFINET"`: receives the valid BackUp JD `ACTIVACION` (`01A48U06`, `16` days), but has `contraprestacion = $0.00`, `r55 = $0.00`, `diferencia = $0.00` → `resultado_final = $0.00` → **phantom `PASS`** with `valor = $0.00`.
3. **Downstream Historical Discovery (Next Month Also Broken):** A read-only scan of all `34` active historical comparisons revealed that the **following period** `30e7e8be-79c3-43bd-9057-0f0892717ed5` (`Comparacion Ufinet sep - oct 2026`) also fails on `07 UNIDADES DE RACK` (`Delta Real = +$378,606.05 COP`, `Delta Motor = $0.00 COP`, `Evaluados en JD = 0`) for the exact same reason: `01A48U06` (`fecha_inicio_servicio = 2026-09-14`, `fecha_inicio_facturacion = 2026-10-01`, `MES_COMPLETO`) is mapped to `"7UR_UFINET"` instead of `"07 UNIDADES DE RACK"`, preventing Step 4 (`KB-R-002`) from recovering the `14` unbilled days (`14 × $27,043.2983 = $378,606.18`, residual `$0.13 <= $1.00 COP`).
4. **Systemic Architectural Gaps Beyond UFINET:**
   - **Closed hardcoded provider mapping (`calculation_engine.py:31-149`):** New commercial offerings (notably variable-capacity rack units with leading zeros or provider-specific suffixes) or unmapped labels (`CLARO FIJO_TV METROS` found unmapped in `10` active Claro Fijo comparisons) cannot self-resolve via canonical domain semantics or cross-workbook detail-to-summary linkage.
   - **Day-1 New Service Blind Spot (`novedades_classifier.py:76-77` & `calculation_engine.py:291`):** A brand-new service starting billing on day `1` of the current month (`fecha_inicio_facturacion == day 1`, `fecha_final_facturacion == month end`) is classified context-free as `["MES_COMPLETO"]` and unconditionally skipped by Step 3 (`L291`), while Step 4 (`L398`) only scans `fecha_inicio_servicio` in `PREV`. Any Day-1 new service absent from `PREFACTURA_PREV` will evaluate `Delta Motor = $0.00` and falsely `FAIL`.
   - **Silent Phantom Buckets & Unreported Gaps:** Unmapped BackUp JD records create zero-tariff buckets (`contraprestacion = 0.0`) that are silently marked `PASS`, while `cantidad_curr > cantidad_prev` (or `Delta Real != 0`) with `total_evaluated == 0` emits no missing-evidence diagnostic.
5. **Exact Financial Proof Without Code Changes:** Linking `01A48U06` (`16` days in Sep) to `"07 UNIDADES DE RACK"` (`contraprestacion = $1,475,089.00`) produces `r55 = (1,475,089.00 / 30) * 0.55 = $27,043.298333...`, `Delta Motor = 16 * r55 = $432,692.77`, `Delta Real = $432,692.63`, and residual `|$432,692.77 - $432,692.63| = $0.14 COP <= $1.00 COP` (`PASS` under immutable `R-004`).

---

## 2. Exact Target Comparison Reproduction

### 2.1 Stored Comparison Metadata & Input Artifacts

- **Comparison ID:** `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`
- **Name:** `Comparacion Ufinet agosto - septiembre 2026`
- **Provider / Period:** `UFINET` | `2026-08-01` → `2026-09-01` (`status = COMPLETADA`)
- **Snapshot Baseline:** `engine_version = 1.0.0`, `configuration_fingerprint = bd62d718cacf453ef367e1c4c27044d6a4e00e41c379cde7c70bf73fe237c21a`, `calculation_timestamp = 2026-11-30T08:58:51.806928+00:00`
- **Input Files & SHA-256 Checksums:**
  - `PREFACTURA_PREV`: `UFINET - C&W Uso de Infraestructura agosto 2026.xlsx` (`31,390` bytes, SHA-256 `c2fba8940d9fc72389b1ab17c0c8dd0c652c8c0c8ff99c9429b07f05b8d4ca5a`)
  - `PREFACTURA_CURR`: `UFINET - C&W Uso de Infraestructura septiembre 2026.xlsx` (`31,287` bytes, SHA-256 `3f6a14bd9946609934e4960590be5be15f169a5638c25e75249c5fb40648d9f1`)
  - `BACKUP_JD`: `BackUp JD 20260930.xlsx` (`883,945` bytes, SHA-256 `6532aa02989ffe89b5568f0ee76103819a870960b73cc82cd37ac18a5a5b7316`)

### 2.2 Raw Source Records

**Prefactura Anterior (Agosto 2026) — Summary (`5` services) & Detail:**
- Summary services parsed: `SERVICIO DE DATOS` (`qty=6`, `$470,550.06`), `SERVICIO DE INTERWAN` (`qty=4`, `$121,694.76`), `SERVICIO DE VIDEO` (`qty=1`, `$30,423.69`), `SERVICIO DE VOZ` (`qty=1`, `$30,423.69`), `42 UNIDADES DE RACK` (`qty=1`, `contraprestacion=$7,375,449.86233097`, `$4,056,497.43`).
- **`07 UNIDADES DE RACK` / `7UR_UFINET` / `01A48U06`:** **Genuinely absent** from both Agosto summary and Agosto detail (`prev_det_ur_rack` contains only `02A21U42` / `42UR_UFINET`).

**Prefactura Actual (Septiembre 2026) — Summary (`6` services) & Detail (`Detalle` row `13`):**
- Summary sheet `UFINET` Row `25`: `C = "07 UNIDADES DE RACK"`, `F (cantidad) = "1"`, `H (contraprestacion) = "1475089"`, `I (100%) = "786713.87"`, `M (total_55) = "432692.63"`, `P (45%) = "354021.24"`.
- Detail sheet `Detalle` Row `13`: `A (operador) = "UFINET COLOMBIA S.A"`, `B (tenedor) = "INMACULADA GUADALUPE Y AMIGOS EN CIA"`, `C (descripcion_servicio) = "7UR_UFINET"`, `D (marquilla) = "01A48U06"`, `E (100%) = "786713.87272727268"`, `F (total_55) = "432692.63"`, `G (45%) = "354021.24272727274"`.

**BackUp JD (`BackUp JD 20260930.xlsx`, Row `3357`):**
- `nombre_operador`: `"LIBERTY NETWORKS DE COLOMBIA S.A.S."`
- `nombre_tenedor`: `"INMACULADA GUADALUPE Y AMIGOS EN CIA"`
- `descripcion_servicio`: `"7UR_UFINET"`
- `marquilla`: `"01A48U06"`
- `fecha_inicio_servicio`: `2026-09-14`
- `fecha_inicio_facturacion`: `2026-09-14`
- `fecha_final_facturacion`: `2026-09-30`
- `novedad`: `"Vigente"`
- `dias_facturacion`: `16`
- `valor_total_servicio`: `432692.63`

### 2.3 Non-Mutating Motor Reproduction vs. Expected Mathematical Calculation

Re-running `calculate_conciliation_for_provider(ProviderEnum.UFINET, ...)` in memory against the current engine reproduces the live `FAIL` on `07 UNIDADES DE RACK` plus a hidden `7UR_UFINET` key:

| Metric | `07 UNIDADES DE RACK` (Current) | `7UR_UFINET` (Current Phantom) | Consolidated Expected (`07 UNIDADES DE RACK`) |
|---|---|---|---|
| `contraprestacion` | `$1,475,089.00` | `$0.00` | `$1,475,089.00` |
| `tarifa_diaria_55` (`r55` unrounded) | `$27,043.30` (`27,043.298333...`) | `$0.00` | `$27,043.30` (`27,043.298333...`) |
| `cantidad_prev` → `cantidad_curr` | `0` → `1` (`+1`) | `0` → `0` (`0`) | `0` → `1` (`+1`) |
| `movements_evidence.total_evaluated` | `0` | `1` (`01A48U06`) | `1` (`01A48U06`) |
| `movements_evidence.total_contributing` | `0` | `1` (`ACTIVACION`, `16d`, `$0.00`) | `1` (`ACTIVACION`, `16d`, `$432,692.77`) |
| `diferencia` (`Delta Real`) | `$432,692.63` | `$0.00` | `$432,692.63` |
| `resultado_final` (`Delta Motor`) | `$0.00` | `$0.00` | `$432,692.77` |
| `diferencia_absoluta` (Residual) | `$432,692.63` | `$0.00` | `$0.14` |
| `status` | **`FAIL`** | **`PASS`** (false) | **`PASS`** (`<= $1.00 COP` via `R-004`) |

---

## 3. Source-File Evidence & Relevant Code Locations

### 3.1 Code Trace Across Pipeline Layers

| Pipeline Stage | File & Lines | Observed Behavior | Impact on New Service / Unit Recognition |
|---|---|---|---|
| 1. Normalization | [excel_parser.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/excel_parser.py#L32-L43) (`normalize_name`) | Uppercase + strip + accent removal only. Preserves leading zeros (`"07"`) and formatting tokens (`"UR"` vs `"UNIDADES DE RACK"`). | Preserves `"07 UNIDADES DE RACK"` literally without canonical unit equivalence. |
| 2. Summary Parsing | [excel_parser.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/excel_parser.py#L255-L300) (`parse_prefactura_summary`) | Parses all summary rows dynamically from `PREFACTURA_PREV` and `PREFACTURA_CURR` without restricting to a closed list. | Correctly ingests `"07 UNIDADES DE RACK"` in `curr_summary` (`qty=1`, `contra=1,475,089`, `total_55=432,692.63`). |
| 3. Provider Classification | [novedades_classifier.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/novedades_classifier.py#L7-L47) (`classify_provider`) | Checks `"UFINET"` in `descripcion_servicio` (`L28-29`), correctly classifying `7UR_UFINET` as `ProviderEnum.UFINET` even when operator is `LIBERTY`. | Works accurately; not the source of failure. |
| 4. Novedad Classification | [novedades_classifier.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/novedades_classifier.py#L50-L94) (`classify_novedades`) | Returns `["ACTIVACION"]` for `2026-09-14 → 2026-09-30`. **However (`L76-77`):** if `init_date.day == 1` and `is_end_full`, always returns `["MES_COMPLETO"]` with no awareness of whether the unit existed in `PREV`. | Classifies `01A48U06` correctly as `ACTIVACION`, but systematically masks Day-1 new services as `"MES_COMPLETO"`. |
| 5. Infrastructure Mapping | [calculation_engine.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L31-L102) (`map_infrastructure_type`) | Hardcoded `if/elif` rules per provider. In `UFINET` (`L90-100`), only `"DATOS"`, `"INTERWAN"`, `"VIDEO"`, `"VOZ"`, and `"42UR" / "42 UR" / "RACK"` exist. | **`7UR_UFINET` hits `L102` (`return backup_desc`) → `"7UR_UFINET"`.** Note also `L99` (`"RACK" in desc`) would map `"7 UNIDADES DE RACK"` or `"21UR RACK"` wrongly to `"42 UNIDADES DE RACK"`! |
| 6. Defined Catalog | [calculation_engine.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L105-L149) (`get_defined_services_for_provider`) | `UFINET` (`L141-148`) lists only `5` static categories (`42 UNIDADES DE RACK` only; no `07` or `21`). | Confirms the closed static catalog lags actual commercial prefacturas. |
| 7. Summary vs Detail Key Join | [calculation_engine.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L210-L261) | Summary dicts (`L211, L217`) use raw `normalize_name(s["infraestructura"])`; Details & BackUp JD (`L241, L249, L260`) pass through `map_infrastructure_type` first. | Summary uses `"07 UNIDADES DE RACK"` while Detail/BackUp use `"7UR_UFINET"` — keys never meet. |
| 8. Step 3 & Step 4 Evaluation | [calculation_engine.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L291-L479) | Step 3 (`L291`) skips `"MES_COMPLETO"`. Step 4 (`L398`) only checks `init_serv` in `PREV`; if `key not in prev_details_map`, `KB-R-003` returns `NO_MOVEMENT`. | Day-1 new services in `CURR` (`MES_COMPLETO`) are excluded from both Step 3 and Step 4. |
| 9. Consolidation (`all_infras`) | [calculation_engine.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L599-L613) | `all_infras` unions summary keys + `nov_curr_by_infra.keys()` (`"7UR_UFINET"`). Lookups `contraprestaciones.get("7UR_UFINET", 0.0)` yield `c=0.0, r55=0.0`. | Computes `16 * 0.0 = $0.00` under `"7UR_UFINET"` (false `PASS`) while `"07 UNIDADES DE RACK"` evaluates `0` movements (`FAIL`). |
| 10. Trace & Persistence | [calculate_comparison.py](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/application/use_cases/comparisons/calculate_comparison.py#L48-L65) | Builds `_trace` using the same asymmetric `normalize_name(s["infraestructura"])` vs `map_infrastructure_type(...)`. | Persists all `7` categories (including phantom `"7UR_UFINET"`) to DB JSONB `comparisons.results`. |
| 11. Frontend Presentation | [ComparisonServiceCard.tsx](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/frontend/src/components/comparison/detail/ComparisonServiceCard.tsx#L195-L233) | Renders backend keys directly (`07 UNIDADES DE RACK`, `7UR_UFINET`), showing `val.status`, `val.cantidad_curr`, `Evaluados en JD: 0`, and backend `diferencia_absoluta`. | Accurately displays backend output; requires no workaround or status concealment. |

### 3.2 Empirical Scan Across All 34 Active Historical Comparisons

A read-only scan of all `34` active stored comparisons revealed three critical systemic facts:

1. **Unmapped `7UR_UFINET` in UFINET (`2` comparisons):**
   - `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9` (`Agosto → Septiembre 2026`): `07 UNIDADES DE RACK` (`qty 0 -> 1`, `FAIL`, `diferencia=$432,692.63`, `motor=$0.00`, `tot_ev=0`) + phantom `7UR_UFINET` (`contraprestacion=$0.00`, `PASS`, `tot_ev=1`).
   - `30e7e8be-79c3-43bd-9057-0f0892717ed5` (`Septiembre → Octubre 2026`): `07 UNIDADES DE RACK` (`qty 1 -> 1`, `FAIL`, `diferencia=$378,606.05`, `motor=$0.00`, `tot_ev=0`), while `01A48U06` (`14` unbilled Sep days, `KB-R-002`) sits silently inside `nov_curr`/`MES_COMPLETO` unlinked under `"7UR_UFINET"`.
2. **Unmapped `CLARO FIJO_TV METROS` (`10` Claro Fijo comparisons):** Present in `BackUp JD` (`map_infrastructure_type` falls through to `"CLARO FIJO_TV METROS"`) without a matching summary category in `CLARO_FIJO` prefacturas. Any fix that promotes unmapped BackUp JD keys to review flags must distinguish active/billed BackUp JD descriptions from non-billed `MES_COMPLETO` catalog rows.
3. **Legitimate Shared Marquillas Across Multiple Infrastructures (`54` instances in `CW`):** E.g., `72A03B15` (`DATOS` + `MIXTO`), `04A04F02` (`VIDEO` + `MIXTO`), `17A04A08` (`DATOS` + `VIDEO`). Therefore, commercial billing-unit identity **cannot** be `marquilla` alone; it must be **`(marquilla, canonical_infrastructure)`** so multi-service contracts are never falsely flagged as duplicates or cross-infrastructure remappings.

---

## 4. First Divergence Point

```
PREFACTURA_CURR Summary Row 25:  "07 UNIDADES DE RACK"  (contra=$1,475,089.00, total_55=$432,692.63)
PREFACTURA_CURR Detalle Row 13:  "7UR_UFINET"           (marquilla="01A48U06", total_55=$432,692.63)
BackUp JD Row 3357:              "7UR_UFINET"           (marquilla="01A48U06", 2026-09-14, 16d, $432,692.63)
                                       │
                                       ▼
  calculation_engine.py:217 (Summary):  normalize_name("07 UNIDADES DE RACK") ──▶ "07 UNIDADES DE RACK"
  calculation_engine.py:260 (BackUp) :  map_infrastructure_type(UFINET, "7UR_UFINET")
                                        └─ L99 checks `"RACK" in desc or "42UR" in desc or "42 UR" in desc` -> FALSE!
                                        └─ L102 falls through: return backup_desc ──▶ "7UR_UFINET"  ◀══ FIRST DIVERGENCE POINT
                                       │
          ┌────────────────────────────┴────────────────────────────┐
          ▼                                                         ▼
  Bucket "07 UNIDADES DE RACK"                              Bucket "7UR_UFINET"
  - contraprestacion = $1,475,089.00                        - contraprestacion = $0.00  (r55 = $0.00)
  - cantidad: 0 -> 1                                        - cantidad: 0 -> 0
  - Delta Real = +$432,692.63                               - Delta Real = $0.00
  - Evaluated BackUp movements = 0                          - Evaluated BackUp movements = 1 (01A48U06, 16d)
  - Delta Motor = $0.00  ──▶  FAIL                          - Valor Motor = 16 * $0.00 = $0.00  ──▶  Phantom PASS
```

- **Exact First Divergence Point:** [calculation_engine.py#L90-L102](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L90-L102) (`map_infrastructure_type` returning raw `"7UR_UFINET"`) paired with asymmetric summary ingestion at [calculation_engine.py#L210-L220](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L210-L220) (summary keys never canonicalized against detail descriptions).
- **Secondary Systemic Divergence Point (Day-1 New Services):** At [novedades_classifier.py#L76-L77](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/novedades_classifier.py#L76-L77) + [calculation_engine.py#L291](file:///c:/Users/juanc/OneDrive/Documentos/Desarrollo%20proyectos/Facturacion%20Teleco/Comparacion%20Prefacturas%20Teleco/backend/src/domain/services/calculation_engine.py#L291), a new unit whose `fecha_inicio_facturacion == day 1` of `CURR` is labeled `"MES_COMPLETO"` and skipped before Step 3 or Step 4 ever inspects whether `(marquilla, canonical_infra)` was absent from `PREFACTURA_PREV`.

---

## 5. Root Cause Analysis (Supported by Evidence)

1. **Asymmetric & Hardcoded Taxonomy Mapping (`calculation_engine.py:31-149`, `210-261`):** Summary names come directly from the prefactura summary table (`"07 UNIDADES DE RACK"`), while detail rows and BackUp JD rows use abbreviated codes (`"7UR_UFINET"`). `map_infrastructure_type` relies on brittle per-provider substring checks (e.g., `"42UR"` hardcoded; greedy `"RACK" in desc` in `CW` L69 and `UFINET` L99 that collides with other UR capacities) and lacks a canonical parser (`07 UNIDADES DE RACK` ≡ `7 UNIDADES DE RACK` ≡ `7UR_UFINET`) or deterministic cross-workbook `Detalle → Resumen` reconciliation linkage.
2. **Lack of Cross-Period New-Unit Commencement Detection (`novedades_classifier.py:76-77`, `calculation_engine.py:291, 394`):** Activation detection currently checks only intramonth proration (`day >= 2`) or Step 4 (`fecha_inicio_servicio` in `PREV`). When a service or billing unit is completely new in `CURR` (`(marquilla, infra)` absent in `PREFACTURA_PREV` and present in `PREFACTURA_CURR` with `fecha_inicio_facturacion` on day `1` of `CURR`), the system has no rule recognizing a `+30`-day full-month activation.
3. **Absence of Phantom-Bucket & Missing-Evidence Controls (`calculation_engine.py:599-613, 885-911`):** When `all_infras` includes a BackUp JD key not present in either prefactura summary (`contraprestacion == 0`), it liquidates movements at `$0.00` and assigns `PASS`. Conversely, when an infrastructure shows a quantity/value delta (`cantidad_curr > cantidad_prev` or `Delta Real > $1.00`) with `0` evaluated BackUp JD movements, it fails solely on arithmetic without surfacing structured missing-evidence diagnostics (`requires_human_review`).

---

## 6. Current Behavior vs. Expected Business Behavior

| Case | Current System Behavior | Expected Business Behavior |
|---|---|---|
| **UFINET `0cd0ae66` (`07 UNIDADES DE RACK` / `01A48U06`)** | Split into `"07 UNIDADES DE RACK"` (`Delta Real=$432,692.63`, `Delta Motor=$0.00`, `FAIL`) and `"7UR_UFINET"` (`c=$0.00`, `PASS`). | Unified under `"07 UNIDADES DE RACK"`; evaluates `01A48U06` (`ACTIVACION CURR`, `16d`, `+$432,692.77`); residual `$0.14 <= $1.00` → **`PASS` (`R-004`)**. |
| **UFINET `30e7e8be` (`07 UNIDADES DE RACK` / `01A48U06`)** | Split into `"07 UNIDADES DE RACK"` (`Delta Real=$378,606.05`, `FAIL`) and dropped `7UR_UFINET` `MES_COMPLETO`. | Unified under `"07 UNIDADES DE RACK"`; Step 4 (`KB-R-002`) recovers `14` prior-month partial days (`+$378,606.18`); residual `$0.13 <= $1.00` → **`PASS` (`R-004`)**. |
| **Brand-new service / marquilla starting Day 1 of `CURR`** | Classified `"MES_COMPLETO"`, ignored in Step 3 & Step 4 (`KB-R-003`); `Delta Motor=$0.00` → false `FAIL`. | Verified absent from `PREV`, present in `CURR` with BackUp JD `fecha_inicio_facturacion == day 1 CURR` → `ACTIVACION CURR` (`30` days, `+30 * r55`), reconciled via `R-004`. |
| **Unmapped BackUp JD description with `$0` summary** | Silently added to `all_infras` with `c=0.0`, `Delta=0.0`, marked `PASS`. | Resolved to matching summary category if one exists; otherwise isolated from synthetic `PASS` and flagged for review if active/billed. |
| **New service / `+1` qty in `CURR` with NO BackUp JD row** | `total_evaluated=0`, `FAIL` with generic monetary discrepancy message. | Remains **`FAIL`** (`abs(delta_real - 0) > $1.00`) AND attaches `HumanReviewFlag` (insufficient operational evidence). |

---

## 7. Generalized Recognition Model (Scenarios A–G)

Every billing unit is evaluated using the composite canonical identity `(marquilla, canonical_infra)` against three authoritative sources: `PREFACTURA_PREV` (`summary + detail`), `PREFACTURA_CURR` (`summary + detail`), and `BACKUP_JD` (`provider-scoped records`, preserving `fecha_inicio_servicio` vs `fecha_inicio_facturacion` from `KB-R-001`):

- **A. EXISTING SERVICE:** Present in `PREFACTURA_PREV` and `PREFACTURA_CURR` under the same `(marquilla, canonical_infra)`. Handled by existing `KB-R-002`, Step 3 partial continuation, Step 5 cancellations, or IPC `R-002`. Review only if BackUp JD dates contradict (`KB-R-004`).
- **B. NEW SERVICE (New Infrastructure absent from `PREFACTURA_PREV`):** Category `canonical_infra` absent in `prev_summary`, present in `curr_summary` (`qty_prev = 0, qty_curr >= 1`). Requires matching `(marquilla, canonical_infra)` in `curr_details` and `BACKUP_JD` with valid `fecha_inicio_facturacion` in `CURR` (or `KB-R-001` Day-30 transition when present in `prev_details` at `$0`). Liquidates `ACTIVACION CURR` (`30` days if day `1`, or `calculate_activation_billed_days` if day `>= 2`) using `curr_summary.contraprestacion`. `PASS` only if `abs(delta_motor - delta_real) <= $1.00`.
- **C. NEW BILLING UNIT / NEW MARQUILLA (Existing Infrastructure):** `canonical_infra` already in `prev_summary`, but specific `(marquilla, canonical_infra)` is absent in `prev_details` and present in `curr_details` + `BACKUP_JD`. Uses exact same commencement logic as **B** without touching existing units (`KB-R-003` prevents any `PREV` fabrication). `PASS` only if `abs(delta_motor - delta_real) <= $1.00`.
- **D. SERVICE RENAMING OR REMAPPING:** Same `marquilla` + `canonical_infra` matches across `PREFACTURA_PREV` and `PREFACTURA_CURR` even if raw summary string formatting differs (`"07 UNIDADES DE RACK"` vs `"7 UNIDADES DE RACK"` vs `"7UR_UFINET"`). If the raw mapped category genuinely changes for a single-row unit (`canonical_infra_prev != canonical_infra_curr`), no activation is fabricated; preserve signed deltas across both buckets and emit an informational/review diagnostic (`REMAP_DETECTED`) unless legitimate multi-service billing (different `canonical_infra` simultaneously active in `curr_details`, e.g., `CW` shared marquillas) proves independent services.
- **E. REMOVED SERVICE:** Present in `PREFACTURA_PREV`, absent in `PREFACTURA_CURR`. Existing Step 5 logic detects removal; if removed unit has no BackUp JD cancellation date, uses `round(val_prev_55 / r55_prev)` commercial days under `PENDIENTE`/`FAIL` protections already tested.
- **F. INSUFFICIENT EVIDENCE:** `qty_curr != qty_prev` or `abs(delta_real) > $1.00`, OR BackUp JD has missing/ambiguous/contradictory `fecha_inicio_facturacion`, OR unmapped active BackUp JD rows cannot resolve to any prefactura summary bucket. **Never** invent activations (`KB-R-003`) or force `PASS`: preserve `$0.00` for unverified movements, preserve `FAIL` if `abs(delta_motor - delta_real) > $1.00`, and emit `HumanReviewFlag` (`requires_human_review = True`).
- **G. POSSIBLE DUPLICATE:** Strictly defined **within `(marquilla, canonical_infra)`** (to avoid false positives on `54` legitimate `CW` multi-service marquillas active simultaneously in e.g. `DATOS` and `MIXTO`): multiple `BACKUP_JD` rows with identical `(marquilla, canonical_infra)` and conflicting commencement dates or non-dual/non-additive billing rows. Must flag `HumanReviewFlag` and never double-count (`R-003` dual `ACTIVACION` + `CANCELACION` excluded from duplicate flag).

---

## 8. Proposed Architecture & Exact Files/Functions to Modify (Design Only — Not Implemented)

1. **`backend/src/domain/services/infrastructure_identity.py` *(new pure domain helper)* or `calculation_engine.py`:**
   - Replace/augment `map_infrastructure_type(provider, backup_desc)` (`calculation_engine.py:31-102`) with a two-stage **`resolve_canonical_infrastructure(...)`** function:
     - **Stage 1 (Canonical Pattern Normalization — provider-agnostic rules):**
       - Normalize UR/rack patterns: regex `\b0*(\d+)\s*(?:UR|UNIDADES?\s+DE\s+RACK)\b` → canonical token `"{int(n)} UNIDADES DE RACK"` (stripping leading zeros strictly for matching, so `"07 UNIDADES DE RACK"` and `"7UR_UFINET"` share canonical key `"7 UNIDADES DE RACK"`, while `"42"` never collides with `"7"` or `"21"`).
       - Normalize standard families (`DATOS`, `VOZ`, `VIDEO`, `INTERWAN`, `MIXTO`, `PUERTO OPTICO`, `FIBRA OPTICA TV`, `FIBRA OPTICA`) deterministically before checking provider display conventions.
     - **Stage 2 (Summary-Anchored Display Resolution & Cross-Workbook Fallback):**
       - Build a canonical-to-display dictionary from the comparison's own parsed `prefactura_curr_services` + `prefactura_prev_services` (so display keys in `results` stay `100%` backward-compatible with prefactura summary strings like `"07 UNIDADES DE RACK"`!).
       - Fallback linkage: if a `BACKUP_JD` description `(descripcion_servicio)` does not resolve by alias table, link ONLY via deterministic structural/capacity token extraction (`UR`, service family) and explicit `(provider, marquilla, canonical_infrastructure)` detail-to-summary linkage; **never use monetary equality (`total_55`) as the sole identity-matching criterion**, and record raw mapping provenance in `trace`.
   - Fix greedy `"RACK"` fallback in `CW` (`L69`) and `UFINET` (`L99`) so capacity digits are respected explicitly (`7` ≠ `21` ≠ `42`).
2. **`backend/src/domain/services/calculation_engine.py` (`calculate_conciliation_for_provider`, `L188-1113`):**
   - **Summary & Detail Indexing (`L210-260`):** Resolve all summary, detail, and BackUp JD keys through the unified resolver anchored to prefactura summary display keys.
   - **Step 3 Day-1 New Unit Recognition (`L288-391`):** For `(marquilla, infra)` classified as `"MES_COMPLETO"` by `classify_novedades(r)`: check if `(marquilla, infra)` is **absent** from `prev_details_map`, **present** in `curr_details_map` (`val_curr > 0`), and `init_fact` falls on day `1` of `month_current` (with `init_fact >= init_serv` or `init_serv` also in `CURR`). Delegate to a pure `reconciliation_knowledge` evaluator (`evaluate_new_service_recognition(...)`) to register a `30`-day `ACTIVACION` in `nov_curr_by_infra[infra]` without weakening `KB-R-003` (Step 4 remains strictly `PREV`-evidence-gated).
   - **Step 6 Missing-Evidence / Unmapped / Duplicate Guards (`L599-1111`):**
     - Prevent unmapped zero-tariff keys (`c == 0.0 and v_prev == 0.0 and v_curr == 0.0`) from being emitted as silent `PASS` buckets when they have active movements or unresolved mismatches; record unresolved active descriptions in `human_review_flags_by_infra` and/or `_trace` diagnostics.
     - When `diferencia != 0` (`> $1.00`) or `qty_diff > 0` and `total_eval_infra == 0`, attach a structured `HumanReviewFlag` explaining that prefactura variation has no matching BackUp JD evidence (preserving `FAIL`).
     - Detect conflicting duplicate BackUp JD rows on `(marquilla, infra)` and flag `HumanReviewFlag` (allowing legitimate dual `ACTIVACION`+`CANCELACION` under `R-003`).
3. **`backend/src/domain/services/reconciliation_knowledge.py`:** Extend read-only immutable registry cleanly (when authorized) with new pure evaluator(s) while preserving `KB-R-001`..`KB-R-008` untouched.
4. **`backend/src/application/use_cases/comparisons/calculate_comparison.py` (`_build_trace_report`, `L48-65` & `L229-241`):** Route `_build_trace_report` through the same canonical infrastructure resolver so `_trace` counts align 1:1 with `CalculationEngine` output.
5. **`backend/src/domain/services/calculation_snapshot.py`:** Bump `SYSTEM_ENGINE_VERSION` (`1.1.0` → `1.2.0`) and `KNOWLEDGE_REGISTRY_VERSION` (`1.0.0` → `1.1.0`) upon authorized implementation so new fingerprints distinguish historical snapshots deterministically.
6. **Frontend (`ComparisonServiceCard.tsx`):** No calculation logic changes needed; optionally display `knowledge_audit.requires_human_review` / `human_review_flags` badge alongside backend `PASS`/`FAIL` without altering status derivation.

---

## 9. Proposed Knowledge Registry Integration (Recommendations Only — NOT Registered/Activated)

> [!IMPORTANT]
> Per read-only boundaries, zero rules or cases have been added to `reconciliation_knowledge.py`. The identifiers below are **design recommendations only**.

- **Recommended Rule IDs (to add upon authorization under `approval_status = "APPROVED"`):**
  - `KB-R-009` — **Canonical Infrastructure Identity Resolution:** Normalizes unit-capacity tokens (`07 UNIDADES DE RACK` ≡ `7UR_*`) and anchors detail/BackUp JD rows to prefactura summary categories without hardcoded provider-specific gaps.
  - `KB-R-010` — **New Service / New Billing Unit Day-1 Commencement (`CURR`):** Recognizes `(marquilla, infra)` absent from `PREFACTURA_PREV`, present in `PREFACTURA_CURR` (`val_curr_55 > 0`), with `fecha_inicio_facturacion == day 1` of `CURR` (and `>= fecha_inicio_servicio`), as a `30`-day `ACTIVACION` in `CURR`.
  - `KB-R-011` — **Unmapped / Insufficient Operational Evidence Escalation:** Escalates `HumanReviewFlag` (with `$0.00` synthetic impact and no forced `PASS`) when an infrastructure has `qty_diff != 0` or `abs(delta_real) > $1.00` with `0` evaluated BackUp JD movements, or when a billed/active BackUp JD movement maps to `$0.00` summary tariff.
  - `KB-R-012` — **Duplicate & Cross-Period Remapping Guard (`(marquilla, canonical_infra)`):** Flags conflicting duplicate BackUp JD rows sharing `(marquilla, canonical_infra)` or ambiguous cross-period remapping, while exempting legitimate independent dual movements (`R-003`) and multi-service contracts (`CW`).
- **Recommended Case Library Entries:**
  - `KB-C-009`: `UFINET 07 UNIDADES DE RACK` / `7UR_UFINET` (`01A48U06`) Split-Identity & Continuation across `0cd0ae66` (`16d`, `+$432,692.77`, residual `$0.14`) and `30e7e8be` (`14d` partial continuation, `+$378,606.18`, residual `$0.13`).
  - `KB-C-010`: Day-1 New Billing Unit absent from `PREV` classified as `"MES_COMPLETO"` without commencement evaluation.
  - `KB-C-011`: New service / `+1` unit in `CURR` lacking BackUp JD evidence (`FAIL` + `HumanReviewFlag`).
- **Audit Traceability Contracts:**
  - `knowledge_audit`: Records `KB-R-009`..`KB-R-012` applications and `human_review_flags` per infrastructure; `registry_version` increments `1.0.0` → `1.1.0`.
  - `MovementRecord.extra_info`: Carries `raw_descripcion_servicio`, `canonical_infra`, `kb_rule_id`, `kb_rule_version`, `kb_case_id`, `fecha_inicio_servicio`, `fecha_inicio_facturacion`.
  - `CalculationSnapshot` & Fingerprint: Bumping `SYSTEM_ENGINE_VERSION` (`1.2.0`) and `KNOWLEDGE_REGISTRY_VERSION` (`1.1.0`) automatically produces distinct `configuration_fingerprint` hashes while leaving all existing `v1.0.0` / `v1.1.0` snapshots and historical revalidations immutable.

---

## 10. Financial & Operational Decision Matrix

| Scenario | Recognition Criteria | Required Evidence | Expected Financial Treatment | Expected Operational Classification | Human Review Required | PASS / FAIL / Review Conditions (`R-004`: `<= $1.00 COP`) |
|---|---|---|---|---|---|---|
| **A. Existing Service** | Same `(marquilla, canonical_infra)` in `PREV` & `CURR`. | Prev/Curr Detail + Summary (`R-001`, `R-002`, Step 3/5). | `Delta Motor = i_neto + r_neto + ajuste_ipc`. | `PARTIAL_PERIOD` / `ACTIVACION` / `CANCELACION` / none (`MES_COMPLETO`). | Only on contradictory dates (`KB-R-004`). | **PASS** if `abs(motor - real) <= 1.00`; else **FAIL**. |
| **B. New Service (New Infra)** | `canonical_infra` absent in `prev_summary`, present in `curr_summary` (`qty 0 -> >=1`). | Curr Summary + Curr Detail + BackUp JD (`init_fact` in `CURR`, or Day-30 `KB-R-001`). | `+days * curr_r55` in `CURR` (`30d` if day `1`, proration if `2..29`). | `ACTIVACION` (`CURR`). | Only if `init_fact` missing/ambiguous or unmapped. | **PASS** iff valid evidence exists AND `abs(motor - real) <= 1.00`; if residual `> 1.00`, **FAIL**. |
| **C. New Billing Unit / Marquilla** | Infra exists in `prev_summary`; `(marquilla, canonical_infra)` absent in `prev_details`, present in `curr_details`. | Curr Detail + BackUp JD (`init_fact` valid in `CURR`). Never fabricate `PREV` (`KB-R-003`). | `+days * curr_r55` in `CURR` (plus independent `CANCELACION` if early end via `R-003`). | `ACTIVACION` (`CURR`) (+ `CANCELACION` if applicable). | Only if dates missing/ambiguous or unmapped. | **PASS** iff `abs(motor - real) <= 1.00`; else **FAIL**. |
| **D. Renaming / Remapping** | Same unit string variant (`07 UNIDADES DE RACK` ≡ `7UR_*`) OR same `marquilla` shifts category without multi-service coexistence. | Canonical identity equivalence OR prev vs curr detail comparison. | Variant alias: unified bucket (`r55 > 0`). True remap: signed deltas preserved; no synthetic activation. | Alias: normal movement. True single-unit remap: informational/review flag. | Alias: **No**. True unmapped/single-unit cross-infra shift: **Yes**. | Alias: standard `<= 1.00` rule. Unreconciled remap: **FAIL** + Review Flag. |
| **E. Removed Service** | Present in `PREFACTURA_PREV`, absent in `PREFACTURA_CURR`. | Prev Detail + (optional) BackUp JD cancellation date. | Negative contribution `-days * r55` in `PREV`. | `CANCELACION` (`PREV`). | Only if date conflict. | **PASS** if `abs(motor - real) <= 1.00`; else **FAIL**. |
| **F. Insufficient Evidence** | Variation `> $1.00` or `qty_diff != 0` with `0` JD rows, OR missing/contradictory dates, OR unmapped active JD row. | Absence or contradiction of required BackUp JD / prefactura link. | `$0.00` synthetic contribution for unverified record; signed calculation untouched. | `FLAG_HUMAN_REVIEW` / `NO_MOVEMENT`. | **Yes (`requires_human_review = True`)**. | **Never PASS** when variation exceeds `$1.00`; preserves **FAIL + HumanReviewFlag** (or Review Flag if `$0` unmapped anomaly). |
| **G. Possible Duplicate** | Multiple BackUp JD rows on same `(marquilla, canonical_infra)` not representing `ACTIVACION`+`CANCELACION`. | Duplicate/conflicting rows sharing `(marquilla, canonical_infra)`. | Exclude double counting; freeze suspect extra row (`$0` synthetic impact). | `DUPLICATE_SUSPECT` / `FLAG_HUMAN_REVIEW`. | **Yes (`requires_human_review = True`)**. | Evaluated strictly under `abs(motor - real) <= 1.00`; flags duplicate for analyst verification. |

---

## 11. Regression & Non-Regression Test Plan

All future implementation tests must execute without mutating historical PostgreSQL records (using synthetic unit/integration fixtures plus read-only/rolled-back DB replays):

1. **New service with valid activation evidence:** Synthetic + non-mutating replay of `UFINET 0cd0ae66` (`07 UNIDADES DE RACK` / `7UR_UFINET` / `01A48U06`, `16d`, residual `$0.14` → `PASS`) and Day-1 full-month new service (`30d` in `CURR` → `PASS`).
2. **New service without BackUp JD evidence:** `qty_prev=0, qty_curr=1`, `delta_real=$432,692.63`, empty JD → stays `FAIL` with `requires_human_review = True`.
3. **New service with different `fecha_inicio_servicio` vs `fecha_inicio_facturacion`:** `init_serv = 2026-08-30`, `init_fact = 2026-09-01` → attributed to `CURR` (Sep), `$0.00` in `PREV`.
4. **New marquilla within existing infrastructure:** `qty 5 -> 6` in existing category; new marquilla liquidated without touching the `5` unchanged units or triggering `PREV` reconstruction (`KB-R-003`).
5. **New infrastructure absent from previous prefactura:** Both Day-1 (`30d`) and mid-month (`14..30 -> 16d`) new infrastructures.
6. **Existing service with unchanged quantity:** `qty_prev == qty_curr`, `MES_COMPLETO` → `0` movements, `$0.00`, `PASS`.
7. **Existing service with quantity increase or decrease:** Standard activation / cancellation + UFINET `30e7e8be` (`14d` `KB-R-002` continuation on `07 UNIDADES DE RACK`, residual `$0.13` → `PASS`).
8. **Removed service:** Unit in `PREV` absent in `CURR` → negative `PREV` cancellation.
9. **Service renaming / mapping variation vs multi-service marquilla:** `"07 UNIDADES DE RACK"` ≡ `"7UR_UFINET"` resolves identically; `CW` shared marquilla in `DATOS` + `MIXTO` is NOT flagged as duplicate/remap; true unmapped active service is flagged.
10. **Duplicate billing-unit evidence:** Two `ACTIVACION` rows for same `(marquilla, infra)` → no double count, `HumanReviewFlag` emitted.
11. **Day-30 activation & Feb 28/29 calendar behavior:** Leap (`2024-02-29`) and non-leap (`2026-02-28`) Day-30 normalizations preserved via `R-001` & `KB-R-001`.
12. **Partial-period billing:** Continuation `6d -> 16d` and `2d -> 30d` (`KB-R-002` / `KB-C-004` / `KB-C-005`) intact.
13. **Same-sign / opposite-sign financial deltas:** Verify `abs(delta_motor - diferencia_real)` rejects fake absolute matches when signs oppose.
14. **Monetary residual boundary:** Exact `$1.00 COP` → `PASS`; `$1.01 COP` → `FAIL` (`R-004`).
15. **Missing or contradictory dates:** `init_fact < init_serv` or missing `init_fact` with `$0` prev → `$0.00` impact + `requires_human_review = True` (`KB-R-004`).
16. **Protected Historical Corpus Non-Regression:**
    - `CW / MIXTO / 21A04C38` (`2ee409d2-6f3b-489c-8d9c-a492c3cf9592`): stays `PASS`, `CURR`, `KB-R-001`, residual `$0.01`.
    - `CLARO_FIJO / FIBRA OPTICA` (`d710088d-b694-45ca-997e-f04a257662bb`): protection intact, `CLARO MOVIL` excluded, `01FS37S01` (`PARTIAL_PERIOD` `PREV`).
    - All `6` C&W Day-30 / Feb-28 comparisons (`17` records).
    - Existing services across `CW`, `CLARO_FIJO`, `MOVISTAR_FIJO`, and `UFINET` (`34` active historical comparisons re-evaluated read-only in mandatory Regression Report).

---

## 12. Protected Functionality & Explicit Exclusions

- **Immutable Rules:** `R-001` (30-day calendar), `R-002` (IPC adjustment), `R-003` (dual movement independence), `R-004` (`$1.00 COP` fixed monetary tolerance) **must NOT change**.
- **Existing Approved Rules Preserved:** `KB-R-001` through `KB-R-008` and `commercial_calendar.py` **must NOT change**.
- **No Shortcuts / No Forced `PASS`:** Zero hardcoded `if marquilla == "01A48U06"`, `if comparison_id == "0cd0ae66..."`, or `if provider == UFINET and "7UR"`: solutions must generalize cleanly across UR sizes and providers.
- **No History Rewrite & No Frontend Concealment:** Existing DB `comparisons.results`, `_snapshot`s, and `comparison_revalidations` `#1`/`#2` stay untouched; frontend renders backend verdicts faithfully.

---

## 13. Implementation Risks

1. **Display-Key Compatibility Risk:** Normalizing `"07 UNIDADES DE RACK"` strictly to `"7 UNIDADES DE RACK"` as a dict output key would break string parity against stored DB results (`0cd0ae66` & `30e7e8be` use `"07 UNIDADES DE RACK"`). *Mitigation:* Always keep the prefactura summary key (`"07 UNIDADES DE RACK"`) as the external display key and use canonical keys only internally for matching.
2. **`CLARO FIJO_TV METROS` Legacy False-Positive Risk:** `10` stored `CLARO_FIJO` comparisons have `"CLARO FIJO_TV METROS"` in BackUp JD without a prefactura summary line (`total_55 = 0.0`). *Mitigation:* Do not alter existing `CLARO_FIJO` `PASS` verdicts where `diferencia == 0` and rows are `MES_COMPLETO` non-novedad items; trigger phantom-bucket flags strictly when an unmapped BackUp JD category carries active novedades (`ACTIVACION`/`CANCELACION`) or non-zero billed value.
3. **False Duplicate Alerts on Shared Marquillas:** `54` valid `CW` cases share a `marquilla` across two services (`DATOS` + `MIXTO`). *Mitigation:* Scope uniqueness and duplicate checks to `(marquilla, canonical_infra)` + non-complementary movements.
4. **Over-broad Day-1 Activation Risk (`KB-R-003`):** Checking Day-1 `CURR` `MES_COMPLETO` rows must strictly require `(marquilla, canonical_infra) not in prev_details_map` AND `curr_val > 0` AND `init_fact` inside `month_current`, so continuing contracts whose `fecha_inicio_facturacion` shows the monthly billing cycle start (like UFINET row `2001`: `42UR_UFINET`, `fecha_inicio_servicio = 2020-01-30`, `fecha_inicio_facturacion = 2026-09-01`) are **never** misclassified as new Day-1 activations (`02A21U42` IS in `prev_details_map`!).

---

## 14. Recommended Implementation Sequence

1. **Implement `resolve_canonical_infrastructure` & Summary-Anchored Resolver** in domain layer (`calculation_engine.py` / helper module) + unit tests across all 4 providers (`7UR`, `07 UR`, `21UR`, `42UR`, etc.).
2. **Implement Day-1 New Service / Unit Recognition & Unmapped/Insufficient Evidence Guards** in `reconciliation_knowledge.py` (`KB-R-009`..`KB-R-012` + `KB-C-009`..`KB-C-011`) and `calculation_engine.py` Step 3 & Step 6.
3. **Align `_build_trace_report`** in `calculate_comparison.py` to use the canonical resolver so trace counts match engine output.
4. **Bump Version & Update Regression Suite:** Bump `SYSTEM_ENGINE_VERSION` (`1.2.0`) & `KNOWLEDGE_REGISTRY_VERSION` (`1.1.0`) in `calculation_snapshot.py`; execute full 17-scenario unit & integration test suite + existing regression suites.
5. **Mandatory Comparative Regression Report Across All `34` Active Stored DB Comparisons (Non-Mutating):** Verify exact before/after diffs across every comparison (confirming `0cd0ae66` & `30e7e8be` transition cleanly `FAIL -> PASS` via `$0.14` and `$0.13` residuals while `2ee409d2`, `d710088d`, and all `32` other comparisons remain invariant) before any authorized commit or append-only revalidation.

---

## 15. Final Product Owner Decisions Required

Before authorizing implementation, please confirm:

1. **Phantom Zero-Tariff Bucket Handling (`7UR_UFINET`, `CLARO FIJO_TV METROS`):**
   - Should residual BackUp JD categories that truly have **no** matching summary infrastructure and `$0.00` summary tariff be omitted from top-level billing categories and surfaced only in `_trace` / `human_review_flags` (recommended, avoiding confusing `0 Marquillas / PASS` cards like `7UR_UFINET` in the UI), rather than rendered as `$0.00 PASS` cards?
2. **Insufficient Operational Evidence Status (`Scenario F`):**
   - When `cantidad_curr > cantidad_prev` (or `abs(delta_real) > $1.00`) and `total_evaluated == 0`, confirm keeping financial status **`FAIL`** while attaching `requires_human_review = True` / `HumanReviewFlag` (so missing evidence never produces `PASS`).
3. **Rule Activation Scope:**
   - Authorize registering & activating `KB-R-009` through `KB-R-012` and `KB-C-009` through `KB-C-011`, bumping `KNOWLEDGE_REGISTRY_VERSION` to `1.1.0` and `SYSTEM_ENGINE_VERSION` to `1.2.0`?
4. **Scope Regarding Existing Closure Reports & Local Commit `b3d0b48`:**
   - Should the next implementation phase proceed on top of local commit `b3d0b48` (`main`), and after verification execute append-only revalidations for `0cd0ae66` and `30e7e8be` (without mutating `comparisons`)?

---

## 16. Addendum — Duplicate Display Identity & Commercial Billing Unit Consolidation (Design Refinement & Acceptance Criteria)

### 16.1 Visually Verified Split-Card Evidence (`0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`)

The Product Owner visually verified in the frontend UI that the comparison `0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9` (`UFINET`, Agosto → Septiembre 2026) renders **two separate category cards** representing the same single commercial billing unit:
- Card 1: `07 UNIDADES DE RACK` (`1` Marquilla `(+1)`, `contraprestacion = $1,475,089.00`, `Delta Real = $432,692.63`, `Delta Motor = $0.00`, `Evaluados en JD: 0`, **`FAIL`**)
- Card 2: `7UR_UFINET` (`0` Marquillas `(0)`, `contraprestacion = $0.00`, `Delta Real = $0.00`, `Delta Motor = $0.00`, `1` BackUp JD movement `01A48U06` at `$0.00`, **`PASS`**)

Both cards correspond to one commercial unit: `marquilla = 01A48U06`, holder `INMACULADA GUADALUPE Y AMIGOS EN CIA`, provider `UFINET`, September 2026 billing evidence (`$432,692.63`), and BackUp JD `ACTIVACION` (`16` billed days, `2026-09-14 → 2026-09-30`).

### 16.2 Mandatory Expected Consolidated Behavior

1. **Single Internal Canonical Identity + Exact Summary Display Key:** Both `07 UNIDADES DE RACK` and `7UR_UFINET` must resolve to one internal canonical identity (`7 UNIDADES DE RACK`) mapped deterministically to the exact prefactura summary display key: **`07 UNIDADES DE RACK`**.
2. **Source Provenance Preservation:** The BackUp JD / Detail description `7UR_UFINET` must remain preserved inside `MovementRecord.extra_info` and calculation `trace` provenance.
3. **Single Consolidated Billing Category Output:** Exactly **one** commercial billing category must be generated for this unit (`6` total billing categories in `0cd0ae66` instead of `7`):
   - `1` marquilla: `01A48U06`
   - `1` activation movement (`16` billed days)
   - Summary-derived tariff (`contraprestacion = $1,475,089.00`, `r55 = $27,043.30`)
   - `Delta Motor = $432,692.77` (`16 * (1,475,089.00 / 30 * 0.55)`)
   - `Delta Real = $432,692.63`
   - Residual `= $0.14 COP`
   - Financial status: **`PASS`** under unchanged `R-004` (`$1.00 COP`)
4. **No Phantom `PASS` Card:** The independent zero-tariff `7UR_UFINET` `PASS` card must **not** be generated.

### 16.3 Mandatory Anti-Duplication Requirements

1. **No Double Counting Across Source Aliases:** A single `(marquilla, canonical_infrastructure)` billing identity must never be counted twice solely because raw strings differ (`07 UNIDADES DE RACK` vs `7UR_UFINET`).
2. **Strict Capacity Isolation:** Canonical resolution must strictly preserve numeric capacity boundaries: rack sizes `7`, `21`, and `42` are distinct categories and must never merge (including fixing existing greedy `"RACK"` substring fallbacks).
3. **Shared Marquilla Support Across Distinct Infrastructures:** Uniqueness must **never** be enforced on `marquilla` alone; a single `marquilla` legitimately appearing in multiple distinct infrastructures (e.g., `DATOS` and `MIXTO` in `CW`) remains independently supported.
4. **Forensic Provenance Preservation:** Raw `descripcion_servicio` values and canonical mapping resolution steps must remain auditable in `trace` and `MovementRecord.extra_info`.
5. **No Monetary Equality Matching:** Monetary equality (`total_55` match) must **never** be used as the sole identity-matching criterion between rows or categories.
6. **Backend-Only Consolidation:** No frontend card filtering or status suppression is permitted; the backend motor must produce the exact consolidated categories and financial values directly.

### 16.4 Mandatory Regression Assertions (Required Test Gates)

Implementation tests must explicitly verify every assertion below before acceptance:
- `07 UNIDADES DE RACK` and `7UR_UFINET` resolve to one canonical identity and one summary-anchored display key (`07 UNIDADES DE RACK`).
- The corresponding `01A48U06` activation (`16` days) is evaluated and counted **exactly once**.
- The movement receives the non-zero summary tariff (`$1,475,089.00`, `r55 ≈ $27,043.30`, `Delta Motor = $432,692.77`).
- Exactly one user-facing billing category is generated for the unit (`6` total categories in `0cd0ae66`, `0` phantom `7UR_UFINET` card).
- No phantom zero-tariff `PASS` category remains in `0cd0ae66`.
- `21UR_*` and `42UR_*` remain strictly distinct from `7UR_*` / `07 UNIDADES DE RACK`.
- Legitimate shared marquillas across different infrastructures (`CW` multi-service marquillas) remain supported without false duplicate flags.
- Existing correct services across `CW`, `CLARO_FIJO`, `MOVISTAR_FIJO`, and `UFINET`, plus all historical database records, remain unmutated.

### 16.5 Before / After Acceptance Blueprint & Stop Gate (`0cd0ae66-2d73-4eef-ae8e-fcf9434ad7d9`)

| Dimension | Current (Observed) | Expected Post-Implementation |
|---|---|---|
| Total rendered categories | `7` (`07 UNIDADES DE RACK` + phantom `7UR_UFINET` + 5 others) | `6` (`07 UNIDADES DE RACK` + 5 others) |
| `07 UNIDADES DE RACK` BackUp JD movements | `0` evaluated / `0` contributing | `1` evaluated / `1` contributing (`01A48U06`, `16d`) |
| `7UR_UFINET` zero-tariff `PASS` category | Present (`1` card, `c = $0.00`, `1` movement) | **Absent (`0` cards)** |
| `07 UNIDADES DE RACK` `Delta Motor` | `$0.00` | `$432,692.77` |
| `07 UNIDADES DE RACK` `Delta Real` | `$432,692.63` | `$432,692.63` |
| `07 UNIDADES DE RACK` Residual (`R-004`) | `$432,692.63` (`FAIL`) | `$0.14 COP` (**`PASS`**) |

**Acceptance Gate:** Strictly **no** code edits, commits, pushes, historical revalidations, or database mutations may execute under this addendum until explicit Product Owner authorization is received. This verified scenario (including before/after category counts, movement counts, financial values, and regression evidence) must appear in the post-implementation acceptance report.
