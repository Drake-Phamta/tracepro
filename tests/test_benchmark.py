"""Tests for evaluation metrics."""

from packages.core_types.enums import CodeType, DecodeStatus, Decision
from packages.core_types.inspection import InspectionRecord
from packages.evaluation.metrics import compute_metrics


class TestEvaluationMetrics:
    def _make_record(self, decode_status, decision, gt_code=None, predicted_code=None):
        return InspectionRecord(
            sample_id="test",
            source_image_path="/tmp/test.png",
            decode_status=decode_status,
            decision=decision,
            gt_code=gt_code,
            predicted_code=predicted_code,
        )

    def test_empty_records(self):
        m = compute_metrics([])
        assert m.total_samples == 0
        assert m.decode_rate == 0.0

    def test_all_success(self):
        records = [
            self._make_record(DecodeStatus.SUCCESS, Decision.OK, "A", "A"),
            self._make_record(DecodeStatus.SUCCESS, Decision.OK, "B", "B"),
        ]
        m = compute_metrics(records)
        assert m.total_samples == 2
        assert m.decode_success == 2
        assert m.decode_rate == 1.0
        assert m.accuracy == 1.0
        assert m.ok_rate == 1.0

    def test_mixed_results(self):
        records = [
            self._make_record(DecodeStatus.SUCCESS, Decision.OK, "A", "A"),
            self._make_record(DecodeStatus.FAILURE, Decision.NG),
            self._make_record(DecodeStatus.SUCCESS, Decision.NG, "X", "Y"),
        ]
        m = compute_metrics(records)
        assert m.total_samples == 3
        assert m.decode_success == 2
        assert m.decode_failure == 1
        assert m.decision_ok == 1
        assert m.decision_ng == 2
        assert m.gt_match == 1
        assert m.gt_mismatch == 1
