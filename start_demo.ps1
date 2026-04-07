# Trace Pro — Demo Startup (PowerShell)
# Version: 1.1.0

Write-Host "====================================================" -ForegroundColor Cyan
Write-Host "  Trace Pro — Demo Startup" -ForegroundColor Cyan
Write-Host "  Version: 1.1.0" -ForegroundColor Cyan
Write-Host "====================================================" -ForegroundColor Cyan
Write-Host ""

# Check Python
try {
    $pyVersion = python --version 2>&1
    Write-Host "  [OK] $pyVersion" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] Python not found. Install Python 3.11+" -ForegroundColor Red
    exit 1
}

# Check uv
try {
    $uvVersion = python -m uv --version 2>&1
    Write-Host "  [OK] uv $uvVersion" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] uv not found, installing..." -ForegroundColor Yellow
    pip install uv
}

Write-Host ""
Write-Host "[1/3] Checking environment..." -ForegroundColor Yellow
python -m uv run python scripts/check_env.py

Write-Host ""
Write-Host "[2/3] Syncing dependencies..." -ForegroundColor Yellow
python -m uv sync 2>$null

Write-Host ""
Write-Host "[3/3] Starting server on port 8000..." -ForegroundColor Yellow
Write-Host ""
Write-Host "  Open browser: " -NoNewline
Write-Host "http://localhost:8000" -ForegroundColor Cyan
Write-Host "  Press Ctrl+C to stop"
Write-Host ""

python -m uv run python cli.py serve --port 8000
