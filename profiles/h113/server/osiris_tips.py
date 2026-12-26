"""Short PC prompts for the h113 profile. English names are fan translations."""

# Use the action as the label, so a player does not need a translation of every
# character name on the HUD to decide which key to press next.
EN = {
    "welcome": "Osiris   Q Attack   V Support   F Daybreak",
    "expired": "Combo expired   Q Attack   V Support",
    "empty": "Low Solar energy. Land weapon hits to recharge.",
    "super": "Daybreak   Hold LMB to slash   Q Dash   V Dive",
    1841: "Q Homing phoenix   V Weak point   Wisdom {wisdom}",
    1848: "Q Healing phoenix   V Auto-lock   Wisdom {wisdom}",
    1842: "Homing phoenix   Solar {energy:g}/200   Reckoning {stacks}",
    1845: "Weak point   Solar {energy:g}/200   Reckoning {stacks}",
    1849: "{health}   Heal for 7s. Precision hits extend it.",
    1851: "Auto-lock 5m   Solar {energy:g}/200   Reckoning {stacks}",
    "expose": "Shoot the new weak point. It moves after a hit. 6s",
    "break": "Weak point hit",
    "precision": "Precision hit",
    "charge": "+{amount:g} Solar",
    "charged": "Solar full",
    "heal": "+{amount:g} HP",
    "full": "Full HP",
    "extend": "{health}   Heal {seconds:.1f}s",
    "phantom": "Echo shot   Reckoning {stacks}",
    "regen": "Healing phoenix   {seconds:.1f}s left",
    "lock": "Target locked   Phoenix {count}/3",
}

ZH = {
    "welcome": "奥西里斯    Q 焚    V 禁    F 黎明神剑",
    "expired": "起手已结束    Q 焚    V 禁",
    "empty": "烈日投影不足 · 射击命中可回复",
    "super": "黎明神剑   左键 剑光    Q 突进    V 俯冲",
    1841: "焚   ·   Q 凤    V 影    宗师之威 {wisdom}层",
    1848: "禁   ·   Q 凤    V 影    宗师之威 {wisdom}层",
    1842: "焚 · 凤 追踪    投影 {energy:g}/200    清算 {stacks}",
    1845: "焚 · 影 弱点    投影 {energy:g}/200    清算 {stacks}",
    1849: "禁·凤  {health}    持续治疗 7秒    精准可续时",
    1851: "禁 · 影 5米索敌    投影 {energy:g}/200    清算 {stacks}",
    "expose": "焚·影    射击新生弱点，击破后换位    6秒",
    "break": "弱点击破",
    "precision": "精准命中",
    "charge": "投影 +{amount:g}",
    "charged": "投影已满",
    "heal": "生命 +{amount:g}",
    "full": "生命已满",
    "extend": "{health}  火凤 {seconds:.1f}秒",
    "phantom": "幻影射击 · 清算 {stacks}",
    "regen": "禁·凤  生命回复中    剩余 {seconds:.1f}秒",
    "lock": "禁·影    已锁定    火凤 {count}/3",
}

def catalogue(language):
    return ZH if language == "zh" else EN
