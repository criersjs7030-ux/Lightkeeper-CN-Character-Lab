"""Assemble a separate shared-card variant of the public h113 practice profile."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from prepare import prepare


def change(file, *pairs):
    code = file.read_text(encoding="utf-8")
    for before, after in pairs:
        if code.count(before) != 1:
            raise ValueError(f"Unexpected source in {file.name}. Check the pinned h113 version.")
        code = code.replace(before, after)
    compile(code, str(file), "exec")
    file.write_text(code, encoding="utf-8", newline="\n")


def assemble(source, dest):
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"Choose a new directory for the roster profile: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        root = Path(work) / "shared"
        prepare("h113", source, root)
        server = root / "server"
        shutil.copyfile(HERE / "shared_card.py", server / "shared_card.py")
        shutil.copyfile(HERE / "test_roster.py", root / "test_roster.py")
        change(server / "gate.py",
               ('            handler(eid, *args)',
                '            import shared_card\n'
                '            if not shared_card.handle(self, name, eid, args):\n'
                '                handler(eid, *args)'),
               ('            self.avatar_id = self.area_create(os.environ.get("DRGATE_AVATAR_CLASS", "PlayerAvatar"), props, eid)',
                '            if not mission:\n'
                '                import shared_card\n'
                '                shared_card.login(self, props)\n'
                '            self.avatar_id = self.area_create(os.environ.get("DRGATE_AVATAR_CLASS", "PlayerAvatar"), props, eid)'))
        change(server / "characters.py",
               ('return {"Role_roleID": self.role,',
                'import shared_card\n        return {"Role_roleID": shared_card.card_id(self.role),'),
               ('session.set_props(me, {"Role_preSwitchRoleID": role})',
                'import shared_card\n        session.set_props(me, {"Role_preSwitchRoleID": shared_card.card_id(role)})'))
        change(server / "relics.py",
               ('            self.list_pop(self.avatar_id, "Role_starRoleList", stars.index(role))',
                '            import shared_card\n'
                '            visible = shared_card.stars(self) if hasattr(self, "card_ids") else stars\n'
                '            if role in visible:\n'
                '                self.list_pop(self.avatar_id, "Role_starRoleList", visible.index(role))'))
        change(root / "run.py",
               ('    options, args = parse()\n',
                '    options, args = parse()\n    options.range113 = True\n'),
               ('    env["DRGATE_RELIQUARY"] = "113"',
                '    env["DRGATE_RELIQUARY"] = "113"\n'
                '    env["DRGATE_OSIRIS_OWNER"] = str(OUTPUT / "portrait.owner")'),
               ('    save = OUTPUT / ("training.json" if options.range113 else "probe.json")',
                '    save = OUTPUT / "roster.json"'),
               ('        save = OUTPUT / "verify113.json"',
                '        save = OUTPUT / "roster_verify.json"'))
        shutil.copytree(root, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Clean pinned Project Lightkeeper server/ directory")
    parser.add_argument("output", type=Path, help="New standalone practice profile directory")
    args = parser.parse_args()
    assemble(args.source.resolve(), args.output.absolute())
    print(f"Prepared h113 roster in {args.output}. No client files, runtime data or saves copied.")
