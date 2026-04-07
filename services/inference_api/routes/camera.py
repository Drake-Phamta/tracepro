"""Camera integration routes — webcam connect, MJPEG streaming, auto-scan QR."""

import io
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse
from PIL import Image

router = APIRouter(prefix="/api/camera", tags=["camera"])


class CameraManager:
    """Singleton manager for webcam access via OpenCV.

    Features:
    - Auto-detect available cameras
    - MJPEG streaming for real-time preview
    - Auto-scan mode for continuous QR detection
    """

    def __init__(self):
        self._cap = None
        self._lock = threading.Lock()
        self._device_id = 0
        self._last_frame = None
        self._connected = False
        self._resolution = ""
        self._source_type = "usb"  # 'usb' or 'rtsp'
        self._source_url = None    # RTSP/HTTP URL when applicable
        self._source_name = None   # User-given name for IP cameras

        # Background frame grabber
        self._grab_thread = None
        self._grab_active = False

        # JPEG cache — avoid re-encoding same frame
        self._jpeg_cache = None        # cached bytes
        self._jpeg_cache_quality = 0   # quality used
        self._jpeg_cache_frame_id = 0  # which frame it belongs to
        self._frame_id = 0             # incremented each new frame

        # Auto-scan state
        self._auto_scan_active = False
        self._auto_scan_thread = None
        self._last_detection = None
        self._detection_count = 0
        self._scan_cooldown = 2.0  # seconds between same-code detections
        self._recent_codes = {}  # code -> last_seen_timestamp

    # ---------- Properties ----------

    @property
    def connected(self) -> bool:
        return self._connected and self._cap is not None and self._cap.isOpened()

    @property
    def resolution(self) -> str:
        return self._resolution

    # ---------- Device Detection ----------

    @staticmethod
    def detect_devices(max_devices: int = 5) -> list[dict]:
        """Probe available camera devices by trying to open them."""
        devices = []
        for i in range(max_devices):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)  # DirectShow for Windows speed
            if cap.isOpened():
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                devices.append({
                    "device_id": i,
                    "name": f"Camera {i}",
                    "resolution": f"{w}x{h}",
                    "available": True,
                })
                cap.release()
            # Don't probe further after first miss if we already found cameras
            elif devices and i > devices[-1]["device_id"] + 1:
                break
        return devices

    # ---------- Connect / Disconnect ----------

    def connect(self, device_id: int = 0) -> dict:
        """Open webcam device with optimized settings."""
        with self._lock:
            if self._cap is not None:
                self._cap.release()

            self._device_id = device_id
            self._source_type = "usb"
            self._source_url = None
            self._source_name = None
            # Use DirectShow backend on Windows for faster init
            self._cap = cv2.VideoCapture(device_id, cv2.CAP_DSHOW)

            if not self._cap.isOpened():
                self._cap = None
                self._connected = False
                return {
                    "status": "error",
                    "message": f"Cannot open camera device {device_id}. Check if a webcam is connected.",
                }

            # Optimize for real-time: set resolution + buffer size
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize buffering lag
            self._cap.set(cv2.CAP_PROP_FPS, 30)

            self._connected = True
            w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = int(self._cap.get(cv2.CAP_PROP_FPS))
            self._resolution = f"{w}x{h}"

        # Start background frame grabber (outside lock)
        self._start_grabber()

        return {
            "status": "connected",
            "device_id": device_id,
            "resolution": self._resolution,
            "fps": fps,
            "source_type": "usb",
        }

    def connect_rtsp(self, url: str, name: str | None = None) -> dict:
        """Connect to an RTSP or HTTP IP camera stream."""
        # Validate URL scheme
        if not any(url.startswith(s) for s in ("rtsp://", "http://", "https://")):
            return {"status": "error", "message": "URL must start with rtsp://, http://, or https://"}

        with self._lock:
            if self._cap is not None:
                self._cap.release()

            self._source_type = "rtsp"
            self._source_url = url
            self._source_name = name or url.split("@")[-1].split("/")[0]  # Extract host from URL

            # OpenCV can open RTSP/HTTP streams directly
            self._cap = cv2.VideoCapture(url)

            if not self._cap.isOpened():
                self._cap = None
                self._connected = False
                self._source_url = None
                return {
                    "status": "error",
                    "message": f"Cannot open stream: {url}. Check URL and network.",
                }

            # Read settings from stream
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._connected = True
            w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = int(self._cap.get(cv2.CAP_PROP_FPS)) or 15
            self._resolution = f"{w}x{h}"

        # Start background frame grabber (outside lock)
        self._start_grabber()

        return {
            "status": "connected",
            "source_type": "rtsp",
            "url": url,
            "name": self._source_name,
            "resolution": self._resolution,
            "fps": fps,
        }

    def disconnect(self) -> dict:
        """Release webcam and stop auto-scan."""
        self._stop_grabber()
        self.stop_auto_scan()
        with self._lock:
            if self._cap is not None:
                self._cap.release()
                self._cap = None
            self._connected = False
            self._last_frame = None
            self._resolution = ""
            return {"status": "disconnected"}

    # ---------- Frame Capture (optimized) ----------

    def _start_grabber(self):
        """Start background frame grabber thread."""
        if self._grab_active:
            return
        self._grab_active = True
        self._grab_thread = threading.Thread(target=self._grabber_loop, daemon=True)
        self._grab_thread.start()

    def _stop_grabber(self):
        """Stop background frame grabber thread."""
        self._grab_active = False
        if self._grab_thread:
            self._grab_thread.join(timeout=2)
            self._grab_thread = None

    def _grabber_loop(self):
        """Background loop: continuously read frames from camera.

        Runs at ~30fps. Consumers get the latest frame instantly via grab_frame().
        """
        while self._grab_active and self.connected:
            with self._lock:
                if self._cap is None:
                    break
                ret, frame = self._cap.read()
            if ret and frame is not None:
                self._last_frame = frame
                self._frame_id += 1
            else:
                time.sleep(0.01)  # brief sleep on read failure
            time.sleep(0.016)  # ~60fps max capture rate to reduce CPU spin

    def grab_frame(self) -> np.ndarray | None:
        """Return the latest frame (non-blocking, from background grabber cache)."""
        return self._last_frame

    def get_frame_jpeg(self, quality: int = 75) -> bytes | None:
        """Get JPEG-encoded frame with caching.

        If the same frame was already encoded at this quality, return cached bytes.
        Avoids redundant imencode calls when stream + auto-scan both request frames.
        """
        frame = self.grab_frame()
        if frame is None:
            return None
        # Check cache — same frame_id and quality = reuse
        fid = self._frame_id
        if self._jpeg_cache and fid == self._jpeg_cache_frame_id and quality == self._jpeg_cache_quality:
            return self._jpeg_cache
        # Encode and cache
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
        jpeg_bytes = buf.tobytes()
        self._jpeg_cache = jpeg_bytes
        self._jpeg_cache_frame_id = fid
        self._jpeg_cache_quality = quality
        return jpeg_bytes

    def get_frame_pil(self) -> Image.Image | None:
        """Grab frame and convert to PIL Image."""
        frame = self.grab_frame()
        if frame is None:
            return None
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)

    # ---------- MJPEG Streaming ----------

    def mjpeg_generator(self, fps: int = 10, quality: int = 65):
        """Generate MJPEG frames as a streaming generator.

        Yields multipart JPEG frames for browser <img> consumption.
        Handles client disconnects gracefully via GeneratorExit.
        """
        import logging
        log = logging.getLogger("camera.stream")
        log.info("MJPEG stream started (fps=%d, quality=%d)", fps, quality)
        interval = 1.0 / fps
        frames_sent = 0
        try:
            while self.connected:
                start = time.monotonic()
                jpeg = self.get_frame_jpeg(quality=quality)
                if jpeg:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        b"Content-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n"
                        + jpeg + b"\r\n"
                    )
                    frames_sent += 1
                elapsed = time.monotonic() - start
                sleep_time = max(0, interval - elapsed)
                if sleep_time > 0:
                    time.sleep(sleep_time)
        except GeneratorExit:
            log.info("MJPEG stream client disconnected after %d frames", frames_sent)
        except Exception as e:
            log.warning("MJPEG stream error after %d frames: %s", frames_sent, e)
        finally:
            log.info("MJPEG stream ended (%d frames sent)", frames_sent)

    # ---------- Auto-Scan ----------

    def start_auto_scan(self):
        """Start background QR scanning thread."""
        if self._auto_scan_active:
            return {"status": "already_running"}
        if not self.connected:
            return {"status": "error", "message": "Camera not connected"}

        self._auto_scan_active = True
        self._auto_scan_thread = threading.Thread(
            target=self._auto_scan_worker, daemon=True
        )
        self._auto_scan_thread.start()
        return {"status": "started"}

    def stop_auto_scan(self):
        """Stop background QR scanning thread."""
        self._auto_scan_active = False
        if self._auto_scan_thread:
            self._auto_scan_thread.join(timeout=3)
            self._auto_scan_thread = None
        return {"status": "stopped"}

    def _auto_scan_worker(self):
        """Background worker: grab frames and try to decode QR codes.
        
        Industrial design: logs BOTH successes and periodic failures.
        - Success: logged immediately with full pipeline
        - No-read: captured every _no_read_interval seconds for review
        """
        from packages.qr_datamatrix_decode.ensemble import EnsembleDecoder

        decoder = EnsembleDecoder()
        last_no_read_time = 0.0
        no_read_interval = getattr(self, '_no_read_interval', 5.0)  # seconds between no-read captures

        while self._auto_scan_active and self.connected:
            frame = self.grab_frame()
            if frame is None:
                time.sleep(0.2)
                continue

            # Convert frame to PIL for the decoder
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)

            try:
                # Scale 1: Original resolution (fast, close-range QR)
                results = decoder.decode(pil_img)
                detected = results[0] if results and results[0].decoded_value else None

                # Scale 2: 2x upscale + sharpen (medium/far-range QR)
                if not detected:
                    w, h = pil_img.size
                    upscaled = pil_img.resize((w * 2, h * 2), Image.LANCZOS)
                    from PIL import ImageFilter
                    upscaled = upscaled.filter(ImageFilter.SHARPEN)
                    results = decoder.decode(upscaled)
                    detected = results[0] if results and results[0].decoded_value else None

                # Scale 3: CLAHE enhanced grayscale (difficult lighting)
                if not detected:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    clahe = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8))
                    enhanced = clahe.apply(gray)
                    enhanced_up = cv2.resize(enhanced, (enhanced.shape[1] * 2, enhanced.shape[0] * 2),
                                             interpolation=cv2.INTER_CUBIC)
                    pil_enhanced = Image.fromarray(enhanced_up)
                    results = decoder.decode(pil_enhanced)
                    detected = results[0] if results and results[0].decoded_value else None

                if detected and detected.decoded_value:
                    # ── SUCCESS: QR decoded ──
                    code = detected.decoded_value
                    now = time.time()

                    # Cooldown check: skip if same code was seen recently
                    last_seen = self._recent_codes.get(code, 0)
                    if now - last_seen < self._scan_cooldown:
                        time.sleep(0.1)
                        continue

                    self._recent_codes[code] = now
                    self._run_inspection(pil_img, code)

                else:
                    # ── FAILURE: Check if a QR-like pattern is present but unreadable ──
                    now = time.time()
                    if now - last_no_read_time >= no_read_interval:
                        # Use OpenCV QR detector to check for QR presence
                        # (finds finder patterns even when decode fails)
                        qr_present = False
                        try:
                            qr_detector = cv2.QRCodeDetector()
                            retval, points = qr_detector.detect(frame)
                            qr_present = retval and points is not None
                        except Exception:
                            pass

                        if qr_present:
                            last_no_read_time = now
                            self._log_no_read(pil_img)

            except Exception:
                pass  # Silent — auto-scan should never crash

            time.sleep(0.3)  # Scan interval

    def _log_no_read(self, pil_img: Image.Image):
        """Log a no-read frame for industrial review."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            capture_id = f"noread_{uuid.uuid4().hex[:8]}_{timestamp}"
            capture_dir = Path("output/camera_captures")
            capture_dir.mkdir(parents=True, exist_ok=True)
            capture_path = capture_dir / f"{capture_id}.png"
            pil_img.save(capture_path)

            self._detection_count += 1
            self._last_detection = {
                "sample_id": capture_id,
                "decoded": None,
                "decision": "NG",
                "code_type": "UNKNOWN",
                "latency_ms": 0,
                "decoder_backend": "none",
                "confidence": 0,
                "timestamp": datetime.now().isoformat(),
                "capture_path": str(capture_path),
                "no_read": True,
            }
            print(f"[AUTO-SCAN] ⚠ No-read frame captured: {capture_id}")

            # Also save to results via pipeline for full traceability
            from services.inference_api.dependencies import app_state
            record = app_state.pipeline.inspect_image(
                image_path=capture_path,
                sample_id=capture_id,
                category="camera_no_read",
            )
            print(f"[AUTO-SCAN] ⚠ No-read logged: {record.sample_id} → {record.decision}")
        except Exception as e:
            print(f"[AUTO-SCAN] ✗ _log_no_read error: {e}")

    def _run_inspection(self, pil_img: Image.Image, detected_code: str):
        """Run a detected QR through the full inspection pipeline."""
        try:
            from services.inference_api.dependencies import app_state

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            capture_id = f"cam_{uuid.uuid4().hex[:8]}_{timestamp}"
            capture_dir = Path("output/camera_captures")
            capture_dir.mkdir(parents=True, exist_ok=True)
            capture_path = capture_dir / f"{capture_id}.png"
            pil_img.save(capture_path)

            record = app_state.pipeline.inspect_image(
                image_path=capture_path,
                sample_id=capture_id,
                category="camera_auto",
            )

            self._detection_count += 1
            self._last_detection = {
                "sample_id": record.sample_id,
                "decoded": record.predicted_code,
                "decision": record.decision.value if record.decision else "UNKNOWN",
                "code_type": record.code_type,
                "latency_ms": record.latency_ms,
                "decoder_backend": record.decoder_backend,
                "confidence": record.confidence,
                "timestamp": datetime.now().isoformat(),
                "capture_path": str(capture_path),
            }
            print(f"[AUTO-SCAN] ✓ Detection #{self._detection_count}: {record.predicted_code} → {record.decision}")
        except Exception as e:
            import traceback
            print(f"[AUTO-SCAN] ✗ _run_inspection error: {e}")
            traceback.print_exc()

    @property
    def auto_scan_status(self) -> dict:
        return {
            "running": self._auto_scan_active,
            "detection_count": self._detection_count,
            "last_detection": self._last_detection,
        }


# Global singleton
camera_mgr = CameraManager()


# ================ Routes ================

@router.get("/devices")
def camera_devices():
    """Detect and list available camera devices."""
    devices = CameraManager.detect_devices()
    return {"devices": devices, "count": len(devices)}


@router.get("/status")
def camera_status():
    """Get current camera connection status."""
    return {
        "connected": camera_mgr.connected,
        "device_id": camera_mgr._device_id if camera_mgr.connected else None,
        "resolution": camera_mgr.resolution if camera_mgr.connected else None,
        "auto_scan": camera_mgr.auto_scan_status,
        "source_type": camera_mgr._source_type,
        "source_name": camera_mgr._source_name,
    }


@router.post("/connect")
def camera_connect(device_id: int = 0):
    """Connect to a USB webcam device."""
    return camera_mgr.connect(device_id)


@router.post("/connect-rtsp")
def camera_connect_rtsp(url: str, name: str | None = None):
    """Connect to an RTSP/HTTP IP camera stream."""
    return camera_mgr.connect_rtsp(url, name)


@router.post("/disconnect")
def camera_disconnect():
    """Disconnect the webcam."""
    return camera_mgr.disconnect()


@router.get("/frame")
def camera_frame():
    """Get a single camera frame as JPEG."""
    if not camera_mgr.connected:
        raise HTTPException(status_code=503, detail="Camera not connected")
    jpeg_bytes = camera_mgr.get_frame_jpeg(quality=75)
    if jpeg_bytes is None:
        raise HTTPException(status_code=500, detail="Failed to capture frame")
    return Response(content=jpeg_bytes, media_type="image/jpeg")


@router.get("/stream")
def camera_stream():
    """MJPEG stream — use as <img src="/api/camera/stream"> for real-time preview.

    This is a continuous HTTP response that pushes JPEG frames using
    multipart/x-mixed-replace protocol. Supported natively by all browsers.
    """
    if not camera_mgr.connected:
        raise HTTPException(status_code=503, detail="Camera not connected")

    return StreamingResponse(
        camera_mgr.mjpeg_generator(fps=15, quality=65),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.post("/capture")
def camera_capture():
    """Capture a frame and run through inspection pipeline."""
    if not camera_mgr.connected:
        raise HTTPException(status_code=503, detail="Camera not connected")

    pil_image = camera_mgr.get_frame_pil()
    if pil_image is None:
        raise HTTPException(status_code=500, detail="Failed to capture frame")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    capture_id = f"cam_{uuid.uuid4().hex[:8]}_{timestamp}"
    capture_dir = Path("output/camera_captures")
    capture_dir.mkdir(parents=True, exist_ok=True)
    capture_path = capture_dir / f"{capture_id}.png"
    pil_image.save(capture_path)

    try:
        from services.inference_api.dependencies import app_state

        record = app_state.pipeline.inspect_image(
            image_path=capture_path,
            sample_id=capture_id,
            category="camera",
        )

        return {
            "status": "ok",
            "capture_path": str(capture_path),
            "sample_id": record.sample_id,
            "decoded": record.predicted_code,
            "decision": record.decision.value if record.decision else "UNKNOWN",
            "code_type": record.code_type,
            "latency_ms": record.latency_ms,
            "decoder_backend": record.decoder_backend,
            "confidence": record.confidence,
            "timestamp": record.timestamp.isoformat() if record.timestamp else None,
        }
    except Exception as e:
        return {
            "status": "error",
            "capture_path": str(capture_path),
            "message": str(e),
        }


# ---- Auto-Scan Routes ----

@router.post("/auto-scan/start")
def auto_scan_start():
    """Start continuous QR auto-scanning."""
    return camera_mgr.start_auto_scan()


@router.post("/auto-scan/stop")
def auto_scan_stop():
    """Stop continuous QR auto-scanning."""
    return camera_mgr.stop_auto_scan()


@router.get("/auto-scan/status")
def auto_scan_status():
    """Get auto-scan status and last detection."""
    return camera_mgr.auto_scan_status
