from pathlib import Path
import platform
import re
import sys


def marker_allows_line(marker_text: str) -> bool:
    marker = marker_text.strip()
    if not marker:
        return True
    marker = marker.replace(" ", "")
    platform_system = platform.system()
    sys_platform = sys.platform
    if "platform_system" in marker:
        if "platform_system=='Windows'" in marker or 'platform_system=="Windows"' in marker:
            return platform_system == "Windows"
        if "platform_system!='Windows'" in marker or 'platform_system!="Windows"' in marker:
            return platform_system != "Windows"
    if "sys_platform" in marker:
        if "sys_platform=='win32'" in marker or 'sys_platform=="win32"' in marker:
            return sys_platform == "win32"
        if "sys_platform!='win32'" in marker or 'sys_platform!="win32"' in marker:
            return sys_platform != "win32"
    return True


def main():
    root = Path(__file__).resolve().parent
    req_path = root / "requirements.txt"
    wheels_dir = root / "wheels"
    output_path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "missing_requirements.txt"
    source_output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "missing_requirements_source.txt"
    if not req_path.exists():
        raise FileNotFoundError(str(req_path))
    files = [p.name.lower() for p in wheels_dir.glob("*.whl")] if wheels_dir.exists() else []
    pattern = re.compile(r"[<=>]")
    missing = []
    missing_source = []
    source_only = {"antlr4-python3-runtime"}
    for raw_line in req_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("-"):
            continue
        if ";" in line:
            req_part, marker_part = line.split(";", 1)
            if not marker_allows_line(marker_part):
                continue
            line = req_part.strip()
        name = pattern.split(line, 1)[0].strip().lower().replace("_", "-")
        ok = any(f.startswith(name + "-") for f in files)
        if not ok:
            if name in source_only:
                missing_source.append(line)
            else:
                missing.append(line)
    output_path.write_text("\n".join(missing), encoding="utf-8")
    source_output_path.write_text("\n".join(missing_source), encoding="utf-8")
    print(f"missing:{len(missing)}")


if __name__ == "__main__":
    main()
