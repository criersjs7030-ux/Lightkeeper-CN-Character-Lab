"""Build inputs for the V12 PC renderer from a clean loader and your local preview."""
import argparse
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = "7c5bd1898d095dcb9ac17c75a05afdc2039a0f81"
INPUTS = {
    "CMakeLists.txt": "aaef9cb042c3a7423e44",
    "src/main.c": "015e02e5526a8fdba92e",
    "src/window.c": "ecc8658fc65b96d3a24a",
    "src/input.c": "aade9225f83b747fea0d",
    "src/vulkan.c": "b5a92b195c5536d67d66",
    "src/vk_follow.c": "6c57b3501bef8f810207",
}
RIG = {"actor.dat": 2007020, "fire_mesh.dat": 3779404,
       "atlas.rgba": 16777216, "normal.rgba": 16777216, "emission.rgba": 16777216}
HEADERS = """battle_nodes cn_labels cn_panels cn_submit content current detect draw features
             hud_face level_data native_editor osiris_paint preview preview_hd slot_art
             stream swap_hide track trial_tags wide_track""".split()


def stage(base, preview, output, spirv_dir):
    if output.exists() or output.is_symlink() or any(
            output.resolve().is_relative_to(p) for p in (base, preview, HERE.parents[2])):
        raise ValueError("Use a new output outside the loader, lab and preview trees")
    for name, size in RIG.items():
        path = preview / "rig" / name
        if not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"Missing or incompatible {name}. Build the standalone h113 preview first.")
    sources = {}
    for name, expected in INPUTS.items():
        sources[name] = (base / name).read_bytes().replace(b"\r\n", b"\n")
        if not hashlib.sha256(sources[name]).hexdigest().startswith(expected):
            raise ValueError(f"Unexpected {name}. Use a clean upstream loader at {BASE}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        work = Path(scratch).resolve()
        loader = work / "loader"
        for d in ("src", "fsr3", "tests", "shaders"):
            shutil.copytree(base / d, loader / d)
        for name, data in sources.items():
            (loader / name).write_bytes(data)
        patch = (HERE / "renderer.patch").read_bytes().replace(b"\r\n", b"\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = str(work.parent)
        for options in (["--check"], []):
            subprocess.run(["git", "apply", "--no-index", *options, "-"], cwd=work,
                           input=patch, env=env, check=True)
        for name, data in sources.items():
            if (loader / name).read_bytes() == data:
                raise RuntimeError(f"Git did not patch {name}")
        for name in HEADERS:
            shutil.copyfile(HERE / "ui" / (name + ".h"), loader / "src" / (name + ".h"))
        model = runpy.run_path(str(HERE / "model/build.py"))
        model["stage"](loader / "src", preview, spirv_dir)
        loader.rename(output)
    print("V12 renderer sources ready in", output)


def install(binary, preview, profile):
    if not (profile / "server9/panel10.py").is_file() or not (profile / "osiris_avatar.png").is_file():
        raise ValueError("Choose an isolated V12 directory created by prepare.py")
    for path in (profile / "rig", profile / "portrait12.exe"):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Use a fresh V12 profile. Refusing to overwrite {path}")
    if not binary.is_file():
        raise FileNotFoundError(binary)
    with tempfile.TemporaryDirectory(dir=profile) as scratch:
        temp = Path(scratch)
        (temp / "rig").mkdir()
        for name, size in RIG.items():
            file = preview / "rig" / name
            if file.stat().st_size != size:
                raise ValueError(f"Unexpected size for {file}")
            shutil.copyfile(file, temp / "rig" / name)
        shutil.copyfile(binary, temp / "portrait12.exe")
        (temp / "rig").rename(profile / "rig")
        (temp / "portrait12.exe").rename(profile / "portrait12.exe")
    print("Installed your local renderer and five rig files in", profile)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    src = sub.add_parser("stage", help="Prepare a separate source tree for CMake")
    src.add_argument("loader", type=Path)
    src.add_argument("preview", type=Path)
    src.add_argument("output", type=Path)
    src.add_argument("--spirv-dir", type=Path)
    deploy = sub.add_parser("install", help="Install the new executable and your private rig")
    deploy.add_argument("binary", type=Path)
    deploy.add_argument("preview", type=Path)
    deploy.add_argument("profile", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.loader.resolve(), args.preview.resolve(), args.output.absolute(),
              args.spirv_dir.resolve() if args.spirv_dir else None)
    else:
        install(args.binary.resolve(), args.preview.resolve(), args.profile.resolve())
