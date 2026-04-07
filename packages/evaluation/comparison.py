"""Before/after benchmark comparison and adaptation report generation."""

from datetime import datetime, timezone
from pathlib import Path

from packages.evaluation.metrics import BenchmarkMetrics


def compare_benchmarks(
    baseline: BenchmarkMetrics,
    tuned: BenchmarkMetrics,
) -> dict:
    """Compute deltas between baseline and tuned benchmark metrics.

    Returns dict of metric deltas and per-category comparison.
    """
    result = {
        "decode_rate_delta": tuned.decode_rate - baseline.decode_rate,
        "accuracy_delta": tuned.accuracy - baseline.accuracy,
        "ok_rate_delta": tuned.ok_rate - baseline.ok_rate,
        "latency_delta_ms": tuned.avg_latency_ms - baseline.avg_latency_ms,
        "p95_latency_delta_ms": tuned.p95_latency_ms - baseline.p95_latency_ms,
    }

    # Category-level comparison
    baseline_cats = {cm.category: cm for cm in baseline.category_metrics}
    tuned_cats = {cm.category: cm for cm in tuned.category_metrics}
    all_cats = set(baseline_cats.keys()) | set(tuned_cats.keys())

    category_comparison = {}
    improvements = []
    regressions = []

    for cat in sorted(all_cats):
        b = baseline_cats.get(cat)
        t = tuned_cats.get(cat)
        b_rate = b.decode_rate if b else 0.0
        t_rate = t.decode_rate if t else 0.0
        delta = t_rate - b_rate

        category_comparison[cat] = {
            "baseline": round(b_rate, 4),
            "tuned": round(t_rate, 4),
            "delta": round(delta, 4),
        }

        if delta > 0.01:
            improvements.append(cat)
        elif delta < -0.01:
            regressions.append(cat)

    result["category_comparison"] = category_comparison
    result["improvements"] = improvements
    result["regressions"] = regressions
    result["categories_unchanged"] = [
        c for c in all_cats if c not in improvements and c not in regressions
    ]

    return result


def format_comparison_text(comparison: dict) -> str:
    """Format comparison as human-readable text."""
    lines = [
        "=" * 55,
        "  BEFORE / AFTER COMPARISON",
        "=" * 55,
        f"  Decode rate:  {comparison['decode_rate_delta']:+.1%}",
        f"  Accuracy:     {comparison['accuracy_delta']:+.1%}",
        f"  OK rate:      {comparison['ok_rate_delta']:+.1%}",
        f"  Avg latency:  {comparison['latency_delta_ms']:+.1f}ms",
        f"  P95 latency:  {comparison['p95_latency_delta_ms']:+.1f}ms",
        "-" * 55,
    ]

    cats = comparison.get("category_comparison", {})
    if cats:
        lines.append(f"  {'Category':<18} {'Baseline':>9} {'Tuned':>9} {'Delta':>8}")
        lines.append(f"  {'-'*47}")
        for cat, vals in cats.items():
            delta_str = f"{vals['delta']:+.1%}"
            lines.append(
                f"  {cat:<18} {vals['baseline']:>8.1%} {vals['tuned']:>8.1%} {delta_str:>8}"
            )

    impr = comparison.get("improvements", [])
    regr = comparison.get("regressions", [])
    if impr:
        lines.append(f"\n  ✓ Improved: {', '.join(impr)}")
    if regr:
        lines.append(f"  ✗ Regressed: {', '.join(regr)}")
    if not impr and not regr:
        lines.append(f"\n  — No significant changes")

    lines.append("=" * 55)
    return "\n".join(lines)


def generate_adaptation_report(
    customer_id: str,
    branch: str,
    baseline_metrics: BenchmarkMetrics,
    tuned_metrics: BenchmarkMetrics,
    calibration_result=None,
    comparison: dict | None = None,
    output_dir: str = "output/adaptation",
) -> str:
    """Generate an HTML adaptation report with before/after comparison."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if comparison is None:
        comparison = compare_benchmarks(baseline_metrics, tuned_metrics)

    bm = baseline_metrics
    tm = tuned_metrics

    # Category rows
    cat_rows = ""
    for cat, vals in comparison.get("category_comparison", {}).items():
        delta = vals["delta"]
        delta_cls = "green" if delta > 0.01 else "red" if delta < -0.01 else ""
        cat_rows += f"""<tr>
            <td class="mono">{cat}</td>
            <td>{vals['baseline']:.0%}</td>
            <td>{vals['tuned']:.0%}</td>
            <td class="{delta_cls}">{delta:+.1%}</td>
        </tr>"""

    # Calibration section
    cal_html = ""
    if calibration_result:
        cal_html = f"""
        <h2>🔧 Calibration Details</h2>
        <div class="card">
            <div class="info-row"><span class="label">Method</span><span class="value">Preprocessing Grid Search</span></div>
            <div class="info-row"><span class="label">Best Params</span><span class="value mono">{calibration_result.best_params}</span></div>
            <div class="info-row"><span class="label">Grid Tested</span><span class="value">{len(calibration_result.grid_results)} combinations</span></div>
            <div class="info-row"><span class="label">Elapsed</span><span class="value">{calibration_result.elapsed_seconds:.1f}s</span></div>
            <div class="info-row" style="border:none"><span class="label">Notes</span><span class="value">{calibration_result.notes}</span></div>
        </div>"""

    verdict_cls = "pass" if comparison["decode_rate_delta"] >= 0 else "fail"
    verdict_msg = (
        "✓ Calibration improved or maintained performance — ready for pilot"
        if comparison["decode_rate_delta"] >= 0
        else "⚠ Calibration regressed performance — review parameters"
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Adaptation Report — {customer_id}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'Segoe UI',system-ui,sans-serif;background:#0f1420;color:#e2e8f0;padding:40px}}
.container{{max-width:1000px;margin:0 auto}}
h1{{font-size:1.5rem;margin-bottom:4px;background:linear-gradient(135deg,#22d3ee,#3b82f6);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
h2{{font-size:1rem;color:#94a3b8;margin:28px 0 12px 0;padding-bottom:8px;border-bottom:1px solid rgba(148,163,184,.1)}}
.subtitle{{color:#64748b;font-size:.85rem;margin-bottom:28px}}
.comparison{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:24px}}
.metric-card{{background:#1a2035;border:1px solid rgba(148,163,184,.08);border-radius:12px;padding:16px;text-align:center}}
.metric-card .label{{font-size:.62rem;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:#64748b}}
.metric-card .val{{font-size:1.3rem;font-weight:800;margin-top:4px}}
.metric-card .delta{{font-size:.75rem;margin-top:2px;font-weight:600}}
.green{{color:#10b981}}.red{{color:#ef4444}}.blue{{color:#3b82f6}}.cyan{{color:#22d3ee}}
table{{width:100%;border-collapse:collapse;background:#1a2035;border-radius:10px;overflow:hidden;margin-top:12px}}
th{{font-size:.62rem;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:#64748b;padding:8px 12px;text-align:left;border-bottom:1px solid rgba(148,163,184,.1)}}
td{{padding:7px 12px;font-size:.78rem;border-bottom:1px solid rgba(148,163,184,.05)}}
.mono{{font-family:'Consolas',monospace;font-size:.72rem}}
.card{{background:#1a2035;border:1px solid rgba(148,163,184,.08);border-radius:12px;padding:16px;margin-top:12px}}
.info-row{{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid rgba(148,163,184,.05)}}
.info-row .label{{font-size:.75rem;color:#64748b}}.info-row .value{{font-size:.78rem;font-weight:600}}
.verdict{{padding:16px;border-radius:12px;text-align:center;font-size:1rem;font-weight:700;margin-top:24px}}
.verdict.pass{{background:rgba(16,185,129,.12);color:#10b981}}.verdict.fail{{background:rgba(239,68,68,.12);color:#ef4444}}
.footer{{margin-top:28px;text-align:center;color:#475569;font-size:.72rem}}
</style>
</head>
<body>
<div class="container">
<h1>🔄 Customer Adaptation Report</h1>
<p class="subtitle">{customer_id} • Branch: {branch} • {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</p>

<h2>📊 Before / After Comparison</h2>
<div class="comparison">
  <div class="metric-card">
    <div class="label">Decode Rate</div>
    <div class="val cyan">{bm.decode_rate:.0%} → {tm.decode_rate:.0%}</div>
    <div class="delta {'green' if comparison['decode_rate_delta']>=0 else 'red'}">{comparison['decode_rate_delta']:+.1%}</div>
  </div>
  <div class="metric-card">
    <div class="label">GT Accuracy</div>
    <div class="val cyan">{bm.accuracy:.0%} → {tm.accuracy:.0%}</div>
    <div class="delta {'green' if comparison['accuracy_delta']>=0 else 'red'}">{comparison['accuracy_delta']:+.1%}</div>
  </div>
  <div class="metric-card">
    <div class="label">Avg Latency</div>
    <div class="val cyan">{bm.avg_latency_ms:.0f}ms → {tm.avg_latency_ms:.0f}ms</div>
    <div class="delta {'green' if comparison['latency_delta_ms']<=0 else 'red'}">{comparison['latency_delta_ms']:+.0f}ms</div>
  </div>
</div>

<h2>📋 Category Breakdown</h2>
<table>
<thead><tr><th>Category</th><th>Baseline</th><th>Tuned</th><th>Delta</th></tr></thead>
<tbody>{cat_rows if cat_rows else '<tr><td colspan="4" style="text-align:center;color:#64748b">No category data</td></tr>'}</tbody>
</table>

{cal_html}

<div class="verdict {verdict_cls}">{verdict_msg}</div>

<p class="footer">Trace Pro v0.2.0 — Customer Adaptation Report</p>
</div>
</body>
</html>"""

    path = output_dir / "adaptation_report.html"
    path.write_text(html, encoding="utf-8")

    # Also save JSON version
    import json
    json_path = output_dir / "adaptation_report.json"
    json_data = {
        "customer_id": customer_id,
        "branch": branch,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "baseline": bm.to_dict(),
        "tuned": tm.to_dict(),
        "comparison": comparison,
        "calibration": calibration_result.model_dump() if calibration_result else None,
    }
    json_path.write_text(json.dumps(json_data, indent=2, default=str), encoding="utf-8")

    return str(path)
