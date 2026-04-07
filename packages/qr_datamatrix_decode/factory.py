"""Factory for decoder creation — supports baseline, enhanced, ensemble, and strategy switching."""

from packages.core_types.enums import CodeType
from packages.qr_datamatrix_decode.interface import DecoderInterface
from packages.qr_datamatrix_decode.pyzbar_decoder import PyzbarDecoder
from packages.qr_datamatrix_decode.pylibdmtx_decoder import PylibdmtxDecoder
from packages.qr_datamatrix_decode.composite_decoder import CompositeDecoder
from packages.qr_datamatrix_decode.enhanced_decoder import EnhancedDecoder
from packages.qr_datamatrix_decode.ensemble import EnsembleDecoder


def create_decoder(
    code_types: list[CodeType] | None = None,
    strategy: str = "ensemble",
) -> DecoderInterface:
    """Create a decoder instance based on requested code types and strategy.

    Args:
        code_types: List of code types to support. None = all available.
        strategy: Decoder strategy:
            - "ensemble": 5-stage fallback with ZXing, WeChat, PyZBar (default, best accuracy)
            - "enhanced": Multi-pass preprocessing decoder (PIL + pyzbar only)
            - "baseline": Single-pass pyzbar only (fast, less robust)
            - "composite": Tries all available backends (QR + DataMatrix)

    Returns:
        A DecoderInterface implementation.
    """
    if strategy == "ensemble":
        return EnsembleDecoder()

    if strategy == "enhanced":
        return EnhancedDecoder()

    if strategy == "baseline":
        return PyzbarDecoder()

    # Composite / fallback
    if code_types is None:
        return CompositeDecoder()

    decoders: list[DecoderInterface] = []
    if CodeType.QR in code_types:
        decoders.append(PyzbarDecoder())
    if CodeType.DATAMATRIX in code_types:
        decoders.append(PylibdmtxDecoder())

    if not decoders:
        return CompositeDecoder()

    if len(decoders) == 1:
        return decoders[0]

    return CompositeDecoder(decoders)

