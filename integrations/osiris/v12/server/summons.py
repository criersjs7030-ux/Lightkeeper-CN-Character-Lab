"""Owner-scoped summon damage for the H113 practice profile."""
from typing import NamedTuple

import artifacts
import combat

SUMMON = 21  # SkillFunctionTagsEnum.SUMMON, also used by 2212 / 2374
WAR, SENSE, COOPERATE = 1690, 1691, 1692
COOP_SECONDS = 3.0  # Buff2446
SKILL_DAMAGE = 2  # UConst.DamageType.SKILL, separate from function tags


class Source(NamedTuple):
    owner: bytes
    role: str
    root: int
    fromSummonedID: int  # local instance ID (the emitted 982), never a fake NPC
    skill: int
    tags: tuple = (SUMMON,)


class Contracts:
    """One instance per character session. Timers don't live in the save."""
    def __init__(self, actor):
        self.actor = actor
        self.until = 0.
        self.marks = {}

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
        # Local interpretation of Buff2446. Each victim keeps an independent mark.
        if COOPERATE in self.changed():
            self.marks = {k:v for k,v in self.marks.items() if v > now}
            self.marks[target] = now + COOP_SECONDS

    def factor(self, source, skill, target, now):
        a = self.actor
        bird = a._phoenix.get(source.root)
        if (not bird or bird.get('source') is not source or source.owner != a.s.avatar_id
                or source.role != a.s.characters.role or source.skill != skill
                or SUMMON not in source.tags or bird['cid'] != source.fromSummonedID
                or not a.active() or now >= bird['expiry']):
            return None
        levels = self.changed()
        if now >= self.until:
            levels.pop(SENSE, None)
        if now >= self.marks.get(target, 0.):
            levels.pop(COOPERATE, None)
        params = combat.table('SkillLiteParamData')
        # DamageFactorData.39, artifact traits share one additive pool.
        extra = sum(params[f'Artifact_Att_{sid}_ratio']['PVEVal' if lv == 1 else f'PVEVal_{lv}']
                    for sid, lv in levels.items())
        a.s.log(f'h113 summon skill={skill} root={source.root} cid={source.fromSummonedID} '
                f'tag={SUMMON} contracts={levels} bonus={extra:.5f}')
        return 1. + extra
