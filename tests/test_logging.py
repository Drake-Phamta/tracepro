"""Tests for traceability logging."""

import json
from datetime import datetime

from packages.core_types.enums import CodeType, DecodeStatus, Decision
from packages.core_types.inspection import InspectionRecord
from packages.traceability_logging.logger import InspectionLogger


class TestInspectionLogger:
    def _make_record(self, sample_id="test-001", decision=Decision.OK):
        return InspectionRecord(
            sample_id=sample_id,
            source_image_path="/tmp/nonexistent.png",
            code_type=CodeType.QR,
            decode_status=DecodeStatus.SUCCESS,
            decision=decision,
            predicted_code="HELLO",
        )

    def test_save_record(self, output_dir):
        logger = InspectionLogger(str(output_dir))
        record = self._make_record()
        path = logger.save_record(record)
        assert path.exists()
        data = json.loads(path.read_text())
        assert data["sample_id"] == "test-001"

    def test_ng_record_saved_to_ng_folder(self, output_dir):
        logger = InspectionLogger(str(output_dir))
        record = self._make_record(sample_id="ng-001", decision=Decision.NG)
        logger.save_record(record)
        ng_files = list((output_dir / "ng").glob("*.json"))
        assert len(ng_files) == 1

    def test_list_results(self, output_dir):
        logger = InspectionLogger(str(output_dir))
        logger.save_record(self._make_record("r1"))
        logger.save_record(self._make_record("r2"))
        results = logger.list_results()
        assert len(results) == 2

    def test_list_ng_results(self, output_dir):
        logger = InspectionLogger(str(output_dir))
        logger.save_record(self._make_record("ok-1", Decision.OK))
        logger.save_record(self._make_record("ng-1", Decision.NG))
        logger.save_record(self._make_record("ng-2", Decision.NG))
        ng_results = logger.list_ng_results()
        assert len(ng_results) == 2
