"""Tests for customer adaptation subsystem.

Covers:
- Dataset validator
- Model registry CRUD
- Experiment save/load
- Branch config
- Calibrator smoke test
- Before/after comparison
"""

import tempfile
import shutil
from pathlib import Path

import pytest
import yaml

from packages.core_types.enums import CodeType, DecodeStatus, Decision
from packages.core_types.dataset import DatasetSample, DatasetManifest, SplitStats, TrainingManifest


# ==============================================================
# Dataset Validator Tests
# ==============================================================
class TestDatasetValidator:
    def _make_manifest(self, n=10, gt_coverage=1.0, split="test"):
        """Helper: create a manifest with n samples."""
        samples = []
        for i in range(n):
            gt = f"CODE-{i:04d}" if (i / n) < gt_coverage else None
            samples.append(DatasetSample(
                sample_id=f"s{i:04d}",
                image_path=f"images/img_{i:04d}.png",
                code_type=CodeType.QR,
                gt_code=gt,
                split=split,
            ))
        return DatasetManifest(
            name="test-ds",
            version="1.0.0",
            base_path=".",
            samples=samples,
        )

    def test_validate_empty(self):
        from packages.dataset_tools.dataset_validator import validate_manifest
        m = DatasetManifest(name="empty", samples=[])
        is_valid, issues = validate_manifest(m, check_images=False)
        assert not is_valid
        assert any("no samples" in e.lower() for e in issues)

    def test_validate_duplicate_ids(self):
        from packages.dataset_tools.dataset_validator import validate_manifest
        samples = [
            DatasetSample(sample_id="dup", image_path="a.png"),
            DatasetSample(sample_id="dup", image_path="b.png"),
        ]
        m = DatasetManifest(name="dup-test", samples=samples)
        is_valid, issues = validate_manifest(m, check_images=False)
        assert not is_valid
        assert any("duplicate" in e.lower() for e in issues)

    def test_validate_good_manifest(self):
        from packages.dataset_tools.dataset_validator import validate_manifest
        m = self._make_manifest(5, gt_coverage=1.0)
        is_valid, issues = validate_manifest(m, check_images=False)
        assert is_valid  # No errors (warnings about splits are OK)

    def test_compute_split_stats(self):
        from packages.dataset_tools.dataset_validator import compute_split_stats
        m = self._make_manifest(10)
        stats = compute_split_stats(m)
        assert stats.total == 10
        assert stats.test == 10
        assert stats.train == 0
        assert stats.gt_coverage == 1.0

    def test_suggest_splits(self):
        from packages.dataset_tools.dataset_validator import suggest_splits, compute_split_stats
        m = self._make_manifest(20)
        m2 = suggest_splits(m, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15)
        stats = compute_split_stats(m2)
        assert stats.train > 0
        assert stats.val > 0
        assert stats.test > 0
        assert stats.train + stats.val + stats.test == 20

    def test_to_training_manifest(self):
        from packages.dataset_tools.dataset_validator import to_training_manifest
        m = self._make_manifest(10)
        tm = to_training_manifest(m)
        assert isinstance(tm, TrainingManifest)
        assert tm.split_stats.total == 10
        assert "QR" in tm.class_distribution

    def test_format_validation_report(self):
        from packages.dataset_tools.dataset_validator import format_validation_report
        m = self._make_manifest(5)
        report = format_validation_report(m)
        assert "VALIDATION REPORT" in report
        assert "5" in report


# ==============================================================
# Model Registry Tests
# ==============================================================
class TestModelRegistry:
    def test_registry_creates_baseline(self):
        from packages.model_registry.registry import ModelRegistry
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = ModelRegistry(tmpdir)
            models = reg.list_models()
            assert len(models) == 1
            assert "baseline" in models[0].tags

    def test_register_and_get(self):
        from packages.model_registry.registry import ModelRegistry, ModelEntry, MetricsSnapshot
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = ModelRegistry(tmpdir)
            entry = ModelEntry(
                model_id="test-model-1",
                name="Test Model",
                branch="barcode_core",
                customer_id="acme",
                metrics=MetricsSnapshot(decode_rate=0.95, accuracy=0.92),
                tags=["calibrated", "acme"],
            )
            reg.register(entry)
            assert len(reg.list_models()) == 2  # baseline + test
            got = reg.get("test-model-1")
            assert got is not None
            assert got.name == "Test Model"
            assert got.metrics.decode_rate == 0.95

    def test_get_latest(self):
        from packages.model_registry.registry import ModelRegistry, ModelEntry
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = ModelRegistry(tmpdir)
            reg.register(ModelEntry(name="v1", branch="barcode_core", customer_id="acme"))
            reg.register(ModelEntry(name="v2", branch="barcode_core", customer_id="acme"))
            latest = reg.get_latest(branch="barcode_core", customer_id="acme")
            assert latest is not None
            assert latest.name == "v2"

    def test_compare(self):
        from packages.model_registry.registry import ModelRegistry, ModelEntry, MetricsSnapshot
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = ModelRegistry(tmpdir)
            a = reg.register(ModelEntry(
                model_id="a", metrics=MetricsSnapshot(decode_rate=0.8),
            ))
            b = reg.register(ModelEntry(
                model_id="b", metrics=MetricsSnapshot(decode_rate=0.95),
            ))
            cmp = reg.compare("a", "b")
            assert cmp["decode_rate_delta"] == pytest.approx(0.15)

    def test_format_table(self):
        from packages.model_registry.registry import ModelRegistry
        with tempfile.TemporaryDirectory() as tmpdir:
            reg = ModelRegistry(tmpdir)
            table = reg.format_table()
            assert "baseline" in table.lower()

    def test_persistence(self):
        from packages.model_registry.registry import ModelRegistry, ModelEntry
        with tempfile.TemporaryDirectory() as tmpdir:
            reg1 = ModelRegistry(tmpdir)
            reg1.register(ModelEntry(name="persist-test", customer_id="test"))
            # Reload
            reg2 = ModelRegistry(tmpdir)
            assert len(reg2.list_models()) == 2


# ==============================================================
# Experiment Tests
# ==============================================================
class TestExperiment:
    def test_save_and_load(self):
        from packages.model_registry.experiment import (
            ExperimentConfig, ExperimentResult, save_experiment, load_experiment,
        )
        from packages.model_registry.registry import MetricsSnapshot
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ExperimentConfig(
                experiment_id="exp-test-001",
                branch="barcode_core",
                customer_id="acme",
            )
            result = ExperimentResult(
                config=config,
                before_metrics=MetricsSnapshot(decode_rate=0.80),
                after_metrics=MetricsSnapshot(decode_rate=0.92),
                status="completed",
            )
            save_experiment(result, tmpdir)
            loaded = load_experiment("exp-test-001", tmpdir)
            assert loaded is not None
            assert loaded.config.customer_id == "acme"
            assert loaded.after_metrics.decode_rate == 0.92

    def test_list_experiments(self):
        from packages.model_registry.experiment import (
            ExperimentConfig, ExperimentResult, save_experiment, list_experiments,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            for i in range(3):
                save_experiment(ExperimentResult(
                    config=ExperimentConfig(experiment_id=f"exp-{i:04d}"),
                    status="completed",
                ), tmpdir)
            exps = list_experiments(tmpdir)
            assert len(exps) == 3


# ==============================================================
# Branch Config Tests
# ==============================================================
class TestBranchConfig:
    def test_list_branches(self):
        from services.adaptation_service.branch_config import list_branches
        branches = list_branches()
        assert len(branches) == 3
        names = [b.name for b in branches]
        assert "barcode_core" in names
        assert "text_ocr" in names
        assert "localization" in names

    def test_get_branch(self):
        from services.adaptation_service.branch_config import get_branch
        bc = get_branch("barcode_core")
        assert bc is not None
        assert bc.status == "active"
        assert not bc.requires_training

    def test_stubs_require_training(self):
        from services.adaptation_service.branch_config import get_branch
        ocr = get_branch("text_ocr")
        loc = get_branch("localization")
        assert ocr.status == "stub"
        assert ocr.requires_training
        assert loc.requires_training

    def test_format_table(self):
        from services.adaptation_service.branch_config import format_branch_table
        table = format_branch_table()
        assert "barcode_core" in table
        assert "stub" in table.lower()


# ==============================================================
# Calibrator Tests
# ==============================================================
class TestCalibrator:
    def test_smoke_test_calibrator(self):
        from services.adaptation_service.calibrator import SmokeTestCalibrator
        cal = SmokeTestCalibrator()
        result = cal.calibrate(DatasetManifest(name="dummy"))
        assert result.best_decode_rate > 0
        assert "SMOKE TEST" in result.notes

    def test_trainable_calibrator_stub(self):
        from services.adaptation_service.calibrator import TrainableCalibrator
        cal = TrainableCalibrator()
        result = cal.calibrate(DatasetManifest(name="dummy"))
        assert "STUB" in result.notes


# ==============================================================
# Comparison Tests
# ==============================================================
class TestComparison:
    def test_compare_benchmarks(self):
        from packages.evaluation.comparison import compare_benchmarks
        from packages.evaluation.metrics import BenchmarkMetrics

        baseline = BenchmarkMetrics(
            total_samples=10, decode_success=7, decode_failure=3,
            decision_ok=7, decision_ng=3,
            gt_match=7, gt_mismatch=3,
            avg_latency_ms=10.0, p95_latency_ms=25.0,
        )
        tuned = BenchmarkMetrics(
            total_samples=10, decode_success=9, decode_failure=1,
            decision_ok=9, decision_ng=1,
            gt_match=9, gt_mismatch=1,
            avg_latency_ms=8.0, p95_latency_ms=20.0,
        )
        result = compare_benchmarks(baseline, tuned)
        assert result["decode_rate_delta"] == pytest.approx(0.2)
        assert result["accuracy_delta"] == pytest.approx(0.2)
        assert result["latency_delta_ms"] < 0  # Latency improved

    def test_format_comparison_text(self):
        from packages.evaluation.comparison import compare_benchmarks, format_comparison_text
        from packages.evaluation.metrics import BenchmarkMetrics

        b = BenchmarkMetrics(total_samples=10, decode_success=8, decode_failure=2,
                             gt_match=8, gt_mismatch=2)
        t = BenchmarkMetrics(total_samples=10, decode_success=9, decode_failure=1,
                             gt_match=9, gt_mismatch=1)
        cmp = compare_benchmarks(b, t)
        text = format_comparison_text(cmp)
        assert "COMPARISON" in text


# ==============================================================
# Dataset Schema Tests
# ==============================================================
class TestTrainingSchemas:
    def test_extended_sample_fields(self):
        s = DatasetSample(
            sample_id="ext-001",
            image_path="img.png",
            surface="metal",
            lighting="low",
            failure_reason="glare obstruction",
        )
        assert s.surface == "metal"
        assert s.lighting == "low"
        assert s.failure_reason == "glare obstruction"

    def test_training_manifest(self):
        tm = TrainingManifest(
            name="train-ds",
            split_stats=SplitStats(train=70, val=15, test=15, total=100, gt_coverage=0.95),
            class_distribution={"QR": 80, "DATAMATRIX": 20},
            validation_status="valid",
        )
        assert tm.split_stats.train == 70
        assert tm.validation_status == "valid"
        assert "QR" in tm.class_distribution
