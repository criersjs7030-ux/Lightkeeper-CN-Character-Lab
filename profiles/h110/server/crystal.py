"""H110 Crystal. Local single-player CN profile for testing the surviving skill routes.

LAB values below are provisional server rules. Use native casts and hits, preserve
the client's existing weapon slot, and never infer a beam hit from aim alone.
"""
from dataclasses import dataclass, field
import math
import time

V, Q, SUPER, BEAM, PASSIVE, MASTERY, TRAP = 448, 451, 493, 521, 447, 453, 551
MARK, CORRECT, FREEZE, PROJECTION = 671, 617, 669, 670
LATENT = (PASSIVE, MASTERY, 462)
ABILITIES = (V, Q, SUPER, BEAM)
SKILLS, SLOT = 'SkillLite_skillData', 'Slot_slotData'
# CN SkillInfo 448, 451 and 493. Interpret CD as empty-to-full as in the base server.
ORB_MAX, ORB_USE, ORB_RATE = 300., 100., 300. / 42.
# LAB: power, trigger volumes, mastery gain and charge scaling.
BITE, SHATTER, LASER, BONUS = 185., 215., 360., 165.
ARM, LIFETIME, RADIUS, FROZEN = .6, 10., 2.65, 3.
STACK_TIME, RECOVERY, FULL_CHARGE = 12., 25., 2.


@dataclass
class Cast:
    skill: int
    start: float
    released: float | None = None
    cancelled: bool = False
    hold: float | None = None
    positions: tuple = ()
    targets: set = field(default_factory=set)


@dataclass
class Trap:
    pos: tuple
    spawned: float
    group: set
    key: str
    entity: bytes | None = None


def point(pos):
    return isinstance(pos, (tuple, list)) and len(pos) == 3 and all(
        isinstance(x, (int, float)) and math.isfinite(x) for x in pos)


class Crystal:
    def __init__(self, session):
        self.s = session
        self.buffs, self.traps = {}, []
        self.arm_at = None
        self.reset()

    def reset(self):
        for trap in self.traps:
            self.discard(trap)
        for key in list(self.buffs):
            self.remove(*key)
        if self.arm_at is not None and getattr(self.s.characters, 'role', '') == 'h110':
            for slot, val in ((50, ORB_MAX), (51, 100.), (3, 130.), (90, 0.), (95, 0.)):
                self.sync(slot, val)
        self.arm_at = None
        self.casts, self.effects, self.bullets, self.cds, self.contexts = {}, {}, {}, {}, {}
        self.traps = []
        self.bank, self.refreshed = ORB_MAX, 0.
        self.in_super = False
        self.stacks = self.fx_number = 0
        self.next_sweep = 0.
        self.passive = False

    def orbs(self, now):
        return min(ORB_MAX, self.bank + max(0., now - self.refreshed) * ORB_RATE)

    def energy(self, now, delta):
        self.bank = max(0., min(ORB_MAX, self.orbs(now) + delta))
        self.refreshed = now
        self.sync(50, self.bank)
        self.log(f'orbs={self.bank:.2f} delta={delta:g}')

    def loadout(self, data):
        slots, skills = data.get(SLOT, {}), data.get(SKILLS, {})
        if PASSIVE not in skills:
            return
        now = time.monotonic()
        for key in LATENT:
            skills[key]['cid'] = self.contexts.get(key, 0)
        for slot, value in ((90, 100. if self.passive else 0.), (95, 25.*self.stacks)):
            slots[slot]['curEnergy'] = value
            slots[slot]['rateData']['base']['rate'] = 0.
        slots[50].update(curEnergy=self.orbs(now), refreshTime=time.time())
        for slot in (51, 3):
            row = slots[slot]
            cd = max(0., self.cds.get(row['skillID'], 0.) - now)
            row.update(curEnergy=max(0., row['maxEnergy'] - cd * row['rateData']['base']['rate']),
                       refreshTime=time.time())

    def active(self):
        s = self.s
        return (getattr(getattr(s, 'characters', None), 'role', None) == 'h110'
                and s.arrived and not s.beginner and not s.combat.dead)

    def visible(self, owner):
        return owner in getattr(self.s, 'guids', {}) and self.s.avatar_id in self.s.guids

    def log(self, line):
        self.s.log('h110 ' + line)

    def cid(self):
        return 11000000 + 2 * next(self.s.combat.numbers)

    def sync(self, slot, value):
        a = self.s.abilities
        entry = a.known.get('Slot_slotData', {}).get(slot)
        if entry is not None:
            entry.update(curEnergy=float(value), refreshTime=time.time())
            if self.visible(self.s.avatar_id):
                a.charge({'FireType': slot}, value)

    def has(self, owner, buff, now):
        record = self.buffs.get((owner, buff))
        return bool(record and record[1] > now)

    def remove(self, owner, buff):
        record = self.buffs.pop((owner, buff), None)
        if record and self.visible(owner):
            for name in ('BuffLite_syncBuffData', 'BuffLite_detailBuffData'):
                self.s.set_attr(owner, [name, record[0]], None)

    def add(self, owner, buff, duration, count=1, cap=1):
        s = self.s
        cid, expires = self.buffs.get((owner, buff), (None, 0.))
        now, stamp = time.monotonic(), time.time()
        if cid and expires > now and self.visible(owner):
            s.set_attr(owner, ['BuffLite_syncBuffData', cid, 'stackNum'], count)
            s.set_attr(owner, ['BuffLite_detailBuffData', cid, 'duration'], duration)
            s.set_attr(owner, ['BuffLite_detailBuffData', cid, 'endTime'], stamp + duration)
        else:
            self.remove(owner, buff)
            cid = self.cid()
            if self.visible(owner):
                s.set_attr(owner, ['BuffLite_syncBuffData', cid], dict(
                    cid=cid, buffID=buff, buffLevel=1, stackNum=count, casterID=s.avatar_id.decode()))
                s.set_attr(owner, ['BuffLite_detailBuffData', cid], dict(
                    cid=cid, maxStackNum=cap, casterCamp=2, startTime=stamp, endTime=stamp + duration,
                    duration=float(duration), effectInterval=0., cancelType=0, KeepMaxDuration=0,
                    targetID=owner.decode()))
        self.buffs[owner, buff] = (cid, now + duration)

    def fx(self, name, pos, life=.55, scale=1., key=None):
        if not point(pos) or not self.visible(self.s.avatar_id):
            return
        self.fx_number = (self.fx_number + 1) % 128
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key or f'h110_{self.fx_number}', name,
                           list(map(float, pos)), [0., 0., 0.], float(life), [float(scale)] * 3,
                           eid=self.s.avatar_id)

    def clear_fx(self, key):
        if self.visible(self.s.avatar_id):
            self.s.entity_call('SFX.ClearEffectInWorldByServer', key, eid=self.s.avatar_id)

    def stunned(self, target, now):
        return self.has(target, FREEZE, now)

    def enter(self):
        self.in_super = True
        self.log('transform=14 enter')

    def exit(self):
        self.in_super = False
        for c in self.casts.values():
            if c.skill == BEAM:
                c.cancelled = True
        self.log('transform=14 exit')

    def allowed(self, skill, now):
        a = self.s.abilities
        if skill == BEAM:
            return self.in_super and not a.leaving and now < a.until
        if skill not in a.own or now < self.cds.get(skill, 0):
            return False
        if skill == V:
            return self.orbs(now) + .0001 >= ORB_USE
        return skill != SUPER or not self.in_super

    def release(self, root, now):
        c = self.casts[root]
        if c.cancelled or c.released is not None:
            return
        skill, a = c.skill, self.s.abilities
        if not self.active() or not self.allowed(skill, now):
            c.cancelled = True
            return
        c.released = now
        if skill == V:
            # Generic Abilities.cast would refill this multi-charge slot to 200
            # on EVERY press. Debit its actual balance once, only on release.
            a.skills[root] = V
            self.energy(now, -ORB_USE)
        else:
            if skill in (SUPER, Q):
                self.cds[skill] = now + (130. if skill == SUPER else 18.)
            a.cast(skill, root)
            if skill == Q:
                self.place(c, now)
        self.log(f'release skill={skill} root={root} hold={c.hold or 0.:.2f}')

    def event(self, command, d):
        now, cid = time.monotonic(), d.get(1)
        if command == 1:
            skill = d.get(10)
            if skill in ABILITIES:
                if self.active() and isinstance(cid, int) and cid not in self.casts:
                    c = self.casts[cid] = Cast(skill, now)
                    if not self.allowed(skill, now):
                        c.cancelled = True
                        if skill == V:
                            self.sync(50, self.orbs(now))
                    elif skill == SUPER:
                        self.release(cid, now)
                return True
            return skill in LATENT or skill == TRAP
        if command == 5 and cid in self.casts:
            c = self.casts[cid]
            if d.get(57) == 3:
                self.release(cid, now)
            elif d.get(57) in (4, 5) and c.released is None:
                c.cancelled = True
            return True
        if command == 2 and isinstance(cid, int):
            parent, spell = d.get(3), d.get(11)
            if spell in (310, 309, 326, 324, 314):
                root = self.effects.get(parent, (parent,))[0]
                self.effects.setdefault(cid, (root, spell, now))
            elif 14 in d and spell is None:
                self.bullets.setdefault(cid, (now, set()))
        if command == 23 and isinstance(d.get(205), dict):
            values = d[205]
            for pair in d.get(203) or ():
                if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                    continue
                root, event = pair
                c = self.casts.get(root)
                if not c or c.cancelled or c.released is not None:
                    continue
                if event == 1603 and c.skill == Q and values.get(17) == 'baitPosList':
                    candidates = values.get(18)
                    if isinstance(candidates, (list, tuple)):
                        c.positions = tuple(tuple(p) for p in candidates[:3] if point(p))
                elif event == 1538 and c.skill == BEAM and isinstance(values.get(5), dict):
                    t = values[5].get('holdTime')
                    if isinstance(t, (float, int)) and math.isfinite(t):
                        c.hold = max(0., min(t, FULL_CHARGE))
        return False

    def damage(self, target, skill, base, hit=None, weak=False):
        s = self.s
        before = s.monsters.get(target, 0.)
        if before <= 0 or not self.active():
            return 0.
        if hit is None:
            if target not in s.places:
                return 0.
            x,y,z = s.places[target]
            hit = {27: [x, y+1., z]}
        place = {Q:'activeSkill_2', V:'activeSkill_1', BEAM:'superAbility'}.get(skill)
        if place:
            base *= s.combat.skilled(place)
        s.damage(target, hit, base, weak, how=skill)
        hp = s.monsters.get(target, 0.)
        if hp >= before:
            return 0.
        self.log(f'hit skill={skill} damage={before-hp:.2f} hp={hp:.1f}')
        return before-hp

    def contact(self, effect, target, hit):
        now = time.monotonic()
        if effect in self.bullets:
            _, targets = self.bullets[effect]
            if target in targets or not self.active():
                return True
            targets.add(target)
            return False
        if effect not in self.effects:
            return False
        root, spell, born = self.effects[effect]
        c = self.casts.get(root)
        if (not self.active() or not c or c.cancelled or c.released is None
                or now-born > 2. or now-c.released > 3. or target in c.targets):
            return True
        if c.skill == V and spell in (310,309):
            # The impact event and the expansion spell may report the same enemy.
            c.targets.add(target)
            if self.damage(target, V, BITE, hit) and self.s.monsters.get(target, 0.) > 0:
                self.add(target, MARK, 10.)
                self.add(self.s.avatar_id, CORRECT, 10.)
                self.passive = True
                self.sync(90, 100.)
                self.log('marked 671 duration=10')
        elif c.skill == BEAM and spell == 314 and self.allowed(BEAM, now):
            c.targets.add(target)
            factor = 1. + (c.hold or 0.) / FULL_CHARGE
            if self.has(target, MARK, now) or self.stunned(target, now):
                factor *= 1.25
            if self.damage(target, BEAM, LASER * factor, hit):
                self.fx('e110s1_hit', hit.get(27), .6)
        return True

    def project(self, n):
        self.stacks = n
        self.sync(95, float(n*25))
        if n:
            self.add(self.s.avatar_id, PROJECTION, STACK_TIME, n, 4)
        else:
            self.remove(self.s.avatar_id, PROJECTION)
        self.log(f'projection={n}')

    def weapon(self, target, hit, amount, weak, weapon):
        if not self.active() or self.in_super:
            return
        now = time.monotonic()
        marked = self.has(target, MARK, now)
        if not self.damage(target, weapon, amount, hit, weak):
            return
        import combat
        if combat.table('WeaponData').get(weapon, {}).get('gunType') not in (10, 11):
            return
        if self.stacks and not self.has(self.s.avatar_id, PROJECTION, now):
            self.project(0)
        if self.stacks == 4:
            self.project(0)
            if self.damage(target, MASTERY, BONUS, hit):
                self.fx('e110a1_boom', hit.get(27), .55, .65)
        elif marked:
            self.project(self.stacks + 1)
            self.energy(now, RECOVERY)

    def plan(self, positions):
        s = self.s
        x, y, z = s.position
        phi = s.yaw
        dx, dz = math.sin(phi), math.cos(phi)
        points = []
        for p in positions:
            if (point(p) and tuple(p) != (0., .5, 0.) and math.dist(p, s.position) <= 40.
                    and all(math.dist(p, v) > .2 for v in points)):
                points.append(tuple(p))
        if points:
            return points[:3]
        # Both a 0.23 s press and a 2.5 s hold reported three copies of
        # (0, .5, 0). Never materialize those at the map origin.
        return [(x + dx*4.3 + dz*side, y+.06, z + dz*4.3 - dx*side) for side in (0., -2.8, 2.8)]

    def place(self, c, now):
        s = self.s
        if not point(s.position):
            return
        for t in self.traps:
            self.discard(t)
        self.traps = []
        shared = set()
        for index, p in enumerate(self.plan(c.positions)):
            key = f'h110_lure_{index}'
            trap = Trap(p, now, shared, key)
            self.traps.append(trap)
            self.fx('e110a2_trap', p, .65, 1.)
            self.fx('e110a2_circlePreview', (p[0],p[1]+.12,p[2]), LIFETIME, .48, key+'_ring')
            # The native lure models have no character combat prototype. Send
            # them as scene props, never as enemies or collectible rewards.
            if index < 2 and self.visible(s.avatar_id) and hasattr(s, 'create_in_space'):
                model = ('s4457', 'd3503')[index]
                # Existing display-only level entries. The resources of these two
                # scene models match summoned_110 and summoned_110_1 respectively.
                template = ('pEtSeCs5xqbazhNH3mMePg','JLaqme9tjsWao9tca5qpQa')[index]
                visual = [p[0], p[1] + (.25 if index == 0 else .42), p[2]]
                trap.entity = s.create_in_space('SceneModelEffect', {
                    'belongEtsName':'AttalQuest01', 'instanceID':template, 'entityKey':template,
                    'translation':visual, 'needMapRebuild':False,
                    'charid':model, 'rotation':[0., math.degrees(s.yaw)+180., 0.],
                    'scale':1., 'scaleVec3':[1.,1.,1.], 'time':-1., 'createTime':time.time(),
                    'isDoor':False, 'playSpeed':1., 'sceneEffectIDStr':'', 'sceneEffectPathStr':'',
                    'useEffectPath':False, 'useExtraModel':False}, visual)
            else:
                self.fx('e110a2_energy', (p[0], p[1]+.35, p[2]), LIFETIME, key=key)
        self.log(f'traps placed={len(self.traps)}')

    def discard(self, trap):
        self.clear_fx(trap.key+'_ring')
        if trap.entity is not None:
            if self.visible(trap.entity):
                self.s.remove_entity(trap.entity)
        else:
            self.clear_fx(trap.key)

    def check_traps(self, now):
        s = self.s
        for trap in self.traps[:]:
            if now < trap.spawned + ARM:
                continue
            if now >= trap.spawned + LIFETIME:
                self.traps.remove(trap)
                self.discard(trap)
                self.log('trap expired')
                continue
            nearby = [e for e, p in list(s.places.items()) if e not in trap.group
                      and s.monsters.get(e, 0.) > 0. and point(p) and math.dist(p, trap.pos) <= RADIUS]
            exploded = False
            for e in nearby:
                if self.damage(e, Q, SHATTER):
                    trap.group.add(e)
                    exploded = True
                    if s.monsters.get(e, 0.) > 0.:
                        self.add(e, FREEZE, FROZEN)
                        self.log('freeze=669 duration=3')
            if exploded:
                self.traps.remove(trap)
                self.discard(trap)
                self.fx('e110a2_boom', trap.pos, 1.)
                self.log('trap activated')

    def tick(self, now):
        if not self.active():
            if self.arm_at is not None or self.buffs or self.casts or self.traps or self.bullets:
                self.reset()
            return
        s, me = self.s, self.s.avatar_id
        if self.arm_at is None:
            self.arm_at = now + 1.4
        if not self.contexts and now >= self.arm_at and self.visible(me):
            skills = s.abilities.known.get(SKILLS, {})
            if PASSIVE in skills:
                for key in LATENT:
                    cid = self.contexts[key] = self.cid()
                    skills[key]['cid'] = cid
                    s.abilities.set(SKILLS, key, 'cid', value=cid)
                self.sync(90, 100. if self.passive else 0.)
                self.sync(95, 25.*self.stacks)
                self.log('ready slots=90,95,92 mastery=453')
        if self.traps:
            self.check_traps(now)
        for (owner, buff), (_, expires) in list(self.buffs.items()):
            if now >= expires or (owner != me and s.monsters.get(owner, 0.) <= 0):
                self.remove(owner, buff)
        if self.stacks and not self.has(me, PROJECTION, now):
            self.project(0)
        if self.passive and not any(buff == MARK for _,buff in self.buffs):
            self.passive = False
            self.sync(90, 0.)
            self.remove(me, CORRECT)
        if now >= self.next_sweep:
            self.next_sweep = now + 2.
            for mapping, age in ((self.casts, lambda c: c.start), (self.effects, lambda e: e[2]),
                                 (self.bullets, lambda b: b[0])):
                for key, record in list(mapping.items()):
                    if now - age(record) > 45.:
                        del mapping[key]
