"""M10 trial. The client supplies weapon geometry, animation, aim and collision.
Damage, enemy shield behavior and charge gains are local estimates.
"""
import os
import time

BOSS = "M10_Cabal_Centurion_BFG_Boss_Stage2"
PARRY = {"MS_Centurion_M10_04", "MS_Centurion_M10_05"}
EFFECTS = {537: 3123, 102: 3121, 103: 3122, 362: 547, 365: 547, 366: 547, 378: 487}
POWER = {537: 128., 102: 1080., 103: 1460., 362: 47.}
DEBUG = os.getenv("DRGATE_LOG_ARG") == "32000"


class RedWolf:
    def __init__(self, abilities):
        self.a = abilities
        self.s = abilities.session
        self.reset()

    def reset(self):
        for owner, buff in list(getattr(self, 'buffs', {})):
            self.remove(owner, buff)
        self.buffs, self.contexts, self.casts, self.effects = {}, {}, {}, {}
        self.arm_at = None
        self.melee = False
        self.guard_until = self.dash_at = 0.
        self.guards, self.energy = 300., 100.
        self.gauge_at = time.monotonic()
        self.counter_until = 0.
        self.success = False

    def buttons(self):
        return {3123: 4, 487: 10, 547: -1, 927: -1, 554: -1, 567: -1, 3120: 12}

    def configure(self, data):
        if 3120 not in data['SkillLite_skillData']:
            return
        for k, v in self.contexts.items():
            data['SkillLite_skillData'][k]['cid'] = v
        slots = data['Slot_slotData']
        slots[74]['rateData']['base']['rate'] = 100. / 7.5
        slots[74]['curEnergy'] = self.guards
        slots[52]['curEnergy'] = self.energy
        slots[52]['rateData']['base']['rate'] = 0.
        self.log('configure h30801')

    def charge(self, slot, value):
        state = self.a.known["Slot_slotData"].get(slot)
        if state:
            state.update(curEnergy=float(value), refreshTime=time.time())
        self.a.charge({'FireType': slot}, value)

    def fill(self, value):
        if not self.melee and self.energy < 100.:
            self.energy = min(100., self.energy + value)
            self.charge(52, self.energy)
            if self.energy == 100.:
                self.log("super ready")

    def ranged(self):
        for b in (192, 726):
            self.add(self.s.avatar_id, b, 3600.)
        self.log('mode range')

    def begin(self, skill, now):
        import combat
        me = self.s.avatar_id
        if skill == 3120:
            if self.melee or self.a.form or self.energy < 100:
                return False
            form = combat.table("SkillLiteTransformData")["Data"]["10021"]
            self.melee = True
            self.energy = self.guard_until = self.dash_at = 0.
            self.charge(52, 0.)
            for b in (192, 726, 718):
                self.remove(me, b)
            # Passive 554 swaps the visibility of o3949 against the o3950 array.
            # Inserting another sword in the temporary slot breaks re-entry.
            self.add(me, 675, float(form['keepEnergy']))
            self.a.enter(form)
            self.log('mode sword')
        elif skill == 487:
            if self.melee or self.guards < 99.99 or now < self.guard_until:
                return False
            self.guards = max(0., self.guards - 100.)
            self.charge(74, self.guards)
            self.guard_until, self.success = now + 1.2, False
            self.add(me, 718, 1.2)
            self.log(f"guard {self.guards:.1f}")
        elif skill == 3122:
            if not self.melee or now + .04 < self.dash_at:
                return False
            self.dash_at = now + 5.5
            self.charge(51, 0.)
        elif skill == 547:
            if now >= self.counter_until:
                return False
            self.counter_until = 0.
            return True
        elif skill in (3121, 3123):
            return self.melee == (skill == 3121)
        return True

    def finish(self):
        if not self.melee:
            return
        self.melee = False
        self.remove(self.s.avatar_id, 675)
        # Abilities.leave removed slot 10, shared with the native passive.
        base = self.a.known["Slot_slotData"][10]
        self.a.set("Slot_slotData", 10, value={**base, "refreshTime": time.time()})
        self.charge(52, self.energy)
        self.ranged()

    def event(self, command, data):
        import prologue
        if DEBUG:
            self.log(f"event {command} {str(data)[:560]}")
        now, cid = time.monotonic(), data.get(1)
        if not isinstance(cid, int):
            return False
        if command == 1 and (skill := data.get(10)) in (3120, 3121, 3122, 3123, 487, 547):
            if cid not in self.casts:
                self.casts[cid] = (skill, now, self.begin(skill, now))
            return True
        if command == 2 and (spell := data.get(11)) in EFFECTS:
            # 547 launches 366, which spawns 365 projectiles, whose
            # impacts create 362. Child events can arrive after CMD_END.
            parent = data.get(3)
            if spell in (365, 362):
                source = self.effects.get(parent)
                active = source and source[0] == {365: 366, 362: 365}[spell] and source[3]
            else:
                cast = self.casts.get(parent)
                active = cast and cast[0] == EFFECTS[spell] and cast[2]
            self.effects.setdefault(cid, [spell, now, {}, bool(active), False])
            return True
        if command == 3:
            # A beam emits many independent spell contexts. A held sword uses
            # a single context for multiple strokes and can cleave several foes.
            if cid in self.effects:
                spell, start, seen, active, ended = self.effects[cid]
                if active and not ended and spell in POWER and (spell not in (102, 103) or self.melee):
                    for hit in prologue.hits_in(data):
                        target = hit[21].encode()
                        target = getattr(self.s, 'parts', {}).get(target, (target,))[0]
                        if target in seen and (spell != 102 or now - seen[target] < .2):
                            continue
                        seen[target] = now
                        if self.damage(target, hit, spell) and spell == 537:
                            self.fill(8.)
            return True
        if command == 11 and cid in self.effects:
            self.effects[cid][4] = True
            return True
        return False

    def damage(self, target, hit, spell):
        skill = EFFECTS[spell]
        # Pinned Prologue.damage mutates the HP map and has no return value.
        before = self.s.monsters.get(target, 0.)
        self.s.damage(target, hit, POWER[spell], how=skill)
        if before > self.s.monsters.get(target, 0.):
            if DEBUG:
                self.log(f'hit skill={skill} spell={spell} hp={self.s.monsters.get(target, 0):.0f}')
            return True
        return False

    def defend(self, enemy, skill, now):
        if DEBUG:
            self.log(f'incoming {skill} guard={now < self.guard_until}')
        if self.melee or now >= self.guard_until or skill not in PARRY or enemy.prefab_id != BOSS:
            return False
        if not self.success:
            self.success = True
            self.fill(100.)
            self.add(self.s.avatar_id, 2322, .85)
            self.counter_until = now + 1.25
            self.log(f'parry {skill}')
        return True

    def tick(self, now):
        s = self.s
        if not s.settled or not s.arrived or not getattr(s, 'characters', None):
            return
        if s.characters.role != 'h30801':
            return
        self.guards = min(300., self.guards + max(0., now - self.gauge_at) * 100. / 7.5)
        self.gauge_at = now
        if self.arm_at is None:
            self.arm_at = now + .45
        if now > self.arm_at and not self.contexts and self.visible(s.avatar_id):
            for key in (554, 567):
                cid = self.contexts[key] = self.cid()
                self.a.known['SkillLite_skillData'][key]['cid'] = cid
                self.a.set('SkillLite_skillData', key, 'cid', value=cid)
            self.arm_at = now + .45
            self.log('passive active')
        for (owner, buff), (_, expiry) in list(self.buffs.items()):
            if now >= expiry and buff != 675:
                self.remove(owner, buff)
        if self.melee and self.a.form and s.combat.dead:
            self.a.leave()
        if self.melee and not self.a.form:
            self.finish()
        if now > self.arm_at and not self.melee and (s.avatar_id, 192) not in self.buffs and self.visible(s.avatar_id):
            self.ranged()
        if now < getattr(self, 'prune_at', 0.):
            return
        self.prune_at = now + 4.
        for cache in (self.casts, self.effects):
            for k, value in list(cache.items()):
                if now - value[1] > (12. if cache is self.effects and value[4] else 120.):
                    del cache[k]

    def visible(self, owner):
        return owner in getattr(self.s, 'guids', {}) and self.s.avatar_id in self.s.guids

    def log(self, line):
        self.s.log('M10 ' + line)

    def cid(self):
        return 30801000 + 2 * next(self.s.combat.numbers)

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
