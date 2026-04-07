# Customer Onboarding Guide

## Overview
Adding a new customer to Trace Pro is a **zero-code** process.
You only need a YAML config and sample images.

## Quick Start (CLI)

### 1. Scaffold the Customer
```bash
python cli.py onboard acme-motors --use-case automotive --code-types QR,DATAMATRIX
```
This creates:
- `configs/acme-motors.yaml` — customer profile
- `datasets/acme-motors/images/` — place images here
- `datasets/acme-motors/manifest.yaml` — manifest template
- `output/acme-motors/` — output directory

### 2. Add Sample Images
Copy your reference images into `datasets/acme-motors/images/`.

### 3. Auto-Populate Manifest
```bash
python cli.py populate-manifest datasets/acme-motors --code-type QR
```
Scans `images/` and creates a manifest entry per file.

### 4. Run Benchmark
```bash
python cli.py benchmark datasets/acme-motors/manifest.yaml --profile acme-motors
```
Generates reports in 4 formats:
- `benchmark_report.json` — machine-readable
- `benchmark_results.csv` — spreadsheet-friendly
- `benchmark_report.html` — shareable, self-contained
- `benchmark_summary.txt` — terminal output

### 5. Review Results
- Open `output/benchmark/benchmark_report.html` in browser
- Check `ng/` folder for failed inspections
- Start the web UI: `python run_server.py` → http://localhost:8000
  - Alternative: `python cli.py serve`

---

## Manual Config Setup

Copy `configs/default.yaml` and customize:

```yaml
customer_id: "your-customer"
use_case: "your-use-case"
expected_code_types: ["QR", "DATAMATRIX"]
roi_presets:
  default:
    x: 0
    y: 0
    width: 0     # 0 = full image
    height: 0
preprocessing:
  grayscale: true
  resize_max_dim: 1024
  denoise: false
  threshold: null
decision_rules:
  require_decode_success: true
  require_gt_match: false
  min_confidence: 0.0
export:
  format: "json"
  output_dir: "output/your-customer"
```

## Dataset Manifest Format

```yaml
name: "customer-dataset"
version: "1.0.0"
base_path: "datasets/your-customer"
samples:
  - sample_id: "sample-001"
    image_path: "images/001.png"
    code_type: "QR"
    gt_code: "EXPECTED_VALUE"    # optional ground truth
```

## MES/ERP Export

Export results via CLI:
```bash
python cli.py export-mes
```
Or via the web UI Settings page → "Export to File".

## Checklist

- [ ] Config YAML created in `configs/`
- [ ] Images placed in `datasets/<customer>/images/`
- [ ] Manifest populated
- [ ] Benchmark run
- [ ] HTML report reviewed
- [ ] NG cases reviewed in web UI
