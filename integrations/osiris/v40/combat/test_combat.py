"""Exercise V40 with upstream Python and the player's read-only local tables."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prepare import assemble


def run(source, tables, lang):
    tables = tables.resolve(strict=True)
    for name in ("RoleData", "ReliquaryData", "BaseModel"):
        if not (tables / (name + ".json")).is_file():
            raise ValueError(f"Missing local CN table {name}")
    with tempfile.TemporaryDirectory(prefix="v40-replay-") as tmp:
        home = assemble(source, Path(tmp).resolve() / "play_avatar16")
        server = home / "server_hand23"
        if lang == "en" and not all((server / p).is_file() for p in ("relic_en40.py", "hud_en40.py", "tips_en40.py")):
            raise ValueError("The V40 locale directory is required for English tests")
        env = {key: value for key, value in os.environ.items()
               if not key.upper().startswith(("H113_", "DRGATE_", "V40_"))}
        env.update(DRGATE_OSIRIS="1", H113_TALENTS40="1", H113_LANG=lang,
                   DRGATE_DB=str(home / "runtime" / "training_hand23.json"),
                   V40_TABLES=str(tables), V40_SERVER=str(server))
        for name in ("test_echo40.py", "test_energy40.py", "test_cards40.py"):
            subprocess.run([sys.executable, "-I", "-B", "-X", "utf8",
                            str(HERE / "checks" / name), "-q"],
                           env=env, cwd=home, check=True)
        if list((home / "runtime").glob("*.json")):
            raise RuntimeError("A fixture unexpectedly created a save")
    print(f"V40 {lang} combat tests passed in a temporary profile.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Upstream server/ at the pinned revision")
    parser.add_argument("tables", type=Path, help="Local CN runtime/tables directory")
    parser.add_argument("--lang", choices=("cn", "en"), default="cn")
    opts = parser.parse_args()
    run(opts.source, opts.tables, opts.lang)
