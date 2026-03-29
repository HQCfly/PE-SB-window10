from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parent
    rfdiffusion_dir = root / "RFdiffusion"
    colabdesign_dir = root / "colabdesign"
    missing = []
    if not rfdiffusion_dir.exists():
        missing.append(str(rfdiffusion_dir))
    if not colabdesign_dir.exists():
        missing.append(str(colabdesign_dir))
    if missing:
        print("missing:")
        for path in missing:
            print(path)
        sys.exit(1)
    required = [
        rfdiffusion_dir / "run_inference.py",
        rfdiffusion_dir / "inference",
        colabdesign_dir / "colabdesign" / "rf" / "designability_test.py",
    ]
    missing_required = [str(p) for p in required if not p.exists()]
    if missing_required:
        print("incomplete:")
        for path in missing_required:
            print(path)
        sys.exit(2)
    print("ok")


if __name__ == "__main__":
    main()
