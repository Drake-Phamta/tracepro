"""Results listing and detail routes — now with SQLite-powered pagination."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from services.inference_api.dependencies import app_state

router = APIRouter(prefix="/api", tags=["results"])

# Directories where result files live
_RESULTS_DIR = Path("output/results")
_NG_DIR = Path("output/ng")
_ARTIFACTS_DIR = Path("output/artifacts")


def _delete_sample_files(sample_id: str) -> int:
    """Delete all files matching sample_id across results, ng, and artifacts dirs."""
    deleted = 0
    for d in [_RESULTS_DIR, _NG_DIR, _ARTIFACTS_DIR]:
        if d.exists():
            for f in d.glob(f"{sample_id}*"):
                f.unlink(missing_ok=True)
                deleted += 1
    # Also delete from SQLite
    try:
        app_state.pipeline.logger.db.delete_by_sample_id(sample_id)
    except Exception:
        pass
    return deleted


@router.get("/results")
def list_results(limit: int = 100, offset: int = 0, search: str = None):
    """List all inspection results with pagination (most recent first)."""
    records = app_state.pipeline.logger.list_results(limit=limit, offset=offset)
    records.sort(key=lambda r: r.timestamp, reverse=True)
    return {
        "count": len(records),
        "results": [r.model_dump(mode="json") for r in records],
    }


@router.get("/results/stats")
def get_stats(shift_id: str = None):
    """Get aggregate inspection statistics (fast, from SQLite)."""
    try:
        return app_state.pipeline.logger.db.stats(shift_id=shift_id)
    except Exception:
        # Fallback to counting from records
        records = app_state.pipeline.logger.list_results(limit=10000)
        ok = sum(1 for r in records if r.decision.value == "OK")
        ng = sum(1 for r in records if r.decision.value == "NG")
        return {"total": len(records), "ok": ok, "ng": ng}


@router.get("/results/ng")
def list_ng_results(limit: int = 100):
    """List NG (failed) inspection results only."""
    records = app_state.pipeline.logger.list_ng_results(limit=limit)
    return {
        "count": len(records),
        "results": [r.model_dump(mode="json") for r in records],
    }


@router.delete("/results/ng")
def clear_ng_results():
    """Delete all NG result JSON files from results/, ng/, and artifacts/."""
    ng_records = app_state.pipeline.logger.list_ng_results(limit=1000)
    deleted = 0
    for r in ng_records:
        deleted += _delete_sample_files(r.sample_id)
    # Also clear from SQLite
    try:
        app_state.pipeline.logger.db.delete_ng()
    except Exception:
        pass
    return {"status": "ok", "deleted": deleted}


@router.get("/results/{sample_id}/image")
def get_result_image(sample_id: str):
    """Serve the artifact image for a specific result, searching multiple dirs."""
    from fastapi.responses import FileResponse

    # 1. Try to find the result record for its raw_image_path
    records = app_state.pipeline.logger.list_results(limit=1000)
    record = None
    for r in records:
        if r.sample_id == sample_id:
            record = r
            break
    # Also search NG records
    if record is None:
        for r in app_state.pipeline.logger.list_ng_results(limit=1000):
            if r.sample_id == sample_id:
                record = r
                break

    # 2. Build candidate paths (ordered by priority)
    candidates = []
    if record and record.raw_image_path:
        candidates.append(Path(record.raw_image_path))
    # Standard artifact locations
    for d in [
        Path("output/artifacts"),
        Path("output/default/artifacts"),
        _NG_DIR,
    ]:
        candidates.append(d / f"{sample_id}_raw.png")
        candidates.append(d / f"{sample_id}_raw.jpg")
    # Source image path (original file)
    if record and record.source_image_path:
        candidates.append(Path(record.source_image_path))

    # 3. Return first existing file
    for p in candidates:
        if p.exists() and p.is_file():
            media = "image/png" if p.suffix == ".png" else "image/jpeg"
            return FileResponse(p, media_type=media)

    raise HTTPException(status_code=404, detail=f"No image found for: {sample_id}")


@router.get("/results/{sample_id}")
def get_result(sample_id: str):
    """Get a specific inspection result by sample ID."""
    records = app_state.pipeline.logger.list_results(limit=1000)
    for r in records:
        if r.sample_id == sample_id:
            return r.model_dump(mode="json")
    raise HTTPException(status_code=404, detail=f"Result not found: {sample_id}")


@router.delete("/results/{sample_id}")
def delete_result(sample_id: str):
    """Delete a specific result from results/, ng/, and artifacts/."""
    deleted = _delete_sample_files(sample_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail=f"Result not found: {sample_id}")
    return {"status": "ok", "sample_id": sample_id, "files_deleted": deleted}
