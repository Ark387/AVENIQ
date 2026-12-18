# Starts the AVENIQ API (http://127.0.0.1:8000) and the web app (http://127.0.0.1:5173).
# Close the two windows, or press Ctrl+C in each, to stop them.
#
# Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

$python = "$root\backend\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Backend environment missing. Run scripts/setup.ps1 first."
}

Write-Host "Starting AVENIQ API on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -FilePath $python `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory "$root\backend"

Write-Host "Starting AVENIQ web app on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "npm run dev" -WorkingDirectory "$root\frontend"

Write-Host "`nBoth processes started in separate windows. Open http://127.0.0.1:5173" -ForegroundColor Green
