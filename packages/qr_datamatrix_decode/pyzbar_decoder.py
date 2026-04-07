"""Baseline QR decoder using pyzbar.

Status: BASELINE — suitable for demo/scaffolding. Not production-grade.
"""

from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecoderInterface, DecodeResult

_PYZBAR_AVAILABLE = False
try:
    from pyzbar.pyzbar import decode as pyzbar_decode, ZBarSymbol
    _PYZBAR_AVAILABLE = True
except ImportError:
    pass


class PyzbarDecoder(DecoderInterface):
    """QR code decoder using pyzbar (zbar wrapper).

    Falls back to a stub if pyzbar is not installed.
    """

    def decode(self, image) -> list[DecodeResult]:
        if not _PYZBAR_AVAILABLE:
            return [DecodeResult(
                code_type=CodeType.QR,
                decoded_value=None,
                status=DecodeStatus.SKIPPED,
                metadata={"reason": "pyzbar not installed"},
            )]

        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)

        results = []
        decoded_objects = pyzbar_decode(image, symbols=[ZBarSymbol.QRCODE])

        for obj in decoded_objects:
            rect = obj.rect
            results.append(DecodeResult(
                code_type=CodeType.QR,
                decoded_value=obj.data.decode("utf-8", errors="replace"),
                status=DecodeStatus.SUCCESS,
                confidence=None,  # pyzbar does not provide confidence
                bbox=(rect.left, rect.top, rect.width, rect.height),
            ))

        if not results:
            results.append(DecodeResult(
                code_type=CodeType.QR,
                decoded_value=None,
                status=DecodeStatus.FAILURE,
            ))

        return results

    def supported_types(self) -> list[CodeType]:
        return [CodeType.QR]
