"""203 solo range. Buttons only carry actions. Damage comes from AxeRules."""
import math
import time
from axe_rules import AxeRules

Q, V, F, SPIN = 1792, 1309, 1310, 1312
# A 4.15 m contact arrived 1.08 s after the button. Deduct wave travel.
WINDUP = .90
CARRIERS = {'Q': Q, 'V': V, 'F': SPIN}
KIND = {'Q': 'activeSkill_1', 'V': 'activeSkill_2', 'F': 'superAbility'}
SLOTS = {'Q': 51, 'V': 50, 'F': 3}


class AxeKit:
    def __init__(self, session):
        self.s = session
        self.r = AxeRules()
        self.seq = 0
        self.shield = 0.
        self.loop = None
        self.reset()

    def log(self, text):
        self.s.log('practice_kit ' + text)

    def ready(self):
        s = self.s
        return (getattr(getattr(s, 'characters', None), 'role', None) == 'h212'
                and s.arrived and not s.beginner and not s.combat.dead and s.position is not None)

    def reset(self):
        self.exit()
        if self.shield:
            self.guard(0.)
        self.expires = self.next_hud = 0.
        self.r.reset()
        self.roots, self.effects = {}, {}
        self.pending = None
        self.locked = None
        self.lane = []

    def loadout(self, data):
        slots = data.get('Slot_slotData', {})
        if slots.get(51, {}).get('skillID') != Q:
            return
        now = time.monotonic()
        for name, cd in zip('QVF', (self.r.t.q_cd, self.r.t.v_cd, self.r.t.f_cd)):
            slot = slots[SLOTS[name]]
            rate = slot['maxEnergy'] / cd
            slot['rateData']['base']['rate'] = rate
            slot.update(curEnergy=max(0., slot['maxEnergy'] - self.r.remaining(name, now)*rate),
                        refreshTime=time.time())

    def places(self):
        s = self.s
        return {eid:p for eid,p in s.places.items() if s.monsters.get(eid, 0.) > 0 and
                not getattr(s.enemies.find(eid), 'immune', False) and not s.guarded(eid)}

    def world(self, asset, pos, life=1., yaw=0.):
        self.seq += 1
        self.s.entity_call('SFX.PlayEffectInWorldByServer', f'practice_kit_{self.seq}', asset,
                           list(pos), [0., math.degrees(yaw), 0.], float(life), [1.]*3, eid=self.s.avatar_id)

    def enter(self):
        if not self.r.active:
            return
        self.world('e203s1_spiral_open', self.s.position, 1.2)
        self.loop = f'practice_kit_loop_{self.seq}'
        self.s.entity_call('SFX.PlayEffectCharIDByServer', self.loop, 'e203s1_spiral', eid=self.s.avatar_id)
        self.next_hud = 0.
        self.log('vortex enter')

    def exit(self):
        if self.loop:
            self.s.entity_call('SFX.ClearEffectByServer', self.loop, True, eid=self.s.avatar_id)
            self.loop = None
            self.log('vortex exit')
        self.r.end_f()
        self.boost = False

    def guard(self, new):
        self.shield = max(0., min(self.r.t.shield_cap, new))
        me = self.s.avatar_id
        self.s.set_attr(me, ['finalValue', 'temporaryShield'], self.r.t.shield_cap)
        self.s.set_props(me, {'temporaryShield': self.shield})

    def absorb(self, damage, enemy=None, skill=None):
        if not self.ready() or damage <= 0:
            return damage
        import combat
        gun = getattr(enemy, 'gun', None)
        initial, old_shield = damage, self.shield
        if gun and gun.skill == skill:
            damage *= self.r.projectile_factor(enemy.pos, self.s.position, self.s.position)
        reduced = damage
        if self.shield:
            if time.monotonic() >= self.expires:
                self.guard(0.)
            else:
                spent = min(self.shield, damage * combat.SHIELD_RATE)
                self.guard(self.shield - spent)
                damage = max(0., damage - spent/combat.SHIELD_RATE)
        self.log(f'incoming base={initial:.2f} reduced={reduced:.2f} shield={old_shield:.2f}->{self.shield:.2f} left={damage:.2f}')
        return damage

    def slow(self, enemy, now):
        return 1.

    def weapon(self, target, hit, amount, weak, weapon):
        s = self.s
        now = time.monotonic()
        before = s.monsters.get(target, 0.)
        factor = self.r.trail_factor(s.position, now)[1] if self.ready() else 1.
        s.damage(target, hit, amount * factor, weak, how=weapon)
        if before > 0 and s.monsters.get(target, 0.) <= 0:
            self.r.on_kill(now)
        if factor > 1.:
            self.log(f'weapon trail={factor:.2f} loss={before-s.monsters.get(target,0.):.2f}')

    def deal(self, hits, now):
        s = self.s
        contact = False
        for hit in hits:
            if hit.kind == 'blast' and not contact:
                continue
            key = hit.target
            hp = s.monsters.get(key, 0.)
            p = s.places.get(key)
            if hp <= 0 or p is None:
                continue
            enemy = s.enemies.find(key)
            normal = '_Normal' in getattr(enemy, 'prefab_id', '')
            base = self.r.amount(hit, hp, s.full.get(key), normal)
            amt = base * s.combat.skilled(KIND[hit.source]) * self.r.trail_factor(s.position, now)[1]
            if normal and hit.kind == 'slash' and hp < self.r.t.v_execute*s.full.get(key, 0.):
                amt = max(amt, hp)
            s.damage(key, {27:[p[0], p[1]+1., p[2]]}, amt, how=CARRIERS[hit.source])
            after = s.monsters.get(key, 0.)
            if after >= hp:
                continue
            if hit.kind == 'slash':
                contact = True
            grant = self.r.confirm(hit, now, killed=after <= 0)
            self.guard((self.shield if now < self.expires else 0.) + grant)
            self.expires = now + self.r.t.shield_time
            if after <= 0 and hit.source in ('Q', 'V'):
                cd = self.r.t.q_cd if hit.source == 'Q' else self.r.t.v_cd
                left = self.r.remaining(hit.source, now)
                s.abilities.charge({'FireType':SLOTS[hit.source]}, 100.*max(0., 1.-left/cd))
            if hit.kind == 'slash':
                self.world('e203a2_boom', p)
            elif hit.kind == 'vortex' and self.boost:
                self.world('e203s1_axe_hit2', [p[0], p[1]+1., p[2]], .45)
            self.log(f'{hit.source}/{hit.kind} loss={hp-after:.1f} hp={after:.1f} shield={self.shield:.0f} energy={self.r.energy:.1f}')

    def lock(self, target):
        if self.pending and isinstance(target, str) and target:
            self.locked = target.encode()
            self.log('V target acquired')

    def slam(self, now, target=None):
        if not self.pending:
            return
        cid, start, pos, yaw = self.pending
        self.pending = None
        mode = 'contact' if target is not None else 'lock' if self.locked else 'cone'
        hits = self.r.cast_v(start, pos, yaw, self.places(), target or self.locked)
        self.locked = None
        self.log(f'V impact root={cid} mode={mode} hits={len(hits)}')
        self.deal(hits, now)

    def event(self, command, d):
        cid, now, s = d.get(1), time.monotonic(), self.s
        if command == 1:
            skill = d.get(10)
            if skill not in (Q, V, F, SPIN):
                return False
            if not self.ready() or not isinstance(cid, int) or cid in self.roots:
                return True
            self.roots[cid] = (skill, now)
            if skill == SPIN:
                if self.r.active:
                    self.boost = True
                    self.log('boost on')
                return True
            if self.r.active or self.pending or s.abilities.form:
                return True
            pos, yaw = tuple(s.position), s.yaw or 0.
            if skill == Q:
                if not self.r.cast_q(now, pos, yaw, WINDUP):
                    return True
                self.world('e203a1_open', pos, .8, yaw)
                # The trail should be legible even if the shot misses both targets.
                for distance in (2., 8., 14.):
                    start = now + WINDUP + distance/self.r.t.q_speed
                    point = (pos[0]+distance*math.sin(yaw), pos[1]+.08, pos[2]+distance*math.cos(yaw))
                    self.lane.append((start, now+WINDUP+self.r.t.burn_time, point, yaw))
            elif skill == V:
                if self.r.remaining('V', now):
                    return True
                self.pending = (cid, now, pos, yaw)
                self.world('e203a2_open', pos, .85, yaw)
            elif not self.r.cast_f(now):
                return True
            s.abilities.cast(skill, cid)
            self.log(f'cast={skill} root={cid} yaw={yaw:.2f}')
            return True
        if command == 5 and cid in self.roots:
            if self.roots[cid][0] == SPIN and d.get(57) in (4, 5):
                self.boost = False
                self.log('boost off')
            return True
        if command == 23:
            for pair in d.get(203) or ():
                if isinstance(pair, (tuple, list)) and len(pair)==2 and pair[1]==3602:
                    if self.roots.get(pair[0], (None,))[0] == SPIN:
                        self.boost = False
                        self.log('boost off')
        if command == 2 and isinstance(cid, int):
            parent = d.get(3)
            root = self.effects.get(parent, (parent,))[0]
            if root not in self.roots and isinstance(d.get(64), (list, tuple)) and d[64]:
                root = d[64][0]
            if root in self.roots:
                self.effects[cid] = (root, d.get(11))
                return True
        return False

    def contact(self, effect, target, hit):
        root, spell = self.effects.get(effect, (effect, None))
        if root not in self.roots:
            return False
        if spell == 779 and self.pending and self.pending[0] == root and self.ready():
            self.slam(time.monotonic(), target)
        return True

    def tick(self, now):
        if not self.ready():
            if self.roots or self.r.active or self.shield:
                self.reset()
            return
        if self.pending and now >= self.pending[1]+1.4:
            self.slam(now)
        while self.lane and self.lane[0][0] <= now:
            _, stop, pos, yaw = self.lane.pop(0)
            if now < stop:
                self.world('e203a1_mf', pos, stop-now, yaw)
        if self.shield and now >= self.expires:
            self.guard(0.)
        a, r = self.s.abilities, self.r
        was = r.active
        if was or r.trails:
            self.deal(r.tick(now, self.s.position, self.places(), self.boost), now)
        if was and a.form:
            a.until = now + r.energy/r.t.f_drain
            if not r.active or now >= self.next_hud:
                a.charge({'FireType':10}, a.form['maxEnergy']*r.energy/r.t.f_energy)
                self.next_hud = now+.4
        if any(now-stamp > 35. for _, stamp in self.roots.values()):
            self.roots = {k:v for k,v in self.roots.items() if now-v[1] < 30.}
            self.effects = {k:v for k,v in self.effects.items() if v[0] in self.roots}
