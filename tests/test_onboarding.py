"""Tests for customer onboarding and reporting."""

import pytest
from pathlib import Path

from packages.config_system.onboarding import scaffold_customer, populate_manifest_from_images
from packages.reporting.report import (
    generate_json_report,
    generate_csv_report,
    generate_html_report,
    generate_text_summary,
)
from packages.evaluation.metrics import BenchmarkMetrics


class TestCustomerOnboarding:
    def test_scaffold_creates_files(self, tmp_path):
        created = scaffold_customer(
            "test-customer", "testing", ["QR"], base_dir=str(tmp_path)
        )

        assert (tmp_path / "configs" / "test-customer.yaml").exists()
        assert (tmp_path / "datasets" / "test-customer" / "images").exists()
        assert (tmp_path / "datasets" / "test-customer" / "manifest.yaml").exists()
        assert (tmp_path / "datasets" / "test-customer" / "README.md").exists()
        assert (tmp_path / "output" / "test-customer").exists()

    def test_scaffold_config_valid(self, tmp_path):
        import yaml
        scaffold_customer("acme", "automotive", ["QR", "DATAMATRIX"], base_dir=str(tmp_path))
        with open(tmp_path / "configs" / "acme.yaml") as f:
            data = yaml.safe_load(f)
        assert data["customer_id"] == "acme"
        assert data["use_case"] == "automotive"
        assert "QR" in data["expected_code_types"]

    def test_populate_manifest_from_images(self, tmp_path):
        # Create fake images
        images_dir = tmp_path / "images"
        images_dir.mkdir()
        for i in range(3):
            (images_dir / f"test_{i:03d}.png").write_bytes(b"fake")

        manifest_path = populate_manifest_from_images(tmp_path, code_type="QR")
        assert manifest_path.exists()

        import yaml
        with open(manifest_path) as f:
            data = yaml.safe_load(f)
        assert len(data["samples"]) == 3

    def test_populate_empty_dir(self, tmp_path):
        (tmp_path / "images").mkdir()
        manifest_path = populate_manifest_from_images(tmp_path)

        import yaml
        with open(manifest_path) as f:
            data = yaml.safe_load(f)
        assert len(data["samples"]) == 0


class TestReportGeneration:
    @pytest.fixture
    def sample_metrics(self):
        return BenchmarkMetrics(
            total_samples=10,
            decode_success=8,
            decode_failure=2,
            decode_skipped=0,
            decision_ok=7,
            decision_ng=3,
            decision_undetermined=0,
            gt_match=7,
            gt_mismatch=1,
            gt_unavailable=2,
        )

    def test_csv_report(self, sample_metrics, tmp_path):
        from packages.core_types.inspection import InspectionRecord
        records = [InspectionRecord(sample_id=f"s{i}", source_image_path=f"img_{i}.png") for i in range(3)]
        path = generate_csv_report(records, str(tmp_path))
        assert path.exists()
        content = path.read_text()
        assert "sample_id" in content  # header
        assert "s0" in content

    def test_html_report(self, sample_metrics, tmp_path):
        from packages.core_types.inspection import InspectionRecord
        records = [InspectionRecord(sample_id=f"s{i}", source_image_path=f"img_{i}.png") for i in range(3)]
        path = generate_html_report(sample_metrics, records, str(tmp_path))
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "<html" in content
        assert "Trace Pro" in content

    def test_text_summary(self, sample_metrics):
        summary = generate_text_summary(sample_metrics)
        assert "80.0%" in summary  # decode rate
        assert "BENCHMARK SUMMARY" in summary
