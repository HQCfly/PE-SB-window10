from pathlib import Path
import argparse
import importlib.util
import json
import os
import random
import re
import shutil
import signal
import string
import subprocess
import sys
import time
import zipfile


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeatnumber", type=int, default=1)
    parser.add_argument("--name", type=str, default="ini")
    parser.add_argument("--contigs", type=str, default="10")
    parser.add_argument("--pdb", type=str, default="")
    parser.add_argument("--iterations", type=int, default=25)
    parser.add_argument("--hotspot", type=str, default="")
    parser.add_argument("--num_designs", type=int, default=1)
    parser.add_argument("--visual", type=str, default="none")
    parser.add_argument("--symmetry", type=str, default="none")
    parser.add_argument("--order", type=int, default=1)
    parser.add_argument("--chains", type=str, default="")
    parser.add_argument("--add_potential", dest="add_potential", action="store_true")
    parser.add_argument("--no_add_potential", dest="add_potential", action="store_false")
    parser.add_argument("--partial_T", type=str, default="auto")
    parser.add_argument("--use_beta_model", action="store_true", default=False)
    parser.add_argument("--num_seqs", type=int, default=2)
    parser.add_argument("--mpnn_sampling_temp", type=float, default=0.0001)
    parser.add_argument("--rm_aa", type=str, default="C")
    parser.add_argument("--use_solubleMPNN", action="store_true", default=False)
    parser.add_argument("--initial_guess", dest="initial_guess", action="store_true")
    parser.add_argument("--no_initial_guess", dest="initial_guess", action="store_false")
    parser.add_argument("--num_recycles", type=int, default=3)
    parser.add_argument("--use_multimer", dest="use_multimer", action="store_true")
    parser.add_argument("--no_use_multimer", dest="use_multimer", action="store_false")
    parser.add_argument("--visual_mode", type=str, default="none")
    parser.add_argument("--visual_dpi", type=int, default=100)
    parser.add_argument("--visual_denoise", dest="visual_denoise", action="store_true")
    parser.add_argument("--no_visual_denoise", dest="visual_denoise", action="store_false")
    parser.add_argument("--cuda_visible_devices", type=str, default=None)
    parser.add_argument("--save_dir", type=str, default="")
    parser.add_argument("--use_batch_defaults", action="store_true", default=False)
    parser.add_argument("--test", action="store_true", default=False)
    parser.set_defaults(add_potential=True, initial_guess=True, use_multimer=True, visual_denoise=True)
    return parser.parse_args()


def set_cuda_visible_devices(value):
    if value is not None and value != "":
        os.environ["CUDA_VISIBLE_DEVICES"] = value


def to_posix(path: Path):
    return path.as_posix()


def ensure_paths(root: Path):
    rfdiffusion_dir = root / "RFdiffusion"
    if not rfdiffusion_dir.exists():
        raise FileNotFoundError(str(rfdiffusion_dir))
    colabdesign_dir = root / "colabdesign"
    if rfdiffusion_dir.as_posix() not in sys.path:
        sys.path.append(rfdiffusion_dir.as_posix())
    if colabdesign_dir.exists() and colabdesign_dir.as_posix() not in sys.path:
        sys.path.append(colabdesign_dir.as_posix())
    os.environ.setdefault("DGLBACKEND", "pytorch")
    return rfdiffusion_dir, colabdesign_dir if colabdesign_dir.exists() else None


def find_designability_script(colabdesign_dir: Path | None):
    if colabdesign_dir is None:
        return None
    candidate = colabdesign_dir / "rf" / "designability_test.py"
    if candidate.exists():
        return candidate
    spec = importlib.util.find_spec("colabdesign")
    if spec and spec.origin:
        base = Path(spec.origin).resolve().parent
        candidate = base / "rf" / "designability_test.py"
        if candidate.exists():
            return candidate
    return None


def parse_contigs_raw(contigs: str):
    raw = contigs.strip()
    if not raw:
        raise ValueError("contigs are required")
    parts = [p.strip() for p in raw.replace(",", " ").split(":") if p.strip()]
    if not parts:
        raise ValueError("contigs are required")
    is_fixed = any(any(ch.isalpha() for ch in part) or "/" in part for part in parts)
    parsed = []
    for part in parts:
        if not is_fixed and "-" in part:
            left, right = part.split("-", 1)
            if left.isnumeric() and right.isnumeric():
                left_v = int(left)
                right_v = int(right)
                if left_v <= 0 or right_v <= 0:
                    raise ValueError("contig lengths must be positive")
                if right_v < left_v:
                    left_v, right_v = right_v, left_v
                parsed.append(str(random.randint(left_v, right_v)))
                continue
        parsed.append(part)
    return parsed, is_fixed


def format_contigs_for_rfdiffusion(contigs_list):
    """
    Convert parsed contig tokens to RFdiffusion contig string.
    Example: ["A", "70-150"] -> "A70-150"
    """
    if not contigs_list:
        raise ValueError("contigs are required")

    merged = []
    i = 0
    while i < len(contigs_list):
        cur = contigs_list[i]
        if i + 1 < len(contigs_list):
            nxt = contigs_list[i + 1]
            if cur.isalpha() and (nxt[0].isdigit() or nxt.startswith("_")):
                merged.append(f"{cur}{nxt}")
                i += 2
                continue
        merged.append(cur)
        i += 1

    return " ".join(merged)


def get_ananas_exe(root: Path):
    exe = root / "ananas.exe"
    if exe.exists():
        return exe
    exe = root / "ananas"
    if exe.exists():
        return exe
    raise FileNotFoundError("ananas")


def get_pdb(pdb_code: str):
    if pdb_code is None or pdb_code == "":
        raise ValueError("pdb path is required in offline mode")
    pdb_path = Path(pdb_code)
    if pdb_path.exists():
        return pdb_path
    raise FileNotFoundError(pdb_code)


def run_ananas(pdb_str, path, sym, root, json_module, np_module, sym_it_func):
    pdb_filename = Path("outputs") / path / "ananas_input.pdb"
    out_filename = Path("outputs") / path / "ananas.json"
    pdb_filename.parent.mkdir(parents=True, exist_ok=True)
    pdb_filename.write_text(pdb_str)
    ananas_exe = get_ananas_exe(root)
    command = [str(ananas_exe), str(pdb_filename), "-u", "-j", str(out_filename)]
    if sym is not None:
        command.append(sym)
    subprocess.check_call(command)
    try:
        out = json_module.loads(out_filename.read_text())
        results, au = out[0], out[-1]["AU"]
        group = au["group"]
        chains = au["chain names"]
        rmsd = results["Average_RMSD"]
        print(f"AnAnaS detected {group} symmetry at RMSD:{rmsd:.3}")
        c = np_module.array(results["transforms"][0]["CENTER"])
        axes = [np_module.array(t["AXIS"]) for t in results["transforms"]]
        new_lines = []
        for line in pdb_str.split("\n"):
            if line.startswith("ATOM"):
                chain = line[21:22]
                if chain in chains:
                    x = np_module.array([float(line[i : (i + 8)]) for i in [30, 38, 46]])
                    if group[0] == "c":
                        x = sym_it_func(x, c, axes[0])
                    if group[0] == "d":
                        x = sym_it_func(x, c, axes[1], axes[0])
                    coord_str = "".join(["{:8.3f}".format(a) for a in x])
                    new_lines.append(line[:30] + coord_str + line[54:])
            else:
                new_lines.append(line)
        return results, "\n".join(new_lines)
    except Exception:
        return None, pdb_str


def run_command(command, steps, num_designs, shm_dir: Path):
    process = subprocess.Popen(command)
    try:
        for _ in range(num_designs):
            for n in range(steps):
                step_file = shm_dir / f"{n}.pdb"
                wait = True
                while wait:
                    time.sleep(0.1)
                    if step_file.exists():
                        pdb_str = step_file.read_text()
                        if pdb_str.endswith("TER"):
                            wait = False
                        elif process.poll() is not None:
                            raise RuntimeError("RFdiffusion process ended early")
                    elif process.poll() is not None:
                        raise RuntimeError("RFdiffusion process ended early")
                print(f"step {n + 1}/{steps}")
                if step_file.exists():
                    step_file.unlink()
        process.wait()
    except KeyboardInterrupt:
        process.send_signal(signal.SIGTERM)
        raise


def run_diffusion(
    contigs,
    path,
    pdb,
    iterations,
    symmetry,
    order,
    hotspot,
    chains,
    add_potential,
    partial_T,
    num_designs,
    use_beta_model,
    root,
    rfdiffusion_dir,
):
    full_path = Path("outputs") / path
    full_path.mkdir(parents=True, exist_ok=True)
    opts = [f"inference.output_prefix={to_posix(full_path)}", f"inference.num_designs={num_designs}"]
    if symmetry == "auto":
        raise ValueError("symmetry=auto is not supported in the offline lite mode")
    if symmetry in ["cyclic", "dihedral"]:
        sym, copies = {"cyclic": (f"c{order}", order), "dihedral": (f"d{order}", order * 2)}[symmetry]
    else:
        sym, copies = None, 1
    contigs, is_fixed = parse_contigs_raw(contigs)
    if is_fixed and (pdb is None or str(pdb).strip() == ""):
        raise ValueError("fixed/binder contigs require a pdb path")
    if is_fixed:
        pdb_filename = full_path / "input.pdb"
        pdb_filename.write_text(Path(get_pdb(pdb)).read_text())
        opts.append(f"inference.input_pdb={to_posix(pdb_filename)}")
    opts.append(f"diffuser.T={iterations}")
    if hotspot is not None and hotspot != "":
        hotspot = ",".join(hotspot.replace(",", " ").split())
        opts.append(f"ppi.hotspot_res=[{hotspot}]")
    if sym is not None:
        sym_opts = ["--config-name", "symmetry", f"inference.symmetry={sym}"]
        if add_potential:
            sym_opts += [
                'potentials.guiding_potentials=["type:olig_contacts,weight_intra:1,weight_inter:0.1"]',
                "potentials.olig_intra_all=True",
                "potentials.olig_inter_all=True",
                "potentials.guide_scale=2",
                "potentials.guide_decay=quadratic",
            ]
        opts = sym_opts + opts
        contigs = sum([contigs] * copies, [])
    contig_value = f"contigmap.contigs=[{format_contigs_for_rfdiffusion(contigs)}]"
    shm_dir = Path("outputs") / "shm"
    shm_dir.mkdir(parents=True, exist_ok=True)
    opts += ["inference.dump_pdb=True", f"inference.dump_pdb_path={to_posix(shm_dir)}", contig_value]
    if use_beta_model:
        opts += ["inference.ckpt_override_path=./RFdiffusion/models/Complex_beta_ckpt.pt"]
    command = [sys.executable, str(rfdiffusion_dir / "run_inference.py")] + opts
    print("mode:", "fixed" if is_fixed else "free")
    print("output:", full_path)
    print("contigs:", contigs)
    print("command:", " ".join(command))
    run_command(command, iterations, num_designs, shm_dir)
    return contigs, copies


def create_zip(path):
    output = Path("outputs")
    zip_path = output / f"{path}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zipf:
        target_dir = output / path
        if target_dir.exists():
            for file_path in target_dir.rglob("*"):
                if file_path.is_file():
                    zipf.write(file_path, file_path.relative_to(output))
        traj_dir = output / "traj"
        if traj_dir.exists():
            for file_path in traj_dir.glob(f"{path}*"):
                if file_path.is_file():
                    zipf.write(file_path, file_path.relative_to(output))
    return zip_path


def read_gpu_info():
    try:
        result = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader"],
            text=True,
        ).strip()
        return result
    except Exception:
        return ""


def main():
    args = parse_args()
    root = Path(__file__).resolve().parent
    os.chdir(root)
    if args.use_batch_defaults:
        args.repeatnumber = 64
        args.name = "MLH1CPMS2C_MLH1A53A57A197A265"
        args.contigs = "A:70-150"
        args.pdb = str(root / "MLH1CPMS2C.pdb")
        args.iterations = 50
        args.hotspot = "A53,A57,A197,A265"
        args.num_designs = 1
    if args.test:
        args.repeatnumber = 2
        args.name = "test_MLH1_MCA"
        args.contigs = "A:70-150"
        args.pdb = str(root / "MLH1-C_monomer.pdb")
        args.iterations = 25
        args.hotspot = "A53,A57,A197,A265"
        args.num_designs = 1
        args.visual_mode = "none"
        if args.cuda_visible_devices is None or args.cuda_visible_devices == "":
            args.cuda_visible_devices = "0"
    set_cuda_visible_devices(args.cuda_visible_devices)
    rfdiffusion_dir, colabdesign_dir = ensure_paths(root)
    designability_script = find_designability_script(colabdesign_dir)
    import numpy as np
    import torch
    from psutil import virtual_memory
    ram_gb = virtual_memory().total / 1e9
    print(f"System {ram_gb:.1f} GB available RAM")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Using device:", device)
    if device.type == "cuda":
        print(torch.cuda.get_device_name(0))
    params_done = root / "params" / "done.txt"
    if not params_done.exists():
        params_done = rfdiffusion_dir / "params" / "done.txt"
    enable_designability = True
    if not params_done.exists():
        print("params/done.txt not found, skip AlphaFold/MPNN")
        enable_designability = False
    if designability_script is None:
        print("colabdesign not found, skip AlphaFold/MPNN")
        enable_designability = False
    randomname = "".join(random.choices(string.ascii_lowercase + string.digits, k=2))
    outputs_dir = root / "outputs"
    outputs_dir.mkdir(exist_ok=True)
    for repeatnumber_i in range(args.repeatnumber):
        print("current repeat number:", repeatnumber_i)
        extranumber = 1
        path = f"{args.name}_{randomname}_{extranumber:04d}"
        while (outputs_dir / f"{path}_0.pdb").exists():
            extranumber += 1
            path = f"{args.name}_{randomname}_{extranumber:04d}"
        flags = {
            "contigs": args.contigs,
            "pdb": args.pdb,
            "order": args.order,
            "iterations": args.iterations,
            "symmetry": args.symmetry,
            "hotspot": args.hotspot,
            "path": path,
            "chains": args.chains,
            "add_potential": args.add_potential,
            "num_designs": args.num_designs,
            "use_beta_model": args.use_beta_model,
            "visual": args.visual,
            "partial_T": args.partial_T,
        }
        for k, v in list(flags.items()):
            if isinstance(v, str):
                flags[k] = v.replace("'", "").replace('"', "")
        start_time = time.time()
        gpu_info_start = read_gpu_info()
        contigs, copies = run_diffusion(
            contigs=flags["contigs"],
            path=flags["path"],
            pdb=flags["pdb"],
            iterations=flags["iterations"],
            symmetry=flags["symmetry"],
            order=flags["order"],
            hotspot=flags["hotspot"],
            chains=flags["chains"],
            add_potential=flags["add_potential"],
            partial_T=flags["partial_T"],
            num_designs=flags["num_designs"],
            use_beta_model=flags["use_beta_model"],
            root=root,
            rfdiffusion_dir=rfdiffusion_dir,
        )
        if enable_designability:
            contigs_str = format_contigs_for_rfdiffusion(contigs).replace(" ", ":")
            opts = [
                f"--pdb=outputs/{path}_0.pdb",
                f"--loc=outputs/{path}",
                f"--contig={contigs_str}",
                f"--copies={copies}",
                f"--num_seqs={args.num_seqs}",
                f"--num_recycles={args.num_recycles}",
                f"--rm_aa={args.rm_aa}",
                f"--mpnn_sampling_temp={args.mpnn_sampling_temp}",
                f"--num_designs={args.num_designs}",
            ]
            if args.initial_guess:
                opts.append("--initial_guess")
            if args.use_multimer:
                opts.append("--use_multimer")
            if args.use_solubleMPNN:
                opts.append("--use_soluble")
            command = [sys.executable, str(designability_script)] + opts
            subprocess.check_call(command)
        end_time = time.time()
        gpu_info_end = read_gpu_info()
        runtime_sec = end_time - start_time
        log_path = outputs_dir / f"{path}.log"
        log_lines = [
            f"path={path}",
            f"start_time={start_time}",
            f"end_time={end_time}",
            f"runtime_sec={runtime_sec}",
            f"gpu_start={gpu_info_start}",
            f"gpu_end={gpu_info_end}",
        ]
        log_path.write_text("\n".join(log_lines))
        archive = create_zip(path)
        if args.save_dir:
            save_dir = Path(args.save_dir)
            save_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(archive, save_dir / archive.name)
        print(f"completed: {path}")


if __name__ == "__main__":
    main()
