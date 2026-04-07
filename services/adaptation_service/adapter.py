"""Customer adaptation orchestrator — end-to-end workflow.

Workflow:
  1. Import customer dataset → validate → normalize
  2. Suggest closest profile
  3. Run baseline benchmark
  4. Run calibration (branch-specific)
  5. Run post-calibration benchmark
  6. Compare before/after
  7. Register tuned model
  8. Generate adaptation report
"""

from datetime import datetime, timezone
from pathlib import Path
from copy import deepcopy

from packages.core_types.dataset import DatasetManifest
from packages.config_system.schema import CustomerProfile
from packages.config_system.defaults import DEFAULT_PROFILE
from packages.config_system.loader import load_all_profiles
from packages.dataset_tools.loader import load_manifest
from packages.dataset_tools.dataset_validator import (
    validate_manifest,
    suggest_splits,
    to_training_manifest,
    format_validation_report,
)
from packages.evaluation.metrics import BenchmarkMetrics, compute_metrics
from packages.evaluation.comparison import compare_benchmarks, generate_adaptation_report
from packages.model_registry.registry import ModelRegistry, ModelEntry, MetricsSnapshot
from packages.model_registry.experiment import (
    ExperimentConfig,
    ExperimentResult,
    save_experiment,
)
from services.adaptation_service.branch_config import get_branch, BRANCHES
from services.adaptation_service.calibrator import (
    BarcodeCalibrator,
    TrainableCalibrator,
    SmokeTestCalibrator,
    CalibrationResult,
)
from services.benchmark_service.runner import run_benchmark


def run_adaptation(
    manifest_path: str | Path,
    customer_id: str = "",
    branch: str = "barcode_core",
    output_dir: str = "output/adaptation",
    smoke_test: bool = False,
) -> dict:
    """Run the full customer adaptation workflow.

    Steps:
      1. Load & validate dataset
      2. Suggest profile
      3. Baseline benchmark
      4. Calibrate (branch-specific)
      5. Post-calibration benchmark
      6. Compare & register
      7. Generate report

    Args:
        manifest_path: Path to customer dataset manifest.
        customer_id: Customer identifier. Auto-derived if empty.
        branch: Adaptation branch (barcode_core, text_ocr, localization).
        output_dir: Output directory for reports.
        smoke_test: If True, use SmokeTestCalibrator instead of real calibration.

    Returns:
        Dict with adaptation results and paths.
    """
    manifest_path = Path(manifest_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # ── Step 1: Load & Validate ──
    print(f"\n  [1/7] Loading dataset: {manifest_path}")
    manifest = load_manifest(manifest_path)
    customer_id = customer_id or manifest.name

    print(f"  [1/7] Validating dataset...")
    is_valid, issues = validate_manifest(manifest)
    report_text = format_validation_report(manifest)
    print(report_text)

    if not is_valid:
        print("  [!] Dataset has validation errors but continuing with available samples")

    # Auto-split if needed
    training_manifest = to_training_manifest(manifest)
    if training_manifest.split_stats.train == 0 and len(manifest.samples) > 5:
        print(f"  [1/7] Auto-assigning train/val/test splits...")
        manifest = suggest_splits(manifest)

    # ── Step 2: Suggest Profile ──
    print(f"\n  [2/7] Suggesting profile for {customer_id}...")
    profile = _suggest_profile(customer_id, manifest)
    print(f"  Profile: {profile.customer_id} (decoder: {profile.decoder_backend})")

    # ── Step 3: Baseline Benchmark ──
    print(f"\n  [3/7] Running baseline benchmark...")
    baseline_dir = str(output_dir / "baseline")
    baseline_metrics, baseline_records = run_benchmark(
        manifest_path, profile=profile, output_dir=baseline_dir,
    )
    print(f"  Baseline: decode={baseline_metrics.decode_rate:.1%}, "
          f"accuracy={baseline_metrics.accuracy:.1%}, "
          f"latency={baseline_metrics.avg_latency_ms:.1f}ms")

    # ── Step 4: Calibrate ──
    branch_def = get_branch(branch)
    if not branch_def:
        print(f"  [X] Unknown branch: {branch}. Available: {list(BRANCHES.keys())}")
        return {"error": f"Unknown branch: {branch}"}

    print(f"\n  [4/7] Calibrating: {branch_def.display_name}...")

    if smoke_test:
        calibrator = SmokeTestCalibrator()
        cal_result = calibrator.calibrate(manifest)
    elif branch_def.status == "stub":
        print(f"  [!] Branch '{branch}' is a stub -- skipping real calibration")
        calibrator = TrainableCalibrator()
        cal_result = calibrator.calibrate(manifest)
    else:
        calibrator = BarcodeCalibrator()
        cal_result = calibrator.calibrate(manifest)

    print(f"  Best params: {cal_result.best_params}")
    print(f"  Improvement: {cal_result.improvement:+.1%} "
          f"(baseline={cal_result.baseline_decode_rate:.1%} → "
          f"tuned={cal_result.best_decode_rate:.1%})")
    print(f"  Elapsed: {cal_result.elapsed_seconds:.1f}s")

    # ── Step 5: Post-Calibration Benchmark ──
    print(f"\n  [5/7] Running post-calibration benchmark...")

    # Apply best params to profile
    tuned_profile = _apply_calibration(profile, cal_result.best_params)
    tuned_dir = str(output_dir / "tuned")
    tuned_metrics, tuned_records = run_benchmark(
        manifest_path, profile=tuned_profile, output_dir=tuned_dir,
    )
    print(f"  Tuned: decode={tuned_metrics.decode_rate:.1%}, "
          f"accuracy={tuned_metrics.accuracy:.1%}, "
          f"latency={tuned_metrics.avg_latency_ms:.1f}ms")

    # ── Step 6: Compare & Register ──
    print(f"\n  [6/7] Comparing before/after and registering model...")
    comparison = compare_benchmarks(baseline_metrics, tuned_metrics)

    # Register tuned model
    registry = ModelRegistry()
    baseline_snapshot = _metrics_to_snapshot(baseline_metrics)
    tuned_snapshot = _metrics_to_snapshot(tuned_metrics)

    tuned_entry = ModelEntry(
        name=f"{customer_id}-calibrated",
        branch=branch,
        customer_id=customer_id,
        description=f"Calibrated for {customer_id}. Best params: {cal_result.best_params}",
        decoder_backend=tuned_profile.decoder_backend,
        calibration_params=cal_result.best_params,
        metrics=tuned_snapshot,
        artifact_paths=[str(output_dir)],
        tags=["calibrated", customer_id],
    )
    tuned_entry = registry.register(tuned_entry)

    # Save experiment
    experiment = ExperimentResult(
        config=ExperimentConfig(
            branch=branch,
            customer_id=customer_id,
            dataset_name=manifest.name,
            dataset_version=manifest.version,
            training_config=cal_result.best_params,
            decoder_backend=tuned_profile.decoder_backend,
        ),
        baseline_model_id=registry.get_baseline(branch).model_id if registry.get_baseline(branch) else "",
        tuned_model_id=tuned_entry.model_id,
        before_metrics=baseline_snapshot,
        after_metrics=tuned_snapshot,
        improvement=comparison,
        status="completed",
        completed_at=datetime.now(timezone.utc).isoformat(),
        artifact_paths=[str(output_dir)],
    )
    exp_path = save_experiment(experiment)
    print(f"  Model registered: {tuned_entry.model_id}")
    print(f"  Experiment saved: {exp_path}")

    # ── Step 7: Generate Report ──
    print(f"\n  [7/7] Generating adaptation report...")
    report_path = generate_adaptation_report(
        customer_id=customer_id,
        branch=branch,
        baseline_metrics=baseline_metrics,
        tuned_metrics=tuned_metrics,
        calibration_result=cal_result,
        comparison=comparison,
        output_dir=str(output_dir),
    )
    print(f"  Report: {report_path}")

    print(f"\n{'='*60}")
    print(f"  ADAPTATION COMPLETE — {customer_id}")
    print(f"{'='*60}")
    print(f"  Branch:       {branch}")
    print(f"  Baseline:     {baseline_metrics.decode_rate:.1%} decode, "
          f"{baseline_metrics.accuracy:.1%} accuracy")
    print(f"  Tuned:        {tuned_metrics.decode_rate:.1%} decode, "
          f"{tuned_metrics.accuracy:.1%} accuracy")
    print(f"  Improvement:  {comparison.get('decode_rate_delta', 0):+.1%} decode rate")
    print(f"  Model ID:     {tuned_entry.model_id}")
    print(f"  Report:       {report_path}")
    print(f"{'='*60}")

    return {
        "customer_id": customer_id,
        "branch": branch,
        "baseline_decode_rate": baseline_metrics.decode_rate,
        "tuned_decode_rate": tuned_metrics.decode_rate,
        "improvement": comparison.get("decode_rate_delta", 0),
        "model_id": tuned_entry.model_id,
        "experiment_id": experiment.config.experiment_id,
        "report_path": report_path,
        "output_dir": str(output_dir),
        "calibration_params": cal_result.best_params,
    }


def _suggest_profile(customer_id: str, manifest: DatasetManifest) -> CustomerProfile:
    """Suggest the best matching profile for a customer dataset."""
    profiles = load_all_profiles("configs")

    # Try exact match
    if customer_id in profiles:
        return profiles[customer_id]

    # Try matching by use_case from samples
    use_cases = set(s.use_case for s in manifest.samples if s.use_case != "general")
    for uc in use_cases:
        for pid, prof in profiles.items():
            if prof.use_case == uc:
                return prof

    return DEFAULT_PROFILE


def _apply_calibration(profile: CustomerProfile, best_params: dict) -> CustomerProfile:
    """Apply calibration params to a copy of the profile."""
    tuned = deepcopy(profile)

    # Map calibration params to profile preprocessing
    pp = tuned.preprocessing
    if "grayscale" in best_params:
        pp.grayscale = best_params["grayscale"]
    if "denoise" in best_params:
        pp.denoise = best_params["denoise"]
    if "threshold" in best_params:
        pp.threshold = best_params["threshold"]
    if "resize_max_dim" in best_params:
        pp.resize_max_dim = best_params["resize_max_dim"]

    return tuned


def _metrics_to_snapshot(metrics: BenchmarkMetrics) -> MetricsSnapshot:
    """Convert BenchmarkMetrics to a MetricsSnapshot for registry."""
    cat_breakdown = {}
    for cm in metrics.category_metrics:
        cat_breakdown[cm.category] = cm.decode_rate

    return MetricsSnapshot(
        decode_rate=metrics.decode_rate,
        accuracy=metrics.accuracy,
        ok_rate=metrics.ok_rate,
        avg_latency_ms=metrics.avg_latency_ms,
        p95_latency_ms=metrics.p95_latency_ms,
        total_samples=metrics.total_samples,
        category_breakdown=cat_breakdown,
    )
