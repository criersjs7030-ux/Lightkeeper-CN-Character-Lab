"""Compare actual native rows in Chinese and English. Use --write to refresh Skills.md."""
from copy import deepcopy
from importlib import reload
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "combat" / "server"
sys.path[:0] = [str(HERE), str(SERVER)]
os.environ.update(H113_LANG="cn", H113_TALENTS40="1", H113_TALENTS39="0", H113_TALENTS38="0")
import relic35 as relic

NUMBERS = re.compile(r"\d+(?:\.\d+)?%?")
HAN = re.compile(r"[\u3400-\u9fff]")


def batch():
    result = relic.apply({
        "RoleData": [(None, None, {"roleId": "h113"})],
        "ReliquaryData": [(None, None, {"reliquaryID": 113, "name": "Book of the Dead", "superAbility": "171"})],
        "RoleReliquaryCfgData": [(None, None, {"id": 113})],
    })
    relic.ui.validate_display(result, relic.GLOSSARY)
    return result


def numeric(a, b):
    assert NUMBERS.findall(a) == NUMBERS.findall(b), (a, b)
    assert not HAN.search(b), b


def compare():
    cn = batch()
    cards = deepcopy(relic.CARDS)
    terms = {n: s for n, s in relic.TERMS.values()}
    os.environ["H113_LANG"] = "en"
    reload(relic)
    en = batch()
    assert len(relic.CARDS) == len(cards) == 27
    assert len(relic.TERMS) == len(terms) == 23
    for sid, data in relic.CARDS.items():
        assert not HAN.search(data["tipTitle"])
        for field in ("tipDesc", "detailedDesc"):
            numeric(cards[sid][field], data[field])
    for name, (key, text) in relic.TERMS.items():
        assert not HAN.search(name)
        numeric(terms[key], text)

    for table in ("SkillLite/SkillInfo", "SkillLiteParamData", "SkillUINameData", "SkillUILinkData"):
        for old, new in zip(cn[table], en[table], strict=True):
            assert old[:2] == new[:2]
            assert not HAN.search(str(new[2])), (table, new[1])
            keys = {
                "SkillLite/SkillInfo": {"skillUIType", "tipTitle", "SkillName", "tipDesc", "detailedDesc"},
                "SkillLiteParamData": {"note", "growthTag"},
                "SkillUINameData": {"skillName"},
                "SkillUILinkData": {"linkTitle", "linkContent"},
            }[table]
            # Retain both metadata arrays, every icon, every owner and every numeric preview.
            strip = lambda row: {k: v for k, v in row.items() if k not in keys}
            assert strip(old[2]) == strip(new[2]), (table, new[1])
    assert not HAN.search(str(en["RoleReliquaryCfgData"]))
    params = {key: v for _, key, v in en["SkillLiteParamData"]}
    assert len(params) == 16
    assert sum(k.startswith("PVEVal") for p in params.values() for k in p) == 275
    assert relic.CARDS[171]["tipTitle"] == "Daybreak / Eye of Horus"
    assert "Time Echo" in relic.CARDS[2206]["detailedDesc"]
    assert "50%" in relic.CARDS[2206]["detailedDesc"]
    return params


def build_guide(params):
    ui = relic.ui
    pages = [
        ("Openers and follow-ups", [1841, 1848, 813, 1842, 1845, 1849, 1851]),
        ("Supers", [171, 2203, 2204, 2207, 2208]),
        ("Weapon mastery", ui.MASTERY),
        ("Traits", [912, 902, 904]),
        ("Talents", ui.TALENTS),
        ("Ascension", [ui.RELIC_KEY]),
    ]
    _, owners = ui.parameters()
    out = [
        "# Osiris V40 · Book of the Dead", "",
        "[Setup](../README.md) · [Talents](#talents) · [Glossary](#glossary) · [Level values](#level-values)", "",
        "These are the English descriptions for the experimental CN practice build. The names, mechanics and balance are community interpretations.", "",
        "Use **QQ → F** for Daybreak or **QV → F** for Eye of Horus. The follow-up must be empowered. "
        "With the sixth talent, attack during your Super and press **F** again to replay up to four seconds of damage.", "",
        "The cards below show level 1 and level 18 values together. Mastery damage uses the level of Blaze. "
        "Ascension has five ranks. The in-game page shows the value at your current level.", "",
    ]
    def series(key):
        row = params[key]
        length = 5 if row["is_percent"] else 18
        values = [row["PVEVal" if i == 1 else f"PVEVal_{i}"] for i in range(1, length + 1)]
        return [f"{v:.0%}" if row["is_percent"] else f"{v:g}" for v in values]

    def display(text):
        return text.replace("【", "**").replace("】", "**").replace("\n", "<br>\n")

    seen = set()
    for title, ids in pages:
        out.extend(["## " + title, ""])
        for position, sid in enumerate(ids, 1):
            seen.add(sid)
            caption = relic.CARDS[sid]
            heading = caption["tipTitle"]
            if title == "Talents":
                heading = f"T{position} · {heading}"
            out.extend(["### " + heading, ""])
            text = caption["detailedDesc"]
            values = {}
            for field, id_ in owners.get(ui.LINKS.get(sid, sid), {}).items():
                levels = series(id_.removeprefix("skill_"))
                values[field] = f"**{levels[0]}–{levels[-1]}**"
            out.extend([display(text.format(**values)), ""])
    assert seen == set(relic.CARDS)
    out.extend(["## Glossary", "",
                "The 23 local links below use the same IDs in both languages. Shared game links such as Light Shield open in the host client's language.", ""])
    for name, (_, text) in sorted(relic.TERMS.items(), key=lambda item: item[1][0]):
        out.extend(["**" + name + "**<br>", text, ""])
    out.extend(["## Level values", ""])
    sections = [
        ("Blaze and weapon mastery", ["Phoenix", "Orb", "Rank I", "Rank II", "Rank III", "Rank IV", "Rank V"],
         ["113_a1_03", "113_a1_04", *(f"113_g1_{n:02d}" for n in range(1, 6))]),
        ("Ward", ["Initial heal", "Heal per second", "Precision Heal", "Phoenix Guard"],
         [f"113_a2_{n:02d}" for n in range(3, 7)]),
        ("Daybreak", ["Each opening hit", "Third hit", "Dive damage", "Dive healing"],
         [f"113_s1_{n:02d}" for n in range(3, 7)]),
        ("Ascension", ["Alternating Radiance"], ["113_prime_1"]),
    ]
    for title, columns, keys in sections:
        out.extend(["### " + title, "", "| Level | " + " | ".join(columns) + " |",
                    "| ---: |" + " ---: |" * len(columns)])
        for i, row in enumerate(zip(*(series(k) for k in keys), strict=True), 1):
            out.append(f"| {i} | " + " | ".join(row) + " |")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("Run python -I -B -X utf8 locale/check.py [--write]")
    guide = build_guide(compare())
    path = HERE / "Skills.md"
    if "--write" in sys.argv:
        if path.resolve() != path or (path.exists() and path.stat().st_nlink != 1):
            raise ValueError("Unsafe guide path")
        path.write_text(guide, encoding="utf-8", newline="\n")
    assert path.read_text("utf-8") == guide, "Stale guide. Re-run with --write."
    print("V40 CN/EN native cards 27, local links 23, matching level values 275, metadata and guide OK")
