"""Single-image inspection route."""

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, HTTPException

from services.inference_api.dependencies import app_state

router = APIRouter(prefix="/api", tags=["inspect"])


@router.post("/inspect")
async def inspect_single(
    file: UploadFile = File(..., description="Image file to inspect"),
    gt_code: str | None = Form(None, description="Ground-truth code value (optional)"),
    sample_id: str | None = Form(None, description="Sample ID (optional, auto-generated)"),
):
    """Inspect a single uploaded image for QR/DataMatrix codes.

    Returns the full inspection record with decode result and decision.
    """
    # Save uploaded file to temp location
    suffix = Path(file.filename).suffix if file.filename else ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        record = app_state.pipeline.inspect_image(
            tmp_path,
            gt_code=gt_code,
            sample_id=sample_id,
        )
        return record.model_dump(mode="json")
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to inspect image: {e}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)
