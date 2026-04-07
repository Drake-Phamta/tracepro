"""Enhanced multi-pass QR decoder.

Uses multiple preprocessing strategies (threshold sweep, contrast enhancement,
morphological operations) to decode QR codes that fail under baseline single-pass.

This gives measurably better results on hard cases (blur, low contrast, glare)
without adding any external dependencies beyond PIL + pyzbar.
"""

import time

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecoderInterface, DecodeResult

_PYZBAR_AVAILABLE = False
try:
    from pyzbar.pyzbar import decode as pyzbar_decode, ZBarSymbol
    _PYZBAR_AVAILABLE = True
except ImportError:
    pass


# Preprocessing strategies for multi-pass decode
# "original" uses grayscale image directly — no copy needed
_STRATEGIES = [
    {"name": "original"},
    {"name": "high_contrast", "contrast": 2.0},
    {"name": "sharpen", "sharpen": True},
    {"name": "threshold_high", "threshold": 160},
    {"name": "threshold_low", "threshold": 100},
    {"name": "bright_boost", "brightness": 1.5, "contrast": 1.5},
    {"name": "denoise_then_sharpen", "denoise": True, "sharpen": True},
    {"name": "invert", "invert": True},
]

# Pre-build threshold LUTs to avoid per-pixel lambda overhead
_THRESHOLD_LUTS: dict[int, bytes] = {}


def _get_threshold_lut(t: int) -> bytes:
    """Get or build a cached lookup table for binary threshold."""
    if t not in _THRESHOLD_LUTS:
        _THRESHOLD_LUTS[t] = bytes([255 if p > t else 0 for p in range(256)])
    return _THRESHOLD_LUTS[t]


def _apply_strategy(gray_image: Image.Image, strategy: dict) -> Image.Image:
    """Apply a preprocessing strategy to an already-grayscale image.

    Only copies the image when mutations are actually needed.
    The 'original' strategy returns the input directly (zero-copy).
    """
    needs_mutation = any(
        k in strategy
        for k in ("brightness", "contrast", "sharpen", "denoise", "threshold", "invert")
    )
    if not needs_mutation:
        return gray_image

    img = gray_image  # defer copy until first write
    copied = False

    if "brightness" in strategy:
        img = img.convert("RGB")
        img = ImageEnhance.Brightness(img).enhance(strategy["brightness"]).convert("L")
        copied = True

    if "contrast" in strategy:
        if not copied:
            img = img.copy()
            copied = True
        work = img.convert("RGB") if img.mode == "L" else img
        img = ImageEnhance.Contrast(work).enhance(strategy["contrast"])
        if img.mode != "L":
            img = img.convert("L")

    if strategy.get("sharpen"):
        if not copied:
            img = img.copy()
            copied = True
        img = img.filter(ImageFilter.SHARPEN)

    if strategy.get("denoise"):
        if not copied:
            img = img.copy()
            copied = True
        img = img.filter(ImageFilter.MedianFilter(size=3))

    if "threshold" in strategy:
        lut = _get_threshold_lut(strategy["threshold"])
        img = img.point(lut)
        copied = True

    if strategy.get("invert"):
        if img.mode == "L":
            img = ImageOps.invert(img)
            copied = True

    return img


class EnhancedDecoder(DecoderInterface):
    """Multi-pass QR decoder with preprocessing strategies.

    Tries multiple image preprocessing strategies and returns the first
    successful decode. Falls back through all strategies before reporting failure.

    Optimizations over baseline:
    - Grayscale conversion done once upfront, not per-strategy
    - Zero-copy for 'original' strategy (most common fast path)
    - Pre-built LUT for threshold operations
    - ImageOps pre-imported (no per-call import overhead)
    """

    def __init__(self, max_strategies: int | None = None):
        self._strategies = _STRATEGIES[:max_strategies] if max_strategies else _STRATEGIES

    def decode(self, image) -> list[DecodeResult]:
        if not _PYZBAR_AVAILABLE:
            return [DecodeResult(
                code_type=CodeType.QR,
                decoded_value=None,
                status=DecodeStatus.SKIPPED,
                decoder_name="EnhancedDecoder",
                metadata={"reason": "pyzbar not installed"},
            )]

        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)

        # Convert to grayscale ONCE upfront
        gray = image.convert("L") if image.mode != "L" else image

        t0 = time.perf_counter()
        best_results: list[DecodeResult] = []

        for strategy in self._strategies:
            try:
                processed = _apply_strategy(gray, strategy)
                decoded_objects = pyzbar_decode(processed, symbols=[ZBarSymbol.QRCODE])

                if decoded_objects:
                    winning_strategy = strategy["name"]
                    for obj in decoded_objects:
                        rect = obj.rect
                        best_results.append(DecodeResult(
                            code_type=CodeType.QR,
                            decoded_value=obj.data.decode("utf-8", errors="replace"),
                            status=DecodeStatus.SUCCESS,
                            confidence=None,
                            bbox=(rect.left, rect.top, rect.width, rect.height),
                            decoder_name="EnhancedDecoder",
                            metadata={
                                "strategy": winning_strategy,
                                "strategies_tried": strategy["name"],
                            },
                        ))
                    break  # First success wins
            except Exception:
                continue

        elapsed_ms = (time.perf_counter() - t0) * 1000

        if not best_results:
            strategies_tried = [s["name"] for s in self._strategies]
            best_results.append(DecodeResult(
                code_type=CodeType.QR,
                decoded_value=None,
                status=DecodeStatus.FAILURE,
                timing_ms=elapsed_ms,
                decoder_name="EnhancedDecoder",
                metadata={"strategies_tried": strategies_tried},
            ))
        else:
            for r in best_results:
                r.timing_ms = elapsed_ms

        return best_results

    def supported_types(self) -> list[CodeType]:
        return [CodeType.QR]
