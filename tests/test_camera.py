"""Tests for camera integration routes."""

import pytest
from unittest.mock import patch, MagicMock
import numpy as np
from fastapi.testclient import TestClient

from services.inference_api.main import app

client = TestClient(app)


# ---- Status endpoint ----

def test_camera_status_disconnected():
    """Camera status returns disconnected when no camera is connected."""
    client.post("/api/camera/disconnect")
    res = client.get("/api/camera/status")
    assert res.status_code == 200
    data = res.json()
    assert data["connected"] is False
    assert "auto_scan" in data


# ---- Device Detection ----

def test_camera_devices():
    """Devices endpoint returns a list (may be empty if no cameras available)."""
    res = client.get("/api/camera/devices")
    assert res.status_code == 200
    data = res.json()
    assert "devices" in data
    assert "count" in data
    assert isinstance(data["devices"], list)


# ---- Connect / Disconnect ----

@patch("services.inference_api.routes.camera.camera_mgr")
def test_camera_connect_no_device(mock_mgr):
    """Connect returns error when no camera device is available."""
    mock_mgr.connect.return_value = {
        "status": "error",
        "message": "Cannot open camera device 0. Check if a webcam is connected.",
    }
    res = client.post("/api/camera/connect?device_id=0")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "error"


@patch("services.inference_api.routes.camera.camera_mgr")
def test_camera_connect_success(mock_mgr):
    """Connect succeeds with mocked camera."""
    mock_mgr.connect.return_value = {
        "status": "connected",
        "device_id": 0,
        "resolution": "1280x720",
        "fps": 30,
    }
    res = client.post("/api/camera/connect?device_id=0")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "connected"
    assert data["resolution"] == "1280x720"


def test_camera_disconnect():
    """Disconnect always succeeds."""
    res = client.post("/api/camera/disconnect")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "disconnected"


# ---- Frame endpoint ----

def test_camera_frame_not_connected():
    """Frame endpoint returns 503 when camera is not connected."""
    client.post("/api/camera/disconnect")
    res = client.get("/api/camera/frame")
    assert res.status_code == 503


@patch("services.inference_api.routes.camera.camera_mgr")
def test_camera_frame_success(mock_mgr):
    """Frame endpoint returns JPEG when camera is connected."""
    mock_mgr.connected = True
    fake_jpeg = b'\xff\xd8\xff\xe0' + b'\x00' * 20
    mock_mgr.get_frame_jpeg.return_value = fake_jpeg
    res = client.get("/api/camera/frame")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/jpeg"


# ---- Stream endpoint ----

def test_camera_stream_not_connected():
    """Stream endpoint returns 503 when camera is not connected."""
    client.post("/api/camera/disconnect")
    res = client.get("/api/camera/stream")
    assert res.status_code == 503


# ---- Capture endpoint ----

def test_camera_capture_not_connected():
    """Capture returns 503 when camera is not connected."""
    client.post("/api/camera/disconnect")
    res = client.post("/api/camera/capture")
    assert res.status_code == 503


# ---- Auto-scan endpoints ----

def test_auto_scan_status():
    """Auto-scan status returns expected fields."""
    res = client.get("/api/camera/auto-scan/status")
    assert res.status_code == 200
    data = res.json()
    assert "running" in data
    assert "detection_count" in data

def test_auto_scan_stop():
    """Stopping auto-scan always succeeds."""
    res = client.post("/api/camera/auto-scan/stop")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "stopped"
