"""H113 PvE prototype. This is a local design, not a recovered online rule set.

The client data specifies names, IDs, some geometry and several timings. Combat
amounts, trigger conditions and rank progression here are proposals. All
progression reads use the owner of the field character. Never consult a menu
preview or a different role's equipment.
"""
import math
import talents38 as t38
import time
from collections import deque

FIRE, FLARE, HEAL, WARD = 1842, 1845, 1849, 1851
SWORD, DIVE = 2203, 2207
MASTERY = (824, 822, 826, 827, 828)
TALENTS = (2195, 2197, 2201, 2209, 2205, 2206)
PRIME = (0., .04, .06, .08, .10, .12)
LAW_WINDOW = 10.
WARD_RADIUS = 7. # outer assist. Prioritize the original 5 m field first.
DIVE_EXPOSE = 6.
EXPOSED_MULT = 1.20
MAX_STACKS = 10
CHOICES = (FIRE, FLARE, HEAL, WARD)


# Local PvE design. Fixed mastery uses the character's generic ability
# power (no super/signature multiplier), then the summon contract at impact.
MASTERY_BASE33 = (0, 1000, 1300, 1600, 1600, 2000)
BREAK33, OVERLOAD33, RESONANCE33 = 33001, 33002, 33003
OVERLOAD_RATIO33 = .8


def mastery_base33(rank, level):
    """Panel and combat share an integer, rounded half up on the Q curve."""
    from h113_values import LEVELS
    if rank not in (1,2,3,4,5) or level not in LEVELS:
        return 0
    top = LEVELS[18].burn
    return (MASTERY_BASE33[rank] * LEVELS[level].burn + top//2)//top


class Kit20:
    def clear_kit20(self):
        self._credits20 = deque()
        self._precision_credit31 = -math.inf
        self._earned20 = {}
        self._parents20 = {}
        self._shot_number22 = {}
        self._rounds24 = {}
        self._charge_owner20 = {}
        self._weak_limit20 = {}
        self._weak33 = {}
        self._sword_pulse20 = set()
        self._exposed20 = {}
        self._slow_owners20 = {}
        self._ward_seen20 = set()
        self._ward_owner20 = None
        self._law_count20 = 0
        self._law_at20 = self._law_to20 = self._prime_to20 = 0.
        self._last20 = (None, -math.inf)
        self._last_notice20 = -math.inf
        self._prune20 = 0.
        self._cast20 = self._cast20 if hasattr(self, '_cast20') else 0
        self._cast20 += 1

    def unlocked20(self, slot):
        if self.s.characters.role != 'h113':
            return False
        record = getattr(getattr(self.s, 'relics', None), 'levels', {}).get('h113', {})
        n = record.get(slot, record.get(str(slot), 0))
        return type(n) is int and n > 0

    def rank20(self):
        return next((n for n in range(5) if not self.unlocked20(41+n)), 5)

    def talent20(self, n):
        return 1 <= n <= 6 and self.unlocked20(60+n)

    def prime20(self):
        raw = getattr(self.s, 'avatar', {}).get('roles', {}).get('h113', {}).get('primeLevel', 0)
        return PRIME[raw] if type(raw) is int and 0 < raw < len(PRIME) and self.s.characters.role == 'h113' else 0.

    def solar20(self, now):
        return 1. + (self.prime20() if now < self._prime_to20 else 0.)

    def law20(self, now):
        return not t38.ECHO and now < self._law_to20 and self.talent20(6)

    def shot_factor20(self):
        return 1.+t38.GUN_LAW if self.law20(time.monotonic()) else 1.

    def add_law20(self, count, now):
        # 3122 and 3123 are separate states. Do not stack a second Law while active.
        if t38.ECHO or not self.talent20(6) or self.law20(now):
            return
        if now >= self._law_at20:
            self._law_count20 = 0
        self._law_count20 += count
        self._law_at20 = now + LAW_WINDOW
        if self._law_count20 < 10:
            return
        self._law_count20 = 0
        self._law_at20 = 0.
        self._law_to20 = now + LAW_WINDOW
        self.change(10., 'law', now)
        self.s.log(f'h113 talent=2206 law start weapon={1.+t38.GUN_LAW:.2f} skill={1.+t38.SKILL_LAW:.2f} taken=0.85 ttl=10')

    def expose20(self, target, now):
        # CN 3292 references factor 26 (a category, not a percentage).
        # The duration and bonus are both local PvE estimates.
        if not self.active() or not self._valid(target):return
        self._exposed20[target]=(self.s.enemies.find(target),now+DIVE_EXPOSE)
        self.buff(target,3292,DIVE_EXPOSE)
        self.s.log('h113 dive exposure=20% ttl=6')

    def exposed20(self, target, enemy, now):
        marked=self._exposed20.get(target)
        return (EXPOSED_MULT if marked and enemy is not None and marked[0] is enemy and
                now<marked[1] and self.active() else 1.)

    def third_pulse20(self, target, now):
        # A primary QV mark can resonate once with an actual third sword hit.
        # This does not spend stacks or pretend that a gun broke the mark.
        if (target in self._sword_pulse20 or self._weak_limit20.get(target)!=6 or
                self.weak.get(target,0.)<=now or not self.super_on() or not self._valid(target) or
                self._charge_owner20.get(target) is not self.s.enemies.find(target)):return
        self._sword_pulse20.add(target)
        if self.damage(target,{},self.pve(FLARE).pulse,FLARE):
            self.s.log('h113 super flare overload primary=1 spent=0')
            self.tip('凤凰剑光    显著弱点过载')

    def ward_target20(self,near,now):
        def key(m):
            fresh=m not in self._ward_seen20
            close=math.dist(self.s.position,self.s.places[m])<=5.
            marked=(self.weak.get(m,0.)>now and self._charge_owner20.get(m) is self.s.enemies.find(m))
            return not fresh,not close,not marked,self._slow.get(m,0.)>now
        picked=min(near,key=key)
        self._ward_owner20=self.s.enemies.find(picked)
        return picked

    def advance_kit20(self, now):
        for target,(owner,expiry) in list(self._exposed20.items()):
            if now>=expiry or self.s.monsters.get(target,0)<=0 or owner is not self.s.enemies.find(target):
                self._exposed20.pop(target,None)
                self.unbuff(target,3292)
        for target,owner in list(self._slow_owners20.items()):
            if (now>=self._slow.get(target,0.) or self.s.monsters.get(target,0)<=0 or
                    owner is not self.s.enemies.find(target)):
                self._slow.pop(target,None)
                self._slow_owners20.pop(target,None)
                self._ward_seen20.discard(target)
        if self._law_count20 and (now >= self._law_at20 or not self.talent20(6)):
            self._law_count20 = 0
        if self._law_to20 and not self.law20(now):
            self._law_to20 = 0.
        if not self.rank20() and self.stacks:
            self._credits20.clear()
            self._set_stacks(0)
        if (self._earned20 or self._parents20 or self._shot_number22 or self._rounds24) and now >= self._prune20:
            self._rounds24 = {k:v for k,v in self._rounds24.items() if 0. <= now-v[1] <= 12.}
            self._earned20 = {k:v for k,v in self._earned20.items() if 0. <= now-v <= 12.}
            self._parents20 = {k:v for k,v in self._parents20.items() if k in self.bullets}
            self._shot_number22 = {k:v for k,v in self._shot_number22.items() if k in self.shots}
            self._prune20 = now + 1.

    def choice20(self, skill, now, *, enhanced=True):
        # Only a completed pair counts. Never reward an abandoned primer or a replay.
        side = 21 if skill in (FIRE, FLARE) else 22
        last, stamp = self._last20
        if last is not None and last != side and 0. <= now-stamp <= 8. and self.prime20():
            self._prime_to20 = now + 6.
            self.s.log(f'h113 prime alternate={last}->{side} bonus={self.prime20():g} ttl=6')
        self._last20 = side, now
        if not enhanced:return
        self.grant_reckoning30(skill, 6 if skill==FLARE else 3)
        self.add_law20(3, now)

    def grant_reckoning30(self, source, amount):
        # The queue is the spendable inventory. Never fabricate another
        # skill cast, projection award or Law proc when replenishing Eye.
        if not self.rank20():return 0
        n = min(amount, MAX_STACKS-len(self._credits20))
        if n <= 0:return 0
        self._credits20.extend([source]*n)
        self._set_stacks(len(self._credits20))
        return n

    def bonus_heal20(self, now, source):
        if now+1.e-7 < self._precision_at or not self.light_active23(now):
            return ''
        c = self.s.combat
        if c.dead or not c.life:
            return ''
        self._precision_at = now + .3
        old_end = self._support_until
        self.extend_support(now)
        base = self.pve(HEAL).precision_heal
        result = self.support_heal(base, now)
        self.s.log(f'h113 support precision before={old_end-now:.3f} '
                   f'after={self._support_until-now:.3f} extend={self._support_until-old_end:.3f} source={source}')
        result.append(f'禁·凤 {self._support_until-now:.1f}秒')
        return '  '.join(result)

    def mark20(self, target, now, charges=6):
        if not self._valid(target):
            return
        # Advance the clock before adding a mark that arrived in flight.
        self.hold27.tick(now)
        self._sword_pulse20.discard(target)
        self._charge_owner20[target] = self.s.enemies.find(target)
        if charges==6:self.enhanced27.mark(target,now)
        self._weak_limit20[target] = charges
        self._weak33[target] = dict(spent=0, shots=[], cycled=False)
        self.weak[target] = now + (8. if charges==6 else 4.)
        self._weak_charges[target], self._weak_ready[target] = charges, now
        self.buff(target, 2711, self.weak[target]-now, weakCnt=charges)
        if charges==6:
            self.tip('焚·影    命中新生弱点    第 3、6 次引发过载')

    def close_marks33(self):
        # A looping mark lives only for the remaining Eye. If the original
        # six were not spent, retain that exact count and pending receipts.
        for target, state in tuple(self._weak33.items()):
            if state['cycled']:
                self._forget_weak(target)

    def break20(self, target, hit, now, weapon_damage):
        """One confirmed, deduplicated gun receipt towards this target's next trio."""
        if (not math.isfinite(weapon_damage) or weapon_damage <= 0.
                or not self.weak_contact(target, hit) or not self._valid(target)):
            return 0
        state = self._weak33.get(target)
        if state is None:
            return 0
        owner = self._charge_owner20[target]
        epoch = self._cast20
        state['spent'] += 1
        ordinal = state['spent']
        # The sixth hit itself still belongs to the original six.
        mark_factor, extra = t38.mark_factors(self, state['cycled'])
        trio = state['shots']
        trio.append(weapon_damage)
        overload = 0.
        splash = 0.
        spread = []
        if len(trio) == 3:
            overload = math.fsum(trio) * OVERLOAD_RATIO33
            trio.clear()
            splash = overload * (t38.SPREAD if t38.TRIAL else .5)
            overload *= 1. + extra
            if self.talent20(1):
                spread = [(eid,self.s.enemies.find(eid)) for eid in self.neighbors(target,5.)[:3]]
        count = self._weak_charges[target] - 1
        if count == 0 and self._weak_limit20[target] == 6 and self.eye27.active(now):
            state['cycled'] = True
            count = 6
        self._weak_charges[target] = count
        self._weak_ready[target] = now
        if not count:
            self._forget_weak(target)
        elif self.eye27.active(now):
            self.eye27.break_marker35(target, hit, state, count, now)
        # Original receipts include precision, exposure and artifacts. Output
        # credits must not retrigger gun events, reapply bonuses or grant stacks.
        before40=self.s.monsters.get(target,0)
        receipt40=self.s.damage(target, hit, weapon_damage * mark_factor, weak=True, how=BREAK33)
        if t38.ECHO and self._cast20==epoch:
            paid=receipt40 if isinstance(receipt40,(int,float)) else before40-self.s.monsters.get(target,0)
            self.echo40.credit(now,40064,paid,target,owner)
        if self._cast20 != epoch or not self.active():
            return 0
        if overload:
            if self.s.enemies.find(target) is owner and self._valid(target):
                self.s.damage(target, hit, overload, how=OVERLOAD33)
                if (t38.ECHO and self.talent20(4) and self.active()
                        and self._cast20 == epoch and self.s.enemies.find(target) is owner and self._valid(target)):
                    # Reuse the impact only, never create a new projectile or weak mark.
                    if self.damage(target, hit, self.pve(FLARE).flare, 40004) and self._valid(target):
                        self.fx('e113a1_boom2', self.s.places[target], .48, .55)
            for eid, body in spread:
                if self._cast20 != epoch or not self.active():
                    return 0
                if body is self.s.enemies.find(eid) and self._valid(eid):
                    self.s.damage(eid, {}, splash, how=OVERLOAD33)
        if self._cast20 != epoch or not self.active():
            return 0
        if self.s.monsters.get(target, 0) <= 0 and self._weak33.get(target) is state:
            self._forget_weak(target)
        self.s.log(f'h113 weak33 left={count} ordinal={ordinal} gun={weapon_damage:.3f} overload={overload:.3f}')
        return ordinal

    def discharge20(self, target, hit, accurate, ordinal, now, weapon_damage, linear):
        rank = self.rank20()
        if not (self.stacks and self._credits20 and rank and self._valid(target)):
            return ''
        src = self._credits20[0]
        from h113_values import owner_levels
        level = owner_levels(self.s)[0]
        if not math.isfinite(weapon_damage) or weapon_damage <= 0.:return ''
        power = mastery_base33(rank, level) * self.s.combat.skilled(None)
        if not math.isfinite(power) or power <= 0.:return ''
        if not t38.ECHO and self.talent20(3):
            # Snapshot active defenses at the gun hit, not on a delayed flight.
            scene = self.scene22()
            support = self._support_until>now and self._support_scene22==scene
            guard = self.guard_active23(now)
            defense = .25*(int(support)+int(guard))
            power *= 1. + (max(t38.CHASE,defense) if t38.TRIAL and accurate else defense)
        free = rank >= 4 and ordinal in (1, 3, 5)
        splash = False
        volley = 2 if linear else 1
        count = volley if free else min(volley, len(self._credits20))
        if not self._launch_master17(target, hit, now, power=power, splash=splash, src=src, count=count):
            return ''
        if not free:
            for _ in range(count):
                self._credits20.popleft()
                self.add_law20(1, now)
            self._set_stacks(len(self._credits20))
        self.s.log(f'h113 mastery rank={rank} source={src} ordinal={ordinal} precise={int(accurate)} '
                   f'count={count} gun={weapon_damage:.3f} cost={0 if free else count} charge={self.stacks} power={power} splash={int(splash)}')
        return f'清算 {self.stacks}' + ('  保留' if free else '')

    def deliver20(self, wing, charge, xyz, now):
        # Proc 824 keeps its mastery base. Its own summon factor applies to
        # each recipient, never to the original shot or the QV detonation.
        target = wing['target']
        secondary = self.neighbors(target, 3.)[:3] if charge['splash'] else []
        epoch = self._cast20
        with self.contracts.impact(wing, secondary, now, charge) as source:
            if not self.damage(target, {**charge['hit'], 27:xyz}, charge['power'], 824, summon=source):
                return
            for other in secondary:
                if self._cast20 != epoch or not self.active():break
                if self._valid(other):
                    self.damage(other, {}, charge['power']*.5, 824, summon=source)

    def cycle38(self, now, eye40=None):
        # Single recovery tier: defenses and supers never stack. Pursuit
        # damage from defenses belongs only to the older comparison builds.
        if not self.talent20(3):
            return False
        if ((now < self._support_until and self._support_scene22 == self.scene22())
                or self.guard_active23(now)):
            return True
        if not t38.ECHO:
            return False
        return self.super_on() or (self.eye27.active(now) if eye40 is None
                                   else eye40[0] <= now < eye40[1])

    def weapon_hit(self, target, hit, marked, accurate, *, bullet=None, weapon_damage):
        now = time.monotonic()
        if self.super_on() or not self.active() or not math.isfinite(weapon_damage) or weapon_damage <= 0.:
            return
        # One parent can cover an entire magazine. _parents20 binds each
        # bullet to a round on emission. Pellets still share a proc per body.
        linear = False
        round_id = None
        if bullet is not None:
            round_id = self._parents20.get(bullet, bullet)
            linear = self._rounds24.get(round_id, (False,))[0]
            # A single charged release can pierce bodies or have multiple
            # projectiles. Award the two charges once for the whole release.
            group = round_id, (None if linear else target)
            if group in self._earned20:return
            self._earned20[group] = now
        if t38.ECHO:
            self.echo40.direct(target)
            self.echo40.credit(now,40063,weapon_damage,target,self.s.enemies.find(target))
        before, epoch = self.energy, self._cast20
        per_hit = 4. if self.cycle38(now) else 2.
        self.change(per_hit, 'gun', now)
        if (self.weak.get(target,0.)>now and self._weak_charges.get(target,0)>0
                and not self._weak33.get(target,{}).get("cycled")
                and self._charge_owner20.get(target) is self.s.enemies.find(target)):
            gain=self.enhanced27.refund(target,round_id,now,bonus=per_hit)
            if gain:self.change(gain,'mark',now)
        notes = []
        ordinal = 0
        if accurate:
            # Apply only after the round has passed the same deduplication as mastery.
            self.precision_bird34(now, linear)
            # One clock per player. A confirmed gun hit can spend the
            # newly earned charge on this very round, including from zero.
            # Dawn already returned above. Eye has its own 2/s supply.
            if (self.rank20() and not self.eye27.active(now) and
                    now+1.e-7>=self._precision_credit31 and
                    math.isfinite(weapon_damage) and weapon_damage>0.):
                self._precision_credit31=now+.5
                if self.grant_reckoning30(MASTERY[0],1):
                    self.s.log(f'h113 precision31 +1 stacks={self.stacks}')
            if self.unlocked20(51):
                self.change(per_hit, 'precision', now)
            notes.append('弱点击破' if marked else '精准命中')
            heal = self.bonus_heal20(now, 'precision')
            if heal:notes.append(heal)
            self.s.log(f'h113 precise part={hit.get(26)} mark={marked} support={max(0.,self._support_until-now):.1f}')
        if marked and self._valid(target):
            ordinal = self.break20(target, hit, now, weapon_damage)
            if epoch != self._cast20:return
            if ordinal:
                notes[0:1] = [('过载' if ordinal % 3 == 0 else '弱点击破') +
                              f'  剩余 {self._weak_charges.get(target,0)}']
        follow = self.discharge20(target, hit, accurate, ordinal, now, weapon_damage, linear)
        if follow:notes.append(follow)
        if notes and (ordinal or now >= self._feedback_at):
            self._feedback_at = now + .45
            if accurate and self.energy>before:notes.append(f'投影 +{self.energy-before:g}')
            self.tip('    '.join(notes))
