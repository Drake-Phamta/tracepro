# Datasets

Trace Pro uses real-world open-source datasets for benchmarking:

## BoofCV QR Benchmark (MIT License)
- **Source**: [github.com/lessthanoptimal/ValidationBoof](https://github.com/lessthanoptimal/ValidationBoof)
- **Images**: ~718 real QR images, 16 difficulty categories
- **Categories**: blurred, bright_spots, brightness, close, curved, damaged, glare,
  high_version, lots, monitor, nominal, noncompliant, pathological, perspective,
  rotations, shadows
- **Download**: `curl.exe -L -o qrcodes_v4.zip "https://boofcv.org/notwiki/regression/fiducial/qrcodes_v4.zip"`

## lovasoa QR Dataset (Unlicense / Public Domain)
- **Source**: [github.com/lovasoa/qrcode-dataset](https://github.com/lovasoa/qrcode-dataset)
- **Content**: QR code generator with augmentation (decoding test set with ground truth)

## Directory Structure

```
datasets/
├── real/
│   ├── boofcv/         ← BoofCV QR images (NOT committed to git)
│   └── lovasoa/        ← lovasoa dataset files
├── benchmark/
│   └── manifest.yaml   ← auto-built from datasets/real/ (committed)
├── demo-pharma/        ← customer demo profile data
└── README.md           ← this file
```

## Rebuilding the Manifest

```bash
python scripts/build_manifest.py --force
```

This scans `datasets/real/` and generates `datasets/benchmark/manifest.yaml`.

## Notes
- Synthetic data was removed after Milestone 6.
- All benchmark numbers from M7 onward reflect real-world performance.
- `datasets/real/` is in `.gitignore` — download images manually after clone.
