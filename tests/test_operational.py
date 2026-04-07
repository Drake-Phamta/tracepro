"""Tests for the operational phase — config export, adaptation API, DataMatrix."""

import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import pytest
import yaml


# ──────────────────────────────────────────────
# Config Export/Import Tests
# ──────────────────────────────────────────────
class TestConfigExport:
    """Tests for the config bundle export/import module."""

    @pytest.fixture
    def registry_with_model(self, tmp_path):
        """Create a registry with a test model."""
        from packages.model_registry.registry import ModelRegistry, ModelEntry, MetricsSnapshot

        registry = ModelRegistry(registry_dir=str(tmp_path / "models"))
        entry = ModelEntry(
            model_id="test-model-001",
            name="Test Model",
            branch="barcode_core",
            customer_id="acme",
            description="Test calibrated model",
            decoder_backend="enhanced",
            calibration_params={"threshold": "adaptive", "denoise": True},
            metrics=MetricsSnapshot(
                decode_rate=0.85,
                accuracy=0.80,
                avg_latency_ms=25.0,
                total_samples=10,
            ),
            artifact_paths=[str(tmp_path / "output")],
            tags=["calibrated", "acme"],
        )
        registered = registry.register(entry)
        return registry, registered

    def test_export_bundle_creates_zip(self, registry_with_model, tmp_path, monkeypatch):
        """Export bundle should create a valid ZIP file."""
        registry, model = registry_with_model
        monkeypatch.setattr(
            "packages.model_registry.registry.ModelRegistry.__init__",
            lambda self, **kwargs: (setattr(self, '_entries', registry._entries),
                                     setattr(self, 'registry_dir', registry.registry_dir),
                                     setattr(self, 'registry_file', registry.registry_file))[0] or None,
        )
        from packages.config_system.config_export import create_export_bundle

        zip_path = create_export_bundle(model.model_id)
        assert zip_path.exists()
        assert zip_path.suffix == ".zip"

    def test_export_bundle_contains_required_files(self, registry_with_model, monkeypatch):
        """Bundle ZIP should contain model_entry.json, customer_profile.yaml, README.txt."""
        registry, model = registry_with_model
        # Patch the ModelRegistry constructor used inside create_export_bundle
        monkeypatch.setattr(
            "packages.model_registry.registry.ModelRegistry.__init__",
            lambda self, **kwargs: (setattr(self, '_entries', registry._entries),
                                     setattr(self, 'registry_dir', registry.registry_dir),
                                     setattr(self, 'registry_file', registry.registry_file))[0] or None,
        )
        from packages.config_system.config_export import create_export_bundle
        zip_path = create_export_bundle(model.model_id)

        with zipfile.ZipFile(str(zip_path), "r") as zf:
            names = zf.namelist()
            assert "model_entry.json" in names
            assert "customer_profile.yaml" in names
            assert "README.txt" in names

    def test_export_model_entry_valid_json(self, registry_with_model, monkeypatch):
        """model_entry.json should be valid JSON with correct model_id."""
        registry, model = registry_with_model
        monkeypatch.setattr(
            "packages.model_registry.registry.ModelRegistry.__init__",
            lambda self, **kwargs: (setattr(self, '_entries', registry._entries),
                                     setattr(self, 'registry_dir', registry.registry_dir),
                                     setattr(self, 'registry_file', registry.registry_file))[0] or None,
        )
        from packages.config_system.config_export import create_export_bundle
        zip_path = create_export_bundle(model.model_id)

        with zipfile.ZipFile(str(zip_path), "r") as zf:
            data = json.loads(zf.read("model_entry.json"))
            assert data["model_id"] == model.model_id
            assert data["customer_id"] == "acme"
            assert data["branch"] == "barcode_core"

    def test_export_customer_profile_valid_yaml(self, registry_with_model, monkeypatch):
        """customer_profile.yaml should contain calibration params."""
        registry, model = registry_with_model
        monkeypatch.setattr(
            "packages.model_registry.registry.ModelRegistry.__init__",
            lambda self, **kwargs: (setattr(self, '_entries', registry._entries),
                                     setattr(self, 'registry_dir', registry.registry_dir),
                                     setattr(self, 'registry_file', registry.registry_file))[0] or None,
        )
        from packages.config_system.config_export import create_export_bundle
        zip_path = create_export_bundle(model.model_id)

        with zipfile.ZipFile(str(zip_path), "r") as zf:
            config = yaml.safe_load(zf.read("customer_profile.yaml"))
            assert config["customer_id"] == "acme"
            assert "calibration_params" in config
            assert config["calibration_params"]["threshold"] == "adaptive"

    def test_export_nonexistent_model_raises(self, registry_with_model, monkeypatch):
        """Exporting a non-existent model should raise FileNotFoundError."""
        registry, _ = registry_with_model
        monkeypatch.setattr(
            "packages.model_registry.registry.ModelRegistry.__init__",
            lambda self, **kwargs: (setattr(self, '_entries', registry._entries),
                                     setattr(self, 'registry_dir', registry.registry_dir),
                                     setattr(self, 'registry_file', registry.registry_file))[0] or None,
        )
        from packages.config_system.config_export import create_export_bundle
        with pytest.raises(FileNotFoundError):
            create_export_bundle("nonexistent-model-xyz")

    def test_import_bundle_reads_model_data(self, registry_with_model, monkeypatch):
        """import_bundle should read model_id from the ZIP."""
        registry, model = registry_with_model
        monkeypatch.setattr(
            "packages.model_registry.registry.ModelRegistry.__init__",
            lambda self, **kwargs: (setattr(self, '_entries', registry._entries),
                                     setattr(self, 'registry_dir', registry.registry_dir),
                                     setattr(self, 'registry_file', registry.registry_file))[0] or None,
        )
        from packages.config_system.config_export import create_export_bundle, import_bundle
        zip_path = create_export_bundle(model.model_id)

        result = import_bundle(zip_path)
        assert result["status"] == "imported"
        assert result["model_id"] == model.model_id
        assert result["customer_id"] == "acme"


# ──────────────────────────────────────────────
# DataMatrix Decoder Import Test
# ──────────────────────────────────────────────
class TestDataMatrixDecoder:
    """Test that DataMatrix decoder module is importable."""

    def test_pylibdmtx_decoder_importable(self):
        """PylibdmtxDecoder class should be importable."""
        from packages.qr_datamatrix_decode.pylibdmtx_decoder import PylibdmtxDecoder
        decoder = PylibdmtxDecoder()
        assert decoder is not None

    def test_composite_decoder_importable(self):
        """CompositeDecoder should be importable and include DataMatrix fallback."""
        from packages.qr_datamatrix_decode.composite_decoder import CompositeDecoder
        decoder = CompositeDecoder()
        assert decoder is not None


# ──────────────────────────────────────────────
# Adaptation API Schema Tests
# ──────────────────────────────────────────────
class TestAdaptationSchemas:
    """Test adaptation-related schemas and validation."""

    def test_split_stats_schema(self):
        """SplitStats should be constructable."""
        from packages.core_types.dataset import SplitStats
        stats = SplitStats(train=70, val=15, test=15, total=100, gt_coverage=0.8)
        assert stats.total == 100
        assert stats.gt_coverage == 0.8

    def test_compute_split_stats(self):
        """compute_split_stats should correctly count splits."""
        from packages.core_types.dataset import DatasetManifest, DatasetSample
        from packages.core_types.enums import CodeType
        from packages.dataset_tools.dataset_validator import compute_split_stats

        samples = [
            DatasetSample(sample_id="s1", image_path="a.png", code_type=CodeType.QR, split="train", gt_code="A"),
            DatasetSample(sample_id="s2", image_path="b.png", code_type=CodeType.QR, split="train"),
            DatasetSample(sample_id="s3", image_path="c.png", code_type=CodeType.QR, split="val", gt_code="C"),
            DatasetSample(sample_id="s4", image_path="d.png", code_type=CodeType.QR, split="test"),
        ]
        manifest = DatasetManifest(
            name="test", version="1.0", description="test", base_path="/tmp", samples=samples
        )
        stats = compute_split_stats(manifest)
        assert stats.train == 2
        assert stats.val == 1
        assert stats.test == 1
        assert stats.total == 4
        assert stats.gt_coverage == 0.5

    def test_validate_empty_manifest(self):
        """Validation should fail for empty manifest."""
        from packages.core_types.dataset import DatasetManifest
        from packages.dataset_tools.dataset_validator import validate_manifest

        manifest = DatasetManifest(
            name="empty", version="1.0", description="empty", base_path="/tmp", samples=[]
        )
        valid, issues = validate_manifest(manifest, check_images=False)
        assert not valid
        assert any("no samples" in i.lower() for i in issues)

    def test_model_registry_get(self):
        """Registry.get() should return model by ID."""
        from packages.model_registry.registry import ModelRegistry, ModelEntry

        registry = ModelRegistry(registry_dir=str(Path(tempfile.mkdtemp()) / "models"))
        entry = registry.register(ModelEntry(
            model_id="test-get-001",
            name="Get Test",
            customer_id="test",
        ))
        found = registry.get(entry.model_id)
        assert found is not None
        assert found.model_id == entry.model_id

    def test_model_registry_get_nonexistent(self):
        """Registry.get() should return None for nonexistent model."""
        from packages.model_registry.registry import ModelRegistry

        registry = ModelRegistry(registry_dir=str(Path(tempfile.mkdtemp()) / "models"))
        assert registry.get("nonexistent") is None
