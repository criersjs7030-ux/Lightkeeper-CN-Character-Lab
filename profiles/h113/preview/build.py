"""Convert a local 8464 #2 package and two CC0 motions into a local preview."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def bake(root, compiler):
    # Compile the public C adapter against the just-generated headers. Keep the
    # binary off the asset search path and only save its validated frame data.
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / ("bake.exe" if sys.platform == "win32" else "bake")
        source = str(HERE / "bake.c")
        headers = str(root / "headers")
        if Path(compiler).stem.lower() in ("cl", "clang-cl"):
            cmd = [compiler, "/nologo", "/std:c11", "/O2", "/W4",
                   "/I" + headers, source, "/Fe:" + str(dest)]
        else:
            cmd = [compiler, "-std=c11", "-O2", "-I", headers, source, "-o", str(dest), "-lm"]
        subprocess.run(cmd, check=True, cwd=tmp)
        data = subprocess.check_output([str(dest)], cwd=tmp)
    if len(data) != 720 * 4100:
        raise ValueError("Unexpected 60 fps pose buffer size")
    (root / "idle60.bin").write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    model = parser.add_mutually_exclusive_group(required=True)
    model.add_argument("--package", type=Path)
    model.add_argument("--reuse-rig", action="store_true", help="Use the model_build output in --out")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--motion", type=Path, required=True, help="KinemIQ v1.0 GLB zip")
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--cc", help="C11 compiler in PATH, e.g. cl or gcc")
    args = parser.parse_args()
    if args.reference and args.reuse_rig:
        parser.error("--reference is only used when building a new rig")
    if sys.byteorder != "little":
        parser.error("Use a little-endian host")
    names = [args.cc] if args.cc else ["cl", "cc", "gcc", "clang"]
    cc = next((shutil.which(name) for name in names if shutil.which(name)), None)
    if not cc:
        parser.error("Install a C11 compiler. On Windows open the x64 Native Tools prompt for VS 2022.")
    root = args.out.resolve()
    motion = args.motion.resolve(strict=True)
    py = [sys.executable, "-B", "-X", "utf8"]
    if args.package:
        cmd = py + [str(HERE.parent / "model_build/build.py"), "--package", str(args.package),
                    "--blender", args.blender, "--out", str(root)]
        if args.reference:
            cmd += ["--reference", str(args.reference)]
        subprocess.run(cmd, check=True)
    elif not (root / "rig/actor.dat").is_file():
        parser.error("--reuse-rig expects an existing model_build directory")
    subprocess.run(py + [str(HERE / "motion.py"), str(root), str(motion)], check=True)
    bake(root, cc)
    print("Built 720 frames for one 12-second loop in", root)


if __name__ == "__main__":
    main()
