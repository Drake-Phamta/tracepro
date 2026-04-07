"""Unit tests for DuplicateTracker and duplicate detection."""

import pytest
from datetime import datetime, timezone

from packages.decision_engine.tracker import DuplicateTracker


class TestDuplicateTracker:
    """Tests for DuplicateTracker."""

    def test_first_scan_not_duplicate(self):
        """First scan of a value should not be a duplicate."""
        tracker = DuplicateTracker()
        ts = datetime.now(timezone.utc)
        is_dup, first_id, first_ts = tracker.check_and_register(
            "TRACE-0001-AABBCCDD", "sample_001", ts
        )
        assert is_dup is False
        assert first_id is None
        assert first_ts is None
        assert tracker.seen_count == 1

    def test_second_scan_is_duplicate(self):
        """Second scan of same value should be flagged as duplicate with correct reference."""
        tracker = DuplicateTracker()
        ts1 = datetime(2026, 3, 22, 10, 0, 0, tzinfo=timezone.utc)
        ts2 = datetime(2026, 3, 22, 10, 1, 0, tzinfo=timezone.utc)

        # First scan
        tracker.check_and_register("TRACE-0001-AABBCCDD", "sample_001", ts1)

        # Second scan — same value, different sample
        is_dup, first_id, first_ts = tracker.check_and_register(
            "TRACE-0001-AABBCCDD", "sample_002", ts2
        )
        assert is_dup is True
        assert first_id == "sample_001"
        assert first_ts == ts1.isoformat()
        assert tracker.seen_count == 1  # Still only 1 unique value

    def test_different_values_not_duplicate(self):
        """Different decoded values should not be flagged as duplicates."""
        tracker = DuplicateTracker()
        ts = datetime.now(timezone.utc)

        tracker.check_and_register("VALUE-A", "sample_001", ts)
        is_dup, _, _ = tracker.check_and_register("VALUE-B", "sample_002", ts)

        assert is_dup is False
        assert tracker.seen_count == 2

    def test_reset_clears_tracker(self):
        """Reset should clear all tracked values."""
        tracker = DuplicateTracker()
        ts = datetime.now(timezone.utc)

        tracker.check_and_register("VALUE-A", "sample_001", ts)
        assert tracker.seen_count == 1

        tracker.reset()
        assert tracker.seen_count == 0

        # Same value after reset should not be duplicate
        is_dup, _, _ = tracker.check_and_register("VALUE-A", "sample_002", ts)
        assert is_dup is False
