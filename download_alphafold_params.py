from pathlib import Path
import tarfile
import urllib.request


def download(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url) as response, dest.open("wb") as f:
        f.write(response.read())


def main():
    root = Path(__file__).resolve().parent
    params_dir = root / "params"
    params_dir.mkdir(parents=True, exist_ok=True)
    tar_path = root / "alphafold_params_2022-12-06.tar"
    url = "https://storage.googleapis.com/alphafold/alphafold_params_2022-12-06.tar"
    if tar_path.exists() and tar_path.stat().st_size == 0:
        print("params archive is empty, remove and re-download")
        tar_path.unlink()
    if not tar_path.exists():
        print("downloading:", url)
        download(url, tar_path)
    else:
        print("params archive exists:", tar_path)
    if tar_path.stat().st_size == 0:
        raise RuntimeError("downloaded params archive is empty")
    with tarfile.open(tar_path, "r") as tar:
        tar.extractall(path=params_dir)
    print("extract done:", params_dir)
    (params_dir / "done.txt").write_text("ok", encoding="utf-8")
    print("done.txt created")


if __name__ == "__main__":
    main()
