# Guía: Gestión del package-lock.json en entornos cross-platform

## El Problema

Este proyecto usa **Node 24 / npm 11** localmente (Windows) pero el Dockerfile usa
**node:20-alpine / npm 10** (Linux). Estas dos versiones de npm generan lockfiles v3
incompatibles entre sí para paquetes opcionales con restricciones de plataforma
(`cpu: ["wasm32"]`, `os: ["linux"]`, etc.).

**Síntoma**: `npm ci` en Docker falla con:
```
Missing: @emnapi/runtime@1.11.1 from lock file
Missing: @emnapi/core@1.10.0 from lock file
```

## La Regla

> **El `package-lock.json` DEBE generarse desde dentro de `node:20-alpine`
> para que `npm ci` funcione en el build de Docker.**

## Cuándo Regenerar el Lockfile

Regenerar el lockfile desde Alpine **cada vez que**:
- Se agrega, elimina o actualiza una dependencia en `package.json`
- Se cambia la imagen base del Dockerfile
- `docker compose build` falla con errores de `npm ci`

## Cómo Regenerar

### Opción A — Script (recomendado)
```powershell
# Desde el directorio raíz del proyecto
.\scripts\regen-lockfile.ps1
```

### Opción B — Comando manual
```powershell
$frontend = ".\frontend"
docker run --rm -v "${PWD}\frontend:/app" -w /app node:20-alpine sh -c "npm install --package-lock-only"
```

### Opción C — Tras `npm install` local
```powershell
# 1. Instalar normalmente (para desarrollo local)
cd frontend
npm install

# 2. Regenerar lockfile para Docker
docker run --rm -v "${PWD}:/app" -w /app node:20-alpine sh -c "npm install --package-lock-only"
```

## Verificación

Después de regenerar, verificar:
```powershell
node -e "
const lock = require('./frontend/package-lock.json');
const pkgs = lock.packages;
const needed = ['node_modules/@emnapi/runtime', 'node_modules/@emnapi/core'];
needed.forEach(k => {
  const p = pkgs[k];
  console.log(k.split('/').pop(), p ? 'OK v' + p.version : 'FALTA');
});
"
```

Ambas entradas deben aparecer como `OK`.

## Por qué Ocurre

| Entorno | npm | Comportamiento con cpu:["wasm32"] packages |
|---|---|---|
| Windows / npm 11 | 11.x | Omite `@emnapi/*` del lockfile (los wasm32 packages son skipped en Windows) |
| Alpine Docker / npm 10 | 10.x | Requiere `@emnapi/*` en el lockfile (peer deps de `@napi-rs/wasm-runtime`) |
| Alpine Docker / lockfile regen desde Alpine | 10.x | Incluye `@emnapi/*` como `optional: true` → compatible con ambos entornos |

## Notas

- El `package.json` tiene `overrides` para `@emnapi/*` → versión única en todo el árbol
- Los paquetes `wasm32` son `optional: true` → npm en Alpine los instala pero no los usa
- El `package-lock.json` commiteado es el generado desde Alpine
- Los developers pueden hacer `npm install` normalmente en Windows para desarrollo local;
  solo deben regenerar desde Alpine antes de hacer commit si cambiaron dependencias
