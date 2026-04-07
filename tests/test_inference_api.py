"""Tests for the full API routes (integration tests)."""

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from services.inference_api.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def synthetic_qr_bytes():
    """Generate a QR image as bytes using qrcode lib."""
    import qrcode
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data("API-TEST-001")
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestHealthEndpoint:
    def test_health(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "trace-pro"

    def test_root_serves_html(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "Trace Pro" in resp.text


class TestInspectEndpoint:
    def test_inspect_qr(self, client, synthetic_qr_bytes):
        resp = client.post("/api/inspect", files={"file": ("test.png", synthetic_qr_bytes, "image/png")})
        assert resp.status_code == 200
        data = resp.json()
        assert data["decision"] == "OK"
        assert data["predicted_code"] is not None
        assert "API-TEST-001" in data["predicted_code"]

    def test_inspect_with_sample_id(self, client, synthetic_qr_bytes):
        resp = client.post(
            "/api/inspect",
            files={"file": ("test.png", synthetic_qr_bytes, "image/png")},
            data={"sample_id": "my-test-001"},
        )
        data = resp.json()
        assert data["sample_id"] == "my-test-001"


class TestBatchEndpoint:
    def test_batch_zip(self, client, synthetic_qr_bytes):
        # Create a zip with 2 copies of the QR image
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w") as zf:
            zf.writestr("img1.png", synthetic_qr_bytes)
            zf.writestr("img2.png", synthetic_qr_bytes)
        zip_buf.seek(0)

        resp = client.post("/api/batch", files={"file": ("batch.zip", zip_buf.getvalue(), "application/zip")})
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 2
        assert data["summary"]["ok"] == 2

    def test_batch_empty_zip(self, client):
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w") as zf:
            pass  # empty zip
        zip_buf.seek(0)
        resp = client.post("/api/batch", files={"file": ("empty.zip", zip_buf.getvalue(), "application/zip")})
        data = resp.json()
        assert data["count"] == 0


class TestResultsEndpoint:
    def test_list_results(self, client):
        resp = client.get("/api/results")
        assert resp.status_code == 200

    def test_list_ng(self, client):
        resp = client.get("/api/results/ng")
        assert resp.status_code == 200


class TestConfigEndpoint:
    def test_list_profiles(self, client):
        resp = client.get("/api/config/profiles")
        assert resp.status_code == 200
        data = resp.json()
        assert "active" in data
        assert "profiles" in data
        assert len(data["profiles"]) >= 1

    def test_activate_invalid(self, client):
        resp = client.post("/api/config/profiles/nonexistent/activate")
        data = resp.json()
        assert "error" in data


class TestBenchmarkEndpoint:
    def test_benchmark_summary(self, client):
        resp = client.get("/api/benchmark/summary")
        assert resp.status_code == 200


class TestMESEndpoint:
    def test_mes_export(self, client):
        resp = client.post("/api/mes/export", json={})
        assert resp.status_code == 200
