"""Session-scoped duplicate barcode value tracker.

Maintains an in-memory dict of seen decoded values per session.
Thread-safe via threading.Lock.
"""

import threading
from datetime import datetime


class DuplicateTracker:
    """Track decoded barcode values to detect duplicates within a session.

    Usage:
        tracker = DuplicateTracker()
        is_dup, first_id, first_ts = tracker.check_and_register(value, sample_id, timestamp)
    """

    def __init__(self) -> None:
        self._seen: dict[str, tuple[str, str]] = {}  # {value: (sample_id, timestamp_iso)}
        self._lock = threading.Lock()

    def check_and_register(
        self,
        decoded_value: str,
        sample_id: str,
        timestamp: datetime,
    ) -> tuple[bool, str | None, str | None]:
        """Check if a decoded value has been seen before and register it.

        Args:
            decoded_value: The decoded barcode string.
            sample_id: Current sample identifier.
            timestamp: Current inspection timestamp.

        Returns:
            Tuple of (is_duplicate, first_seen_sample_id, first_seen_timestamp).
            If not a duplicate, first_seen fields are None.
        """
        with self._lock:
            if decoded_value in self._seen:
                first_id, first_ts = self._seen[decoded_value]
                return True, first_id, first_ts
            # Register as first occurrence
            self._seen[decoded_value] = (sample_id, timestamp.isoformat())
            return False, None, None

    def reset(self) -> None:
        """Clear all tracked values (e.g., at start of a new batch)."""
        with self._lock:
            self._seen.clear()

    @property
    def seen_count(self) -> int:
        """Number of unique values tracked."""
        with self._lock:
            return len(self._seen)
