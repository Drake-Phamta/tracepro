"""Experiment tracking — capture adaptation experiment configs and results.

Storage: experiments/{experiment_id}.yaml
"""

import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from packages.model_registry.registry import MetricsSnapshot


class ExperimentConfig(BaseModel):
    """Configuration for an adaptation experiment."""
    experiment_id: str = Field(default_factory=lambda: f"exp-{uuid.uuid4().hex[:8]}")
    branch: str = "barcode_core"
    customer_id: str = ""
    dataset_name: str = ""
    dataset_version: str = "1.0.0"
    training_config: dict = Field(default_factory=dict)
    decoder_backend: str = "enhanced"
    notes: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ExperimentResult(BaseModel):
    """Full result of an adaptation experiment."""
    config: ExperimentConfig
    baseline_model_id: str = ""
    tuned_model_id: str = ""
    before_metrics: MetricsSnapshot = Field(default_factory=MetricsSnapshot)
    after_metrics: MetricsSnapshot = Field(default_factory=MetricsSnapshot)
    improvement: dict = Field(default_factory=dict)
    artifact_paths: list[str] = Field(default_factory=list)
    status: str = "pending"  # pending, running, completed, failed
    completed_at: str | None = None
    error: str | None = None


def save_experiment(result: ExperimentResult, experiments_dir: str | Path = "experiments") -> Path:
    """Save an experiment result to a YAML file."""
    experiments_dir = Path(experiments_dir)
    experiments_dir.mkdir(parents=True, exist_ok=True)

    path = experiments_dir / f"{result.config.experiment_id}.yaml"
    data = result.model_dump(mode="json")
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)

    return path


def load_experiment(experiment_id: str, experiments_dir: str | Path = "experiments") -> ExperimentResult | None:
    """Load an experiment result from disk."""
    path = Path(experiments_dir) / f"{experiment_id}.yaml"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return ExperimentResult(**data)


def list_experiments(experiments_dir: str | Path = "experiments") -> list[ExperimentResult]:
    """List all saved experiments, sorted by creation time."""
    experiments_dir = Path(experiments_dir)
    if not experiments_dir.exists():
        return []

    results = []
    for path in sorted(experiments_dir.glob("exp-*.yaml")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            results.append(ExperimentResult(**data))
        except Exception:
            continue

    return results


def format_experiment_table(experiments: list[ExperimentResult]) -> str:
    """Format experiments as a human-readable table."""
    if not experiments:
        return "No experiments recorded."

    lines = [
        f"{'ID':<20} {'Branch':<15} {'Customer':<12} {'Status':<10} {'Before':>8} {'After':>8} {'Delta':>7}",
        "-" * 85,
    ]
    for e in experiments:
        before = f"{e.before_metrics.decode_rate:.1%}"
        after = f"{e.after_metrics.decode_rate:.1%}" if e.status == "completed" else "—"
        delta = f"{e.after_metrics.decode_rate - e.before_metrics.decode_rate:+.1%}" if e.status == "completed" else "—"
        lines.append(
            f"{e.config.experiment_id:<20} {e.config.branch:<15} {e.config.customer_id:<12} "
            f"{e.status:<10} {before:>8} {after:>8} {delta:>7}"
        )
    return "\n".join(lines)
