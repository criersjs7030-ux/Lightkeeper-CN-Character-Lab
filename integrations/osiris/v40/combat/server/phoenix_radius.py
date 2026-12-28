"""QQ collision extrapolation for the static oslot_lab shooting range.

The original client's sphere is still 2 m. Use an observed 982 position
and tangent for one additional server sample, never an autonomous DoT.
"""
import asyncio
import math
import time

from osiris_effects import FIRE_INTERVAL

RADIUS = 3.0
NATIVE = 2.0
SPEED = 25.0
CAPTAIN = 'Common_Fallen_Captain_Rifle_Head'


def vector(v):
    return (isinstance(v, (tuple, list)) and len(v) == 3 and
            all(isinstance(x, (int, float)) and math.isfinite(x) for x in v))


def predicted_surface(info, base, height, radius):
    if not isinstance(info, dict) or not vector(base):
        return None
    pos, velocity, contact = info.get(7), info.get(42), info.get(8)
    if not all(map(vector, (pos, velocity, contact))):
        return None
    norm = math.hypot(*velocity)
    if not .95 <= norm <= 1.05 or math.dist(pos, contact) > NATIVE + .15:
        return None
    # A stationary upright capsule, using the lab prefab and model dimensions.
    def surface(point):
        x, y, z = (a-b for a, b in zip(point, base))
        return math.hypot(x, max(0., radius-y, y-height+radius), z) - radius
    if surface(pos) > RADIUS or surface(contact) > 1.0:
        return None
    # Only project a pass heading into this target. Never extrapolate from exits.
    if sum((c-p)*v for c,p,v in zip(contact,pos,velocity)) <= 0:
        return None
    return surface([p + v*SPEED*FIRE_INTERVAL/norm for p,v in zip(pos,velocity)])


def static_practice(s,target):
    training=getattr(s,'training',None)
    if training and training.active():
        return training.config['still'] and target in training.targets
    return getattr(s.enemies,'practice113',False)


class Radius:
    def __init__(self, actor, loop=None):
        self.a = actor
        self.loop = loop
        self.enabled = True
        self.height = self.body = None

    def dimensions(self):
        import combat
        prefab = combat.table('BasePrefab/MonsterPrefab')[CAPTAIN]['Property']
        model = combat.table('BaseModel')[str(prefab['charid'])]
        self.height = model['height'] * prefab['scale']
        self.body = model['bodyRadius'] * prefab['scale']

    def observe(self, data):
        if self.enabled and isinstance(data,dict) and self.a.active():
            cid = data.get(1)
            spell, root = self.a.effects.get(cid, (None,None))
            bird = self.a._phoenix.get(root)
            if spell == 982 and bird and bird['cid'] == cid:
                # A new observed position supersedes any outstanding prediction.
                bird['sample3'] = data.get(4)
                bird['seq3'] = bird.get('seq3',0) + 1

    def contact(self, root, target, hit, now):
        bird = self.a._phoenix.get(root)
        s = self.a.s
        if (not self.enabled or not bird or bird['cid'] is None
                or not static_practice(s,target)):
            return self.a.fire_contact(root,target,hit,now)
        # A 982 packet can precede the next world tick. Advance the same
        # freeze clock as fire_contact before comparing a bird's deadline.
        if getattr(self.a,'_hold22',None) is not None:
            self.a.hold22(now)
        if now >= bird['expiry']:
            return self.a.fire_contact(root,target,hit,now)
        old = bird.setdefault('baseline3', {})
        if now + 1e-7 >= old.get(target,0.):
            old[target] = now + FIRE_INTERVAL
            bird['base3'] = bird.get('base3',0) + 1
        previous = bird['count']
        self.a.fire_contact(root,target,hit,now)
        if bird['count'] == previous or not self.a._valid(target):
            return
        enemy = s.enemies.find(target)
        if getattr(enemy, 'prefab_id', None) != CAPTAIN or enemy.way or enemy.speed:
            return
        info = bird.get('sample3')
        base = tuple(s.places[target])
        if self.height is None:
            self.dimensions()
        distance = predicted_surface(info, base, self.height, self.body)
        if distance is None:
            return
        bird['samples3'] = bird.get('samples3',0) + 1
        due = now + FIRE_INTERVAL
        # Only the post-contact lifetime freezes. Never pause the 200 ms
        # collision gate or the actual sample. Check again on delivery in
        # case the player ended the Super early or replaced this exact bird.
        expiry = bird['expiry']
        if bird['end'] is not None and getattr(self.a,'_hold22',None) is not None:
            expiry += max(0., min(due,self.a._hold_stop22) - now)
        if NATIVE < distance <= RADIUS and due < expiry:
            (self.loop or asyncio.get_running_loop()).call_later(FIRE_INTERVAL, self.check, root, bird, bird['seq3'],
                                 target, base, due, distance)

    def check(self, root, bird, seq, target, base, due, distance):
        a = self.a
        now = time.monotonic()
        if (not self.enabled or a._phoenix.get(root) is not bird
                or bird['seq3'] != seq or now > due+.04
                or not a.active() or not static_practice(a.s,target) or not a._valid(target)
                or tuple(a.s.places[target]) != base):
            return
        enemy = a.s.enemies.find(target)
        if enemy.prefab_id != CAPTAIN or enemy.way or enemy.speed:
            return
        if now < due:
            (self.loop or asyncio.get_running_loop()).call_later(max(.002,due-now),self.check,root,bird,seq,target,base,due,distance)
            return
        previous = bird['count']
        # Normal hit gate, expiry, PvE multipliers, kill extension and HUD.
        # Calling the original handler directly prevents recursive predictions.
        self.a.fire_contact(root, target, {}, now)
        if bird['count'] != previous:
            bird['extra3'] = bird.get('extra3',0) + 1
            a.s.log(f'h113 radius3 projected root={root} surface={distance:.3f}')

    def end(self, root):
        bird = self.a._phoenix.get(root)
        if bird and 'baseline3' in bird:
            extra = bird.get('extra3',0)
            self.a.s.log(f'h113 radius3 end root={root} baseline={bird.get("base3",0)} '
                         f'native={bird["count"]-extra} projected={extra} '
                         f'total={bird["count"]} samples={bird.get("samples3",0)}')
