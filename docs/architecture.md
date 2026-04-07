# Architecture

Trace Pro follows a layered mono-repo architecture:

```
Presentation  →  Service Layer  →  Core Packages
(UI, CLI)        (API, Bench)      (Decode, Config, Log, Eval)
```

## Layers

### Core Packages (`packages/`)
Reusable logic with no framework dependencies:
- **core_types** — Pydantic schemas and enums
- **config_system** — YAML config loading and validation
- **qr_datamatrix_decode** — Decoder abstraction + baselines
- **image_preprocess** — Grayscale, resize, denoise, threshold
- **roi_tools** — Region of Interest cropping
- **decision_engine** — OK/NG decision rules
- **traceability_logging** — Record persistence and NG routing
- **dataset_tools** — Manifest loading and sample iteration
- **synthetic_data** — Sample image generation
- **evaluation** — Benchmark metrics
- **reporting** — JSON/text report generation

### Service Layer (`services/`)
- **inference_api** — FastAPI-based inspection + results API
- **benchmark_service** — Dataset benchmark orchestration
- **mock_mes_connector** — Simulated MES/ERP export

### Presentation (`apps/demo_web/`, `cli.py`)
- Vanilla HTML/JS/CSS demo frontend served by FastAPI
- Typer CLI for inspect, batch, benchmark, synthetic generation

## Key Design Decisions
1. **Decoder abstraction** — `DecoderInterface` ABC allows swapping pyzbar/pylibdmtx for commercial SDKs.
2. **Config-driven** — Customer behavior is in YAML configs, not code.
3. **File-based persistence** — JSON records, no database for simplicity.
4. **Honest labeling** — All mocks/baselines/stubs are clearly marked.
