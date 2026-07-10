# Comparación Prefacturas Teleco

Sistema de comparación de prefacturas de telecomunicaciones.

## Stack Tecnológico

| Capa | Tecnología |
|---|---|
| Frontend | Next.js 15, TypeScript, Tailwind CSS, Shadcn UI, TanStack Query |
| Backend | FastAPI, Python 3.12, SQLAlchemy 2 (async), Alembic, Pydantic v2 |
| Base de datos | PostgreSQL 16 |
| Contenedores | Docker + Docker Compose |
| Arquitectura | Clean Architecture |

## Inicio Rápido

### Con Docker Compose (recomendado)

```bash
# 1. Copiar variables de entorno
cp .env.example .env
cp backend/.env.example backend/.env

# 2. Levantar todos los servicios
docker-compose up --build

# 3. Verificar
# Frontend: http://localhost:3000
# Backend:  http://localhost:8000
# Swagger:  http://localhost:8000/docs
```

### Desarrollo Local

**Backend:**
```bash
cd backend

# Crear entorno virtual
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Instalar dependencias
pip install -e ".[dev]"

# Copiar .env
cp .env.example .env
# Editar DATABASE_URL para apuntar a PostgreSQL local

# Ejecutar migraciones
alembic upgrade head

# Iniciar servidor
uvicorn main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend

npm install
cp .env.example .env.local
npm run dev
# → http://localhost:3000
```

## Estructura del Proyecto

```
Comparación Prefacturas Teleco/
├── backend/                   # API FastAPI (Clean Architecture)
│   ├── src/
│   │   ├── domain/            # Entidades, enums, repositorios abstractos
│   │   ├── application/       # Casos de uso, DTOs
│   │   ├── infrastructure/    # ORM, repositorios concretos, seeders
│   │   └── presentation/      # Endpoints FastAPI, schemas Pydantic
│   ├── alembic/               # Migraciones de base de datos
│   ├── tests/                 # Tests unitarios e integración
│   └── main.py                # Entry point
├── frontend/                  # Next.js 15 (App Router)
│   └── src/
│       ├── app/               # Páginas (App Router)
│       ├── components/        # Componentes reutilizables
│       ├── lib/               # API client, hooks TanStack Query
│       ├── providers/         # QueryProvider
│       └── types/             # Tipos TypeScript
├── docker-compose.yml
├── docker-compose.dev.yml
└── .env.example
```

## Proveedores Soportados

| Código | Nombre |
|---|---|
| `CLARO_FIJO` | Claro Fijo |
| `CW` | CW |
| `MOVISTAR_FIJO` | Movistar Fijo |
| `UFINET` | Ufinet |

## Catálogo de Infraestructuras

| ID | Código | Nombre |
|---|---|---|
| 1 | DATOS | DATOS |
| 2 | INTERWAN | INTERWAN |
| 3 | VIDEO | VIDEO |
| 4 | VOZ | VOZ |
| 5 | MIXTO | MIXTO |
| 6 | SERVICIO_PUERTO_OPTICO | SERVICIO PUERTO ÓPTICO |
| 7 | UNIDADES_RACK | UNIDADES RACK |
| 8 | FIBRA_OPTICA | FIBRA ÓPTICA |

## API — Endpoints Fase 1

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/health` | Health check con estado de BD |
| `GET` | `/api/v1/comparisons` | Listar comparaciones (paginado) |
| `POST` | `/api/v1/comparisons` | Crear comparación |
| `GET` | `/api/v1/comparisons/{id}` | Obtener por ID |
| `DELETE` | `/api/v1/comparisons/{id}` | Soft delete |

## Roadmap

| Fase | Descripción |
|---|---|
| **FASE 1** ✅ | Infraestructura Base |
| FASE 2 | Comparaciones (CRUD completo desde frontend) |
| FASE 3 | Carga de Archivos |
| FASE 4 | Parser Prefacturas |
| FASE 5 | Parser Backup |
| FASE 6 | Comparación Prefacturas |
| FASE 7 | Motor Resultado Comparación |
| FASE 8 | Dashboard |
| FASE 9 | Exportación Excel |
| FASE 10 | Instalador Windows |

## Tests

```bash
cd backend
pytest tests/ -v
```
