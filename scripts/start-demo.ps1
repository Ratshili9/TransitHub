<#
.SYNOPSIS
  Build the passenger/driver/operator frontend and serve the whole TransitHub pilot demo from FastAPI.

.DESCRIPTION
  One server, one URL: http://127.0.0.1:8000
    /            passenger app (installable PWA)
    /driver      driver console
    /operator    operator dashboard
    /api/health  API health

.EXAMPLE
  .\scripts\start-demo.ps1                 # build frontend if needed, serve on :8000
  .\scripts\start-demo.ps1 -Reset          # recreate + reseed the demo database first
  .\scripts\start-demo.ps1 -NoBuild        # skip the frontend build (use existing dist/)
  .\scripts\start-demo.ps1 -Port 8080
#>
param(
  [int]$Port = 8000,
  [string]$AdminCode = "",
  [switch]$NoBuild,
  [switch]$Reset
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $NoBuild -or -not (Test-Path "frontend/dist/index.html")) {
  Write-Host "==> Building frontend..." -ForegroundColor Cyan
  Push-Location frontend
  if (-not (Test-Path "node_modules")) { npm install }
  npm run build
  if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Frontend build failed." }
  Pop-Location
}

if ($AdminCode) { $env:TH_ADMIN_CODE = $AdminCode }
if (-not $env:TH_ADMIN_CODE) { Write-Host "==> No TH_ADMIN_CODE set: the server will generate one into backend\data\admin-code.txt on first boot (or pass -AdminCode)." -ForegroundColor Yellow }

if ($Reset) {
  $env:TH_RESET = "1"
  Write-Host "==> Demo database will be recreated and reseeded." -ForegroundColor Yellow
}

$backend = Join-Path $root "backend"
$venvPy = Join-Path $backend ".venv\Scripts\python.exe"
$py = if (Test-Path $venvPy) { $venvPy } else { "python" }

Write-Host "==> TransitHub pilot demo: http://127.0.0.1:$Port" -ForegroundColor Green
Write-Host "    Passenger /   Driver /driver   Operator /operator   API /api/health"
Set-Location $backend
& $py -m uvicorn app.main:app --host 127.0.0.1 --port $Port

