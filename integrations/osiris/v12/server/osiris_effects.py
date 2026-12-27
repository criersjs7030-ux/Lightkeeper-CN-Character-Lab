"""Solo h113 effects, shared by the CN practice and field saves.

The four 113 modules supply the branches, shot chains, geometry, and several
durations. Damage, heals, defense, targeting fallback, stacks per cast,
and when energy is awarded are local rules, not recovered server values.
"""
import math
import time


FIRE, FLARE, HEAL, WARD = 1842, 1845, 1849, 1851
SWORD, DASH, DIVE, HOVER = 2203, 2204, 2207, 2208
BRANCHES = (FIRE, FLARE, HEAL, WARD)
SUPER_MOVES = (SWORD, DASH, DIVE, HOVER)
HIT_WAIT = .45
# Native 982 contacts use a 2 m sphere. For the static range only, one
# additional 3 m sample may follow an inward pass (phoenix_radius.py).
# 113_a1_01 and 113_a1_02 give 5 s and +1 s. Flight timeout, per-victim
# gate (inspired by SwimDivisionDelayAddRB) and the 10 s cap are lab rules.
FIRE_LIFETIME, FIRE_KILL, FIRE_CAP = 5., 1., 10.
FIRE_FLIGHT, FIRE_INTERVAL = 5., .2


class OsirisEffects:
    """The owner handles slot switching, input validation, HP packets and FX."""

    # stat_tuning: h113. Values below are before combat and artifact multipliers.
    def reset_effects(self):
        self.stacks = 0
        self.weak, self._weak_charges, self._weak_ready = {}, {}, {}
        self._slow = {}
        self._pending, self._casts, self._phases = {}, {}, {}
        for root in tuple(getattr(self, '_phoenix', {})):
            self.finish_phoenix(root, 'reset')
        self._phoenix = {}
        self._arena_miss = None
        self._support_until = self._support_at = self._precision_at = 0.
        self._ward_until = self._ward_at = 0.
        self._ward_left, self._ward_root = 0, None
        self._sword_step, self._sword_until = 0, 0.
        self._diving = {}
        self._support_cap = self._words_until = self._wisdom_until = 0.
        self.wisdom = 0
        self._field = self._locked = None
        self._wing = 0
        self._support_note = ''

    def _set_stacks(self, n):
        # 2748, 2817 (overload) and 2711 (weak points) are independent.
        n = max(0, min(10, n))
        if n != self.stacks:
            self.stacks = n
            self.sync_stacks()
            self.hud(2748, n, 10)
            self.s.log(f'h113 reckoning stacks={n}')

    def _heal(self, amount, source):
        c = self.s.combat
        if not c.life or c.dead:
            return 0.
        before = c.life['hp']
        c.heal(amount)
        gain = c.life["hp"]-before
        self.s.log(f'h113 heal skill={source} hp=+{gain:.2f}')
        return gain

    def support_heal(self, amount):
        gain = self._heal(amount, HEAL)
        self._support_note = self.text("heal", amount=gain) if gain else self.text("full")
        return self._support_note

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

    def _aim(self, origin, yaw, skill):
        # Only a report-less projectile uses the cast-time forward cone.
        # The sword seeks in a 10 degree cone up to 50 scene units.
        reach, half_angle = (50., 10.) if skill == SWORD else (30., 20.)
        forward = (math.sin(yaw), math.cos(yaw))
        for mob in self._near(origin, reach):
            x, y, z = (a-b for a, b in zip(self.s.places[mob], origin))
            along = x*forward[0] + z*forward[1]
            lateral = abs(x*forward[1] - z*forward[0])
            spread = math.tan(math.radians(half_angle)) * along
            if along > 0 and lateral <= .65 + spread and abs(y) <= 2.5 + spread:
                return mob
        return None

    def guard_factor(self):
        now = time.monotonic()
        if self._ward_until > now:
            return .75
        return .9 if self._words_until > now else 1.

    def prime_traits(self, now):
        # 4715 and 5225 check the primer. The benefit values are experimental.
        self._words_until = now + 2.
        self.wisdom = min(10, (self.wisdom if now < self._wisdom_until else 0) + 1)
        self._wisdom_until = now + 10.
        self.hud(2707, 1, 10, 2.)
        self.hud(2706, self.wisdom, 10, 10.)
        self.s.log(f'h113 traits 902 guard=2s 904 wisdom={self.wisdom}')

    def precision_factor(self):
        return 1 + .02 * self.wisdom if time.monotonic() < self._wisdom_until else 1.

    def move_factor(self, target):
        return .65 if self._slow.get(target, 0.) > time.monotonic() else 1.

    def sword_phase(self, root, phase):
        # Prefer the actual 1181 / 1178 bullet. The timing rule is a fallback.
        if phase in (1, 2, 3):
            self._phases[root] = phase

    def super_enter(self, now):
        self._sword_step, self._sword_until = 0, 0.
        self.s.log('h113 super ready spell=1178/1181')

    def super_leave(self, now):
        self._sword_step, self._sword_until = 0, 0.
        self._phases.clear()
        self._diving.clear()
        for key in list(self._pending):
            if key[0] == SWORD:
                del self._pending[key]

    def cast_effect(self, skill, root, now):
        key = (skill, root)
        if key in self._casts or (skill not in BRANCHES and skill not in SUPER_MOVES):
            return
        if skill in SUPER_MOVES and not self.super_on():
            return
        self._casts[key] = now
        pos = self.s.position
        self.s.log(f'h113 effect cast skill={skill} root={root}')
        if skill in BRANCHES:
            self._set_stacks(self.stacks + 3)
        if skill == FIRE:
            self._phoenix[root] = dict(cid=None, born=now, expiry=now+FIRE_FLIGHT,
                                       end=None, ready={}, count=0)
            if getattr(self.s, 'dungeon', None) == 998501:
                self._phoenix[root]['arena'] = self.arena_candidate()
        elif skill in (FLARE, SWORD):
            if skill == SWORD:
                step = self._sword_step % 3 + 1 if now < self._sword_until else 1
                self._sword_step = self._phases.setdefault(root, step)
                self._sword_until = now + 2.2
            self._pending[key] = (now + HIT_WAIT, tuple(pos) if pos is not None else None,
                                  self.s.yaw)
        elif skill == HEAL:
            # 2703 is support. Solo targets the caster; only missing HP is healed.
            self._support_until, self._support_at = now+7., now+1.
            self._support_cap = now + 15.
            self.buff(self.s.avatar_id, 2703, 7.)
            self._precision_at = now
            self.support_heal(self.pve(HEAL).initial_heal)
        elif skill == WARD:
            self._ward_until, self._ward_at = now+7., now+.25
            self._locked = None
            self.start_field(root)
            self._ward_left, self._ward_root = 3, root
            self.hud(2824, self._ward_left, 3, 7.)
            self.fx('e113p_alone', pos, 1., .5)
        elif skill == DIVE:
            self._diving[root] = now + .5
        elif skill in (DASH, HOVER):
            # Movement belongs to the client, never teleport through terrain.
            self.fx('e113p_mirage' if skill == DASH else 'e113s1_buff', pos, .42, .6)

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
        if key not in self._pending:
            return
        # A reported hit is authoritative over the local cone, but stay in range.
        _, origin, _ = self._pending[key]
        if origin is None or math.dist(origin, self.s.places[target]) > (56. if skill == SWORD else 32.):
            return
        if skill == FLARE and key in self._paths:
            self._arrivals.setdefault(key, (target, hit))
            return
        self._resolve(key, target, hit, now, 'client')

    def _resolve(self, key, target, hit, now, route):
        skill, root = key
        self._pending.pop(key, None)
        self.s.log(f'h113 resolve skill={skill} root={root} route={route}')
        if target is None or not self._valid(target):
            return
        pos = self.s.places[target]
        if skill == FLARE:
            if self.damage(target, hit, self.pve(FLARE).flare, FLARE) and self._valid(target):
                self.weak[target] = now + 6.
                self._weak_charges[target], self._weak_ready[target] = 6, now
                self.buff(target, 2711, 6., weakCnt=6)
                self.tip(self.text("expose"))
        elif skill == SWORD and self.super_on():
            phase = self._phases.pop(root, 1)
            power = self.pve(SWORD).finisher if phase == 3 else self.pve(SWORD).sword
            # Resolve the splash before killing the primary can remove its position.
            others = self.neighbors(target, 6.)
            self.fx('e113s1_buff' if phase == 3 else 'e113a1_boom2', pos, .6, .65)
            self.s.log(f'h113 sword phase={phase} radius=6 targets={1+len(others)}')
            self.damage(target, hit, power, SWORD)
            for mob in others:
                self.damage(mob, {}, power, SWORD)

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
                self.tip("The stranded enemy returned to open ground." if not self.chinese else "\u843d\u5355\u654c\u4eba\u5df2\u56de\u5230\u53ef\u884c\u8d70\u533a\u57df")
                break

    def finish_phoenix(self, root, reason):
        self.radius.end(root)
        bird = self._phoenix.pop(root, None)
        if bird is None:
            return
        # The local client otherwise keeps emitting 982 contacts for ~50 s.
        # Use the same end event as end_field(), only on this cast's 982.
        if reason != 'client' and bird['cid'] is not None:
            self.field_event(10, {1:bird['cid']})
        self.s.log(f'h113 phoenix end root={root} reason={reason} '
                   f'hits={bird["count"]} targets={len(bird["ready"])}')
        if 'arena' in bird:
            self.s.log(f'h113 arena root={root} contacts={bird.get("contacts",0)} accepted={bird["count"]}')
            self.arena_flight_end(root, bird, reason)

    def fire_contact(self, root, target, hit, now):
        bird = self._phoenix.get(root)
        if not bird or bird['cid'] is None:
            return
        if now >= bird['expiry']:
            self.finish_phoenix(root, 'timeout')
            return
        if now + 1e-7 < bird['ready'].get(target, 0.):
            return
        # Do not re-test against the caster's current yaw or the monster's
        # latest pose. 982 reports its own contact, including moving targets.
        if bird['end'] is None:
            bird.update(expiry=now+FIRE_LIFETIME, end=now+FIRE_CAP)
            self.s.log(f'h113 resolve skill=1842 root={root} route=client '
                       f'flight={now-bird["born"]:.3f}')
        if self.damage(target, hit, self.pve(FIRE).burn, FIRE, summon=bird['source']):
            bird['ready'][target] = now + FIRE_INTERVAL
            bird['count'] += 1
            if self.s.monsters.get(target, 0) <= 0:
                bird['expiry'] = min(bird['end'], bird['expiry'] + FIRE_KILL)
                self.s.log(f'h113 phoenix kill remaining={bird["expiry"]-now:.2f}')

    def _intercept(self, target, now):
        self._locked = None
        self._ward_at = now + .4
        if self.damage(target, {}, self.pve(WARD).ward, WARD):
            self._ward_left -= 1
            self.hud(2824, self._ward_left, 3)
            self._slow[target] = now + 3.
            self.fx('e113a2_jingu', self.s.places.get(target), .6, .55)
            self.s.log(f'h113 ward left={self._ward_left} slow=3')
            if not self._ward_left:
                self.end_field()

    def weak_contact(self, target, hit):
        now = time.monotonic()
        return (hit.get(26) == 'Buff2711' and self.weak.get(target, 0.) > now
                and now >= self._weak_ready.get(target, 0.))

    def weapon_hit(self, target, hit, marked, accurate):
        now = time.monotonic()
        if self.super_on():
            return
        before = self.energy
        self.change(4., 'gun', now)
        notes = []
        if accurate:
            self.change(4., 'precision', now)
            notes.append(self.text("break" if marked else "precision"))
            notes.append(self.text("charge", amount=self.energy-before) if before < 200 else self.text("charged"))
            if self._support_until > now >= self._precision_at:
                self._precision_at = now + .3
                self.extend_support(now)
                notes.append(self.text("extend", health=self.support_heal(self.pve(HEAL).precision_heal), seconds=self._support_until-now))
            self.s.log(f'h113 precise part={hit.get(26)} mark={marked} support={max(0., self._support_until-now):.1f}')
        if marked and self._valid(target):
            self._weak_charges[target] -= 1
            self._weak_ready[target] = now + .2
            self.s.log(f'h113 flare bonus left={self._weak_charges[target]}')
            self.damage(target, hit, self.pve(FLARE).weak_bonus, FLARE, weak=True)
            if not self._weak_charges[target]:
                self._forget_weak(target)
        if self.stacks and self._valid(target):
            self._set_stacks(self.stacks - 1)
            self._wing += 1
            x, y, z = self.s.position
            u, v, w = self.s.places[target]
            self.travel((824, self._wing), 'e113a2_enhance_bullet',
                        (x+.45*math.cos(self.s.yaw), y+1.6, z-.45*math.sin(self.s.yaw)),
                        (u, v+1.1, w), now, .26, 1.6)
            self.damage(target, hit, 44., 824)
            notes.append(self.text("phantom", stacks=self.stacks))
        if notes and (marked or now >= self._feedback_at):
            self._feedback_at = now + .45
            self.tip('    '.join(notes))

    def _forget_weak(self, target):
        self.unbuff(target, 2711)
        for d in self.weak, self._weak_ready, self._weak_charges:
            d.pop(target, None)

    def tick_effects(self, now):
        self.tick_paths(now)
        if self.wisdom and now >= self._wisdom_until:
            self.wisdom = 0
            self.unbuff(self.s.avatar_id, 2706)
        if self._words_until and now >= self._words_until:
            self._words_until = 0.
            self.unbuff(self.s.avatar_id, 2707)
        for key, when in list(self._casts.items()):
            if now - when > 30.:
                if key[0] == SWORD:
                    self._phases.pop(key[1], None)
                del self._casts[key]
        for key, (when, origin, yaw) in list(self._pending.items()):
            if now >= when:
                target = self._aim(origin, yaw, key[0])
                self._resolve(key, target, {}, now, 'cone' if target else 'miss')
        for target, expiry in list(self.weak.items()):
            if now >= expiry or self.s.monsters.get(target, 0) <= 0:
                self._forget_weak(target)
        for target, expiry in list(self._slow.items()):
            if now >= expiry or self.s.monsters.get(target, 0) <= 0:
                del self._slow[target]
        for root, bird in list(self._phoenix.items()):
            if now >= bird['expiry']:
                self.finish_phoenix(root, 'timeout' if bird['count'] else 'miss')
        if self._support_until and self._support_at <= now and self._support_at <= self._support_until:
            if now < self._support_until + .2:
                if self._heal(self.pve(HEAL).heal_tick, HEAL) and now >= self._feedback_at:
                    self.tip(self.text("regen", seconds=max(0., self._support_until-now)))
                    self._feedback_at = now + 1.5
            self._support_at += 1.
        if self._support_until and now >= self._support_until:
            self.unbuff(self.s.avatar_id, 2703)
            self._support_until = 0.
        if self._ward_left and now >= self._ward_until:
            self.end_field()
            self.unbuff(self.s.avatar_id, 2824)
            self._ward_left = 0
            self._locked = None
        if self._ward_left and self._ward_at <= now < self._ward_until:
            if self._locked is not None:
                if self._valid(self._locked):
                    self._intercept(self._locked, now)
                else:
                    self._locked = None
            else:
                near = self._near(self.s.position, 5.)
                if near:
                    self.lock_target(near[0], now)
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
                    for target in targets:
                        self.damage(target, {}, self.pve(DIVE).dive, DIVE)
