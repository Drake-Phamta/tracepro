"""Batch inspection route."""

import shutil
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, UploadFile, File

from services.inference_api.dependencies import app_state

router = APIRouter(prefix="/api", tags=["batch"])

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}


@router.post("/batch")
async def batch_inspect(
    file: UploadFile = File(..., description="ZIP archive containing images"),
):
    """Batch inspect images from a ZIP archive.

    Upload a ZIP containing image files. All images will be inspected
    and results returned as a list of inspection records.
    """
    # Save ZIP to temp
    with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_zip = tmp.name

    tmp_dir = tempfile.mkdtemp(prefix="tracepro_batch_")

    try:
        # Extract ZIP
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            zf.extractall(tmp_dir)

        # Find all images
        tmp_path = Path(tmp_dir)
        image_paths = sorted([
            p for p in tmp_path.rglob("*")
            if p.suffix.lower() in IMAGE_EXTENSIONS and not p.name.startswith(".")
        ])

        if not image_paths:
            return {"error": "No images found in ZIP archive", "count": 0, "results": []}

        # Run batch inspection
        records = app_state.pipeline.inspect_batch(image_paths)

        return {
            "count": len(records),
            "results": [r.model_dump(mode="json") for r in records],
            "summary": {
                "total": len(records),
                "ok": sum(1 for r in records if r.decision.value == "OK"),
                "ng": sum(1 for r in records if r.decision.value == "NG"),
                "undetermined": sum(1 for r in records if r.decision.value == "UNDETERMINED"),
            },
        }
    finally:
        Path(tmp_zip).unlink(missing_ok=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)
