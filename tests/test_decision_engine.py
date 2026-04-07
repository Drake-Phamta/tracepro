"""Tests for the decision engine."""

from packages.core_types.enums import CodeType, DecodeStatus, Decision
from packages.config_system.schema import DecisionRules
from packages.qr_datamatrix_decode.interface import DecodeResult
from packages.decision_engine.engine import make_decision


class TestDecisionEngine:
    def test_ok_on_success(self):
        result = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="ABC",
            status=DecodeStatus.SUCCESS,
        )
        rules = DecisionRules(require_decode_success=True, require_gt_match=False)
        decision, reason = make_decision(result, rules)
        assert decision == Decision.OK
        assert reason is None

    def test_ng_on_decode_failure(self):
        result = DecodeResult(
            code_type=CodeType.QR,
            decoded_value=None,
            status=DecodeStatus.FAILURE,
        )
        rules = DecisionRules(require_decode_success=True)
        decision, reason = make_decision(result, rules)
        assert decision == Decision.NG
        assert "Decode failed" in reason

    def test_ng_on_gt_mismatch(self):
        result = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="ABC",
            status=DecodeStatus.SUCCESS,
        )
        rules = DecisionRules(require_gt_match=True)
        decision, reason = make_decision(result, rules, gt_code="XYZ")
        assert decision == Decision.NG
        assert "Mismatch" in reason

    def test_ok_on_gt_match(self):
        result = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="ABC",
            status=DecodeStatus.SUCCESS,
        )
        rules = DecisionRules(require_gt_match=True)
        decision, reason = make_decision(result, rules, gt_code="ABC")
        assert decision == Decision.OK

    def test_undetermined_when_no_gt(self):
        result = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="ABC",
            status=DecodeStatus.SUCCESS,
        )
        rules = DecisionRules(require_gt_match=True)
        decision, reason = make_decision(result, rules, gt_code=None)
        assert decision == Decision.UNDETERMINED

    def test_ng_on_low_confidence(self):
        result = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="ABC",
            status=DecodeStatus.SUCCESS,
            confidence=0.3,
        )
        rules = DecisionRules(min_confidence=0.5)
        decision, reason = make_decision(result, rules)
        assert decision == Decision.NG
        assert "Confidence" in reason
