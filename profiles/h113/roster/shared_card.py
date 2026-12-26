"""One native CN card, two independent practice loadouts. Offline server only."""
from copy import deepcopy
import os
from pathlib import Path
import time

TAN, OSIRIS = "h104", "h113"
PAIR = (TAN, OSIRIS)
DEBOUNCE = .65


def card_id(role):
    return TAN if role == OSIRIS else role


def stars(session):
    return [r for r in session.avatar.get("stars", ()) if r in session.card_ids]


def owner_marker(session):
    """Atomic, one-way hint for a local renderer. Never used as gameplay input."""
    here = os.environ.get("DRGATE_OSIRIS_OWNER")
    if not here:
        return
    target = Path(here)
    tmp = target.with_suffix(".pending")
    try:
        tmp.write_text(session.characters.role, encoding="ascii")
        tmp.replace(target)
    except OSError as exc:
        session.log(f"Shared card display unavailable {exc}")


def snapshot(session, role):
    owner = OSIRIS if role == OSIRIS else TAN
    data = deepcopy(session.card_templates[owner])
    data.update(roleId=TAN, equips=dict(session.characters.equips[owner]),
                artifactDict={int(k): v for k, v in session.artifacts.places(owner).items() if v},
                isNew=True)
    data["reliquaryData"].update(levelData=dict(session.relics.levels[owner]),
                                reliquaryID=int(owner[1:]))
    return data


def login(session, props):
    # Called after Characters.ready, Relics.props and Artifacts.login have
    # established ownership. Only the outgoing card map loses its h113 row.
    cards = props["Role_roleData"]
    if not all(role in cards and role in session.characters.equips for role in PAIR):
        raise ValueError("Shared card requires both h104 and h113 in the local CN role table")
    session.card_templates = {role: deepcopy(cards[role]) for role in PAIR}
    del cards[OSIRIS]
    session.card_ids = frozenset(cards)
    props["Role_starRoleList"] = stars(session)
    props["Role_roleID"] = card_id(session.characters.role)
    cards[TAN] = snapshot(session, session.characters.role)
    session.card_changed = -float("inf")
    owner_marker(session)


def publish(session, target):
    row = snapshot(session, target)
    base = ["Role_roleData", TAN]
    for field in ("equips", "artifactDict", "maxScore", "isNew"):
        session.set_attr(session.avatar_id, [*base, field], row[field])
    for field in ("levelData", "reliquaryID"):
        session.set_attr(session.avatar_id, [*base, "reliquaryData", field], row["reliquaryData"][field])
    session.set_attr(session.avatar_id, [*base, "primeLevel"], row["primeLevel"])


def select(session, target, *, star=False):
    previous = session.characters.role
    if not session.settled or previous == target or target not in session.characters.equips:
        return
    if not star and (target == OSIRIS or (target == TAN and previous == OSIRIS)):
        # A native selection of the visible h104 card is an acknowledgement
        # while Osiris is deployed. Only a star click can change its owner.
        return
    if star and time.monotonic() - session.card_changed < DEBOUNCE:
        return
    changed = OSIRIS in (previous, target)
    if changed:
        publish(session, target)
    session.characters.take(target)
    if changed:
        old = OSIRIS if previous == OSIRIS else TAN
        new = OSIRIS if target == OSIRIS else TAN
        for slot, uid in session.characters.equips[new].items():
            before = session.characters.equips[old].get(slot)
            if before and before != uid:
                session.entity_call("Role.SwitchRoleEquip", TAN, slot, before, uid, eid=session.avatar_id)
    session.card_changed = time.monotonic()
    owner_marker(session)
    session.log(f"Shared card {previous} -> {target}")


def handle(session, name, eid, args):
    """Return True only if this optional practice profile handled the request."""
    if not hasattr(session, "card_ids"):
        return False
    if name == "Role.SwitchRole":
        if eid == session.avatar_id and args and args[0] in session.card_ids:
            select(session, args[0])
        return True
    if name == "Role.SetStarRole":
        if eid != session.avatar_id or len(args) < 2 or args[0] not in session.card_ids:
            return True
        if args[0] == TAN:
            target = TAN if session.characters.role == OSIRIS else OSIRIS
            select(session, target, star=True)
            return True
        return False
    # This profile only previews gear. A weapon equipped by a different
    # character can still be assigned to the hidden owner by a swap.
    gear = name.startswith(("Artifact.", "WeaponEnhance.", "WeaponModule.")) or name == "Backpack.PutOn"
    personal = name.startswith(("Reliquary.", "RolePrime.", "Dress.SetHelmetShowFlag"))
    if gear or (personal and args and args[0] in PAIR):
        language = os.environ.get("DRGATE_OSIRIS_TIPS", "en")
        if language != "off":
            text = "共享卡预览中，未更改装备或消耗材料" if language == "zh" else "Roster preview only. No gear or materials changed."
            session.entity_call("ShowTips", text, eid=session.avatar_id)
        return True
    return False
