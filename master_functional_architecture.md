# Arquitectura Funcional Maestra del Motor de Conciliación

Este documento define la estructura lógica, las reglas de negocio y las ecuaciones matemáticas del **Motor de Conciliación** de la plataforma **Comparación Prefacturas Teleco**. Este análisis sitúa las reglas del negocio de auditoría de facturación en el centro del sistema, sirviendo como guía conceptual y técnica para asegurar la exactitud de los resultados.

---

## 1. Propósito Real del Sistema
El propósito primordial de la plataforma es **Comparar los valores de los archivos adjuntos, y validar coherencia y diferencias de los valores de los servicios entre el mes actual y mes anterior** en las facturas de telecomunicaciones mediante la confrontación automatizada y sistemática de cobros. 

El sistema valida que:
1. **No existan cobros por servicios cancelados** o dados de baja.
2. **Las activaciones parciales (prorrateos)** se cobren exactamente por el número de días facturados.
3. **Las tarifas coincidan** con los anexos tarifarios pactados contractualmente.

---

## 2. Dominio del Negocio
El dominio se centra en la auditoría financiera de servicios de telecomunicaciones activos en infraestructuras compartidas.

```mermaid
graph TD
  A["Prefactura Mes Anterior (Histórico)"] --> C["Motor de Conciliación"]
  B["Prefactura Mes Actual (Cobro)"] --> C
  D["Backup JD (Novedades y Nodos)"] --> C
  
  C --> E["Resultado Preliminar (Diferencia Neta)"]
  C --> F["Resultado Detallado (Activaciones / Cancelaciones)"]
  
  F --> G["Validación Matemática de Totales (Conciliación)"]
```

### Conceptos Clave:
- **Prefactura**: Estado de cuenta provisional enviado por el operador (Claro, Movistar, UFINET, C&W) detallando las líneas e importes cobrados.
- **Backup JD**: Consolidado mensual de novedades contractuales y técnicas del inquilino (Master Log), que actúa como la **"verdad operativa" (Oracle)** para justificar los cambios de cobro.
- **Prorrateo (Pro-rata)**: Facturación proporcional calculada cuando una línea se activa o cancela a mitad de mes.

---

## 3. Modelo Funcional del Motor de Conciliación

El motor de conciliación procesa la información de forma secuencial en cuatro fases principales:

```mermaid
sequenceDiagram
  autonumber
  participant Ingest as Módulo de Ingesta
  participant Filter as Clasificador de Proveedores
  participant RuleEngine as Motor de Reglas (Classifier)
  participant MathEngine as Motor de Cálculo Matemático
  
  Ingest->>Filter: Entrega datos crudos de Backup y Prefacturas
  Filter->>RuleEngine: Filtra registros del Backup por Proveedor (CL, Lazus, movistar, ufinet)
  RuleEngine->>RuleEngine: Evalúa fechas e identifica (Vigente / Cancelación)
  RuleEngine->>MathEngine: Envía grupos clasificados con sus días facturados
  MathEngine->>MathEngine: Aplica tasa diaria al 55% y calcula proporcionales
  MathEngine->>Ingest: Retorna el informe de validación cruzada y discrepancias
```

---

## 4. Flujo de Procesamiento y Clasificación de Novedades

### Paso 1: Filtro de Proveedor en el Backup (Columna "Descripción Servicio")
Antes de procesar reglas, los registros del Backup se asocian al proveedor correspondiente mediante expresiones regulares o filtros:
- **Claro Fijo**: Filtrar por registros que contengan `"CL"` en la columna *Descripción Servicio* o *Nombre Operador*.
- **C&W (Lazus)**: Filtrar por registros que contengan la palabra `"Lazus"`.
- **Movistar Fijo**: Filtrar por registros que contengan la palabra `"movistar"`.
- **UFINET**: Filtrar por registros que contengan la palabra `"ufinet"`.

### Paso 2: Clasificación de Servicios en el Backup
Para cada registro filtrado en el mes auditado (e.g., Abril, con 30 días):

1. **Ignorar (Mes Completo)**:
   - **Condición**: `Fecha Inicio Facturación` == `01/MM/AAAA` AND `Fecha Final Facturación` == `Último día del mes` AND `Días facturación` == `30`.
   - **Acción**: Billed completo, sin cambios operativos. Ignorar.
2. **Identificar como Activación**:
   - **Condición**: `Fecha Inicio Facturación` >= `02/MM/AAAA` AND `Fecha Final Facturación` == `Último día del mes` AND `Descripción Novedades Tecn.` == `"Vigente"`.
   - **Acción**: Registrar cantidad de días facturados (`Días facturación`) e individualizar en el reporte de Activaciones.
3. **Identificar como Cancelación**:
   - **Condición**: `Fecha Final Facturación` <= `29/MM/AAAA` AND `Descripción Novedades Tecn.` == `"Cancelación"`.
   - **Acción**: Registrar cantidad de días facturados (`Días facturación`) e individualizar en el reporte de Cancelaciones.

---

## 5. Ecuaciones del Motor de Cálculo Matemático

El motor valida que el cambio total de valor entre las dos prefacturas coincida con la suma de prorrateos de las novedades del Backup.

### Variables base:
- $C_t$: Contraprestación base mensual por categoría.
- $R_{55}$: Tarifa diaria al 55% del valor base.
$$R_{55} = \left(\frac{C_t}{30}\right) \times 0.55$$

### Fórmulas de Prorrateo por Línea:
1. **Valor Prorrateado por Activación ($V_{act}$)**:
   Sea $Q$ la cantidad y $D_{fact}$ los días de facturación:
   $$V_{act} = Q \times D_{fact} \times R_{55}$$
2. **Valor Prorrateado por Cancelación ($V_{canc}$)**:
   Sea $Q$ la cantidad y $D_{fact}$ los días de facturación:
   $$V_{canc} = Q \times D_{fact} \times R_{55}$$

### Conciliación y Validación de Totales:
Para cada tipo de infraestructura:
- **Diferencia de Prefacturas (Delta Real)**:
  $$\Delta \text{Valor Real} = \text{Total Prefactura Actual al 55\%} - \text{Total Prefactura Anterior al 55\%}$$
- **Suma de Novedades (Delta Calculado)**:
  $$\Delta \text{Valor Calculado} = \sum V_{act} - \sum V_{canc}$$
- **Criterio de Validación Exitoso**:
  El motor debe certificar que:
  $$\Delta \text{Valor Real} \equiv \Delta \text{Valor Calculado}$$
  *(Si existe diferencia residual, se marca como discrepancia no justificada).*

---

## 6. Matriz Completa de Reglas de Negocio (Requerimientos)

| ID | Regla de Negocio | Condición Lógica | Origen / Destino |
| :--- | :--- | :--- | :--- |
| **RN-01** | **Filtro Claro Fijo** | `Columna 'Descripción Servicio' contiene 'CL'` | Backup -> Claro Fijo |
| **RN-02** | **Filtro C&W (Lazus)** | `Columna 'Descripción Servicio' contiene 'Lazus'` | Backup -> C&W |
| **RN-03** | **Filtro Movistar Fijo** | `Columna 'Descripción Servicio' contiene 'movistar'` | Backup -> Movistar |
| **RN-04** | **Filtro UFINET** | `Columna 'Descripción Servicio' contiene 'ufinet'` | Backup -> UFINET |
| **RN-05** | **Identificación Activación** | `FechaInicio >= 02 AND FechaFin == UltimoDía AND Novedad == 'Vigente'` | Backup -> Reporte Activaciones |
| **RN-06** | **Identificación Cancelación** | `FechaFin <= 29 AND Novedad == 'Cancelación'` | Backup -> Reporte Cancelaciones |
| **RN-07** | **Exclusión Mes Completo** | `FechaInicio == 01 AND FechaFin == 30 AND Dias == 30` | Excluir de prorrateos |
| **RN-08** | **Cruce al 55%** | `Monto * 0.55` | Prefacturas |
| **RN-09** | **Validación Cruzada** | `Diferencia Prefacturas == (Suma Act. - Suma Canc.)` | Alerta si no coincide |

---

## 7. Módulos Funcionales del Motor y Responsabilidades

1. **Parser & Ingestor de Archivos Excel**:
   - Responsable de leer y validar que los archivos tengan las columnas necesarias. Soporta formatos de fecha en números seriales de Excel.
2. **Filtro de Proveedores (Seguidor de Patrones)**:
   - Aplica filtros de texto y expresiones regulares para de-estructurar el Backup gigante (e.g. 4,360 filas) por operador.
3. **Clasificador de Novedades**:
   - Evalúa las combinaciones de fechas y novedades de cada registro para clasificar en Activaciones, Cancelaciones o Excluidos.
4. **Calculadora de Prorrateos y Trazador de Fórmulas**:
   - Obtiene la contraprestación de la infraestructura y calcula el prorrateo al 55% según los días de facturación.
5. **Generador de Reportes de Validación**:
   - Compara los deltas de las prefacturas y el backup, generando alertas si no coinciden matemáticamente.

---

## 8. Criterios Oficiales de Aceptación Funcional

1. **Exactitud con el Oracle (Excel de Resultados)**:
   - Al cargar el Backup de Abril de 2026 y las Prefacturas de Marzo y Abril de 2026 de Claro Fijo, el sistema debe dar exactamente **8 Activaciones** y **0 Cancelaciones** para Claro Fijo, acumulando una diferencia de valor exacta que coincida al centavo con el Excel de referencias.
2. **Tolerancia Cero a Desviaciones**:
   - Cualquier discrepancia de redondeo mayor a $0.01 entre el Delta Real y el Delta Calculado debe alertarse de forma visual y registrarse en el reporte de diferencias no justificadas.
3. **Persistencia del Histórico**:
   - Las prefacturas de los meses anteriores deben quedar bloqueadas contra modificaciones para evitar alteraciones retroactivas del cálculo.

---

## 9. Roadmap de Implementación Reorganizado (Prioridad Motor)

Este roadmap desplaza todo desarrollo visual e integraciones avanzadas hacia fases posteriores, priorizando la exactitud lógica y matemática del motor de conciliación en las primeras etapas:

### Fase 3.1: Núcleo del Motor de Conciliación Matemático (Backend Puro)
- **Tarea 1.1**: Desarrollar el parser e importador de Excel para prefacturas y backup con normalizador de fechas seriales.
- **Tarea 1.2**: Implementar el clasificador lógico de novedades del backup (Activaciones vs Cancelaciones vs Mes Completo).
- **Tarea 1.3**: Programar la calculadora de prorrateo y validación de deltas utilizando la fórmula de contraprestación diaria al 55%.
- **Tarea 1.4**: Escribir pruebas automatizadas utilizando exactamente los archivos de referencia de Claro Fijo para validar que el resultado arroja 8 Activaciones y 0 Cancelaciones.

### Fase 3.2: Modelo de Inventario e Inmutabilidad (Snapshots)
- **Tarea 2.1**: Implementar el catálogo de contraprestaciones e infraestructura maestro (SSOT).
- **Tarea 2.2**: Desarrollar la lógica de congelado (InventorySnapshot) para comparaciones.

### Fase 3.3: Panel de Operaciones Visuales y UI de Resultados
- **Tarea 3.1**: Diseñar las tablas y cards del Dashboard con el resumen de la comparación preliminar (Paso 1).
- **Tarea 3.2**: Crear la vista de resultados detallada (Paso 2) listando las activaciones y cancelaciones individualizadas con sus días y sumas totales.
- **Tarea 3.3**: Integrar el flujo en la UI Next.js conectando con las APIs del backend.
