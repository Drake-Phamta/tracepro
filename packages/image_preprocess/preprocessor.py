"""Image preprocessing utilities for industrial barcode/OCR inspection.

Provides both basic and advanced preprocessing functions:
- Basic: grayscale, resize, median denoise, binary threshold
- Advanced: adaptive threshold, sharpen, deskew, contrast stretch
"""

import math

import numpy as np
from PIL import Image, ImageFilter, ImageEnhance


def preprocess_image(
    image: Image.Image,
    grayscale: bool = True,
    resize_max_dim: int | None = 1024,
    denoise: bool = False,
    threshold: int | None = None,
    adaptive_threshold: bool = False,
    sharpen: bool = False,
    deskew: bool = False,
    contrast_stretch: bool = False,
) -> Image.Image:
    """Apply preprocessing steps to an image.

    Args:
        image: Input PIL Image.
        grayscale: Convert to grayscale.
        resize_max_dim: Resize so max dimension <= this value. None = no resize.
        denoise: Apply median filter for denoising.
        threshold: Apply binary threshold. None = no threshold.
        adaptive_threshold: Apply Otsu's adaptive thresholding (requires OpenCV).
        sharpen: Apply unsharp mask sharpening.
        deskew: Auto-rotate to correct skew (requires OpenCV).
        contrast_stretch: Apply histogram equalization for contrast enhancement.

    Returns:
        Preprocessed PIL Image.
    """
    if grayscale and image.mode != "L":
        image = image.convert("L")

    if resize_max_dim is not None:
        w, h = image.size
        max_dim = max(w, h)
        if max_dim > resize_max_dim:
            scale = resize_max_dim / max_dim
            new_w, new_h = int(w * scale), int(h * scale)
            image = image.resize((new_w, new_h), Image.LANCZOS)

    if denoise:
        image = image.filter(ImageFilter.MedianFilter(size=3))

    if contrast_stretch:
        image = apply_contrast_stretch(image)

    if sharpen:
        image = apply_sharpen(image)

    if deskew:
        image = apply_deskew(image)

    if adaptive_threshold:
        image = apply_adaptive_threshold(image)
    elif threshold is not None:
        image = image.point(lambda p: 255 if p > threshold else 0)

    return image


# ── Advanced preprocessing functions ──


def apply_adaptive_threshold(image: Image.Image) -> Image.Image:
    """Apply Otsu's adaptive thresholding.

    Falls back to simple midpoint threshold if OpenCV is not available.
    """
    try:
        import cv2

        arr = np.array(image)
        if len(arr.shape) == 3:
            arr = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
        _, binary = cv2.threshold(arr, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return Image.fromarray(binary)
    except ImportError:
        # Fallback: simple median-based threshold
        if image.mode != "L":
            image = image.convert("L")
        arr = np.array(image)
        thresh = int(np.median(arr))
        return image.point(lambda p: 255 if p > thresh else 0)


def apply_sharpen(image: Image.Image, amount: float = 1.5) -> Image.Image:
    """Apply unsharp mask sharpening.

    Args:
        image: Input image.
        amount: Sharpening strength (1.0 = original, 2.0 = double sharpened).
    """
    try:
        import cv2

        arr = np.array(image)
        is_gray = len(arr.shape) == 2

        if is_gray:
            blurred = cv2.GaussianBlur(arr, (0, 0), 3.0)
            sharpened = cv2.addWeighted(arr, 1.0 + amount, blurred, -amount, 0)
        else:
            blurred = cv2.GaussianBlur(arr, (0, 0), 3.0)
            sharpened = cv2.addWeighted(arr, 1.0 + amount, blurred, -amount, 0)

        return Image.fromarray(np.clip(sharpened, 0, 255).astype(np.uint8))
    except ImportError:
        # Fallback: PIL sharpen
        enhancer = ImageEnhance.Sharpness(image)
        return enhancer.enhance(amount)


def apply_deskew(image: Image.Image) -> Image.Image:
    """Auto-detect skew angle and rotate to correct.

    Uses Hough Line Transform to detect dominant angle, then rotates.
    Falls back to no-op if OpenCV is not available or no lines detected.
    """
    try:
        import cv2

        arr = np.array(image)
        if len(arr.shape) == 3:
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
        else:
            gray = arr

        # Edge detection
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)

        # Hough Line Transform
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180,
            threshold=100, minLineLength=gray.shape[1] // 4, maxLineGap=10
        )

        if lines is None or len(lines) == 0:
            return image

        # Calculate dominant angle from detected lines
        angles = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            # Only consider near-horizontal or near-vertical lines
            if abs(angle) < 45:
                angles.append(angle)
            elif abs(angle) > 135:
                angles.append(angle - 180 if angle > 0 else angle + 180)

        if not angles:
            return image

        # Median angle (more robust than mean)
        median_angle = float(np.median(angles))

        # Only correct if skew is significant but not too large
        if abs(median_angle) < 0.5 or abs(median_angle) > 15:
            return image

        # Rotate to correct
        return image.rotate(-median_angle, resample=Image.BICUBIC, expand=True, fillcolor=255)
    except ImportError:
        return image


def apply_contrast_stretch(image: Image.Image) -> Image.Image:
    """Apply histogram equalization for contrast enhancement.

    Uses CLAHE (Contrast Limited Adaptive Histogram Equalization) if OpenCV
    is available, otherwise falls back to PIL autocontrast.
    """
    try:
        import cv2

        arr = np.array(image)
        if len(arr.shape) == 3:
            # Convert to LAB, equalize L channel
            lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
            l_channel = lab[:, :, 0]
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            lab[:, :, 0] = clahe.apply(l_channel)
            result = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        else:
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            result = clahe.apply(arr)

        return Image.fromarray(result)
    except ImportError:
        # Fallback: PIL autocontrast
        from PIL import ImageOps
        return ImageOps.autocontrast(image)
