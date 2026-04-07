"""Customer profile configuration schema with Pydantic validation."""

from pydantic import BaseModel, Field

from packages.core_types.enums import CodeType


class ROIPreset(BaseModel):
    """Region of Interest rectangle preset."""
    x: int = 0
    y: int = 0
    width: int = 0   # 0 = full image width
    height: int = 0  # 0 = full image height


class PreprocessingConfig(BaseModel):
    """Image preprocessing options."""
    grayscale: bool = True
    resize_max_dim: int | None = 1024
    denoise: bool = False
    threshold: int | None = None
    adaptive_threshold: bool = False
    sharpen: bool = False
    deskew: bool = False
    contrast_stretch: bool = False


class DecisionRules(BaseModel):
    """Rules for making OK/NG decisions."""
    require_decode_success: bool = True
    require_gt_match: bool = False
    min_confidence: float = 0.0


class ValidationConfig(BaseModel):
    """Post-decode content validation rules.

    Applied after a successful decode to verify the decoded value
    matches expected patterns or exact values.
    """
    pattern: str | None = Field(default=None, description="Regex pattern — decoded value must fullmatch")
    expected_value: str | None = Field(default=None, description="Exact expected value (overrides pattern)")
    on_mismatch: str = Field(default="NG", description="Action on mismatch: 'NG' or 'WARN'")



class ExportConfig(BaseModel):
    """Export / MES integration options."""
    format: str = "json"
    mes_endpoint: str | None = None  # null = file-based only
    output_dir: str = "output"


class ReportingConfig(BaseModel):
    """Reporting options."""
    include_per_sample: bool = True
    include_ng_gallery: bool = True


class ArtifactSaveConfig(BaseModel):
    """Controls what artifacts are saved during inspection."""
    save_raw: bool = True
    save_crops: bool = True
    save_ng_images: bool = True


class DuplicateDetectionConfig(BaseModel):
    """Duplicate barcode detection settings."""
    enabled: bool = Field(default=False, description="Enable duplicate value detection")
    scope: str = Field(default="session", description="Detection scope: 'session'")


class OCRConfig(BaseModel):
    """OCR (Optical Character Recognition) settings."""
    enabled: bool = Field(default=False, description="Enable OCR text recognition")
    engine: str = Field(default="tesseract", description="OCR engine: 'tesseract'")
    language: str = Field(default="eng", description="Tesseract language code")
    psm: int = Field(default=6, description="Page Segmentation Mode (6=block, 7=line, 8=word)")
    char_whitelist: str | None = Field(default=None, description="Restrict chars to this set")


class GradingConfig(BaseModel):
    """Code quality grading settings (ISO/IEC 15415/15416)."""
    enabled: bool = Field(default=False, description="Enable code quality grading")
    standard: str = Field(default="iso_15415", description="Grading standard: 'iso_15415' (2D) or 'iso_15416' (1D)")
    min_acceptable_grade: str = Field(default="C", description="Minimum acceptable grade (A/B/C/D/F). NG if below.")


class CustomerProfile(BaseModel):
    """Complete customer configuration profile.

    A new customer is onboarded by creating a YAML file with these fields.
    Core business logic should never need modification — only this config.
    """

    customer_id: str = Field(..., description="Unique customer identifier")
    use_case: str = Field(default="general", description="Use-case label")
    expected_code_types: list[CodeType] = Field(
        default_factory=lambda: [CodeType.QR, CodeType.DATAMATRIX]
    )
    decoder_backend: str = Field(
        default="ensemble",
        description="Decoder backend: 'ensemble', 'enhanced', 'baseline', or 'composite'",
    )
    roi_presets: dict[str, ROIPreset] = Field(
        default_factory=lambda: {"default": ROIPreset()}
    )
    preprocessing: PreprocessingConfig = Field(default_factory=PreprocessingConfig)
    decision_rules: DecisionRules = Field(default_factory=DecisionRules)
    export: ExportConfig = Field(default_factory=ExportConfig)
    reporting: ReportingConfig = Field(default_factory=ReportingConfig)
    artifact_save: ArtifactSaveConfig = Field(default_factory=ArtifactSaveConfig)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    duplicate_detection: DuplicateDetectionConfig = Field(default_factory=DuplicateDetectionConfig)
    ocr: OCRConfig = Field(default_factory=OCRConfig)
    grading: GradingConfig = Field(default_factory=GradingConfig)

    model_config = {"json_schema_extra": {"version": "1.0.0"}}
