"""Adaptation API routes — UI-driven customer adaptation workflow.

Endpoints:
  POST /api/adaptation/validate  — Upload ZIP → validate → return stats
  POST /api/adaptation/run       — Run adaptation on validated dataset
  GET  /api/adaptation/status    — Get last adaptation run status
  GET  /api/adaptation/models    — List registered models
  GET  /api/adaptation/report/{path} — Serve adaptation report
  GET  /api/adaptation/export/{model_id} — Export config bundle as ZIP
"""

import shutil
import tempfile
import zipfile
import json
import threading
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form
from fastapi.responses import FileResponse

from packages.model_registry.registry import ModelRegistry

router = APIRouter(prefix="/api/adaptation", tags=["adaptation"])

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}

# In-memory state for async adaptation runs
_adaptation_state = {
    "status": "idle",  # idle | validating | running | completed | error
    "progress": "",
    "result": None,
    "error": None,
    "dataset_path": None,
}
_lock = threading.Lock()


# ──────────────────────────────────────────────
# POST /api/adaptation/validate
# ──────────────────────────────────────────────
@router.post("/validate")
async def validate_dataset(
    file: UploadFile = File(..., description="ZIP archive of customer images"),
):
    """Upload a ZIP of customer images, create temp manifest, validate.

    Returns validation stats: sample count, GT coverage, split info, issues.
    """
    with _lock:
        _adaptation_state["status"] = "validating"

    # Save ZIP to temp
    upload_dir = Path(tempfile.mkdtemp(prefix="tracepro_adapt_"))
    zip_path = upload_dir / "upload.zip"
    content = await file.read()
    zip_path.write_bytes(content)

    try:
        # Extract
        with zipfile.ZipFile(str(zip_path), "r") as zf:
            zf.extractall(str(upload_dir / "images"))

        # Find all images
        images_dir = upload_dir / "images"
        image_files = sorted([
            p for p in images_dir.rglob("*")
            if p.suffix.lower() in IMAGE_EXTENSIONS and not p.name.startswith(".")
        ])

        if not image_files:
            with _lock:
                _adaptation_state["status"] = "idle"
            return {"valid": False, "error": "No images found in ZIP", "count": 0}

        # Create a temporary manifest
        from packages.core_types.enums import CodeType
        from packages.core_types.dataset import DatasetManifest, DatasetSample

        samples = []
        for img in image_files:
            rel = img.relative_to(images_dir)
            sample_id = img.stem
            samples.append(DatasetSample(
                sample_id=sample_id,
                image_path=str(rel),
                code_type=CodeType.QR,
                split="test",
            ))

        manifest = DatasetManifest(
            name=file.filename or "customer-upload",
            version="1.0.0",
            description=f"Uploaded dataset ({len(samples)} images)",
            base_path=str(images_dir),
            samples=samples,
        )

        # Validate
        from packages.dataset_tools.dataset_validator import (
            validate_manifest,
            compute_split_stats,
        )
        is_valid, issues = validate_manifest(manifest, check_images=True)
        stats = compute_split_stats(manifest)

        # Save manifest for later use by /run
        import yaml
        manifest_path = upload_dir / "manifest.yaml"
        manifest_dict = manifest.model_dump(mode="json")
        manifest_path.write_text(
            yaml.dump(manifest_dict, default_flow_style=False, allow_unicode=True),
            encoding="utf-8",
        )

        with _lock:
            _adaptation_state["status"] = "validated"
            _adaptation_state["dataset_path"] = str(manifest_path)

        return {
            "valid": is_valid,
            "count": len(samples),
            "images": [s.sample_id for s in samples[:20]],
            "stats": {
                "total": stats.total,
                "train": stats.train,
                "val": stats.val,
                "test": stats.test,
                "gt_coverage": stats.gt_coverage,
            },
            "issues": issues,
            "manifest_path": str(manifest_path),
        }

    except zipfile.BadZipFile:
        with _lock:
            _adaptation_state["status"] = "idle"
        return {"valid": False, "error": "Invalid ZIP file", "count": 0}
    except Exception as e:
        with _lock:
            _adaptation_state["status"] = "error"
            _adaptation_state["error"] = str(e)
        return {"valid": False, "error": str(e), "count": 0}


# ──────────────────────────────────────────────
# POST /api/adaptation/run
# ──────────────────────────────────────────────
@router.post("/run")
async def run_adaptation_api(
    customer_id: str = Form("customer"),
    branch: str = Form("barcode_core"),
    manifest_path: str = Form(None),
):
    """Run the full adaptation workflow on a validated dataset.

    Uses the manifest from the last /validate call if no path given.
    Returns adaptation results with before/after metrics.
    """
    with _lock:
        path = manifest_path or _adaptation_state.get("dataset_path")
        if not path:
            return {"error": "No dataset validated. Upload and validate first."}
        _adaptation_state["status"] = "running"
        _adaptation_state["progress"] = "Starting adaptation..."
        _adaptation_state["result"] = None
        _adaptation_state["error"] = None

    try:
        from services.adaptation_service.adapter import run_adaptation

        output_dir = f"output/adaptation-{customer_id}"
        result = run_adaptation(
            manifest_path=path,
            customer_id=customer_id,
            branch=branch,
            output_dir=output_dir,
        )

        with _lock:
            _adaptation_state["status"] = "completed"
            _adaptation_state["result"] = result
            _adaptation_state["progress"] = "Adaptation complete"

        return {
            "status": "completed",
            "result": result,
        }

    except Exception as e:
        with _lock:
            _adaptation_state["status"] = "error"
            _adaptation_state["error"] = str(e)
        return {"status": "error", "error": str(e)}


# ──────────────────────────────────────────────
# GET /api/adaptation/status
# ──────────────────────────────────────────────
@router.get("/status")
def adaptation_status():
    """Get the current adaptation run status."""
    with _lock:
        return {
            "status": _adaptation_state["status"],
            "progress": _adaptation_state["progress"],
            "result": _adaptation_state["result"],
            "error": _adaptation_state["error"],
        }


# ──────────────────────────────────────────────
# GET /api/adaptation/models
# ──────────────────────────────────────────────
@router.get("/models")
def list_models():
    """List registered models from the model registry."""
    try:
        registry = ModelRegistry()
        models = registry.list_models()
        return {
            "models": [m.model_dump(mode="json") for m in models],
            "count": len(models),
        }
    except Exception as e:
        return {"models": [], "count": 0, "error": str(e)}


# ──────────────────────────────────────────────
# GET /api/adaptation/report/{path}
# ──────────────────────────────────────────────
@router.get("/report/{path:path}")
def serve_report(path: str):
    """Serve an adaptation report file."""
    # Security: only allow from output/
    if not path.startswith("output"):
        path = f"output/{path}"

    file_path = Path(path)
    if not file_path.exists():
        return {"error": f"Report not found: {path}"}

    media_type = "text/html" if file_path.suffix == ".html" else "application/json"
    return FileResponse(str(file_path), media_type=media_type)


# ──────────────────────────────────────────────
# GET /api/adaptation/export/{model_id}
# ──────────────────────────────────────────────
@router.get("/export/{model_id}")
def export_bundle(model_id: str):
    """Export a customer config bundle as a downloadable ZIP.

    Bundle contains:
      - customer_profile.yaml (calibration params)
      - model_entry.json (registry entry)
      - adaptation_report.html (if available)
    """
    from packages.config_system.config_export import create_export_bundle

    try:
        zip_path = create_export_bundle(model_id)
        return FileResponse(
            str(zip_path),
            media_type="application/zip",
            filename=f"tracepro-bundle-{model_id}.zip",
        )
    except FileNotFoundError as e:
        return {"error": str(e)}
    except Exception as e:
        return {"error": f"Export failed: {str(e)}"}
