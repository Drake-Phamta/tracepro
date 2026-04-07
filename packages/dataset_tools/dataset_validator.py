"""Dataset validation and split management for training readiness.

Validates manifest integrity, checks image existence, GT coverage,
split balance, and can auto-assign train/val/test splits.
"""

import random
from pathlib import Path
from collections import Counter

from packages.core_types.dataset import DatasetManifest, DatasetSample, SplitStats, TrainingManifest


def validate_manifest(
    manifest: DatasetManifest,
    check_images: bool = True,
) -> tuple[bool, list[str]]:
    """Validate a dataset manifest for training readiness.

    Checks:
      1. Samples not empty
      2. No duplicate sample_ids
      3. Images exist (if check_images=True)
      4. GT coverage
      5. Split distribution (warns if no train split)

    Args:
        manifest: Dataset manifest to validate.
        check_images: Whether to verify image file existence.

    Returns:
        (is_valid, list of errors/warnings)
    """
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Non-empty
    if not manifest.samples:
        errors.append("Manifest has no samples")
        return False, errors

    # 2. Duplicate sample_ids
    ids = [s.sample_id for s in manifest.samples]
    dupes = [sid for sid, cnt in Counter(ids).items() if cnt > 1]
    if dupes:
        errors.append(f"Duplicate sample_ids: {dupes[:5]}")

    # 3. Image existence
    if check_images:
        base = Path(manifest.base_path)
        missing = []
        for s in manifest.samples:
            img_path = base / s.image_path
            if not img_path.exists():
                missing.append(s.sample_id)
        if missing:
            errors.append(f"Missing images: {len(missing)} files not found (first 5: {missing[:5]})")

    # 4. GT coverage
    gt_count = sum(1 for s in manifest.samples if s.gt_code is not None)
    gt_pct = gt_count / len(manifest.samples)
    if gt_pct == 0:
        warnings.append("No ground-truth labels (gt_code) — evaluation will be limited")
    elif gt_pct < 0.5:
        warnings.append(f"Low GT coverage: {gt_pct:.0%} ({gt_count}/{len(manifest.samples)})")

    # 5. Split distribution
    splits = Counter(s.split for s in manifest.samples)
    if "train" not in splits:
        warnings.append("No 'train' split — use suggest_splits() to auto-assign")
    if "val" not in splits:
        warnings.append("No 'val' split — use suggest_splits() to auto-assign")

    all_issues = errors + [f"[WARN] {w}" for w in warnings]
    is_valid = len(errors) == 0
    return is_valid, all_issues


def compute_split_stats(manifest: DatasetManifest) -> SplitStats:
    """Compute split distribution statistics."""
    splits = Counter(s.split for s in manifest.samples)
    gt_count = sum(1 for s in manifest.samples if s.gt_code is not None)
    total = len(manifest.samples)

    return SplitStats(
        train=splits.get("train", 0),
        val=splits.get("val", 0),
        test=splits.get("test", 0),
        total=total,
        gt_coverage=gt_count / total if total else 0.0,
    )


def suggest_splits(
    manifest: DatasetManifest,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> DatasetManifest:
    """Auto-assign train/val/test splits to samples.

    Only reassigns samples currently in the 'test' split (default).
    Preserves existing train/val assignments.

    Args:
        manifest: Input manifest.
        train_ratio: Fraction for training.
        val_ratio: Fraction for validation.
        test_ratio: Fraction for testing.
        seed: Random seed for reproducibility.

    Returns:
        New manifest with updated split assignments.
    """
    rng = random.Random(seed)

    # Separate already-assigned from default
    assigned = [s for s in manifest.samples if s.split in ("train", "val")]
    unassigned = [s for s in manifest.samples if s.split not in ("train", "val")]

    if not unassigned:
        return manifest  # Nothing to assign

    # Shuffle unassigned
    rng.shuffle(unassigned)

    n = len(unassigned)
    n_train = int(n * train_ratio)
    n_val = int(n * val_ratio)

    new_samples = list(assigned)
    for i, sample in enumerate(unassigned):
        if i < n_train:
            new_split = "train"
        elif i < n_train + n_val:
            new_split = "val"
        else:
            new_split = "test"
        new_samples.append(sample.model_copy(update={"split": new_split}))

    return manifest.model_copy(update={"samples": new_samples})


def to_training_manifest(manifest: DatasetManifest) -> TrainingManifest:
    """Convert a DatasetManifest to a TrainingManifest with stats.

    Validates and computes split stats, class distribution, etc.
    """
    is_valid, issues = validate_manifest(manifest, check_images=False)
    stats = compute_split_stats(manifest)

    # Class distribution by code_type
    code_dist = Counter(s.code_type.value for s in manifest.samples)
    # Category distribution
    cat_dist = Counter(s.category or "uncategorized" for s in manifest.samples)

    return TrainingManifest(
        name=manifest.name,
        version=manifest.version,
        description=manifest.description,
        base_path=manifest.base_path,
        samples=manifest.samples,
        metadata=manifest.metadata,
        split_stats=stats,
        class_distribution=dict(code_dist),
        validation_status="valid" if is_valid else "invalid",
        validation_errors=[e for e in issues if not e.startswith("[WARN]")],
    )


def format_validation_report(manifest: DatasetManifest) -> str:
    """Generate a human-readable validation report."""
    is_valid, issues = validate_manifest(manifest)
    stats = compute_split_stats(manifest)

    lines = [
        "=" * 50,
        "  DATASET VALIDATION REPORT",
        "=" * 50,
        f"  Name:          {manifest.name}",
        f"  Version:       {manifest.version}",
        f"  Samples:       {stats.total}",
        f"  GT coverage:   {stats.gt_coverage:.0%}",
        "-" * 50,
        f"  Train:         {stats.train}",
        f"  Val:           {stats.val}",
        f"  Test:          {stats.test}",
        "-" * 50,
        f"  Status:        {'[PASS] VALID' if is_valid else '[FAIL] INVALID'}",
    ]

    if issues:
        lines.append("-" * 50)
        for issue in issues:
            prefix = "  [!]" if issue.startswith("[WARN]") else "  [X]"
            lines.append(f"{prefix} {issue}")

    lines.append("=" * 50)
    return "\n".join(lines)

