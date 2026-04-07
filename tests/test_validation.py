"""Unit tests for barcode content validation in the decision engine."""

import pytest

from packages.core_types.enums import Decision
from packages.config_system.schema import ValidationConfig
from packages.decision_engine.engine import apply_validation


class TestApplyValidation:
    """Tests for apply_validation() post-decode content validation."""

    def test_pattern_match_ok(self):
        """Valid decoded value matching pattern should remain OK."""
        validation = ValidationConfig(pattern=r"^TRACE-\d{4}-[A-F0-9]{8}$")
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "TRACE-0003-98EE2EFF", validation
        )
        assert decision == Decision.OK
        assert reason is None
        assert warning is False
        assert rule is not None
        assert "pattern=" in rule

    def test_pattern_mismatch_ng(self):
        """Decoded value not matching pattern should become NG."""
        validation = ValidationConfig(
            pattern=r"^TRACE-\d{4}-[A-F0-9]{8}$",
            on_mismatch="NG",
        )
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "INVALID-CODE-XYZ", validation
        )
        assert decision == Decision.NG
        assert "Validation failed" in reason
        assert "INVALID-CODE-XYZ" in reason
        assert "does not match pattern" in reason
        assert warning is False

    def test_pattern_mismatch_warn(self):
        """Mismatch with on_mismatch=WARN should keep OK but set warning."""
        validation = ValidationConfig(
            pattern=r"^TRACE-\d{4}-[A-F0-9]{8}$",
            on_mismatch="WARN",
        )
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "NOT-MATCHING", validation
        )
        assert decision == Decision.OK
        assert warning is True
        assert rule is not None

    def test_expected_value_match(self):
        """Exact expected_value match should stay OK."""
        validation = ValidationConfig(expected_value="EXACT-MATCH-123")
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "EXACT-MATCH-123", validation
        )
        assert decision == Decision.OK
        assert warning is False

    def test_expected_value_mismatch_ng(self):
        """expected_value mismatch should become NG."""
        validation = ValidationConfig(
            expected_value="EXPECTED-VAL",
            on_mismatch="NG",
        )
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "DIFFERENT-VAL", validation
        )
        assert decision == Decision.NG
        assert "Validation failed" in reason
        assert "DIFFERENT-VAL" in reason

    def test_no_validation_config(self):
        """No validation rules → behavior unchanged."""
        validation = ValidationConfig()  # all defaults, no pattern/expected
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "ANY-VALUE", validation
        )
        assert decision == Decision.OK
        assert reason is None
        assert warning is False
        assert rule is None

    def test_skip_when_already_ng(self):
        """If decision is already NG, validation should be skipped."""
        validation = ValidationConfig(pattern=r"^MATCH$")
        decision, reason, warning, rule = apply_validation(
            Decision.NG, "Decode failed: FAILURE", None, validation
        )
        assert decision == Decision.NG
        assert reason == "Decode failed: FAILURE"
        assert warning is False
        assert rule is None

    def test_skip_when_no_decoded_value(self):
        """If decoded_value is None, validation should be skipped."""
        validation = ValidationConfig(pattern=r"^MATCH$")
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, None, validation
        )
        assert decision == Decision.OK
        assert warning is False

    def test_expected_value_overrides_pattern(self):
        """When both expected_value and pattern are set, expected_value takes priority."""
        validation = ValidationConfig(
            pattern=r"^TRACE-.*$",
            expected_value="EXACT",
        )
        # Value matches pattern but NOT expected_value → should be NG
        decision, reason, warning, rule = apply_validation(
            Decision.OK, None, "TRACE-0001", validation
        )
        assert decision == Decision.NG
        assert "expected" in reason
