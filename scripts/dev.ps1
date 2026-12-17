<#
.SYNOPSIS
  Start TransitHub in development mode: FastAPI on :8000 + Vite dev server on :5173.

.DESCRIPTION
  The passenger app is at http://127.0.0.1:5173 (Vite proxies /api to :8000).
  Driver console: http://127.0.0.1:5173/driver   Operator dashboard: http://127.0.0.1:5173/operator
  Press Ctrl+C to stop both processes.

.EXAMPLE
  .\scripts\dev.ps1
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"

$venvPy = Join-Path $backend ".venv\Scripts\python.exe"
$py = if (Test-Path $venvPy) { $venvPy } else { "python" }

Write-Host "==> Starting FastAPI on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$api = Start-Process -FilePath $py -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory $backend -PassThru -WindowStyle Hidden

try {
  Start-Sleep -Seconds 2
  Set-Location $frontend
  if (-not (Test-Path "node_modules")) { npm install }
  Write-Host "==> Vite dev server: http://127.0.0.1:5173 (Ctrl+C stops both)" -ForegroundColor Green
  npm run dev
}
finally {
  if ($api -and -not $api.HasExited) {
    Write-Host "==> Stopping FastAPI (pid $($api.Id))..." -ForegroundColor Yellow
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
  }
}
