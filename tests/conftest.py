"""Shared test fixtures for Trace Pro tests."""

import pytest
from pathlib import Path


@pytest.fixture
def sample_configs_dir():
    """Path to the configs directory."""
    return Path(__file__).parent.parent / "configs"


@pytest.fixture
def output_dir(tmp_path):
    """Temporary output directory for test artifacts."""
    out = tmp_path / "output"
    out.mkdir()
    return out
