"""Report generation — JSON, CSV, HTML, and text reports with category/latency support."""

import csv
import json
from io import StringIO
from pathlib import Path
from datetime import datetime, timezone

from packages.core_types.inspection import InspectionRecord
from packages.evaluation.metrics import BenchmarkMetrics


def generate_json_report(
    metrics: BenchmarkMetrics,
    records: list[InspectionRecord],
    output_dir: str | Path,
    report_name: str = "benchmark_report",
) -> Path:
    """Generate a JSON benchmark report."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "report_name": report_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": metrics.to_dict(),
        "per_sample": [r.model_dump(mode="json") for r in records],
    }

    path = output_dir / f"{report_name}.json"
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return path


def generate_csv_report(
    records: list[InspectionRecord],
    output_dir: str | Path,
    report_name: str = "benchmark_results",
) -> Path:
    """Generate a CSV file of per-sample results including latency and category."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    path = output_dir / f"{report_name}.csv"
    headers = [
        "sample_id", "timestamp", "customer_id", "use_case",
        "code_type", "gt_code", "predicted_code",
        "decode_status", "decision", "failure_reason",
        "confidence", "latency_ms", "category",
    ]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for r in records:
            writer.writerow({
                "sample_id": r.sample_id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else "",
                "customer_id": r.customer_id,
                "use_case": r.use_case,
                "code_type": r.code_type.value,
                "gt_code": r.gt_code or "",
                "predicted_code": r.predicted_code or "",
                "decode_status": r.decode_status.value,
                "decision": r.decision.value,
                "failure_reason": r.failure_reason or "",
                "confidence": r.confidence,
                "latency_ms": r.latency_ms,
                "category": r.category or "",
            })

    return path


def generate_html_report(
    metrics: BenchmarkMetrics,
    records: list[InspectionRecord],
    output_dir: str | Path,
    report_name: str = "benchmark_report",
) -> Path:
    """Generate an HTML benchmark report with category breakdown and latency."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ok_count = sum(1 for r in records if r.decision.value == "OK")
    ng_count = sum(1 for r in records if r.decision.value == "NG")

    # Category breakdown HTML
    cat_rows = ""
    for cm in metrics.category_metrics:
        rate_cls = "green" if cm.decode_rate >= 0.9 else "red" if cm.decode_rate < 0.5 else "amber"
        cat_rows += f"""<tr>
            <td class="mono">{cm.category}</td>
            <td>{cm.total}</td>
            <td><span class="{rate_cls}">{cm.decode_rate:.0%}</span></td>
            <td>{cm.decode_success}</td>
            <td>{cm.decode_failure}</td>
            <td><span class="{'green' if cm.accuracy >= 0.9 else 'red'}">{cm.accuracy:.0%}</span></td>
        </tr>"""

    # Per-sample rows
    rows_html = ""
    for r in records:
        badge_cls = "ok" if r.decision.value == "OK" else "ng" if r.decision.value == "NG" else "warn"
        lat = f"{r.latency_ms:.1f}" if r.latency_ms is not None else "—"
        rows_html += f"""<tr>
            <td class="mono">{r.sample_id}</td>
            <td>{r.code_type.value}</td>
            <td class="mono">{r.predicted_code or '—'}</td>
            <td class="mono">{r.gt_code or '—'}</td>
            <td>{r.decode_status.value}</td>
            <td><span class="badge {badge_cls}">{r.decision.value}</span></td>
            <td>{lat}</td>
            <td>{r.category or '—'}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Trace Pro — Benchmark Report</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'Segoe UI',system-ui,sans-serif;background:#0f1420;color:#e2e8f0;padding:40px}}
.container{{max-width:1100px;margin:0 auto}}
h1{{font-size:1.6rem;margin-bottom:4px;background:linear-gradient(135deg,#22d3ee,#3b82f6);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
h2{{font-size:1.1rem;color:#94a3b8;margin:32px 0 12px 0;padding-bottom:8px;border-bottom:1px solid rgba(148,163,184,.1)}}
.subtitle{{color:#64748b;font-size:.85rem;margin-bottom:32px}}
.stats{{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:32px}}
.stat{{background:#1a2035;border:1px solid rgba(148,163,184,.08);border-radius:12px;padding:16px;text-align:center}}
.stat .label{{font-size:.65rem;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:#64748b}}
.stat .value{{font-size:1.5rem;font-weight:800;margin-top:4px}}
.stat .detail{{font-size:.68rem;color:#94a3b8;margin-top:2px}}
.green{{color:#10b981}}.red{{color:#ef4444}}.blue{{color:#3b82f6}}.cyan{{color:#22d3ee}}.amber{{color:#f59e0b}}
table{{width:100%;border-collapse:collapse;background:#1a2035;border-radius:12px;overflow:hidden;margin-top:12px}}
th{{font-size:.65rem;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:#64748b;padding:10px 12px;text-align:left;border-bottom:1px solid rgba(148,163,184,.1)}}
td{{padding:8px 12px;font-size:.78rem;border-bottom:1px solid rgba(148,163,184,.05)}}
.mono{{font-family:'Consolas','Courier New',monospace;font-size:.74rem}}
.badge{{display:inline-block;padding:2px 10px;border-radius:20px;font-size:.7rem;font-weight:600}}
.badge.ok{{background:rgba(16,185,129,.15);color:#10b981}}.badge.ng{{background:rgba(239,68,68,.15);color:#ef4444}}.badge.warn{{background:rgba(245,158,11,.15);color:#f59e0b}}
.footer{{margin-top:32px;text-align:center;color:#475569;font-size:.75rem}}
</style>
</head>
<body>
<div class="container">
<h1>⟐ Trace Pro — Benchmark Report</h1>
<p class="subtitle">Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} • {report_name}</p>
<div class="stats">
<div class="stat"><div class="label">Total</div><div class="value blue">{metrics.total_samples}</div><div class="detail">samples</div></div>
<div class="stat"><div class="label">Decode Rate</div><div class="value cyan">{metrics.decode_rate:.0%}</div><div class="detail">{metrics.decode_success}/{metrics.total_samples}</div></div>
<div class="stat"><div class="label">OK Rate</div><div class="value green">{metrics.ok_rate:.0%}</div><div class="detail">{ok_count} OK / {ng_count} NG</div></div>
<div class="stat"><div class="label">GT Accuracy</div><div class="value {'green' if metrics.accuracy>=0.9 else 'red'}">{metrics.accuracy:.0%}</div><div class="detail">{metrics.gt_match} match</div></div>
<div class="stat"><div class="label">Avg Latency</div><div class="value cyan">{metrics.avg_latency_ms:.1f}ms</div><div class="detail">per sample</div></div>
<div class="stat"><div class="label">P95 Latency</div><div class="value {'green' if metrics.p95_latency_ms < 200 else 'amber'}">{metrics.p95_latency_ms:.1f}ms</div><div class="detail">95th pct</div></div>
</div>

<h2>📊 Category Breakdown</h2>
<table>
<thead><tr><th>Category</th><th>Samples</th><th>Decode Rate</th><th>Success</th><th>Failure</th><th>GT Accuracy</th></tr></thead>
<tbody>{cat_rows}</tbody>
</table>

<h2>📋 Per-Sample Results</h2>
<table>
<thead><tr><th>Sample ID</th><th>Code</th><th>Decoded</th><th>GT</th><th>Status</th><th>Decision</th><th>Latency</th><th>Category</th></tr></thead>
<tbody>{rows_html}</tbody>
</table>
<p class="footer">Trace Pro v0.2.0 — Near-production benchmark report.</p>
</div>
</body>
</html>"""

    path = output_dir / f"{report_name}.html"
    path.write_text(html, encoding="utf-8")
    return path


def generate_text_summary(metrics: BenchmarkMetrics) -> str:
    """Generate a human-readable text summary with latency and categories."""
    lines = [
        "=" * 50,
        "  TRACE PRO — BENCHMARK SUMMARY",
        "=" * 50,
        f"  Total samples:       {metrics.total_samples}",
        f"  Decode success:      {metrics.decode_success}",
        f"  Decode failure:      {metrics.decode_failure}",
        f"  Decode skipped:      {metrics.decode_skipped}",
        f"  Decode rate:         {metrics.decode_rate:.1%}",
        "-" * 50,
        f"  Decision OK:         {metrics.decision_ok}",
        f"  Decision NG:         {metrics.decision_ng}",
        f"  Decision undetermined: {metrics.decision_undetermined}",
        f"  OK rate:             {metrics.ok_rate:.1%}",
        "-" * 50,
        f"  GT match:            {metrics.gt_match}",
        f"  GT mismatch:         {metrics.gt_mismatch}",
        f"  GT unavailable:      {metrics.gt_unavailable}",
        f"  Accuracy (GT avail): {metrics.accuracy:.1%}",
        "-" * 50,
        f"  Avg latency:         {metrics.avg_latency_ms:.1f} ms",
        f"  P95 latency:         {metrics.p95_latency_ms:.1f} ms",
        "=" * 50,
    ]

    if metrics.category_metrics:
        lines.append("")
        lines.append("  CATEGORY BREAKDOWN:")
        lines.append(f"  {'Category':<18} {'Samples':>7} {'Decode%':>8} {'Accuracy':>10}")
        lines.append(f"  {'-'*45}")
        for cm in metrics.category_metrics:
            lines.append(
                f"  {cm.category:<18} {cm.total:>7} {cm.decode_rate:>7.1%} {cm.accuracy:>9.1%}"
            )
        lines.append("=" * 50)

    return "\n".join(lines)
