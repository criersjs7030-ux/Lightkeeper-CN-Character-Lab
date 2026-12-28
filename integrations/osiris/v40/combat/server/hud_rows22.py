"""CN H113 practice UI. Pure data for the existing native roster batch.

Keep the gameplay and transformation records (notably 1037 and 3125)
intact. Only visual fields change on nine existing h113 IDs.
The combat HUD limits these to six simultaneous rows including immunity.
"""
from typing import NamedTuple
import talents38 as t38

TABLE = "SkillLite/BuffInfo"
class Label(NamedTuple):
    bid: int
    name: str
    tip: str
    icon: str
    seconds: float
    maximum: float
    count: int = 1
    initial: int = 1


LABELS = {
    "support": Label(2703, "禁·凤", "治疗溢出转为光盾。精准命中可额外治疗，并延长持续时间。",
                     "101p1", 8., 16.),
    "words": Label(2707, "禁忌之词", "受到的伤害降低15%。与禁·影同时生效时，仅取较高的减伤。",
                   "109b1_1", 3., 3.),
    "wisdom": Label(2706, "宗师之威", "每层提高3%枪械精准伤害，最多叠加10层。",
                    "buff_weapon_precision_damage", 12., 12., 10),
    "reckoning": Label(2748, "清算", "枪械命中触发火凤追击，造成召唤物伤害。线性融合步枪每发最多触发2次追击。清算上限10层。",
                       "buff_weapon_explode_damage", -1., -1., 10),
    "intercept": Label(2824, "火凤拦截", "拦截7米内的敌人并使其减速。禁·凤生效时，拦截命中也可触发精准治疗。层数为剩余拦截次数。",
                       "buff_weapon_accuracy", 8., 8., 3, 3),
    "law_stack": Label(3122, "往世", "施放凤或影获得3层，每消耗1层清算再获得1层。达到10层时触发往世律法。",
                       "buff_ability_recharge", 10., 10., 10),
    "law": Label(3123, "往世律法", "造成的伤害提高15%，受到的伤害降低15%。期间无法获得往世。",
                 "buff_weapon_composite_damage", 10., 10.),
    # Buff113 has class bindings for both. 2546 has no movement callback.
    # 2817 already has a six-stack display. The actual weak marker on the
    # target is 2711 and never moves to the player's buff map.
    "eye": Label(2546, "荷鲁斯之眼", "每秒获得2层清算。显著弱点和自身增益暂停计时。枪击标记目标任意部位可循环击破已有弱点，每3次引发过载。",
                 "107p1", 10., 10.),
    "weak": Label(2817, "显著弱点", "显示最近标记的存活目标可击破次数与剩余时间。荷鲁斯之眼期间每6次循环，结束后只保留原标记未用完的次数。",
                  "310a1_debuff", 8., 8., 6),
}
if t38.TRIAL:
    LABELS["law_stack"] = LABELS["law_stack"]._replace(tip="施放强化焚或禁的二段获得3层。每消耗1层清算或每道剑光首次命中再获得1层。叠满10层触发往世律法。")
    LABELS["law"] = LABELS["law"]._replace(tip="技能增伤15%，枪械增伤8%，减伤15%。火凤追击除外。期间无法获得往世。")
if t38.ECHO:
    LABELS["law_stack"] = LABELS["law_stack"]._replace(name="律法",tip="再次按F，召唤时间分身重现此前4秒内的攻击。每次超能限1次。",count=1)
    LABELS["law"] = LABELS["law"]._replace(name="时间分身",tip="分身重现攻击，各造成原实际伤害的50%。",seconds=4.,maximum=4.)
import os
if t38.ECHO and os.getenv("H113_LANG", "cn") == "en":
    import hud_en40
    hud_en40.install_hud(LABELS)
IDS = {key: rec.bid for key, rec in LABELS.items()}

# These existing statuses have h113 class bindings in the CN data.
# Their original fields must survive unchanged,
# including their names for internal use, tags, durations and stacking.
COMPAT = frozenset((2703,2707,2706,2748,2824,3122,3123,2546,2817))
DISPLAY_FIELDS = frozenset(('BuffUIName','BuffTips','BuffIcon','bShowTime'))


def records():
    return [(x.bid, x.bid, dict(BuffUIName=x.name, BuffTips=x.tip, BuffIcon=x.icon,
                                bShowTime=x.seconds>0)) for x in LABELS.values()]


def validate(rows):
    if set(IDS.values()) != COMPAT or len(IDS) != len(COMPAT):
        raise ValueError('unexpected h113 status ID')
    if rows.get(TABLE)!=records():raise ValueError('incompatible display rows')
    owners=rows.get('RoleData',[])
    if len(owners)!=1 or owners[0][1]!='h113' or owners[0][2].get('charid')!='a113':
        raise ValueError('not the h113 profile')


def apply(rows):
    if TABLE in rows:raise ValueError('refusing to replace a buff table')
    batch=records()
    validate({**rows, TABLE:batch})
    rows[TABLE]=batch
    return rows
