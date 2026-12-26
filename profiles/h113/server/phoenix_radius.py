"""QQ contact state and an optional outer shell for the stationary practice targets.

The client reports a two-metre radius. Only a measured, inward pass can
add one projected sample in (2, 3] m. No projectile or victim is spawned.
"""
import asyncio
import math
import time
from typing import NamedTuple


FIRE, PROJECTILE, SUMMON = 1842, 982, 21
INTERVAL, FLIGHT, LIFETIME, KILL_BONUS, LIMIT = .2, 5., 5., 1., 10.
NATIVE_RADIUS, PRACTICE_RADIUS, SPEED = 2., 3., 25.
CAPTAIN = 'Common_Fallen_Captain_Rifle_Head'
# Local balance estimates for Q ranks 1 through 18, before skill multipliers.
BASE_DAMAGE = (65, 70, 77, 83, 90, 98, 106, 115, 125, 135, 147, 159, 173, 188, 203, 221, 241, 260)


class Source(NamedTuple):
    owner: bytes
    role: str
    root: int
    fromSummonedID: int
    skill: int = FIRE
    tags: tuple = (SUMMON,)


def damage_for(session, source, target):
    roles = getattr(getattr(session, 'relics', None), 'levels', {})
    levels = roles.get('h113') or {}
    level = levels.get(21, levels.get('21', 1))
    if type(level) is not int or not 1 <= level <= len(BASE_DAMAGE):
        level = 1
    # Optional host extension. A return value of .25 means +25% for this
    # summon hit. The standalone profile does not assume any equipped gear.
    bonus = getattr(session, 'osiris_summon_bonus', None)
    extra = bonus(source, target) if callable(bonus) else 0.
    if type(extra) not in (int, float) or not math.isfinite(extra) or extra < 0:
        extra = 0.
    return BASE_DAMAGE[level-1] * (1. + extra)


def vector(v):
    return (isinstance(v, (tuple, list)) and len(v) == 3 and
            all(type(x) in (int, float) and math.isfinite(x) for x in v))


def stationary(session, target):
    if not getattr(session.enemies, 'practice113', False):
        return False
    enemy = session.enemies.find(target)
    return (getattr(enemy, 'prefab_id', None) == CAPTAIN and not enemy.way and not enemy.speed)


def in_outer_shell(info, base):
    if not isinstance(info, dict) or not vector(base):
        return False
    pos, velocity, contact = info.get(7), info.get(42), info.get(8)
    if not all(map(vector, (pos, velocity, contact))):
        return False
    norm = math.hypot(*velocity)
    if not .95 <= norm <= 1.05 or math.dist(pos, contact) > NATIVE_RADIUS + .15:
        return False
    if sum((c-p)*v for c, p, v in zip(contact, pos, velocity)) <= 0:
        return False
    # Use the local model's upright capsule. Missing data leaves only
    # confirmed hits enabled, including on installations without these rows.
    import combat
    try:
        prefab = combat.table('BasePrefab/MonsterPrefab')[CAPTAIN]['Property']
        model = combat.table('BaseModel')[str(prefab['charid'])]
        height = model['height'] * prefab['scale']
        radius = model['bodyRadius'] * prefab['scale']
        if not 0 < 2 * radius <= height or not math.isfinite(height):
            return False
    except (KeyError, TypeError, FileNotFoundError):
        return False

    def surface(point):
        x, y, z = (a-b for a, b in zip(point, base))
        return math.hypot(x, max(0., radius-y, y-height+radius), z) - radius

    if surface(pos) > PRACTICE_RADIUS or surface(contact) > 1.:
        return False
    future = [p + v*SPEED*INTERVAL/norm for p, v in zip(pos, velocity)]
    return NATIVE_RADIUS < surface(future) <= PRACTICE_RADIUS


class Phoenix:
    """A cast owns one projectile. Its per-victim gates start on damage."""
    def __init__(self, root, now):
        self.root, self.source = root, None
        self.expiry, self.limit = now + FLIGHT, None
        self.ready = {}
        self.sample, self.sequence = None, 0

    def bind(self, owner, cid):
        if self.source is None:
            self.source = Source(owner, 'h113', self.root, cid)

    def matches(self, cid):
        return self.source is not None and self.source.fromSummonedID == cid

    def observe(self, sample):
        self.sample = sample
        self.sequence += 1  # Even an incomplete report supersedes the previous projection.

    def contact(self, actor, target, hit, now, *, projected=False):
        session = actor.s
        if (self.source is None or actor._phoenix.get(self.root) is not self
                or session.avatar_id != self.source.owner or not actor.active()
                or now >= self.expiry or now + 1e-7 < self.ready.get(target, 0.)
                or not actor._valid(target)):
            return
        amount = damage_for(session, self.source, target)
        if not actor.damage(target, hit, amount, FIRE):
            return
        if self.limit is None:
            self.expiry, self.limit = now + LIFETIME, now + LIMIT
        self.ready[target] = now + INTERVAL
        session.log(f'h113 summon tag={SUMMON} root={self.root} cid={self.source.fromSummonedID} '
                    f'projected={projected}')
        if session.monsters.get(target, 0) <= 0:
            self.expiry = min(self.limit, self.expiry + KILL_BONUS)
            return
        if projected or not stationary(session, target) or self.ready[target] >= self.expiry:
            return
        base = tuple(session.places[target])
        if in_outer_shell(self.sample, base):
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                return  # Synchronous hosts still process all native contacts.
            loop.call_later(INTERVAL, self.project, actor, target, base, self.sequence, self.ready[target])

    def project(self, actor, target, base, sequence, due):
        now = time.monotonic()
        if (self.sequence != sequence or actor._phoenix.get(self.root) is not self
                or now > due + .04 or now >= self.expiry or not actor.active()
                or not stationary(actor.s, target) or tuple(actor.s.places.get(target, ())) != base):
            return
        if now < due:
            asyncio.get_running_loop().call_later(due-now, self.project, actor, target, base, sequence, due)
            return
        self.contact(actor, target, {}, now, projected=True)
