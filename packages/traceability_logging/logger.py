"""Inspection result logger — saves records to JSON files and SQLite database."""

import json
import shutil
from pathlib import Path
from datetime import datetime

from packages.core_types.inspection import InspectionRecord
from packages.core_types.enums import Decision
from packages.traceability_logging.database import InspectionDB


class InspectionLogger:
    """Saves inspection records as JSON and to SQLite, organizes NG artifacts.

    Directory structure under output_dir:
        results/          — all inspection record JSON files
        ng/               — copies of NG images and their records
        artifacts/        — raw images, crops, etc.
        trace_pro.db      — SQLite database
    """

    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.results_dir = self.output_dir / "results"
        self.ng_dir = self.output_dir / "ng"
        self.artifacts_dir = self.output_dir / "artifacts"

        for d in [self.results_dir, self.ng_dir, self.artifacts_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Initialize SQLite database
        self.db = InspectionDB(str(self.output_dir / "trace_pro.db"))

    def save_record(self, record: InspectionRecord, shift_id: str = None, batch_id: str = None) -> Path:
        """Save an inspection record to both JSON file and SQLite.

        Returns:
            Path to the saved JSON file.
        """
        filename = f"{record.sample_id}_{record.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        path = self.results_dir / filename
        path.write_text(record.model_dump_json(indent=2), encoding="utf-8")

        # If NG, also save to the NG folder
        if record.decision == Decision.NG:
            self._save_ng_artifact(record, filename)

        # Save to SQLite
        try:
            self.db.insert(record, shift_id=shift_id, batch_id=batch_id)
        except Exception:
            pass  # Don't break if DB write fails

        return path

    def _save_ng_artifact(self, record: InspectionRecord, filename: str):
        """Copy NG record and source image to the NG review folder."""
        ng_record_path = self.ng_dir / filename
        ng_record_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")

        # Copy source image if it exists
        src = Path(record.source_image_path)
        if src.exists():
            dest = self.ng_dir / f"{record.sample_id}_{src.name}"
            shutil.copy2(src, dest)

    def list_results(self, limit: int = 100, offset: int = 0) -> list[InspectionRecord]:
        """Load inspection records from SQLite (fast, paginated)."""
        try:
            return self.db.query(limit=limit, offset=offset)
        except Exception:
            # Fallback to file-based loading
            return self._list_results_from_files(limit)

    def list_ng_results(self, limit: int = 100) -> list[InspectionRecord]:
        """Load NG-only inspection records from SQLite."""
        try:
            return self.db.query(limit=limit, decision="NG")
        except Exception:
            return self._list_ng_from_files(limit)

    def _list_results_from_files(self, limit: int = 100) -> list[InspectionRecord]:
        """Fallback: load from JSON files."""
        records = []
        json_files = sorted(self.results_dir.glob("*.json"), reverse=True)
        for jf in json_files[:limit]:
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
                records.append(InspectionRecord(**data))
            except Exception:
                continue
        return records

    def _list_ng_from_files(self, limit: int = 100) -> list[InspectionRecord]:
        """Fallback: load NG from JSON files."""
        records = []
        json_files = sorted(self.ng_dir.glob("*.json"), reverse=True)
        for jf in json_files[:limit]:
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
                records.append(InspectionRecord(**data))
            except Exception:
                continue
        return records
