"""Inspection record schema — the normalized output of every inspection."""

from datetime import datetime, timezone
from pydantic import BaseModel, Field

from packages.core_types.enums import CodeType, DecodeStatus, Decision


class InspectionRecord(BaseModel):
    """Normalized inspection result produced by the inspection pipeline.

    Every single-image inspection produces one InspectionRecord.
    Records are persisted as JSON for audit and review.
    """

    sample_id: str = Field(..., description="Unique identifier for the inspected sample")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    customer_id: str = Field(default="default", description="Customer profile identifier")
    use_case: str = Field(default="general", description="Use-case label (e.g. packaging, electronics)")
    station_id: str = Field(default="demo-station-01", description="Station identifier")
    line_id: str = Field(default="demo-line-01", description="Production line identifier")

    source_image_path: str = Field(..., description="Path to the original source image")
    raw_image_path: str | None = Field(default=None, description="Path to the saved raw copy")
    crop_paths: list[str] = Field(default_factory=list, description="Paths to ROI crop images")

    code_type: CodeType = Field(default=CodeType.UNKNOWN, description="Detected or assumed code type")
    gt_code: str | None = Field(default=None, description="Ground-truth code value if available")
    predicted_code: str | None = Field(default=None, description="Decoded code value")
    decode_status: DecodeStatus = Field(default=DecodeStatus.SKIPPED, description="Decode attempt result")
    decision: Decision = Field(default=Decision.UNDETERMINED, description="OK / NG / UNDETERMINED")
    failure_reason: str | None = Field(default=None, description="Reason for NG decision if applicable")
    confidence: float | None = Field(default=None, description="Decoder confidence score if available")
    latency_ms: float | None = Field(default=None, description="Pipeline decode latency in milliseconds")
    category: str | None = Field(default=None, description="Benchmark category tag (e.g., blur, glare, tiny)")

    validation_warning: bool = Field(default=False, description="True if validation matched with on_mismatch=WARN")
    validation_rule_applied: str | None = Field(default=None, description="Description of the validation rule that was applied")
    duplicate_of: str | None = Field(default=None, description="Sample ID of the first occurrence if this is a duplicate")
    decoder_backend: str | None = Field(default=None, description="Specific decoder stage that produced the result (e.g. zxing, clahe+zxing, wechat)")

    # OCR fields
    ocr_text: str | None = Field(default=None, description="OCR-recognized text (if OCR enabled)")
    ocr_confidence: float | None = Field(default=None, description="Average OCR confidence score")

    # Code grading fields (ISO/IEC 15415/15416)
    quality_grade: str | None = Field(default=None, description="Overall quality grade: A/B/C/D/F")
    quality_grade_numeric: float | None = Field(default=None, description="Numeric grade: 4.0/3.0/2.0/1.0/0.0")
    grade_parameters: dict | None = Field(default=None, description="Per-parameter grading breakdown")

    metadata: dict = Field(default_factory=dict, description="Arbitrary extra metadata")

    model_config = {"json_schema_extra": {"version": "1.0.0"}}
