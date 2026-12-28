"""Independent practice server. No client files or save writes in this module."""
from copy import deepcopy
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Actor:
    number: int
    model: str
    slot: int
    prototype: int | None = None
    alias: str = ""

    @property
    def role(self):
        return f"h{self.number}"

    @property
    def weapon(self):
        return f"relic{self.number}"


def registry(actors):
    """Only complete native rows may serve as prototypes. Keep the BS16 slot ABI."""
    by_role, models, slots = {}, set(), set()
    for entry in actors:
        if type(entry.number) is not int or entry.number <= 0 or entry.role in by_role:
            raise ValueError("Duplicate or invalid role, relic or save key")
        if not re.fullmatch("a[1-9][0-9]*", entry.model) or entry.model in models:
            raise ValueError("Duplicate or invalid display model")
        if type(entry.slot) is not int or not 0 < entry.slot < 2**32 or entry.slot in slots:
            raise ValueError("Duplicate or reserved visual slot")
        by_role[entry.role] = entry
        models.add(entry.model)
        slots.add(entry.slot)
    for entry in by_role.values():
        if entry.prototype is not None:
            src = by_role.get(f"h{entry.prototype}")
            if type(entry.prototype) is not int or src is None or src.prototype is not None or not entry.alias:
                raise ValueError("Missing, recursive or derived prototype")
    return MappingProxyType(by_role)


TAN = Actor(104, "a103", 104)
OSIRIS = Actor(113, "a113", 0x4F530071, TAN.number, "OsirisLocal113")
INDEX = registry((TAN, OSIRIS))
PAIR = tuple(INDEX)
SAVE_FILES = MappingProxyType({"play_avatar16": "training_hand23.json"})


def require_profile(server, env=None):
    """Check both destination and temporary file before opening the local database."""
    env = os.environ if env is None else env
    server = Path(server)
    home = server.parent
    save = SAVE_FILES.get(home.name)
    if save and env.get("H113_VARIANT")=="growth":save = "training_hand23_growth.json"
    if (not save or server.name != "server_hand23" or not server.is_absolute()
            or server.resolve() != server or not server.is_dir()
            or env.get("DRGATE_OSIRIS") != "1"):
        raise RuntimeError("Expected an isolated V23 practice profile")
    expected = home / "runtime" / save
    supplied = Path(env.get("DRGATE_DB", ""))
    if supplied != expected or not expected.parent.is_dir():
        raise RuntimeError("Wrong database for this V23 launcher")
    for path in (expected.parent, expected, expected.with_suffix(".json.tmp")):
        if path.resolve() != path:
            raise RuntimeError("Redirected practice storage")
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue  # A fresh manual profile may not have been seeded yet.
        if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or
                (path != expected.parent and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
            raise RuntimeError("Practice storage must not be shared")
    return expected


def slot(role):
    entry = INDEX.get(role) if isinstance(role, str) else None
    return entry.slot if entry else 0


def validate_state(avatar, equips=None):
    """An empty role is allowed. Two roles must never share mutable progression or equipment."""
    seen, owned = set(), set()
    def check(node):
        if isinstance(node, (dict, list)):
            if id(node) in seen:
                raise ValueError("Shared mutable progression object")
            seen.add(id(node))
    for role in PAIR:
        record = avatar.get("roles", {}).get(role)
        if record is not None:
            if record.get("roleId", role) != role:
                raise ValueError("Wrong progression owner")
            relic = record.get("reliquaryData", {})
            for node in (record, record.get("reliquaryData"), relic.get("levelData"), record.get("artifactDict")):
                check(node)
        gear = (equips if equips is not None else avatar.get("equips", {})).get(role)
        if gear is not None:
            check(gear)
            uids = {uid for uid in gear.values() if uid}
            if owned & uids:
                raise ValueError("Duplicate weapon UID in two local loadouts")
            owned.update(uids)


def _source(target):
    if INDEX.get(target.role) != target or target.prototype is None:
        raise ValueError("Unregistered target or attempt to replace a native role")
    return INDEX[f"h{target.prototype}"]


def _expect(row, **expected):
    if not row or any(row.get(key) != value for key, value in expected.items()):
        raise ValueError("CN roster identity changed; refusing to overlay this row")


def _identity(target, role, relic):
    _expect(role, roleId=target.role, charid=target.model, reliquary=target.number)
    _expect(relic, reliquaryID=target.number, weaponID=target.weapon, modelIDList=[target.weapon])


def _model_rows(target):
    """V22 owns only the a113 alias and the private 113 book's idle effect.

    CN already supplies a relic113 mesh and super skeleton. Its separate
    sixth-rank carry emitter still points to e104_carry_6. Retain the mesh
    and animation references for the sword, never mutate that shared rig.
    """
    src = _source(target)
    if src != TAN or target != OSIRIS:
        raise ValueError("Unsupported visual owner")
    return [
        (src.model, target.model, dict(charID=target.model, name=target.alias)),
        (target.weapon, target.weapon, dict(idleEffectIDDict={})),
    ]


def _model_overlay(data, target):
    src = _source(target)
    base, weapon, book = data.get(src.model), data.get(src.weapon), data.get(target.weapon)
    _expect(base, charID=src.model)
    _expect(weapon, charID=src.weapon, idleEffectIDDict={"6": ["e104_carry_6"]})
    _expect(book, charID=target.weapon, name="亡者之书", idleEffectIDDict=weapon["idleEffectIDDict"])
    if target.model in data or any(row.get("charID") == target.model or
            (key != target.weapon and row.get("charID") == target.weapon) for key, row in data.items()):
        raise ValueError("Duplicate model identity or book owner")
    # If a later revision has already supplied independent assets, review
    # those assets rather than silently carrying the V20 assumptions over.
    for field in ("modelFile", "shadowModelFile", "graphFile", "skeletonFile"):
        if not weapon.get(field) or book.get(field) != weapon[field]:
            raise ValueError("Review the CN book's independent " + field)
    return {**data, **{dst: deepcopy({**data[origin], **updates})
                       for origin, dst, updates in _model_rows(target)}}


def overlay(table, data, target, role, relic):
    """Copy on write. Preserve the native row and all independent trial variants."""
    if table not in ("BaseModel", "RoleData", "ReliquaryData"):
        return data
    src = _source(target)
    _identity(target, role, relic)
    if table == "BaseModel":
        return _model_overlay(data, target)
    if table == "RoleData":
        _expect(data.get(src.role), roleId=src.role, charid=src.model, reliquary=src.number)
        old = data.get(target.role)
        _expect(old, roleId=target.role, charid=src.model, reliquary=target.number, isFormal=False, isPublish=False)
        if any(key != target.role and (row.get("roleId") == target.role or row.get("charid") == target.model
               or str(row.get("reliquary")) == str(target.number)) for key, row in data.items()):
            raise ValueError("Role, model or relic is used by another character")
        return {**data, target.role: deepcopy({**old, **role})}
    key = str(target.number)
    _expect(data.get(str(src.number)), reliquaryID=src.number, weaponID=src.weapon)
    _expect(data.get(key), reliquaryID=target.number, weaponID=target.weapon, visible=False)
    if any(k != key and (row.get("weaponID") == target.weapon or str(row.get("reliquaryID")) == key)
           for k, row in data.items()):
        raise ValueError("Duplicate relic or relic weapon")
    return {**data, key: deepcopy({**data[key], **relic})}


def rows_for(target, role, relic, role_fields, relic_fields, local_role, local_relic):
    src = _source(target)
    _identity(target, local_role, local_relic)
    def values(fixed, fields, row):
        return deepcopy({**fixed, **{k: row[k] for k in fields if k in row}})
    rows = {
        "BaseModel": _model_rows(target),
        "RoleData": [(src.role, target.role, values(role, role_fields, local_role))],
        "ReliquaryData": [(src.number, target.number, values(relic, relic_fields, local_relic))],
        "RoleReliquaryCfgData": [(src.number, target.number, dict(id=target.number))],
    }
    validate_rows(rows, target)
    return rows


def validate_rows(rows, target):
    """UI add-ons may change text, never the prototype, destination or owner."""
    src = _source(target)
    def unique(name, key, dest):
        entries = rows.get(name, ())
        if len(entries) != 1 or tuple(entries[0][:2]) != (key, dest):
            raise ValueError("Duplicate or redirected roster entry: " + name)
        return entries[0][2]
    # An exact list includes order, both source/destination pairs and
    # every field. Reject missing, redirected, duplicate or extra rows.
    if rows.get("BaseModel") != _model_rows(target):
        raise ValueError("Unexpected model or relic visual record")
    _identity(target, unique("RoleData", src.role, target.role),
              unique("ReliquaryData", src.number, target.number))
    _expect(unique("RoleReliquaryCfgData", src.number, target.number), id=target.number)
