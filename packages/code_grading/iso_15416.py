"""ISO/IEC 15416 — 1D barcode print quality grading.

Implements a simplified version of ISO/IEC 15416 parameters for
linear (1D) barcode quality assessment.

Parameters measured:
    - Symbol Contrast (SC): Overall reflectance range
    - Min Edge Contrast (EC): Minimum edge transition contrast
    - Modulation (MOD): EC/SC ratio
    - Defects: Deviation from ideal reflectance profile
    - Decode: Whether the barcode can be decoded

Each parameter is graded A-F. Overall grade = minimum of all parameters.
"""

import numpy as np
from PIL import Image

from packages.code_grading.interface import GradingInterface, GradeResult, score_to_grade
from packages.qr_datamatrix_decode.interface import DecodeResult
from packages.core_types.enums import DecodeStatus


class ISO15416Grader(GradingInterface):
    """1D barcode quality grader per ISO/IEC 15416 (simplified)."""

    def grade(self, image: Image.Image, decode_result: DecodeResult | None = None) -> GradeResult:
        """Grade a 1D barcode image using scan reflectance profile."""
        arr = np.array(image.convert("L"))

        # Use the middle horizontal scan line (most representative)
        h, w = arr.shape
        mid_line = arr[h // 2, :].astype(float)

        params = {}
        param_grades = {}

        # 1. Symbol Contrast
        rmax = mid_line.max()
        rmin = mid_line.min()
        sc = float((rmax - rmin) / 255.0)
        params["symbol_contrast"] = round(sc, 3)
        param_grades["symbol_contrast"] = self._grade_sc(sc)

        # 2. Min Edge Contrast
        ec = self._min_edge_contrast(mid_line)
        params["min_edge_contrast"] = round(ec, 3)
        param_grades["min_edge_contrast"] = self._grade_ec(ec)

        # 3. Modulation = EC / SC
        mod = ec / sc if sc > 0.01 else 0.0
        params["modulation"] = round(mod, 3)
        param_grades["modulation"] = self._grade_mod(mod)

        # 4. Defects
        defects = self._defects_score(mid_line)
        params["defects"] = round(defects, 3)
        param_grades["defects"] = self._grade_defects(defects)

        # 5. Decode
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
            standard="ISO/IEC 15416",
        )

    def _min_edge_contrast(self, profile: np.ndarray) -> float:
        """Find minimum edge contrast in the scan reflectance profile.

        Looks at transitions (bar → space or space → bar) and finds the
        smallest reflectance difference at any edge.
        """
        if len(profile) < 3:
            return 0.0

        # Calculate absolute differences between adjacent elements
        diffs = np.abs(np.diff(profile))

        # Find significant edges (above noise threshold)
        noise_threshold = 10.0
        edge_indices = np.where(diffs > noise_threshold)[0]

        if len(edge_indices) == 0:
            return 0.0

        # Find minimum edge transition magnitude
        min_edge = float(diffs[edge_indices].min())
        return min_edge / 255.0

    def _defects_score(self, profile: np.ndarray) -> float:
        """Calculate defects score (lower = fewer defects = better).

        Measures deviation from an idealized binary (high/low) profile.
        Returns 0.0-1.0 where lower is better.
        """
        if len(profile) < 2:
            return 1.0

        threshold = profile.mean()
        # Idealized profile: each sample is either rmax or rmin
        rmax, rmin = profile.max(), profile.min()
        ideal = np.where(profile >= threshold, rmax, rmin)

        # Deviation from ideal
        deviation = np.abs(profile - ideal)
        max_possible = rmax - rmin if rmax > rmin else 1.0

        return float(deviation.mean() / max_possible)

    # ── Grading thresholds (simplified ISO 15416) ──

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
    def _grade_ec(ec: float) -> str:
        if ec >= 0.15:
            return "A"
        elif ec >= 0.10:
            return "B"
        elif ec >= 0.06:
            return "C"
        elif ec >= 0.03:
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
    def _grade_defects(defects: float) -> str:
        """Lower defects = better grade."""
        if defects <= 0.15:
            return "A"
        elif defects <= 0.20:
            return "B"
        elif defects <= 0.25:
            return "C"
        elif defects <= 0.30:
            return "D"
        return "F"

    @property
    def standard_name(self) -> str:
        return "ISO/IEC 15416"
