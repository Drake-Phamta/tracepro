"""Export routes — CSV download and PDF report generation."""

import csv
import io
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import StreamingResponse, HTMLResponse

from services.inference_api.dependencies import app_state

router = APIRouter(prefix="/api/export", tags=["export"])

# CSV columns to export
_CSV_COLS = [
    "sample_id", "timestamp", "customer_id", "station_id",
    "code_type", "predicted_code", "decode_status", "decision",
    "failure_reason", "confidence", "latency_ms", "decoder_backend",
    "validation_warning", "duplicate_of", "category",
]


@router.get("/csv")
def export_csv(filter: str | None = None):
    """Export inspection results as CSV download.

    Args:
        filter: If 'ng', export only NG results.
    """
    if filter == "ng":
        records = app_state.pipeline.logger.list_ng_results(limit=10000)
        filename = f"tracepro_ng_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    else:
        records = app_state.pipeline.logger.list_results(limit=10000)
        filename = f"tracepro_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_CSV_COLS)

    for r in records:
        d = r.model_dump(mode="json")
        row = []
        for col in _CSV_COLS:
            val = d.get(col, "")
            if val is None:
                val = ""
            row.append(val)
        writer.writerow(row)

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/pdf")
def export_pdf():
    """Generate a styled HTML inspection report (printable as PDF via browser).

    Opens as an HTML page; the user can Ctrl+P to save as PDF.
    """
    records = app_state.pipeline.logger.list_results(limit=10000)
    ng_records = [r for r in records if r.decision and r.decision.value == "NG"]

    total = len(records)
    ok_count = sum(1 for r in records if r.decision and r.decision.value == "OK")
    ng_count = len(ng_records)
    success_count = sum(1 for r in records if r.decode_status == "SUCCESS")
    read_rate = (success_count / total * 100) if total > 0 else 0
    latencies = [r.latency_ms for r in records if r.latency_ms is not None]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0

    rows_html = ""
    for r in records:
        d = r.model_dump(mode="json")
        dec = d.get("decision", "—")
        dec_cls = "ok" if dec == "OK" else "ng"
        ts = ""
        if d.get("timestamp"):
            try:
                ts = datetime.fromisoformat(d["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                ts = str(d["timestamp"])[:19]
        rows_html += f"""<tr>
            <td>{d.get('sample_id','')}</td>
            <td>{ts}</td>
            <td>{d.get('code_type','')}</td>
            <td style="max-width:200px;overflow:hidden;text-overflow:ellipsis">{d.get('predicted_code','') or '—'}</td>
            <td class="{dec_cls}">{dec}</td>
            <td>{d.get('latency_ms','') and f"{d['latency_ms']:.1f}ms" or '—'}</td>
            <td>{d.get('decoder_backend','')}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html><head>
  <meta charset="UTF-8">
  <title>Trace-Pro Inspection Report</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f5f5f5; padding: 40px; color: #333; }}
    .report {{ max-width: 1100px; margin: 0 auto; background: white; border-radius: 8px; box-shadow: 0 2px 20px rgba(0,0,0,0.1); overflow: hidden; }}
    .report-header {{ background: linear-gradient(135deg, #1a1a2e, #16213e); color: white; padding: 30px 40px; }}
    .report-header h1 {{ font-size: 1.5rem; margin-bottom: 4px; }}
    .report-header p {{ opacity: 0.7; font-size: 0.85rem; }}
    .stats {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 16px; padding: 24px 40px; background: #fafafa; border-bottom: 1px solid #eee; }}
    .stat {{ text-align: center; }}
    .stat-value {{ font-size: 1.8rem; font-weight: 700; }}
    .stat-label {{ font-size: 0.75rem; color: #888; text-transform: uppercase; }}
    .stat-green {{ color: #00c853; }}
    .stat-red {{ color: #ff1744; }}
    .stat-blue {{ color: #2979ff; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th {{ background: #f0f0f0; padding: 10px 12px; text-align: left; font-size: 0.8rem; text-transform: uppercase; color: #666; }}
    td {{ padding: 8px 12px; border-bottom: 1px solid #eee; font-size: 0.85rem; }}
    tr:hover {{ background: #f9f9f9; }}
    .ok {{ color: #00c853; font-weight: 700; }}
    .ng {{ color: #ff1744; font-weight: 700; }}
    .report-footer {{ padding: 16px 40px; text-align: center; color: #aaa; font-size: 0.75rem; }}
    @media print {{ body {{ padding: 0; background: white; }} .report {{ box-shadow: none; }} }}
  </style>
</head><body>
  <div class="report">
    <div class="report-header">
      <h1>◇ Trace Pro — Inspection Report</h1>
      <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Total Records: {total}</p>
    </div>
    <div class="stats">
      <div class="stat"><div class="stat-value stat-blue">{total}</div><div class="stat-label">Total Scans</div></div>
      <div class="stat"><div class="stat-value stat-green">{ok_count}</div><div class="stat-label">OK</div></div>
      <div class="stat"><div class="stat-value stat-red">{ng_count}</div><div class="stat-label">NG</div></div>
      <div class="stat"><div class="stat-value">{read_rate:.1f}%</div><div class="stat-label">Read Rate</div></div>
      <div class="stat"><div class="stat-value">{avg_latency:.0f}ms</div><div class="stat-label">Avg Latency</div></div>
    </div>
    <table>
      <thead><tr>
        <th>Sample ID</th><th>Timestamp</th><th>Type</th><th>Decoded Value</th><th>Decision</th><th>Latency</th><th>Decoder</th>
      </tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    <div class="report-footer">Trace Pro v1.1.0 — Industrial QR/DataMatrix Inspection System</div>
  </div>
</body></html>"""

    return HTMLResponse(content=html)
