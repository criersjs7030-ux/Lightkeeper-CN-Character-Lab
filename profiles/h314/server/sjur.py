"""Local h314 PvE adapter. Values marked LAB are estimates, not retail balance.

Use the player's native start/release, spell and target reports. Never aim for
the player, attach damage to preview 709 or infer hits from a button press.
"""
import time
from dataclasses import dataclass, field

Q, V, EXTRA, SUPER, SHOT = 1221, 1222, 1243, 1223, 1198
PASSIVE, MASTERY, TRAITS = 1206, 1867, (1218, 1219, 1220)
LATENT = (PASSIVE, MASTERY, *TRAITS)
ABILITIES = (Q, V, EXTRA, SUPER, SHOT)
MARK, ARMOR, RESERVE, DRAW = 1871, 1862, 1894, 2715
# LAB. Only the recorded spell IDs, slot limits, base CDs and buff durations
# are taken from the local tables. Keep the proposed mechanics in one place.
Q_BASE, SHOT_BASE, MASTERY_BASE = 360., 660., 75.
MAX_PASSIVE, GAIN_Q, GAIN_BOW, GAIN_MARKED = 400, 100, 50, 50
MARK_TIME, ARMOR_TIME, RESERVE_TIME, SPEED_TIME = 10., 3., 12., 8.


@dataclass
class Cast:
    skill: int
    start: float
    released: float | None = None
    cancelled: bool = False
    stage: int = 0
    targets: set = field(default_factory=set)


class Sjur:
    def __init__(self, session):
        self.s = session
        self.buffs = {}
        self.reset()

    def reset(self):
        for key in list(self.buffs):
            self.remove(*key)
        self.energy = self.reserve = self.layers = 0
        self.casts, self.effects, self.bullets, self.cds = {}, {}, {}, {}
        self.contexts = {}
        self.arm_at = None
        self.charging = None
        self.next_sweep = 0.
        self.in_super = False

    def active(self):
        s = self.s
        return (getattr(getattr(s, 'characters', None), 'role', None) == 'h314'
                and s.arrived and not s.beginner and not s.combat.dead)

    def visible(self, owner):
        return owner in getattr(self.s, 'guids', {}) and self.s.avatar_id in self.s.guids

    def log(self, line):
        self.s.log('h314 ' + line)

    def tip(self, line):
        if self.visible(self.s.avatar_id):
            self.s.entity_call('ShowTips', line, eid=self.s.avatar_id)

    def cid(self):
        return 31400000 + 2 * next(self.s.combat.numbers)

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
        second = self.extra_ready(now)
        skills[V]['button'], skills[EXTRA]['button'] = (0, 9) if second else (9, 0)

    def sync(self, slot, value):
        a = self.s.abilities
        entry = a.known.get('Slot_slotData', {}).get(slot)
        if entry is not None:
            entry.update(curEnergy=float(value), refreshTime=time.time())
            if self.visible(self.s.avatar_id):
                a.charge({'FireType': slot}, value)

    def extra_ready(self, now):
        return (self.reserve > 0 and self.has(self.s.avatar_id, RESERVE, now)
                and self.cds.get(EXTRA, 0) <= now)

    def buttons(self, now):
        a = self.s.abilities
        skills = a.known.get('SkillLite_skillData', {})
        if EXTRA not in skills:
            return
        on, off = (EXTRA, V) if self.extra_ready(now) else (V, EXTRA)
        if skills[on]['button'] == 9:
            return
        for key, val in ((off, 0), (on, 9)):
            skills[key]['button'] = val
            if self.visible(self.s.avatar_id):
                a.set('SkillLite_skillData', key, 'button', value=val)
        if self.visible(self.s.avatar_id):
            self.s.entity_call('Slot.UpdateSlot', [50, 52], True, eid=self.s.avatar_id)
        self.log(f'V={on} reserve={self.reserve}')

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

    def guard(self):
        if not self.active():
            return 1.
        now, me = time.monotonic(), self.s.avatar_id
        if self.has(me, ARMOR, now):
            return 1. - min(.6, .25 + .05 * self.layers)
        return .8 if self.has(me, DRAW, now) else 1.

    def stunned(self, target, now):
        return self.has(target, 1902, now)

    def enter(self):
        self.in_super = True
        self.cancel_draw()
        self.add(self.s.avatar_id, 2077, 10.)
        self.tip('怒翼审判   按住左键蓄力，松开发射')
        self.log('transform=19 enter')

    def exit(self):
        self.in_super = False
        self.remove(self.s.avatar_id, 2077)
        for cast in self.casts.values():
            if cast.skill == SHOT:
                cast.cancelled = True
        self.log('transform=19 exit')

    def cancel_draw(self):
        if self.charging is not None:
            cast = self.casts.get(self.charging)
            if cast and cast.released is None:
                cast.cancelled = True
            self.charging = None
            self.remove(self.s.avatar_id, DRAW)

    def start(self, skill, root, now):
        if not self.active() or root is None or root in self.casts:
            return
        # Buff 1894 natively swaps the button to 1243 even with 1222 ready.
        # Honor both explicit reports. An already recharging V may be a stale
        # binding from the frame just before the client's slot update.
        if skill == V and self.cds.get(V, 0.) > now and self.extra_ready(now):
            skill = EXTRA
        c = self.casts[root] = Cast(skill, now)
        if ((skill == SHOT) != self.in_super or skill not in self.s.abilities.own and skill != SHOT
                or self.cds.get(skill, 0.) > now or (skill == EXTRA and not self.extra_ready(now))
                or (skill == SHOT and (now >= self.s.abilities.until or self.s.abilities.leaving))):
            c.cancelled = True
            return
        if skill in (Q, V, EXTRA, SUPER):
            self.cancel_draw()
        if skill == Q:
            self.charging = root
            self.add(self.s.avatar_id, DRAW, 10.)
        elif skill == SUPER:
            # The stock server enters forms on CMD_START. It owns the timer,
            # replacement skill and final exit handshake.
            self.release(root, now)
        self.log(f'start skill={skill} cid={root}')

    def release(self, root, now):
        c = self.casts.get(root)
        if not c or c.cancelled or c.released is not None or not self.active():
            return
        skill = c.skill
        if ((skill == SHOT) != self.in_super or self.cds.get(skill, 0.) > now
                or (skill == EXTRA and not self.extra_ready(now))):
            c.cancelled = True
            return
        c.released = now
        a, me = self.s.abilities, self.s.avatar_id
        if skill != SHOT:
            slot = next(v for v in a.known['Slot_slotData'].values() if v['skillID'] == skill)
            rate = slot['rateData']['base']['rate']
            self.cds[skill] = now + slot['useEnergy'] / rate
        a.cast(skill, root)
        if skill == Q:
            self.cancel_draw()
        if skill in (V, EXTRA):
            # LAB: bank up to four stacks for a single stronger extra cast.
            # 1243 and 1222 have separate 12-second cooldowns.
            added = self.reserve if skill == EXTRA else 1
            if skill == EXTRA:
                self.reserve = 0
                self.remove(me, RESERVE)
            self.layers = min(8, (self.layers if self.has(me, ARMOR, now) else 0) + added)
            self.add(me, ARMOR, ARMOR_TIME, self.layers, 8)
            self.add(me, 2713, SPEED_TIME)
            self.buttons(now)
            note = '    V 可再次施放' if self.extra_ready(now) or self.cds.get(V, 0.) <= now else ''
            self.tip(f'念力装甲 ×{self.layers}    减伤 {1-self.guard():.0%}    3 秒{note}')
            self.log(f'armor layers={self.layers} guard={self.guard():.2f} skill={skill}')
        self.log(f'release skill={skill} cid={root} draw={now-c.start:.2f}')

    def event(self, command, d):
        """True consumes a skill start so that the normal code cannot double-charge it."""
        now, cid = time.monotonic(), d.get(1)
        if command == 1:
            skill = d.get(10)
            if skill in ABILITIES:
                self.start(skill, cid, now)
                return True
            if skill in LATENT:
                return True
        if command == 5 and cid in self.casts:
            if d.get(57) == 3:
                self.release(cid, now)
            elif d.get(57) in (4, 5) and self.casts[cid].released is None:
                self.casts[cid].cancelled = True
                if cid == self.charging:
                    self.cancel_draw()
            return True
        if command == 23:
            # Native Q reports its charge stage on 3521, independently of
            # the preparation animation length. Never trust an unbounded stage.
            for pair in d.get(203) or ():
                if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                    continue
                root, event = pair
                if event == 3521 and root in self.casts:
                    params = d.get(205, {})
                    arg = params.get(5) if isinstance(params, dict) else None
                    stage = arg.get('prepareStage') if isinstance(arg, dict) else None
                    if isinstance(stage, int):
                        self.casts[root].stage = max(0, min(stage, 3))
        if command == 2 and cid is not None:
            parent, spell = d.get(3), d.get(11)
            if spell in (709, 691, 698, 700, 987, 988):
                root = self.effects.get(parent, (parent,))[0]
                self.effects[cid] = (root, spell, now)
            elif 14 in d and spell is None:
                self.bullets.setdefault(cid, (now, set()))
        return False

    def gain(self, amount):
        old = self.energy
        self.energy = min(MAX_PASSIVE, self.energy + amount)
        if old != self.energy:
            self.sync(90, self.energy)
            self.log(f'energy {old}->{self.energy}')

    def contact(self, effect, target, hit):
        now = time.monotonic()
        if effect in self.bullets:
            _, seen = self.bullets[effect]
            if target in seen or not self.active():
                return True
            seen.add(target)
            return False
        if effect not in self.effects:
            return False
        root, spell, born = self.effects[effect]
        c = self.casts.get(root)
        if (not self.active() or not c or c.cancelled or c.released is None
                or target in c.targets or now - born > 5. or now - c.released > 6.):
            return True
        if c.skill == Q and spell == 691:
            base, place = Q_BASE * (1. + .25 * c.stage), 'activeSkill_1'
        elif (c.skill == SHOT and spell in (698, 700) and self.in_super
              and not self.s.abilities.leaving and now < self.s.abilities.until):
            base = SHOT_BASE * (1.5 if c.released - c.start >= 1.1 else 1.)
            place = 'superAbility'
        else:
            # Preview, invalid chain, client echo or native mastery spell.
            return True
        c.targets.add(target)
        s = self.s
        before = s.monsters.get(target, 0.)
        if before <= 0:
            return True
        s.damage(target, hit, base * s.combat.skilled(place), how=c.skill)
        after = s.monsters.get(target, 0.)
        if after >= before:
            return True
        if c.skill == Q:
            self.gain(GAIN_Q)
            if after > 0:
                self.add(target, MARK, MARK_TIME)
                self.add(target, 2061, MARK_TIME)
                self.add(target, 2093, MARK_TIME)
            self.tip(f'箭在弦上    猎杀标记 10 秒    能量 {self.energy}/400')
        elif after > 0:
            self.add(target, 1672, 4.)
            self.add(target, 1902, 1.)
        self.log(f'hit skill={c.skill} spell={spell} root={root} damage={before-after:.2f} hp={after:.2f}')
        return True

    def weapon(self, target, hit, amount, weak, weapon):
        s, now = self.s, time.monotonic()
        if not self.active() or self.in_super:
            return
        before = s.monsters.get(target, 0.)
        if before <= 0:
            return
        bow = weapon == 'aw11c01'
        if not bow:
            import combat
            bow = combat.table('WeaponData').get(weapon, {}).get('gunType') == 11
        mark = self.has(target, MARK, now)
        armored = self.has(s.avatar_id, ARMOR, now)
        s.damage(target, hit, amount * (1.15 if armored and bow else 1.), weak, how=weapon)
        after = s.monsters.get(target, 0.)
        if after >= before or not bow:
            return
        self.log(f'bow mark={int(mark)} weak={int(weak)} damage={before-after:.2f} hp={after:.2f}')
        empowered = self.energy >= MAX_PASSIVE
        if empowered:
            self.energy = 0
            self.sync(90, 0.)
            s.combat.heal(50.)
        else:
            self.gain(GAIN_BOW + (GAIN_MARKED if mark or weak else 0))
        if not (mark or empowered):
            return
        if mark and self.cds.get(EXTRA, 0.) <= now:
            if not self.has(s.avatar_id, RESERVE, now):
                self.reserve = 0
            self.reserve = min(4, self.reserve + 1)
            self.add(s.avatar_id, RESERVE, RESERVE_TIME, self.reserve, 4)
            self.buttons(now)
        if after > 0:
            bonus = (MASTERY_BASE if mark else 0.) + (150. if empowered else 0.)
            s.damage(target, hit, bonus, how=MASTERY if mark else PASSIVE)
            dealt = after - s.monsters.get(target, 0.)
            source = '人枪合一' if mark else '被动'
            self.log(f'bonus mastery={int(mark)} passive={int(empowered)} damage={dealt:.2f}')
            self.tip(f'{source} +{dealt:.0f}    能量 {self.energy}/400    装甲充能 {self.reserve}')

    def tick(self, now):
        if not self.active():
            if self.arm_at is not None or self.buffs or self.casts or self.bullets:
                self.reset()
            return
        s, me = self.s, self.s.avatar_id
        if self.arm_at is None:
            self.arm_at = now + 1.4
        if not self.contexts and now >= self.arm_at and self.visible(me):
            skills = s.abilities.known.get('SkillLite_skillData', {})
            if PASSIVE in skills:
                for key in LATENT:
                    cid = self.contexts[key] = self.cid()
                    skills[key]['cid'] = cid
                    s.abilities.set('SkillLite_skillData', key, 'cid', value=cid)
                self.sync(90, self.energy)
                self.log('ready slots=90,95,91,92,93 mastery=1867')
        for (owner, buff), (_, expires) in list(self.buffs.items()):
            if now >= expires or (owner != me and s.monsters.get(owner, 0.) <= 0):
                self.remove(owner, buff)
                if buff == ARMOR:
                    self.layers = 0
                elif buff == RESERVE:
                    self.reserve = 0
        self.buttons(now)
        if now >= self.next_sweep:
            self.next_sweep = now + 2.
            for mapping, age in ((self.casts, lambda c: c.start),
                                 (self.effects, lambda e: e[2]), (self.bullets, lambda b: b[0])):
                for key, record in list(mapping.items()):
                    if now - age(record) > 30.:
                        del mapping[key]
