"""V12 star, shared native row and activation guards for the practice profile."""
from copy import deepcopy
import time

import growth

A, B = growth.PAIR
OUT = growth.OUT


def marker(s):
    # The PC overlay treats h1130 as the inactive owner. The files are one-way.
    growth.publish_levels(s)
    growth.publish_file("portrait.owner", b"h113" if s.characters.role == B else b"h1130")


def visible(s, role):
    owner = B if role == B else A
    row = deepcopy(s.tan_initial[owner])
    data = s.avatar.get("roles", {}).get(owner, {})
    row.update(roleId=A, isNew=True, equips=dict(s.characters.equips[owner]),
               artifactDict={int(k): v for k, v in s.artifacts.places(owner).items() if v},
               primeLevel=data.get("primeLevel", 0), maxScore=data.get("maxScore", 0))
    row["reliquaryData"].update(levelData=dict(s.relics.levels[owner]), reliquaryID=int(owner[1:]))
    return row


def login(s, props):
    growth.check_profile()
    cards = props["Role_roleData"]
    if any(r not in cards or r not in s.characters.equips or r not in s.relics.levels for r in (A, B)):
        raise ValueError("V12 needs both h104 and h113 in the CN role and relic tables")
    s.tan_initial = {r: deepcopy(cards[r]) for r in (A, B)}
    del cards[B]
    cards.pop("t104", None)
    props.pop("Role_tempRole", None)
    s.profile_cards = frozenset(cards)
    props["Role_starRoleList"] = visible_stars(s)
    props["Role_roleID"] = A if s.characters.role == B else s.characters.role
    s.tan_last_switch = -float("inf")
    s.profile_guard = 0.
    s.tan_ready = True
    cards[A] = visible(s, s.characters.role)
    marker(s)


def visible_stars(s):
    return [r for r in s.avatar.get("stars", []) if r in s.profile_cards]


def publish(s, target):
    row = visible(s, target)
    prefix = ["Role_roleData", A]
    for field in ("equips", "artifactDict", "maxScore", "isNew"):
        s.set_attr(s.avatar_id, [*prefix, field], row[field])
    for field in ("levelData", "reliquaryID"):
        s.set_attr(s.avatar_id, [*prefix, "reliquaryData", field], row["reliquaryData"][field])
    s.set_attr(s.avatar_id, [*prefix, "primeLevel"], row["primeLevel"])


def select(s, role, click=False):
    old = s.characters.role
    if not s.settled or role == old or role not in s.characters.equips:
        return
    if (role == B or (old == B and role == A)) and not click:
        # Native deployment of h104 while h113 is active is an acknowledgement.
        return
    s.tan_last_switch = time.monotonic()
    if B in (old, role):
        publish(s, role)
    s.characters.take(role)
    if B in (old, role):
        previous = B if old == B else A
        current = B if role == B else A
        for slot, uid in s.characters.equips[current].items():
            before = s.characters.equips[previous].get(slot)
            if before and before != uid:
                s.entity_call("Role.SwitchRoleEquip", A, slot, before, uid, eid=s.avatar_id)
        s.profile_guard = time.monotonic() + 2.
    marker(s)


def star(s, on):
    # The star belongs to the selected card, even with a third hero deployed.
    if not getattr(s, "tan_ready", False) or not s.settled:
        return
    if time.monotonic() - s.tan_last_switch < .65:
        return
    select(s, A if s.characters.role == B else B, True)


def protected(s, name, args):
    """Block writes to the hidden owner, including indirect gear swaps."""
    gear = name.startswith(("Artifact.", "WeaponEnhance.", "WeaponModule.")) or name == "Backpack.PutOn"
    if not gear and not name.startswith(("Reliquary.", "RolePrime.", "Role.SetStarRole", "Dress.SetHelmetShowFlag")):
        return False
    idx = 1 if name == "Backpack.PutOn" else 0
    if idx >= len(args):
        return True
    target = args[idx]
    active = s.characters.role
    if target in (A, B) or gear:
        if not getattr(s, "tan_ready", False) or not s.settled or time.monotonic() < s.profile_guard:
            growth.hint(s, "Character switching. Try again in two seconds.", "角色切换中，请稍后重试")
            return True
        if target == B:
            growth.hint(s, "Select the shared card again.", "请重新选择角色")
            return True
        if target == A and active == B and name in ("Role.SetStarRole", "Dress.SetHelmetShowFlag"):
            growth.hint(s, "Available on Tan-2 only.", "该操作只适用于谭 2 号")
            return True
        if gear:
            hidden = A if active == B else B
            reserved = set(s.characters.equips[hidden].values()) | set(s.artifacts.places(hidden).values())
            reserved.discard(None)
            reserved.discard("")

            def locked(x):
                if isinstance(x, dict):
                    return any(locked(k) or locked(v) for k, v in x.items())
                if isinstance(x, (list, tuple)):
                    return any(map(locked, x))
                return isinstance(x, str) and x in reserved

            if locked(args):
                growth.hint(s, "This equipment belongs to the other character.", "该装备由另一位角色持有")
                return True
    return False
