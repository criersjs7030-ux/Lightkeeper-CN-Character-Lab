"""Eye of Horus gun rules. Called only for gun shots or eligible contacts.

Classifying a hit never consumes a charge. The existing weapon_hit path gates
paid damage, mark ownership, per-round effects, overload and linear chases.
"""


def _enabled(actor, now):
    eye = getattr(actor, 'eye27', None)
    return bool(eye and actor.active() and eye.active(now))


class EyeContact35(dict):
    """Server-only copy for a body hit. Keep network keys and original hit intact."""


def classify(actor, target, hit, now):
    """Return (contact, marked, force_precision) before Combat.strength."""
    if _enabled(actor, now) and actor._valid(target):
        tagged = hit
        if hit.get(26) != 'Buff2711':
            tagged = EyeContact35(hit)
            tagged[26] = 'Buff2711'
        if actor.weak_contact(target, tagged):
            # Pass this copy to both shoot() and weapon_hit(). break20()
            # rechecks its owner and expiry before spending one charge.
            return tagged, True, True
        landed = getattr(actor.s, 'landed', True)
        return hit, False, landed is False or (type(landed) is int and landed == 0)
    marked = bool(actor.weak_contact(target, hit))
    return hit, marked, marked


def refill(actor, now):
    """After one round is spent, transfer reserve to the held gun only.

    Returns the count moved. The caller's one normal show_ammo(slot) sends
    the final count with the original shot sequence, not a reload event.
    """
    if not _enabled(actor, now):
        return 0
    s = actor.s
    if s.slot not in ('kinetic', 'energy'):
        return 0
    ammo = s.ammo.get(s.slot)
    if not ammo or len(ammo) != 4:
        return 0
    _, weapon, loaded, reserve = ammo
    if loaded < 0 or reserve <= 0:
        return 0
    import combat
    if hasattr(combat, 'magazine'):
        capacity = combat.magazine(weapon)[0]
    else:
        # The isolated lab supplies only table(), not the combat module.
        perk = combat.table('WeaponData').get(weapon, {}).get('fixPerkPropID')
        data = combat.table('FixPerkData').get(str(perk), {}).get('Weapon', {})
        capacity = int(data.get('capacity', 0))
    moved = min(reserve, max(0, capacity - loaded))
    if moved:
        ammo[2], ammo[3] = loaded + moved, reserve - moved
    return moved
