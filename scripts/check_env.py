"""Environment verification script for Trace Pro.

Run this before starting the demo to verify all dependencies,
DLLs, configs, and output directories are in place.

Usage:
    python -m uv run python scripts/check_env.py
"""

import sys
import importlib
from pathlib import Path


def check(name: str, test_fn, fix: str = "") -> bool:
    """Run a check and print result."""
    try:
        result = test_fn()
        if result:
            print(f"  ✓ {name}")
            return True
        else:
            print(f"  ✗ {name}")
            if fix:
                print(f"    Fix: {fix}")
            return False
    except Exception as e:
        print(f"  ✗ {name}: {e}")
        if fix:
            print(f"    Fix: {fix}")
        return False


def main():
    print("=" * 55)
    print("  Trace Pro — Environment Check")
    print("=" * 55)
    print()

    root = Path(__file__).resolve().parent.parent
    all_ok = True

    # Python version
    print("[Python]")
    v = sys.version_info
    all_ok &= check(
        f"Python {v.major}.{v.minor}.{v.micro}",
        lambda: v.major == 3 and v.minor >= 11,
        "Requires Python 3.11+",
    )
    print()

    # Core packages
    print("[Core Packages]")
    packages = [
        ("fastapi", "pip install fastapi"),
        ("uvicorn", "pip install uvicorn[standard]"),
        ("pydantic", "pip install pydantic"),
        ("typer", "pip install typer"),
        ("yaml", "pip install pyyaml"),
        ("PIL", "pip install pillow"),
        ("qrcode", "pip install qrcode"),
        ("jinja2", "pip install jinja2"),
    ]
    for pkg, fix in packages:
        all_ok &= check(pkg, lambda p=pkg: importlib.import_module(p) is not None, fix)
    print()

    # Decoder packages
    print("[Decoder Packages]")
    all_ok &= check(
        "pyzbar (QR decode)",
        lambda: importlib.import_module("pyzbar.pyzbar") is not None,
        "pip install pyzbar",
    )

    dm_ok = check(
        "pylibdmtx (DataMatrix decode)",
        lambda: importlib.import_module("pylibdmtx.pylibdmtx") is not None,
        "pip install setuptools pylibdmtx  (setuptools needed for Python 3.12+)",
    )
    if not dm_ok:
        print("    Note: QR decoding works without pylibdmtx. Only DataMatrix decode requires it.")

    # Ensemble decoder backends
    zxing_ok = check(
        "zxing-cpp (ensemble stage 1/2)",
        lambda: importlib.import_module("zxingcpp") is not None,
        "pip install zxing-cpp",
    )
    if not zxing_ok:
        print("    Note: Ensemble decoder will skip ZXing stages. Install for best accuracy.")

    wechat_ok = check(
        "OpenCV WeChat QR (ensemble stage 3)",
        lambda: hasattr(importlib.import_module("cv2"), "wechat_qrcode_WeChatQRCode"),
        "pip install opencv-contrib-python",
    )
    if not wechat_ok:
        print("    Note: Ensemble decoder will skip WeChat stage. Install for blurry QR support.")
    print()

    # Directories
    print("[Directories]")
    required_dirs = [
        "configs",
        "datasets",
        "apps/demo_web/static",
    ]
    for d in required_dirs:
        p = root / d
        all_ok &= check(f"{d}/", lambda path=p: path.is_dir(), f"mkdir {d}")

    auto_dirs = ["output", "output/ng", "models", "experiments"]
    for d in auto_dirs:
        p = root / d
        if not p.exists():
            p.mkdir(parents=True, exist_ok=True)
            print(f"  ✓ {d}/ (auto-created)")
        else:
            print(f"  ✓ {d}/")
    print()

    # Config files
    print("[Config Files]")
    config_files = [
        "configs/default.yaml",
        "configs/packaging.yaml",
        "configs/electronics.yaml",
    ]
    for f in config_files:
        p = root / f
        all_ok &= check(f, lambda path=p: path.is_file(), f"Missing config file: {f}")
    print()

    # Test data
    print("[Test Data]")
    datasets_dir = root / "datasets"
    image_count = len(list(datasets_dir.rglob("*.png"))) + len(list(datasets_dir.rglob("*.jpg")))
    check(
        f"Dataset images: {image_count} found",
        lambda: image_count > 0,
        "Add test images to datasets/",
    )
    print()

    # Summary
    print("=" * 55)
    if all_ok:
        print("  ✓ ALL CHECKS PASSED — ready to start demo")
    else:
        print("  ✗ SOME CHECKS FAILED — resolve issues above")
    print("=" * 55)
    print()
    print("  Start demo:  python -m uv run python cli.py serve --port 8000")
    print("  Run tests:   python -m uv run python -m pytest tests/ -v")
    print("  Open UI:     http://localhost:8000")
    print()

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
