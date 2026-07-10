# ============================================================
# Dockerfile — Frontend Next.js 16 (Multi-stage)
#
# PROBLEMA RESUELTO: El lockfile generado en Windows (Node 24/npm 11)
# contenía @emnapi/runtime en dos versiones incompatibles:
#   - Root: 1.11.1 (requerido por @napi-rs/wasm-runtime como peerDep)
#   - Anidado en @unrs/resolver-binding-wasm32-wasi: 1.10.0 (versión exacta fija)
# Esto causaba que npm ci en Alpine (node:20) fallara con
# "Missing: @emnapi/runtime@1.11.1 from lock file".
#
# SOLUCIÓN: overrides en package.json fuerzan versión única de @emnapi/*
# y el lockfile fue regenerado. npm ci normal funciona correctamente.
# Los paquetes wasm32 son optional+cpu:wasm32 → Alpine los omite automáticamente.
# ============================================================

# ---- Stage 1: Dependencies ----
# Lockfile regenerado desde node:20-alpine (npm 10) mediante:
#   docker run --rm -v <frontend>:/app -w /app node:20-alpine sh -c "npm install --package-lock-only"
# Esto garantiza que todas las entradas (@emnapi/*, @napi-rs/*) están correctamente
# resueltas para Alpine x64 y son compatibles con npm ci en este mismo entorno.
FROM node:20-alpine AS deps

WORKDIR /app

# Copia manifiestos
COPY package.json package-lock.json ./

# npm ci estándar — funciona porque:
# 1. El lockfile fue generado desde Alpine (npm 10 / node:20-alpine)
# 2. @emnapi/runtime y @emnapi/core están presentes como optional en el lockfile
# 3. Paquetes wasm32 (cpu:["wasm32"]) son omitidos automáticamente en Alpine x64
# 4. overrides en package.json garantizan versión única de @emnapi/*
RUN npm ci

# ---- Stage 2: Builder ----
FROM node:20-alpine AS builder

WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY . .

ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_ENV=production

# Ejecuta scripts aquí donde el ambiente es consistente
RUN npm run build

# ---- Stage 3: Runtime ----
FROM node:20-alpine AS runtime

WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

# Usuario no-root para seguridad
RUN addgroup --system --gid 1001 nodejs && \
    adduser --system --uid 1001 nextjs

# Copia SOLO el output standalone (sin node_modules completo)
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD node -e "require('http').get('http://localhost:3000/comparisons', (r) => { process.exit(r.statusCode === 200 ? 0 : 1) })" || exit 1

CMD ["node", "server.js"]
