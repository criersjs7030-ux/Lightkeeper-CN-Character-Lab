"""Build a new local V12 practice save from a disposable post-tutorial profile.

Run the copy in the prepared directory with python -I -B seed.py.
No account, client, server, or network access is used.
"""
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile
import time

ROOT = Path(__file__).absolute().parent
TAN, OSIRIS = "h104", "h113"
TEAM_LEVEL = 120
SCOUT = "aw03a05"
MODULES = (1102, 1106, 1110)
ATTRIBUTES = ("204", "205", "208", "211")
CONTRACTS = ((3, 306027, 1690), (4, 406017, 1691))
STOCK = {"2000001": 2_000_000, "4200001": 99, "4200004": 99, "4200006": 99,
         "4200008": 99, "4502101": 1, "4500032": 10, "4510001": 6}


def local(path):
    """Reject redirected directories and linked files, even for the seed."""
    if path.resolve(strict=True) != path:
        raise ValueError(f"Expected an independent path for {path.name}")
    info = path.lstat()
    if (path.is_symlink() or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or (not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
        raise ValueError(f"Linked or non-regular input: {path.name}")
    return path


def table(name):
    file = local(ROOT / "runtime" / "tables" / (name + ".json"))
    return json.loads(file.read_bytes())


def add(avatar, bag, **record):
    records = avatar.setdefault(bag, {})
    uid = secrets.token_hex(12)
    while uid in records:
        uid = secrets.token_hex(12)
    records[uid] = dict(record, uid=uid)
    return uid


def gear(avatar, hero, now):
    """Roll the same two Solar contracts from the installed CN tables."""
    modules = table("ArtifactModuleLaunchData")
    pool = table("ArtifactAttrPoolLaunchData")
    limits = table("ArtifactAttrIntervalRandomData")["100"]
    base = limits["high"]
    maximum = base + limits["refinedMax"]
    for slot, number, skill in CONTRACTS:
        row = modules[str(number)]
        if (row["slotID"] != slot or row["skillID"] != skill or row["elementType"] != 2
                or row["quality"] != 6 or OSIRIS in row.get("disableRoles", [])
                or not set(ATTRIBUTES).issubset(pool[str(row["attrPoolID"])])):
            raise ValueError(f"Unsupported CN contract in slot {slot}")
        uid = add(avatar, "artifacts", id=number, level=100, exp=0, enLevel=5, enExp=0,
                  randAttr=dict.fromkeys(ATTRIBUTES, maximum), fixAttr=dict.fromkeys(ATTRIBUTES, base),
                  isNew=False, lockFlag=False, gotTime=now, suitID=0)
        hero["artifactDict"][str(slot)] = uid


def forge(avatar, now):
    """Spare level-one scout and three compatible modules for the native forge."""
    weapon = table("WeaponData")[SCOUT]
    if weapon.get("gunType") != 3 or weapon.get("itemID") != 30003205:
        raise ValueError("The CN scout rifle record does not match this profile")
    drops = table("PerkDropData")
    perks = []
    for group, _ in weapon.get("AccPerk", []):
        pool = drops[str(group)].get("PerkDropGroup", [])
        # Use one reproducible legal choice per group in this local fixture.
        if pool:
            perks.append(next(p["perkID"] for p in pool if p.get("weight", 1) > 0))
    add(avatar, "weapons", weaponID=SCOUT, level=1, exp=0, enhanceLevel=0,
        fixPerk=weapon.get("fixPerkPropID") or "", masterWorkPerk=weapon.get("featurePerk") or "",
        catalystPerk="", gotTime=now, isNew=False, isFocus=False, isSpare=False,
        equipTime=now, bulletNum=30, bulletNumMask=0, ammoNum=180, score=0, dyeColor=0,
        perkList=perks, canSelectFixPerkList=[], canSelectPerkList=[], enhanceCost={},
        moduleDict={}, perkLevel=[], resonancePerk={}, exoticResonance={}, perkEchoLevel=0)
    modules = table("WeaponModuleData")
    attributes = table("WeaponModuleAttrData").values()
    for slot, number in enumerate(MODULES, 1):
        row = modules[str(number)]
        if row["slot"] != slot or row["quality"] != 4 or weapon["gunType"] not in row["weaponType"]:
            raise ValueError(f"Unexpected scout module in slot {slot}")
        rolls = {str(min(a["id"] for a in attributes if a["attrPoolID"] == pool and a["weight"] > 0)): 1
                 for pool in row["attrPool"]}
        add(avatar, "mods", id=number, skillNum=1, skillValues=[0], attr=rolls, refining=1,
            traitLevel=0, traitPerk="", getTime=now, usingWeapon=[])


def prepare(db):
    players = db.get("avatars") if isinstance(db, dict) else None
    if not isinstance(players, dict) or len(players) != 1:
        raise ValueError("Use a disposable Lightkeeper profile with exactly one character")
    role_id, avatar = next(iter(players.items()))
    if (not isinstance(avatar, dict) or not role_id.isdecimal() or str(avatar.get("roleid")) != role_id
            or avatar.get("login_step", 30) != 30 or not avatar.get("name")):
        raise ValueError("Complete character creation and the tutorial in the disposable profile first")
    role_data = table("RoleData")
    relics = table("ReliquaryData")
    if not all(role in role_data and role[1:] in relics for role in (TAN, OSIRIS)):
        raise ValueError("Matching CN data for both h104 and h113 is required")
    if table("RoleTeamLevelData")[str(TEAM_LEVEL)]["skillLevel"] < 18 or "5" not in table("RolePrimeLevelData"):
        raise ValueError("The installed progression tables do not match V12")
    now = int(time.time())
    avatar.update(role=TAN, teamLevel=TEAM_LEVEL, teamExp=0, tanInventoryV1=True)
    avatar["stars"] = [TAN] + [role for role in avatar.get("stars", []) if role not in (TAN, OSIRIS)]
    public = avatar.setdefault("pub_info", {})
    public.update(teamLevel=TEAM_LEVEL)
    public.setdefault("name", avatar["name"])
    public.setdefault("region", avatar.get("region", 0))
    public.setdefault("lastOnline", now)
    items = avatar.setdefault("items", {})
    for key, amount in STOCK.items():
        items[key] = max(items.get(key, 0), amount)
    # Both cards receive the server's default weapons. Keep other role records intact.
    for role in (TAN, OSIRIS):
        avatar.get("equips", {}).pop(role, None)
        row = avatar.setdefault("roles", {}).setdefault(role, {})
        row.pop("equips", None)
        row["artifactDict"] = {}
        row.setdefault("reliquaryData", {}).setdefault("levelData", {}).update(
            {"1": 1, "21": 3 if role == OSIRIS else 1, "22": 1})
    hero = avatar["roles"][OSIRIS]
    hero.update(level=TEAM_LEVEL, exp=0, primeLevel=5)
    gear(avatar, hero, now)
    forge(avatar, now)


def main():
    local(ROOT)
    runtime = local(ROOT / "runtime")
    target = runtime / "training.json"
    if target.exists() or target.is_symlink():
        raise FileExistsError("An existing practice save cannot be replaced")
    local(runtime / "tables")
    seed = local(local(ROOT / "restore") / "probe.json")
    db = json.loads(seed.read_bytes())
    prepare(db)
    # Publish only a complete file, even if two launchers race at first startup.
    with tempfile.TemporaryDirectory(dir=runtime) as work:
        pending = Path(work) / target.name
        pending.write_text(json.dumps(db, allow_nan=False), encoding="utf-8")
        if os.name == "nt":
            pending.rename(target)  # Windows refuses to overwrite a file here.
        else:
            os.link(pending, target)
    print("Created the V12 practice save. Start as Tan-2 and use the star to switch to Osiris.")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, TypeError, AttributeError, StopIteration) as error:
        raise SystemExit(f"V12 seed failed. Check the disposable profile and CN tables. {error}") from None
