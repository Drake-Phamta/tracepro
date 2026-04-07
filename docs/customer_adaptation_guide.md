# Customer Adaptation Guide — Next-Day Pilot Workflow

## Overview

Trace Pro v0.2.0 supports **config-driven customer adaptation** for QR/DataMatrix industrial inspection. After a customer demo, you can ingest customer data, run evaluation, calibrate parameters, and be ready for a pilot deployment the next day.

## What Is Ready Now vs What Requires Customer Data

### ✅ Ready Now (No Customer Data Needed)
- **Barcode core branch** — EnhancedDecoder with 8-pass preprocessing
- **Preprocessing calibration** — Grid search over threshold/contrast/denoise
- **Benchmark pipeline** — Full metrics with category breakdown and latency
- **Model registry** — Track baseline vs calibrated configurations
- **Before/after comparison** — HTML/JSON/CSV/TXT reports
- **Onboarding wizard** — One-command customer setup

### ⚠ Requires Customer Data
- **Customer-specific calibration** — Needs real customer images
- **GT accuracy measurement** — Needs labeled ground truth
- **Text OCR branch** — Needs text annotations + OCR model
- **Localization branch** — Needs bounding box annotations + detection model

---

## Step-by-Step Workflow

### 1. Import Customer Dataset

Place customer images in a folder and create a dataset manifest:

```bash
# Option A: Use onboarding wizard (auto-scaffolds everything)
python cli.py onboard-wizard path/to/customer-images --customer-id acme-motors

# Option B: Manual scaffold
python cli.py onboard acme-motors --use-case automotive --code-types QR
# Copy images to datasets/acme-motors/images/
python cli.py populate-manifest datasets/acme-motors
```

### 2. Validate Dataset

```bash
python cli.py validate-dataset datasets/acme-motors/manifest.yaml
```

Output shows: sample count, GT coverage, split distribution, missing images.

To auto-assign train/val/test splits:
```bash
python cli.py validate-dataset datasets/acme-motors/manifest.yaml --auto-split
```

### 3. Run Full Adaptation

```bash
python cli.py adapt datasets/acme-motors/manifest.yaml \
  --customer-id acme-motors \
  --branch barcode_core \
  --output-dir output/acme-adaptation
```

This runs the complete 7-step workflow:
1. **Load & validate** dataset
2. **Suggest profile** (matches closest existing config)
3. **Baseline benchmark** (current decoder, default params)
4. **Calibrate** (preprocessing grid search for barcode_core)
5. **Post-calibration benchmark** (same dataset, tuned params)
6. **Compare & register** (before/after deltas, model registry entry)
7. **Generate report** (HTML + JSON to output directory)

### 4. Review Results

```bash
# View model registry
python cli.py list-models

# View experiment history
python cli.py list-experiments

# Open HTML report
start output/acme-adaptation/adaptation_report.html
```

### 5. Deploy for Pilot

1. Copy the calibrated config to `configs/acme-motors.yaml`
2. Set the customer profile: update `decoder_backend` and preprocessing params
3. Start the server: `python cli.py serve`
4. Customer uses the Operations Cockpit for live inspection

---

## Branch Strategy

| Branch | Type | Status | Calibration Method |
|--------|------|--------|--------------------|
| `barcode_core` | Rule-based | ✅ Active | Preprocessing grid search (threshold, contrast, denoise) |
| `text_ocr` | Trainable | ⚡ Stub | Requires OCR model + text annotations |
| `localization` | Trainable | ⚡ Stub | Requires detection model + bbox annotations |

```bash
python cli.py list-branches
```

---

## Model Registry

File-based YAML manifest at `models/registry.yaml`.

```bash
# List all models
python cli.py list-models

# Filter by branch
python cli.py list-models --branch barcode_core

# Filter by customer
python cli.py list-models --customer acme-motors
```

---

## Smoke Testing

To validate the adaptation pipeline without real customer data:

```bash
# Generate hard-case test dataset
python cli.py generate-hardcase --base-count 3 --output-dir datasets/smoke-test

# Run adaptation with smoke-test calibrator
python cli.py adapt datasets/smoke-test/manifest.yaml \
  --customer-id smoke-test \
  --smoke-test
```

---

## Architecture

```
Customer Images → Import/Validate → Dataset Manifest
                                         ↓
                                   Baseline Benchmark
                                         ↓
                                Branch-Specific Calibration
                                         ↓
                                  Post-Benchmark
                                         ↓
                               Compare Before/After
                                         ↓
                              Register Model + Save Experiment
                                         ↓
                               Generate Adaptation Report
```

---

## Key Files

| File | Purpose |
|------|---------|
| `packages/dataset_tools/dataset_validator.py` | Manifest validation, split management |
| `packages/model_registry/registry.py` | Model registry (YAML-based) |
| `packages/model_registry/experiment.py` | Experiment tracking |
| `packages/evaluation/comparison.py` | Before/after benchmark comparison |
| `services/adaptation_service/adapter.py` | Main adaptation orchestrator |
| `services/adaptation_service/branch_config.py` | Branch definitions |
| `services/adaptation_service/calibrator.py` | BarcodeCalibrator + stubs |
| `cli.py` | CLI commands: adapt, validate-dataset, list-models, etc. |
