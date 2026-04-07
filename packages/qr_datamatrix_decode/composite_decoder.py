"""Composite decoder — tries multiple decoders and returns all results."""

from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecoderInterface, DecodeResult


class CompositeDecoder(DecoderInterface):
    """Tries all registered decoders and returns combined results.

    This is the primary decoder used by the inspection pipeline.
    """

    def __init__(self, decoders: list[DecoderInterface] | None = None):
        if decoders is None:
            from packages.qr_datamatrix_decode.pyzbar_decoder import PyzbarDecoder
            from packages.qr_datamatrix_decode.pylibdmtx_decoder import PylibdmtxDecoder
            decoders = [PyzbarDecoder(), PylibdmtxDecoder()]
        self._decoders = decoders

    def decode(self, image) -> list[DecodeResult]:
        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)

        all_results = []
        for decoder in self._decoders:
            results = decoder.decode(image)
            # Keep only successful decodes from each decoder
            successes = [r for r in results if r.decoded_value is not None]
            all_results.extend(successes)

        # If no decoder succeeded, return a single FAILURE result
        if not all_results:
            return [DecodeResult(
                code_type=CodeType.UNKNOWN,
                decoded_value=None,
                status=DecodeStatus.FAILURE,
            )]

        return all_results

    def supported_types(self) -> list[CodeType]:
        types = []
        for d in self._decoders:
            types.extend(d.supported_types())
        return list(set(types))
