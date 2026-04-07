"""SQLite backend for inspection record storage — fast queries and pagination."""

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from packages.core_types.inspection import InspectionRecord


class InspectionDB:
    """Thread-safe SQLite database for inspection records.

    Provides fast querying, filtering, and pagination capabilities
    that scale beyond file-based JSON storage.
    """

    def __init__(self, db_path: str = "output/trace_pro.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._init_schema()

    def _get_conn(self) -> sqlite3.Connection:
        """Get thread-local connection."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            self._local.conn = sqlite3.connect(
                str(self.db_path),
                check_same_thread=False,
                timeout=10,
            )
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute("PRAGMA journal_mode=WAL")
            self._local.conn.execute("PRAGMA synchronous=NORMAL")
        return self._local.conn

    def _init_schema(self):
        """Create tables and indexes if they don't exist."""
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS inspections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                customer_id TEXT DEFAULT 'default',
                use_case TEXT DEFAULT 'general',
                station_id TEXT DEFAULT 'demo-station-01',
                line_id TEXT DEFAULT 'demo-line-01',
                source_image_path TEXT,
                raw_image_path TEXT,
                crop_paths TEXT,
                code_type TEXT DEFAULT 'UNKNOWN',
                gt_code TEXT,
                predicted_code TEXT,
                decode_status TEXT DEFAULT 'SKIPPED',
                decision TEXT DEFAULT 'UNDETERMINED',
                failure_reason TEXT,
                confidence REAL,
                latency_ms REAL,
                category TEXT,
                validation_warning INTEGER DEFAULT 0,
                validation_rule_applied TEXT,
                duplicate_of TEXT,
                decoder_backend TEXT,
                ocr_text TEXT,
                ocr_confidence REAL,
                quality_grade TEXT,
                quality_grade_numeric REAL,
                grade_parameters TEXT,
                metadata TEXT DEFAULT '{}',
                shift_id TEXT,
                batch_id TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_inspections_timestamp ON inspections(timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_inspections_decision ON inspections(decision);
            CREATE INDEX IF NOT EXISTS idx_inspections_sample_id ON inspections(sample_id);
            CREATE INDEX IF NOT EXISTS idx_inspections_shift_id ON inspections(shift_id);

            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shift_id TEXT UNIQUE NOT NULL,
                operator TEXT,
                batch_id TEXT,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                total_scans INTEGER DEFAULT 0,
                total_ok INTEGER DEFAULT 0,
                total_ng INTEGER DEFAULT 0,
                notes TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_shifts_started ON shifts(started_at DESC);
        """)
        conn.commit()

    def insert(self, record: InspectionRecord, shift_id: str = None, batch_id: str = None) -> int:
        """Insert an inspection record. Returns the row id."""
        conn = self._get_conn()
        data = record.model_dump(mode="json")
        cursor = conn.execute("""
            INSERT INTO inspections (
                sample_id, timestamp, customer_id, use_case, station_id, line_id,
                source_image_path, raw_image_path, crop_paths, code_type,
                gt_code, predicted_code, decode_status, decision, failure_reason,
                confidence, latency_ms, category, validation_warning,
                validation_rule_applied, duplicate_of, decoder_backend,
                ocr_text, ocr_confidence, quality_grade, quality_grade_numeric,
                grade_parameters, metadata, shift_id, batch_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["sample_id"],
            data["timestamp"],
            data.get("customer_id", "default"),
            data.get("use_case", "general"),
            data.get("station_id", "demo-station-01"),
            data.get("line_id", "demo-line-01"),
            data.get("source_image_path"),
            data.get("raw_image_path"),
            json.dumps(data.get("crop_paths", [])),
            data.get("code_type", "UNKNOWN"),
            data.get("gt_code"),
            data.get("predicted_code"),
            data.get("decode_status", "SKIPPED"),
            data.get("decision", "UNDETERMINED"),
            data.get("failure_reason"),
            data.get("confidence"),
            data.get("latency_ms"),
            data.get("category"),
            1 if data.get("validation_warning") else 0,
            data.get("validation_rule_applied"),
            data.get("duplicate_of"),
            data.get("decoder_backend"),
            data.get("ocr_text"),
            data.get("ocr_confidence"),
            data.get("quality_grade"),
            data.get("quality_grade_numeric"),
            json.dumps(data.get("grade_parameters")) if data.get("grade_parameters") else None,
            json.dumps(data.get("metadata", {})),
            shift_id,
            batch_id,
        ))
        conn.commit()
        return cursor.lastrowid

    def _row_to_record(self, row: sqlite3.Row) -> InspectionRecord:
        """Convert a database row to an InspectionRecord."""
        d = dict(row)
        # Parse JSON fields
        d["crop_paths"] = json.loads(d.get("crop_paths") or "[]")
        d["grade_parameters"] = json.loads(d["grade_parameters"]) if d.get("grade_parameters") else None
        d["metadata"] = json.loads(d.get("metadata") or "{}")
        d["validation_warning"] = bool(d.get("validation_warning", 0))
        # Remove DB-only fields
        d.pop("id", None)
        d.pop("shift_id", None)
        d.pop("batch_id", None)
        return InspectionRecord(**d)

    def query(
        self,
        limit: int = 100,
        offset: int = 0,
        decision: Optional[str] = None,
        shift_id: Optional[str] = None,
        search: Optional[str] = None,
    ) -> list[InspectionRecord]:
        """Query inspection records with filtering and pagination."""
        conn = self._get_conn()
        conditions = []
        params = []

        if decision:
            conditions.append("decision = ?")
            params.append(decision)
        if shift_id:
            conditions.append("shift_id = ?")
            params.append(shift_id)
        if search:
            conditions.append("(sample_id LIKE ? OR predicted_code LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM inspections {where} ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = conn.execute(sql, params).fetchall()
        return [self._row_to_record(row) for row in rows]

    def count(self, decision: Optional[str] = None, shift_id: Optional[str] = None) -> int:
        """Count records with optional filtering."""
        conn = self._get_conn()
        conditions = []
        params = []
        if decision:
            conditions.append("decision = ?")
            params.append(decision)
        if shift_id:
            conditions.append("shift_id = ?")
            params.append(shift_id)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return conn.execute(f"SELECT COUNT(*) FROM inspections {where}", params).fetchone()[0]

    def delete_by_sample_id(self, sample_id: str) -> int:
        """Delete records by sample_id. Returns count of deleted rows."""
        conn = self._get_conn()
        cursor = conn.execute("DELETE FROM inspections WHERE sample_id = ?", (sample_id,))
        conn.commit()
        return cursor.rowcount

    def delete_ng(self) -> int:
        """Delete all NG records. Returns count of deleted rows."""
        conn = self._get_conn()
        cursor = conn.execute("DELETE FROM inspections WHERE decision = 'NG'")
        conn.commit()
        return cursor.rowcount

    def stats(self, shift_id: Optional[str] = None) -> dict:
        """Get aggregate statistics."""
        conn = self._get_conn()
        where = "WHERE shift_id = ?" if shift_id else ""
        params = [shift_id] if shift_id else []

        row = conn.execute(f"""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN decision = 'OK' THEN 1 ELSE 0 END) as ok_count,
                SUM(CASE WHEN decision = 'NG' THEN 1 ELSE 0 END) as ng_count,
                SUM(CASE WHEN decode_status = 'SUCCESS' THEN 1 ELSE 0 END) as success_count,
                AVG(latency_ms) as avg_latency
            FROM inspections {where}
        """, params).fetchone()

        total = row["total"] or 0
        return {
            "total": total,
            "ok": row["ok_count"] or 0,
            "ng": row["ng_count"] or 0,
            "success": row["success_count"] or 0,
            "read_rate": (row["success_count"] or 0) / total if total > 0 else 0,
            "avg_latency_ms": round(row["avg_latency"] or 0, 2),
        }

    def close(self):
        """Close thread-local database connection."""
        if hasattr(self._local, "conn") and self._local.conn is not None:
            try:
                self._local.conn.close()
            except Exception:
                pass
            self._local.conn = None
