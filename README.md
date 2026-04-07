# Trace Pro

Industrial traceability platform for QR / DataMatrix / Barcode inspection, benchmarking, and quality control.

---

## Quick Start

### 1. Prerequisites

- **Python 3.11+**
- **uv** (recommended) or pip

### 2. Install dependencies

```bash
python -m uv sync
```

Or with pip:

```bash
pip install -r requirements.txt
```

### 3. Start the server

```bash
python -m uv run python cli.py serve --port 8000
```

Open **http://localhost:8000** in your browser.

### 4. One-click startup (Windows)

```powershell
# PowerShell
.\start_demo.ps1

# CMD
start_demo.bat
```

---

## CLI Commands

| Command | Description |
|---------|-------------|
| `cli.py serve --port 8000` | Start API server + Web UI |
| `cli.py inspect <image>` | Inspect a single image |
| `cli.py batch <folder>` | Batch inspect all images in a folder |
| `cli.py benchmark <manifest>` | Run benchmark against a dataset manifest |
| `cli.py onboard <dataset_zip>` | Onboard a new customer dataset |
| `cli.py check-env` | Verify environment and decoder availability |

All commands are run via: `python -m uv run python cli.py <command>`

---

## Project Structure

```
Trace Pro/
├── cli.py                              # CLI entry point
├── pyproject.toml                      # Dependencies & project metadata
├── start_demo.bat                      # Windows CMD startup
├── start_demo.ps1                      # PowerShell startup
│
├── apps/
│   └── demo_web/                       # Web UI (SPA)
│       ├── templates/index.html        # HTML template
│       └── static/
│           ├── css/styles.css          # Dark theme styles
│           └── js/app.js              # SPA router + UI logic
│
├── configs/                            # Customer profiles
│   ├── default.yaml                    # Default profile
│   ├── electronics.yaml                # Electronics industry
│   ├── packaging.yaml                  # Packaging industry
│   └── demo-pharma.yaml               # Pharma demo
│
├── packages/                           # Core library modules
│   ├── core_types/                     # Enums, data schemas, InspectionRecord
│   ├── config_system/                  # Profile loader, onboarding, config export
│   ├── qr_datamatrix_decode/           # Decoders
│   │   ├── ensemble.py                # 5-stage fallback (ZXing→CLAHE→WeChat→PyZBar)
│   │   ├── enhanced_decoder.py        # Multi-pass preprocessing decoder
│   │   ├── composite_decoder.py       # Multi-backend combiner
│   │   ├── pyzbar_decoder.py          # PyZBar QR backend
│   │   ├── pylibdmtx_decoder.py       # DataMatrix backend
│   │   ├── plugin_interface.py        # Plugin system for commercial SDKs
│   │   ├── factory.py                 # Decoder factory
│   │   └── startup_checks.py          # Capability verification
│   ├── image_preprocess/               # Image preprocessing (CLAHE, deskew, sharpen)
│   ├── roi_tools/                      # Region of Interest cropping
│   ├── decision_engine/                # OK/NG decision logic + duplicate tracker
│   ├── code_grading/                   # ISO 15415 (2D) & ISO 15416 (1D) grading
│   ├── ocr_engine/                     # Tesseract OCR backend
│   ├── evaluation/                     # Benchmark metrics & A/B comparison
│   ├── reporting/                      # HTML/CSV/JSON report generation
│   ├── model_registry/                 # Model versioning & experiment tracking
│   ├── dataset_tools/                  # Dataset validation & manifest loading
│   └── traceability_logging/           # JSON + SQLite audit logging
│
├── services/                           # Backend services
│   ├── inference_api/                  # FastAPI server
│   │   ├── main.py                    # App entry, CORS, WebSocket, routing
│   │   ├── pipeline.py               # Full inspection pipeline
│   │   ├── dependencies.py           # Shared state, EventBus, WebSocket manager
│   │   └── routes/                    # API route modules
│   │       ├── inspect.py            # Single image inspection
│   │       ├── batch.py              # Batch inspection
│   │       ├── results.py            # Result history query
│   │       ├── camera.py             # Webcam streaming & capture
│   │       ├── export.py             # PDF/HTML report export
│   │       ├── mes_export.py         # MES/ERP data export
│   │       ├── adaptation.py         # Customer adaptation API
│   │       └── shift.py              # Shift management
│   ├── benchmark_service/              # Benchmark runner
│   ├── adaptation_service/             # Customer model adaptation
│   └── mock_mes_connector/             # Mock MES connector
│
├── tests/                              # Test suite (137 tests)
│   ├── conftest.py                    # Shared fixtures
│   ├── test_decoder.py                # Decoder tests
│   ├── test_ensemble_decoder.py       # Ensemble decoder tests
│   ├── test_pipeline.py               # Pipeline integration tests
│   ├── test_decision_engine.py        # Decision engine tests
│   ├── test_inference_api.py          # API endpoint tests
│   ├── test_benchmark.py             # Benchmark tests
│   ├── test_adaptation.py            # Adaptation tests
│   ├── test_config_system.py          # Config system tests
│   ├── test_core_types.py            # Core type tests
│   ├── test_logging.py               # Logging tests
│   ├── test_onboarding.py            # Onboarding tests
│   ├── test_operational.py           # Operational workflow tests
│   ├── test_camera.py                # Camera tests
│   ├── test_duplicate.py             # Duplicate tracker tests
│   └── test_validation.py            # Validation tests
│
├── datasets/                           # Image datasets
│   ├── benchmark/                     # Hard-case images (blur, glare, etc.)
│   ├── demo-pharma/                   # Pharma customer demo
│   └── real/                          # Real-world open-source QR datasets
│       ├── boofcv/                    # BoofCV QR dataset
│       └── lovasoa/                   # Lovasoa QR dataset
│
├── docs/                               # Documentation
│   ├── APP_FUNCTIONS.md               # Feature guide
│   ├── DATA_FLOW.md                   # Data flow diagram
│   ├── api.md                         # API reference
│   ├── architecture.md                # Architecture overview
│   ├── deployment_guide.md            # Deployment instructions
│   ├── customer_adaptation_guide.md   # Adaptation workflow
│   ├── gap_analysis.md                # Production readiness
│   ├── onboarding.md                  # Customer onboarding
│   └── schemas.md                     # Data schemas
│
├── scripts/                            # Utility scripts
│   ├── check_env.py                   # Environment verification
│   └── build_manifest.py             # Dataset manifest builder
│
├── models/                             # Model registry (runtime)
│   └── registry.yaml
│
├── experiments/                        # Adaptation experiments (runtime)
│   └── exp-*.yaml
│
└── output/                             # Runtime outputs (auto-created)
    ├── ng/                            # NG image captures
    ├── results/                       # Inspection results
    ├── benchmark/                     # Benchmark reports
    └── demo_evidence/                 # Preserved reports
```

---

## Architecture Overview

```
┌─────────────────────────────────────────┐
│              Web UI (SPA)               │
│         apps/demo_web/static/           │
└──────────────┬──────────────────────────┘
               │ HTTP / WebSocket
┌──────────────▼──────────────────────────┐
│          FastAPI Server                  │
│      services/inference_api/             │
│                                          │
│  ┌─────────┐  ┌──────────┐  ┌────────┐ │
│  │ Inspect  │  │  Batch   │  │ Camera │ │
│  │  Route   │  │  Route   │  │ Route  │ │
│  └────┬─────┘  └────┬─────┘  └───┬────┘ │
│       └──────────┬───┘            │      │
│           ┌──────▼──────┐         │      │
│           │  Pipeline   │◄────────┘      │
│           └──────┬──────┘                │
└──────────────────┼───────────────────────┘
                   │
     ┌─────────────┼─────────────┐
     ▼             ▼             ▼
┌─────────┐ ┌───────────┐ ┌──────────┐
│Preprocess│ │  Decoder  │ │ Decision │
│  Image   │ │ (Ensemble)│ │  Engine  │
└─────────┘ └───────────┘ └──────────┘
                   │
          ┌────────┼────────┐
          ▼        ▼        ▼
      ZXing    WeChat    PyZBar
      (fast)   (CNN)     (multi)
```

---

## Running Tests

```bash
python -m uv run python -m pytest tests/ -v
```

**Current status: 137 tests, all passing.**

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Web UI |
| GET | `/api/health` | Health check |
| POST | `/api/inspect` | Inspect single image |
| POST | `/api/batch` | Batch inspect images |
| GET | `/api/results` | Get inspection history |
| GET | `/api/benchmark/summary` | Benchmark results |
| GET | `/api/config/profiles` | List profiles |
| POST | `/api/config/profiles/{id}/activate` | Switch profile |
| GET | `/api/config/settings` | Get settings |
| PATCH | `/api/config/settings` | Update settings |
| WS | `/ws` | Real-time updates |

Full API documentation: [docs/api.md](docs/api.md)

---

## Supported Code Types

| Type | Backend | Status |
|------|---------|--------|
| QR Code | ZXing-Cpp, PyZBar, WeChat QR | ✓ |
| DataMatrix | pylibdmtx | ✓ |
| Code 128 | ZXing-Cpp | ✓ |
| Code 39 | ZXing-Cpp | ✓ |
| EAN-13 | ZXing-Cpp | ✓ |
| UPC-A | ZXing-Cpp | ✓ |

---

## License

Internal use only.
