"""Model registry — file-based model versioning for Trace Pro.

Tracks baseline and calibrated/tuned model entries with metrics snapshots.
Storage: models/registry.yaml
"""

import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class MetricsSnapshot(BaseModel):
    """Frozen metrics at registration time."""
    decode_rate: float = 0.0
    accuracy: float = 0.0
    ok_rate: float = 0.0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    total_samples: int = 0
    category_breakdown: dict[str, float] = Field(default_factory=dict)


class ModelEntry(BaseModel):
    """One entry in the model registry."""
    model_id: str = Field(default_factory=lambda: f"model-{uuid.uuid4().hex[:8]}")
    name: str = ""
    branch: str = "barcode_core"
    version: str = "1.0.0"
    customer_id: str = "baseline"
    description: str = ""
    decoder_backend: str = "enhanced"
    calibration_params: dict = Field(default_factory=dict)
    metrics: MetricsSnapshot = Field(default_factory=MetricsSnapshot)
    artifact_paths: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tags: list[str] = Field(default_factory=list)


class ModelRegistry:
    """File-based model registry.

    Stores entries in a YAML file for simplicity.
    No external dependencies (no MLflow/W&B).
    """

    def __init__(self, registry_dir: str | Path = "models"):
        self.registry_dir = Path(registry_dir)
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.registry_dir / "registry.yaml"
        self._entries: list[ModelEntry] = []
        self._load()

    def _load(self):
        """Load registry from YAML file."""
        if self.registry_file.exists():
            with open(self.registry_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            raw_entries = data.get("models", [])
            self._entries = [ModelEntry(**e) for e in raw_entries]
        else:
            self._entries = []
            self._ensure_baseline()

    def _save(self):
        """Persist registry to YAML file."""
        data = {
            "version": "1.0.0",
            "models": [e.model_dump(mode="json") for e in self._entries],
        }
        with open(self.registry_file, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)

    def _ensure_baseline(self):
        """Create baseline model entry if none exists."""
        if not self._entries:
            baseline = ModelEntry(
                model_id="baseline-enhanced-v1",
                name="Enhanced Decoder Baseline",
                branch="barcode_core",
                version="1.0.0",
                customer_id="baseline",
                description="Default EnhancedDecoder with 8-pass preprocessing. No customer calibration.",
                decoder_backend="enhanced",
                tags=["baseline", "default"],
            )
            self._entries.append(baseline)
            self._save()

    def register(self, entry: ModelEntry) -> ModelEntry:
        """Register a new model entry."""
        # Ensure unique model_id
        existing_ids = {e.model_id for e in self._entries}
        if entry.model_id in existing_ids:
            entry.model_id = f"{entry.model_id}-{uuid.uuid4().hex[:4]}"
        self._entries.append(entry)
        self._save()
        return entry

    def list_models(
        self,
        branch: str | None = None,
        customer_id: str | None = None,
    ) -> list[ModelEntry]:
        """List all models, optionally filtered."""
        result = self._entries
        if branch:
            result = [e for e in result if e.branch == branch]
        if customer_id:
            result = [e for e in result if e.customer_id == customer_id]
        return result

    def get(self, model_id: str) -> ModelEntry | None:
        """Get a model by ID."""
        for e in self._entries:
            if e.model_id == model_id:
                return e
        return None

    def get_baseline(self, branch: str = "barcode_core") -> ModelEntry | None:
        """Get the baseline model for a given branch."""
        for e in self._entries:
            if e.branch == branch and "baseline" in e.tags:
                return e
        return None

    def get_latest(
        self,
        branch: str = "barcode_core",
        customer_id: str | None = None,
    ) -> ModelEntry | None:
        """Get the most recently registered model for a branch/customer."""
        candidates = [e for e in self._entries if e.branch == branch]
        if customer_id:
            candidates = [e for e in candidates if e.customer_id == customer_id]
        return candidates[-1] if candidates else None

    def compare(self, model_id_a: str, model_id_b: str) -> dict:
        """Compare metrics between two model entries."""
        a = self.get(model_id_a)
        b = self.get(model_id_b)
        if not a or not b:
            return {"error": "One or both models not found"}

        ma = a.metrics
        mb = b.metrics
        return {
            "model_a": {"id": a.model_id, "name": a.name},
            "model_b": {"id": b.model_id, "name": b.name},
            "decode_rate_delta": mb.decode_rate - ma.decode_rate,
            "accuracy_delta": mb.accuracy - ma.accuracy,
            "latency_delta_ms": mb.avg_latency_ms - ma.avg_latency_ms,
            "metrics_a": ma.model_dump(),
            "metrics_b": mb.model_dump(),
        }

    def format_table(self) -> str:
        """Format registry as a human-readable table."""
        if not self._entries:
            return "No models registered."

        lines = [
            f"{'ID':<25} {'Branch':<15} {'Customer':<12} {'Decode%':>8} {'Accuracy':>9} {'Tags':<20}",
            "-" * 95,
        ]
        for e in self._entries:
            tags = ", ".join(e.tags[:3]) if e.tags else ""
            lines.append(
                f"{e.model_id:<25} {e.branch:<15} {e.customer_id:<12} "
                f"{e.metrics.decode_rate:>7.1%} {e.metrics.accuracy:>8.1%} {tags:<20}"
            )
        return "\n".join(lines)
