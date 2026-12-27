"""Prepare Tariq's mechanics on a clean Lightkeeper checkout in a new directory."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
# Check the files we patch and the upstream test helper after newline normalization.
COMMON = {
    "server/abilities.py": "10f59a955db8ce75ad24eca9602d766add07f5b6c6da5f29941fc4ac55860dad",
    "server/feats.py": "4a84599e1b737bb62ae54490cdc7cf19c55a85fb35b6c8e0e99acdb531619bea",
    "tools/simfight.py": "df896ab2a20d6bf725eeec79ebd26175d2298944dd40a621b0c15da84d0af075",
}
PROLOGUES = {
    "74d7c7303842e59b3d171fc25aa3a33f29dc730196c67b8441fbdaf2d7908ce9": "7ead239",
    "e03891ae14e13f66aaad1e55e81ae4620ab7c6b36ed32dad426c19dbef2369db": "b722968",
}


def prepare(source, destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Use a new output directory: {destination}")
    if source in destination.resolve().parents:
        raise ValueError("Choose an output directory outside the upstream checkout")
    files = [*(source / "server").glob("*.py"), source / "tools/simfight.py"]
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError("Expected regular upstream Python files")
    code = {p.relative_to(source).as_posix(): p.read_bytes().replace(b"\r\n", b"\n") for p in files}
    if "server/gate.py" not in code or any(p.startswith("server/cn_tarik") for p in code):
        raise ValueError("Use the root of a clean Lightkeeper checkout")
    checks = {p: hashlib.sha256(code.get(p, b"")).hexdigest() for p in (*COMMON, "server/prologue.py")}
    base = PROLOGUES.get(checks["server/prologue.py"])
    if not base or any(checks[p] != digest for p, digest in COMMON.items()):
        raise ValueError("Unexpected upstream sources. See the supported revisions in README.md")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp).resolve()
        (root / "server").mkdir()
        (root / "tools").mkdir()
        for path, data in code.items():
            (root / path).write_bytes(data)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
        patch = (HERE / "integration.patch").read_bytes().replace(b"\r\n", b"\n")
        for flags in (["--check"], []):
            subprocess.run(["git", "apply", "--no-index", *flags, "-"], cwd=root,
                           env=env, input=patch, check=True)
        for path in checks:
            if path.startswith("server/") and (root / path).read_bytes() == code[path]:
                raise RuntimeError(f"Patch skipped {path}")
        for name in ("cn_tarik.py", "cn_tarik_mastery.py"):
            shutil.copyfile(HERE / "server" / name, root / "server" / name)
        for path in root.rglob("*.py"):
            compile(path.read_bytes(), str(path), "exec")
        shutil.copytree(root, destination)
    return base


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path, help="Clean checkout with server/ and tools/")
    parser.add_argument("output", type=Path, help="New sibling directory for the patched server")
    args = parser.parse_args()
    revision = prepare(args.upstream.resolve(), args.output.absolute())
    print(f"Prepared Tariq on {revision} in {args.output}. No saves or game data copied.")
