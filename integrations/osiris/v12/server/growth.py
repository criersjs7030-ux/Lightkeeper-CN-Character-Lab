"""Native upgrade and equipment operations on V12's shared practice card."""
from collections import Counter
import os
from pathlib import Path
import tempfile
import time

from h113_values import owner_levels

HOME = Path(__file__).resolve().parents[1]
OUT = HOME / "runtime"
EDIT, OSIRIS = PAIR = ("h104", "h113")
UPGRADE = "Reliquary.TrySkillLevelUp"
WEAR = "Backpack.PutOn"
ARTIFACTS = ("Artifact.PutOnArtifactFragment", "Artifact.PutOnArtifactFragmentQuick",
             "Artifact.PutOffArtifactFragment", "Artifact.PutOffArtifactFragmentQuick")
PERSONAL = ("Reliquary.", "RolePrime.", "Dress.SetHelmetShowFlag", "Artifact.", "WeaponEnhance.", "WeaponModule.")
REPLIES = ("Role.RoleSkillUp", "Role.SwitchRoleEquip", "Artifact.PutOnRefresh", "Artifact.PutOnAllRefresh",
           "Artifact.PutOffRefresh", "Artifact.PutOffAllRefresh")


def check_profile():
    db = Path(os.environ.get("DRGATE_DB", ""))
    expected = OUT / "training.json"
    if (os.environ.get("TAN_CASE") != "panel10" or db.resolve() != expected or
            OUT.resolve() != OUT or expected.is_symlink() or
            (expected.exists() and (not expected.is_file() or expected.stat().st_nlink != 1))):
        raise RuntimeError("Launch V12 with its own runtime/training.json")


def publish_file(name, value):
    """Atomic, per-profile hints for the overlay. Never read them as gameplay input."""
    temp = None
    try:
        if OUT.resolve() != OUT:
            raise ValueError("Unexpected runtime directory")
        with tempfile.NamedTemporaryFile(dir=OUT, prefix=name, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(value)
        for delay in (.001, .002, .004, .008, .016):
            try:
                return temp.replace(OUT / name)
            except PermissionError:
                time.sleep(delay)
        temp.replace(OUT / name)
    except OSError as exc:
        print("V12 display temporarily unavailable", exc)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def publish_levels(s):
    publish_file("portrait.levels", " ".join(map(str, owner_levels(s))).encode("ascii"))


def hint(s, en, zh):
    language = os.environ.get("DRGATE_OSIRIS_TIPS", "en")
    if language != "off":
        s.entity_call("ShowTips", zh if language == "zh" else en, eid=s.avatar_id)


def view_path(s, path):
    if (len(path) > 1 and path[0] == "Role_roleData" and path[1] == OSIRIS and
            getattr(getattr(s, "characters", None), "role", None) == OSIRIS):
        return [path[0], EDIT, *path[2:]]
    return path


def client_args(s, name, args):
    ack = getattr(s, "skill_ack", None)
    if (name == "Role.RoleSkillUp" and ack and len(args) >= 3 and args[0] == ack[0]
            and str(args[1]) == ack[1] and args[2] == ack[2]):
        return (EDIT, ack[3], *args[2:])
    if name in REPLIES and args and args[0] == OSIRIS and s.characters.role == OSIRIS:
        return (EDIT, *args[1:])
    return args


def osiris_weapon_request(s, args):
    import gate
    uid = args[0]
    item = s.weapons.get(uid) if isinstance(uid, str) else None
    if not item or not isinstance(item.get("weaponID"), str):
        return hint(s, "Weapon not available.", "武器不存在，未更换")
    weapon = item["weaponID"]
    gear = gate.game_table("WeaponData").get(weapon, {})
    role = gate.game_table("RoleData").get(OSIRIS, {})
    field = {1: "primarySlotGunType", 2: "heavySlotGunType"}.get(gear.get("energyType"))
    if not field or gear.get("gunType") not in (role.get(field) or ()):
        return hint(s, "Use a scout rifle or linear fusion rifle.", "奥西里斯可用斥候步枪或线性融合步枪")
    slot = gate.weapon_slot(weapon)
    own = s.characters.equips.get(OSIRIS, {})
    if slot not in own or own[slot] not in s.weapons:
        return hint(s, "Osiris's weapon slot is not ready.", "奥西里斯的武器栏尚未就绪")
    if any(uid in slots.values() for slots in s.characters.equips.values()):
        return hint(s, "Select an unequipped weapon.", "请选择背包中闲置的武器")
    return (uid, OSIRIS, *args[2:])


def skill_request(s, args):
    """Verify the same slot, display price and actual balance before delegating to Relics.grow."""
    import relics
    from combat import table
    if (len(args) < 3 or args[0] != EDIT or s.characters.role != OSIRIS or
            not s.settled or OSIRIS not in s.relics.levels):
        return hint(s, "Reselect Osiris. No materials spent.", "请重新选择奥西里斯，未消耗材料")
    place = relics.place_of(EDIT, str(args[1]))
    if place not in relics.GROWING:
        return hint(s, "Only active abilities and the Super are supported.", "此位置未开放，未扣材料")
    real = relics.abilities(OSIRIS, place)
    if not real or relics.place_of(OSIRIS, real[0]) != place:
        return hint(s, "Relic slot mismatch. No materials spent.", "奥西里斯技能槽不匹配，未扣材料")
    old = s.relics.levels[OSIRIS][place]
    target = args[2]
    team = s.relics.team_level
    cap = min(table("RoleTeamLevelData").get(str(team), {}).get("skillLevel", 1),
              relics.MOST if team >= relics.FOR_LAST else relics.LAST_LEVELS - 1)
    # An implicit 'one more' request could be delivered and charged twice.
    if type(target) is not int or not 1 <= old < target <= cap:
        return hint(s, "Check the ability and team level limits.", "请检查奥西里斯等级和战队上限，未扣材料")
    total = Counter()
    for level in range(old, target):
        step = dict(relics.growth(OSIRIS, level, level + 1))
        if not step or step != dict(relics.growth(EDIT, level, level + 1)) or any(int(v) <= 0 for v in step.values()):
            return hint(s, "Missing or mismatched cost. No materials spent.", "升级费用缺失或不一致，未扣材料")
        total.update(step)
    if dict(total) != dict(relics.growth(OSIRIS, old, target)):
        return hint(s, "Cost mismatch. No materials spent.", "总费用不一致，未扣材料")
    if any(int(s.avatar.get("items", {}).get(str(k), 0)) < n for k, n in total.items()):
        return hint(s, "Not enough materials. No automatic crafting.", "奥西里斯材料不足，未自动合成")
    return (OSIRIS, real[0], target, *args[3:])


def perform_upgrade(s, handler, eid, original, routed):
    import relics
    place = relics.place_of(OSIRIS, routed[1])
    s.skill_ack = (OSIRIS, str(routed[1]), routed[2], str(original[1]))
    try:
        result = handler(eid, *routed)
    finally:
        s.skill_ack = None
    if s.relics.levels[OSIRIS][place] == routed[2]:
        publish_levels(s)
        slot = {21: "Q", 22: "V", 1: "F"}[place]
        hint(s, f"Osiris · {slot} upgraded to level {routed[2]}", f"奥西里斯 · {slot} 已升至 {routed[2]} 级")
    else:
        hint(s, "Upgrade incomplete. Check materials and level.", "升级未完成，请检查材料和等级")
    return result


def route(s, name, args):
    import panel10
    if panel10.protected(s, name, args):
        return None
    idx = 1 if name == WEAR else 0
    if len(args) <= idx or args[idx] != EDIT or s.characters.role != OSIRIS:
        return args
    if name == WEAR:
        return osiris_weapon_request(s, args)
    if name == UPGRADE:
        return skill_request(s, args)
    if name.startswith(("Reliquary.", "RolePrime.")):
        return hint(s, "Only active abilities and the Super are editable.", "此实验仅开放主动技能和超能等级")
    if name in ARTIFACTS:
        if name.startswith("Artifact.PutOn"):
            if name.endswith("Quick"):
                if len(args) < 2 or not isinstance(args[1], dict):
                    return
                uids = args[1].values()
            else:
                if len(args) < 3:
                    return
                uids = [args[2]]
            if any(not isinstance(uid, str) or any(r != OSIRIS for r, _ in s.artifacts.wearers(uid)) for uid in uids):
                return hint(s, "Select an unequipped artifact.", "请选择背包中闲置的神器")
        return (OSIRIS, *args[1:])
    return args


def dispatch(s, handler, name, eid, args):
    if name not in (WEAR, "Role.SetStarRole", "Role.SwitchRole") and not name.startswith(PERSONAL):
        return handler(eid, *args)
    if eid != s.avatar_id or not getattr(s, "tan_ready", False) or not args:
        return
    if name in ("Role.SetStarRole", "Role.SwitchRole"):
        if not isinstance(args[0], str) or args[0] not in s.profile_cards:
            return
        if name == "Role.SetStarRole":
            if len(args) < 2:
                return
            if args[0] == EDIT:
                import panel10
                return panel10.star(s, args[1])
        return handler(eid, *args)
    routed = route(s, name, args)
    if routed is None:
        return
    if name == UPGRADE and routed[0] == OSIRIS:
        return perform_upgrade(s, handler, eid, args, routed)
    return handler(eid, *routed)
