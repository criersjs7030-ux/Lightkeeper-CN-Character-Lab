"""Build an isolated V12 practice server from clean Lightkeeper Python sources."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
COMMON = HERE.parents[2] / "profiles/h113/server"
BASE = "89713ed4c9ac79c00bde8b266a0b4f3935de156f"
# The upstream files changed by integration.patch, normalized to LF.
EXPECTED = {
    "abilities.py": "b89ca35bc16a9f2d28aa1f6bd1966622ef7e7fb953724bad25a1b8894e1c004e",
    "artifacts.py": "7c834fac97ae3162d126fee003e6acd15769adcbceb181134557fb681fbc2aab",
    "characters.py": "4d7bb1747033a93cebf80c7965d14728a9ff09ef538376ae4c428d2867c2bce5",
    "combat.py": "795997f7c0a456e7351b02d1cb671b824c8f2b1400aaa7b0079621e782174a4b",
    "drserver.py": "23972d20c66cfd3a1224d9f866b41dfc954b7ed7cc27088fc9a7670421e080a6",
    "enemies.py": "af195aebb3035c1fa80a7bbbe156988660d96ec9bf36fb51cf79a5fb290f3952",
    "gate.py": "4b089b3e50a5efa2b6a78fd5a4389902c89a1fdf05b66e48b160e4f45a532e0c",
    "prologue.py": "6f77bdada95da402a8b431912159b41bdf983a970e2526f03a725e41d25d96da",
    "relics.py": "4909eb47ea5a38382fd464a8e7f789d3d84c0feea89e3970aadb557e2fab30d8",
    "rewards.py": "fb58bd93e82e796296696acd4aeb0c269179f3245e238e33207142a0c0461315",
    "strikes.py": "3c8bf62d1359ab32c20b376ee8b33eb53d95b75d00d349df16b4d062a81de639",
}
UNCHANGED = (
    "bounties.py", "conditions.py", "draws.py", "fishing.py", "football.py",
    "ground.py", "handbook.py", "haven.py", "missions.py", "mpack.py", "platforms.py",
    "quests.py", "races.py", "shops.py", "sparrow.py", "steps.py", "unsheathed.py", "weaponry.py",
)
MODULES = ("growth.py", "panel10.py", "h113_values.py", "osiris.py", "osiris_effects.py",
           "phoenix_radius.py", "summons.py")


def assemble(source, destination):
    source = source.resolve()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Use a new V12 directory: {destination}")
    if destination.resolve().is_relative_to(source):
        raise ValueError("Choose a profile directory outside the source server")
    sources = {}
    for name in (*EXPECTED, *UNCHANGED):
        p = source / name
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"Missing regular file {name} at {BASE}")
        data = p.read_bytes().replace(b"\r\n", b"\n")
        if name in EXPECTED and hashlib.sha256(data).hexdigest() != EXPECTED[name]:
            raise ValueError(f"Unexpected {name}. Use a clean upstream server/ at {BASE}")
        sources[name] = data
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp).resolve()
        server = root / "server9"
        server.mkdir()
        for name, data in sources.items():
            (server / name).write_bytes(data)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
        patch = (HERE / "integration.patch").read_bytes().replace(b"\r\n", b"\n")
        for flags in (["--check"], []):
            subprocess.run(["git", "apply", "--no-index", *flags, "-"], cwd=root,
                           env=env, input=patch, check=True)
        for name in EXPECTED:
            if (server / name).read_bytes() == sources[name]:
                raise RuntimeError(f"Patch skipped {name}")
        for name in MODULES:
            shutil.copyfile(HERE / "server" / name, server / name)
        for name in ("osiris_native.py", "osiris_tips.py"):
            shutil.copyfile(COMMON / name, server / name)
        for name in ("seed.py", "run.py", "osiris_avatar.png"):
            shutil.copyfile(HERE / name, root / name)
        for path in root.rglob("*.py"):
            compile(path.read_bytes(), str(path), "exec")
        shutil.copytree(root, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Clean upstream server/ at " + BASE)
    parser.add_argument("output", type=Path, help="New directory for the V12 practice profile")
    args = parser.parse_args()
    assemble(args.source, args.output.absolute())
    print(f"Prepared V12 in {args.output}. No game data or saves copied.")
