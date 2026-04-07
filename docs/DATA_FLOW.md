# Trace Pro — End-to-End Data Flow

## Overview

Every image inspection follows the same 8-step pipeline. Adaptation and benchmarking wrap this pipeline with additional evaluation and calibration steps.

---

## Flow Diagram

```mermaid
flowchart TD
    A["Image Input"] --> B["Preprocessing"]
    B --> C["ROI Detection"]
    C --> D["Decoder Selection"]
    D --> E["Decode Attempt"]
    E --> F["Decision Engine"]
    F --> G{"OK or NG?"}
    G -->|OK| H["Save Artifacts + Log"]
    G -->|NG| I["NG Queue + Flag"]
    H --> J["Result Record"]
    I --> J
    J --> K["API Response / UI Display"]

    style A fill:#22d3ee,color:#0f1420
    style G fill:#f59e0b,color:#0f1420
    style H fill:#10b981,color:#0f1420
    style I fill:#ef4444,color:#0f1420
```

---

## Step-by-Step Pipeline

### 1. Image Input
- **Sources**: File upload (API/UI), folder path (CLI), ZIP archive (batch)
- **Formats**: PNG, JPG, JPEG, BMP, TIFF
- **Entry points**: `POST /api/inspect`, `cli.py inspect`, `cli.py batch`

### 2. Preprocessing
- Module: `packages/image_preprocess/preprocessor.py`
- Applies per-profile preprocessing: resize, grayscale conversion, contrast/brightness adjustment
- Configuration driven by `configs/*.yaml` → `preprocessing` section

### 3. ROI Detection
- Module: `packages/roi_tools/roi.py`
- Detects region of interest (code location) in the image
- Crops ROI patches for focused decoding
- Saves crop images to `output/artifacts/` if enabled in profile

### 4. Decoder Selection
- Module: `packages/qr_datamatrix_decode/factory.py`
- Selects decoder based on profile config: `enhanced` (multi-pass pyzbar), `baseline` (single-pass), or `composite`
- `CompositeDecoder` tries multiple backends including `PylibdmtxDecoder` for DataMatrix

### 5. Decode Attempt
- **Enhanced Decoder** (`enhanced_decoder.py`): Tries 8 preprocessing strategies (original, high contrast, sharpen, threshold, invert, etc.). First successful decode wins.
- **Pylibdmtx Decoder** (`pylibdmtx_decoder.py`): Uses pylibdmtx for DataMatrix codes
- Returns: `DecodeResult` with value, status (SUCCESS/FAILURE/SKIPPED), confidence, bbox, timing

### 6. Decision Engine
- Module: `packages/decision_engine/engine.py`
- Applies rules from profile: decode must succeed, optionally must match ground truth
- Returns: `OK`, `NG`, or `UNDETERMINED`
- Attaches failure reason for NG decisions

### 7. Artifact Saving & Logging
- Module: `packages/traceability_logging/logger.py`
- Saves: raw image copy, ROI crops, structured JSON result
- Paths: `output/results/{sample_id}_{timestamp}.json`, `output/artifacts/{sample_id}_raw.png`
- NG images additionally saved to `output/ng/` for review queue

### 8. Result Output
- `InspectionRecord` (Pydantic model) with: sample_id, timestamp, code_type, decoded_value, decision, latency, metadata
- Returned via API as JSON, displayed in UI, logged to file

---

## Extended Flows

### Benchmark Flow

```mermaid
flowchart LR
    M["Dataset Manifest"] --> N["Load Images"]
    N --> O["Run Pipeline × N"]
    O --> P["Compute Metrics"]
    P --> Q["Generate Reports"]
    Q --> R["HTML + JSON + CSV"]

    style M fill:#3b82f6,color:#fff
    style R fill:#22d3ee,color:#0f1420
```

- Input: YAML manifest with image paths + ground truth
- Output: decode rate, accuracy, OK rate, latency stats, per-category metrics
- Reports saved to `output/benchmark/` or `output/hardcase_benchmark/`

### Adaptation Flow

```mermaid
flowchart LR
    S["Customer Dataset"] --> T["Validate"]
    T --> U["Baseline Benchmark"]
    U --> V["Calibrate"]
    V --> W["Post-Calibration Benchmark"]
    W --> X["Compare Before/After"]
    X --> Y["Register Model"]
    Y --> Z["Export Bundle"]

    style S fill:#8b5cf6,color:#fff
    style Z fill:#10b981,color:#0f1420
```

- 7-step orchestration in `services/adaptation_service/adapter.py`
- Calibration: grid search over preprocessing parameters
- Model registered in `models/registry.yaml`
- Experiment tracked in `experiments/exp-*.yaml`
- Export: ZIP bundle with model config + calibration params + report

---

## Key Data Structures

| Structure | Module | Purpose |
|-----------|--------|---------|
| `InspectionRecord` | `packages/core_types/inspection.py` | Single inspection result |
| `CustomerProfile` | `packages/config_system/schema.py` | Customer configuration |
| `DecodeResult` | `packages/qr_datamatrix_decode/interface.py` | Decoder output |
| `BenchmarkMetrics` | `packages/evaluation/metrics.py` | Aggregate metrics |
| `ModelEntry` | `packages/model_registry/registry.py` | Registered model |
| `ExperimentResult` | `packages/model_registry/experiment.py` | Adaptation experiment |
| `DatasetManifest` | `packages/core_types/dataset.py` | Dataset descriptor |

---

## Configuration Interaction

Customer profiles (`configs/*.yaml`) control:
- Preprocessing parameters (resize, contrast, blur threshold)
- Decoder backend selection (enhanced, baseline, composite)
- Decision thresholds (decode-required, GT-match policy)
- Artifact saving (save raw, save crops, save NG)
- Station/line identifiers for traceability
