"""Branch strategy — defines adaptation branches and their capabilities.

Three branches:
1. barcode_core — pyzbar/enhanced decoder (rule-based calibration)
2. text_ocr — [STUB] OCR branch (requires training)
3. localization — [STUB] code localization (requires annotated data + model)
"""

from pydantic import BaseModel, Field


class BranchDefinition(BaseModel):
    """Definition of an adaptation branch."""
    name: str
    display_name: str
    type: str = "rule-based"  # rule-based | trainable
    status: str = "active"    # active | stub | experimental
    description: str = ""
    calibration_params: list[str] = Field(default_factory=list)
    requires_training: bool = False
    requires_annotations: bool = False


# Pre-defined branch registry
BRANCHES: dict[str, BranchDefinition] = {
    "barcode_core": BranchDefinition(
        name="barcode_core",
        display_name="Barcode Core (QR/DataMatrix)",
        type="rule-based",
        status="active",
        description=(
            "Primary operational path. Uses pyzbar + EnhancedDecoder with "
            "8-pass preprocessing. Calibration = preprocessing parameter "
            "grid search (threshold, contrast, denoise combos). No ML training."
        ),
        calibration_params=[
            "grayscale",
            "resize_max_dim",
            "denoise",
            "threshold",
            "contrast_factor",
            "sharpen",
        ],
        requires_training=False,
        requires_annotations=False,
    ),
    "text_ocr": BranchDefinition(
        name="text_ocr",
        display_name="Text OCR [STUB]",
        type="trainable",
        status="stub",
        description=(
            "[STUB] Future OCR branch for text recognition on industrial labels. "
            "Requires: training data with text annotations (bounding boxes + transcripts). "
            "Implementation: fine-tune a lightweight OCR model (e.g., PaddleOCR, EasyOCR)."
        ),
        calibration_params=[],
        requires_training=True,
        requires_annotations=True,
    ),
    "localization": BranchDefinition(
        name="localization",
        display_name="Code Localization [STUB]",
        type="trainable",
        status="stub",
        description=(
            "[STUB] Future code detection/localization branch for complex scenes. "
            "Requires: annotated data with bounding boxes around codes. "
            "Implementation: fine-tune a lightweight detection model (e.g., YOLOv8-nano)."
        ),
        calibration_params=[],
        requires_training=True,
        requires_annotations=True,
    ),
}


def get_branch(name: str) -> BranchDefinition | None:
    """Get a branch definition by name."""
    return BRANCHES.get(name)


def list_branches() -> list[BranchDefinition]:
    """List all available branches."""
    return list(BRANCHES.values())


def get_active_branches() -> list[BranchDefinition]:
    """List only active (non-stub) branches."""
    return [b for b in BRANCHES.values() if b.status == "active"]


def format_branch_table() -> str:
    """Format branches as a human-readable table."""
    lines = [
        f"{'Name':<18} {'Type':<14} {'Status':<12} {'Training?':<10} {'Description'}",
        "-" * 90,
    ]
    for b in BRANCHES.values():
        lines.append(
            f"{b.name:<18} {b.type:<14} {b.status:<12} "
            f"{'Yes' if b.requires_training else 'No':<10} {b.description[:50]}..."
        )
    return "\n".join(lines)
