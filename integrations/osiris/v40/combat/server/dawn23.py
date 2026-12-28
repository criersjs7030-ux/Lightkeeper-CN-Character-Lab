"""Transient combat rules for h113's Dawnblade in the isolated CN profile.

The form's maximum power and drain rate come from the local transform table.
Sword costs, damage stacks and refunds are trial balance values. All times
passed to this module are the combat clock, never the client wall clock.
"""
import talents38 as t38

SWORD_COST = 18.
BASE_BLADES = 12
REVIVAL_BLADES = 18
MIN_INTERVAL = .15
LAYER = .20
LAYER_LIMIT = 2
LAYER_SECONDS = 5.
HIT_POWER = 9.
MAX_REFUND = 144.
EPS = 1.e-8  # tolerate floating-point roundoff after many 0.1 s ticks


class Dawn23:
    def __init__(self, actor):
        self.actor = actor
        self._active = False
        self._paid = {}
        self._hits = set()
        self._layers = 0
        self._expires = 0.
        self.refunded = 0.
        self.spent = 0
        self._revival = False
        self.blade_limit = BASE_BLADES
        self.energy = self.full = self.rate = self.drained = 0.
        self._time = 0.
        self._last_launch = None

    def enter(self, now):
        ctrl = self.actor.s.abilities
        form = ctrl.form
        duration = float(form.get('keepEnergy', 30.))
        self.full = float(form.get('maxEnergy', 300.))
        self.rate = self.full / duration
        self.energy = self.full
        self._time = now
        self._last_launch = None
        self.drained = 0.
        ctrl.until = now + self.energy/self.rate
        ctrl.leaving = False
        self._paid.clear()
        self._hits.clear()
        self._active = True
        self._disabled = False
        self._revival = self.actor.talent20(5)
        if self._revival:
            self.blade_limit,self.hit_power,self.max_refund = REVIVAL_BLADES,HIT_POWER,MAX_REFUND
        elif t38.TRIAL and not t38.SPLIT and self.actor.talent20(3):
            self.blade_limit,self.hit_power,self.max_refund = t38.MIDDLE_BLADES,t38.MIDDLE_REFUND,t38.MIDDLE_CAP
        else:
            self.blade_limit,self.hit_power,self.max_refund = BASE_BLADES,0.,0.
        self._layers = self.spent = 0
        self._expires = self.refunded = 0.

    def leave(self):
        # A paid projectile may still arrive after the form has ended.
        # Keep the launch snapshot for its damage but never restart the form.
        self._active = False
        self.energy = 0.
        self._layers = 0
        self._expires = 0.

    def power(self, now):
        """Advance natural drain once, regardless of tick or callback order."""
        ctrl = self.actor.s.abilities
        if (not self._active or not self.actor.active() or not self.actor.super_on()
                or self.energy <= 0. or getattr(ctrl,'leaving',False)):
            return 0.
        if now > self._time:
            loss = (now-self._time)*self.rate
            if self.energy - loss <= EPS:
                # A delayed tick cannot extend frozen buffs past the
                # actual instant the last power was spent.
                self._time += self.energy/self.rate
                self.drained += self.energy
                self.energy = 0.
                self._sync()
            else:
                self.energy -= loss
                self.drained += loss
                self._time = now
        self._slot()
        return self.energy

    def _slot(self):
        # A locally predicted blade cannot deal damage when no server
        # launch was affordable. Mirror that eligibility on the sword slot.
        disabled = self.spent >= self.blade_limit or self.energy + EPS < SWORD_COST
        if self._disabled != disabled:
            self._disabled = disabled
            update = getattr(self.actor.s.abilities, 'dawn_sword_slot23', None)
            if update is not None:
                update(disabled)

    def remaining(self, now):
        return self.power(now)/self.rate if self.rate else 0.

    def can_pay(self, now):
        # The energy clock must keep running after the final paid projectile.
        # The cap only limits blades, leaving Q/V and in-flight hits alone.
        power = self.power(now)
        return self.spent < self.blade_limit and power + EPS >= SWORD_COST

    def can_launch(self, now):
        # Reject reports repeated across distinct button-press IDs as well as
        # within one held attack. Only a paid launch restarts this interval.
        return self.can_pay(now) and (self._last_launch is None or
                                      now-self._last_launch+EPS >= MIN_INTERVAL)

    def stacks(self, now):
        return self._layers if now < self._expires and self.actor.talent20(4) else 0

    def _sync(self):
        ctrl = self.actor.s.abilities
        # Both deadlines are outputs. Neither participates in the ledger.
        ctrl.until = self._time + self.energy/self.rate
        # Do not pause the positive effects for the old 30 s after spending
        # power, or expire them early if a valid impact bought more time.
        self.actor._hold_stop22 = ctrl.until
        self._slot()
        notify = getattr(ctrl,'dawn_power23',None)
        if notify is not None:
            notify(self.energy)
        elif self.energy <= 0.:
            ctrl.leaving = True

    def launch(self, root, now):
        # A held trigger may launch multiple projectiles. Each one has a
        # separate budget check. Misses pay, rejected shots cost nothing.
        if root is None or root in self._paid or not self.can_launch(now):
            return False
        self._paid[root] = self.stacks(now)
        self._last_launch = now
        self.spent += 1
        self.energy -= SWORD_COST
        if self.energy <= EPS:self.energy = 0.
        self._sync()
        self.actor.s.log(f'h113 dawn23 cast={self.spent} cost={SWORD_COST:g} power={self.energy:.3f}')
        return True

    def finish40(self, root, now, phase):
        if not t38.ECHO or phase != 3 or root not in self._paid:
            return False
        layers = self.stacks(now) if self.remaining(now)>0. else self._paid[root]
        return layers == LAYER_LIMIT

    def factor(self, root, now, phase=None):
        # Evaluate the impact before granting its own stack. Overlapping
        # swords can benefit from earlier hits. A last sword does not lose
        # a paid buff just because the player has already returned to a gun.
        if root not in self._paid:
            return 1.
        layers = self.stacks(now) if self.remaining(now)>0. else self._paid[root]
        direct = 1. + layers * LAYER
        if t38.SPLIT and layers == LAYER_LIMIT and phase == 3:
            direct *= 2. if t38.ECHO else t38.FINISHER
        return direct

    def hit(self, root, phase, now):
        """After damage actually removed HP. Never called for an aim report."""
        if root not in self._paid or root in self._hits or phase not in (1,2,3):
            return 0.
        self._hits.add(root)
        if self.power(now) <= 0.:
            return 0.
        # The paid root and unique receipt checks above cover pierce,
        # duplicate reports, and a projectile arriving after the form ended.
        # Empowered phoenixes store a second and a stack even before talent 2.
        self.actor.sword_bird26(now)
        if t38.ECHO and self.actor.talent20(3):
            self.actor.change(4., 'blade', now)
        if phase in (1,2) and self.actor.talent20(4):
            self._layers = min(LAYER_LIMIT, self.stacks(now)+1)
            self._expires = now + LAYER_SECONDS
        if t38.TRIAL:
            self.actor.add_law20(1, now)
        gain = min(self.hit_power, self.max_refund-self.refunded, self.full-self.energy)
        if gain > 0.:
            self.refunded += gain
            self.energy += gain
            self._sync()
        self.actor.s.log(f'h113 dawn23 phase={phase} layers={self.stacks(now)} '
                         f'refund={gain:.1f} total={self.refunded:.1f} power={self.energy:.3f}')
        return gain
