"""DataMatrix capability startup checks.

Probes pylibdmtx availability and provides clear diagnostics.
Used by startup scripts, check_env.py, and the API health endpoint.
"""

import sys
from pathlib import Path


def check_datamatrix_capability() -> dict:
    """Check if DataMatrix decoding is available.

    Returns:
        dict with keys:
            available: bool
            backend: str
            error: str | None
            fix_instructions: str | None
    """
    result = {
        "available": False,
        "backend": "none",
        "error": None,
        "fix_instructions": None,
    }

    # Step 1: Check if pylibdmtx module is importable
    try:
        import pylibdmtx
        result["backend"] = "pylibdmtx"
    except ImportError as e:
        result["error"] = f"pylibdmtx not installed: {e}"
        result["fix_instructions"] = (
            "Install setuptools first (required for Python 3.12+):\n"
            "  pip install setuptools\n"
            "Then install pylibdmtx:\n"
            "  pip install pylibdmtx\n"
            "Or with uv:\n"
            "  python -m uv pip install setuptools pylibdmtx"
        )
        return result

    # Step 2: Check if the native DLL is available
    try:
        from pylibdmtx.pylibdmtx import decode as dmtx_decode
        result["available"] = True
        result["error"] = None
    except (ImportError, OSError) as e:
        result["error"] = f"pylibdmtx DLL not found: {e}"
        result["fix_instructions"] = (
            "The pylibdmtx Python package is installed but the native\n"
            "libdmtx DLL is missing. On Windows:\n"
            "  1. Download libdmtx from https://github.com/dmtx/libdmtx\n"
            "  2. Or install via conda: conda install -c conda-forge libdmtx\n"
            "  3. Or place libdmtx.dll in the project root or system PATH\n"
            "\n"
            "Note: QR decoding works without this DLL. Only DataMatrix\n"
            "decoding requires the libdmtx native library."
        )

    return result


def check_qr_capability() -> dict:
    """Check if QR decoding is available."""
    try:
        from pyzbar.pyzbar import decode as pyzbar_decode
        return {"available": True, "backend": "pyzbar", "error": None}
    except (ImportError, OSError) as e:
        return {
            "available": False,
            "backend": "none",
            "error": str(e),
            "fix_instructions": (
                "Install pyzbar:\n"
                "  pip install pyzbar\n"
                "On Windows, the zbar DLL is bundled with the pip package."
            ),
        }


def format_capability_report() -> str:
    """Generate a human-readable capability report."""
    qr = check_qr_capability()
    dm = check_datamatrix_capability()

    lines = [
        "=" * 50,
        "  DECODER CAPABILITY CHECK",
        "=" * 50,
        f"  QR Code:      {'✓ Available' if qr['available'] else '✗ Unavailable'}",
        f"    Backend:    {qr['backend']}",
    ]
    if qr["error"]:
        lines.append(f"    Error:      {qr['error']}")

    lines.extend([
        f"  DataMatrix:   {'✓ Available' if dm['available'] else '✗ Unavailable'}",
        f"    Backend:    {dm['backend']}",
    ])
    if dm["error"]:
        lines.append(f"    Error:      {dm['error']}")
    if dm.get("fix_instructions"):
        lines.append(f"    Fix:        {dm['fix_instructions'].split(chr(10))[0]}")

    lines.append("=" * 50)
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_capability_report())
