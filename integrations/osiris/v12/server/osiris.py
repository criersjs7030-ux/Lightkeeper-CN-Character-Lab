"""Isolated CN 113 adapter. Slot numbers/skill IDs are from the supplied data.

The 10 s input window, 40 point cost, regeneration schedule and effect amounts
are local PvE estimates. The client's skill and projectile reports own timing.
"""
import math
import os
import time

from h113_values import combat_row
from osiris_effects import FIRE, OsirisEffects
from osiris_native import OsirisNative
from osiris_tips import catalogue
from phoenix_radius import Radius
from summons import Contracts, Source

PASSIVE, MASTERY, SUPER = 813, 824, 171
INITIAL, COST, REGEN, CHOICE_TIME = 200., 40., 5., 10.
COLUMNS = {0: (1841, 1848), 1841: (1842, 1845), 1848: (1849, 1851)}
BRANCHES = (1842, 1845, 1849, 1851)
BUTTONS = COLUMNS[0] + BRANCHES
TRAITS = (912, 902, 904)
SOLAR = BUTTONS + (PASSIVE, MASTERY) + TRAITS
ATTACKS = (2203, 2204, 2207, 2208)


class Osiris(OsirisEffects, OsirisNative):
    def __init__(self, session):
        self.s = session
        self.radius = Radius(self)
        language = os.environ.get("DRGATE_OSIRIS_TIPS", "en")
        self.chinese = language == "zh"
        self.prompts = catalogue(language)
        self.quiet_tips = language == "off"
        self.mode = self.passive_cid = 0
        self.reset()

    # stat_tuning: h113. Read the real owner, never the borrowed UI card.
    def pve(self, skill):
        return combat_row(self.s, skill)

    def ready(self):
        return getattr(self.s, 'avatar_id', None) in getattr(self.s, 'guids', {})

    def active(self):
        s = self.s
        return s.characters.role == 'h113' and s.arrived and not s.beginner and not s.combat.dead

    def super_on(self):
        form = self.s.abilities.form
        return bool(form and form.get('skillID') == SUPER)

    def reset(self):
        if self.mode:
            self.switch(0)
        if self.passive_cid:
            self.context(0)
        self.mode, self.deadline = 0, 0.
        self.energy, self.stacks = INITIAL, 0
        self.regen_at = self.arm_at = None
        self.passive_cid = self.fx_number = 0
        self.started, self.effects, self.bullets, self.shots = {}, {}, {}, {}
        self.fired, self.pending_swords, self.released = {}, {}, set()
        self.sword_sources, self.emitted = {}, set()
        self.sweep_at = 0.
        self.clear_native()
        self.reset_effects()
        self.contracts = Contracts(self)

    def context(self, cid):
        a = self.s.abilities
        entry = a.known.get('SkillLite_skillData', {}).get(PASSIVE)
        if entry is None:
            return
        if self.ready():
            a.set('SkillLite_skillData', PASSIVE, 'cid', value=cid)
        entry['cid'] = self.passive_cid = cid
        for skill in (MASTERY, *TRAITS):
            record = a.known['SkillLite_skillData'].get(skill)
            if record is not None:
                extra = 11300000 + 2 * next(self.s.combat.numbers) if cid else 0
                record['cid'] = extra
                if self.ready():
                    a.set('SkillLite_skillData', skill, 'cid', value=extra)
        self.s.log(f'h113 passive native={bool(cid)} slots=90,95,91,92,93')

    def loadout(self, data):
        skills = data['SkillLite_skillData']
        skills[PASSIVE]['cid'] = self.passive_cid
        for skill in (MASTERY, *TRAITS):
            skills[skill]['cid'] = self.s.abilities.known.get('SkillLite_skillData', {}).get(skill, {}).get('cid', 0)
        data['Slot_slotData'][90]['curEnergy'] = self.energy
        data['Slot_slotData'][95]['curEnergy'] = self.stacks * 10.
        bindings = dict(zip(COLUMNS[self.mode], (10, 9)))
        for skill in BUTTONS:
            skills[skill]['button'] = bindings.get(skill, 0)

    def text(self, key, **fields):
        return self.prompts[key].format(**fields)

    def tip(self, text):
        if not self.quiet_tips and self.ready():
            self.s.entity_call('ShowTips', text, eid=self.s.avatar_id)

    def switch(self, mode):
        # Unbind both old buttons before binding the replacement pair. Keep
        # other slots (especially the firearm and jump) unchanged.
        a = self.s.abilities
        data = a.known.get('SkillLite_skillData', {})
        bindings = dict(zip(COLUMNS[mode], (10, 9)))
        for skill in (*[k for k in BUTTONS if k not in bindings], *bindings):
            value = bindings.get(skill, 0)
            if skill in data and data[skill]['button'] != value:
                data[skill]['button'] = value
                if self.ready():
                    a.set('SkillLite_skillData', skill, 'button', value=value)
        self.mode = mode
        self.deadline = time.monotonic() + CHOICE_TIME if mode else 0.
        if self.ready():
            self.s.entity_call('Slot.UpdateSlot', [50,51,52,53,54,55], True, eid=self.s.avatar_id)
        self.s.log(f'h113 buttons mode={mode} Q={COLUMNS[mode][0]} V={COLUMNS[mode][1]}')

    def sync_slot(self, slot, value):
        a = self.s.abilities
        record = a.known.get('Slot_slotData', {}).get(slot)
        if record:
            record['curEnergy'] = float(value)
            a.charge({'FireType': slot}, value)

    def sync_stacks(self):
        self.sync_slot(95, self.stacks * 10.)

    def change(self, delta, source, now):
        old = self.energy
        self.energy = max(0., min(INITIAL, old + delta))
        if self.energy != old:
            if delta < 0:
                self.regen_at = now + 1.
            self.sync_slot(90, self.energy)
            self.s.log(f'h113 solar {source} {old:g}->{self.energy:g}')

    def resolve(self, skill, cid):
        if skill not in BUTTONS + ATTACKS + (SUPER,):
            return skill
        if not self.active() or cid in self.started:
            return None
        if self.super_on():
            return skill if skill in ATTACKS else None
        if skill in ATTACKS:
            return None
        if skill == SUPER:
            return SUPER
        if self.mode and time.monotonic() >= self.deadline:
            self.switch(0)
        if self.mode and skill in COLUMNS[0]:
            # A build may send the initial skill until its UI has refreshed.
            skill = COLUMNS[self.mode][COLUMNS[0].index(skill)]
        if skill not in COLUMNS[self.mode]:
            return None
        if self.energy < COST:
            self.tip(self.text("empty"))
            return None
        return skill

    def enter(self):
        if self.mode:
            self.switch(0)
        self.buff(self.s.avatar_id, 3125, -1.)
        self.super_enter(time.monotonic())
        self.tip(self.text("super"))
        self.s.log('h113 transform=100 enter')

    def leave(self):
        self.pending_swords.clear()
        self.super_leave(time.monotonic())
        self.unbuff(self.s.avatar_id, 3125)
        self.s.log('h113 transform=100 exit')

    def release(self, root, now):
        if root in self.released or root not in self.started:
            return
        skill, stamp = self.started[root]
        self.released.add(root)
        if skill in BUTTONS:
            if self.super_on() or skill not in COLUMNS[self.mode]:
                return
            if skill in COLUMNS[0]:
                self.switch(skill)
                self.prime_traits(now)
                self.tip(self.text(skill, wisdom=self.wisdom))
            else:
                self.switch(0)
                if self.energy < COST:
                    return
                self.change(-COST, 'branch', now)
                self.contracts.cast(now)
                self.cast_effect(skill, root, now)
                if skill == 1849:
                    self.tip(self.text(skill, health=self._support_note))
                else:
                    self.tip(self.text(skill, energy=self.energy, stacks=self.stacks))
        elif skill in ATTACKS and self.super_on():
            if skill == 2203:
                self.pending_swords[root] = now + .35
            else:
                self.cast_effect(skill, root, now)
        else:
            return
        self.s.log(f'h113 release skill={skill} cid={root}')

    def event(self, command, d):
        if command == 3:
            self.radius.observe(d)
            return
        if command not in (1, 2, 5, 11) or not isinstance(d, dict) or not self.active():
            return
        cid, now = d.get(1), time.monotonic()
        if cid is None:
            return
        if command == 11:
            spell, root = self.effects.get(cid, (None, None))
            if spell == 982 and self._phoenix.get(root, {}).get('cid') == cid:
                self.finish_phoenix(root, 'client')
        elif command == 1 and d.get(10) in BUTTONS + ATTACKS + (SUPER,):
            self.started.setdefault(cid, (d[10], now))
        elif command == 5 and d.get(57) == 3:
            if cid in self.started:
                self.release(cid, now)
            elif 210 in d:
                self.shots[cid] = now
        elif command == 2:
            parent, spell = d.get(3), d.get(11)
            if spell is None and 14 in d and parent in self.shots:
                self.bullets[cid] = now
                return
            if cid in self.effects:
                return
            root = self.effects[parent][1] if parent in self.effects else parent
            if root not in self.started:
                return
            skill = self.started[root][0]
            self.effects[cid] = (spell, root)
            if skill in ATTACKS and not self.super_on():
                return
            if skill in BRANCHES + ATTACKS and spell is not None:
                self.release(root, now)
            if skill == FIRE and spell == 982 and root in self._phoenix:
                bird = self._phoenix[root]
                if bird['cid'] is None:
                    bird['cid'] = cid
                    bird['source'] = Source(self.s.avatar_id, 'h113', root, cid, FIRE)
            if skill == 1845 and spell == 1018:
                self.flare_path(root, d, now)
            if parent in self.sword_sources:
                self.sword_sources[cid] = self.sword_sources[parent]
            if skill == 2203 and spell in (1178, 1181):
                self.pending_swords.pop(root, None)
                # A late native projectile reuses a fallback already emitted.
                sword = root if root in self.emitted else cid
                self.sword_sources[cid] = sword
                if spell == 1181:
                    self.sword_phase(sword, 3)
                if sword != root:
                    self.cast_effect(2203, sword, now)
                self.s.log(f'h113 sword spell={spell} root={root} strike={sword}')

    def hit(self, cid, target, hit):
        # A confirmed gun hit can also be repeated by the client. Consume
        # that duplicate before the generic weapon damage path sees it.
        if (cid, target) in self.fired:
            return True
        if cid not in self.effects:
            return False
        spell, root = self.effects[cid]
        skill = self.started[root][0]
        if not self.active() or (skill in ATTACKS and not self.super_on()):
            return True
        # FindTarget and preview reports must never damage an enemy.
        valid = {1842: (982,), 1845: (1018,), 1849: (1041,511), 1851: (512,),
                 2203: (1177,1178,1180,1181)}
        if skill in valid and spell in valid[skill] and root in self.released:
            if skill == FIRE and self._phoenix.get(root, {}).get('cid') != cid:
                return True
            self.effect_hit(skill, self.sword_sources.get(cid, root), target, hit, time.monotonic())
        return True

    def gun_hit(self, cid, target):
        if not self.active() or self.super_on() or cid not in self.bullets or (cid,target) in self.fired:
            return False
        self.fired[cid,target] = time.monotonic()
        return True

    def tick(self, now):
        if not self.active():
            if self.arm_at is not None or self.started or self.shots or self.mode or self.stacks:
                self.reset()
            return
        if self.arm_at is None:
            self.arm_at = now + 1.4
            self.regen_at = now + 1.
            self.sync_slot(90, self.energy)
            self.sync_stacks()
        if not self.passive_cid and self.ready() and now >= self.arm_at:
            self.context(11300000 + 2 * next(self.s.combat.numbers))
            self.sync_slot(90, self.energy)
            self.tip(self.text("welcome"))
            self.arm_at = now + 4.
        if now >= self.regen_at:
            self.regen_at = now + 1.
            self.change(REGEN, 'regen', now)
        if self.mode and now >= self.deadline:
            self.switch(0)
            self.tip(self.text("expired"))
        for root, deadline in list(self.pending_swords.items()):
            if now >= deadline:
                del self.pending_swords[root]
                if self.super_on():
                    self.emitted.add(root)
                    self.cast_effect(2203, root, now)
        self.tick_effects(now)
        if now < self.sweep_at:
            return
        self.sweep_at = now + 3.
        for cache in (self.shots, self.bullets, self.fired):
            for key, stamp in list(cache.items()):
                if now - stamp > 12.:
                    del cache[key]
        self.started = {key:v for key,v in self.started.items() if now - v[1] <= 45.}
        self.released.intersection_update(self.started)
        self.emitted.intersection_update(self.started)
        self.effects = {key:v for key,v in self.effects.items() if v[1] in self.started}
        self.sword_sources = {key:v for key,v in self.sword_sources.items() if key in self.effects}

    def damage(self, target, hit, base, skill, weak=False, *, summon=None):
        s = self.s
        before = s.monsters.get(target, 0)
        if before <= 0 or target not in s.places:
            return False
        enemy = s.enemies.find(target)
        if not enemy or enemy.immune or s.guarded(target):
            return False
        hit = hit or {}
        pos = hit.get(27)
        if not (isinstance(pos, (tuple,list)) and len(pos)==3 and
                all(isinstance(x,(int,float)) and math.isfinite(x) for x in pos)):
            x,y,z = s.places[target]
            pos = [x,y+1.,z]
        place = 'superAbility' if skill in ATTACKS else s.abilities.place(skill)
        s.damage(target, {**hit, 27:list(pos)}, base * s.combat.skilled(place), weak=weak, how=skill, summon=summon)
        after = s.monsters.get(target,0)
        if before > after:
            s.log(f'h113 damage skill={skill} lost={before-after:.2f} hp={after:.2f}')
            return True
        return False

    def neighbors(self, target, radius):
        s = self.s
        origin = s.places.get(target)
        if origin is None:
            return []
        candidates = []
        for eid, pos in list(s.places.items()):
            if eid == target or s.monsters.get(eid,0) <= 0:
                continue
            d = math.dist(pos, origin)
            if d <= radius:
                enemy = s.enemies.find(eid)
                if enemy and not enemy.immune and not s.guarded(eid):
                    candidates.append((d,eid))
        return [eid for _,eid in sorted(candidates)]

    def fx(self, name, pos, life, scale=1., key=None):
        if not self.ready() or pos is None:
            return
        if key is None:
            self.fx_number = (self.fx_number + 1) % 32
            key = f'h113_fx_{self.fx_number}'
        x,y,z = pos
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key, name, [float(x),float(y)+.85,float(z)],
                           [0.,0.,0.], float(life), [float(scale)]*3, eid=self.s.avatar_id)
