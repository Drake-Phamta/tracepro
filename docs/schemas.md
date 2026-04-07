# Data Schemas

## InspectionRecord
See `packages/core_types/inspection.py`

| Field | Type | Default | Description |
|---|---|---|---|
| sample_id | str | required | Unique sample identifier |
| timestamp | datetime | auto | Record creation time |
| customer_id | str | "default" | Customer profile ID |
| use_case | str | "general" | Use-case label |
| station_id | str | "demo-station-01" | Station ID |
| line_id | str | "demo-line-01" | Line ID |
| source_image_path | str | required | Original image path |
| raw_image_path | str? | null | Saved raw copy path |
| crop_paths | list[str] | [] | ROI crop image paths |
| code_type | CodeType | UNKNOWN | QR / DATAMATRIX / UNKNOWN |
| gt_code | str? | null | Ground-truth value |
| predicted_code | str? | null | Decoded value |
| decode_status | DecodeStatus | SKIPPED | SUCCESS / FAILURE / PARTIAL / SKIPPED |
| decision | Decision | UNDETERMINED | OK / NG / UNDETERMINED |
| failure_reason | str? | null | Reason for NG |
| confidence | float? | null | Decoder confidence |
| latency_ms | float? | null | Processing time in ms |
| category | str? | null | Benchmark category tag |
| validation_warning | bool | false | Validation rule triggered |
| validation_rule_applied | str? | null | Which rule was applied |
| duplicate_of | str? | null | Duplicate sample_id reference |
| decoder_backend | str? | null | Decoder used (pyzbar, zxing, etc.) |
| ocr_text | str? | null | OCR-extracted text |
| ocr_confidence | float? | null | OCR confidence score |
| quality_grade | str? | null | ISO quality grade (A-F) |
| quality_grade_numeric | float? | null | Numeric quality score |
| grade_parameters | dict? | null | Grade sub-parameters |
| metadata | dict | {} | Extra data |

### SQLite-only fields (not in Pydantic model)
| Field | Type | Description |
|---|---|---|
| shift_id | str? | Associated shift identifier |
| batch_id | str? | Associated batch/lot identifier |

## DatasetSample
See `packages/core_types/dataset.py`

## DatasetManifest
See `packages/core_types/dataset.py`

## CustomerProfile
See `packages/config_system/schema.py`

## Shift (SQLite table)
| Field | Type | Description |
|---|---|---|
| shift_id | str | Unique shift identifier |
| operator | str | Operator name |
| batch_id | str | Batch/lot identifier |
| started_at | datetime | Shift start time |
| ended_at | datetime? | Shift end time (null = active) |
| total_scans | int | Total scans during shift |
| total_ok | int | OK count |
| total_ng | int | NG count |
| notes | str? | Operator notes |
