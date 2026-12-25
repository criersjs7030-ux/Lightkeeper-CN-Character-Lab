"""CN 111 local PvE. See research111 and the four static client modules.

Confirmed conditions: 2513 energy >=3, 5746 >10 at 0.5s, trait 508 >=100,
5722 every 5 hits, 5763 checks ten stacks, 1322 radius 6. Authority,
damage, gain/spend, stack deltas, transitions and presentation are estimates.
"""
import math
import time

SHAPE, CREATE, RECALL, DETONATE = 2513, 2705, 2708, 584
SHAPE_SPELLS = (1328, 1329)
SEEK, PROJECTILE = 1318, 1317
SHAPE_TICK, SHAPE_TICKS, SHAPE_INTERVAL = 45.0, 4, 0.3
SHAPE_RADIUS, SHAPE_HEIGHT = 5.0, 2.5
PROJECTILE_DAMAGE = 90.0
REPAIR_TICK, REPAIR_TICKS, MAX_STACKS = 35.0, 5, 5
INVADE_SECONDS, INVADE_CAP, MOVE_FACTOR = 8., 10, .8
START_NOURISH, REGEN, DRAIN = 50., 5., 10.
SHAPE_COST, SHAPE_GAIN, ASSIST_COST = 3., 7., 5.
FIELD_SECONDS, ASSIST_DAMAGE, BOUNCE_RANGE = 24., 40., 9.
# Give the locally spawned proxy time to load its skeleton before attaching FX.
MARKER_DELAY = .35
LAYERS, MASTERY_BASE, MASTERY_PER_LAYER = 2, 48., 5.
FLOWER_RADIUS, FLOWER_DAMAGE, DEATH_DAMAGE = 6., 180., 65.
ACTIVE, RESTLESS, OVERLOAD = 3378, 3379, 3380


class Antonio:
    def __init__(self, session):
        self.s = session
        self.buff = None
        self.construct = None
        self.serial = 0
        self.reset()

    def reset(self):
        if getattr(self, 'passive_cid', None) and self.ready():
            self.set_passive_context(0)
        self.passive_cid, self.arm_at = 0, None
        self.stop_repair()
        self.recall()
        self.invasion = {}
        self.effects = {}
        self.pulses = {}
        self.pending = {}
        self.started = {}
        self.seen = set()
        self.gun_roots, self.bullets, self.fired = {}, {}, {}
        self.hits = {}
        self.energy, self.state = START_NOURISH, ACTIVE
        self.regen_at = self.drain_at = self.sync_at = None
        self.assist_at, self.last_energy = 0., None
        self.regen_after = 0.
        self.visual, self.fx_number = None, 0
        self.trait508 = True  # The local 111 loadout has speciality_1 = 508.

    def active(self):
        s = self.s
        return s.characters.role == 'h111' and s.arrived and not s.beginner and not s.combat.dead

    def super_on(self):
        form = self.s.abilities.form
        return bool(form and form.get('skillID') == 520)

    def allow(self, skill):
        if skill not in (SHAPE, CREATE, RECALL, DETONATE, 520):
            return True
        if not self.active():
            return False
        if skill == DETONATE:
            return self.super_on()
        if self.super_on():
            return False
        if skill == RECALL and self.construct is None:
            return False
        if skill == SHAPE and self.energy < 3:
            self.s.log('h111 shape blocked energy<3')
            self.sync_energy()
            return False
        return True

    def button_skill(self, skill, cid):
        # Some builds still report the original button after a swap.
        # Select the action once, at input time, before charging any slot.
        if skill in (CREATE, RECALL) and cid in self.started:
            return None
        if skill == CREATE and self.construct is not None and not self.super_on():
            return RECALL
        return skill

    def construct_button(self, deployed):
        a = self.s.abilities
        data = a.known.get('SkillLite_skillData', {})
        if CREATE not in data or RECALL not in data:
            return
        old, new = (CREATE, RECALL) if deployed else (RECALL, CREATE)
        for skill, button in ((old, 0), (new, a.own[CREATE])):
            if data[skill]['button'] != button:
                data[skill]['button'] = button
                if self.ready():
                    a.set('SkillLite_skillData', skill, 'button', value=button)
        if self.ready():
            self.s.entity_call('Slot.UpdateSlot', [51, 52], True, eid=self.s.avatar_id)
        self.s.log(f'h111 construct button={new}')

    def sync_energy(self):
        # Slot 90 has a zero base rate. Always drive it from a single clock here.
        if self.last_energy == self.energy:
            return
        self.s.abilities.charge({'FireType': 90}, self.energy)
        self.last_energy = self.energy

    def set_passive_context(self, cid):
        # SkillLiteComponent._OnSkillDataValueChanged starts the native passive
        # on a 0 -> nonzero cid transition. Slot.UpdateSlot alone can't start it.
        abilities = self.s.abilities
        entry = abilities.known.get('SkillLite_skillData', {}).get(2565)
        if not entry or entry.get('skillID') != 2565:
            return
        abilities.set('SkillLite_skillData', 2565, 'cid', value=cid)
        entry['cid'] = self.passive_cid = cid
        self.s.log(f'h111 passive native={bool(cid)} skill=2565 slot=90')

    def change(self, delta, source, now):
        before, old = self.energy, self.state
        if old == OVERLOAD and delta > 0:
            return
        self.energy = max(0., min(150., self.energy + delta))
        if old == OVERLOAD and self.energy >= 100:
            self.state = OVERLOAD
        elif self.energy >= 150:
            self.state, self.drain_at = OVERLOAD, now + 1.
        else:
            self.state = RESTLESS if self.energy >= 100 else ACTIVE if self.energy >= 50 else 0
            self.drain_at = None
        if old != self.state:
            self.s.log(f'h111 state {old}->{self.state} energy={self.energy:.2f}')
            if self.state == OVERLOAD:
                self.fx('e111a2_explode', self.s.position, .8, .65)
        if before != self.energy:
            self.s.log(f'h111 nourish {source} {before:.2f}->{self.energy:.2f}')
            self.sync_energy()

    def power_tick(self, now):
        if self.regen_at is None:
            self.arm_at = now + 1.4
            self.regen_at = now + 1.
            self.sync_energy()
        if not self.passive_cid and self.ready() and now >= self.arm_at:
            # Use a separate range from the client's short-lived shot ids.
            self.set_passive_context(11100000 + 2 * next(self.s.combat.numbers))
            self.arm_at = now + 2.
            self.last_energy = None
            self.sync_energy()
        if self.state == OVERLOAD and self.drain_at is not None and now >= self.drain_at:
            self.drain_at = now + 1.
            player = self.s.combat
            if player.life:
                hp, shield = player.life['hp'], player.life['shield']
                # The client computes a cap, but not the final damage. Keep at least 1 HP.
                loss = min(max(0., .1 * (hp + shield) - 1.), max(0., hp + shield - 1.))
                if loss > 0:
                    player.hurt = now
                    player.show(shield=max(0., shield - loss), hp=max(1., hp - max(0., loss - shield)))
                    self.s.log(f'h111 overload loss={loss:.2f}')
            self.regen_at = now + 1.
            self.change(-DRAIN, 'overload', now)
        elif now >= max(self.regen_at, self.regen_after):
            self.regen_at = now + 1.
            if self.energy < 100 and self.state != OVERLOAD:
                self.change(min(100. - self.energy, REGEN), 'regen', now)

    def event(self, command, d):
        # CMD_START, CMD_SKILL (phase 3 = release), CMD_EFFECT.
        if command not in (1, 2, 3, 5) or not isinstance(d, dict):
            return
        cid = d.get(1)
        if cid is None or not self.active():
            return
        now = time.monotonic()
        if command == 5 and 210 in d and d.get(57) == 3:
            self.gun_roots[cid] = now
        if command == 2 and 14 in d and 11 not in d and d.get(3) in self.gun_roots:
            self.bullets[cid] = now
        if command == 1 and d.get(10) in (SHAPE, CREATE, RECALL, DETONATE):
            if d[10] == DETONATE and (not self.s.abilities.form or self.s.abilities.form['skillID'] != 520):
                return
            self.started.setdefault(cid, (d[10], now))
        elif command == 5 and d.get(57) == 3 and cid in self.started:
            skill, _ = self.started[cid]
            if skill in (CREATE, RECALL) and (cid, None) not in self.seen:
                self.seen.add((cid, None))
                if skill == CREATE:
                    if self.construct is None and not self.super_on():
                        self.deploy(now)
                else:
                    if not self.super_on() and self.construct is not None and self.construct <= self.started[cid][1]:
                        self.recall('manual')
        elif command == 2:
            parent, spell = d.get(3), d.get(11)
            root = self.effects.get(parent, (None, parent))[1]
            skill = self.started.get(root, (None,))[0]
            if skill == DETONATE and not (self.s.abilities.form and self.s.abilities.form['skillID'] == 520):
                return  # No new launches on a past cast. In-flight impacts are still handled.
            if ((skill == SHAPE and spell in SHAPE_SPELLS) or
                    (skill == DETONATE and spell in (SEEK, PROJECTILE))):
                self.effects[cid] = spell, root
                if spell in SHAPE_SPELLS and (root, 'repair') not in self.seen:
                    # Buff 3363 Heal belongs to 2513. In solo the ally is the player.
                    self.seen.add((root, 'repair'))
                    self.change(-SHAPE_COST, 'shape_cast', now)
                    self.repair(now)
        elif command == 3 and cid in self.effects:
            spell, root = self.effects[cid]
            if spell in SHAPE_SPELLS and (root, 'resolved') not in self.seen:
                if d.get(16):
                    self.pending.pop(root, None)
                    self.seen.add((root, 'resolved'))
                elif d.get(16) == [] and self.s.position is not None:
                    # Wait for both native tests and prefer any real targets.
                    _, _, received = self.pending.setdefault(root, (now + .18, tuple(self.s.position), set()))
                    received.add(spell)

    def nearby(self, root, origin):
        s = self.s
        for target, pos in list(s.places.items()):
            if s.monsters.get(target, 0) <= 0 or abs(pos[1] - origin[1]) > SHAPE_HEIGHT:
                continue
            if math.dist(origin, pos) <= SHAPE_RADIUS and s.enemies.find(target):
                self.shape(root, target, {})

    def shape(self, root, target, hit):
        if (root, target) in self.seen:
            return
        self.seen.add((root, target))
        if not self.damage(target, hit, SHAPE_TICK, SHAPE):
            return
        self.change(SHAPE_GAIN, 'shape_hit', time.monotonic())
        self.fx('e111a1_boom', self.s.places.get(target), .55, .65)
        self.pulses[target] = (time.monotonic() + SHAPE_INTERVAL, SHAPE_TICKS - 1)

    def hit(self, cid, target, hit):
        """Return true for handled reports, including targeting and duplicates."""
        if cid not in self.effects:
            return False
        spell, root = self.effects[cid]
        if spell == SEEK or not self.active():
            return True
        key = (cid if spell == PROJECTILE else root, target)
        if key in self.seen or self.s.monsters.get(target, 0) <= 0:
            return True
        if spell == PROJECTILE:
            self.seen.add(key)
            if self.damage(target, hit, PROJECTILE_DAMAGE, DETONATE):
                if self.s.monsters.get(target,0) <= 0:
                    self.death_bloom(target)
                else:
                    now = time.monotonic()
                    self.mark(target, now)
                    self.flower(target, now)
        else:
            self.shape(root, target, hit)
        return True

    def damage(self, target, hit, base, skill):
        s = self.s
        before = s.monsters.get(target, 0)
        if before <= 0:
            return
        pos = hit.get(27)
        if not (isinstance(pos, (tuple, list)) and len(pos) == 3 and
                all(isinstance(x, (int, float)) and math.isfinite(x) for x in pos)):
            if target not in s.places:
                return
            x, y, z = s.places[target]
            pos = [x, y + 1.0, z]
        place = {DETONATE:'superAbility', 520:'superAbility', CREATE:'activeSkill_2', SHAPE:'activeSkill_1', 507:None}[skill]
        s.damage(target, {**hit, 27: list(pos)}, base * s.combat.skilled(place), how=skill)
        after = s.monsters.get(target, 0)
        if before > after:
            s.log(f'h111 damage skill={skill} lost={before-after:.2f} hp={after:.2f}')
            return True
        return False

    def ready(self):
        return self.s.avatar_id in getattr(self.s, 'guids', {})

    def fx(self, name, pos, life, scale=1., key=None):
        if pos is None or not self.ready():
            return
        if key is None:
            self.fx_number = (self.fx_number + 1) % 12
            key = 'h111_fx_' + str(self.fx_number)
        x, y, z = pos
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key, name, [float(x), float(y)+.85, float(z)],
                           [0., 0., 0.], float(life), [float(scale)]*3, eid=self.s.avatar_id)

    def marker(self):
        self.marker_at = None
        if self.ready() and self.visual in self.s.guids:
            self.s.entity_call('SFX.PlayEffectCharIDByServer', self.effect_key,
                               'e111a1_nectarBall' if self.ordinary else 'e111s1_flowers',
                               eid=self.visual)

    def deploy(self, now, super_mode=False):
        s = self.s
        if s.position is None:
            return
        self.construct = now
        self.serial += 1
        self.effect_key = f'h111_construct_{self.serial}'
        self.ordinary = not super_mode
        self.marker_at = now + MARKER_DELAY
        self.expiry = float('inf') if super_mode else now + FIELD_SECONDS
        self.assist_at = now
        x,y,z = s.position
        # Present an existing local Ghost next to the player. It is a visual proxy,
        # never registered as a monster, a target, or a source of damage.
        yaw = s.yaw
        # Keep n2430 at the verified scale (smaller radii fail its CharCtrl).
        # Place it ahead and off the reticle so its glow does not cover the target.
        self.origin = [x + 3.25*math.sin(yaw) + 1.68*math.cos(yaw), y + .48,
                       z + 3.25*math.cos(yaw) - 1.68*math.sin(yaw)]
        if self.ready():
            self.visual = s.create_person('n2430', list(self.origin), math.degrees(yaw),
                                          scale=1.6, idleAnim='ghost_dialog_idle', Interact_cfgs=[],
                                          name='', npcNickName='', npcNameBarBattleIcon='', npcNameBarIcon='')
        if not super_mode:
            self.construct_button(True)
            if self.ready():
                s.entity_call('ShowTips', f'纳米造物已部署 · 协同消耗 {ASSIST_COST:g} 点滋养 · 再按收回', eid=s.avatar_id)
        s.log(f'h111 deploy skill={520 if super_mode else CREATE} model=n2430 visible_rpc={self.visual is not None}')

    def recall(self, reason='reset'):
        if self.construct is not None:
            self.construct = None
            if self.ready():
                if self.marker_at is None and self.visual in self.s.guids:
                    self.s.entity_call('SFX.ClearEffectByServer', self.effect_key, True, eid=self.visual)
                if self.visual in self.s.in_space:
                    self.s.remove_entity(self.visual)
                if self.ordinary and reason in ('manual', 'expired'):
                    self.fx('e111a2_explode', self.origin, .55, .45)
                    msg = '纳米造物已收回' if reason == 'manual' else '纳米造物已结束'
                    self.s.entity_call('ShowTips', msg, eid=self.s.avatar_id)
            if self.ordinary:
                self.construct_button(False)
            self.visual = None
            self.s.log(f'h111 end of local construct reason={reason}')

    def transform(self):
        self.recall()
        self.deploy(time.monotonic(), True)
        # Keep marks already on enemies, but stop the ordinary 5746 listener.
        self.s.log('h111 super listener=5763')

    def gun_hit(self, cid, target):
        if not self.active() or cid not in self.bullets or (cid,target) in self.fired:
            return False
        self.fired[cid,target] = time.monotonic()
        return True

    def layers(self, target, now):
        expiry, count = self.invasion.get(target,(0,0))
        return count if expiry > now else 0

    def mark(self, target, now, add=LAYERS):
        stacks = min(INVADE_CAP, self.layers(target, now) + add)
        self.invasion[target] = now + INVADE_SECONDS, stacks
        self.s.log(f'h111 invasion stacks={stacks} life=8')
        self.fx('e108a2_hit', self.s.places.get(target), .36, .7)
        return stacks

    def neighbors(self, target, radius):
        s = self.s
        centre = s.places.get(target)
        if not centre:
            return []
        found = []
        for eid, pos in list(s.places.items()):
            if eid == target or s.monsters.get(eid,0) <= 0:
                continue
            dist = math.dist(centre,pos)
            if dist <= radius:
                enemy = s.enemies.find(eid)
                if enemy and not enemy.immune and not s.guarded(eid):
                    found.append((dist,eid))
        return [eid for _,eid in sorted(found)]

    def weapon_hit(self, target, hit):
        # This path runs only after HP loss by a real firearm bullet, never from
        # a damage callback. No 1293/1320 ricochet can trigger itself.
        s, now = self.s, time.monotonic()
        s.log('h111 weapon contact')
        if s.monsters.get(target,0) <= 0:
            self.death_bloom(target)
            return
        count = self.hits.get(target,0) + 1
        self.hits[target] = count % 5
        if count == 5:
            layers = self.layers(target, now)
            s.log(f'h111 mastery skill=507 layers={layers}')
            self.fx('e111g1_boom', s.places.get(target), .8)
            self.damage(target, hit, MASTERY_BASE + MASTERY_PER_LAYER * layers, 507)
            if s.monsters.get(target,0) <= 0:
                self.death_bloom(target)
                return
        if self.super_on():
            self.flower(target, now)
            return
        if self.construct is None or now >= self.expiry or now < self.assist_at or self.energy <= 10:
            return
        bounce = self.trait508 and self.energy >= 100
        self.assist_at = now + .5
        # Let each debit remain visible for a full passive tick, even on a shot
        # just before the old regen deadline. Positive hits from 2513 still apply.
        self.regen_after = now + 1.
        self.change(-ASSIST_COST, 'assist', now)
        victims = [target] + (self.neighbors(target, BOUNCE_RANGE)[:1] if bounce else [])
        s.log(f'h111 assist spell=1293 targets={len(victims)}')
        self.fx('e108a2_emit', self.origin, .34, .65)
        for i,eid in enumerate(victims):
            if self.damage(eid, {}, ASSIST_DAMAGE * (.65 if i else 1.), CREATE):
                if s.monsters.get(eid,0) > 0:
                    self.mark(eid,now)
                else:
                    self.death_bloom(eid)

    def flower(self, target, now):
        # 5763 -> 1320 -> 5762 -> 1322. Represent the impact server-side, snapshot
        # then consume all ten on this enemy. Source is this solo avatar only.
        if not self.super_on() or self.layers(target,now) < INVADE_CAP:
            return
        _, count = self.invasion.pop(target)
        victims = [target] + self.neighbors(target, FLOWER_RADIUS)
        self.fx('e308a2_bullet_boom', self.s.places.get(target), 1.3, 1.1)
        self.s.log(f'h111 burst spell=1322 consumed={count} targets={len(victims)}')
        for eid in victims:
            self.damage(eid, {}, FLOWER_DAMAGE, 520)

    def death_bloom(self, target):
        # 1326 on marked death; single-hop spread to avoid recursive kills.
        now = time.monotonic()
        marked = self.layers(target,now)
        self.hits.pop(target,None)
        self.invasion.pop(target,None)
        if marked:
            self.fx('e308a2_bullet_boom', self.s.places.get(target), .7, .65)
            self.s.log(f'h111 death-bloom spell=1326 layers={marked}')
            for eid in self.neighbors(target,FLOWER_RADIUS):
                if self.damage(eid, {}, DEATH_DAMAGE, CREATE) and self.s.monsters.get(eid,0)>0:
                    self.mark(eid,now,1)

    def move_factor(self, target):
        return MOVE_FACTOR if target in self.invasion else 1.

    def repair(self, now):
        # Apply the 3363 healing schedule on the server without adding a
        # standalone client buff. Do not change the controls or weapon slots.
        if self.buff is None:
            self.stack = 0
        self.buff = 3363
        self.stack = min(self.stack + 1, MAX_STACKS)
        self.next_repair, self.remaining = now, REPAIR_TICKS
        self.s.log(f'h111 repair-start skill=2513 stacks={self.stack}')

    def stop_repair(self):
        self.buff = None

    def tick(self, now):
        if not self.active():
            if self.regen_at is not None or self.started or self.invasion or self.hits or self.construct is not None:
                self.reset()
            return
        self.power_tick(now)
        if self.sync_at is None or now >= self.sync_at:
            self.sync_at = now + 3.
            for cache in (self.gun_roots, self.bullets, self.fired):
                for key,stamp in list(cache.items()):
                    if now - stamp > 12.:
                        del cache[key]
            self.hits = {target:count for target,count in self.hits.items() if self.s.monsters.get(target,0)>0}
        for target,(expiry,_) in list(self.invasion.items()):
            if now >= expiry or self.s.monsters.get(target,0) <= 0:
                del self.invasion[target]
        if self.construct is not None and now >= self.expiry:
            self.recall('expired')
        elif self.construct is not None and self.marker_at is not None and now >= self.marker_at:
            self.marker()
        for root, (deadline, origin, spells) in list(self.pending.items()):
            if now >= deadline:
                del self.pending[root]
                self.seen.add((root, 'resolved'))
                if len(spells) == len(SHAPE_SPELLS):
                    self.nearby(root, origin)
        for target, (at, count) in list(self.pulses.items()):
            if self.s.monsters.get(target, 0) <= 0:
                del self.pulses[target]
            elif now >= at:
                if self.damage(target, {}, SHAPE_TICK, SHAPE):
                    self.change(SHAPE_GAIN, 'shape_hit', now)
                if count <= 1:
                    del self.pulses[target]
                else:
                    self.pulses[target] = at + SHAPE_INTERVAL, count - 1
        if self.buff is not None and now >= self.next_repair:
            self.next_repair += 1
            self.remaining -= 1
            combat = self.s.combat
            hp = combat.life['hp']
            budget = self.stack * REPAIR_TICK
            combat.heal(budget)
            healed = combat.life['hp'] - hp
            self.s.log(f'h111 repair skill=2513 hp=+{healed:.2f} shield=+0.00')
            if self.remaining <= 0:
                self.stop_repair()
        expired = {cid for cid, (_, started) in self.started.items() if now - started > 45}
        if expired:
            self.started = {k:v for k,v in self.started.items() if k not in expired}
            self.effects = {k:v for k,v in self.effects.items() if v[1] not in expired}
            self.seen = {k for k in self.seen if k[0] in self.started or k[0] in self.effects}
