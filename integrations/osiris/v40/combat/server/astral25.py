"""Session-only PvE window for the equipped CN artifact skill 1575."""
import math

import artifacts
import combat


STAR = 1575
# The CN tooltip uses a fixed duration (server/artifact_offense.py off_cast).
# The ratio alone is levelled in SkillLiteParamData.
DURATION = 10.0
_MISSING = (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError, OSError)


class Astral25:
    """One refreshable window per Osiris instance, independent of summon timers."""

    def __init__(self, actor):
        self.actor = actor
        self.until = 0.0

    def changed(self):
        """Pick the highest active module/suit rank. Removing both cancels it."""
        s = self.actor.s
        rank = 0
        try:
            worn = s.artifacts.worn('h113') if s.characters.role == 'h113' else ()
        except _MISSING:
            worn = ()
        if worn:
            for read in (artifacts.skills, artifacts.suits):
                try:
                    level = read(worn).get(STAR, 0)
                except _MISSING:
                    continue
                if type(level) is int and 1 <= level <= 5:
                    rank = max(rank, level)
        if not rank:
            self.until = 0.0
        return rank

    def cast(self, now):
        """Call only on a committed signature or super transform, never on a hit."""
        if self.actor.active() and self.changed():
            self.until = now + DURATION

    def bonus(self, now):
        """Flat addition to the artifact pool. Proc 824 already inherits the gun."""
        if now >= self.until or not self.actor.active():
            return 0.0
        rank = self.changed()
        if not rank:
            return 0.0
        key = 'PVEVal' if rank == 1 else f'PVEVal_{rank}'
        try:
            ratio = float(combat.table('SkillLiteParamData')['Artifact_Att_1575_ratio'][key])
        except _MISSING:
            return 0.0
        return ratio if math.isfinite(ratio) and ratio > 0.0 else 0.0
