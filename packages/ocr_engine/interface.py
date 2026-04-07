"""OCR interface — abstract base class and result types."""

from dataclasses import dataclass, field
from abc import ABC, abstractmethod

from PIL import Image


@dataclass
class OCRResult:
    """Result of an OCR recognition attempt."""
    text: str
    confidence: float = 0.0
    bbox: tuple[int, int, int, int] | None = None  # (x, y, w, h)
    metadata: dict = field(default_factory=dict)


class OCRInterface(ABC):
    """Abstract interface for OCR backends.

    All OCR engines must implement this interface.
    """

    @abstractmethod
    def recognize(self, image: Image.Image) -> list[OCRResult]:
        """Recognize text in an image.

        Args:
            image: PIL Image to process.

        Returns:
            List of OCRResult objects (one per detected text region).
            Empty list if no text is detected.
        """
        ...

    @abstractmethod
    def supported_languages(self) -> list[str]:
        """Return list of supported language codes (e.g., ['eng', 'vie'])."""
        ...

    @property
    def name(self) -> str:
        """Return the name of this OCR backend."""
        return self.__class__.__name__
