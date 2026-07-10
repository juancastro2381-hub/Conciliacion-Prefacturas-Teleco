# Regenerar package-lock.json desde Alpine para compatibilidad con Docker
# Ejecutar desde el directorio raíz del proyecto

$frontendPath = Join-Path $PSScriptRoot ".." "frontend"
$frontendPath = Resolve-Path $frontendPath

Write-Host "Regenerando package-lock.json desde node:20-alpine..." -ForegroundColor Cyan
Write-Host "Ruta: $frontendPath"

docker run --rm `
  -v "${frontendPath}:/app" `
  -w /app `
  node:20-alpine `
  sh -c "npm install --package-lock-only 2>&1 | tail -3"

if ($LASTEXITCODE -eq 0) {
    Write-Host "`nVerificando lockfile..." -ForegroundColor Green
    node -e @"
const lock = require('$($frontendPath.ToString().Replace('\','/'))/package-lock.json');
const pkgs = lock.packages;
const needed = ['node_modules/@emnapi/runtime', 'node_modules/@emnapi/core'];
let ok = true;
needed.forEach(k => {
    const p = pkgs[k];
    if (p) { console.log('OK:', k.split('/').pop(), 'v' + p.version); }
    else { console.log('FALTA:', k); ok = false; }
});
if (ok) { console.log('\nLockfile listo para Docker.'); } 
else { console.log('\nERROR: Entradas faltantes. Revisar overrides en package.json.'); process.exit(1); }
"@
} else {
    Write-Host "ERROR: Falló la regeneración del lockfile." -ForegroundColor Red
    exit 1
}
