#!/bin/bash
# entrypoint.sh — Script de inicio del backend
# 1. Espera que PostgreSQL esté listo
# 2. Ejecuta migraciones Alembic
# 3. Inicia uvicorn

set -e

echo "============================================"
echo "  Comparación Prefacturas Teleco — Backend"
echo "============================================"

# Esperar a que PostgreSQL esté disponible
echo "[entrypoint] Esperando PostgreSQL..."
MAX_RETRIES=30
RETRY_COUNT=0

until python -c "
import asyncio, asyncpg, os, sys
async def check():
    try:
        url = os.environ.get('DATABASE_URL', '').replace('postgresql+asyncpg://', '')
        # Parsear URL manualmente
        conn = await asyncpg.connect(os.environ.get('DATABASE_URL', '').replace('+asyncpg', ''))
        await conn.close()
        print('PostgreSQL: OK')
    except Exception as e:
        print(f'PostgreSQL: {e}')
        sys.exit(1)
asyncio.run(check())
" 2>/dev/null; do
    RETRY_COUNT=$((RETRY_COUNT + 1))
    if [ $RETRY_COUNT -ge $MAX_RETRIES ]; then
        echo "[entrypoint] ERROR: PostgreSQL no disponible después de $MAX_RETRIES intentos."
        exit 1
    fi
    echo "[entrypoint] PostgreSQL no disponible. Reintentando en 2s... ($RETRY_COUNT/$MAX_RETRIES)"
    sleep 2
done

echo "[entrypoint] Ejecutando migraciones Alembic..."
alembic upgrade head

echo "[entrypoint] Iniciando Uvicorn..."
exec uvicorn main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 1 \
    --log-level info \
    --access-log
