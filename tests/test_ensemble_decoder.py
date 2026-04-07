"""Tests for EnsembleDecoder — 7 tests covering stage selection and fallback behaviour."""

from unittest.mock import patch, MagicMock

import pytest
import numpy as np
from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus
from packages.qr_datamatrix_decode.interface import DecodeResult
from packages.qr_datamatrix_decode.ensemble import EnsembleDecoder


def _make_clean_qr_image():
    """Generate a real QR image that decoders can read."""
    import qrcode
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data("TRACE-TEST-ENSEMBLE-001")
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def _make_noise_image():
    """Generate random noise — no decodable barcode."""
    return Image.fromarray(np.random.randint(0, 255, (200, 200, 3), dtype=np.uint8))


class TestEnsembleDecoder:
    """Test the 5-stage EnsembleDecoder."""

    def test_clean_qr_decoded_by_zxing(self):
        """Clean QR should be decoded by ZXing (stage 1)."""
        decoder = EnsembleDecoder()
        img = _make_clean_qr_image()
        results = decoder.decode(img)
        assert len(results) == 1
        assert results[0].status == DecodeStatus.SUCCESS
        assert results[0].decoded_value == "TRACE-TEST-ENSEMBLE-001"
        assert results[0].decoder_name == "zxing"

    def test_clean_qr_zxing_wins_over_pyzbar(self):
        """ZXing should fire first — the result should NOT be 'pyzbar'."""
        decoder = EnsembleDecoder()
        img = _make_clean_qr_image()
        results = decoder.decode(img)
        assert results[0].status == DecodeStatus.SUCCESS
        assert results[0].decoder_name != "pyzbar"
        assert "zxing" in results[0].decoder_name

    def test_degraded_qr_decoded_by_clahe_zxing(self):
        """When stage 1 (raw zxing) fails, CLAHE+ZXing should succeed."""
        decoder = EnsembleDecoder()
        img = _make_clean_qr_image()

        original_zxing = decoder._zxing

        call_count = [0]
        def mock_zxing(image):
            call_count[0] += 1
            if call_count[0] == 1:  # First call (raw) fails
                return None
            return original_zxing(image)  # Second call (CLAHE) succeeds

        with patch.object(decoder, '_zxing', side_effect=mock_zxing):
            results = decoder.decode(img)
            assert results[0].status == DecodeStatus.SUCCESS
            assert results[0].decoder_name == "clahe+zxing"

    def test_blurry_qr_decoded_by_wechat(self):
        """When stages 1+2 fail, WeChat should decode."""
        decoder = EnsembleDecoder()
        img = _make_clean_qr_image()

        with patch.object(decoder, '_zxing', return_value=None):
            results = decoder.decode(img)
            assert results[0].status == DecodeStatus.SUCCESS
            assert results[0].decoder_name == "wechat"

    def test_fallback_to_pyzbar(self):
        """When stages 1+2+3 fail, PyZBar should decode."""
        decoder = EnsembleDecoder()
        img = _make_clean_qr_image()

        with patch.object(decoder, '_zxing', return_value=None):
            with patch.object(decoder, '_wechat', return_value=None):
                results = decoder.decode(img)
                assert results[0].status == DecodeStatus.SUCCESS
                assert results[0].decoder_name == "pyzbar"

    def test_all_stages_fail_returns_failure(self):
        """Undecodable noise should return FAILURE with decoder_name='none'."""
        decoder = EnsembleDecoder()
        img = _make_noise_image()
        results = decoder.decode(img)
        assert len(results) == 1
        assert results[0].status == DecodeStatus.FAILURE
        assert results[0].decoder_name == "none"

    def test_decoder_backend_propagated_to_result(self):
        """Any successful decode must have decoder_name set as a non-empty string."""
        decoder = EnsembleDecoder()
        img = _make_clean_qr_image()
        results = decoder.decode(img)
        assert results[0].status == DecodeStatus.SUCCESS
        assert results[0].decoder_name is not None
        assert isinstance(results[0].decoder_name, str)
        assert len(results[0].decoder_name) > 0
