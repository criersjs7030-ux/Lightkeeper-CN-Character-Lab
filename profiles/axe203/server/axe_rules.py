"""Solo PvE prototype for the archived CN ReliquaryUIData.203 descriptions.

The strings name the effects. They leave every number as a placeholder.
All Tuning defaults, timing, targeting and stacking decisions are hypotheses.
The host supplies monotonic timestamps, world-space XYZ positions and only
live, damageable enemies. Apply a Hit through the normal HP path first, then
call confirm on that same Hit only if HP fell. The host owns actual shields,
movement, team membership, rendering and translation to native controls.
"""
from dataclasses import dataclass, field
from math import cos, dist, isfinite, radians, sin


@dataclass(frozen=True)
class Tuning:
    q_cd: float = 12.
    q_range: float = 18.
    q_speed: float = 24.
    q_half_width: float = 2.
    q_height: float = 2.75
    q_damage: float = 450.
    burn_period: float = 1.
    burn_time: float = 4.
    burn_damage: float = 80.
    trail_speed: float = .20
    trail_damage: float = .15
    v_cd: float = 12.
    v_range: float = 9.
    v_angle: float = 55.  # half-angle, degrees
    v_radius: float = 4.
    v_damage: float = 600.
    v_execute: float = .25
    v_self_blast: bool = True  # include the struck enemy in the explosion
    f_cd: float = 65.
    f_radius: float = 6.
    f_energy: float = 100.
    f_drain: float = 10.
    f_boost_drain: float = 20.
    f_period: float = .5
    f_damage: float = 260.
    f_reduction: float = .40
    f_boost_speed: float = 9.
    f_lift_speed: float = 5.
    shield: float = 30.
    shield_cap: float = 250.
    shield_time: float = 6.
    shield_radius: float = 10.
    f_refund: float = 8.
    q_refund: float = .25
    v_refund: float = .25

    def __post_init__(self):
        for key, value in vars(self).items():
            if not isfinite(value) or value < 0:
                raise ValueError(key)
        if min(self.q_speed, self.burn_period, self.f_period, self.f_energy, self.f_drain) <= 0:
            raise ValueError("Speed, periods, and energy budget must be positive")
        if self.f_boost_drain < self.f_drain or self.v_angle > 180:
            raise ValueError("Invalid boost or cone")
        if max(self.f_reduction, self.v_execute, self.q_refund, self.v_refund) > 1:
            raise ValueError("Use fractions for percentage values")


@dataclass
class Hit:
    target: object
    source: str
    kind: str
    damage: float
    _confirmed: bool = field(default=False, init=False, repr=False, compare=False)


def _point(pos):
    return (isinstance(pos, (list, tuple)) and len(pos) == 3 and
            all(isinstance(x, (float, int)) and isfinite(x) for x in pos))


@dataclass
class _Trail:
    origin: tuple
    heading: tuple
    start: float
    checked: float
    touched: set = field(default_factory=set)
    pulse: int = 1

    def along(self, pos, t):
        # Horizontal strip crosses low steps. Reject targets on distant floors.
        if not _point(pos):
            return None
        x, y, z = (p - o for p, o in zip(pos, self.origin))
        dx, dz = self.heading
        d = x * dx + z * dz
        if (0 <= d <= t.q_range and abs(y) <= t.q_height and
                abs(x * dz - z * dx) <= t.q_half_width):
            return d
        return None

    def contains(self, pos, now, t):
        d = self.along(pos, t)
        return (d is not None and self.start <= now <= self.start + t.burn_time
                and d <= (now - self.start) * t.q_speed)

    def sweep(self, now, places, t):
        # Sweep the interval since the prior tick. A late entrant behind the
        # wave can burn without receiving a retroactive direct hit.
        hits = []
        for who, pos in places.items():
            if who in self.touched:
                continue
            d = self.along(pos, t)
            if d is None:
                continue
            contact = self.start + d / t.q_speed
            if self.checked < contact <= now:
                self.touched.add(who)
                hits.append(Hit(who, 'Q', 'wave', t.q_damage))
        self.checked = now
        # One pulse clock per cast, even when a server tick spans several
        # periods. A pulse only reaches already traversed terrain.
        while (at := self.start + self.pulse * t.burn_period) <= min(now, self.start + t.burn_time):
            self.pulse += 1
            hits.extend(Hit(who, 'Q', 'burn', t.burn_damage) for who, pos in places.items()
                        if self.contains(pos, at, t))
        return hits


class AxeRules:
    def __init__(self, tuning=None):
        self.t = tuning or Tuning()
        self.reset()

    def reset(self):
        self.ready = dict(Q=0., V=0., F=0.)
        self.trails = []
        self.end_f()

    @property
    def active(self):
        return self.energy > 0.

    def remaining(self, source, now):
        return max(0., self.ready[source] - now)

    def _start(self, source, now, cd):
        if self.active or self.remaining(source, now) > 0:
            return False
        self.ready[source] = now + cd
        return True

    def cast_q(self, now, pos, yaw, windup=0.):
        if not _point(pos) or not isfinite(yaw) or not isfinite(windup) or windup < 0.:
            return False
        if not self._start('Q', now, self.t.q_cd):
            return False
        self.trails.append(_Trail(tuple(pos), (sin(yaw), cos(yaw)), now+windup, float('-inf')))
        return True

    def trail_factor(self, pos, now):
        """Allied movement and outgoing damage multipliers. Overlap does not stack."""
        if any(line.contains(pos, now, self.t) for line in self.trails):
            return 1. + self.t.trail_speed, 1. + self.t.trail_damage
        return 1., 1.

    def cast_v(self, now, pos, yaw, places, target=None):
        """A reported primary takes priority. Without one, use the nearest in front.

        A deliberate miss spends the charge and creates no explosion. The
        returned list starts with the slash, followed by one nearby blast.
        """
        t = self.t
        if not _point(pos) or not isfinite(yaw) or not self._start('V', now, t.v_cd):
            return []
        nearest = t.v_range
        primary = None
        for who, p in places.items():
            if (target is not None and target != who) or not _point(p):
                continue
            d = dist(pos, p)
            x, z = p[0]-pos[0], p[2]-pos[2]
            if d > nearest:
                continue
            # When a native jump reports contact, the player's facing may
            # have changed since the press. Only the range still constrains it.
            if target is None and x*sin(yaw)+z*cos(yaw) < (x*x + z*z)**.5*cos(radians(t.v_angle)):
                continue
            nearest, primary = d, who
        if primary is None:
            return []
        result = [Hit(primary, 'V', 'slash', t.v_damage)]
        center = places[primary]
        result.extend(Hit(who, 'V', 'blast', t.v_damage) for who, p in places.items()
                      if (who != primary or t.v_self_blast) and _point(p) and dist(p, center) <= t.v_radius)
        return result

    def cast_f(self, now):
        if not self._start('F', now, self.t.f_cd):
            return False
        self.energy = self.t.f_energy
        self._last = now
        self._pulse = now + self.t.f_period
        return True

    def end_f(self):
        self.energy = 0.
        self._last = self._pulse = None

    def tick(self, now, pos, places, boost=False):
        """Advance on one monotonic clock. Boost describes the interval just elapsed."""
        t = self.t
        hits = []
        for line in self.trails:
            if now >= line.checked:
                hits.extend(line.sweep(now, places, t))
        duration = max(t.burn_time, t.q_range / t.q_speed)
        self.trails = [line for line in self.trails if line.start + duration >= now]
        if self.active and now > self._last:
            drain = t.f_boost_drain if boost else t.f_drain
            until = self._last + self.energy/drain
            while self._pulse <= min(now, until) + 1e-8:
                self._pulse += t.f_period
                if _point(pos):
                    hits.extend(Hit(who, 'F', 'vortex', t.f_damage) for who, p in places.items()
                                if _point(p) and dist(pos, p) <= t.f_radius)
            if now >= until - 1e-8:
                self.end_f()
            else:
                self.energy -= (now-self._last)*drain
                self._last = now
        return hits

    def amount(self, hit, hp, max_hp, normal=False):
        """Base amount before scaling. Execute only on the primary, before the slash."""
        if (normal and hit.kind == 'slash' and max_hp and max_hp > 0 and
                0 < hp < self.t.v_execute * max_hp):
            return max(hp, hit.damage)
        return hit.damage

    def confirm(self, hit, now, killed=False):
        """Shield points to grant per recipient. Supply one actual HP loss per hit."""
        if hit._confirmed:
            return 0.
        hit._confirmed = True
        if killed:
            self.on_kill(now, hit.source)
        return self.t.shield

    def on_kill(self, now, source=None):
        """Call directly for non-ability kills. Source-specific refunds are independent."""
        if self.active:
            self.energy = min(self.t.f_energy, self.energy + self.t.f_refund)
        if source in ('Q', 'V'):
            refund = (self.t.q_cd*self.t.q_refund if source == 'Q'
                      else self.t.v_cd*self.t.v_refund)
            self.ready[source] = max(now, self.ready[source] - refund)

    def projectile_factor(self, origin, dest, center):
        """Check the full enemy bullet segment against the moving vortex sphere."""
        if not self.active or not all(map(_point, (origin, dest, center))):
            return 1.
        delta = tuple(x-y for x,y in zip(dest, origin))
        length2 = sum(x*x for x in delta)
        if not length2:
            return 1.
        u = sum((c-o)*v for c,o,v in zip(center, origin, delta))/length2
        closest = tuple(o + max(0., min(1., u))*v for o,v in zip(origin, delta))
        return 1. - self.t.f_reduction if dist(closest, center) <= self.t.f_radius else 1.
