"""Assemble one source profile in a new directory. No network or game files."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = "89713ed4c9ac79c00bde8b266a0b4f3935de156f"
PROFILES = {
    "h110": ("server/crystal.py", "test_skill_loop.py"),
    "h111": ("server/antonio.py", "test_skill_loop.py"),
    "h113": ("server/osiris.py", "server/osiris_native.py", "server/osiris_effects.py",
             "server/phoenix_radius.py", "server/osiris_tips.py",
             "test_skill_loop.py", "Relic113.cs", "build-panel.ps1"),
    "h209": ("server/sima.py", "test_skill_loop.py"),
    "h314": ("server/sjur.py", "test_skill_loop.py"),
    "h315": ("server/wolf315.py", "test_skill_loop.py"),
    "colossus": ("server/redwolf.py", "test_skill_loop.py"),
    "hammer201": ("server/hammer.py", "test_skill_loop.py"),
    "axe203": ("server/axe.py", "server/axe_rules.py", "test_skill_loop.py", "test_rules.py"),
    "shield207": ("server/shield.py", "server/shield_rules.py", "test_skill_loop.py"),
    "trick302": ("server/trick.py", "test_skill_loop.py"),
    "gold303": ("server/gold.py", "test_skill_loop.py"),
    "horus107": ("server/horus.py", "test_skill_loop.py"),
    "tdb114": (),
}
# Git blob IDs from affected upstream files. Normalize checkout newlines.
BLOBS = {
    "abilities.py": "87c93fce826ed9e814dd4598ff23d75712fb228b",
    "characters.py": "d72f89c978281aa2307ff24934ecf9010b02bd74",
    "combat.py": "e81a9624b141c107d72af7398152dde6422b61c4",
    "enemies.py": "308325484c1013891cf9a05edc75d243ffbe32ed",
    "gate.py": "9e2073763a88d2bf1ec39bbf5eb9212e718a6fab",
    "prologue.py": "8d61f62a562348ff8fe9e8fbab29e62fa3c9db27",
    "sparrow.py": "1438eda1ae230fa35b07db0447330f7a1626240f",
}


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def prepare(role, source, dest):
    profile = HERE / "profiles" / role
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"Choose an unused output directory: {dest}")
    if not (source / "gate.py").is_file():
        raise ValueError("Pass the upstream server directory containing gate.py")
    code = {path.name: path.read_bytes().replace(b"\r\n", b"\n")
            for path in source.glob("*.py") if not path.is_symlink() and path.is_file()}
    for name, oid in BLOBS.items():
        if name not in code or blob_id(code[name]) != oid:
            raise ValueError(f"Unexpected {name}. Use a clean server directory at {BASE}")
    if any(Path(p).name in code for p in PROFILES[role] if p.startswith("server/")):
        raise ValueError("Role modules already present in source")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp).resolve()
        server = root / "server"
        server.mkdir()
        for name, data in code.items():
            (server / name).write_bytes(data)
        # Keep Git from discovering a surrounding repository and skipping patches.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
        patch = (profile / "integration.patch").read_bytes().replace(b"\r\n", b"\n")
        for opts in (["--check"], []):
            subprocess.run(["git", "apply", "--no-index", *opts, "-"], cwd=root,
                           input=patch, check=True, env=env)
        if (server / "characters.py").read_bytes() == code["characters.py"]:
            raise RuntimeError("Git did not apply the profile")
        for name in ("run.py", *PROFILES[role]):
            shutil.copyfile(profile / name, root / name)
        for path in root.rglob("*.py"):
            compile(path.read_bytes(), str(path), "exec")
        shutil.copytree(root, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=PROFILES)
    parser.add_argument("source", type=Path, help="Clean Project Lightkeeper server/ at " + BASE)
    parser.add_argument("output", type=Path, help="New directory for one profile")
    args = parser.parse_args()
    prepare(args.role, args.source.resolve(), args.output.absolute())
    print(f"Prepared {args.role} source in {args.output}. No runtime, game data or saves copied.")
