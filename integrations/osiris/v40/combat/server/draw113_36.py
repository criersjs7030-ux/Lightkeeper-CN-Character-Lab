"""CN optional-pool rows for the isolated roster.

Adapted from Project-Lightkeeper 0d08a278, server/osiris.py add and for_client.
Only the role item is new. The existing talent and ascension items stay owned
by identity20, including on old practice saves.
"""
from copy import deepcopy

from identity20 import CRYSTAL, FACE, FRAGMENT

ROLE, SELF, SOURCE = "h113", 4300113, 4300006
TABLES = ("RoleData", "ItemData", "GachaPoolData")


def _item():
    return dict(itemID=SELF, itemType=430, clsParam={"roleID": ROLE}, name="奥西里斯",
                desc="术士奥西里斯，遗物为亡者之书。", icon=FACE, accessData2=[], bitSetIndex=6430)


def overlay(name, data):
    """Apply after the ordinary CN roster and progression overlays, without mutating the originals."""
    if name == "ItemData":
        source, item = data[str(SOURCE)], _item()
        if (source.get("itemType") != 430 or source.get("clsParam", {}).get("roleID") != "h104"
                or str(SELF) in data or SELF in data
                or any(row.get("bitSetIndex") == item["bitSetIndex"] or
                       (row.get("itemType") == 430 and row.get("clsParam", {}).get("roleID") == ROLE)
                       for row in data.values())):
            raise ValueError("CN role item changed or reserved h113 ID in use")
        return {**data, str(SELF): deepcopy({**source, **item})}
    if name == "RoleData":
        role = data[ROLE]
        if (role.get("roleId") != ROLE or role.get("constellationItem") != CRYSTAL
                or role.get("roleItem") not in (None, SELF)):
            raise ValueError("Inconsistent h113 draw identity")
        return {**data, ROLE: {**role, "roleItem": SELF}}
    if name == "GachaPoolData":
        result = data.copy()
        for pool, info in data.items():
            roles = info.get("optionalRoleList")
            if info.get("isOptional") and roles and ROLE not in roles:
                result[pool] = {**info, "optionalRoleList": [*roles, ROLE]}
        return result
    return data


def apply(rows, table):
    """Use the same role item and optional list on the two sides of this practice session."""
    role, = [row for _, dst, row in rows["RoleData"] if dst == ROLE]
    items = {dst for _, dst, _ in rows["ItemData"]}
    if (role.get("constellationItem") != CRYSTAL or not {CRYSTAL, FRAGMENT} <= items
            or SELF in items or role.get("roleItem") not in (None, SELF)):
        raise ValueError("Missing or conflicting h113 draw rows")
    changes = [(int(key), int(key), {"optionalRoleList": list(info["optionalRoleList"])})
               for key, info in table("GachaPoolData").items()
               if info.get("isOptional") and ROLE in info.get("optionalRoleList", ())]
    if changes:
        if "GachaPoolData" in rows:
            raise ValueError("Conflicting CN draw pool rows")
        rows["GachaPoolData"] = changes
    role["roleItem"] = SELF
    rows["ItemData"].append((SOURCE, SELF, _item()))
    return rows
