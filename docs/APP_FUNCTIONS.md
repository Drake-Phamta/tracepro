# Trace Pro — App Functions Guide

## What This App Does

Trace Pro is an **industrial traceability platform** for inspecting, decoding, and validating QR/DataMatrix codes on production images. It provides:

- Single image inspection with OK/NG decision
- Batch image scanning via ZIP upload
- Benchmark evaluation with detailed reports
- Customer adaptation (calibration without heavy training)
- Configuration management via customer profiles
- Enterprise web dashboard for all operations

---

## Pages & Capabilities

### 1. Operations Cockpit (Home)
**For**: Demo users, operators  
**Purpose**: Overview dashboard showing recent inspection stats, system health, and quick actions

### 2. Single Inspect
**For**: Demo users, QA operators  
**Purpose**: Upload one image → decode QR/DataMatrix → see OK/NG result with decoded value, confidence, latency, and annotated image

### 3. Batch Inspect
**For**: QA operators, demo  
**Purpose**: Upload a ZIP of images → bulk decode → view aggregate stats + per-image results → download results

### 4. Inspection Log
**For**: QA operators, auditors  
**Purpose**: Browse all inspection results in a searchable table with timestamp, sample ID, status, and decoded value

### 5. NG Review Queue
**For**: QA operators  
**Purpose**: Review images flagged as NG (no-good) → see failure reasons → reclassify or acknowledge

### 6. Benchmark
**For**: Admin, demo  
**Purpose**: Run performance benchmarks on datasets → view decode rate, accuracy, latency metrics → detailed HTML/CSV/JSON reports with per-category breakdown

### 7. Adaptation
**For**: Admin, customer onboarding  
**Purpose**: Upload customer dataset → validate → run calibration → compare before/after metrics → export model bundle. This is the key customer-tuning workflow.

### 8. Configuration
**For**: Admin  
**Purpose**: View and switch between customer profiles. Each profile configures preprocessing, decoder settings, decision thresholds, and artifact saving.

---

## CLI Commands

| Command | Purpose | Example |
|---------|---------|---------|
| `serve` | Start the API + UI server | `python cli.py serve --port 8000` |
| `inspect` | Single image decode | `python cli.py inspect image.png` |
| `batch` | Batch decode a folder | `python cli.py batch images/` |
| `benchmark` | Run benchmark + reports | `python cli.py benchmark manifest.yaml` |
| `generate-synthetic` | Create demo QR images | `python cli.py generate-synthetic --count 10` |
| `generate-hardcase` | Create hard-case images | `python cli.py generate-hardcase --base-count 5` |
| `onboard` | Run customer onboarding | `python cli.py onboard --customer-id pharma` |
| `adapt` | Run full adaptation | `python cli.py adapt manifest.yaml` |
| `models` | List registered models | `python cli.py models` |
| `experiments` | List adaptation experiments | `python cli.py experiments` |

---

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Health check + version |
| POST | `/api/inspect` | Single image inspection |
| POST | `/api/batch` | Batch ZIP inspection |
| GET | `/api/results` | List inspection results |
| GET | `/api/results/{id}` | Get one result |
| GET | `/api/samples` | List available demo images |
| POST | `/api/adaptation/validate` | Validate dataset for adaptation |
| POST | `/api/adaptation/run` | Run adaptation workflow |
| GET | `/api/adaptation/status` | Check adaptation status |
| GET | `/api/adaptation/models` | List registered models |
| GET | `/api/adaptation/report` | Get adaptation report |
| GET | `/api/adaptation/export/{id}` | Download model config bundle |

---

## Demo vs Operational

| Component | Status |
|-----------|--------|
| QR decode (pyzbar + enhanced multi-pass) | ✅ Operational |
| DataMatrix decode (pylibdmtx) | ✅ Operational (DLL required) |
| Customer profiles & config | ✅ Operational |
| Inspection pipeline | ✅ Operational |
| Benchmark + reports | ✅ Operational |
| Adaptation / calibration | ✅ Operational |
| Model registry | ✅ Operational |
| Web dashboard | ✅ Demo-grade UI |
| MES connector | ⚠️ Mock only |
| Hardware camera integration | ❌ Not in scope |
| Production-grade security | ❌ Not in scope |
