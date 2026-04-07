"""Code grading interface — abstract base and result types."""

from dataclasses import dataclass, field
from abc import ABC, abstractmethod

from PIL import Image

from packages.qr_datamatrix_decode.interface import DecodeResult


# Grade mapping: letter → numeric
GRADE_MAP = {"A": 4.0, "B": 3.0, "C": 2.0, "D": 1.0, "F": 0.0}
NUMERIC_TO_LETTER = {4.0: "A", 3.0: "B", 2.0: "C", 1.0: "D", 0.0: "F"}


def score_to_grade(score: float) -> str:
    """Convert a 0.0-4.0 numeric score to a letter grade."""
    if score >= 3.5:
        return "A"
    elif score >= 2.5:
        return "B"
    elif score >= 1.5:
        return "C"
    elif score >= 0.5:
        return "D"
    else:
        return "F"


@dataclass
class GradeResult:
    """Result of code quality grading."""
    overall_grade: str  # "A" | "B" | "C" | "D" | "F"
    numeric_grade: float  # 4.0 / 3.0 / 2.0 / 1.0 / 0.0
    parameters: dict[str, float] = field(default_factory=dict)
    parameter_grades: dict[str, str] = field(default_factory=dict)
    standard: str = ""  # e.g., "ISO/IEC 15415"


class GradingInterface(ABC):
    """Abstract interface for code quality grading.

    Implementations assess barcode print/scan quality per ISO/IEC standards.
    """

    @abstractmethod
    def grade(self, image: Image.Image, decode_result: DecodeResult | None = None) -> GradeResult:
        """Grade the quality of a barcode image.

        Args:
            image: PIL Image containing the barcode.
            decode_result: Optional decode result for additional context.

        Returns:
            GradeResult with overall and per-parameter grades.
        """
        ...

    @property
    def standard_name(self) -> str:
        """Return the grading standard name."""
        return self.__class__.__name__
