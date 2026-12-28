"""Eye of Horus. Pause positive deadlines, not the actor's combat clock.

Use the same monotonic timestamps as the actor. Tick before expiration,
equipment changes or a cast/shot that might create or replace a timer.
"""
import math
import time


# Explicit allowlist. These are the positive VQ, VV, trait, law and prime
# deadlines. Neither support/ward pulses nor projectiles are time shifted.
_OWNER = ('_support_until', '_support_cap', '_ward_until', '_guard_until21',
          '_respond_until21', '_words_until', '_wisdom_until', '_law_at20',
          '_law_to20', '_prime_to20')


class Hold27:
    def __init__(self, actor):
        self.actor = actor
        self.clear()

    def clear(self):
        """Drop the clock, never restore an earlier value or a spent charge."""
        self._prior = self._scene = self._epoch = None
        self.until = 0.
        self._sent = {}

    def _same(self):
        a = self.actor
        return (a.active() and a.scene22() == self._scene
                and self._epoch == getattr(a, '_cast20', None))

    def active(self, now):
        return self._prior is not None and self._prior <= now < self.until and self._same()

    def begin(self, now, until):
        """Start or refresh. 'until' is an absolute deadline, not a duration."""
        a = self.actor
        if not (math.isfinite(now) and math.isfinite(until) and until > now):
            return False
        if not a.active() or getattr(a, '_hold22', None) is not None:
            self.clear()
            return False
        if self._prior is not None:
            if now < self._prior:
                return False
            self.tick(now)
        self._prior, self.until = now, until
        self._scene = a.scene22()
        self._epoch = getattr(a, '_cast20', None)
        self._weak(now, now, 0., False)
        return True

    def _live_marks(self, at):
        a = self.actor
        s = a.s
        for target, end in a.weak.items():
            owner = a._charge_owner20.get(target)
            if (end > at and a._weak_charges.get(target, 0) > 0 and owner is not None
                    and s.monsters.get(target, 0.) > 0 and s.enemies.find(target) is owner):
                yield target, end

    def visible_mark(self, now):
        """The last confirmed still-live mark, ordered by original application.

        An extra player-only display must never reapply the enemy's marker,
        grant extra hits, or select an old body when an entity ID is reused.
        """
        a = self.actor
        latest = None
        for target, end in self._live_marks(now):
            # A visual pulse on an older target must neither reorder this HUD
            # nor hide the counter during the enemy marker's brief absence.
            cid = a._weak33.get(target, {}).get('hud35', a._native.get((target, 2711)))
            if cid is not None and (latest is None or cid > latest[0]):
                span = 8. if a._weak_limit20.get(target) == 6 else 4.
                latest = (cid, end, a._weak_charges[target], span)
        return latest

    def _weak(self, prior, now, dt, finish):
        """Only live 2711 marks cast by this actor on this exact enemy body."""
        a = self.actor
        s = a.s
        sent = {}
        for target, end in self._live_marks(prior):
            if dt:
                a.weak[target] = end = end + dt
            # The clock only retimes an existing marker. Eye hit feedback,
            # separately, can replace it with the current remaining count.
            cid = a._native.get((target, 2711))
            if cid is None or target not in s.guids:
                continue
            stamp = self._sent.get(target)
            if not finish and stamp and stamp[0] == cid and now - stamp[1] < .299:
                sent[target] = stamp
                continue
            left = max(0. if finish else .55, end - now)
            s.set_attr(target, ['BuffLite_detailBuffData', cid, 'endTime'], time.time() + left)
            sent[target] = (cid, now)
        self._sent = sent

    def tick(self, now, *, leaving=False):
        prior = self._prior
        if prior is None or not math.isfinite(now) or now < prior:
            return False
        if not self._same():
            self.clear()
            return False
        a = self.actor
        at = min(now, self.until)
        dawn = getattr(a, '_hold22', None)
        if dawn is not None:
            # Do not apply the same interval once for Eye and once for Dawn.
            at = min(at, dawn)
        finish = leaving or now >= self.until or dawn is not None
        dt = max(0., at - prior)
        if dt:
            for key in _OWNER:
                end = getattr(a, key, 0.)
                if end > prior:
                    setattr(a, key, end + dt)
            for field in ('contracts', 'astral25'):
                buff = getattr(a, field, None)
                if buff is not None and buff.until > prior:
                    buff.until += dt
            # Prime tracks its eight-second combination window by start time.
            side, stamp = a._last20
            if side is not None and stamp + 8. > prior:
                a._last20 = (side, stamp + dt)
            enhanced = getattr(a, 'enhanced27', None)
            if enhanced is not None:
                enhanced.hold_eye(dt, prior)
        self._weak(prior, now, dt, finish)
        if finish:
            self.clear()
            return False
        self._prior = at
        return True

    def end(self, now):
        self.tick(now, leaving=True)
