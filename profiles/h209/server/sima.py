"""Sima Mir, local CN PvE practice. Use actual PC releases, contacts and landing events.
LAB tuning is an estimate where server scripts and descriptions are missing.
"""
from dataclasses import dataclass, field
import math
import time

Q, V, EXTRA, SUPER, SHOT = 1028, 1027, 1095, 1704, 1523
PASSIVE, MASTERY, TRAITS = 1011, 1478, (1024, 1025, 1026)
LATENT = (PASSIVE, MASTERY, *TRAITS)
ABILITIES = (Q, V, EXTRA, SUPER, SHOT)
MARK, HOST, CURB, STRENGTH, OVERFLOW = 2506, 1519, 1793, 1804, 2919
# LAB: zone time, geometry, strength scaling, explosion and rocket damage.
FIELD_LIFE, RADIUS, PULSE, BURST = 8., 5., 44., 350.
IMPACT, FRAGMENT, ROCKET, OVER_TIME = 280., 65., 90., 10.
SLOT, SKILLS = 'Slot_slotData', 'SkillLite_skillData'


@dataclass
class Cast:
    skill: int
    start: float
    released: float | None = None
    cancelled: bool = False
    targets: set = field(default_factory=set)
    landed: bool = False


@dataclass
class Zone:
    pos: tuple
    end: float
    pulse: float
    strength: int = 0


@dataclass
class Host:
    end: float
    bite: float
    damage: float = 0.


@dataclass
class Effect:
    root: int
    spell: int
    start: float
    hits: dict = field(default_factory=dict)
    done: bool = False


def point(p):
    return (isinstance(p, (tuple, list)) and len(p) == 3 and
            all(isinstance(x, (int, float)) and math.isfinite(x) for x in p))


class Sima:
    def __init__(self, session):
        self.s = session
        self.buffs = {}
        self.zone = None
        self.reset()

    def reset(self):
        for key in list(self.buffs):
            self.remove(*key)
        if self.zone:
            self.clear_fx('h209_zone')
        self.zone = None
        # Death/teleport may retain the same client-side slots without a new login.
        if getattr(self, 'arm_at', None) is not None and getattr(self.s.characters, 'role', '') == 'h209':
            if PASSIVE in self.s.abilities.known.get(SKILLS, {}):
                self.buttons()
                for slot in (50, 51, 3):
                    self.sync(slot, 100.)
                self.sync(90, 0.)
        self.arm_at = None
        self.energy = self.ammo = 0
        self.overshield = self.overflow_end = self.rocket_at = self.next_sweep = 0.
        self.in_super = False
        self.casts, self.effects, self.bullets, self.cds, self.contexts = {}, {}, {}, {}, {}
        self.hosts, self.drops = {}, []
        self.fx_number = 0
        self.feedback = 0.

    def active(self):
        s = self.s
        return (getattr(getattr(s, 'characters', None), 'role', None) == 'h209'
                and s.arrived and not s.beginner and not s.combat.dead)

    def visible(self, owner):
        return owner in getattr(self.s, 'guids', {}) and self.s.avatar_id in self.s.guids

    def log(self, line):
        self.s.log('h209 ' + line)

    def cid(self):
        return 20900000 + 2 * next(self.s.combat.numbers)

    def loadout(self, data):
        skills = data.get('SkillLite_skillData', {})
        if PASSIVE not in skills:
            return
        now = time.monotonic()
        for key in LATENT:
            skills[key]['cid'] = self.contexts.get(key, 0)
        slots = data['Slot_slotData']
        slots[90]['curEnergy'] = float(self.energy)
        slots[90]['rateData']['base']['rate'] = 0.
        for slot in slots.values():
            remaining = self.cds.get(slot['skillID'], 0) - now
            if remaining > 0:
                rate = slot['rateData']['base']['rate']
                slot.update(curEnergy=max(0., slot['maxEnergy'] - remaining * rate),
                            refreshTime=time.time())
        second = self.zone is not None
        if second:
            slots[50].update(stopRecover=True, curEnergy=0.)
        skills[Q]['button'], skills[EXTRA]['button'] = (0, 10) if second else (10, 0)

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
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key or f'h209_{self.fx_number}', name,
                           list(map(float, pos)), [0., 0., 0.], float(life), [float(scale)] * 3,
                           eid=self.s.avatar_id)

    def clear_fx(self, key):
        if self.visible(self.s.avatar_id):
            self.s.entity_call('SFX.ClearEffectInWorldByServer', key, eid=self.s.avatar_id)

    def stunned(self, target, now):
        return self.has(target, CURB, now)

    def enter(self):
        self.in_super = True
        self.ammo = 3
        self.add(self.s.avatar_id, 2675, 15.)
        self.log('transform=24 enter ammo=3')

    def exit(self):
        self.in_super = False
        self.ammo = 0
        self.remove(self.s.avatar_id, 2675)
        for cast in self.casts.values():
            if cast.skill == SHOT and cast.released is None:
                cast.cancelled = True
        self.log('transform=24 exit')

    def available(self, skill, now):
        a = self.s.abilities
        if skill == SHOT:
            return self.in_super and self.ammo > 0 and now < a.until and not a.leaving
        if self.in_super or skill not in a.own or self.cds.get(skill, 0.) > now:
            return False
        if skill in (EXTRA, Q):
            return (skill == EXTRA) == (self.zone is not None)
        return True

    def start(self, skill, root, now):
        if not self.active() or not isinstance(root, int) or root in self.casts:
            return
        if skill == Q and self.zone:
            skill = EXTRA
        c = self.casts[root] = Cast(skill, now)
        if not self.available(skill, now):
            c.cancelled = True
            return
        if skill == SUPER:
            self.release(root, now)

    def release(self, root, now):
        c = self.casts.get(root)
        if not c or c.cancelled or c.released is not None or not self.active():
            return
        skill, a = c.skill, self.s.abilities
        if not self.available(skill, now):
            c.cancelled = True
            return
        c.released = now
        if skill == SHOT:
            # Generic cast always resets this slot to 200. Debit the current magazine.
            self.ammo -= 1
            a.skills[root] = SHOT
            a.charge({'FireType': 60}, self.ammo * 100.)
            if self.ammo == 0:
                a.until = min(a.until, now + .8)
        elif skill == EXTRA:
            self.detonate(now, 'button')
        else:
            slot = next(v for v in a.known[SLOT].values() if v['skillID'] == skill)
            self.cds[skill] = now + slot['useEnergy'] / slot['rateData']['base']['rate']
            a.cast(skill, root)
        self.log(f'release skill={skill} root={root} ammo={self.ammo}')

    def event(self, command, d):
        now, cid = time.monotonic(), d.get(1)
        if command == 1:
            skill = d.get(10)
            if skill in ABILITIES:
                self.start(skill, cid, now)
                return True
            return skill in LATENT
        if command == 5 and cid in self.casts:
            c = self.casts[cid]
            if d.get(57) == 3:
                self.release(cid, now)
            elif d.get(57) in (4, 5) and c.released is None:
                c.cancelled = True
            return True
        if command == 2 and isinstance(cid, int):
            parent, spell = d.get(3), d.get(11)
            if spell in (509, 580, 953, 826, 828, 893, 544, 593, 627, 604):
                root = self.effects[parent].root if parent in self.effects else parent
                self.effects.setdefault(cid, Effect(root, spell, now))
            elif 14 in d and spell is None:
                self.bullets.setdefault(cid, (now, set()))
        if command == 23:
            args = d.get(205)
            if isinstance(args, dict):
                for pair in d.get(203) or ():
                    if isinstance(pair, (list, tuple)) and len(pair) == 2 and pair[1] == 2075:
                        self.land(pair[0], args.get(15), now)
        if command == 11 and cid in self.effects:
            e = self.effects[cid]
            if e.spell == 509:
                self.land(cid, d.get(7), now)
            elif e.spell == 893:
                self.fragment(e, now)
        return False

    def dealt(self, target, base, skill, pos=None, weak=False):
        s = self.s
        before = s.monsters.get(target, 0.)
        if before <= 0 or target not in s.places or not self.active():
            return 0.
        if pos is None:
            x, y, z = s.places[target]
            pos = {27: [x, y + 1., z]}
        place = {V:'activeSkill_1', Q:'activeSkill_2', EXTRA:'activeSkill_2', SHOT:'superAbility'}.get(skill)
        amount = base * s.combat.skilled(place) if place else base
        s.damage(target, pos, amount, weak, how=skill)
        hp = s.monsters.get(target, 0.)
        cost = before - hp
        if cost <= 0:
            return 0.
        now = time.monotonic()
        if skill in ABILITIES or skill == MASTERY:
            self.log(f'hit skill={skill} damage={cost:.2f} hp={hp:.1f}')
        host = self.hosts.get(target)
        if host and host.end >= now:
            host.damage += cost
            threshold = s.abilities.number('@209_p3_01') or 150.
            count, host.damage = divmod(host.damage, threshold)
            for _ in range(min(20, int(count))):
                self.drop(target, now, 'absorb')
        if hp <= 0:
            self.drop(target, now, 'kill')
            self.hosts.pop(target, None)
        return cost

    def contact(self, effect, target, hit):
        now = time.monotonic()
        if effect in self.bullets:
            _, seen = self.bullets[effect]
            if target in seen or not self.active():
                return True
            seen.add(target)
            return False
        e = self.effects.get(effect)
        if e is None:
            return False
        c = self.casts.get(e.root)
        if not self.active() or not c or c.cancelled or c.released is None or e.done or now - e.start > 7.:
            return True
        if c.skill == SHOT and e.spell == 893:
            # Multiple ricochet contacts can precede one terminal event.
            e.hits = {target: hit}
            return True
        if target in c.targets:
            return True
        if c.skill == V and e.spell == 953:
            c.targets.add(target)
            base = self.s.abilities.number('@209_a1_01') or 60.
            if self.dealt(target, base, V, hit) and self.s.monsters.get(target, 0) > 0:
                self.hosts[target] = Host(now + 12., now + 3.)
                self.add(target, HOST, 12.)
                self.add(target, CURB, 6.)
                self.add(target, MARK, 8.)
                self.add(self.s.avatar_id, 2671, 6.)
                self.log('host attached 12s')
        elif c.skill == SHOT and e.spell == 828:
            c.targets.add(target)
            if self.dealt(target, IMPACT, SHOT, hit):
                self.drop(target, now, 'impact')
        # 580/826 are carriers. 509 only locates the ambush, 544/593/627 are server-owned.
        return True

    def fragment(self, e, now):
        if e.done:
            return
        e.done = True
        c = self.casts.get(e.root)
        if (not self.active() or not c or c.skill != SHOT or c.cancelled or c.released is None
                or now - e.start > 7.):
            return
        for target, hit in e.hits.items():
            if self.dealt(target, FRAGMENT, SHOT, hit):
                self.drop(target, now, 'fragment')

    def weapon(self, target, hit, amount, weak, weapon):
        if not self.active() or self.in_super:
            return
        now = time.monotonic()
        if not self.dealt(target, amount, weapon, hit, weak) or self.s.monsters.get(target, 0.) <= 0:
            return
        import combat
        if combat.table('WeaponData').get(weapon, {}).get('gunType') == 15 and now >= self.rocket_at:
            self.rocket_at = now + .3
            self.add(target, 2622, .35)
            self.fx('e209g_boom', hit.get(27))
            if self.dealt(target, ROCKET, MASTERY, hit):
                self.drop(target, now, 'mastery')

    def buttons(self):
        a, live = self.s.abilities, self.zone is not None
        skills = a.known.get(SKILLS, {})
        if EXTRA not in skills:
            return
        on, off = (EXTRA, Q) if live else (Q, EXTRA)
        show = self.visible(self.s.avatar_id)
        for key, val in ((off, 0), (on, 10)):
            skills[key]['button'] = val
            if show:
                a.set(SKILLS, key, 'button', value=val)
        a.known[SLOT][50]['stopRecover'] = live
        if show:
            a.set(SLOT, 50, 'stopRecover', value=live)
            self.sync(50, 0.)
            self.sync(52, 100.)
            self.s.entity_call('Slot.UpdateSlot', [50, 52], True, eid=self.s.avatar_id)

    def land(self, cid, pos, now):
        e = self.effects.get(cid)
        if not e or e.spell != 509 or not point(pos) or not self.active():
            return
        c = self.casts.get(e.root)
        if (not c or c.skill != Q or c.cancelled or c.landed or c.released is None
                or now - c.released > 8. or self.zone or not point(self.s.position)
                or math.dist(pos, self.s.position) > 120.):
            return
        c.landed = True
        self.zone = Zone(tuple(pos), now + FIELD_LIFE, now + 1.)
        self.buttons()
        self.fx('e209a2_range', pos, FIELD_LIFE, key='h209_zone')
        self.add(self.s.avatar_id, STRENGTH, FIELD_LIFE, 1, 50)
        self.log('ambush deployed 8s button=1095')

    def inside(self, pos):
        return (self.zone and point(pos) and
                math.dist(pos, self.zone.pos) <= RADIUS + min(3., .12 * self.zone.strength))

    def area(self, amount, skill):
        for target, pos in list(self.s.places.items()):
            if self.inside(pos) and self.s.monsters.get(target, 0.) > 0:
                self.dealt(target, amount, skill)

    def detonate(self, now, reason):
        z = self.zone
        if not z:
            return
        self.collect(now)
        self.clear_fx('h209_zone')
        self.fx('e209a2_boom', z.pos, 2.4)
        self.area(BURST * (1. + .06 * z.strength), EXTRA)
        self.remove(self.s.avatar_id, STRENGTH)
        self.zone = None
        self.cds[Q] = now + 12.
        self.buttons()
        if z.strength:
            self.restore(z.strength, now)
        self.log(f'ambush burst={reason} strength={z.strength} cooldown=12')

    def drop(self, target, now, source):
        pos = self.s.places.get(target)
        if not point(pos) or len(self.drops) >= 20:
            return
        p = (pos[0], pos[1]+.35, pos[2])
        self.drops.append((now, p))
        if now >= self.feedback:
            self.fx('e310p_ball_pick', p, .5, .6)
            self.feedback = now + .18
        self.log('drop '+source)

    def collect(self, now):
        pending, units, to_zone = [], 0, 0
        for born, p in self.drops:
            if self.inside(p) and self.zone.strength + to_zone < 50:
                to_zone += 1
            elif now - born >= 10. or (now - born >= .35 and point(self.s.position)
                                         and math.dist(self.s.position, p) <= 6.):
                units += 1
            else:
                pending.append((born, p))
        self.drops = pending
        if to_zone:
            z = self.zone
            z.strength += to_zone
            self.add(self.s.avatar_id, STRENGTH, max(.1, z.end-now), z.strength, 50)
            self.fx('e310p_ball_pick', z.pos, .55)
            self.log(f'feed zone={z.strength}')
        if units:
            self.restore(units, now)

    def restore(self, count, now):
        s, me = self.s, self.s.avatar_id
        self.energy = min(20, (self.energy if self.has(me, 1536, now) else 0) + count)
        self.sync(90, self.energy)
        self.add(me, 1536, 10.)
        power = s.abilities.number('@209_b1_04') or 32.
        shield = s.combat.life['shield']
        gained = max(0., min(s.combat.full['shield'] - shield, power * count))
        if gained:
            s.combat.show(shield=shield + gained)
        extra = power * count - gained
        if extra > 0:
            if now >= self.overflow_end:
                self.overshield = 0.
            self.overshield = min(20. * power, self.overshield + extra)
            self.overflow_end = now + OVER_TIME
            self.add(me, OVERFLOW, OVER_TIME)
            self.add(me, 2626, OVER_TIME, math.ceil(self.overshield / power), 20)
        if point(s.position):
            x,y,z = s.position
            self.fx('e310p_ball_pick', (x,y+.6,z), .5)
        self.log(f'pickup={count} energy={self.energy} shield=+{gained:.0f} extra={self.overshield:.0f}')

    def absorb(self, incoming, now):
        if not self.active() or now >= self.overflow_end or self.overshield <= 0:
            return incoming
        caught = min(incoming, self.overshield)
        self.overshield -= caught
        power = self.s.abilities.number('@209_b1_04') or 32.
        stacks = math.ceil(self.overshield / power)
        if self.overshield <= 0:
            self.remove(self.s.avatar_id, OVERFLOW)
            self.remove(self.s.avatar_id, 2626)
        else:
            self.add(self.s.avatar_id, 2626, self.overflow_end - now, stacks, 20)
        self.log(f'absorbed={caught:.1f} extra={self.overshield:.1f}')
        return incoming - caught

    def tick(self, now):
        if not self.active():
            if self.arm_at is not None or self.buffs or self.casts or self.bullets:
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
                self.sync(90, self.energy)
                self.log('ready slots=90,95,91,92,93 mastery=1478')
        for target, host in list(self.hosts.items()):
            if s.monsters.get(target, 0.) <= 0:
                self.hosts.pop(target, None)
                continue
            while host.bite <= min(now, host.end):
                host.bite += 3.
                if not self.dealt(target, s.abilities.number('@209_a1_01') or 60., V):
                    break
            if now >= host.end and self.hosts.pop(target, None):
                self.drop(target, now, 'mature')
        if self.drops:
            self.collect(now)
        z = self.zone
        if z:
            if now >= z.end:
                self.detonate(now, 'timeout')
            elif now >= z.pulse:
                z.pulse += 1.
                self.area(PULSE * (1. + .06 * z.strength), Q)
                if self.inside(s.position):
                    s.combat.heal(12. + z.strength)
        if self.overshield and now >= self.overflow_end:
            self.overshield = 0.
        if self.energy and not self.has(me, 1536, now):
            self.energy = 0
            self.sync(90, 0.)
        for (owner, buff), (_, expires) in list(self.buffs.items()):
            if now >= expires or (owner != me and s.monsters.get(owner, 0.) <= 0):
                self.remove(owner, buff)
        if now >= self.next_sweep:
            self.next_sweep = now + 2.
            for mapping, age in ((self.casts, lambda c: c.start), (self.effects, lambda e: e.start),
                                 (self.bullets, lambda b: b[0])):
                for key, record in list(mapping.items()):
                    if now - age(record) > 30.:
                        del mapping[key]
