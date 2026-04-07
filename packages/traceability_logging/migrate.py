"""Migration script — import existing JSON records into SQLite database."""

import json
import sys
from pathlib import Path

# Ensure project root is in path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

from packages.core_types.inspection import InspectionRecord
from packages.traceability_logging.database import InspectionDB


def migrate(output_dir: str = "output"):
    """Read all JSON files from output/results and insert into SQLite."""
    output_path = Path(output_dir)
    results_dir = output_path / "results"
    db = InspectionDB(str(output_path / "trace_pro.db"))

    if not results_dir.exists():
        print(f"No results directory found at {results_dir}")
        return

    json_files = sorted(results_dir.glob("*.json"))
    total = len(json_files)
    inserted = 0
    skipped = 0

    print(f"Found {total} JSON files to migrate...")

    for jf in json_files:
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
            record = InspectionRecord(**data)
            # Check if already exists
            existing = db.query(limit=1, search=record.sample_id)
            if existing and existing[0].sample_id == record.sample_id:
                skipped += 1
                continue
            db.insert(record)
            inserted += 1
        except Exception as e:
            print(f"  SKIP {jf.name}: {e}")
            skipped += 1

    print(f"Migration complete: {inserted} inserted, {skipped} skipped, {total} total")


if __name__ == "__main__":
    output_dir = sys.argv[1] if len(sys.argv) > 1 else "output"
    migrate(output_dir)
