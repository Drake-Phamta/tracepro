"""Decoder abstraction interface.

All decoders must implement DecoderInterface.
This allows swapping baseline (pyzbar/pylibdmtx) for commercial SDKs later.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from packages.core_types.enums import CodeType, DecodeStatus


@dataclass
class DecodeResult:
    """Result of a single decode attempt."""
    code_type: CodeType
    decoded_value: str | None
    status: DecodeStatus
    confidence: float | None = None
    bbox: tuple[int, int, int, int] | None = None  # (x, y, w, h)
    timing_ms: float | None = None  # decode latency in milliseconds
    decoder_name: str | None = None  # which decoder produced this result
    metadata: dict | None = None


class DecoderInterface(ABC):
    """Abstract interface for barcode/matrix code decoders.

    Implementations:
    - PyzbarDecoder (baseline QR via pyzbar)
    - PylibdmtxDecoder (baseline DataMatrix via pylibdmtx)
    - CompositeDecoder (tries all registered decoders)

    Future: Commercial SDK adapters (Cognex, Keyence, etc.)
    """

    @abstractmethod
    def decode(self, image) -> list[DecodeResult]:
        """Decode barcodes/matrix codes from an image.

        Args:
            image: PIL Image or numpy array.

        Returns:
            List of DecodeResult, one per detected code. Empty list if none found.
        """
        ...

    @abstractmethod
    def supported_types(self) -> list[CodeType]:
        """Return the code types this decoder supports."""
        ...
