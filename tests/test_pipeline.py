"""Tests for the inspection pipeline (end-to-end)."""

import pytest
from pathlib import Path

from packages.core_types.enums import DecodeStatus, Decision
from packages.config_system.defaults import DEFAULT_PROFILE
from services.inference_api.pipeline import InspectionPipeline


@pytest.fixture
def synthetic_qr_image(tmp_path):
    """Generate a QR image for testing using qrcode lib."""
    import qrcode
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data("TEST-PIPELINE-001")
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    img_path = tmp_path / "test_qr.png"
    img.save(img_path)
    return img_path


@pytest.fixture
def blank_image(tmp_path):
    """A blank image with no barcode."""
    from PIL import Image
    img = Image.new("RGB", (200, 200), "white")
    img_path = tmp_path / "blank.png"
    img.save(img_path)
    return img_path


class TestInspectionPipeline:
    def test_inspect_qr_image(self, synthetic_qr_image, tmp_path):
        profile = DEFAULT_PROFILE.model_copy(
            update={"export": DEFAULT_PROFILE.export.model_copy(update={"output_dir": str(tmp_path / "out")})}
        )
        pipeline = InspectionPipeline(profile)
        record = pipeline.inspect_image(synthetic_qr_image)

        assert record.decode_status == DecodeStatus.SUCCESS
        assert record.decision == Decision.OK
        assert record.predicted_code is not None
        assert "TEST-PIPELINE-001" in record.predicted_code

    def test_inspect_blank_fails(self, blank_image, tmp_path):
        profile = DEFAULT_PROFILE.model_copy(
            update={"export": DEFAULT_PROFILE.export.model_copy(update={"output_dir": str(tmp_path / "out")})}
        )
        pipeline = InspectionPipeline(profile)
        record = pipeline.inspect_image(blank_image)

        assert record.decision == Decision.NG
        assert record.predicted_code is None

    def test_batch_mixed(self, synthetic_qr_image, blank_image, tmp_path):
        profile = DEFAULT_PROFILE.model_copy(
            update={"export": DEFAULT_PROFILE.export.model_copy(update={"output_dir": str(tmp_path / "out")})}
        )
        pipeline = InspectionPipeline(profile)
        records = pipeline.inspect_batch([synthetic_qr_image, blank_image])

        assert len(records) == 2
        ok_count = sum(1 for r in records if r.decision == Decision.OK)
        ng_count = sum(1 for r in records if r.decision == Decision.NG)
        assert ok_count >= 1
        assert ng_count >= 1

    def test_inspect_nonexistent_raises(self, tmp_path):
        pipeline = InspectionPipeline()
        with pytest.raises(FileNotFoundError):
            pipeline.inspect_image(tmp_path / "nonexistent.png")

    def test_artifacts_saved(self, synthetic_qr_image, tmp_path):
        profile = DEFAULT_PROFILE.model_copy(
            update={"export": DEFAULT_PROFILE.export.model_copy(update={"output_dir": str(tmp_path / "out")})}
        )
        pipeline = InspectionPipeline(profile)
        record = pipeline.inspect_image(synthetic_qr_image)

        # Check raw image was saved
        assert record.raw_image_path is not None
        assert Path(record.raw_image_path).exists()

        # Check result JSON was saved
        result_files = list((tmp_path / "out" / "results").glob("*.json"))
        assert len(result_files) >= 1
