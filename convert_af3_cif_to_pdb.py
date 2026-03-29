#!/usr/bin/env python
"""将 AlphaFold3 输出的 cif 文件转换为 PDB 格式，自动选择置信度最高的 model"""

import json
import sys
from pathlib import Path


def find_best_model(folder: Path):
    best_idx, best_score = 0, -1
    for i in range(5):
        f = folder / f"{folder.name}_summary_confidences_{i}.json"
        if not f.exists():
            continue
        data = json.loads(f.read_text())
        score = data.get("ranking_score", 0)
        if score > best_score:
            best_score = score
            best_idx = i
    return best_idx, best_score


def convert(cif_path: Path, out_path: Path):
    from Bio.PDB import MMCIFParser, PDBIO
    parser = MMCIFParser(QUIET=True)
    structure = parser.get_structure(out_path.stem, str(cif_path))
    io = PDBIO()
    io.set_structure(structure)
    io.save(str(out_path))

    print(f"saved: {out_path}")
    for model in structure:
        for chain in model:
            atoms = list(chain.get_atoms())
            print(f"  chain {chain.id}: {len(atoms)} atoms")


def main():
    # 默认使用当前目录下的 fold_mlh1_c_pms2_c_dimer 文件夹
    folder_name = sys.argv[1] if len(sys.argv) > 1 else "fold_mlh1_c_pms2_c_dimer"
    out_name = sys.argv[2] if len(sys.argv) > 2 else "MLH1CPMS2C.pdb"

    folder = Path(folder_name)
    if not folder.exists():
        print(f"ERROR: folder not found: {folder}")
        sys.exit(1)

    best_idx, best_score = find_best_model(folder)
    cif_path = folder / f"{folder.name}_model_{best_idx}.cif"
    print(f"best model: model_{best_idx} (ranking_score={best_score:.3f})")
    print(f"input: {cif_path}")

    out_path = Path(out_name)
    convert(cif_path, out_path)


if __name__ == "__main__":
    main()
