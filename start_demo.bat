@echo off
echo ====================================================
echo   Trace Pro — Demo Startup
echo   Version: 1.1.0
echo ====================================================
echo.

REM Check Python
python --version 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.11+ first.
    pause
    exit /b 1
)

REM Check uv
python -m uv --version 2>nul
if errorlevel 1 (
    echo [WARN] uv not found. Installing uv...
    pip install uv
)

echo.
echo [1/3] Checking environment...
python -m uv run python scripts/check_env.py
echo.

echo [2/3] Syncing dependencies...
python -m uv sync 2>nul
echo.

echo [3/3] Starting server on port 8000...
echo.
echo   Open browser: http://localhost:8000
echo   Press Ctrl+C to stop
echo.
python -m uv run python cli.py serve --port 8000
