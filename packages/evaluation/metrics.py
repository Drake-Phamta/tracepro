"""Evaluation metrics for benchmark results — with category breakdowns and latency."""

from dataclasses import dataclass, field
from packages.core_types.inspection import InspectionRecord
from packages.core_types.enums import DecodeStatus, Decision


@dataclass
class CategoryMetrics:
    """Metrics for a single benchmark category (e.g., blur, glare)."""
    category: str = ""
    total: int = 0
    decode_success: int = 0
    decode_failure: int = 0
    decision_ok: int = 0
    decision_ng: int = 0
    gt_match: int = 0
    gt_mismatch: int = 0

    @property
    def decode_rate(self) -> float:
        return self.decode_success / self.total if self.total else 0.0

    @property
    def accuracy(self) -> float:
        avail = self.gt_match + self.gt_mismatch
        return self.gt_match / avail if avail else 0.0

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "total": self.total,
            "decode_success": self.decode_success,
            "decode_failure": self.decode_failure,
            "decode_rate": round(self.decode_rate, 4),
            "decision_ok": self.decision_ok,
            "decision_ng": self.decision_ng,
            "gt_match": self.gt_match,
            "gt_mismatch": self.gt_mismatch,
            "accuracy": round(self.accuracy, 4),
        }


@dataclass
class BenchmarkMetrics:
    """Summary metrics from a benchmark run."""
    total_samples: int = 0
    decode_success: int = 0
    decode_failure: int = 0
    decode_skipped: int = 0
    decision_ok: int = 0
    decision_ng: int = 0
    decision_undetermined: int = 0
    gt_match: int = 0
    gt_mismatch: int = 0
    gt_unavailable: int = 0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    category_metrics: list[CategoryMetrics] = field(default_factory=list)

    @property
    def decode_rate(self) -> float:
        if self.total_samples == 0:
            return 0.0
        return self.decode_success / self.total_samples

    @property
    def accuracy(self) -> float:
        """GT-match accuracy (only among samples with GT available)."""
        available = self.gt_match + self.gt_mismatch
        if available == 0:
            return 0.0
        return self.gt_match / available

    @property
    def ok_rate(self) -> float:
        if self.total_samples == 0:
            return 0.0
        return self.decision_ok / self.total_samples

    def to_dict(self) -> dict:
        return {
            "total_samples": self.total_samples,
            "decode_success": self.decode_success,
            "decode_failure": self.decode_failure,
            "decode_skipped": self.decode_skipped,
            "decode_rate": round(self.decode_rate, 4),
            "decision_ok": self.decision_ok,
            "decision_ng": self.decision_ng,
            "decision_undetermined": self.decision_undetermined,
            "ok_rate": round(self.ok_rate, 4),
            "gt_match": self.gt_match,
            "gt_mismatch": self.gt_mismatch,
            "gt_unavailable": self.gt_unavailable,
            "accuracy": round(self.accuracy, 4),
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "p95_latency_ms": round(self.p95_latency_ms, 2),
            "category_breakdown": [c.to_dict() for c in self.category_metrics],
        }


def compute_metrics(records: list[InspectionRecord]) -> BenchmarkMetrics:
    """Compute benchmark metrics from a list of inspection records."""
    m = BenchmarkMetrics(total_samples=len(records))

    latencies: list[float] = []
    category_data: dict[str, CategoryMetrics] = {}

    for r in records:
        # Category tracking
        cat = r.category or "uncategorized"
        if cat not in category_data:
            category_data[cat] = CategoryMetrics(category=cat)
        cm = category_data[cat]
        cm.total += 1

        # Decode status
        if r.decode_status == DecodeStatus.SUCCESS:
            m.decode_success += 1
            cm.decode_success += 1
        elif r.decode_status == DecodeStatus.FAILURE:
            m.decode_failure += 1
            cm.decode_failure += 1
        else:
            m.decode_skipped += 1

        # Decision
        if r.decision == Decision.OK:
            m.decision_ok += 1
            cm.decision_ok += 1
        elif r.decision == Decision.NG:
            m.decision_ng += 1
            cm.decision_ng += 1
        else:
            m.decision_undetermined += 1

        # GT comparison
        if r.gt_code is not None:
            if r.predicted_code == r.gt_code:
                m.gt_match += 1
                cm.gt_match += 1
            else:
                m.gt_mismatch += 1
                cm.gt_mismatch += 1
        else:
            m.gt_unavailable += 1

        # Latency
        if r.latency_ms is not None:
            latencies.append(r.latency_ms)

    # Compute latency stats
    if latencies:
        m.avg_latency_ms = sum(latencies) / len(latencies)
        sorted_lat = sorted(latencies)
        p95_idx = min(int(len(sorted_lat) * 0.95), len(sorted_lat) - 1)
        m.p95_latency_ms = sorted_lat[p95_idx]

    # Sort categories by decode rate ascending (worst first)
    m.category_metrics = sorted(
        category_data.values(),
        key=lambda c: c.decode_rate,
    )

    return m
