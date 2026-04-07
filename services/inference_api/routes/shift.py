"""Shift/Batch management routes — operator shift tracking and batch grouping."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.inference_api.dependencies import app_state

router = APIRouter(prefix="/api/shift", tags=["shift"])


class ShiftStartRequest(BaseModel):
    operator: str = "Operator"
    batch_id: str = ""
    notes: str = ""


class ShiftEndRequest(BaseModel):
    notes: str = ""


# In-memory current shift state (persisted to SQLite)
_current_shift: dict | None = None


def _restore_active_shift():
    """Restore active shift from SQLite on server restart."""
    global _current_shift
    try:
        db = app_state.pipeline.logger.db
        conn = db._get_conn()
        row = conn.execute(
            "SELECT * FROM shifts WHERE ended_at IS NULL ORDER BY started_at DESC LIMIT 1"
        ).fetchone()
        if row:
            _current_shift = {
                "shift_id": row["shift_id"],
                "operator": row["operator"] or "Operator",
                "batch_id": row["batch_id"] or row["shift_id"],
                "started_at": row["started_at"],
                "ended_at": None,
                "notes": row["notes"] or "",
            }
    except Exception:
        pass


# Auto-restore on import
_restore_active_shift()


@router.post("/start")
def start_shift(req: ShiftStartRequest):
    """Start a new production shift."""
    global _current_shift

    if _current_shift:
        # Auto-end current shift before starting a new one
        _end_current_shift()

    shift_id = f"shift_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    _current_shift = {
        "shift_id": shift_id,
        "operator": req.operator,
        "batch_id": req.batch_id or shift_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "ended_at": None,
        "notes": req.notes,
    }

    # Save to SQLite
    try:
        db = app_state.pipeline.logger.db
        conn = db._get_conn()
        conn.execute("""
            INSERT INTO shifts (shift_id, operator, batch_id, started_at, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (shift_id, req.operator, _current_shift["batch_id"], _current_shift["started_at"], req.notes))
        conn.commit()
    except Exception:
        pass

    # Broadcast shift start via WebSocket
    app_state.event_bus.emit("shift_update", {
        "type": "shift_started",
        **_current_shift,
    })

    return {"status": "ok", "shift": _current_shift}


@router.post("/end")
def end_shift(req: ShiftEndRequest):
    """End the current production shift."""
    global _current_shift

    if not _current_shift:
        raise HTTPException(status_code=400, detail="No active shift to end")

    result = _end_current_shift(req.notes)
    return {"status": "ok", "shift": result}


def _end_current_shift(notes: str = "") -> dict:
    """Internal: end current shift and persist stats."""
    global _current_shift

    ended_at = datetime.now(timezone.utc).isoformat()
    shift_id = _current_shift["shift_id"]

    # Get stats for this shift
    try:
        db = app_state.pipeline.logger.db
        stats = db.stats(shift_id=shift_id)

        conn = db._get_conn()
        conn.execute("""
            UPDATE shifts SET ended_at = ?, total_scans = ?, total_ok = ?, total_ng = ?, notes = COALESCE(notes, '') || ?
            WHERE shift_id = ?
        """, (ended_at, stats.get("total", 0), stats.get("ok", 0), stats.get("ng", 0), notes, shift_id))
        conn.commit()
    except Exception:
        stats = {}

    result = {**_current_shift, "ended_at": ended_at, "stats": stats, "notes": notes}
    _current_shift = None

    # Broadcast shift end via WebSocket
    app_state.event_bus.emit("shift_update", {
        "type": "shift_ended",
        **result,
    })

    return result


@router.get("/current")
def get_current_shift():
    """Get current active shift info."""
    if _current_shift:
        # Enrich with live stats
        try:
            stats = app_state.pipeline.logger.db.stats(shift_id=_current_shift["shift_id"])
        except Exception:
            stats = {}
        return {**_current_shift, "stats": stats, "active": True}
    return {"active": False}


@router.get("/history")
def get_shift_history(limit: int = 20):
    """List past shifts with summary stats."""
    try:
        db = app_state.pipeline.logger.db
        conn = db._get_conn()
        rows = conn.execute(
            "SELECT * FROM shifts ORDER BY started_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return {
            "count": len(rows),
            "shifts": [dict(row) for row in rows],
        }
    except Exception:
        return {"count": 0, "shifts": []}
