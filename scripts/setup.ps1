# Setup script for AVENIQ on Windows.
# Creates the backend virtual environment with a supported Python (>= 3.11),
# installs dependencies, copies .env.example if needed and installs the
# frontend packages. Safe to re-run.
#
# Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Find-Python {
    foreach ($version in @("3.13", "3.15", "3.14", "3.12", "3.11")) {
        try {
            $path = & py "-$version" -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $path) {
                $path = $path.Trim()
                $reported = & $path -c "import sys; print('%d.%d' % sys.version_info[:2])"
                if ([version]$reported -ge [version]"3.11") { return $path }
            }
        } catch { }
    }
    throw "No Python 3.11+ found. Install Python 3.13 from python.org (or via winget install Python.Python.3.13) and re-run this script. Python 3.8 is too old for AVENIQ."
}

Write-Host "AVENIQ setup" -ForegroundColor Cyan
$python = Find-Python
Write-Host "Using Python: $python"

Set-Location "$root\backend"
if (-not (Test-Path ".venv")) {
    & $python -m venv .venv
}
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
if (Test-Path "requirements.lock.txt") {
    Write-Host "Installing pinned dependencies from requirements.lock.txt..."
    & ".\.venv\Scripts\python.exe" -m pip install -r requirements.lock.txt
} else {
    & ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
}
& ".\.venv\Scripts\python.exe" scripts/init_db.py

Set-Location $root
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (LLM_MODE=mock, no API keys needed)." -ForegroundColor Green
}

Write-Host "Installing frontend packages..." -ForegroundColor Cyan
Set-Location "$root\frontend"
npm install

Set-Location $root
Write-Host "`nSetup complete. Start AVENIQ with: powershell -ExecutionPolicy Bypass -File scripts/dev.ps1" -ForegroundColor Green
