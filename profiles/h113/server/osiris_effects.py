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


class OsirisEffects:
    """The owner handles slot switching, input validation, HP packets and FX."""

    def reset_effects(self):
        self.stacks = 0
        self.weak, self._weak_charges, self._weak_ready = {}, {}, {}
        self._slow = {}
        self._pending, self._casts, self._phases = {}, {}, {}
        self._phoenix = None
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
        self._support_note = f'生命 +{gain:g}' if gain else '生命已满'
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
        if skill in (FIRE, FLARE, SWORD):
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
            self.support_heal(35.)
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
        if not self._valid(target):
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
        if skill == FIRE:
            self._phoenix = dict(target=target, expiry=now+5., end=now+10., next=now+1.)
            self._burn(target, hit, now)
        elif skill == FLARE:
            if self.damage(target, hit, 75., FLARE) and self._valid(target):
                self.weak[target] = now + 6.
                self._weak_charges[target], self._weak_ready[target] = 6, now
                self.buff(target, 2711, 6., weakCnt=6)
                self.tip('焚·影    射击新生弱点，击破后换位    6秒')
        elif skill == SWORD and self.super_on():
            phase = self._phases.pop(root, 1)
            power = 160. if phase == 3 else 100.
            # Resolve the splash before killing the primary can remove its position.
            others = self.neighbors(target, 6.)
            self.fx('e113s1_buff' if phase == 3 else 'e113a1_boom2', pos, .6, .65)
            self.s.log(f'h113 sword phase={phase} radius=6 targets={1+len(others)}')
            self.damage(target, hit, power, SWORD)
            for mob in others:
                self.damage(mob, {}, power, SWORD)

    def _burn(self, target, hit, now):
        phoenix = self._phoenix
        if phoenix is None:
            return
        self.fx('e113a2_enhance_bullet', self.s.places.get(target), .48, .6)
        if self.damage(target, hit, 52., FIRE) and self.s.monsters.get(target, 0) <= 0:
            phoenix['expiry'] = min(phoenix['end'], phoenix['expiry'] + 1.)
            self.s.log(f'h113 phoenix kill remaining={phoenix["expiry"]-now:.2f}')

    def _intercept(self, target, now):
        self._locked = None
        self._ward_at = now + .4
        if self.damage(target, {}, 55., WARD):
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
            notes.append('弱点击破' if marked else '精准命中')
            notes.append(f'投影 +{self.energy-before:g}' if before < 200 else '投影已满')
            if self._support_until > now >= self._precision_at:
                self._precision_at = now + .3
                self.extend_support(now)
                notes.append(f'{self.support_heal(25.)}  火凤 {self._support_until-now:.1f}秒')
            self.s.log(f'h113 precise part={hit.get(26)} mark={marked} support={max(0., self._support_until-now):.1f}')
        if marked and self._valid(target):
            self._weak_charges[target] -= 1
            self._weak_ready[target] = now + .2
            self.s.log(f'h113 flare bonus left={self._weak_charges[target]}')
            self.damage(target, hit, 30., FLARE, weak=True)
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
            notes.append(f'幻影射击 · 清算 {self.stacks}')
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
        phoenix = self._phoenix
        if phoenix:
            if now >= phoenix['expiry']:
                self._phoenix = None
            elif now >= phoenix['next']:
                phoenix['next'] += 1.
                target = phoenix['target']
                if not self._valid(target):
                    target = self._aim(self.s.position, self.s.yaw, FIRE)
                    phoenix['target'] = target
                if target and self.s.position is not None and math.dist(self.s.position, self.s.places[target]) <= 32.:
                    self._burn(target, {}, now)
        if self._support_until and self._support_at <= now and self._support_at <= self._support_until:
            if now < self._support_until + .2:
                if self._heal(20., HEAL) and now >= self._feedback_at:
                    self.tip(f'禁·凤  生命回复中    剩余 {max(0.,self._support_until-now):.1f}秒')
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
                    self._heal(35., DIVE)
                    for target in targets:
                        self.damage(target, {}, 110., DIVE)
