"""Mock MES/ERP connector — simulates export of inspection events.

Status: MOCK — demonstrates the integration pattern.
In production, this would send to a real MES/ERP system.
"""

import json
from pathlib import Path
from datetime import datetime, timezone

from packages.core_types.inspection import InspectionRecord


def format_mes_payload(record: InspectionRecord) -> dict:
    """Format an inspection record as a MES/ERP event payload."""
    return {
        "event_type": "INSPECTION_RESULT",
        "timestamp": record.timestamp.isoformat(),
        "station_id": record.station_id,
        "line_id": record.line_id,
        "sample_id": record.sample_id,
        "code_type": record.code_type.value,
        "decoded_value": record.predicted_code,
        "decision": record.decision.value,
        "failure_reason": record.failure_reason,
        "customer_id": record.customer_id,
        "metadata": record.metadata,
    }


def export_to_file(
    records: list[InspectionRecord],
    output_dir: str | Path = "output/mes_export",
) -> Path:
    """Export inspection records to a JSON file (file-based MES mock).

    Args:
        records: Inspection records to export.
        output_dir: Directory for export files.

    Returns:
        Path to the export file.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    payloads = [format_mes_payload(r) for r in records]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"mes_export_{timestamp}.json"
    path.write_text(json.dumps(payloads, indent=2, default=str), encoding="utf-8")
    return path


def export_to_endpoint(
    records: list[InspectionRecord],
    endpoint: str,
) -> dict:
    """Mock REST export — logs what would be sent.

    Status: MOCK — does not make real HTTP requests.
    In production, this would POST to the MES endpoint.
    """
    payloads = [format_mes_payload(r) for r in records]
    # In a real implementation, this would use httpx/requests to POST
    print(f"[MOCK MES] Would POST {len(payloads)} events to {endpoint}")
    return {
        "status": "mock_success",
        "endpoint": endpoint,
        "events_count": len(payloads),
        "note": "MOCK — no real HTTP request was made",
    }
