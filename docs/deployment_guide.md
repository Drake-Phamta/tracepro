# Trace Pro — Deployment Guide

## Quick Start

```bash
# 1. Clone / copy the workspace
# 2. Run environment check
python -m uv run python scripts/check_env.py

# 3. Start the demo
.\start_demo.bat          # Windows CMD
.\start_demo.ps1          # PowerShell

# Or manually:
python -m uv run python cli.py serve --port 8000

# 4. Open browser
# http://localhost:8000
```

## Prerequisites

| Requirement | Version | Notes |
|------------|---------|-------|
| Python | 3.11+ | 3.12 recommended |
| uv | latest | `pip install uv` |
| OS | Windows 10/11 | Linux/macOS also supported |

## Dependencies

All dependencies are managed via `pyproject.toml`. To install:

```bash
python -m uv sync
```

### DataMatrix Decode (Optional)

DataMatrix decoding requires `pylibdmtx` and the native `libdmtx` DLL.

On **Python 3.12+**, `setuptools` is required first (since `distutils` was removed):

```bash
python -m uv pip install setuptools
python -m uv pip install pylibdmtx
```

**If the DLL is missing** (common on Windows), you'll see:
```
DataMatrix: ✗ Unavailable
  Error: pylibdmtx DLL not found
```

Fix options:
1. Install via conda: `conda install -c conda-forge libdmtx`
2. Place `libdmtx.dll` in the project root or system PATH
3. Build from source: https://github.com/dmtx/libdmtx

> **Note**: QR decoding works without DataMatrix support. The system degrades gracefully — DataMatrix scans return `SKIPPED` status instead of failing.

## Directory Structure

```
Trace Pro/
├── start_demo.bat          # One-click Windows startup
├── start_demo.ps1          # PowerShell startup
├── scripts/check_env.py    # Environment verification
├── cli.py                  # CLI entry point
├── configs/                # Customer profile YAML files
├── datasets/               # Sample images and manifests
├── models/                 # Model registry (auto-created)
├── output/                 # Inspection results (auto-created)
│   └── ng/                 # NG flagged images
├── experiments/            # Adaptation experiments (auto-created)
├── packages/               # Core library modules
├── services/               # API, adaptation, benchmark services
├── apps/demo_web/          # Web UI static files
└── tests/                  # Test suite
```

## Port Configuration

| Service | Default Port | Override |
|---------|-------------|---------|
| API + UI | 8000 | `python cli.py serve --port 9000` |

## Environment Verification

Run the check script before demo:

```bash
python -m uv run python scripts/check_env.py
```

This verifies:
- Python version ≥ 3.11
- All core packages importable
- pyzbar (QR) available
- pylibdmtx (DataMatrix) status
- Config files present
- Dataset images found
- Output directories exist (auto-creates if missing)

## Demo Workflow

1. **Start server** → `start_demo.bat`
2. **Open UI** → http://localhost:8000
3. **Operations Cockpit** → Overview dashboard
4. **Single Inspect** → Upload one image
5. **Batch Inspect** → Upload ZIP of images
6. **Inspection Log** → Review all results
7. **NG Queue** → Review flagged images
8. **Benchmark** → View performance metrics
9. **Adaptation** → Upload dataset, validate, calibrate, export
10. **Configuration** → Switch customer profiles

## Running Tests

```bash
python -m uv run python -m pytest tests/ -v
```

Expected: 106+ tests, all passing.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError: pyzbar` | `python -m uv pip install pyzbar` |
| `ModuleNotFoundError: pylibdmtx` | `python -m uv pip install setuptools pylibdmtx` |
| `libdmtx DLL not found` | See DataMatrix section above |
| Port 8000 in use | Use `--port 9000` or kill existing process |
| `DeprecationWarning: datetime.utcnow` | Already fixed in v1.0.0-rc1 |
| Images not loading in UI | Check `output/` directory permissions |
