"""ISO/IEC 15415 — 2D code print quality grading.

Implements a simplified version of ISO/IEC 15415 parameters for
QR Code and DataMatrix quality assessment. This is a software-based
approximation — full ISO compliance requires calibrated equipment.

Parameters measured:
    - Symbol Contrast (SC): Light/dark module contrast ratio
    - Modulation (MOD): Local vs global contrast uniformity
    - Reflectance Margin (RM): Decode reliability margin
    - Fixed Pattern Damage (FPD): Finder/timing pattern integrity
    - Axial Non-uniformity (AN): Aspect ratio deviation
    - Decode: Whether the code can be decoded

Each parameter is graded A-F (4.0-0.0), and the overall grade
is the minimum of all parameter grades.
"""

import numpy as np
from PIL import Image

from packages.code_grading.interface import GradingInterface, GradeResult, score_to_grade
from packages.qr_datamatrix_decode.interface import DecodeResult
from packages.core_types.enums import DecodeStatus


class ISO15415Grader(GradingInterface):
    """2D code quality grader per ISO/IEC 15415 (simplified)."""

    def grade(self, image: Image.Image, decode_result: DecodeResult | None = None) -> GradeResult:
        """Grade a 2D code image."""
        arr = np.array(image.convert("L"))

        # Calculate individual parameters
        params = {}
        param_grades = {}

        # 1. Symbol Contrast (SC)
        sc = self._symbol_contrast(arr)
        params["symbol_contrast"] = round(sc, 3)
        param_grades["symbol_contrast"] = self._grade_sc(sc)

        # 2. Modulation (MOD)
        mod = self._modulation(arr, sc)
        params["modulation"] = round(mod, 3)
        param_grades["modulation"] = self._grade_mod(mod)

        # 3. Axial Non-uniformity (AN)
        an = self._axial_nonuniformity(arr)
        params["axial_nonuniformity"] = round(an, 3)
        param_grades["axial_nonuniformity"] = self._grade_an(an)

        # 4. Reflectance Margin (RM)
        rm = self._reflectance_margin(arr)
        params["reflectance_margin"] = round(rm, 3)
        param_grades["reflectance_margin"] = self._grade_rm(rm)

        # 5. Fixed Pattern Damage (FPD)
        fpd = self._fixed_pattern_damage(arr)
        params["fixed_pattern_damage"] = round(fpd, 3)
        param_grades["fixed_pattern_damage"] = self._grade_fpd(fpd)

        # 6. Decode
        decode_grade = "A" if (decode_result and decode_result.status == DecodeStatus.SUCCESS) else "F"
        params["decode"] = 4.0 if decode_grade == "A" else 0.0
        param_grades["decode"] = decode_grade

        # Overall = minimum of all parameter grades
        from packages.code_grading.interface import GRADE_MAP
        grade_nums = [GRADE_MAP.get(g, 0.0) for g in param_grades.values()]
        overall_num = min(grade_nums) if grade_nums else 0.0
        overall_letter = score_to_grade(overall_num)

        return GradeResult(
            overall_grade=overall_letter,
            numeric_grade=overall_num,
            parameters=params,
            parameter_grades=param_grades,
            standard="ISO/IEC 15415",
        )

    def _symbol_contrast(self, arr: np.ndarray) -> float:
        """Calculate symbol contrast (SC) = (Rmax - Rmin) / 255."""
        return float((arr.max() - arr.min()) / 255.0)

    def _modulation(self, arr: np.ndarray, sc: float) -> float:
        """Calculate modulation: local contrast consistency.

        Uses a grid-based approach to measure how uniform the contrast
        is across different regions of the symbol.
        """
        if sc < 0.01:
            return 0.0

        h, w = arr.shape
        grid_size = min(8, h // 4, w // 4)
        if grid_size < 2:
            return sc

        local_contrasts = []
        cell_h, cell_w = h // grid_size, w // grid_size
        for gy in range(grid_size):
            for gx in range(grid_size):
                cell = arr[gy * cell_h:(gy + 1) * cell_h, gx * cell_w:(gx + 1) * cell_w]
                if cell.size > 0:
                    local_sc = float((cell.max() - cell.min()) / 255.0)
                    local_contrasts.append(local_sc)

        if not local_contrasts:
            return 0.0

        # Modulation = min(local) / global
        return min(local_contrasts) / sc if sc > 0 else 0.0

    def _axial_nonuniformity(self, arr: np.ndarray) -> float:
        """Measure aspect ratio deviation from square.

        AN = |1 - (width/height)| — 0.0 is perfect.
        """
        h, w = arr.shape
        if h == 0 or w == 0:
            return 1.0
        ratio = w / h if h > 0 else 1.0
        return abs(1.0 - ratio)

    def _reflectance_margin(self, arr: np.ndarray) -> float:
        """Estimate reflectance margin (decode reliability margin).

        Based on how far the histogram peak separation is from threshold.
        """
        threshold = arr.mean()
        dark_vals = arr[arr < threshold]
        light_vals = arr[arr >= threshold]

        if len(dark_vals) == 0 or len(light_vals) == 0:
            return 0.0

        dark_mean = dark_vals.mean()
        light_mean = light_vals.mean()

        # RM = normalized distance between dark/light means
        return float((light_mean - dark_mean) / 255.0)

    def _fixed_pattern_damage(self, arr: np.ndarray) -> float:
        """Estimate fixed pattern integrity.

        Uses edge detection density as a proxy for pattern regularity.
        Higher regularity → less damage. Returns 0.0-1.0 (1.0 = no damage).
        """
        try:
            import cv2
            edges = cv2.Canny(arr, 50, 150)
            edge_density = np.count_nonzero(edges) / edges.size
            # Edge density between 5-25% suggests good structure
            if 0.05 <= edge_density <= 0.30:
                return 1.0 - abs(edge_density - 0.15) / 0.15
            else:
                return max(0.0, 0.5 - abs(edge_density - 0.15))
        except ImportError:
            # Fallback: use variance as proxy
            variance = arr.var() / (255.0 ** 2)
            return min(1.0, variance * 4)

    # ── Grading thresholds (simplified ISO 15415) ──

    @staticmethod
    def _grade_sc(sc: float) -> str:
        if sc >= 0.70:
            return "A"
        elif sc >= 0.55:
            return "B"
        elif sc >= 0.40:
            return "C"
        elif sc >= 0.20:
            return "D"
        return "F"

    @staticmethod
    def _grade_mod(mod: float) -> str:
        if mod >= 0.50:
            return "A"
        elif mod >= 0.40:
            return "B"
        elif mod >= 0.30:
            return "C"
        elif mod >= 0.20:
            return "D"
        return "F"

    @staticmethod
    def _grade_an(an: float) -> str:
        if an <= 0.06:
            return "A"
        elif an <= 0.12:
            return "B"
        elif an <= 0.18:
            return "C"
        elif an <= 0.25:
            return "D"
        return "F"

    @staticmethod
    def _grade_rm(rm: float) -> str:
        if rm >= 0.50:
            return "A"
        elif rm >= 0.40:
            return "B"
        elif rm >= 0.30:
            return "C"
        elif rm >= 0.15:
            return "D"
        return "F"

    @staticmethod
    def _grade_fpd(fpd: float) -> str:
        if fpd >= 0.80:
            return "A"
        elif fpd >= 0.60:
            return "B"
        elif fpd >= 0.40:
            return "C"
        elif fpd >= 0.20:
            return "D"
        return "F"

    @property
    def standard_name(self) -> str:
        return "ISO/IEC 15415"
