"""Local Eye of Horus V field. The owner handles the native 1845 flight.
Open once per Eye activation, launch once, then land only on a confirmed
contact. Closing Eye disarms V but does not cancel a projectile or field.
"""
from collections import deque
import math


def _point27(p):
    if (isinstance(p, (list, tuple)) and len(p) == 3
            and all(type(v) in (float, int) and math.isfinite(v) for v in p)):
        return tuple(p)


class Ring27:
    SKILL = 1851                # V rank, V artifact scaling
    RADIUS, HEIGHT = 4., 2.     # ground disk; allow shallow steps, not other floors
    PULSES = 5                  # at 0, 1, 2, 3, 4. Duration [impact, impact+5).

    def __init__(self, actor):
        self.actor = actor
        self._tokens, self._roots = deque(maxlen=32), deque(maxlen=32)
        self.reset()

    def reset(self):
        self.scene = None
        self._armed = self._flight = self._field = None

    def _live(self):
        a = self.actor
        if (not a.active() or self.scene != a.scene22()
                or getattr(a, 'ring27', self) is not self):
            self.reset()
            return False
        return True

    def open(self, token, now):
        a = self.actor
        if not self._live():
            if not a.active() or getattr(a, 'ring27', self) is not self:
                return False
            self.scene = a.scene22()
        if token is None or token in self._tokens or not math.isfinite(now):
            return False
        self._tokens.append(token)
        self._armed = now
        return True

    def close(self):
        self._armed = None

    def launch(self, root, now):
        from osiris_effects import _Targets21, FLARE_WAIT23
        if (not self._live() or self._armed is None or not math.isfinite(now)
                or now < self._armed or root is None or root in self._roots):
            return False
        origin = _point27(self.actor.s.position)
        if origin is None:
            return False
        self.close()
        self._roots.append(root)
        self._flight = (root, now, now + FLARE_WAIT23, origin, _Targets21(self.actor.s), False)
        return True

    def cancel31(self, root, now, rearm):
        if self._flight and self._flight[0]==root and not self._flight[-1]:
            self._flight=None
            if rearm and self._live():self._armed=now

    def confirm(self, root, now):
        """The first 1018 report starts flight time. A cast in its last
        animation frame can still launch after Eye itself has closed.
        """
        from osiris_effects import FLARE_WAIT23
        if not self._live() or self._flight is None:
            return False
        source, start, end, origin, targets, launched = self._flight
        if launched or source != root or not start <= now < end:
            return False
        origin = _point27(self.actor.s.position) or origin
        self._flight = (source, now, now + FLARE_WAIT23, origin, targets, True)
        return True

    def land(self, root, now, target=None, pos=None):
        from osiris_effects import FLARE_RANGE23
        if not self._live() or not self._flight:
            return False
        source, start, end, origin, targets, _ = self._flight
        if source != root or not start <= now < end:
            return False
        a = self.actor
        if target is not None:
            if not a._valid(target) or not targets.same(a.s, target):
                return False
            pos = a.s.places.get(target)
        center = _point27(pos)
        if center is None or math.dist(origin, center) > FLARE_RANGE23:
            return False
        self._flight = None
        # No reference to mutable enemy coordinates. The area stays where it fell.
        self._field = dict(center=center, start=now, targets=targets, due=0,
                           previous=set(), power=a.pve(self.SKILL).burn)
        a.s.log(f'h113 ring27 land root={root} center={center} base={self._field["power"]}')
        self.tick(now)
        return True

    def _inside(self, f, target):
        a = self.actor
        p = _point27(a.s.places.get(target))
        if p is None:
            return False
        x, y, z = f['center']
        return (abs(p[1]-y) <= self.HEIGHT and math.hypot(p[0]-x, p[2]-z) <= self.RADIUS
                and a._valid(target) and f['targets'].same(a.s, target))

    def contains(self, target, now):
        f = self._field
        return (f is not None and self._live() and f['start'] <= now < f['start'] + self.PULSES
                and self._inside(f, target))

    def move_factor(self, target, now):
        return .70 if self.contains(target, now) else 1.

    def weapon_factor(self, target, now):
        """For the owner's direct weapon damage only. Never call on a follow-up."""
        if not self.contains(target, now):
            return 1.
        import talents38 as t38
        return t38.RING_WEAPON if t38.SPLIT and self.actor.talent20(5) else 1.10

    def tick(self, now):
        if self.scene is None or not math.isfinite(now) or not self._live():
            return
        if self._flight and now >= self._flight[2]:
            self._flight = None
        f = self._field
        if f is None or now + 1e-9 < f['start'] + f['due']:
            return
        elapsed = now - f['start']
        if now >= f['start'] + self.PULSES:
            self._field = None
            return
        # Catch up after a slow frame. Newly observed entrants get the most
        # recent pulse only. Never credit a late callback after expiry.
        latest = min(self.PULSES-1, math.floor(elapsed + 1e-9))
        due = f['due']
        f['due'] = latest + 1  # commit first, even if damage causes nested callbacks
        a = self.actor
        current = tuple(k for k in tuple(a.s.monsters) if self._inside(f, k))
        previous, f['previous'] = f['previous'], set(current)
        x, y, z = f['center']
        floor = (x, y-.81, z)  # actor.fx adds .85 to Y
        remaining = self.PULSES - elapsed
        a.fx('e113a1_circle_preview', floor, min(1., remaining), key='h113_ring27')
        a.fx('e113a1_boom2', floor, min(.45, remaining), .65, key='h113_pulse27')
        for pulse in range(due, latest+1):
            for mob in current:
                if pulse < latest and mob not in previous:
                    continue
                if self._field is not f or not self._live():
                    return
                if self._inside(f, mob):
                    a.damage(mob, {}, f['power'], self.SKILL)
