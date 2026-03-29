from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
requirements = root / "requirements.txt"
wheels = root / "wheels"

if not requirements.exists():
    raise FileNotFoundError(str(requirements))
if not wheels.exists():
    raise FileNotFoundError(str(wheels))

command = [
    sys.executable,
    "-m",
    "pip",
    "install",
    "--no-index",
    "--find-links",
    str(wheels),
    "--no-deps",
    "-r",
    str(requirements),
]
subprocess.check_call(command)

local_candidates = [
    root / "RFdiffusion" / "env" / "SE3Transformer",
    root / "RFdiffusion",
    root / "colabdesign",
]

for path in local_candidates:
    if not path.exists():
        continue
    has_setup = (path / "setup.py").exists() or (path / "pyproject.toml").exists()
    if not has_setup:
        continue
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-e", str(path)])
