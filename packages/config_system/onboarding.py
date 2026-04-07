"""Customer onboarding utilities — CLI-driven customer setup and wizard."""

import shutil
from pathlib import Path

import yaml

from packages.config_system.schema import CustomerProfile


def scaffold_customer(
    customer_id: str,
    use_case: str,
    code_types: list[str] | None = None,
    base_dir: str = ".",
) -> dict[str, str]:
    """Scaffold a new customer setup: config YAML + dataset directory."""
    code_types = code_types or ["QR"]
    base = Path(base_dir)
    created = {}

    # 1. Create config YAML
    config_dir = base / "configs"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_path = config_dir / f"{customer_id}.yaml"

    profile_data = {
        "customer_id": customer_id,
        "use_case": use_case,
        "expected_code_types": code_types,
        "decoder_backend": "ensemble",
        "roi_presets": {
            "default": {"x": 0, "y": 0, "width": 0, "height": 0}
        },
        "preprocessing": {
            "grayscale": True,
            "resize_max_dim": 1024,
            "denoise": False,
            "threshold": None,
        },
        "decision_rules": {
            "require_decode_success": True,
            "require_gt_match": False,
            "min_confidence": 0.0,
        },
        "export": {
            "format": "json",
            "output_dir": f"output/{customer_id}",
        },
        "reporting": {
            "include_images": False,
            "summary_format": "text",
        },
        "artifact_save": {
            "save_raw": True,
            "save_crops": True,
            "save_ng": True,
        },
    }

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(profile_data, f, default_flow_style=False, sort_keys=False)
    created["config"] = str(config_path)

    # 2. Create dataset directories
    dataset_dir = base / "datasets" / customer_id
    images_dir = dataset_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    created["dataset_dir"] = str(dataset_dir)

    # 3. Create empty manifest template
    manifest_data = {
        "name": f"{customer_id}-dataset",
        "version": "1.0.0",
        "description": f"Dataset for {customer_id} ({use_case})",
        "base_path": str(dataset_dir),
        "samples": [],
        "metadata": {},
    }
    manifest_path = dataset_dir / "manifest.yaml"
    with open(manifest_path, "w", encoding="utf-8") as f:
        yaml.dump(manifest_data, f, default_flow_style=False, sort_keys=False)
    created["manifest"] = str(manifest_path)

    # 4. Create output directory
    output_dir = base / "output" / customer_id
    output_dir.mkdir(parents=True, exist_ok=True)
    created["output_dir"] = str(output_dir)

    # 5. Create a README for the customer
    readme = dataset_dir / "README.md"
    readme.write_text(
        f"# {customer_id}\n\n"
        f"**Use case:** {use_case}\n"
        f"**Code types:** {', '.join(code_types)}\n\n"
        f"## Folder Structure\n"
        f"```\n"
        f"{customer_id}/\n"
        f"├── images/         ← Place inspection images here\n"
        f"├── manifest.yaml   ← Fill in sample metadata\n"
        f"└── README.md       ← This file\n"
        f"```\n\n"
        f"## Quick Start\n"
        f"1. Add images to `images/`\n"
        f"2. Update `manifest.yaml` with sample entries\n"
        f"3. Run: `python cli.py benchmark datasets/{customer_id}/manifest.yaml --profile {customer_id}`\n",
        encoding="utf-8",
    )
    created["readme"] = str(readme)

    return created


def populate_manifest_from_images(
    dataset_dir: str | Path,
    code_type: str = "QR",
    customer_id: str = "",
) -> Path:
    """Auto-populate a manifest from images found in the dataset directory."""
    dataset_dir = Path(dataset_dir)
    images_dir = dataset_dir / "images"

    image_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}
    images = sorted([
        f for f in images_dir.iterdir()
        if f.suffix.lower() in image_extensions
    ]) if images_dir.exists() else []

    samples = []
    for img in images:
        samples.append({
            "sample_id": img.stem,
            "image_path": f"images/{img.name}",
            "code_type": code_type.upper(),
            "gt_code": None,
            "split": "test",
            "customer_id": customer_id or dataset_dir.name,
            "use_case": "",
            "category": None,
            "difficulty": None,
            "metadata": {},
            "notes": "",
        })

    manifest_data = {
        "name": f"{dataset_dir.name}-dataset",
        "version": "1.0.0",
        "description": f"Auto-generated manifest ({len(samples)} samples)",
        "base_path": str(dataset_dir),
        "samples": samples,
        "metadata": {},
    }

    manifest_path = dataset_dir / "manifest.yaml"
    with open(manifest_path, "w", encoding="utf-8") as f:
        yaml.dump(manifest_data, f, default_flow_style=False, sort_keys=False)

    return manifest_path


def run_onboarding_wizard(
    images_dir: str | Path,
    customer_id: str = "",
    use_case: str = "general",
) -> dict:
    """One-command onboarding wizard: scaffold → import → manifest → benchmark → report.

    Args:
        images_dir: Directory containing customer images.
        customer_id: Customer ID (auto-derived from dir name if empty).
        use_case: Industry/use case.

    Returns:
        Dict with onboarding results and paths.
    """
    images_dir = Path(images_dir)
    customer_id = customer_id or images_dir.name

    print(f"  [1/5] Scaffolding customer: {customer_id}")
    created = scaffold_customer(customer_id, use_case)

    # Copy images to dataset dir
    dest_images = Path(created["dataset_dir"]) / "images"
    image_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}
    image_count = 0
    for f in images_dir.iterdir():
        if f.suffix.lower() in image_extensions:
            shutil.copy2(f, dest_images / f.name)
            image_count += 1
    print(f"  [2/5] Imported {image_count} images")

    # Generate manifest
    print(f"  [3/5] Generating manifest")
    manifest_path = populate_manifest_from_images(
        created["dataset_dir"],
        code_type="QR",
        customer_id=customer_id,
    )

    # Run benchmark
    print(f"  [4/5] Running benchmark")
    from packages.config_system.loader import load_all_profiles
    from packages.config_system.defaults import DEFAULT_PROFILE
    from services.benchmark_service.runner import run_benchmark

    profiles = load_all_profiles("configs")
    prof = profiles.get(customer_id, DEFAULT_PROFILE)

    report_dir = f"output/{customer_id}/onboarding"
    metrics, records = run_benchmark(
        manifest_path, profile=prof, output_dir=report_dir,
    )

    # Generate onboarding report
    print(f"  [5/5] Generating onboarding report")
    report_path = _generate_onboarding_report(
        customer_id, use_case, image_count, metrics, records, report_dir,
    )

    return {
        "customer_id": customer_id,
        "use_case": use_case,
        "image_count": image_count,
        "decode_rate": metrics.decode_rate,
        "ok_rate": metrics.ok_rate,
        "accuracy": metrics.accuracy,
        "avg_latency_ms": metrics.avg_latency_ms,
        "config_path": created["config"],
        "manifest_path": str(manifest_path),
        "report_path": report_path,
    }


def _generate_onboarding_report(
    customer_id: str,
    use_case: str,
    image_count: int,
    metrics,
    records,
    output_dir: str,
) -> str:
    """Generate an HTML onboarding summary report."""
    from datetime import datetime, timezone

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ng_rows = ""
    for r in records:
        if r.decision.value == "NG":
            ng_rows += f"<tr><td>{r.sample_id}</td><td>{r.failure_reason or '—'}</td><td>{r.latency_ms:.1f}ms</td></tr>"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Onboarding Report — {customer_id}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'Segoe UI',system-ui,sans-serif;background:#0f1420;color:#e2e8f0;padding:40px}}
.container{{max-width:900px;margin:0 auto}}
h1{{font-size:1.5rem;margin-bottom:4px;background:linear-gradient(135deg,#22d3ee,#3b82f6);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
.subtitle{{color:#64748b;font-size:.85rem;margin-bottom:24px}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px}}
.stat{{background:#1a2035;border:1px solid rgba(148,163,184,.08);border-radius:12px;padding:16px;text-align:center}}
.stat .label{{font-size:.65rem;font-weight:600;text-transform:uppercase;color:#64748b}}
.stat .value{{font-size:1.6rem;font-weight:800;margin-top:4px}}
.green{{color:#10b981}}.red{{color:#ef4444}}.blue{{color:#3b82f6}}.cyan{{color:#22d3ee}}
h2{{font-size:1rem;color:#94a3b8;margin:20px 0 8px 0}}
table{{width:100%;border-collapse:collapse;background:#1a2035;border-radius:8px;overflow:hidden}}
th{{font-size:.65rem;font-weight:600;text-transform:uppercase;color:#64748b;padding:8px 12px;text-align:left;border-bottom:1px solid rgba(148,163,184,.1)}}
td{{padding:6px 12px;font-size:.78rem;border-bottom:1px solid rgba(148,163,184,.05)}}
.verdict{{padding:16px;border-radius:12px;text-align:center;font-size:1.1rem;font-weight:700;margin-top:24px}}
.verdict.pass{{background:rgba(16,185,129,.15);color:#10b981}}
.verdict.fail{{background:rgba(239,68,68,.15);color:#ef4444}}
.footer{{margin-top:24px;text-align:center;color:#475569;font-size:.72rem}}
</style>
</head>
<body>
<div class="container">
<h1>📋 Customer Onboarding Report</h1>
<p class="subtitle">{customer_id} • {use_case} • {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</p>

<div class="stats">
<div class="stat"><div class="label">Images</div><div class="value blue">{image_count}</div></div>
<div class="stat"><div class="label">Decode Rate</div><div class="value {'green' if metrics.decode_rate >= 0.9 else 'red'}">{metrics.decode_rate:.0%}</div></div>
<div class="stat"><div class="label">OK Rate</div><div class="value {'green' if metrics.ok_rate >= 0.9 else 'red'}">{metrics.ok_rate:.0%}</div></div>
<div class="stat"><div class="label">Avg Latency</div><div class="value cyan">{metrics.avg_latency_ms:.0f}ms</div></div>
</div>

{"<h2>⚠ NG Cases Requiring Review</h2><table><thead><tr><th>Sample</th><th>Reason</th><th>Latency</th></tr></thead><tbody>" + ng_rows + "</tbody></table>" if ng_rows else "<div class='verdict pass'>✓ All samples passed — ready for pilot</div>"}

<div class="verdict {'pass' if metrics.decode_rate >= 0.8 else 'fail'}">
{'✓ ONBOARDING PASSED — Ready for pilot deployment' if metrics.decode_rate >= 0.8 else '⚠ ONBOARDING NEEDS REVIEW — Low decode rate'}
</div>

<p class="footer">Trace Pro v0.2.0 — Onboarding report</p>
</div>
</body>
</html>"""

    path = output_dir / "onboarding_report.html"
    path.write_text(html, encoding="utf-8")
    return str(path)
