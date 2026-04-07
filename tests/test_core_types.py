"""Tests for core_types schemas."""

from datetime import datetime

from packages.core_types.enums import CodeType, DecodeStatus, Decision
from packages.core_types.inspection import InspectionRecord
from packages.core_types.dataset import DatasetSample, DatasetManifest


class TestEnums:
    def test_code_type_values(self):
        assert CodeType.QR.value == "QR"
        assert CodeType.DATAMATRIX.value == "DATAMATRIX"
        assert CodeType.UNKNOWN.value == "UNKNOWN"

    def test_decode_status_values(self):
        assert DecodeStatus.SUCCESS.value == "SUCCESS"
        assert DecodeStatus.FAILURE.value == "FAILURE"

    def test_decision_values(self):
        assert Decision.OK.value == "OK"
        assert Decision.NG.value == "NG"
        assert Decision.UNDETERMINED.value == "UNDETERMINED"


class TestInspectionRecord:
    def test_create_minimal(self):
        record = InspectionRecord(
            sample_id="test-001",
            source_image_path="/tmp/test.png",
        )
        assert record.sample_id == "test-001"
        assert record.customer_id == "default"
        assert record.decision == Decision.UNDETERMINED
        assert record.decode_status == DecodeStatus.SKIPPED

    def test_create_full(self):
        record = InspectionRecord(
            sample_id="test-002",
            timestamp=datetime(2025, 1, 1, 12, 0, 0),
            customer_id="acme",
            use_case="packaging",
            station_id="station-a",
            line_id="line-1",
            source_image_path="/data/img.png",
            raw_image_path="/data/raw.png",
            crop_paths=["/data/crop1.png"],
            code_type=CodeType.QR,
            gt_code="HELLO",
            predicted_code="HELLO",
            decode_status=DecodeStatus.SUCCESS,
            decision=Decision.OK,
            confidence=0.99,
            metadata={"extra": "data"},
        )
        assert record.decision == Decision.OK
        assert record.predicted_code == "HELLO"

    def test_json_round_trip(self):
        record = InspectionRecord(
            sample_id="test-003",
            source_image_path="/tmp/img.png",
            code_type=CodeType.DATAMATRIX,
            decode_status=DecodeStatus.FAILURE,
            decision=Decision.NG,
            failure_reason="Could not decode",
        )
        json_str = record.model_dump_json()
        restored = InspectionRecord.model_validate_json(json_str)
        assert restored.sample_id == record.sample_id
        assert restored.decision == Decision.NG


class TestDatasetSchemas:
    def test_dataset_sample(self):
        sample = DatasetSample(
            sample_id="s-001",
            image_path="images/001.png",
            gt_code="ABC123",
        )
        assert sample.split == "test"
        assert sample.code_type == CodeType.UNKNOWN

    def test_dataset_manifest(self):
        manifest = DatasetManifest(
            name="test-dataset",
            samples=[
                DatasetSample(sample_id="s-001", image_path="img/001.png"),
                DatasetSample(sample_id="s-002", image_path="img/002.png"),
            ],
        )
        assert len(manifest.samples) == 2
        assert manifest.version == "1.0.0"
