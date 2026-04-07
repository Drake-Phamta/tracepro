"""Ensemble decoder — 5-stage fallback for maximum read rate.

Stages:
  1. ZXing-Cpp        — fast, all formats, clean images
  2. CLAHE + ZXing     — enhanced contrast retry
  3. OpenCV WeChat QR  — CNN detector, blurry/small QR
  4. PyZBar            — multi-code, 1D fallback
  5. CLAHE + PyZBar    — last resort

Each backend is imported with graceful degradation: missing libraries
are logged as warnings and their stages are skipped at runtime.
"""

import logging
import time

import numpy as np
from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecoderInterface, DecodeResult

logger = logging.getLogger(__name__)

# ── Optional backend imports ──
_ZXING_AVAILABLE = False
try:
    import zxingcpp
    _ZXING_AVAILABLE = True
except ImportError:
    logger.warning("zxing-cpp not installed — Stage 1/2 (ZXing) disabled")

_WECHAT_AVAILABLE = False
try:
    import cv2
    # Probe WeChat QR — it's in opencv-contrib
    _test = cv2.wechat_qrcode_WeChatQRCode  # noqa: F841
    _WECHAT_AVAILABLE = True
except (ImportError, AttributeError):
    logger.warning("OpenCV WeChat QR not available — Stage 3 disabled")

_CV2_AVAILABLE = False
try:
    import cv2 as _cv2  # noqa: F811
    _CV2_AVAILABLE = True
except ImportError:
    pass

_PYZBAR_AVAILABLE = False
try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    _PYZBAR_AVAILABLE = True
except ImportError:
    logger.warning("pyzbar not installed — Stage 4/5 (PyZBar) disabled")


def _pil_to_numpy(image) -> np.ndarray:
    """Convert PIL Image to numpy BGR array for OpenCV."""
    if isinstance(image, Image.Image):
        if image.mode == "L":
            return np.array(image)
        rgb = np.array(image.convert("RGB"))
        return rgb[:, :, ::-1].copy()  # RGB→BGR
    return image


# ── Format → CodeType mapping (normalized keys for O(1) lookup) ──
_FORMAT_LOOKUP: dict[str, CodeType] = {}

_RAW_FORMAT_MAP = {
    "QRCode": CodeType.QR, "QR_CODE": CodeType.QR, "QRCODE": CodeType.QR,
    "MicroQRCode": CodeType.QR, "RMQRCode": CodeType.QR,
    "DataMatrix": CodeType.DATAMATRIX, "DATAMATRIX": CodeType.DATAMATRIX,
    "Code128": CodeType.CODE128, "CODE128": CodeType.CODE128, "CODE_128": CodeType.CODE128,
    "Code39": CodeType.CODE39, "CODE39": CodeType.CODE39, "CODE_39": CodeType.CODE39,
    "EAN-13": CodeType.EAN13, "EAN13": CodeType.EAN13, "EAN_13": CodeType.EAN13,
    "EAN-8": CodeType.BARCODE_1D, "EAN8": CodeType.BARCODE_1D,
    "UPC-A": CodeType.UPC_A, "UPCA": CodeType.UPC_A, "UPC_A": CodeType.UPC_A,
    "UPC-E": CodeType.BARCODE_1D, "UPCE": CodeType.BARCODE_1D,
    "ITF": CodeType.BARCODE_1D, "Codabar": CodeType.BARCODE_1D,
    "PDF417": CodeType.BARCODE_1D, "Aztec": CodeType.UNKNOWN,
}

# Pre-build normalized lookup table at import time (O(1) instead of O(n))
for _key, _ct in _RAW_FORMAT_MAP.items():
    _normalized = _key.upper().replace(" ", "").replace("-", "")
    _FORMAT_LOOKUP[_normalized] = _ct


def _map_format(fmt_str: str) -> CodeType:
    """Map a format name string to a CodeType via O(1) dict lookup."""
    normalized = fmt_str.upper().replace(" ", "").replace("-", "")
    result = _FORMAT_LOOKUP.get(normalized)
    if result is not None:
        return result
    # Fallback heuristic
    if "QR" in normalized:
        return CodeType.QR
    if "DATAMATRIX" in normalized or "DATA_MATRIX" in normalized:
        return CodeType.DATAMATRIX
    return CodeType.UNKNOWN


class EnsembleDecoder(DecoderInterface):
    """5-stage fallback decoder for maximum read rate.

    Each stage tries a different backend/preprocessing combo.
    Returns on first success. All backends are optional — missing
    ones are skipped transparently.

    Optimizations:
    - Lazy CLAHE: only computed when a CLAHE stage is actually reached
    - Cached CLAHE object: reused across calls instead of recreating
    - Multi-code: returns all detected codes, not just the first
    - O(1) format lookup instead of O(n) iteration
    """

    def __init__(self):
        self._wechat_detector = None  # lazy init
        # Cache CLAHE object (thread-safe: stateless after creation)
        self._clahe = None
        self._clahe_kernel = None

    def _get_clahe(self):
        """Get or create cached CLAHE + morphological kernel."""
        if not _CV2_AVAILABLE:
            return None, None
        if self._clahe is None:
            self._clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            self._clahe_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        return self._clahe, self._clahe_kernel

    def decode(self, image) -> list[DecodeResult]:
        t0 = time.perf_counter()

        # Convert to numpy once
        img_np = _pil_to_numpy(image)

        # Lazy CLAHE: only compute when needed (deferred via lambda)
        _enhanced_cache = [None]  # mutable container for closure

        def _get_enhanced():
            if _enhanced_cache[0] is None:
                _enhanced_cache[0] = self._clahe_enhance(img_np)
            return _enhanced_cache[0]

        stages = []
        if _ZXING_AVAILABLE:
            stages.append(("zxing", lambda: self._zxing(img_np)))
            stages.append(("clahe+zxing", lambda: self._zxing(_get_enhanced())))
        if _WECHAT_AVAILABLE:
            stages.append(("wechat", lambda: self._wechat(img_np)))
        if _PYZBAR_AVAILABLE:
            stages.append(("pyzbar", lambda: self._pyzbar(image)))
            stages.append(("clahe+pyzbar", lambda: self._pyzbar_np(_get_enhanced())))

        for stage_name, fn in stages:
            try:
                results = fn()
                if results:
                    elapsed_ms = (time.perf_counter() - t0) * 1000
                    for r in results:
                        r.decoder_name = stage_name
                        r.timing_ms = elapsed_ms
                    return results
            except Exception as e:
                logger.debug("Stage %s failed: %s", stage_name, e)
                continue

        elapsed_ms = (time.perf_counter() - t0) * 1000
        return [DecodeResult(
            code_type=CodeType.QR,
            decoded_value=None,
            status=DecodeStatus.FAILURE,
            timing_ms=elapsed_ms,
            decoder_name="none",
            metadata={"stages_tried": [s[0] for s in stages]},
        )]

    def _clahe_enhance(self, image: np.ndarray) -> np.ndarray:
        """Apply CLAHE contrast enhancement + morphological cleanup."""
        clahe, kernel = self._get_clahe()
        if clahe is None:
            return image
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) \
            if len(image.shape) == 3 else image
        enhanced = clahe.apply(gray)
        return cv2.morphologyEx(enhanced, cv2.MORPH_OPEN, kernel)

    def _zxing(self, image: np.ndarray) -> list[DecodeResult] | None:
        """Stage: ZXing-Cpp decode — returns all detected codes."""
        results = zxingcpp.read_barcodes(image)
        if not results:
            return None
        out = []
        for r in results:
            fmt = r.format.name if hasattr(r.format, 'name') else str(r.format)
            code_type = _map_format(fmt)
            out.append(DecodeResult(
                code_type=code_type,
                decoded_value=r.text,
                status=DecodeStatus.SUCCESS,
            ))
        return out

    def _wechat(self, image: np.ndarray) -> list[DecodeResult] | None:
        """Stage: OpenCV WeChat QR detector — returns all detected codes."""
        if self._wechat_detector is None:
            self._wechat_detector = cv2.wechat_qrcode_WeChatQRCode()
        texts, _ = self._wechat_detector.detectAndDecode(image)
        if not texts:
            return None
        out = []
        for t in texts:
            if t:
                out.append(DecodeResult(
                    code_type=CodeType.QR,
                    decoded_value=t,
                    status=DecodeStatus.SUCCESS,
                ))
        return out or None

    def _pyzbar(self, image) -> list[DecodeResult] | None:
        """Stage: PyZBar decode — returns all detected codes."""
        if isinstance(image, np.ndarray):
            image = Image.fromarray(
                image if len(image.shape) == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            )
        elif not isinstance(image, Image.Image):
            image = Image.fromarray(image)

        decoded = pyzbar_decode(image)
        if not decoded:
            return None
        out = []
        for d in decoded:
            code_type = _map_format(d.type)
            out.append(DecodeResult(
                code_type=code_type,
                decoded_value=d.data.decode("utf-8", errors="replace"),
                status=DecodeStatus.SUCCESS,
                bbox=(d.rect.left, d.rect.top, d.rect.width, d.rect.height),
            ))
        return out

    def _pyzbar_np(self, image: np.ndarray) -> list[DecodeResult] | None:
        """Stage: PyZBar on numpy (grayscale CLAHE output) — returns all detected codes."""
        pil_img = Image.fromarray(image)
        decoded = pyzbar_decode(pil_img)
        if not decoded:
            return None
        out = []
        for d in decoded:
            out.append(DecodeResult(
                code_type=CodeType.QR,
                decoded_value=d.data.decode("utf-8", errors="replace"),
                status=DecodeStatus.SUCCESS,
                bbox=(d.rect.left, d.rect.top, d.rect.width, d.rect.height),
            ))
        return out

    def supported_types(self) -> list[CodeType]:
        return [
            CodeType.QR, CodeType.DATAMATRIX,
            CodeType.CODE128, CodeType.CODE39, CodeType.EAN13,
            CodeType.UPC_A, CodeType.BARCODE_1D,
        ]
