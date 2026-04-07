"""Trace Pro CLI — Typer-based command-line interface."""

from pathlib import Path

import typer

app = typer.Typer(
    name="trace-pro",
    help="Industrial traceability demo platform CLI",
)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Host to bind"),
    port: int = typer.Option(8000, help="Port to bind"),
    reload: bool = typer.Option(False, help="Enable auto-reload"),
):
    """Start the Trace Pro API server."""
    import uvicorn
    typer.echo(f"Starting Trace Pro on {host}:{port}...")
    uvicorn.run(
        "services.inference_api.main:app",
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def inspect(
    image_path: str = typer.Argument(..., help="Path to image file"),
    profile: str = typer.Option("default", help="Customer profile to use"),
):
    """Inspect a single image for QR/DataMatrix codes."""
    from packages.config_system.loader import load_all_profiles
    from packages.config_system.defaults import DEFAULT_PROFILE
    from services.inference_api.pipeline import InspectionPipeline

    path = Path(image_path)
    if not path.exists():
        typer.echo(f"Error: Image not found: {path}", err=True)
        raise typer.Exit(1)

    profiles = load_all_profiles("configs")
    prof = profiles.get(profile, DEFAULT_PROFILE)

    pipeline = InspectionPipeline(prof)
    record = pipeline.inspect_image(path)

    typer.echo(f"\n{'='*50}")
    typer.echo(f"  INSPECTION RESULT")
    typer.echo(f"{'='*50}")
    typer.echo(f"  Sample:     {record.sample_id}")
    typer.echo(f"  Code type:  {record.code_type.value}")
    typer.echo(f"  Decoded:    {record.predicted_code or '(none)'}")
    typer.echo(f"  Status:     {record.decode_status.value}")
    typer.echo(f"  Decision:   {record.decision.value}")
    typer.echo(f"  Latency:    {record.latency_ms:.1f} ms" if record.latency_ms else "  Latency:    —")
    typer.echo(f"  Decoder:    {record.metadata.get('decoder_strategy', '—')}")
    if record.failure_reason:
        typer.echo(f"  Reason:     {record.failure_reason}")
    typer.echo(f"{'='*50}")


@app.command()
def batch(
    folder_path: str = typer.Argument(..., help="Path to image folder"),
    profile: str = typer.Option("default", help="Customer profile to use"),
):
    """Batch inspect all images in a folder."""
    from packages.config_system.loader import load_all_profiles
    from packages.config_system.defaults import DEFAULT_PROFILE
    from services.inference_api.pipeline import InspectionPipeline

    path = Path(folder_path)
    if not path.exists():
        typer.echo(f"Error: Folder not found: {path}", err=True)
        raise typer.Exit(1)

    images = sorted([
        p for p in path.iterdir()
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".tiff"}
    ])
    if not images:
        typer.echo("No images found in folder.")
        raise typer.Exit(1)

    profiles = load_all_profiles("configs")
    prof = profiles.get(profile, DEFAULT_PROFILE)

    pipeline = InspectionPipeline(prof)
    records = pipeline.inspect_batch(images)

    ok = sum(1 for r in records if r.decision.value == "OK")
    ng = sum(1 for r in records if r.decision.value == "NG")

    typer.echo(f"\n{'='*50}")
    typer.echo(f"  BATCH RESULTS: {len(records)} images")
    typer.echo(f"{'='*50}")
    for r in records:
        status_icon = "✅" if r.decision.value == "OK" else "❌" if r.decision.value == "NG" else "⚠️"
        decoded = r.predicted_code or "(none)"
        lat = f" [{r.latency_ms:.0f}ms]" if r.latency_ms else ""
        typer.echo(f"  {status_icon} {r.sample_id}: {decoded} [{r.decision.value}]{lat}")
    typer.echo(f"{'-'*50}")
    typer.echo(f"  OK: {ok}  |  NG: {ng}  |  Total: {len(records)}")
    typer.echo(f"{'='*50}")


@app.command()
def benchmark(
    manifest_path: str = typer.Argument(..., help="Path to dataset manifest YAML"),
    profile: str = typer.Option("default", help="Customer profile to use"),
    output_dir: str = typer.Option("output/benchmark", help="Output directory for reports"),
    decoder: str = typer.Option("", help="Override decoder strategy: baseline, enhanced, composite"),
):
    """Run benchmark on a dataset manifest."""
    from packages.config_system.loader import load_all_profiles
    from packages.config_system.defaults import DEFAULT_PROFILE
    from services.benchmark_service.runner import run_benchmark

    path = Path(manifest_path)
    if not path.exists():
        typer.echo(f"Error: Manifest not found: {path}", err=True)
        raise typer.Exit(1)

    profiles = load_all_profiles("configs")
    prof = profiles.get(profile, DEFAULT_PROFILE)

    typer.echo(f"Running benchmark: {path}")
    typer.echo(f"Profile: {prof.customer_id} ({prof.use_case})")
    if decoder:
        typer.echo(f"Decoder override: {decoder}")
    typer.echo("")

    metrics, records = run_benchmark(
        path, profile=prof, output_dir=output_dir,
        decoder_strategy=decoder if decoder else None,
    )

    typer.echo(f"\nReports saved to: {output_dir}/")


@app.command(name="generate-synthetic")
def generate_synthetic(
    count: int = typer.Option(10, help="Number of samples to generate"),
    code_type: str = typer.Option("QR", help="Code type: QR or DATAMATRIX"),
    output_dir: str = typer.Option("datasets/demo_samples", help="Output directory"),
):
    """Generate synthetic barcode images for testing."""
    from packages.core_types.enums import CodeType
    from packages.synthetic_data.generator import generate_synthetic_dataset

    ct = CodeType(code_type.upper())
    typer.echo(f"Generating {count} synthetic {ct.value} images...")
    manifest = generate_synthetic_dataset(output_dir, count=count, code_type=ct)
    typer.echo(f"Generated {len(manifest.samples)} samples in {output_dir}")
    typer.echo(f"Manifest saved to {output_dir}/manifest.yaml")


@app.command(name="generate-hardcase")
def generate_hardcase(
    base_count: int = typer.Option(5, help="Number of base QR images"),
    output_dir: str = typer.Option("datasets/benchmark", help="Output directory"),
    categories: str = typer.Option("", help="Comma-separated categories (empty=all)"),
):
    """Generate hard-case benchmark dataset with augmented variants."""
    from packages.synthetic_data.generator import generate_hardcase_dataset

    cats = [c.strip() for c in categories.split(",") if c.strip()] if categories else None
    typer.echo(f"Generating hard-case dataset ({base_count} base images)...")
    manifest = generate_hardcase_dataset(output_dir, base_count=base_count, categories=cats)
    typer.echo(f"Generated {len(manifest.samples)} samples in {output_dir}")
    typer.echo(f"Categories: {', '.join(set(s.category or 'unknown' for s in manifest.samples))}")
    typer.echo(f"Manifest saved to {output_dir}/manifest.yaml")


@app.command(name="decoder-compare")
def decoder_compare(
    manifest_path: str = typer.Argument(..., help="Path to dataset manifest YAML"),
    profile: str = typer.Option("default", help="Customer profile to use"),
    output_dir: str = typer.Option("output/ab_comparison", help="Output directory"),
    strategies: str = typer.Option("baseline,enhanced", help="Comma-separated strategies"),
):
    """Run A/B decoder comparison on a dataset."""
    from packages.config_system.loader import load_all_profiles
    from packages.config_system.defaults import DEFAULT_PROFILE
    from services.benchmark_service.runner import run_ab_comparison

    path = Path(manifest_path)
    if not path.exists():
        typer.echo(f"Error: Manifest not found: {path}", err=True)
        raise typer.Exit(1)

    profiles = load_all_profiles("configs")
    prof = profiles.get(profile, DEFAULT_PROFILE)
    strat_list = [s.strip() for s in strategies.split(",")]

    typer.echo(f"Running A/B decoder comparison: {strat_list}")
    results = run_ab_comparison(path, profile=prof, output_dir=output_dir, strategies=strat_list)
    typer.echo(f"\nReports saved to: {output_dir}/")


@app.command(name="onboard")
def onboard_customer(
    customer_id: str = typer.Argument(..., help="Unique customer ID (e.g., 'acme-motors')"),
    use_case: str = typer.Option("general", help="Use case / industry"),
    code_types: str = typer.Option("QR", help="Comma-separated code types: QR,DATAMATRIX"),
):
    """Scaffold a new customer setup: config + dataset directory + manifest template."""
    from packages.config_system.onboarding import scaffold_customer

    types = [t.strip().upper() for t in code_types.split(",")]
    typer.echo(f"\nOnboarding customer: {customer_id}")
    typer.echo(f"  Use case:   {use_case}")
    typer.echo(f"  Code types: {types}")
    typer.echo("")

    created = scaffold_customer(customer_id, use_case, types)

    typer.echo("Created files:")
    for key, path in created.items():
        typer.echo(f"  {key:12s} → {path}")

    typer.echo(f"\nNext steps:")
    typer.echo(f"  1. Place images in datasets/{customer_id}/images/")
    typer.echo(f"  2. Run: python cli.py populate-manifest datasets/{customer_id}")
    typer.echo(f"  3. Run: python cli.py benchmark datasets/{customer_id}/manifest.yaml --profile {customer_id}")


@app.command(name="onboard-wizard")
def onboard_wizard(
    images_dir: str = typer.Argument(..., help="Path to customer images directory"),
    customer_id: str = typer.Option("", help="Customer ID (auto-derived if empty)"),
    use_case: str = typer.Option("general", help="Use case / industry"),
):
    """One-command customer onboarding wizard: ingest → manifest → benchmark → report."""
    from packages.config_system.onboarding import (
        scaffold_customer,
        populate_manifest_from_images,
        run_onboarding_wizard,
    )

    images_path = Path(images_dir)
    if not images_path.exists():
        typer.echo(f"Error: Images directory not found: {images_path}", err=True)
        raise typer.Exit(1)

    cid = customer_id or images_path.name
    typer.echo(f"\n{'='*60}")
    typer.echo(f"  ONBOARDING WIZARD — {cid}")
    typer.echo(f"{'='*60}")

    report = run_onboarding_wizard(
        images_dir=images_path,
        customer_id=cid,
        use_case=use_case,
    )

    typer.echo(f"\n{'='*60}")
    typer.echo(f"  ONBOARDING COMPLETE")
    typer.echo(f"{'='*60}")
    typer.echo(f"  Customer:    {report['customer_id']}")
    typer.echo(f"  Images:      {report['image_count']}")
    typer.echo(f"  Decode rate: {report['decode_rate']:.1%}")
    typer.echo(f"  OK rate:     {report['ok_rate']:.1%}")
    typer.echo(f"  Config:      {report['config_path']}")
    typer.echo(f"  Report:      {report['report_path']}")
    typer.echo(f"{'='*60}")


@app.command(name="populate-manifest")
def populate_manifest(
    dataset_dir: str = typer.Argument(..., help="Path to customer dataset directory"),
    code_type: str = typer.Option("QR", help="Default code type for images"),
):
    """Auto-populate a manifest from images in a dataset directory."""
    from packages.config_system.onboarding import populate_manifest_from_images

    path = Path(dataset_dir)
    if not path.exists():
        typer.echo(f"Error: Directory not found: {path}", err=True)
        raise typer.Exit(1)

    manifest_path = populate_manifest_from_images(path, code_type=code_type)
    typer.echo(f"Manifest populated: {manifest_path}")

    import yaml
    with open(manifest_path) as f:
        data = yaml.safe_load(f)
    typer.echo(f"  Samples: {len(data.get('samples', []))}")


@app.command(name="export-mes")
def export_mes(
    output_dir: str = typer.Option("output/mes_export", help="Output directory"),
):
    """Export recent inspection results to mock MES/ERP (file-based)."""
    from packages.traceability_logging.logger import InspectionLogger
    from services.mock_mes_connector.connector import export_to_file

    logger = InspectionLogger("output")
    records = logger.list_results(limit=100)

    if not records:
        typer.echo("No inspection records found to export.")
        raise typer.Exit(0)

    path = export_to_file(records, output_dir)
    typer.echo(f"Exported {len(records)} records to: {path}")


# ==================================================
# CUSTOMER ADAPTATION COMMANDS
# ==================================================

@app.command(name="validate-dataset")
def validate_dataset(
    manifest_path: str = typer.Argument(..., help="Path to dataset manifest YAML"),
    auto_split: bool = typer.Option(False, help="Auto-assign train/val/test splits"),
):
    """Validate a dataset manifest for training readiness."""
    from packages.dataset_tools.loader import load_manifest
    from packages.dataset_tools.dataset_validator import (
        validate_manifest,
        suggest_splits,
        format_validation_report,
        to_training_manifest,
    )

    path = Path(manifest_path)
    if not path.exists():
        typer.echo(f"Error: Manifest not found: {path}", err=True)
        raise typer.Exit(1)

    manifest = load_manifest(path)
    typer.echo(format_validation_report(manifest))

    if auto_split:
        typer.echo("\nAuto-assigning splits...")
        manifest = suggest_splits(manifest)
        tm = to_training_manifest(manifest)
        typer.echo(f"  Train: {tm.split_stats.train}  Val: {tm.split_stats.val}  Test: {tm.split_stats.test}")

        # Save updated manifest
        import yaml
        manifest_data = {
            "name": manifest.name,
            "version": manifest.version,
            "description": manifest.description,
            "base_path": manifest.base_path,
            "samples": [s.model_dump(mode="json") for s in manifest.samples],
        }
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(manifest_data, f, default_flow_style=False)
        typer.echo(f"  Saved updated manifest: {path}")


@app.command(name="adapt")
def adapt_customer(
    manifest_path: str = typer.Argument(..., help="Path to customer dataset manifest"),
    customer_id: str = typer.Option("", help="Customer ID (auto-derived if empty)"),
    branch: str = typer.Option("barcode_core", help="Branch: barcode_core, text_ocr, localization"),
    output_dir: str = typer.Option("output/adaptation", help="Output directory"),
    smoke_test: bool = typer.Option(False, help="Use smoke-test calibrator (pipeline validation only)"),
):
    """Run full customer adaptation workflow: validate → baseline → calibrate → compare → report."""
    from services.adaptation_service.adapter import run_adaptation

    path = Path(manifest_path)
    if not path.exists():
        typer.echo(f"Error: Manifest not found: {path}", err=True)
        raise typer.Exit(1)

    result = run_adaptation(
        manifest_path=path,
        customer_id=customer_id,
        branch=branch,
        output_dir=output_dir,
        smoke_test=smoke_test,
    )

    if "error" in result:
        typer.echo(f"Error: {result['error']}", err=True)
        raise typer.Exit(1)


@app.command(name="list-models")
def list_models(
    branch: str = typer.Option("", help="Filter by branch"),
    customer: str = typer.Option("", help="Filter by customer ID"),
):
    """List all entries in the model registry."""
    from packages.model_registry.registry import ModelRegistry

    registry = ModelRegistry()
    models = registry.list_models(
        branch=branch if branch else None,
        customer_id=customer if customer else None,
    )

    if not models:
        typer.echo("No models registered.")
        return

    typer.echo(f"\n{registry.format_table()}")
    typer.echo(f"\nTotal: {len(models)} models")


@app.command(name="list-experiments")
def list_experiments_cmd():
    """List all adaptation experiments."""
    from packages.model_registry.experiment import list_experiments, format_experiment_table

    experiments = list_experiments()
    if not experiments:
        typer.echo("No experiments recorded.")
        return

    typer.echo(f"\n{format_experiment_table(experiments)}")
    typer.echo(f"\nTotal: {len(experiments)} experiments")


@app.command(name="list-branches")
def list_branches_cmd():
    """List available adaptation branches."""
    from services.adaptation_service.branch_config import format_branch_table

    typer.echo(f"\n{format_branch_table()}")


if __name__ == "__main__":
    app()

