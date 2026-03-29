from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    pdb_path = root / "MLH1-C_monomer.pdb"
    if not pdb_path.exists():
        raise FileNotFoundError(str(pdb_path))
    command = [
        sys.executable,
        str(root / "run_rf_diffusion.py"),
        "--repeatnumber",
        "2",
        "--name",
        "test_MLH1_MCA",
        "--contigs",
        "A:70-150",
        "--pdb",
        str(pdb_path),
        "--iterations",
        "25",
        "--hotspot",
        "A53,A57,A197,A265",
        "--num_designs",
        "1",
        "--visual_mode",
        "none",
        "--cuda_visible_devices",
        "0",
    ]
    subprocess.check_call(command, cwd=root)


if __name__ == "__main__":
    main()
