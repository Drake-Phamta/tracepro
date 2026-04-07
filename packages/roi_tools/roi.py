"""ROI cropping utilities."""

from PIL import Image

from packages.config_system.schema import ROIPreset


def crop_roi(image: Image.Image, roi: ROIPreset) -> Image.Image:
    """Crop an image to the specified ROI.

    If width or height is 0, the full image dimension is used.

    Args:
        image: Input PIL Image.
        roi: ROI preset with x, y, width, height.

    Returns:
        Cropped PIL Image.
    """
    w, h = image.size
    x1 = roi.x
    y1 = roi.y
    x2 = (roi.x + roi.width) if roi.width > 0 else w
    y2 = (roi.y + roi.height) if roi.height > 0 else h

    # Clamp to image bounds
    x1 = max(0, min(x1, w))
    y1 = max(0, min(y1, h))
    x2 = max(x1, min(x2, w))
    y2 = max(y1, min(y2, h))

    return image.crop((x1, y1, x2, y2))
