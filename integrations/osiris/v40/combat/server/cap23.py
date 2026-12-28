"""Maximum temporary shield, in HP, for the active V23 combatant."""
import math


# The module and suit can supply the same skill. Use its highest equipped
# rank once, as Feats.learn does in the CN server. Acquisition and damage
# bonuses are separate effects and must not enter the cap.
_CAP_SKILLS = (1942, 2409)
_MISSING = (AttributeError, KeyError, IndexError, TypeError, ValueError, OverflowError, OSError)


def _points(value):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return 0.
    return value if math.isfinite(value) and value > 0 else 0.


def light_cap(c):
    """Read current maximum HP, normal shield and equipped artifact ranks.

    Combat.table already caches the local tables. Re-read the four equipped
    slots so changing a suit, upgrading an item or switching roles is immediate.
    """
    full = getattr(c, "full", None)
    if not isinstance(full, dict):
        return 1.
    total = max(1., _points(full.get("hp")) + _points(full.get("shield")))
    s = getattr(c, "session", None)
    if (s is None or getattr(s, "beginner", False)
            or getattr(getattr(s, "bulwark", None), "data", None)):
        return total
    try:
        worn = s.artifacts.worn(s.characters.role)
    except _MISSING:
        return total
    if not worn:
        return total

    import artifacts
    import combat

    ranks = {}
    for name in ("skills", "suits"):
        try:
            active = getattr(artifacts, name)(worn)
            for skill in _CAP_SKILLS:
                rank = active.get(skill, 0)
                if type(rank) is int and 1 <= rank <= 5:
                    ranks[skill] = max(rank, ranks.get(skill, 0))
        except _MISSING:
            continue
    if not ranks:
        return total
    try:
        params = combat.table("SkillLiteParamData")
    except _MISSING:
        return total
    if not isinstance(params, dict):
        return total
    increase = 0.
    for skill, rank in ranks.items():
        row = params.get(f"Artifact_Att_{skill}_ratio_1")
        if isinstance(row, dict):
            increase += _points(row.get("PVEVal" if rank == 1 else f"PVEVal_{rank}"))
    return total * (1. + increase)
