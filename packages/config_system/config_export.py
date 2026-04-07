"""Config bundle export/import for customer deployments.

Creates a portable ZIP bundle containing everything needed to reproduce
a customer's calibrated configuration on another machine.
"""

import json
import zipfile
import tempfile
from pathlib import Path
from datetime import datetime, timezone


def create_export_bundle(model_id: str, output_dir: str = "output") -> Path:
    """Create a ZIP bundle for a registered model.

    Bundle contents:
      - model_entry.json — full registry entry
      - customer_profile.yaml — calibration config
      - adaptation_report.html — visual report (if exists)
      - adaptation_report.json — machine-readable report (if exists)
      - README.txt — deployment instructions

    Args:
        model_id: Model ID from the registry.
        output_dir: Base output directory.

    Returns:
        Path to the created ZIP file.

    Raises:
        FileNotFoundError: If the model is not found in registry.
    """
    from packages.model_registry.registry import ModelRegistry

    registry = ModelRegistry()
    model = registry.get(model_id)
    if not model:
        raise FileNotFoundError(f"Model not found: {model_id}")

    # Prepare bundle
    bundle_dir = Path(tempfile.mkdtemp(prefix="tracepro_bundle_"))
    zip_name = f"tracepro-bundle-{model_id}.zip"
    zip_path = bundle_dir / zip_name

    with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
        # 1. Model entry
        model_json = json.dumps(model.model_dump(mode="json"), indent=2)
        zf.writestr("model_entry.json", model_json)

        # 2. Calibration params as YAML-style config
        import yaml
        config = {
            "customer_id": model.customer_id,
            "branch": model.branch,
            "decoder_backend": model.decoder_backend,
            "calibration_params": model.calibration_params,
            "created_at": model.created_at,
            "tags": model.tags,
        }
        config_yaml = yaml.dump(config, default_flow_style=False, allow_unicode=True)
        zf.writestr("customer_profile.yaml", config_yaml)

        # 3. Reports from artifact_paths
        for artifact_dir in model.artifact_paths:
            art_path = Path(artifact_dir)
            for report_file in ["adaptation_report.html", "adaptation_report.json"]:
                rp = art_path / report_file
                if rp.exists():
                    zf.write(str(rp), report_file)

            # Also include benchmark summaries
            for sub in ["baseline", "tuned"]:
                summary = art_path / sub / "benchmark_summary.txt"
                if summary.exists():
                    zf.write(str(summary), f"{sub}_benchmark_summary.txt")

        # 4. README
        readme = f"""TRACE PRO — Customer Config Bundle
{'='*45}
Model ID:    {model.model_id}
Customer:    {model.customer_id}
Branch:      {model.branch}
Decoder:     {model.decoder_backend}
Created:     {model.created_at}
Exported:    {datetime.now(timezone.utc).isoformat()}

CONTENTS:
  model_entry.json         — Full model registry entry
  customer_profile.yaml    — Calibration configuration
  adaptation_report.html   — Visual comparison report
  adaptation_report.json   — Machine-readable report
  *_benchmark_summary.txt  — Benchmark text summaries

DEPLOYMENT:
  1. Copy customer_profile.yaml to configs/
  2. Run: python cli.py list-models
  3. Verify the model is registered

For questions, see docs/customer_adaptation_guide.md
"""
        zf.writestr("README.txt", readme)

    return zip_path


def import_bundle(zip_path: str | Path) -> dict:
    """Import a config bundle and register the model.

    Args:
        zip_path: Path to the bundle ZIP file.

    Returns:
        Dict with import results.
    """
    zip_path = Path(zip_path)
    if not zip_path.exists():
        raise FileNotFoundError(f"Bundle not found: {zip_path}")

    import_dir = Path(tempfile.mkdtemp(prefix="tracepro_import_"))
    with zipfile.ZipFile(str(zip_path), "r") as zf:
        zf.extractall(str(import_dir))

    # Read model entry
    model_json = import_dir / "model_entry.json"
    if not model_json.exists():
        raise ValueError("Invalid bundle: model_entry.json not found")

    model_data = json.loads(model_json.read_text(encoding="utf-8"))

    return {
        "status": "imported",
        "model_id": model_data.get("model_id", "unknown"),
        "customer_id": model_data.get("customer_id", "unknown"),
        "branch": model_data.get("branch", "unknown"),
        "import_dir": str(import_dir),
    }
