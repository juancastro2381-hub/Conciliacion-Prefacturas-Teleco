# Plan de Pruebas — FASE 1 v2
## Comparación Prefacturas Teleco

**Versión:** 1.0  
**Fecha:** 2026-06-15  
**Equipo:** QA Engineer

---

## 1. Alcance

Esta Fase 1 cubre únicamente infraestructura base:
- Endpoints CRUD básicos (5 endpoints)
- Validación de enums estrictos
- Soft delete correcto
- Migración de base de datos
- Health check
- Seed de catálogo

**Fuera de alcance:** Excel, procesamiento, comparaciones, resultados.

---

## 2. Entornos

| Entorno | URL Frontend | URL Backend | BD |
|---|---|---|---|
| Local Dev | localhost:3000 | localhost:8000 | localhost:5432 |
| Docker Compose | localhost:3000 | localhost:8000 | postgres:5432 (interno) |

---

## 3. Casos de Prueba — Backend

### TC-001: Health Check
**Ruta:** `GET /health`  
**Precondición:** BD conectada  
**Resultado esperado:** 200, `{"status": "healthy", "database": "connected"}`

### TC-002: Health Check sin BD
**Ruta:** `GET /health`  
**Precondición:** PostgreSQL apagado  
**Resultado esperado:** 200, `{"status": "degraded", "database": "error: ..."}`

### TC-003: Crear comparación válida
**Ruta:** `POST /api/v1/comparisons`  
**Body:**
```json
{
  "name": "Test Junio vs Mayo",
  "provider": "CLARO_FIJO",
  "month_previous": "2026-05-01",
  "month_current": "2026-06-01"
}
```
**Resultado esperado:** 201, id UUID, status="BORRADOR", version=1, is_deleted=false

### TC-004: Provider inválido rechazado
**Ruta:** `POST /api/v1/comparisons`  
**Body:** `{"provider": "TELEFONICA", ...}`  
**Resultado esperado:** 422 Unprocessable Entity

### TC-005: month_previous >= month_current rechazado
**Ruta:** `POST /api/v1/comparisons`  
**Body:** month_previous="2026-06-01", month_current="2026-05-01"  
**Resultado esperado:** 422

### TC-006: Listar comparaciones vacío
**Ruta:** `GET /api/v1/comparisons`  
**Resultado esperado:** 200, `{"items": [], "total": 0, "page": 1}`

### TC-007: Listar comparaciones con datos
**Precondición:** TC-003 ejecutado  
**Resultado esperado:** 200, items contiene la comparación creada

### TC-008: Obtener comparación por ID
**Ruta:** `GET /api/v1/comparisons/{id}`  
**Resultado esperado:** 200, datos completos

### TC-009: Obtener comparación inexistente
**Ruta:** `GET /api/v1/comparisons/00000000-0000-0000-0000-000000000000`  
**Resultado esperado:** 404

### TC-010: Soft delete
**Ruta:** `DELETE /api/v1/comparisons/{id}`  
**Resultado esperado:** 204 (no content)

### TC-011: Verificar soft delete en BD
**SQL:** `SELECT is_deleted, deleted_at FROM comparisons WHERE id = :id`  
**Resultado esperado:** is_deleted=TRUE, deleted_at IS NOT NULL

### TC-012: No aparece en listado tras soft delete
**Ruta:** `GET /api/v1/comparisons`  
**Resultado esperado:** item eliminado NO aparece

### TC-013: 404 en GET tras soft delete
**Ruta:** `GET /api/v1/comparisons/{id_eliminado}`  
**Resultado esperado:** 404

### TC-014: Delete idempotente
**Ruta:** `DELETE /api/v1/comparisons/{id_eliminado}`  
**Resultado esperado:** 404 (segunda llamada)

### TC-015: Paginación
**Ruta:** `GET /api/v1/comparisons?page=1&size=5`  
**Resultado esperado:** 200, `pages` calculado correctamente

### TC-016: Catálogo de infraestructuras en BD
**SQL:** `SELECT COUNT(*) FROM infrastructures`  
**Resultado esperado:** 8

### TC-017: Infraestructura DATOS existe (ID=1)
**SQL:** `SELECT code FROM infrastructures WHERE id = 1`  
**Resultado esperado:** 'DATOS'

### TC-018: CHECK constraint provider
**SQL:** `INSERT INTO comparisons (provider, ...) VALUES ('INVALIDO', ...)`  
**Resultado esperado:** ERROR CHECK constraint

### TC-019: Índice compuesto comparison_logs
**SQL:** `SELECT indexname FROM pg_indexes WHERE tablename='comparison_logs'`  
**Resultado esperado:** ix_comparison_logs_comparison_id_created_at existe

---

## 4. Casos de Prueba — Frontend

### TC-FE-001: Página carga correctamente
**URL:** `/comparisons`  
**Resultado esperado:** 200, "Histórico Comparaciones" visible

### TC-FE-002: Navegación sidebar
**Acción:** Click en "Nueva Comparación"  
**Resultado esperado:** Navega a /comparisons/new

### TC-FE-003: TypeScript compila sin errores
**Comando:** `cd frontend && npx tsc --noEmit`  
**Resultado esperado:** Sin errores ni warnings

---

## 5. Casos de Prueba — Docker

### TC-DK-001: docker-compose up
**Resultado esperado:** 3 servicios en estado running

### TC-DK-002: Healthchecks pasan
**Resultado esperado:** `docker-compose ps` muestra "healthy"

### TC-DK-003: Persistencia de datos
**Acción:** `docker-compose restart postgres`  
**Resultado esperado:** Datos previos intactos

---

## 6. Métricas de Aceptación

- 100% de TC de BD deben pasar
- 100% de TC de endpoints deben pasar
- Frontend compila sin errores TypeScript
- docker-compose levanta todos los servicios en < 60s
