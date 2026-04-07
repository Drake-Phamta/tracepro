"""Tesseract OCR backend — wraps pytesseract for text recognition.

Requires:
    - pytesseract: pip install pytesseract
    - Tesseract binary: https://github.com/UB-Mannheim/tesseract/wiki
"""

import logging

from PIL import Image

from packages.ocr_engine.interface import OCRInterface, OCRResult

logger = logging.getLogger(__name__)

# Check tesseract availability
_TESSERACT_AVAILABLE = False
try:
    import pytesseract
    # Quick probe to verify binary is accessible
    pytesseract.get_tesseract_version()
    _TESSERACT_AVAILABLE = True
except Exception:
    logger.warning(
        "pytesseract not available — install pytesseract and Tesseract binary. "
        "See: https://github.com/UB-Mannheim/tesseract/wiki"
    )


class TesseractBackend(OCRInterface):
    """Tesseract-based OCR backend.

    Args:
        lang: Tesseract language code (default: 'eng').
        psm: Page Segmentation Mode (default: 6 = single block of text).
             Common values:
               3 = fully automatic segmentation
               6 = single uniform block of text
               7 = single text line
               8 = single word
              13 = raw line (no OSD)
        char_whitelist: Optional character whitelist to restrict output.
    """

    def __init__(
        self,
        lang: str = "eng",
        psm: int = 6,
        char_whitelist: str | None = None,
    ):
        if not _TESSERACT_AVAILABLE:
            raise RuntimeError(
                "Tesseract is not available. Install pytesseract and Tesseract binary."
            )
        self.lang = lang
        self.psm = psm
        self.char_whitelist = char_whitelist

    def recognize(self, image: Image.Image) -> list[OCRResult]:
        """Recognize text using Tesseract OCR.

        Uses pytesseract.image_to_data() for detailed per-word output
        with bounding boxes and confidence scores.
        """
        # Build tesseract config string
        config_parts = [f"--psm {self.psm}"]
        if self.char_whitelist:
            config_parts.append(f"-c tessedit_char_whitelist={self.char_whitelist}")
        config = " ".join(config_parts)

        # Convert to grayscale for better OCR accuracy
        if image.mode != "L":
            gray = image.convert("L")
        else:
            gray = image

        try:
            # Get detailed data (word-level with bounding boxes)
            data = pytesseract.image_to_data(
                gray, lang=self.lang, config=config, output_type=pytesseract.Output.DICT
            )

            results = []
            n_boxes = len(data["text"])
            for i in range(n_boxes):
                text = data["text"][i].strip()
                conf = int(data["conf"][i])
                # Skip empty/low-confidence entries
                if not text or conf < 0:
                    continue

                results.append(OCRResult(
                    text=text,
                    confidence=conf / 100.0,
                    bbox=(
                        data["left"][i],
                        data["top"][i],
                        data["width"][i],
                        data["height"][i],
                    ),
                    metadata={"level": data["level"][i], "block_num": data["block_num"][i]},
                ))

            return results

        except Exception as e:
            logger.error("Tesseract OCR failed: %s", e)
            return []

    def recognize_full_text(self, image: Image.Image) -> tuple[str, float]:
        """Get the full recognized text as a single string.

        Returns:
            Tuple of (full_text, average_confidence).
        """
        results = self.recognize(image)
        if not results:
            return "", 0.0

        full_text = " ".join(r.text for r in results)
        avg_conf = sum(r.confidence for r in results) / len(results)
        return full_text, avg_conf

    def supported_languages(self) -> list[str]:
        """Return available Tesseract languages."""
        try:
            langs = pytesseract.get_languages()
            return [l for l in langs if l != "osd"]
        except Exception:
            return [self.lang]
