"""Inspection pipeline — orchestrates the full single-image inspection flow.

Pipeline: load image → preprocess → crop ROI → decode → decide → log
"""

import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from packages.core_types.enums import CodeType, DecodeStatus, Decision
from packages.core_types.inspection import InspectionRecord
from packages.config_system.schema import CustomerProfile
from packages.config_system.defaults import DEFAULT_PROFILE
from packages.image_preprocess.preprocessor import preprocess_image
from packages.roi_tools.roi import crop_roi
from packages.qr_datamatrix_decode.factory import create_decoder
from packages.qr_datamatrix_decode.interface import DecodeResult
from packages.decision_engine.engine import make_decision, apply_validation
from packages.decision_engine.tracker import DuplicateTracker
from packages.traceability_logging.logger import InspectionLogger

logger = logging.getLogger(__name__)


class InspectionPipeline:
    """Full single-image inspection pipeline.

    Orchestrates: preprocess → ROI crop → decode → decision → logging.
    Supports decoder backend switching via CustomerProfile.decoder_backend.
    """

    def __init__(self, profile: CustomerProfile | None = None, output_dir: str = "output"):
        self.profile = profile or DEFAULT_PROFILE
        self.decoder = create_decoder(
            self.profile.expected_code_types,
            strategy=self.profile.decoder_backend,
        )
        self.logger = InspectionLogger(
            self.profile.export.output_dir if self.profile.export.output_dir else output_dir
        )
        self.dup_tracker = DuplicateTracker()

    def inspect_image(
        self,
        image_path: str | Path,
        gt_code: str | None = None,
        sample_id: str | None = None,
        category: str | None = None,
    ) -> InspectionRecord:
        """Run the full inspection pipeline on a single image.

        Args:
            image_path: Path to the image file.
            gt_code: Ground-truth code value (optional, for benchmark).
            sample_id: Sample identifier. Auto-generated if not provided.
            category: Benchmark category tag (blur, glare, etc.).

        Returns:
            InspectionRecord with all fields populated.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        sample_id = sample_id or f"img_{uuid.uuid4().hex[:12]}"

        # 1. Load image
        image = Image.open(image_path).convert("RGB")

        # 2. Preprocess
        pp = self.profile.preprocessing
        processed = preprocess_image(
            image,
            grayscale=pp.grayscale,
            resize_max_dim=pp.resize_max_dim,
            denoise=pp.denoise,
            threshold=pp.threshold,
            adaptive_threshold=pp.adaptive_threshold,
            sharpen=pp.sharpen,
            deskew=pp.deskew,
            contrast_stretch=pp.contrast_stretch,
        )

        # 3. ROI crop (use 'default' preset)
        roi_preset = self.profile.roi_presets.get("default")
        crop_paths = []
        if roi_preset and (roi_preset.width > 0 or roi_preset.height > 0):
            cropped = crop_roi(processed, roi_preset)
            if self.profile.artifact_save.save_crops:
                crop_path = self.logger.artifacts_dir / f"{sample_id}_crop.png"
                cropped.save(crop_path)
                crop_paths.append(str(crop_path))
            decode_input = cropped
        else:
            decode_input = processed

        # 4. Decode (with timing)
        if decode_input.mode == "L":
            decode_for_decoder = decode_input.convert("RGB")
        else:
            decode_for_decoder = decode_input

        t0 = time.perf_counter()
        decode_results = self.decoder.decode(decode_for_decoder)
        decode_elapsed_ms = (time.perf_counter() - t0) * 1000

        # Pick best result (first successful, or first)
        best_result = self._pick_best(decode_results)

        # 5. Decision
        decision, failure_reason = make_decision(
            best_result, self.profile.decision_rules, gt_code
        )

        # 5b. Post-decode content validation
        val_warning = False
        val_rule = None
        decision, failure_reason, val_warning, val_rule = apply_validation(
            decision, failure_reason, best_result.decoded_value, self.profile.validation
        )

        # 5c. Duplicate detection
        dup_of = None
        if (
            self.profile.duplicate_detection.enabled
            and decision == Decision.OK
            and best_result.decoded_value
        ):
            is_dup, first_id, first_ts = self.dup_tracker.check_and_register(
                best_result.decoded_value, sample_id, datetime.now(timezone.utc)
            )
            if is_dup:
                decision = Decision.NG
                failure_reason = (
                    f"Duplicate detected: '{best_result.decoded_value}' "
                    f"previously seen in sample '{first_id}' at {first_ts}"
                )
                dup_of = first_id

        # 6. Save raw artifact
        raw_image_path = None
        if self.profile.artifact_save.save_raw:
            raw_path = self.logger.artifacts_dir / f"{sample_id}_raw.png"
            image.save(raw_path)
            raw_image_path = str(raw_path)

        # 6b. OCR (if enabled)
        ocr_text = None
        ocr_confidence = None
        if self.profile.ocr.enabled:
            try:
                from packages.ocr_engine.tesseract_backend import TesseractBackend
                ocr_engine = TesseractBackend(
                    lang=self.profile.ocr.language,
                    psm=self.profile.ocr.psm,
                    char_whitelist=self.profile.ocr.char_whitelist,
                )
                full_text, avg_conf = ocr_engine.recognize_full_text(processed)
                if full_text:
                    ocr_text = full_text
                    ocr_confidence = round(avg_conf, 3)
            except Exception as e:
                logger.warning("OCR step failed: %s", e)

        # 6c. Code Grading (if enabled)
        quality_grade = None
        quality_grade_numeric = None
        grade_parameters = None
        if self.profile.grading.enabled:
            try:
                from packages.code_grading.interface import GRADE_MAP
                if self.profile.grading.standard == "iso_15416":
                    from packages.code_grading.iso_15416 import ISO15416Grader
                    grader = ISO15416Grader()
                else:
                    from packages.code_grading.iso_15415 import ISO15415Grader
                    grader = ISO15415Grader()

                grade_result = grader.grade(processed, best_result)
                quality_grade = grade_result.overall_grade
                quality_grade_numeric = grade_result.numeric_grade
                grade_parameters = {
                    "parameters": grade_result.parameters,
                    "parameter_grades": grade_result.parameter_grades,
                    "standard": grade_result.standard,
                }

                # Downgrade decision if grade below minimum
                min_grade = self.profile.grading.min_acceptable_grade
                min_num = GRADE_MAP.get(min_grade, 2.0)
                if quality_grade_numeric < min_num and decision == Decision.OK:
                    decision = Decision.NG
                    failure_reason = (
                        f"Code quality grade {quality_grade} ({quality_grade_numeric}) "
                        f"below minimum {min_grade} ({min_num})"
                    )
            except Exception as e:
                logger.warning("Code grading step failed: %s", e)

        # 7. Build record
        record = InspectionRecord(
            sample_id=sample_id,
            timestamp=datetime.now(timezone.utc),
            customer_id=self.profile.customer_id,
            use_case=self.profile.use_case,
            source_image_path=str(image_path),
            raw_image_path=raw_image_path,
            crop_paths=crop_paths,
            code_type=best_result.code_type,
            gt_code=gt_code,
            predicted_code=best_result.decoded_value,
            decode_status=best_result.status,
            decision=decision,
            failure_reason=failure_reason,
            confidence=best_result.confidence,
            latency_ms=round(decode_elapsed_ms, 2),
            category=category,
            validation_warning=val_warning,
            validation_rule_applied=val_rule,
            duplicate_of=dup_of,
            decoder_backend=best_result.decoder_name,
            ocr_text=ocr_text,
            ocr_confidence=ocr_confidence,
            quality_grade=quality_grade,
            quality_grade_numeric=quality_grade_numeric,
            grade_parameters=grade_parameters,
            metadata={
                "decoder": self.decoder.__class__.__name__,
                "all_results_count": len(decode_results),
                "decoder_strategy": best_result.decoder_name or self.decoder.__class__.__name__,
            },
        )

        # 8. Log
        self.logger.save_record(record)

        # 9. Emit real-time event for WebSocket push
        try:
            from services.inference_api.dependencies import app_state
            app_state.event_bus.emit(
                "inspection_result",
                record.model_dump(mode="json"),
            )
        except Exception:
            pass  # Don't crash pipeline if WS broadcast fails

        return record

    def inspect_batch(
        self,
        image_paths: list[str | Path],
        gt_codes: dict[str, str] | None = None,
    ) -> list[InspectionRecord]:
        """Run inspection on multiple images."""
        self.dup_tracker.reset()  # Fresh scope per batch
        gt_codes = gt_codes or {}
        records = []
        for p in image_paths:
            p = Path(p)
            gt = gt_codes.get(p.name) or gt_codes.get(p.stem)
            try:
                record = self.inspect_image(p, gt_code=gt)
                records.append(record)
            except Exception as e:
                record = InspectionRecord(
                    sample_id=f"err_{p.stem}",
                    source_image_path=str(p),
                    decode_status=DecodeStatus.FAILURE,
                    decision=Decision.NG,
                    failure_reason=f"Pipeline error: {e}",
                )
                self.logger.save_record(record)
                records.append(record)
        return records

    @staticmethod
    def _pick_best(results: list[DecodeResult]) -> DecodeResult:
        """Pick the best decode result (prefer SUCCESS)."""
        for r in results:
            if r.status == DecodeStatus.SUCCESS:
                return r
        return results[0] if results else DecodeResult(
            code_type=CodeType.UNKNOWN,
            decoded_value=None,
            status=DecodeStatus.FAILURE,
        )
