"""Decision engine — applies pass/fail rules to decode results."""

import re

from packages.core_types.enums import DecodeStatus, Decision
from packages.config_system.schema import DecisionRules, ValidationConfig
from packages.qr_datamatrix_decode.interface import DecodeResult


def make_decision(
    decode_result: DecodeResult,
    rules: DecisionRules,
    gt_code: str | None = None,
) -> tuple[Decision, str | None]:
    """Apply decision rules to a decode result.

    Args:
        decode_result: The decode output.
        rules: Decision rules from customer profile.
        gt_code: Ground-truth code value, if available.

    Returns:
        Tuple of (Decision, failure_reason or None).
    """
    # Rule 1: Decode must succeed
    if rules.require_decode_success and decode_result.status != DecodeStatus.SUCCESS:
        return Decision.NG, f"Decode failed: {decode_result.status.value}"

    # Rule 2: Confidence threshold
    if decode_result.confidence is not None and decode_result.confidence < rules.min_confidence:
        return Decision.NG, f"Confidence {decode_result.confidence:.3f} below threshold {rules.min_confidence}"

    # Rule 3: Ground-truth match
    if rules.require_gt_match:
        if gt_code is None:
            return Decision.UNDETERMINED, "Ground-truth not available for comparison"
        if decode_result.decoded_value != gt_code:
            return Decision.NG, f"Mismatch: predicted='{decode_result.decoded_value}' gt='{gt_code}'"

    # All rules passed
    if decode_result.status == DecodeStatus.SUCCESS:
        return Decision.OK, None

    return Decision.UNDETERMINED, "No definitive decision"


def apply_validation(
    decision: Decision,
    failure_reason: str | None,
    decoded_value: str | None,
    validation: ValidationConfig,
) -> tuple[Decision, str | None, bool, str | None]:
    """Post-decode content validation.

    Runs AFTER make_decision(). Only validates if decode was successful
    (decision == OK and decoded_value is present).

    Args:
        decision: Current decision from make_decision().
        failure_reason: Current failure reason.
        decoded_value: The decoded barcode value.
        validation: Validation config from customer profile.

    Returns:
        Tuple of (decision, failure_reason, validation_warning, rule_applied).
    """
    # Skip if already NG/UNDETERMINED or no decoded value
    if decision != Decision.OK or decoded_value is None:
        return decision, failure_reason, False, None

    # Skip if no validation rules configured
    if validation.expected_value is None and validation.pattern is None:
        return decision, failure_reason, False, None

    # Check expected_value first (takes priority over pattern)
    if validation.expected_value is not None:
        rule_desc = f"expected_value='{validation.expected_value}'"
        if decoded_value != validation.expected_value:
            reason = f"Validation failed: '{decoded_value}' != expected '{validation.expected_value}'"
            if validation.on_mismatch.upper() == "WARN":
                return Decision.OK, failure_reason, True, rule_desc
            return Decision.NG, reason, False, rule_desc
        return decision, failure_reason, False, rule_desc

    # Check pattern (regex fullmatch)
    if validation.pattern is not None:
        rule_desc = f"pattern='{validation.pattern}'"
        try:
            if not re.fullmatch(validation.pattern, decoded_value):
                reason = f"Validation failed: '{decoded_value}' does not match pattern '{validation.pattern}'"
                if validation.on_mismatch.upper() == "WARN":
                    return Decision.OK, failure_reason, True, rule_desc
                return Decision.NG, reason, False, rule_desc
        except re.error:
            # Invalid regex — treat as no validation
            return decision, failure_reason, False, f"pattern='{validation.pattern}' (invalid regex)"
        return decision, failure_reason, False, rule_desc

    return decision, failure_reason, False, None
