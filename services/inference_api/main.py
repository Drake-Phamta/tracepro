"""FastAPI inference API — main application entry point."""

import json
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from services.inference_api.pipeline import InspectionPipeline

from services.inference_api.routes.inspect import router as inspect_router
from services.inference_api.routes.batch import router as batch_router
from services.inference_api.routes.results import router as results_router
from services.inference_api.routes.mes_export import router as mes_router
from services.inference_api.routes.adaptation import router as adaptation_router
from services.inference_api.routes.camera import router as camera_router
from services.inference_api.routes.export import router as export_router
from services.inference_api.routes.shift import router as shift_router

app = FastAPI(
    title="Trace Pro API",
    description="Industrial traceability demo platform — inference and inspection API",
    version="1.1.0",
)

# CORS for demo UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(inspect_router)
app.include_router(batch_router)
app.include_router(results_router)
app.include_router(mes_router)
app.include_router(adaptation_router)
app.include_router(camera_router)
app.include_router(export_router)
app.include_router(shift_router)


# Health check
@app.get("/api/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "trace-pro", "version": app.version}


# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time inspection result push."""
    from services.inference_api.dependencies import app_state
    await app_state.ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, listen for client messages (ping/pong)
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        app_state.ws_manager.disconnect(websocket)
    except Exception:
        app_state.ws_manager.disconnect(websocket)


# Config/profile routes
@app.get("/api/config/profiles")
def list_profiles():
    """List available customer profiles."""
    from services.inference_api.dependencies import app_state
    return {
        "active": app_state.profile.customer_id,
        "profiles": {
            pid: {"customer_id": p.customer_id, "use_case": p.use_case}
            for pid, p in app_state.profiles.items()
        },
    }


@app.post("/api/config/profiles/{profile_id}/activate")
def activate_profile(profile_id: str):
    """Switch the active customer profile."""
    from services.inference_api.dependencies import app_state
    try:
        profile = app_state.set_active_profile(profile_id)
        return {"status": "activated", "profile": profile.customer_id, "use_case": profile.use_case}
    except ValueError as e:
        return {"error": str(e)}


@app.get("/api/config/settings")
def get_settings():
    """Return current OCR, Grading, and Preprocessing settings."""
    from services.inference_api.dependencies import app_state
    p = app_state.profile
    return {
        "ocr": {
            "enabled": p.ocr.enabled,
            "language": p.ocr.language,
            "psm": p.ocr.psm,
            "char_whitelist": p.ocr.char_whitelist,
        },
        "grading": {
            "enabled": p.grading.enabled,
            "standard": p.grading.standard,
            "min_acceptable_grade": p.grading.min_acceptable_grade,
        },
        "preprocessing": {
            "adaptive_threshold": p.preprocessing.adaptive_threshold,
            "sharpen": p.preprocessing.sharpen,
            "deskew": p.preprocessing.deskew,
            "contrast_stretch": p.preprocessing.contrast_stretch,
        },
    }


@app.patch("/api/config/settings")
async def update_settings(request: Request):
    """Update OCR, Grading, and/or Preprocessing settings on active profile."""
    from services.inference_api.dependencies import app_state
    body = await request.json()
    p = app_state.profile

    # Update OCR settings
    if "ocr" in body:
        ocr = body["ocr"]
        if "enabled" in ocr:
            p.ocr.enabled = bool(ocr["enabled"])
        if "language" in ocr:
            p.ocr.language = str(ocr["language"])
        if "psm" in ocr:
            p.ocr.psm = int(ocr["psm"])
        if "char_whitelist" in ocr:
            p.ocr.char_whitelist = ocr["char_whitelist"] or None

    # Update Grading settings
    if "grading" in body:
        grading = body["grading"]
        if "enabled" in grading:
            p.grading.enabled = bool(grading["enabled"])
        if "standard" in grading:
            p.grading.standard = str(grading["standard"])
        if "min_acceptable_grade" in grading:
            p.grading.min_acceptable_grade = str(grading["min_acceptable_grade"])

    # Update Preprocessing settings
    if "preprocessing" in body:
        pp = body["preprocessing"]
        if "adaptive_threshold" in pp:
            p.preprocessing.adaptive_threshold = bool(pp["adaptive_threshold"])
        if "sharpen" in pp:
            p.preprocessing.sharpen = bool(pp["sharpen"])
        if "deskew" in pp:
            p.preprocessing.deskew = bool(pp["deskew"])
        if "contrast_stretch" in pp:
            p.preprocessing.contrast_stretch = bool(pp["contrast_stretch"])

    # Rebuild pipeline with updated profile
    app_state._pipeline = InspectionPipeline(p)

    return {"status": "updated", "profile": p.customer_id}


# Benchmark summary endpoint
@app.get("/api/benchmark/summary")
def benchmark_summary():
    """Get latest benchmark summary (reads from output dir)."""
    report_path = Path("output/benchmark/benchmark_report.json")
    if not report_path.exists():
        return {"status": "no_benchmark", "message": "No benchmark has been run yet."}
    data = json.loads(report_path.read_text(encoding="utf-8"))
    return data


# Sample fixtures endpoint
@app.get("/api/samples")
def list_samples():
    """List available sample images for demo loading."""
    samples_dir = Path("datasets/real")
    if not samples_dir.exists():
        return {"count": 0, "samples": []}
    exts = {".png", ".jpg", ".jpeg", ".bmp", ".pgm", ".ppm"}
    images = sorted([
        {"name": f.name, "path": str(f)}
        for f in samples_dir.rglob("*")
        if f.is_file() and f.suffix.lower() in exts
    ], key=lambda x: x["name"])
    return {"count": len(images), "samples": images}



# Image serving endpoint — serves images from output/ and datasets/
@app.get("/api/images/{path:path}")
def serve_image(path: str):
    """Serve an image file from the workspace."""
    from fastapi.responses import FileResponse

    # Security: only allow serving from known directories
    allowed_prefixes = ["output/", "datasets/"]
    if not any(path.startswith(p) for p in allowed_prefixes):
        return {"error": "Access denied"}

    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        return {"error": f"File not found: {path}"}

    return FileResponse(str(file_path))


# Serve demo web UI
_template_path = Path(__file__).parent.parent.parent / "apps" / "demo_web" / "templates" / "index.html"
_static_dir = Path(__file__).parent.parent.parent / "apps" / "demo_web" / "static"
_output_dir = Path("output")


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    """Serve the demo web UI."""
    if _template_path.exists():
        return HTMLResponse(_template_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Trace Pro</h1><p>Demo UI not found. Ensure apps/demo_web/templates/index.html exists.</p>")


# Mount static files last (so it doesn't override API routes)
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

# Mount output dir for direct NG image access
if _output_dir.exists():
    app.mount("/output", StaticFiles(directory=str(_output_dir)), name="output")
