"""Benchmark runner — orchestrates dataset inspection and evaluation.

Supports category-tagged datasets, latency measurement, and A/B decoder comparison.
"""

import time
from pathlib import Path

from packages.core_types.dataset import DatasetManifest
from packages.core_types.inspection import InspectionRecord
from packages.config_system.schema import CustomerProfile
from packages.config_system.loader import load_profile
from packages.config_system.defaults import DEFAULT_PROFILE
from packages.dataset_tools.loader import load_manifest, resolve_image_path
from packages.evaluation.metrics import BenchmarkMetrics, compute_metrics
from packages.reporting.report import (
    generate_json_report,
    generate_csv_report,
    generate_html_report,
    generate_text_summary,
)
from services.inference_api.pipeline import InspectionPipeline


def run_benchmark(
    manifest_path: str | Path,
    profile: CustomerProfile | None = None,
    output_dir: str = "output/benchmark",
    decoder_strategy: str | None = None,
) -> tuple[BenchmarkMetrics, list[InspectionRecord]]:
    """Run a full benchmark on a dataset manifest.

    Args:
        manifest_path: Path to the dataset manifest YAML.
        profile: Customer profile config. Uses default if None.
        output_dir: Where to save reports and artifacts.
        decoder_strategy: Override decoder strategy (baseline/enhanced/composite).

    Returns:
        Tuple of (metrics, per-sample records).
    """
    manifest = load_manifest(manifest_path)
    profile = profile or DEFAULT_PROFILE

    # Allow strategy override for A/B comparison
    if decoder_strategy:
        from copy import deepcopy
        profile = deepcopy(profile)
        profile.decoder_backend = decoder_strategy

    pipeline = InspectionPipeline(profile, output_dir=output_dir)

    records: list[InspectionRecord] = []
    for sample in manifest.samples:
        img_path = resolve_image_path(manifest, sample)
        try:
            record = pipeline.inspect_image(
                image_path=img_path,
                gt_code=sample.gt_code,
                sample_id=sample.sample_id,
                category=getattr(sample, 'category', None),
            )
            records.append(record)
        except FileNotFoundError:
            print(f"[WARN] Image not found: {img_path}, skipping")
        except Exception as e:
            print(f"[WARN] Error processing {sample.sample_id}: {e}")

    # Compute metrics
    metrics = compute_metrics(records)

    # Generate all report formats
    generate_json_report(metrics, records, output_dir)
    generate_csv_report(records, output_dir)
    generate_html_report(metrics, records, output_dir)

    summary = generate_text_summary(metrics)
    print(summary)

    # Per-stage decoder breakdown
    stage_counts: dict[str, int] = {}
    for r in records:
        backend = r.decoder_backend or r.metadata.get("decoder_strategy", "unknown")
        stage_counts[backend] = stage_counts.get(backend, 0) + 1

    if stage_counts:
        total = len(records)
        print(f"\n{'='*50}")
        print(f"  PER-STAGE DECODER BREAKDOWN")
        print(f"{'='*50}")
        # Sort: successful stages first, then "none"
        for stage, count in sorted(stage_counts.items(), key=lambda x: (-x[1], x[0])):
            pct = count / total * 100 if total else 0
            bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
            print(f"  {stage:<16} {bar} {count:>3} ({pct:>5.1f}%)")
        print(f"{'='*50}")

    # Save text summary
    txt_path = Path(output_dir) / "benchmark_summary.txt"
    txt_path.write_text(summary, encoding="utf-8")

    print(f"\nReports generated:")
    print(f"  JSON:  {output_dir}/benchmark_report.json")
    print(f"  CSV:   {output_dir}/benchmark_results.csv")
    print(f"  HTML:  {output_dir}/benchmark_report.html")
    print(f"  Text:  {output_dir}/benchmark_summary.txt")

    return metrics, records


def run_ab_comparison(
    manifest_path: str | Path,
    profile: CustomerProfile | None = None,
    output_dir: str = "output/ab_comparison",
    strategies: list[str] | None = None,
) -> dict[str, tuple[BenchmarkMetrics, list[InspectionRecord]]]:
    """Run A/B comparison between decoder strategies.

    Args:
        manifest_path: Path to the dataset manifest YAML.
        profile: Customer profile config.
        output_dir: Base output directory.
        strategies: Decoder strategies to compare. Default: ["baseline", "enhanced"].

    Returns:
        Dict[strategy_name -> (metrics, records)].
    """
    strategies = strategies or ["baseline", "enhanced"]
    results: dict[str, tuple[BenchmarkMetrics, list[InspectionRecord]]] = {}

    for strategy in strategies:
        strat_dir = f"{output_dir}/{strategy}"
        print(f"\n{'='*50}")
        print(f"  A/B BENCHMARK: {strategy.upper()}")
        print(f"{'='*50}")

        metrics, records = run_benchmark(
            manifest_path,
            profile=profile,
            output_dir=strat_dir,
            decoder_strategy=strategy,
        )
        results[strategy] = (metrics, records)

    # Print comparison summary
    print(f"\n{'='*60}")
    print(f"  DECODER COMPARISON SUMMARY")
    print(f"{'='*60}")
    print(f"  {'Strategy':<15} {'Decode%':>8} {'OK%':>8} {'Accuracy':>10} {'Avg ms':>8} {'P95 ms':>8}")
    print(f"  {'-'*55}")
    for name, (m, _) in results.items():
        print(
            f"  {name:<15} {m.decode_rate:>7.1%} {m.ok_rate:>7.1%} "
            f"{m.accuracy:>9.1%} {m.avg_latency_ms:>7.1f} {m.p95_latency_ms:>7.1f}"
        )
    print(f"{'='*60}")

    return results
