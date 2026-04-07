"""Enumerations for code types, decode statuses, and decisions."""

from enum import Enum


class CodeType(str, Enum):
    """Type of barcode or matrix code."""
    QR = "QR"
    DATAMATRIX = "DATAMATRIX"
    CODE128 = "CODE128"
    CODE39 = "CODE39"
    EAN13 = "EAN13"
    UPC_A = "UPC_A"
    BARCODE_1D = "BARCODE_1D"
    TEXT = "TEXT"
    UNKNOWN = "UNKNOWN"


class DecodeStatus(str, Enum):
    """Result status of a decode attempt."""
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    PARTIAL = "PARTIAL"
    SKIPPED = "SKIPPED"


class Decision(str, Enum):
    """Inspection decision outcome."""
    OK = "OK"
    NG = "NG"
    UNDETERMINED = "UNDETERMINED"
