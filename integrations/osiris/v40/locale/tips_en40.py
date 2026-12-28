"""English for local H113 ShowTips only. Keep the CN host and input payloads intact."""
import os
import re

_LINES = {
    "时间分身    尚无可重现的攻击": "Time Echo    No attacks recorded yet",
    "律法    时间分身  4秒": "Law    Time Echo  4s",
    "荷鲁斯之眼  10秒    自动升空    Q 伊卡洛斯突进    V 炽日狩猎":
        "Eye of Horus  10s    Auto-lift    Q Icarus Dash    V Solar Hunt",
    "黎明神剑   左键 剑光    Q 突进    V 俯冲": "Daybreak    LMB Blade wave    Q Dash    V Dive",
    "强化焚后 8 秒内按 F    QQ 黎明神剑    QV 荷鲁斯之眼":
        "F within 8s of Empowered Blaze    QQ Daybreak    QV Eye of Horus",
    "起手已结束    Q 焚    V 禁": "Combo expired    Q Blaze    V Ward",
    "落单敌人已回到可行走区域": "Stranded enemy returned to the arena",
    "强化火凤已退场    下次【焚】可强化": "Empowered Phoenix expired    Blaze ready to empower",
    "凤凰剑光    显著弱点过载": "Phoenix blade wave    Exposed Weak Point overloaded",
    "焚·影    命中新生弱点    第 3、6 次引发过载": "Blaze · Shadow    Weak point applied    Breaks 3 and 6 trigger Overload",
}
_PARTS = {
    "强化焚·凤": "Empowered Blaze · Phoenix", "强化焚·影": "Empowered Blaze · Shadow",
    "普通焚·凤": "Blaze · Phoenix", "普通焚·影": "Blaze · Shadow",
    "焚 · 凤 追踪": "Blaze · Phoenix    Seeking", "焚 · 影 弱点": "Blaze · Shadow    Weak point",
    "禁 · 凤 环绕回复": "Ward · Phoenix    Healing", "禁 · 影 7米索敌": "Ward · Shadow    Seeking 7m",
    "禁·凤": "Ward · Phoenix", "禁·影": "Ward · Shadow",
    "Q 凤": "Q Phoenix", "V 影": "V Shadow", "宗师之威": "Master's Might",
    "超能可用": "Super ready", "超能尚未充满": "Super charging",
    "火凤退场后可强化": "Wait for Phoenix to expire", "下次可强化": "Empowerment ready",
    "烈日投影不足": "Low Solar Projection", "投影不足": "Low Projection", "投影": "Projection",
    "，射击命中可加速回复": "    Land shots to recharge faster",
    "，射击命中或等待回复": "    Land shots or wait to recharge",
    "持续治疗 8s": "Healing 8s", "精准可续时": "Precision extends duration",
    "生命和光盾已满": "Health and Overshield full", "生命回复中": "Healing",
    "生命": "Health", "光盾": "Overshield", "护盾": "Shield", "已锁定": "Locked",
    "火凤": "Phoenix", "清算": "Reckoning", "保留": "Retained", "剩余": "Remaining",
    "弱点击破": "Weak point broken", "精准命中": "Precision hit", "过载": "Overload",
    "焚": "Blaze", "禁": "Ward",
}
_TOKENS = re.compile("|".join(map(re.escape, sorted(_PARTS, key=len, reverse=True))))


def localized_tip(text):
    if os.getenv("H113_LANG", "cn") != "en" or os.getenv("H113_TALENTS40") != "1":
        return text
    if text in _LINES:
        return _LINES[text]
    out = re.sub(r"(\d+(?:\.\d+)?)秒后可强化", r"Empowers in \1s", text)
    out = re.sub(r"(\d+(?:\.\d+)?)秒", r"\1s", out)
    out = re.sub(r"(\d+)层", r"x\1", out)
    localized = _TOKENS.sub(lambda match: _PARTS[match[0]], out)
    return text if re.search(r"[\u3400-\u9fff]", localized) else localized
