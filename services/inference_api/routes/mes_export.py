"""MES/ERP mock export route."""

from fastapi import APIRouter
from pydantic import BaseModel

from services.inference_api.dependencies import app_state
from services.mock_mes_connector.connector import export_to_file, export_to_endpoint

router = APIRouter(prefix="/api", tags=["mes"])


class MESExportRequest(BaseModel):
    endpoint: str | None = None  # null = file-based export


@router.post("/mes/export")
def mes_export(request: MESExportRequest | None = None):
    """Export recent inspection results to mock MES/ERP.

    If endpoint is provided, simulates REST export.
    Otherwise, exports to a JSON file.
    """
    records = app_state.pipeline.logger.list_results(limit=100)

    if not records:
        return {"status": "no_records", "message": "No inspection records to export"}

    if request and request.endpoint:
        result = export_to_endpoint(records, request.endpoint)
        return result
    else:
        path = export_to_file(records)
        return {
            "status": "exported",
            "format": "file",
            "path": str(path),
            "records_count": len(records),
        }
