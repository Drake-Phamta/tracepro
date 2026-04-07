"""Tests for config_system: schema validation and YAML loading."""

import pytest
from pathlib import Path

from packages.config_system.schema import CustomerProfile, ROIPreset, PreprocessingConfig
from packages.config_system.loader import load_profile, load_all_profiles
from packages.config_system.defaults import DEFAULT_PROFILE
from packages.core_types.enums import CodeType


class TestCustomerProfile:
    def test_default_profile(self):
        assert DEFAULT_PROFILE.customer_id == "default"
        assert DEFAULT_PROFILE.use_case == "general"
        assert CodeType.QR in DEFAULT_PROFILE.expected_code_types

    def test_create_profile(self):
        profile = CustomerProfile(
            customer_id="test-co",
            use_case="testing",
            expected_code_types=[CodeType.QR],
        )
        assert profile.customer_id == "test-co"
        assert profile.preprocessing.grayscale is True  # default

    def test_roi_preset(self):
        roi = ROIPreset(x=10, y=20, width=100, height=200)
        assert roi.x == 10
        assert roi.width == 100

    def test_preprocessing_defaults(self):
        pp = PreprocessingConfig()
        assert pp.grayscale is True
        assert pp.resize_max_dim == 1024
        assert pp.denoise is False


class TestConfigLoader:
    def test_load_default_config(self, sample_configs_dir):
        profile = load_profile(sample_configs_dir / "default.yaml")
        assert profile.customer_id == "default"

    def test_load_packaging_config(self, sample_configs_dir):
        profile = load_profile(sample_configs_dir / "packaging.yaml")
        assert profile.customer_id == "acme-packaging"
        assert profile.use_case == "packaging"

    def test_load_electronics_config(self, sample_configs_dir):
        profile = load_profile(sample_configs_dir / "electronics.yaml")
        assert profile.customer_id == "circuit-electronics"
        assert profile.preprocessing.denoise is True

    def test_load_nonexistent_raises(self):
        with pytest.raises(FileNotFoundError):
            load_profile("nonexistent.yaml")

    def test_load_all_profiles(self, sample_configs_dir):
        profiles = load_all_profiles(sample_configs_dir)
        assert len(profiles) >= 3
        assert "default" in profiles
        assert "acme-packaging" in profiles
        assert "circuit-electronics" in profiles
