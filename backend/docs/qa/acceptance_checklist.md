# Checklist de Aceptación — FASE 1 v2
## Comparación Prefacturas Teleco

**Fecha de validación:** ___________  
**Validado por:** ___________

Marcar ✅ cuando se valide, ❌ si falla con nota explicativa.

---

## 🗄️ Base de Datos

| # | Ítem | Estado | Nota |
|---|---|---|---|
| BD-01 | `alembic upgrade head` ejecuta sin errores | | |
| BD-02 | Extensión `pgcrypto` habilitada en PostgreSQL | | |
| BD-03 | Tabla `comparisons` creada con todos los campos | | |
| BD-04 | Campo `version INTEGER DEFAULT 1` en comparisons | | |
| BD-05 | Campos `is_deleted` y `deleted_at` en comparisons | | |
| BD-06 | Campos `completed_at` y `execution_time_seconds` en comparisons | | |
| BD-07 | Tabla `uploaded_files` creada con todos los campos | | |
| BD-08 | Campo `original_file_name VARCHAR(255)` en uploaded_files | | |
| BD-09 | Campos `file_size`, `mime_type`, `checksum` en uploaded_files | | |
| BD-10 | Campo `storage_type VARCHAR(50) DEFAULT 'LOCAL'` en uploaded_files | | |
| BD-11 | Tabla `comparison_logs` creada correctamente | | |
| BD-12 | Campo `severity VARCHAR(20) DEFAULT 'INFO'` en comparison_logs | | |
| BD-13 | Tabla `infrastructures` con `SMALLINT PK` (no UUID) | | |
| BD-14 | Exactamente **8 registros** en `infrastructures` | | |
| BD-15 | `id=1` → code='DATOS' (ítem que faltaba) | | |
| BD-16 | `id=8` → code='FIBRA_OPTICA' | | |
| BD-17 | CHECK constraint `provider` rechaza valores inválidos | | |
| BD-18 | CHECK constraint `status` rechaza valores inválidos | | |
| BD-19 | CHECK constraint `severity` rechaza valores inválidos | | |
| BD-20 | CHECK constraint `storage_type` rechaza valores inválidos | | |
| BD-21 | Índice `ix_comparisons_is_deleted` existe | | |
| BD-22 | Índice compuesto `ix_comparison_logs_comparison_id_created_at` existe | | |
| BD-23 | FK `uploaded_files → comparisons` con ON DELETE CASCADE | | |
| BD-24 | FK `comparison_logs → comparisons` con ON DELETE CASCADE | | |

**Verificación SQL rápida:**
```sql
-- Verificar tablas
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' ORDER BY table_name;

-- Verificar seed (8 registros)
SELECT id, code FROM infrastructures ORDER BY id;

-- Verificar índices
SELECT indexname FROM pg_indexes 
WHERE tablename IN ('comparisons', 'comparison_logs', 'uploaded_files')
ORDER BY indexname;
```

---

## 🔌 Backend — APIs

| # | Ítem | Estado | Nota |
|---|---|---|---|
| API-01 | `GET /health` → 200, status="healthy" con BD conectada | | |
| API-02 | `GET /health` → muestra version y environment | | |
| API-03 | `POST /api/v1/comparisons` → 201 con provider=CLARO_FIJO | | |
| API-04 | `POST /api/v1/comparisons` → status inicial = "BORRADOR" | | |
| API-05 | `POST /api/v1/comparisons` → version inicial = 1 | | |
| API-06 | `POST /api/v1/comparisons` → is_deleted = false | | |
| API-07 | `POST /api/v1/comparisons` con provider inválido → 422 | | |
| API-08 | `POST /api/v1/comparisons` con month_previous ≥ month_current → 422 | | |
| API-09 | `GET /api/v1/comparisons` → 200 lista paginada | | |
| API-10 | `GET /api/v1/comparisons` excluye registros con is_deleted=TRUE | | |
| API-11 | `GET /api/v1/comparisons?page=1&size=5` → paginación correcta | | |
| API-12 | `GET /api/v1/comparisons/{id}` → 200 con datos completos | | |
| API-13 | `GET /api/v1/comparisons/{id_inexistente}` → 404 | | |
| API-14 | `DELETE /api/v1/comparisons/{id}` → 204 (primera vez) | | |
| API-15 | `DELETE /api/v1/comparisons/{id}` → 404 (segunda vez, ya eliminado) | | |
| API-16 | `GET /api/v1/comparisons/{id_eliminado}` → 404 | | |
| API-17 | Registro eliminado NO aparece en GET /comparisons | | |
| API-18 | Swagger UI accesible en `/docs` | | |

---

## 🔢 Enums — Backend

| # | Ítem | Estado |
|---|---|---|
| ENUM-01 | ProviderEnum tiene exactamente 4 valores | |
| ENUM-02 | ComparisonStatusEnum tiene exactamente 4 estados | |
| ENUM-03 | StorageTypeEnum tiene exactamente 3 valores | |
| ENUM-04 | LogEventTypeEnum tiene exactamente 5 eventos | |
| ENUM-05 | LogSeverityEnum tiene exactamente 3 niveles (INFO/WARNING/ERROR) | |

---

## 🖥️ Frontend

| # | Ítem | Estado | Nota |
|---|---|---|---|
| FE-01 | `npx tsc --noEmit` → 0 errores TypeScript | | |
| FE-02 | `npm run dev` inicia sin errores | | |
| FE-03 | `http://localhost:3000/` redirige a `/comparisons` | | |
| FE-04 | `/comparisons` renderiza con título "Histórico Comparaciones" | | |
| FE-05 | `/comparisons/new` renderiza con título "Nueva Comparación" | | |
| FE-06 | `/comparisons/{id}` renderiza con título "Resultado Comparación" | | |
| FE-07 | Sidebar visible en todas las páginas | | |
| FE-08 | Link "Histórico Comparaciones" navega a `/comparisons` | | |
| FE-09 | Link "Nueva Comparación" navega a `/comparisons/new` | | |
| FE-10 | `Provider` enum tiene 4 valores en `types/comparison.ts` | | |
| FE-11 | `ComparisonStatus` enum tiene 4 valores en `types/comparison.ts` | | |
| FE-12 | TanStack Query DevTools visible en modo dev | | |

---

## 🐳 Docker

| # | Ítem | Estado | Nota |
|---|---|---|---|
| DK-01 | `docker build -f backend/Dockerfile backend/` → exitoso | | |
| DK-02 | `docker build -f frontend/Dockerfile frontend/` → exitoso | | |
| DK-03 | `docker-compose up --build` → 3 servicios corriendo | | |
| DK-04 | `docker-compose ps` → todos en estado "running" o "healthy" | | |
| DK-05 | Frontend accesible en `http://localhost:3000` | | |
| DK-06 | Backend accesible en `http://localhost:8000` | | |
| DK-07 | Swagger accesible en `http://localhost:8000/docs` | | |
| DK-08 | Volumen `postgres_data` persiste entre reinicios | | |
| DK-09 | CORS: frontend puede hacer fetch al backend | | |

---

## 🧪 Tests Unitarios

| # | Ítem | Estado |
|---|---|---|
| UT-01 | `pytest tests/unit/` → todos los tests pasan | |
| UT-02 | TestProviderEnum → 4 valores verificados | |
| UT-03 | TestComparisonStatusEnum → 4 estados verificados | |
| UT-04 | TestStorageTypeEnum → 3 valores verificados | |
| UT-05 | TestLogEventTypeEnum → 5 eventos verificados | |
| UT-06 | TestLogSeverityEnum → 3 severidades verificadas | |

---

## ✅ Criterios de Aceptación Fase 1

Para considerar la Fase 1 completada, **TODOS** los siguientes deben ser ✅:

1. BD: migraciones ejecutan sin errores y contienen las 4 tablas
2. Seed: exactamente 8 infraestructuras cargadas (DATOS=1 ... FIBRA_OPTICA=8)
3. APIs: 5 endpoints funcionando correctamente
4. Soft delete: DELETE no elimina físicamente
5. Enums: validación estricta en BD y API
6. Frontend: TypeScript sin errores, 3 páginas renderizando
7. Docker: los 3 servicios levantan correctamente
8. Tests unitarios: todos pasan

**No avanzar a Fase 2 hasta que todos los criterios estén en ✅.**
