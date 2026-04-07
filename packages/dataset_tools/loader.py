"""Dataset manifest loader and sample iterator."""

from pathlib import Path
from PIL import Image
import yaml

from packages.core_types.dataset import DatasetManifest, DatasetSample


def load_manifest(path: str | Path) -> DatasetManifest:
    """Load a dataset manifest from a YAML file.

    Args:
        path: Path to the manifest YAML.

    Returns:
        Validated DatasetManifest.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Manifest not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    return DatasetManifest(**raw)


def resolve_image_path(manifest: DatasetManifest, sample: DatasetSample) -> Path:
    """Resolve a sample's image path relative to the manifest's base_path."""
    base = Path(manifest.base_path)
    return base / sample.image_path


def load_sample_image(manifest: DatasetManifest, sample: DatasetSample) -> Image.Image:
    """Load the image for a dataset sample.

    Args:
        manifest: The parent manifest (provides base_path).
        sample: The sample entry.

    Returns:
        PIL Image.

    Raises:
        FileNotFoundError: If the image file does not exist.
    """
    img_path = resolve_image_path(manifest, sample)
    if not img_path.exists():
        raise FileNotFoundError(f"Sample image not found: {img_path}")
    return Image.open(img_path)
