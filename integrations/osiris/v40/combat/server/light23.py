"""Transient light shield for the isolated arena. No save data or ordinary shield overfill."""
from cap23 import light_cap


def amount(c):
    return getattr(c, '_light23', 0.)


def sync(c):
    s = c.session
    value = amount(c)
    previous = getattr(c, '_sent_light23', 0.)
    if not getattr(s, 'avatar_id', None) or s.avatar_id not in getattr(s, 'guids', {}):
        c._sent_light23 = 0.
        return
    if value == previous:
        return
    if value > previous:
        s.set_attr(s.avatar_id, ['finalValue', 'temporaryShield'], value)
    s.set_props(s.avatar_id, {'temporaryShield': value})
    c._sent_light23 = value


def _write(c, value, owner):
    c._light23 = float(value) if value > 1.e-7 else 0.
    c._light_owner23 = owner if c._light23 else None
    sync(c)


def clear(c, owner):
    if c is not None and getattr(c, '_light_owner23', None) is owner:
        _write(c, 0., None)


def clamp(c):
    if amount(c):
        _write(c, min(amount(c), light_cap(c)), c._light_owner23)


def grant(c, owner, value):
    # VQ is the only light source in this test build. Keep lifetime on its
    # originating effect, not a second timer that would run during the super.
    if value <= 0. or c.dead:
        return 0.
    prior = amount(c)
    if prior and c._light_owner23 is not owner:
        raise ValueError('different owner for existing light shield')
    _write(c, min(light_cap(c), prior + value), owner)
    return max(0., amount(c) - prior)


def absorb(c, now, damage, rate):
    if not amount(c):
        return damage
    owner = c._light_owner23
    if not owner.light_active23(now):
        clear(c, owner)
        return damage
    loss = min(amount(c), max(0., damage * rate))
    _write(c, amount(c) - loss, owner)
    return max(0., damage - loss / rate)
