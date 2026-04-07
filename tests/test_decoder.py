"""Tests for the decoder interface, factory, and enhanced decoder."""

from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecodeResult
from packages.qr_datamatrix_decode.composite_decoder import CompositeDecoder
from packages.qr_datamatrix_decode.enhanced_decoder import EnhancedDecoder
from packages.qr_datamatrix_decode.factory import create_decoder


class TestDecodeResult:
    def test_create_success(self):
        r = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="HELLO",
            status=DecodeStatus.SUCCESS,
        )
        assert r.decoded_value == "HELLO"

    def test_create_failure(self):
        r = DecodeResult(
            code_type=CodeType.QR,
            decoded_value=None,
            status=DecodeStatus.FAILURE,
        )
        assert r.decoded_value is None

    def test_timing_and_decoder_name(self):
        r = DecodeResult(
            code_type=CodeType.QR,
            decoded_value="TEST",
            status=DecodeStatus.SUCCESS,
            timing_ms=42.5,
            decoder_name="EnhancedDecoder",
        )
        assert r.timing_ms == 42.5
        assert r.decoder_name == "EnhancedDecoder"


class TestCompositeDecoder:
    def test_composite_returns_results(self):
        decoder = CompositeDecoder()
        img = Image.new("RGB", (100, 100), "white")
        results = decoder.decode(img)
        assert len(results) >= 1
        assert results[0].status in (DecodeStatus.FAILURE, DecodeStatus.SKIPPED)

    def test_supported_types(self):
        decoder = CompositeDecoder()
        types = decoder.supported_types()
        assert CodeType.QR in types or CodeType.DATAMATRIX in types


class TestEnhancedDecoder:
    def test_enhanced_returns_results(self):
        decoder = EnhancedDecoder()
        img = Image.new("RGB", (100, 100), "white")
        results = decoder.decode(img)
        assert len(results) >= 1
        assert results[0].decoder_name == "EnhancedDecoder"

    def test_enhanced_has_timing(self):
        decoder = EnhancedDecoder()
        img = Image.new("RGB", (100, 100), "white")
        results = decoder.decode(img)
        assert results[0].timing_ms is not None
        assert results[0].timing_ms >= 0

    def test_enhanced_decodes_qr(self):
        """EnhancedDecoder should decode a clean QR image."""
        import qrcode
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data("ENHANCED-TEST-001")
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

        decoder = EnhancedDecoder()
        results = decoder.decode(img)
        assert any(r.status == DecodeStatus.SUCCESS for r in results)
        assert any(r.decoded_value == "ENHANCED-TEST-001" for r in results)

    def test_supported_types(self):
        decoder = EnhancedDecoder()
        assert CodeType.QR in decoder.supported_types()


class TestDecoderFactory:
    def test_create_default(self):
        """Default strategy is 'ensemble'."""
        from packages.qr_datamatrix_decode.ensemble import EnsembleDecoder
        decoder = create_decoder()
        assert isinstance(decoder, EnsembleDecoder)

    def test_create_baseline(self):
        from packages.qr_datamatrix_decode.pyzbar_decoder import PyzbarDecoder
        decoder = create_decoder(strategy="baseline")
        assert isinstance(decoder, PyzbarDecoder)

    def test_create_composite(self):
        decoder = create_decoder(strategy="composite")
        assert isinstance(decoder, CompositeDecoder)

    def test_create_qr_only(self):
        decoder = create_decoder([CodeType.QR])
        types = decoder.supported_types()
        assert CodeType.QR in types

    def test_create_all_composite(self):
        decoder = create_decoder([CodeType.QR, CodeType.DATAMATRIX], strategy="composite")
        assert isinstance(decoder, CompositeDecoder)
