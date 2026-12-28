"""One hero's shared, transient 焚 state. Times use the combat clock.

The caller owns cast deduplication, positive weapon damage receipts, target
identity checks and bird lifetimes. None of this state is saved on the role.
"""

FIRE, FLARE, HEAL, WARD = 1842, 1845, 1849, 1851
WINDOW = 8.
MARK_SECONDS = 8.
BONUS_HITS = 5
BONUS_ENERGY = 2.


class Enhanced27:
    def __init__(self):
        self.clear()

    def clear(self):
        """Forget the previous character, scene or target layout completely."""
        self._side = self._bird = None
        self._start28 = self._until = 0.
        self._armed28 = False
        self._dawn = False
        self._flares = set()
        self._marks = {}

    def route28(self, now):
        """One F per empowered release. The bird and mark lifetimes are independent."""
        if self._armed28 and self._start28 <= now < self._until:
            return self._side
        return None

    def left28(self, now):
        return self._until - now if self.route28(now) is not None else 0.

    def spend28(self):
        self._armed28 = False

    def owner(self, now):
        """The branch that consumed this window, not permission to recast it."""
        return self._side if self._dawn or now < self._until else None

    def lock30(self, now, birds):
        """Remaining enhancement lock, independent of F charge and icon.

        Dawn retains the existing lock until the original bird expires.
        These deadlines overlap. A release or retirement never adds 8 s.
        """
        bird = birds.get(self._bird) if self._dawn else None
        retained = bird['expiry'] if bird is not None else 0.
        return max(0., max(self._until, retained) - now), retained > max(now + 1.e-7, self._until)

    def cast(self, skill, root, now):
        """True grants full effects and the usual three mastery credits.

        A normal QQ/QV can still be cast but never changes the window.
        Defense does not participate. Call once per accepted second input.
        """
        if skill in (HEAL, WARD):
            return True
        if skill not in (FIRE, FLARE) or root is None or self.owner(now) is not None:
            return False
        self._side, self._until = skill, now + WINDOW
        self._start28, self._armed28 = now, True
        self._bird = root if skill == FIRE else None
        if skill == FLARE:
            self._flares.add(root)
        return True

    def resolve(self, root):
        """Consume the launch decision once, including a missed projectile."""
        if root not in self._flares:
            return False
        self._flares.remove(root)
        return True

    def dawn(self, root):
        """Dawn alone can keep the empowered bird's ownership past eight seconds."""
        if root is None or root != self._bird:
            return False
        self._dawn = True
        return True

    def finish(self, root):
        """Retiring an old or normal bird cannot unlock a newer bird's window."""
        if root is not None and self._bird == root:
            self._bird, self._dawn = None, False

    def mark(self, target, now):
        """Start the extra projection budget at confirmed QV impact."""
        self._marks[target] = (now + MARK_SECONDS, set())

    def forget(self, target):
        self._marks.pop(target, None)

    def hold_eye(self, dt, prior):
        """Eye pauses live mark timers only, never mastery ownership or QQ."""
        if dt <= 0.:
            return
        for target, (until, seen) in self._marks.items():
            if prior < until:
                self._marks[target] = (until + dt, seen)

    def refund(self, target, round_id, now, *, bonus=BONUS_ENERGY):
        """One bonus per confirmed trigger pull, even for pellets or a volley.

        Pass the same round key as weapon_hit, never the individual effect ID.
        The ordinary weapon hit and precision awards are independent.
        """
        mark = self._marks.get(target)
        if mark is None or round_id is None:
            return 0.
        until, seen = mark
        if now >= until:
            self.forget(target)
            return 0.
        if len(seen) >= BONUS_HITS or round_id in seen:
            return 0.
        seen.add(round_id)
        return bonus
