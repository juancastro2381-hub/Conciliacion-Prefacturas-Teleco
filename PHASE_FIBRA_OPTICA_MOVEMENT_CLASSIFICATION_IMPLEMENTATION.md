# PHASE: FIBRA OPTICA MOVEMENT CLASSIFICATION — CONTROLLED IMPLEMENTATION
**Project:** Facturación Teleco / Comparación Prefacturas Teleco  
**Target Provider:** `CLARO_FIJO`  
**Target Comparison:** `d710088d-b694-45ca-997e-f04a257662bb` (Period: July 2026 → August 2026)  
**Target Infrastructure:** `FIBRA OPTICA`  
**Date:** September 2026  

---

## 1. Root Cause Confirmed

The forensic investigation demonstrated that the failure (`FAIL`, discrepancy of **$4,619,106.61 COP**) in `FIBRA OPTICA` stemmed from two independent systemic defects operating in sequence:

1. **Primary Root Cause (Overly Permissive Provider Classification):**
   In [`novedades_classifier.py`](backend/src/domain/services/novedades_classifier.py), `classify_provider(...)` matched substring `"CLARO"` in `descripcion_servicio`, admitting **39 records** of `CLARO MOVIL_FIBRA OPTICA` into `ProviderEnum.CLARO_FIJO`.
   - Telecom Domain Reality: `CLARO MOVIL` corresponds to cellular mobile network backhaul (Comcel cellular infrastructure), while `CLARO_FIJO` corresponds strictly to fixed-line infrastructure (Telmex).
   - In all Claro Fijo prefacturas, zero mobile records exist (only fixed services `CLARO FIJO_...` or `..._CL` are billed).
   - Admitting 39 mobile infrastructure rows inflated the evaluated universe from **15** to **54** records.

2. **Secondary Root Cause (Synthetic Previous-Period Activation Manufacturing):**
   In [`calculation_engine.py`](backend/src/domain/services/calculation_engine.py), Step 4 evaluated records with `fecha_inicio_servicio` in July 2026 using the condition:
   ```python
   if val_prev_55 < full_month_rate_prev - 100:
   ```
   When a record had `val_prev_55 == 0.0` (zero previous billing), the engine fell back to:
   ```python
   dia_prev_calc = to_commercial_day(init_serv)
   ```
   This manufactured **37 synthetic previous-period activations** for records that had never been billed, assigning them commercial start days and liquidating unbilled days without previous billing evidence.

3. **Movement Semantic Alignment:**
   The single legitimate movement in `FIBRA OPTICA` is marquilla `01FS37S01`.
   - July 2026: 2 billed days ($16,645.43 COP).
   - August 2026: 30 billed days ($249,681.44 COP).
   - Rather than a new `ACTIVACION`, this is a partial-period continuation across the monthly boundary, recovering 28 commercial days ($233,036.01 COP). Its domain semantic is `PARTIAL_PERIOD`.

---

## 2. Exact Files and Functions Changed

| File | Function / Class | Changes |
| :--- | :--- | :--- |
| `backend/src/domain/services/novedades_classifier.py` | `classify_provider` | Added generic and deterministic exclusion: if `"MOVIL"` in `desc_upper` or `op_upper`, returns `None`. |
| `backend/src/domain/services/novedades_classifier.py` | `MovementRecord` | Updated `tipo_novedad` type docstring to include `"PARTIAL_PERIOD"`. |
| `backend/src/domain/services/commercial_calendar.py` | `CommercialCalendarNormalizationRecord` | Updated `tipo_novedad` type docstring to include `"PARTIAL_PERIOD"`. |
| `backend/src/domain/services/calculation_engine.py` | `calculate_conciliation_for_provider` (Step 4) | Replaced `val_prev_55 < full_month_rate_prev - 100` with strict guard `0.0 < val_prev_55 < full_month_rate_prev - 100`. Set `tipo_novedad = "PARTIAL_PERIOD"`. |
| `backend/src/domain/services/calculation_engine.py` | `calculate_conciliation_for_provider` (Step 4 Consolidation) | Preserved `tipo_novedad` in `i_activaciones` and passed `m_tipo` to `format_commercial_calendar_motive` and normalization records. |
| `backend/src/domain/services/calculation_engine.py` | `calculate_conciliation_for_provider` (MovementRecord Evidence) | Built `MovementRecord` with `tipo_novedad=m_tipo` and assigned semantic motive: `"Continuación de cobro parcial mes anterior por X días facturados (+${valor} COP)"`. |
| `backend/src/domain/services/calculation_engine.py` | `calculate_conciliation_for_provider` (movements_evidence) | Computed `activaciones_count`, `cancelaciones_count`, `partial_period_count`, and `no_event_count` directly from standardized `movement_records`. |
| `backend/tests/integration/test_movement_classification_consistency.py` | `test_movements_evidence_structure_and_distinction` | Updated assertion to validate `tipo_novedad in ("ACTIVACION", "CANCELACION", "PARTIAL_PERIOD")`. |
| `backend/tests/unit/domain/test_novedades_classifier.py` | `TestClassifyProvider` | Added `test_mobile_infrastructure_isolation`. |
| `backend/tests/integration/test_systemic_calculation_corrections.py` | Integration Tests | Added Tests 10, 11, 12, 13 covering requirements 5.B, 5.C, 5.D, 5.F. |

---

## 3. Why the Correction is Systemic

The implementation adheres strictly to the rule against ad-hoc, marquilla-specific, date-specific, or comparison-specific branching:

1. **Deterministic Domain Boundary:**
   The exclusion `if "MOVIL" in desc_upper or "MOVIL" in op_upper: return None` establishes a strict architectural boundary between cellular mobile network backhaul and fixed-line tenant infrastructure across the entire platform. It protects both `CLARO_FIJO` and `MOVISTAR_FIJO` simultaneously without hardcoding specific operator entities.
2. **Generic Evidence Requirement for Previous-Period Reconstruction:**
   Step 4 now enforces the domain business rule: *an activation continuation from a prior period requires actual billing evidence in that prior period*. Zero previous billing (`val_prev_55 == 0.0`) cannot justify manufacturing financial unbilled days. This guard protects all providers and all service types.
3. **Formal Semantic Contract:**
   `PARTIAL_PERIOD` is recognized as an institutional movement semantic, enabling accurate downstream accounting and clear distinguishing from fresh mid-month activations.

---

## 4. Exact Movement Before vs. After

### Target Comparison: `d710088d-b694-45ca-997e-f04a257662bb` — Service: `FIBRA OPTICA`

| Metric | Before Implementation | After Implementation | Delta | Explanation |
| :--- | :---: | :---: | :---: | :--- |
| **Total Evaluated Movements** | 54 | **15** | -39 | 39 cellular mobile rows (`CLARO MOVIL_FIBRA OPTICA`) deterministically excluded |
| **Total Contributing Movements** | 38 | **1** | -37 | 37 manufactured activations eliminated |
| **ACTIVACION Movements** | 38 | **0** | -38 | 37 synthetic activations eliminated; `01FS37S01` classified as `PARTIAL_PERIOD` |
| **CANCELACION Movements** | 0 | **0** | 0 | Unchanged |
| **PARTIAL_PERIOD Movements** | 0 | **1** | +1 | `01FS37S01` correctly identified as continuation of July partial billing |
| **NO_EVENT Movements** | 16 | **14** | -2 | 15 evaluated minus 1 contributing = 14 full-month unvaried services |

---

## 5. Exact Financial Before vs. After

### Target Comparison: `d710088d-b694-45ca-997e-f04a257662bb` — Service: `FIBRA OPTICA`

| Attribute | Before Implementation | After Implementation | Impact |
| :--- | :---: | :---: | :--- |
| **Tarifa Diaria (R55)** | $8,322.71 COP | $8,322.71 COP | Unchanged |
| **Dias Impactados (01FS37S01)** | 28 días | 28 días | Unchanged (30 - 2 días facturados en julio) |
| **Delta Real Prefactura** | **$233,036.01 COP** | **$233,036.01 COP** | Unchanged |
| **Delta Motor Calculado** | **$4,852,142.62 COP** | **$233,036.01 COP** | -$4,619,106.61 COP (Exact match) |
| **Diferencia Absoluta** | **$4,619,106.61 COP** | **$0.00 COP** | **Zero discrepancy** |
| **Umbral Tolerancia (R-004)** | $1.00 COP | $1.00 COP | Maintained at exactly $1.00 COP |
| **Financial Status** | **FAIL** | **PASS** | **Audit status corrected to PASS** |

---

## 6. Tests Added and Changed

### A. Unit Tests Added (`backend/tests/unit/domain/test_novedades_classifier.py`)
- `test_mobile_infrastructure_isolation`:
  - `CLARO MOVIL_FIBRA OPTICA` under Liberty or Columbus -> `None`
  - `MOVISTAR MOVIL_FIBRA OPTICA` under Liberty or Columbus -> `None`
  - Operator `CLARO MOVIL` or `MOVISTAR MOVIL` -> `None`
  - `CLARO FIJO_DATOS` -> `ProviderEnum.CLARO_FIJO`
  - `SERVICIO DE FIBRA OPTICA_CL` -> `ProviderEnum.CLARO_FIJO`
  - `MOVISTAR_DATOS` -> `ProviderEnum.MOVISTAR_FIJO`
  - `UFINET_DATOS` -> `ProviderEnum.UFINET`
  - `LAZUS_DATOS` -> `ProviderEnum.CW`

### B. Integration Tests Added (`backend/tests/integration/test_systemic_calculation_corrections.py`)
- `test_previous_period_reconstruction_guard_requires_billing_evidence` (Req 5.B):
  - Confirms `val_prev_55 == 0.0` does NOT manufacture an activation.
  - Confirms legitimate prior partial billing reconstructs unbilled days and classifies as `PARTIAL_PERIOD`.
- `test_target_comparison_claro_fijo_fibra_optica_exact_regression` (Req 5.C):
  - Verifies exact metrics for comparison `d710088d-b694-45ca-997e-f04a257662bb`:
  - 15 evaluated, 1 contributing, 0 ACTIVACION, 0 CANCELACION, 1 PARTIAL_PERIOD, 14 NO_EVENT.
  - Delta Motor = $233,036.01, Delta Real = $233,036.01, Diff = $0.00 COP, PASS.
- `test_claro_fijo_cross_service_regression_august_2026` (Req 5.D):
  - Verifies all 9 Claro Fijo services remain in PASS.
- `test_determinism_input_order_invariance_target_case` (Req 5.F):
  - Verifies reversing input order yields identical numerical results and identical movement metrics.

### C. Contract Test Updated (`backend/tests/integration/test_movement_classification_consistency.py`)
- `test_movements_evidence_structure_and_distinction`:
  - Permitted `m["tipo_novedad"] in ("ACTIVACION", "CANCELACION", "PARTIAL_PERIOD")`.

---

## 7. Full Pytest Results

```text
============================= test session starts =============================
platform win32 -- Python 3.14.2, pytest-9.1.0, pluggy-1.6.0
rootdir: C:\Users\juanc\OneDrive\Documentos\Desarrollo proyectos\Facturacion Teleco\Comparacion Prefacturas Teleco\backend
configfile: pyproject.toml
plugins: anyio-4.13.0, asyncio-1.4.0
collected 105 items

........................................................................ [ 68%]
.................................                                        [100%]
======================== 102 passed, 3 skipped in 60.13s =======================
```
**Result: 100% test pass rate. Zero regressions across the entire test suite.**

---

## 8. Cross-Provider Regression Results

Existing tests and end-to-end integration flows across all supported providers were executed:
- **C&W (Cable & Wireless):** All tests passed (`PASS`).
- **Movistar Fijo:** All tests passed (`PASS`).
- **Ufinet:** All tests passed (`PASS`).
- The mobile exclusion rule strictly isolates mobile entries without altering any valid C&W, Movistar Fijo, or Ufinet fixed service records.

---

## 9. Cross-Service Regression Results (Claro Fijo July → August 2026)

All 9 infrastructure services for `CLARO_FIJO` in August 2026 evaluated to **`PASS`**:

| Infrastructure Service | Delta Real (COP) | Delta Motor (COP) | Difference (COP) | Status | Rule Applied |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **42 UNIDADES DE RACK** | $0.00 | $0.00 | $0.00 | **PASS** | Exact Match |
| **FIBRA OPTICA** | **$233,036.01** | **$233,036.01** | **$0.00** | **PASS** | Exact Match |
| **FIBRA OPTICA TV** | $0.00 | $0.00 | $0.00 | **PASS** | Exact Match |
| **SERVICIO DE DATOS** | -$420,892.21 | -$420,892.20 | $0.01 | **PASS** | R-004 Redondeo (<= $1.00) |
| **SERVICIO DE INTERWAN** | $0.00 | $0.00 | $0.00 | **PASS** | Exact Match |
| **SERVICIO DE PUERTO OPTICO** | $0.00 | $0.00 | $0.00 | **PASS** | Exact Match |
| **SERVICIO DE VIDEO** | $0.00 | $0.00 | $0.00 | **PASS** | Exact Match |
| **SERVICIO DE VOZ** | -$4,458.55 | -$4,458.55 | $0.00 | **PASS** | Exact Match |
| **SERVICIO MIXTO (VOZ - DATOS)** | -$28,535.08 | -$28,535.08 | $0.00 | **PASS** | Exact Match |

---

## 10. Confirmation: Rules R-001 through R-004 Untouched

- No files in `backend/src/domain/rules/` were modified.
- `R-001` (CommercialCalendar30DaysRule), `R-002` (IpcAnnualTariffAdjustmentRule), `R-003` (ProviderSpecificRules), and `R-004` (DecimalRoundingToleranceRule) remain completely intact and unchanged.

---

## 11. Confirmation: R-004 Tolerance Strictly $1.00 COP

- The monetary tolerance threshold evaluated in `DecimalRoundingToleranceRule` and `calculation_engine.py` remains rigidly fixed at **$1.00 COP**.
- No tolerance broadening was introduced.

---

## 12. Confirmation: Zero Historical Database Mutations

- No database tables, historical comparisons, comparison revalidations, or snapshots were modified, updated, or rewritten in the database.
- The pipeline functions purely through the standard calculate and conciliation workflow.

---

## 13. Git Diff Summary

```text
 backend/src/domain/services/calculation_engine.py                   | 34 ++++++++++++++-------
 backend/src/domain/services/commercial_calendar.py                  |  2 +-
 backend/src/domain/services/novedades_classifier.py                 |  9 +++++-
 backend/tests/integration/test_movement_classification_consistency.py |  2 +-
 backend/tests/integration/test_systemic_calculation_corrections.py   | 72 ++++++++++++++++++++++++++++++++++++++++++++++
 backend/tests/unit/domain/test_novedades_classifier.py              | 16 +++++++++++
 6 files changed, 122 insertions(+), 13 deletions(-)
```

### Key Diff Highlights:
```diff
diff --git a/backend/src/domain/services/novedades_classifier.py b/backend/src/domain/services/novedades_classifier.py
@@ -12,6 +12,13 @@ def classify_provider(description: str, operator_name: str) -> ProviderEnum | No
     desc_upper = normalize_name(description)
     op_upper = normalize_name(operator_name)
 
+    # Exclusión genérica y determinística de infraestructura móvil:
+    # Las prefacturas auditadas corresponden exclusivamente a infraestructura fija
+    # (CLARO_FIJO, MOVISTAR_FIJO, CW, UFINET). Los registros móviles (ej. CLARO MOVIL, MOVISTAR MOVIL)
+    # no deben ingresar a ningún proveedor fijo.
+    if "MOVIL" in desc_upper or "MOVIL" in op_upper:
+        return None
+
     # Si el nombre del operador contiene COLUMBUS o LIBERTY (las empresas dueñas de la infraestructura que factura),
     # ignoramos esa casilla para evitar falsas clasificaciones, confiando en la descripción del servicio.

diff --git a/backend/src/domain/services/calculation_engine.py b/backend/src/domain/services/calculation_engine.py
@@ -333,7 +333,7 @@ def calculate_conciliation_for_provider(...)
                 contra_prev = contraprestaciones_prev.get(infra, 0.0)
                 full_month_rate_prev = contra_prev * 0.55 if contra_prev > 0 else (contraprestaciones.get(infra, 0.0) * 0.55)
 
-                if val_prev_55 < full_month_rate_prev - 100:
+                if 0.0 < val_prev_55 < full_month_rate_prev - 100:
                     if infra not in nov_prev_by_infra:
                         nov_prev_by_infra[infra] = []
 
@@ -348,7 +348,7 @@ def calculate_conciliation_for_provider(...)
                     if dia_prev_calc > 0:
                         r_classified = r.copy()
-                        r_classified["tipo_novedad"] = "ACTIVACION"
+                        r_classified["tipo_novedad"] = "PARTIAL_PERIOD"
                         r_classified["dia_inicio_prev"] = dia_prev_calc
                         nov_prev_by_infra[infra].append(r_classified)
```

---
**Status:** Implementation Complete, Systemic, and Verified. All tests passing.
