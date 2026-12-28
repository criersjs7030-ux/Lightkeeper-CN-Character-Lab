"""Owner-scoped summon damage for the private H113 PvE test."""
from contextlib import contextmanager
from collections import Counter
from typing import NamedTuple

import artifacts
import combat

SUMMON = 21  # SkillFunctionTagsEnum.SUMMON, also used by 2212 / 2374
WAR, SENSE, COOPERATE = 1690, 1691, 1692
COOP_SECONDS = 3.0  # Buff2446
SKILL_DAMAGE = 2  # UConst.DamageType.SKILL, separate from function tags
MASTERY = 824  # a mastery proc, not a new cast of either signature skill


class Source(NamedTuple):
    owner: bytes
    role: str
    root: int
    fromSummonedID: int  # 982 projectile or local mastery wing, never a fake NPC
    skill: int
    tags: tuple = (SUMMON,)


class Contracts:
    """One instance per character session. Timers don't live in the save."""
    def __init__(self, actor):
        self.actor = actor
        self.until = 0.
        self.marks = {}
        self._landing = None
        self.summon_counts = Counter()
        self.last_summon = None

    def summoned(self, record, source, now):
        """The owning cast/charge is the one-shot token. No client or save state.
        A summon is not an active-skill cast or a second owner hit.
        """
        a = self.actor
        if (record.get('summoned34') or source.owner != a.s.avatar_id
                or source.role != 'h113' or SUMMON not in source.tags
                or a.contracts is not self or not a.active()):
            return False
        record['summoned34'] = True
        record['source'] = source
        self.summon_counts[source.skill] += 1
        self.last_summon = (source, now)
        a.s.log(f'h113 summon-created skill={source.skill} root={source.root} '
                f'cid={source.fromSummonedID} total={self.summon_counts[source.skill]}')
        return True

    def launch_mastery(self, wing, now):
        # The visual is merged. Keep a distinct source per successful pursuit
        # from launch until impact, even when both resolve in the same frame.
        for number, charge in enumerate(wing['charges'], 1):
            source = Source(wing['owner'], 'h113', wing['id'], -(wing['id']*2+number), MASTERY)
            self.summoned(charge, source, now)

    def equipped(self):
        s = self.actor.s
        items = getattr(s, 'artifacts', None)
        if not items or s.characters.role != 'h113':
            return {}
        worn = items.worn('h113')
        normal, sets = artifacts.skills(worn), artifacts.suits(worn)
        # Same levels as Artifact_skillLevel and Artifact_suitSkillLevel on the UI.
        return {sid: level for sid in (WAR, SENSE, COOPERATE)
                if 1 <= (level := max(normal.get(sid, 0), sets.get(sid, 0))) <= 5}

    def changed(self):
        levels = self.equipped()
        if SENSE not in levels:
            self.until = 0.
        if COOPERATE not in levels:
            self.marks.clear()
        return levels

    def cast(self, now):
        if SENSE in self.changed():
            self.until = now + combat.table('SkillLiteParamData')['Artifact_Att_1691_duration']['PVEVal']

    def owner_hit(self, target, now):
        # A reused entity id must not inherit a previous victim's resonance.
        if COOPERATE in self.changed():
            self.marks = {k:v for k,v in self.marks.items() if v[1] > now}
            enemy = self.actor.s.enemies.find(target)
            if enemy is not None:
                self.marks[target] = (enemy, now + COOP_SECONDS)

    @contextmanager
    def impact(self, wing, secondary, now, charge):
        """A single confirmed charge may hit each selected body only once.

        The flight has already left the visual queue. Keep this source valid
        only for the synchronous HP calls for this charge. A merged wing
        shares its arrival time but never reuses a previous charge's source.
        """
        a = self.actor
        primary = wing['target']
        source = charge['source']
        if source.root != wing['id'] or source.owner != wing['owner'] or not charge['summoned34']:
            raise ValueError('unregistered mastery charge')
        allowed = {eid:a.s.enemies.find(eid) for eid in secondary}
        allowed[primary] = wing['body']
        prior = self._landing
        self._landing = (source, now, wing['space'], allowed)
        try:
            yield source
        finally:
            self._landing = prior

    def factor(self, source, skill, target, now):
        a = self.actor
        if (not isinstance(source, Source) or source.owner != a.s.avatar_id
                or source.role != a.s.characters.role or source.skill != skill
                or SUMMON not in source.tags or not a.active() or a.contracts is not self):
            return None
        if skill == MASTERY:
            if not self._landing or self._landing[0] is not source:
                return None
            _, now, space, allowed = self._landing
            body = allowed.pop(target, None)
            if (space != getattr(a.s, 'space_id', None) or body is None
                    or body is not a.s.enemies.find(target)):
                return None
        else:
            bird = a._phoenix.get(source.root)
            if (not bird or bird.get('source') is not source
                    or bird['cid'] != source.fromSummonedID or now >= bird['expiry']):
                return None
        levels = self.changed()
        if now >= self.until:
            levels.pop(SENSE, None)
        enemy, expires = self.marks.get(target, (None, 0.))
        if now >= expires or enemy is not a.s.enemies.find(target):
            levels.pop(COOPERATE, None)
        params = combat.table('SkillLiteParamData')
        # DamageFactorData.39, artifact traits share one additive pool.
        extra = sum(params[f'Artifact_Att_{sid}_ratio']['PVEVal' if lv == 1 else f'PVEVal_{lv}']
                    for sid, lv in levels.items())
        log = (f'h113 summon skill={skill} root={source.root} cid={source.fromSummonedID} '
               f'tag={SUMMON} contracts={levels} bonus={extra:.5f}')
        if skill == MASTERY:
            log += f' mastery=1 signature=0 target={target!r}'
        a.s.log(log)
        return 1. + extra
