"""Solo h113 effects, shared by the CN practice and field saves.

The four 113 modules supply the branches, shot chains, geometry, and several
durations. Damage, heals, defense, targeting fallback, stacks per cast,
and when energy is awarded are local rules, not recovered server values.
"""
import math
import talents38 as t38
import time


FIRE, FLARE, HEAL, WARD = 1842, 1845, 1849, 1851
SWORD, DASH, DIVE, HOVER = 2203, 2204, 2207, 2208
RESONANCE33 = 33003
BRANCHES = (FIRE, FLARE, HEAL, WARD)
SUPER_MOVES = (SWORD, DASH, DIVE, HOVER)
HIT_WAIT = .45
# 1845 / 1018 has a native 70-unit flight at 80 units/s. Timeout can
# discard an unconfirmed projectile, never grant a contact by aiming.
FLARE_RANGE23, FLARE_SPEED23 = 70., 80.
FLARE_WAIT23 = FLARE_RANGE23 / FLARE_SPEED23 + .225
# Native 982 contacts use a 2 m sphere. For the static range only, one
# additional 3 m sample may follow an inward pass (phoenix_radius.py).
# 113_a1_01 and 113_a1_02 give 5 s and +1 s. Flight timeout, per-victim
# gate (inspired by SwimDivisionDelayAddRB) and the 10 s cap are lab rules.
FIRE_LIFETIME, FIRE_KILL, FIRE_CAP = 5., 1., 10.
FIRE_FLIGHT, FIRE_INTERVAL = 5., .2


from kit20 import Kit20, WARD_RADIUS
from wing20 import FlightFeed, origin20


def _lane21(s):
    training=getattr(s,'training',None)
    if training and training.active():return ('wolf',training.generation)
    return getattr(getattr(getattr(s,'enemies',None),'lanes21',None),'count',0)


def _scene21(s):
    return (s.avatar_id, getattr(s,'space_id',None), getattr(s,'dungeon',None),
            getattr(s,'step',None), s.characters.role, _lane21(s))


class _Targets21:
    """A recycled entity number never inherits a previous body or scene."""
    def __init__(self, s):
        self.scene = _scene21(s)
        groups = getattr(s.enemies,'groups',None)
        if groups is not None:
            self.bodies = {e.eid:e for group in groups for e in group.members}
        else:
            self.bodies = {eid:s.enemies.find(eid) for eid in s.monsters}

    def same(self, s, target, *, allow_new=True):
        if self.scene != _scene21(s):
            return False
        current = s.enemies.find(target)
        if current is None:
            return False
        if allow_new:
            self.bodies.setdefault(target,current)
        return self.bodies.get(target) is current


from solar22 import Solar22
from gesture_feed20 import notify_movement23

class OsirisEffects(Solar22, Kit20):
    def scene22(self):
        return _scene21(self.s)

    """The owner handles slot switching, input validation, HP packets and FX."""

    # stat_tuning: h113. Values below are before combat and artifact multipliers.
    def reset_effects(self):
        self.trim_shield22()
        self._hold22 = None
        self._support_scene22 = None
        self.stacks = 0
        self.weak, self._weak_charges, self._weak_ready = {}, {}, {}
        self._slow = {}
        self._pending, self._casts, self._phases = {}, {}, {}
        self._flares23 = {}
        for root in tuple(getattr(self, '_phoenix', {})):
            self.finish_phoenix(root, 'reset')
        self._phoenix = {}
        self._arena_miss = None
        self._support_until = self._support_at = self._precision_at = 0.
        self._ward_until = self._ward_at = 0.
        self._ward_source21 = None
        self._respond_until21 = self._guard_until21 = 0.
        self._ward_left, self._ward_root = 0, None
        self._ward_shots21 = {}
        self._sword_step, self._sword_until = 0, 0.
        self._diving = {}
        self._support_cap = self._words_until = self._wisdom_until = 0.
        self.wisdom = 0
        self._field = self._locked = None
        self._wing = getattr(self, '_wing', 0)
        for shot in getattr(self, '_master17', {}).values():
            if shot['handle'] is not None:
                shot['handle'].cancel()
        self._master17 = {}
        self._support_note = ''
        self.clear_kit20()
        if not hasattr(self, '_visual20'):
            self._visual20 = FlightFeed()
        self._visual20.publish(self, time.monotonic(), force=True)

    def _set_stacks(self, n):
        # The left HUD follows stacks and never owns the charges.
        n = max(0, min(10, n))
        if n != self.stacks:
            self.stacks = n
            self.sync_stacks()
            self.s.log(f'h113 reckoning stacks={n}')

    def _heal(self, amount, source):
        c = self.s.combat
        if not c.life or c.dead:
            return 0.
        before = c.life['hp']
        c.heal(amount * self.solar20(time.monotonic()))
        gain = c.life["hp"]-before
        self.s.log(f'h113 heal skill={source} hp=+{gain:.2f}')
        return gain

    def support_heal(self, amount, now):
        # One budget, including both multipliers once. Combat.heal applies
        # the healing bonus and accounts for actual HP restored on its own.
        import artifacts, light23
        c = self.s.combat
        if not c.life or c.dead or self._support_scene22 != self.scene22():
            return []
        base = amount * self.solar20(now)
        total = base * (1. + c.bonuses.get(artifacts.HEALING, 0.))
        if total <= 0.:
            return []
        before = c.life['hp']
        c.heal(base)
        hp = max(0., c.life['hp'] - before)
        missing = max(0., c.full['shield'] - c.life['shield'])
        shield = min(missing, max(0., total - hp))
        if shield > 0.:
            c.show(shield=min(c.full['shield'], c.life['shield'] + shield))
        # A due final pulse still restores real life but cannot create a
        # one-frame light shield on the tick that the effect expires.
        light = 0.
        if now < self._support_until:
            light = light23.grant(c, self, total - hp - shield)
        self.s.log(f'h113 support heal total={total:g} hp={hp:g} shield={shield:g} '
                   f'light={light:g} balance={light23.amount(c):g}')
        return [f'{name} +{value:.0f}' for name, value in
                (('生命', hp), ('护盾', shield), ('光盾', light)) if value > 1.e-6]

    def on_wound21(self, hp_loss, shield_loss, now):
        if not self.active() or (hp_loss <= 0. and shield_loss <= 0.):
            return
        scene = _scene21(self.s)
        if (self._ward_left and self._ward_source21 and self._ward_source21.scene == scene
                and now < self._ward_until and not self._guard_until21):
            self._respond_until21 = min(self._ward_until,now+1.)

    def _advance_support21(self, now, *, quiet=False):
        # A recast can arrive after a due heal and before the next world
        # tick. Settle only elapsed ticks, including the old final tick.
        while self._support_until and self._support_at <= min(now,self._support_until)+1.e-7:
            if self.support_heal(self.pve(HEAL).heal_tick, now) and not quiet and now >= self._feedback_at:
                self.tip(f'禁·凤  生命回复中    剩余 {max(0.,self._support_until-now):.1f}秒')
                self._feedback_at = now + 1.5
            self._support_at += 1.
        if self._support_until and now >= self._support_until:
            self.trim_shield22()
            self._support_until = 0.

    def _valid(self, target):
        s = self.s
        if target not in s.places or s.monsters.get(target, 0) <= 0:
            return False
        enemy = s.enemies.find(target)
        return bool(enemy and not enemy.immune and not s.guarded(target))

    def _near(self, origin, radius):
        if origin is None:
            return []
        close = []
        for mob, pos in self.s.places.items():
            distance = math.dist(origin, pos)
            if distance <= radius and self._valid(mob):
                close.append((distance, mob))
        return [mob for _, mob in sorted(close)]

    def guard_active23(self, now):
        return (now < max(self._ward_until,self._guard_until21)
                and self._ward_source21 is not None and self._ward_source21.scene == _scene21(self.s))

    def guard_factor(self):
        now = time.monotonic()
        ward = self.guard_active23(now)
        resistance = .65 if ward else .85 if now < self._words_until and self.unlocked20(52) else 1.
        return resistance*(.85 if self.law20(now) else 1.)

    def prime_traits(self, now):
        if self.unlocked20(52):
            self._words_until = now + 3.
        if self.unlocked20(53):
            self.wisdom = min(10, (self.wisdom if now < self._wisdom_until else 0) + 1)
            self._wisdom_until = now + 12.
        self.s.log(f'h113 traits guard={self._words_until>now} wisdom={self.wisdom}')

    def precision_factor(self):
        return 1 + .03 * self.wisdom if self.unlocked20(53) and time.monotonic() < self._wisdom_until else 1.

    def move_factor(self, target):
        now=time.monotonic()
        return min(self.ring27.move_factor(target,now),
                   .65 if self._slow.get(target,0.)>now and self._slow_owners20.get(target) is not None
                   and self._slow_owners20[target] is self.s.enemies.find(target) else 1.)

    def sword_phase(self, root, phase):
        # Prefer the actual 1181 / 1178 bullet. The timing rule is a fallback.
        if phase in (1, 2, 3):
            self._phases[root] = phase

    def super_enter(self, now):
        notify_movement23(171)
        self.begin_hold22(now)
        for root,bird in self._phoenix.items():
            if bird.get('enhanced27',True): self.enhanced27.dawn(root)
        self._sword_step, self._sword_until = 0, 0.
        self.s.log('h113 super ready spell=1178/1181')

    def super_leave(self, now):
        notify_movement23(0)
        self.hold22(now,leaving=True)
        self._sword_step, self._sword_until = 0, 0.
        # Keep paid finishers alive through the exit animation, including
        # a T4 edge contact. Their launch snapshot still owns the damage.
        self._phases = {cid:phase for cid,phase in self._phases.items() if cid in self._dawn22}
        self._diving.clear()
        for key in list(self._pending):
            if key[0] == SWORD and key[1] not in self._dawn22:
                del self._pending[key]

    def enhancement_lock30(self, now):
        return self.enhanced27.lock30(now, self._phoenix)

    def retire_birds30(self, now, scene):
        for root,bird in list(self._phoenix.items()):
            if bird['targets21'].scene != scene or now+1.e-7 >= bird['expiry']:
                self.finish_phoenix(root, 'timeout' if bird['count'] else 'miss')

    def cast_effect(self, skill, root, now):
        key = (skill, root)
        if key in self._casts or (skill not in BRANCHES and skill not in SUPER_MOVES):
            return
        if skill in SUPER_MOVES and not self.super_on():
            return
        if skill == SWORD and not self.dawn23.launch(root, now):
            self._phases.pop(root, None)
            return
        self._casts[key] = now
        if skill in (HEAL,DASH,DIVE,HOVER) or (skill == SWORD and self.active() and getattr(self,'_in_form20',False)):notify_movement23(skill)
        pos = self.s.position
        self.s.log(f'h113 effect cast skill={skill} root={root}')
        if skill == HEAL:
            self._advance_support21(now, quiet=True)
        if skill in BRANCHES:
            if skill in (FIRE, FLARE):
                # A release may beat the first world tick after expiry.
                # Reclaim a finished Dawn bird before deciding this spend.
                self.retire_birds30(now, self.scene22())
            boost=self.enhanced27.cast(skill,root,now)
            self.choice20(skill,now,enhanced=boost)
            if skill in (FIRE, FLARE):
                left,linked=self.enhancement_lock30(now)
                self.s.log(f'h113 attack30 root={root} skill={skill} enhanced={int(boost)} '
                           f'lock={left:.3f} bird={int(linked)} F={self.enhanced27.route28(now)}')
        if skill == FIRE:
            while self._phoenix:
                self.finish_phoenix(next(iter(self._phoenix)), 'recast')
            self._phoenix[root] = dict(cid=None, enhanced27=boost, born=now, expiry=now+FIRE_FLIGHT,
                                       end=None, ready={}, count=0, targets21=_Targets21(self.s))
            if getattr(self.s, 'dungeon', None) == 998501:
                self._phoenix[root]['arena'] = self.arena_candidate()
        elif skill in (FLARE, SWORD):
            if skill == SWORD:
                step = self._sword_step % 3 + 1 if now < self._sword_until else 1
                self._sword_step = self._phases.setdefault(root, step)
                self._sword_until = now + 2.2
            wait=FLARE_WAIT23 if skill==FLARE else HIT_WAIT
            self._pending[key] = (now + wait, tuple(pos) if pos is not None else None,
                                  self.s.yaw)
            if skill==FLARE:
                self._flares23[root] = (None, _Targets21(self.s))
        elif skill == HEAL:
            if self._support_scene22 != _scene21(self.s):
                self.trim_shield22()
            self._support_scene22 = _scene21(self.s)
            self._support_until, self._support_at = now+8., now+1.
            self._support_cap = now + 16.
            self._precision_at = now
            gains = self.support_heal(self.pve(HEAL).initial_heal, now)
            self._support_note = '  '.join(gains) or '生命和光盾已满'
        elif skill == WARD:
            self._retire_ward_path18()
            self._ward_shots21.clear()
            self._ward_source21 = _Targets21(self.s)
            self._respond_until21 = self._guard_until21 = 0.
            self._ward_until, self._ward_at = now+8., now+.25
            self._locked = None
            self.start_field(root)
            self._ward_left, self._ward_root = 3, root
            self._ward_seen20.clear()
            self.purge22(control_only=True)
            # Retire the weaker display before publishing immunity, even
            # between two consecutive packets. Its own timer is untouched.
            self.unbuff(self.s.avatar_id,2707)
            self.buff(self.s.avatar_id,1037,8.)
            self.push22()
            self.fx('e113p_alone', pos, 1., .5)
        elif skill == DIVE:
            self._diving[root] = now + .5
        elif skill in (DASH, HOVER):
            # Movement belongs to the client, never teleport through terrain.
            self.fx('e113p_mirage' if skill == DASH else 'e113s1_buff', pos, .42, .6)
        if skill in (FIRE, FLARE):
            return boost

    def launch_flare23(self, root, cid, now):
        key = (FLARE,root)
        if key not in self._pending or root not in self._flares23:
            return
        previous, targets = self._flares23[root]
        until, origin, yaw = self._pending[key]
        if previous is not None or now >= until or targets.scene != self.scene22():
            return
        self._flares23[root] = (cid,targets)
        self._pending[key] = (now+FLARE_WAIT23, origin, yaw)
        self.s.log(f'h113 QV native 1018 root={root} projectile={cid}')

    def effect_hit(self, skill, root, target, hit, now):
        if skill == FIRE and root in self._phoenix and 'arena' in self._phoenix[root]:
            bird = self._phoenix[root]
            bird['contacts'] = bird.get('contacts', 0) + 1
        if not self._valid(target):
            return
        if skill == FIRE:
            self.radius.contact(root, target, hit, now)
            return
        if skill == WARD:
            # A 512 that actually reaches the locked enemy can end the flight early.
            if root == self._ward_root and self._ward_left and now < self._ward_until and target == self._locked:
                self._intercept(target, now)
            return
        key = (skill, root)
        flight = self._dawn22.get(root) if skill == SWORD else None
        if flight is not None:
            # A real sword may arrive after the transform ends. Bind it to
            # the target body and scene of this launch, including the last
            # frame before exit. Children share the same one-shot source.
            origin = flight['origin']
            if (now >= flight['until'] or origin is None or
                    not flight['targets'].same(self.s,target) or
                    math.dist(origin, self.s.places[target]) > flight['radius']):
                return
            self._resolve(key, target, hit, now, 'client')
            return
        if key not in self._pending:
            return
        until, origin, _ = self._pending[key]
        if skill == FLARE:
            cid,targets = self._flares23.get(root,(None,None))
            if cid is None or now >= until or not targets.same(self.s,target):
                return
        reach = FLARE_RANGE23 if skill==FLARE else 56.
        if origin is None or not math.dist(origin,self.s.places[target]) <= reach:
            return
        self._resolve(key, target, hit, now, 'client')

    def _resolve(self, key, target, hit, now, route):
        skill, root = key
        self._pending.pop(key, None)
        if skill==FLARE:
            self._flares23.pop(root,None)
            enhanced=self.enhanced27.resolve(root)
        flight = self._dawn22.pop(root,None) if skill == SWORD else None
        self.s.log(f'h113 resolve skill={skill} root={root} route={route}')
        if target is None or not self._valid(target):
            if skill == SWORD:self._phases.pop(root,None)
            return
        pos = self.s.places[target]
        if skill == FLARE:
            amount = self.pve(FLARE).flare
            if t38.SPLIT and not t38.ECHO and self.talent20(4):
                amount *= t38.ORB_HIT
            if self.damage(target, hit, amount, FLARE) and enhanced and self._valid(target):
                self.mark20(target, now)
        elif skill == SWORD and (self.super_on() or flight is not None):
            phase = self._phases.pop(root, flight['phase'] if flight else 1)
            power = self.pve(SWORD).finisher if phase == 3 else self.pve(SWORD).sword
            power *= self.dawn23.factor(root, now, phase)
            # Exactly one factor for a swing, regardless of the number of targets.
            # Resolve the splash before killing the primary can remove its position.
            others = self.neighbors(target, 6.)
            self.fx('e113s1_buff' if phase == 3 else 'e113a1_boom2', pos, .6, .65)
            self.s.log(f'h113 sword phase={phase} radius=6 targets={1+len(others)}')
            # Snapshot the summon before T2 advances. Primary and splash
            # targets share the same growth even on delayed impacts.
            burst = self.resonance33(phase, now)
            if burst and self.dawn23.finish40(root, now, phase):
                burst = (burst[0], 2. * burst[1])
            epoch = self._cast20

            def strike(mob, contact):
                if epoch != self._cast20 or not self.active():
                    return False
                owner = self.s.enemies.find(mob)
                if not self.damage(mob, contact, power, SWORD, primary40=(mob==target)):
                    return False
                if (burst and epoch == self._cast20 and self.active()
                        and self.s.enemies.find(mob) is owner and self._valid(mob)):
                    source, value = burst
                    self.damage(mob, contact, value, RESONANCE33, summon=source, primary40=(mob==target))
                return epoch == self._cast20 and self.active()

            owner20=self.s.enemies.find(target)
            resolved = strike(target, hit)
            if resolved and phase == 3 and owner20 is self.s.enemies.find(target):
                self.third_pulse20(target, now)
            if resolved and route in ('client','talent'):
                self.dawn23.hit(root, phase, now)
            for mob in others:
                strike(mob, {})

    def resonance33(self, phase, now):
        """A single 5- or 10-tick hit, without contacts or time consumption."""
        self.hold22(now)
        for bird in self._phoenix.values():
            if (bird.get('enhanced27') and bird['cid'] is not None
                    and bird.get('source') is not None and bird['targets21'].scene == self.scene22()
                    and now + 1.e-7 < bird['expiry']):
                tick = self.pve(FIRE).burn * self.phoenix_factor25(bird, now)
                ticks = 10 if phase == 3 else 5
                if t38.SPLIT:
                    if not t38.ECHO and self.talent20(3):
                        ticks *= t38.RESONANCE
                elif t38.TRIAL and phase == 3:
                    ticks += int(self.talent20(3)) + 2 * int(self.talent20(5))
                return bird['source'], tick * ticks

    def arena_candidate(self):
        """Only an isolated ground enemy in the current objective and in front."""
        s = self.s
        if s.dungeon != 998501 or not self.active() or not s.position:
            return
        left = [eid for eid in s.fight if s.monsters.get(eid, 0) > 0]
        if len(left) != 1 or not self._valid(left[0]):
            return
        e = s.enemies.find(left[0])
        if (e.in_sight or e.led or e.post or e.arrival or e.flies or e.way or e.strike
                or not math.isfinite(e.wait) or e.bursts):
            return
        import combat
        prefab = combat.table("BasePrefab/MonsterPrefab").get(e.prefab_id, {})
        if prefab.get("numericTier", 6) > 3 or 'boss' in e.prefab_id.lower():
            return
        x, y, z = (a-b for a,b in zip(e.pos,s.position))
        dist = math.hypot(x,z)
        if not 2 < dist <= 25 or abs(y) > 2.5 or x*math.sin(s.yaw)+z*math.cos(s.yaw) < .866*dist:
            return
        return (e.eid, tuple(e.pos), s.monsters[e.eid], s.step)

    def arena_flight_end(self, root, bird, reason):
        """Recover a likely stuck straggler, never invent a projectile hit."""
        s = self.s
        if reason == 'reset' or bird['count'] or bird.get('contacts') or not self.active():
            self._arena_miss = None
            return
        candidate = bird['arena']
        s.log(f'h113 arena miss root={root} contact=0 isolated={bool(candidate)}')
        if not candidate or candidate != self.arena_candidate():
            self._arena_miss = None
            return
        now = time.monotonic()
        prior, self._arena_miss = self._arena_miss, (candidate,now)
        if not prior or prior[0] != candidate or not 1.0 <= now-prior[1] <= 14:
            return
        e = s.enemies.find(candidate[0])
        if now-e.seen < 5 or s.way[1] < 4 or not s.landed or s.platforms.on:
            return
        # Use a real grounded footprint, never an offset guessed through a wall.
        for point, _ in reversed(s.stood):
            if (4 <= math.dist(point,s.position) <= 10 and abs(point[1]-s.position[1]) < 1.5
                    and 2 <= math.dist(point,e.pos) <= 12 and s.enemies.ground.knows(point,s.position)
                    and not any(math.dist(point,other.pos)<2 for other in s.enemies.alive())):
                s.enemies.put(e,point)
                self._arena_miss = None
                s.log(f'h113 arena recovery root={root} enemy={e.prefab_id} from={candidate[1]} to={point}')
                self.tip('落单敌人已回到可行走区域')
                break

    def finish_phoenix(self, root, reason):
        self.radius.end(root)
        unlocking = self.enhanced27.owner(time.monotonic()) == FIRE
        self.enhanced27.finish(root)
        bird = self._phoenix.pop(root, None)
        if bird is None:
            return
        if bird['targets21'].scene != _scene21(self.s):
            # Do not send a stale projectile id into a different room.
            self._arena_miss = None
            return
        if reason in ('recast','loadout') and bird['cid'] is None:
            self._retired_bird23[root] = (bird['targets21'].scene,time.monotonic()+FIRE_FLIGHT)
        # The local client otherwise keeps emitting 982 contacts for ~50 s.
        # Use the same end event as end_field(), only on this cast's 982.
        if reason != 'client' and bird['cid'] is not None:
            self.field_event(10, {1:bird['cid']})
        left,_=self.enhancement_lock30(time.monotonic())
        if (unlocking and not left and reason in ('client','timeout') and
                bird.get('enhanced27') and self.active() and not self.super_on()):
            self.tip('强化火凤已退场    下次【焚】可强化')
        self.s.log(f'h113 phoenix end root={root} reason={reason} '
                   f'hits={bird["count"]} targets={len(bird["ready"])} lock={left:.3f}')
        if 'arena' in bird and reason in ('timeout','miss','client'):
            self.s.log(f'h113 arena root={root} contacts={bird.get("contacts",0)} accepted={bird["count"]}')
            self.arena_flight_end(root, bird, reason)

    def phoenix_factor25(self, bird, now):
        # One shared clock per visible summon, independent of the frozen
        # expiry timers, kills, targets and the number of contact packets.
        if not bird.get('enhanced27',True):
            return 1.
        age = now - bird.get('appeared25', bird['born']) + bird.get('growth26', 0)
        elapsed = min(16, max(0, math.floor(age + 1.e-7)))
        top = t38.FEATHER if t38.TRIAL else .25
        return 1. + (top if self.talent20(2) else .15) * elapsed

    def precision_bird34(self, now, linear):
        """Credit a confirmed gun hit to the one active empowered phoenix.
        Before contact, reserve the bonus without extending the flight timeout.
        The deadline is moved by stasis; kill and precision share the same cap.
        """
        if not self._phoenix:
            return 0.
        self.hold22(now)
        for root,bird in self._phoenix.items():
            if (not bird.get('enhanced27') or bird.get('cid') is None or
                    now+1.e-7 >= bird['expiry'] or bird['targets21'].scene!=self.scene22()):
                continue
            add = 1.5 if linear else .5
            if bird['end'] is None:
                old = bird.get('pending34', 0.)
                bird['pending34'] = min(FIRE_CAP-FIRE_LIFETIME, old+add)
                gained = bird['pending34']-old
            else:
                old = bird['expiry']
                bird['expiry'] = min(bird['end'], old+add)
                gained = bird['expiry']-old
            if gained > 0:
                self.s.log(f'h113 phoenix precision root={root} linear={int(linear)} added={gained:.1f} queued={bird.get("pending34",0.):.1f} left={bird["expiry"]-now:.3f}')
            return gained
        return 0.

    def fire_contact(self, root, target, hit, now):
        self.hold22(now)
        bird = self._phoenix.get(root)
        if not bird or bird['cid'] is None or not bird['targets21'].same(self.s,target):
            return
        if now+1.e-7 >= bird['expiry']:
            self.finish_phoenix(root, 'timeout')
            return
        if now + 1e-7 < bird['ready'].get(target, 0.):
            return
        # Do not re-test against the caster's current yaw or the monster's
        # latest pose. 982 reports its own contact, including moving targets.
        factor = self.phoenix_factor25(bird, now)
        if t38.TRIAL and self.talent20(1):
            factor *= 1. + t38.FIRE_DIRECT + (t38.FIRE_UPGRADE if not t38.SPLIT and self.talent20(4) else 0.)
        if self.damage(target, hit, self.pve(FIRE).burn * factor, FIRE, summon=bird['source']):
            if self._phoenix.get(root) is not bird:return
            if bird['end'] is None:
                # Only a credited hit converts flight into active lifetime.
                # An uncredited contact must keep any queued precision time intact.
                start = max(now, bird.get('paused26', now))
                bird.update(expiry=start+FIRE_LIFETIME+bird.pop('pending34',0.), end=start+FIRE_CAP)
                self.s.log(f'h113 resolve skill=1842 root={root} route=client '
                           f'flight={now-bird["born"]:.3f}')
            bird['ready'][target] = max(now,bird['ready'].get(target,now)) + FIRE_INTERVAL
            bird['count'] += 1
            if factor != bird.get('logged_factor25', 1.):
                bird['logged_factor25'] = factor
                self.s.log(f'h113 phoenix root={root} seconds={now-bird.get("appeared25",bird["born"]):.3f} factor={factor:.2f}')
            if bird.get('enhanced27',True) and self.s.monsters.get(target, 0) <= 0:
                bird['expiry'] = min(bird['end'], bird['expiry'] + FIRE_KILL)
                self.s.log(f'h113 phoenix kill remaining={bird["expiry"]-now:.2f}')

    def _retire_ward_path18(self):
        # A recast/early intercept must not leave an old 512 trail in flight.
        if self._ward_root is not None:
            self._paths.pop((WARD, self._ward_root, self._ward_left), None)

    def _intercept(self, target, now):
        self._retire_ward_path18()
        self._locked = None
        self._ward_at = now + .4
        source = self._ward_source21
        if (self.s.position is None or not self._valid(target)
                or not source or not source.same(self.s,target)
                or self._ward_owner20 is not self.s.enemies.find(target)
                or math.dist(self.s.position,self.s.places[target])>WARD_RADIUS):
            self._ward_at = now + .05
            return
        if self.damage(target, {}, self.pve(WARD).ward, WARD):
            if source is not self._ward_source21 or source.scene != _scene21(self.s):
                return
            self._ward_seen20.add(target)
            if self._support_until>now:
                self.bonus_heal20(now,'ward')
            self._ward_left -= 1
            # Local V21 response. Only defense lasts one extra second.
            # The attack timer, number of projectiles and base damage stay put.
            if not self._guard_until21 and now < self._respond_until21:
                self._guard_until21 = self._ward_until+1.
                self._respond_until21 = 0.
                self.s.log('h113 vv counter guard extra=1 charges_added=0')
            self._slow[target] = now + 3.
            self._slow_owners20[target] = self.s.enemies.find(target)
            self.fx('e113a2_jingu', self.s.places.get(target), .6, .55)
            self.s.log(f'h113 ward left={self._ward_left} slow=3')
            if not self._ward_left:
                self.end_field()

    def weak_contact(self, target, hit):
        now = time.monotonic()
        return (hit.get(26) == 'Buff2711' and self.weak.get(target, 0.) > now
                and self._weak_charges.get(target,0)>0
                and (target not in self._weak33 or not self._weak33[target]['cycled'] or self.eye27.active(now))
                and self._charge_owner20.get(target) is self.s.enemies.find(target))

    # One flight per accepted round. The renderer can cap simultaneous
    # meshes without changing the independent timers or their damage.
    def _launch_master17(self, target, hit, now, *, power, splash, src, count=1):
        s = self.s
        enemy = s.enemies.find(target)
        if not self.active() or enemy is None or not s.position or not self._valid(target):
            return False
        charge = dict(power=power,splash=splash,src=src,hit=dict(hit))
        x, y, z = s.position
        c, sn = math.cos(s.yaw), math.sin(s.yaw)
        a = (x + .45*c + .55*sn, y + 1.56, z - .45*sn + .55*c)
        p = tuple(s.places[target])
        spot = hit.get(27)
        offset = (0., 1.1, 0.)
        if (isinstance(spot, (tuple, list)) and len(spot) == 3
                and all(isinstance(k, (int, float)) and math.isfinite(k) for k in spot)
                and math.dist(spot, p) <= 6.):
            offset = tuple(v - u for v, u in zip(spot, p))
        end = tuple(v + u for v, u in zip(p, offset))
        distance = math.dist(a, end)
        if not math.isfinite(distance):
            return
        # skills18: muzzle-space arc, sampled by length. The local near-shot
        # readability floor and bend are visual estimates, not retail timings.
        side = min(.53, distance * .145)
        bend = (side*c, min(.74, distance * .179), -side*sn)
        lengths = [0.]
        previous = a
        for segment in range(1, 17):
            u = segment / 16.
            sample = tuple(x + (y-x)*u + 4.*u*(1.-u)*z
                           for x,y,z in zip(a, end, bend))
            lengths.append(lengths[-1] + math.dist(previous, sample))
            previous = sample
        speed = 10. + min(15., max(0., distance-4.) * 1.65)
        duration = max(min(.46, .14 + distance * .115), lengths[-1] / speed)
        if not 0. < duration <= 15.:return False
        self._wing += 1
        key = self._wing
        shot = dict(id=key, target=target, body=enemy, hit=dict(hit), offset=offset,
                    owner=s.avatar_id, space=getattr(s, 'space_id', None), ready=self.ready(),
                    a=a, bend=bend, lengths=lengths, last=p, born=now, duration=duration,
                    frame=0, handle=None, charges=[charge.copy() for _ in range(count)], lane21=_lane21(s))
        self._master17[key] = shot
        observer=getattr(getattr(s.enemies,'lanes21',None),'observe21',None)
        if observer:observer(shot,False)
        s.log(f'h113 flight skill=824 duration={duration:.3f} wing={key} '
              f'distance={distance:.2f} speed={lengths[-1]/duration:.2f} asset=single_mesh20 arc={lengths[-1]:.3f}')
        self._step_master17(shot, now)
        if self._master17.get(key) is not shot:
            return False
        self.contracts.launch_mastery(shot, now)
        return True

    def _step_master17(self, shot, now=None):
        # Old callbacks cannot take over a recycled wing id after reset.
        key = shot['id']
        if self._master17.get(key) is not shot:
            return
        shot['handle'] = None
        now = time.monotonic() if now is None else now
        s, target = self.s, shot['target']
        elapsed = now - shot['born']
        duration = shot['duration']
        if (not self.active() or shot['owner'] != s.avatar_id
                or shot['space'] != getattr(s, 'space_id', None)
                or shot['lane21'] != _lane21(s)
                or (shot['ready'] and not self.ready())
                or elapsed > duration + .75
                or not self._valid(target) or s.enemies.find(target) is not shot['body']
                or math.dist(shot['last'], s.places[target]) > 8.):
            del self._master17[key]
            self._visual20.publish(self, now, force=True)
            s.log(f'h113 mastery cancel wing={key} age={elapsed:.3f}')
            return
        shot['last'] = tuple(s.places[target])
        b = tuple(v + d for v, d in zip(shot['last'], shot['offset']))
        phase = min(1., max(0., elapsed/duration))
        shot['frame'] += 1
        if phase >= 1.-1.e-8:
            del self._master17[key]
            self._visual20.publish(self, now, force=True)
            xyz = origin20(shot['a'], b, shot['bend'], 1., shot['lengths'])
            s.log(f'h113 mastery arrive wing={key} age={elapsed:.3f} frames={shot["frame"]} charges={len(shot["charges"])}')
            epoch = self._cast20
            for charge in shot['charges']:
                if (epoch!=self._cast20 or not self.active() or not self._valid(target)
                        or s.enemies.find(target) is not shot['body']):
                    break
                self.deliver20(shot, charge, xyz, now)
            return
        self._visual20.publish(self, now, force=shot['frame']==1)
        # The regular world tick is 100 ms. Re-sample only this short flight
        # on the existing event loop, without changing the world's tick rate.
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return  # offline replay advances with tick_effects
        delay = min(.04, max(.003, duration - elapsed))
        shot['handle'] = loop.call_later(delay, self._step_master17, shot)

    def _forget_weak(self, target):
        self._weak33.pop(target,None)
        self.enhanced27.forget(target)
        self.unbuff(target, 2711)
        self._sword_pulse20.discard(target)
        for d in self.weak, self._weak_ready, self._weak_charges, self._weak_limit20, self._charge_owner20:
            d.pop(target, None)

    def tick_effects(self, now):
        self.hold22(now)
        self.advance_kit20(now)
        scene = _scene21(self.s)
        if self._support_until and self._support_scene22 == scene:
            import light23
            light23.sync(self.s.combat)
        if self._support_until and self._support_scene22 != scene:
            self.trim_shield22()
            self._support_until = 0.
        if self._ward_source21 and (self._ward_source21.scene != scene or now >= self._ward_until):
            self.unbuff(self.s.avatar_id,1037)
        if self._ward_source21 and self._ward_source21.scene != scene:
            self._retire_ward_path18()
            self._field = self._ward_root = self._locked = self._ward_owner20 = None
            self._ward_until = self._respond_until21 = self._guard_until21 = 0.
            self._ward_left = 0
            self._ward_source21 = None
        if self._ward_source21 and now >= max(self._ward_until,self._guard_until21):
            self._ward_source21 = None
        if self._locked is not None and (now >= self._ward_until or not self._valid(self._locked)):
            self._retire_ward_path18()
        self.tick_paths(now)
        for shot in tuple(self._master17.values()):
            if shot['handle'] is None:
                self._step_master17(shot, now)
        if self.wisdom and now >= self._wisdom_until:
            self.wisdom = 0
        if self._words_until and now >= self._words_until:
            self._words_until = 0.
        for key, when in list(self._casts.items()):
            if now - when > 30.:
                if key[0] == SWORD:
                    self._phases.pop(key[1], None)
                del self._casts[key]
        for key, (when, origin, yaw) in list(self._pending.items()):
            if key[0]==SWORD and (flight:=self._dawn22.get(key[1])):
                extra=flight.get('extra')
                if extra and extra[1]<=now<when:
                    flight.pop('extra',None)
                    if (flight['targets'].same(self.s,extra[0]) and
                            self._capsule22(key[1],origin,yaw)==extra[0]):
                        self._resolve(key,extra[0],{},now,'talent')
                        continue
            if now >= when:
                route = 'expired' if key[0]==SWORD and key[1] in self._dawn22 else 'miss'
                self._resolve(key, None, {}, now, route)
        for target, expiry in list(self.weak.items()):
            if (now >= expiry or self.s.monsters.get(target, 0) <= 0
                    or self._charge_owner20.get(target) is not self.s.enemies.find(target)):
                self._forget_weak(target)
        for target, expiry in list(self._slow.items()):
            if now >= expiry or self.s.monsters.get(target, 0) <= 0:
                del self._slow[target]
        self.retire_birds30(now, scene)
        self._advance_support21(now)
        if not self._ward_left or now >= self._ward_until:
            self._ward_shots21.clear()
        if self._ward_left and now >= self._ward_until:
            self.end_field()
            self._ward_left = 0
            self._locked = None
        if self._ward_left and self._ward_at <= now < self._ward_until:
            if self._locked is not None:
                if self._valid(self._locked):
                    self._intercept(self._locked, now)
                else:
                    self._locked = None
            else:
                near = self._near(self.s.position, WARD_RADIUS)
                if near:
                    next_target = self.ward_target20(near,now)
                    if self._ward_source21 and self._ward_source21.same(self.s,next_target):
                        self.lock_target(next_target, now)
                    else:
                        self._ward_at = now+.15
                else:
                    self._ward_at = now + .15
        for root, when in list(self._diving.items()):
            if now >= when:
                del self._diving[root]
                if self.super_on() and self.s.position is not None:
                    targets = self._near(self.s.position, 8.5)
                    self.s.log(f'h113 dive targets={len(targets)}')
                    self.fx('e113a1_boom2', self.s.position, .8, .75)
                    self._heal(self.pve(DIVE).dive_heal, DIVE)
                    epoch20=self._cast20
                    for target in targets:
                        if epoch20!=self._cast20 or not self.super_on():break
                        owner20=self.s.enemies.find(target)
                        if (self.damage(target, {}, self.pve(DIVE).dive, DIVE) and self._cast20==epoch20
                                and owner20 is self.s.enemies.find(target)):
                            self.expose20(target,now)
