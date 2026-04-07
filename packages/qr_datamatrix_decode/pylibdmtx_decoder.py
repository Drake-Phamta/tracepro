"""Baseline DataMatrix decoder using pylibdmtx.

Status: BASELINE — suitable for demo/scaffolding. Not production-grade.
"""

from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecoderInterface, DecodeResult

_PYLIBDMTX_AVAILABLE = False
try:
    from pylibdmtx.pylibdmtx import decode as dmtx_decode
    _PYLIBDMTX_AVAILABLE = True
except ImportError:
    pass


class PylibdmtxDecoder(DecoderInterface):
    """DataMatrix decoder using pylibdmtx.

    Falls back to a stub if pylibdmtx is not installed.
    """

    def decode(self, image) -> list[DecodeResult]:
        if not _PYLIBDMTX_AVAILABLE:
            return [DecodeResult(
                code_type=CodeType.DATAMATRIX,
                decoded_value=None,
                status=DecodeStatus.SKIPPED,
                metadata={"reason": "pylibdmtx not installed"},
            )]

        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)

        results = []
        decoded_objects = dmtx_decode(image)

        for obj in decoded_objects:
            results.append(DecodeResult(
                code_type=CodeType.DATAMATRIX,
                decoded_value=obj.data.decode("utf-8", errors="replace"),
                status=DecodeStatus.SUCCESS,
                confidence=None,
                bbox=None,  # pylibdmtx rect format differs; kept simple for now
            ))

        if not results:
            results.append(DecodeResult(
                code_type=CodeType.DATAMATRIX,
                decoded_value=None,
                status=DecodeStatus.FAILURE,
            ))

        return results

    def supported_types(self) -> list[CodeType]:
        return [CodeType.DATAMATRIX]
