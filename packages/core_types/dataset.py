"""Dataset-related schemas: DatasetSample, DatasetManifest, TrainingManifest."""

from pydantic import BaseModel, Field

from packages.core_types.enums import CodeType


class DatasetSample(BaseModel):
    """One sample entry in a dataset manifest."""

    sample_id: str = Field(..., description="Unique sample identifier")
    image_path: str = Field(..., description="Relative path to sample image (relative to manifest base_path)")
    code_type: CodeType = Field(default=CodeType.UNKNOWN, description="Expected code type")
    gt_code: str | None = Field(default=None, description="Ground-truth code value")
    split: str = Field(default="test", description="Dataset split: train / val / test")
    customer_id: str = Field(default="default")
    use_case: str = Field(default="general")
    category: str | None = Field(default=None, description="Benchmark category (e.g., blur, glare, tiny)")
    difficulty: str | None = Field(default=None, description="Difficulty level: easy, medium, hard")
    surface: str | None = Field(default=None, description="Surface type: paper, metal, plastic, glass, etc.")
    lighting: str | None = Field(default=None, description="Lighting: ambient, direct, backlit, low, mixed")
    failure_reason: str | None = Field(default=None, description="Known failure reason from previous inspection")
    metadata: dict = Field(default_factory=dict)
    notes: str = Field(default="")


class DatasetManifest(BaseModel):
    """Manifest describing a dataset of samples for benchmarking or inspection."""

    name: str = Field(..., description="Dataset name")
    version: str = Field(default="1.0.0")
    description: str = Field(default="")
    base_path: str = Field(default=".", description="Base directory for resolving relative image paths")
    samples: list[DatasetSample] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)

    model_config = {"json_schema_extra": {"version": "1.0.0"}}


class SplitStats(BaseModel):
    """Distribution statistics for dataset splits."""
    train: int = 0
    val: int = 0
    test: int = 0
    total: int = 0
    gt_coverage: float = 0.0  # % of samples with ground truth


class TrainingManifest(DatasetManifest):
    """Extended manifest for training-ready datasets.

    Inherits all fields from DatasetManifest and adds
    split statistics and class distribution metadata.
    """
    split_stats: SplitStats = Field(default_factory=SplitStats)
    class_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Code type or category distribution counts",
    )
    validation_status: str = Field(
        default="pending",
        description="Dataset validation status: pending, valid, invalid",
    )
    validation_errors: list[str] = Field(default_factory=list)
