"""Calibrators — branch-specific calibration strategies.

BarcodeCalibrator: preprocessing parameter grid search (rule-based).
TrainableCalibrator: abstract stub for branches requiring model training.
SmokeTestCalibrator: tiny dummy training for pipeline validation.
"""

import time
import itertools
from pathlib import Path
from copy import deepcopy

from PIL import Image
from pydantic import BaseModel, Field

from packages.core_types.enums import DecodeStatus, CodeType
from packages.core_types.dataset import DatasetManifest
from packages.dataset_tools.loader import load_manifest, resolve_image_path
from packages.image_preprocess.preprocessor import preprocess_image
from packages.qr_datamatrix_decode.factory import create_decoder


class CalibrationResult(BaseModel):
    """Result of a calibration run."""
    best_params: dict = Field(default_factory=dict)
    best_decode_rate: float = 0.0
    baseline_decode_rate: float = 0.0
    improvement: float = 0.0
    grid_results: list[dict] = Field(default_factory=list)
    elapsed_seconds: float = 0.0
    notes: str = ""


class BarcodeCalibrator:
    """Rule-based calibrator for barcode_core branch.

    Performs a grid search over preprocessing parameters to find
    the combination that maximizes decode rate on the customer dataset.

    No ML training — purely parameter tuning.
    """

    # Grid search space (kept small for speed)
    PARAM_GRID = {
        "grayscale": [True, False],
        "denoise": [True, False],
        "threshold": [None, 128, 180],
        "resize_max_dim": [None, 1024],
    }

    def __init__(self, max_combinations: int = 24, subsample: int = 50):
        """
        Args:
            max_combinations: Maximum grid combinations to test.
            subsample: Max samples to test per combination (for speed).
        """
        self.max_combinations = max_combinations
        self.subsample = subsample

    def calibrate(
        self,
        manifest: DatasetManifest,
        decoder_strategy: str = "enhanced",
    ) -> CalibrationResult:
        """Run preprocessing parameter grid search.

        Tests each parameter combination, measures decode rate,
        and returns the best config.
        """
        t0 = time.perf_counter()

        # Build sample list (subsample if large)
        samples = manifest.samples[:self.subsample]
        base_path = Path(manifest.base_path)

        # Load images once
        images: list[tuple[Image.Image, str | None]] = []
        for s in samples:
            try:
                img_path = base_path / s.image_path
                img = Image.open(img_path).convert("RGB")
                images.append((img, s.gt_code))
            except Exception:
                continue

        if not images:
            return CalibrationResult(notes="No valid images to calibrate on")

        # Generate grid
        keys = list(self.PARAM_GRID.keys())
        values = list(self.PARAM_GRID.values())
        combinations = list(itertools.product(*values))[:self.max_combinations]

        decoder = create_decoder(strategy=decoder_strategy)
        grid_results = []
        best_rate = 0.0
        best_params = {}

        # Baseline (current defaults)
        baseline_rate = self._evaluate(images, decoder, {
            "grayscale": True, "denoise": False, "threshold": None, "resize_max_dim": 1024,
        })

        for combo in combinations:
            params = dict(zip(keys, combo))
            rate = self._evaluate(images, decoder, params)
            grid_results.append({"params": params, "decode_rate": rate})

            if rate > best_rate:
                best_rate = rate
                best_params = params

        elapsed = time.perf_counter() - t0

        return CalibrationResult(
            best_params=best_params,
            best_decode_rate=best_rate,
            baseline_decode_rate=baseline_rate,
            improvement=best_rate - baseline_rate,
            grid_results=sorted(grid_results, key=lambda x: -x["decode_rate"]),
            elapsed_seconds=round(elapsed, 2),
            notes=f"Tested {len(combinations)} combinations on {len(images)} images",
        )

    def _evaluate(
        self,
        images: list[tuple[Image.Image, str | None]],
        decoder,
        params: dict,
    ) -> float:
        """Evaluate decode rate with specific preprocessing params."""
        success = 0
        for img, gt_code in images:
            try:
                processed = preprocess_image(
                    img,
                    grayscale=params.get("grayscale", True),
                    resize_max_dim=params.get("resize_max_dim"),
                    denoise=params.get("denoise", False),
                    threshold=params.get("threshold"),
                )
                if processed.mode == "L":
                    processed = processed.convert("RGB")
                results = decoder.decode(processed)
                if any(r.status == DecodeStatus.SUCCESS for r in results):
                    success += 1
            except Exception:
                continue

        return success / len(images) if images else 0.0


class TrainableCalibrator:
    """[STUB] Abstract calibrator for branches requiring model training.

    Subclass this for text_ocr and localization branches when
    real training infrastructure is available.
    """

    def calibrate(self, manifest: DatasetManifest, config: dict | None = None) -> CalibrationResult:
        """[STUB] Run model training/fine-tuning.

        This is a placeholder. Real implementation requires:
        - A training framework (PyTorch/TensorFlow)
        - Model architecture definition
        - Training loop with validation
        - Model checkpoint management
        """
        return CalibrationResult(
            notes="[STUB] TrainableCalibrator requires real training infrastructure. "
                  "This branch is training-ready but needs model + framework integration.",
        )


class SmokeTestCalibrator:
    """Tiny smoke-test calibrator for pipeline validation.

    Does NOT train anything real. Just verifies the calibration
    pipeline (config → run → result → registry) works end-to-end.
    """

    def calibrate(self, manifest: DatasetManifest, config: dict | None = None) -> CalibrationResult:
        """Fake calibration that returns dummy results."""
        time.sleep(0.1)  # Simulate minimal work
        return CalibrationResult(
            best_params={"smoke_test": True, "epochs": 0},
            best_decode_rate=0.95,
            baseline_decode_rate=0.90,
            improvement=0.05,
            elapsed_seconds=0.1,
            notes="[SMOKE TEST] Pipeline validation only — no real calibration performed.",
        )
