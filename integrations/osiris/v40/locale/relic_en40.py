"""English copy for the V40 practice relic. All balancing data stays in the server.

Use the native text renderer for names, cross-references and level previews.
Only the h113 batch receives these strings. Shared client terms retain their
original IDs so that changing this setting never edits another role.
"""

TITLE = "Daybreak / Eye of Horus"

# Keys match the local link IDs already allocated by V40.
TERMS = {
    113801: ("Empowered Blaze",
        "Empower Blaze · Phoenix or Blaze · Shadow once every 8s. Activate the matching Super within 8s. "
        "After Daybreak, you must wait until the Empowered Phoenix leaves before empowering Blaze again."),
    113802: ("Searing Plumes",
        "An Empowered Phoenix gains 1 stack each second. Each adds 15% damage, up to 16 stacks. "
        "Soul Harvest raises the bonus to 19% per stack. Stacks still build while its timer is paused."),
    113803: ("Empowered Phoenix",
        "Lasts 5s from its first hit. Phoenix kills add 1s. Precision hits add 0.5s, or 1.5s with a linear fusion rifle. "
        "Maximum duration is 10s, excluding pauses."),
    113804: ("Exposed Weak Point",
        "Lasts 8s and allows 6 breaks. Each break adds 100% of the damage dealt by that shot, or 120% with Soul Harvest. "
        "Your first 5 shots after marking restore 2 extra Solar Projection each, or 4 while Rebirth is active."),
    113805: ("Overload",
        "Every 3 breaks on one mark, the last 3 shots deal an extra 80% of their combined damage. "
        "With Passage, weapon Overloads also detonate 1 Prominence Orb. A direct hit from the third blade can trigger 1 Overload without spending a break."),
    113806: ("Solar Projection",
        "Stores up to 200. Recover 3 per second and 2 per weapon hit. Follow-ups cost 40. "
        "While Rebirth is active, recover 5 per second and 4 per weapon hit."),
    113807: ("Reckoning",
        "Holds up to 10 stacks. Gain 6 from empowered Blaze · Shadow or 3 from empowered Blaze · Phoenix or either Ward follow-up. "
        "Outside your Super, a precision hit grants 1 stack. In each 0.5s window, you can gain at most 1 this way."),
    113808: ("Phoenix Pursuit",
        "Weapon hits spend 1 Reckoning stack to summon 1 pursuing Phoenix. Linear fusion rifles can trigger this up to 2 times per shot. "
        "Each Phoenix deals summon damage separately."),
    113809: ("Solar Resonance",
        "The first two blades each add 5 times the damage of an Empowered Phoenix hit. The third adds 10 times. "
        "Searing Plumes boosts this damage. Wildfire does not. Each blade's first hit adds 1 Searing Plumes stack and banks 1s of Afterglow."),
    113810: ("Afterglow",
        "After Daybreak ends, stored time keeps the Empowered Phoenix timer paused. Store up to 18s. "
        "The pause ends no later than 30s after casting Daybreak."),
    113811: ("Fire Ring",
        "Cast 1 ring per Eye of Horus. It has a 4m radius and lasts 5s. Enemies inside are slowed by 30% and take Solar damage every second. "
        "Your weapons deal 10% more damage to them, or 24% with Revival."),
    113812: ("Chain Break",
        "During Eye of Horus, shoot anywhere on a marked enemy to break its weak point. The count cycles every 6 breaks. "
        "Every 3 breaks trigger Overload. When the Super ends, only unused breaks from the original mark remain."),
    113813: ("Precision Heal",
        "Precision hits and Phoenix Guard hits heal you and extend Ward · Phoenix by 2s, up to 16s. "
        "Both sources share a 0.3s cooldown."),
    113814: ("Phoenix Guard",
        "Intercept enemies within 7m up to 3 times, favoring different targets. Hits slow them by 35% for 3s. "
        "Intercept within 1s of taking damage to extend damage resistance by 1s. Limit 1 extension per cast."),
    113815: ("Master's Might",
        "Each stack grants 3% more weapon precision damage, up to 10 stacks. Lasts 12s. New stacks refresh the timer."),
    113816: ("Time Echo",
        "Summon 1 echo per Super. It lasts 4s and can switch targets. It finishes replaying its attacks even if the Super ends."),
    113817: ("Attack Replay",
        "Repeats only blade hits, Solar Resonance, weapon hits and weak point breaks from the last 4s of this Super. "
        "Each deals 50% of the damage originally dealt. The echo spends no ammo or energy and triggers no secondary effects."),
    113818: ("Dawn Slash",
        "Start with 300 Super energy. Drain 10 per second and spend 18 per swing. "
        "Swing up to 12 times, or 18 with Revival. Each blade explodes at the end of its path in a 6m radius."),
    113819: ("Phoenix Dive",
        "Dive and strike enemies within 8.5m. For 6s, deal 20% more damage to enemies hit."),
    113820: ("Icarus Dash",
        "Press Q during either Super to dash forward in midair."),
    113821: ("Free Pursuit",
        "While you have Reckoning, Pursuit spends no stacks on breaks 1, 3 and 5 of the same Exposed Weak Point. "
        "Chain Break does not reset these uses."),
    113822: ("Passage",
        "Each of the first two blade hits grants 1 stack. Each adds 20% direct blade damage, up to 2 stacks. "
        "Lasts 5s and refreshes on gain. At full stacks the third blade deals 100% more direct and Solar Resonance damage."),
    113823: ("Alternating Radiance",
        "Alternate Blaze and Ward follow-ups within 8s. From the second cast, gain more ability damage and healing for 6s. "
        "Trigger again to refresh."),
}


def _card(name, short, full=None):
    return dict(tipTitle=name, tipDesc=short, detailedDesc=full or short)


CARDS = {
    1841: _card("Blaze",
        "Q summons a Phoenix. V fires a Prominence Orb. 【Empowered Blaze】 is ready every 8s.\n"
        "An empowered Phoenix builds 【Searing Plumes】. An empowered orb marks an 【Exposed Weak Point】.",
        "QQ  【Blaze · Phoenix】\n"
        "Lasts 5s from first contact. Every 0.2s it deals {burn} damage. An 【Empowered Phoenix】 gains 【Searing Plumes】 each second. Precision hits extend its duration.\n"
        "QV  【Blaze · Shadow】\n"
        "The orb deals {flare} damage. Empower it to mark an enemy for 8s with 【Exposed Weak Point】. Every 3 breaks trigger 【Overload】.\n"
        "Both share a single 8s 【Empowered Blaze】 cooldown."),
    1848: _card("Ward",
        "Q heals over time. Excess healing grants a 【Light Shield】.\nV knocks enemies back and grants damage resistance and 【Control Immunity】.",
        "VQ  【Ward · Phoenix】\n"
        "Heal for {initial_heal}, then {heal_tick} per second for 8s. 【Precision Heal】 restores another {precision_heal}. Excess healing grants a 【Light Shield】.\n"
        "VV  【Ward · Shadow】\n"
        "Push nearby enemies back. Gain 35% damage resistance and 【Control Immunity】 for 8s. 【Phoenix Guard】 deals {ward} damage per hit."),
    171: _card(TITLE,
        "Press F within 8s of 【Empowered Blaze】. Both Supers share energy.\n"
        "QQ  Daybreak. Strike from the air to trigger 【Solar Resonance】 with your Phoenix.\n"
        "QV  Eye of Horus. Fire from above for 10s. Any hit on a marked enemy can trigger 【Chain Break】.",
        "Press F within 8s of 【Empowered Blaze】. Q dashes in either Super.\n"
        "QQ  Daybreak\n"
        "Gain 50% damage resistance. Buff and Phoenix timers pause. 【Dawn Slash】 deals {sword} on each of the first two hits and {finisher} on the third. An Empowered Phoenix adds 【Solar Resonance】.\n"
        "V  【Phoenix Dive】 deals {dive} and heals for {dive_heal}.\n"
        "QV  Eye of Horus\n"
        "Fire from above for 10s. Buff and weak point timers pause. Gain 2 【Reckoning】 stacks per second. Both weapons reload automatically. Shoot anywhere on marked enemies for 【Chain Break】.\n"
        "V  Cast 【Fire Ring】.\n"
        "With Law, press F again to summon a 【Time Echo】."),
    813: _card("Solar Projection",
        "Start with Blaze or Ward. Within 10s, press Q for Phoenix or V for Shadow.\nEach follow-up costs 40 【Solar Projection】.",
        "Start with Blaze or Ward. Within 10s, press Q for Phoenix or V for Shadow. Hold to aim.\n"
        "【Solar Projection】 caps at 200. Recover 3 per second and 2 per weapon hit. Follow-ups cost 40.\n"
        "【Empowered Blaze】 determines your Super."),
    1842: _card("Blaze · Phoenix",
        "Lasts 5s from first contact. The 【Empowered Phoenix】 gains 【Searing Plumes】 each second. Precision hits extend its duration.",
        "Lasts 5s from first contact. Every 0.2s it deals {burn} 【Summon】 damage. Limit 1 Phoenix.\n"
        "【Empowered Phoenix】 grants 3 【Reckoning】 stacks. Gain 1 【Searing Plumes】 stack per second, each adding 15% damage, up to 16 stacks.\n"
        "Phoenix kills add 1s. Precision hits add 0.5s, or 1.5s with a linear fusion rifle. Maximum duration is 10s."),
    1845: _card("Blaze · Shadow",
        "Fire a Prominence Orb. Empower it to create an 【Exposed Weak Point】. Repeated breaks trigger 【Overload】.",
        "The orb deals {flare} on impact. Empower it to gain 6 【Reckoning】 stacks and apply an 8s 【Exposed Weak Point】.\n"
        "Break it up to 6 times. Each break adds 100% of that shot's damage. Every 3 breaks trigger 【Overload】. The last 3 shots deal an extra 80% of their combined damage."),
    1849: _card("Ward · Phoenix",
        "Heal over time. 【Precision Heal】 extends the effect. Excess healing grants a 【Light Shield】.",
        "Heal for {initial_heal}, then {heal_tick} per second for 8s.\n"
        "【Precision Heal】 restores another {precision_heal} and adds 2s, up to 16s. Excess healing converts fully to a 【Light Shield】 that expires with the effect."),
    1851: _card("Ward · Shadow",
        "Repel nearby enemies and gain damage resistance and 【Control Immunity】. Summon a Phoenix to intercept enemies.",
        "Repel normal ground enemies within 4m. Gain 35% damage resistance and 【Control Immunity】 for 8s.\n"
        "【Phoenix Guard】 intercepts up to 3 times for {ward} damage each and can trigger 【Precision Heal】."),
    824: _card("Phantom Shot",
        "Weapon hits spend 1 【Reckoning】 stack to trigger 【Phoenix Pursuit】 for {mastery} 【Summon】 damage.",
        "Gain 6 【Reckoning】 stacks from empowered Blaze · Shadow or 3 from empowered Blaze · Phoenix or either Ward follow-up. Precision hits also grant stacks.\n"
        "Weapon hits spend 1 stack to trigger 【Phoenix Pursuit】 for {mastery} 【Summon】 damage. Linear fusion rifles can trigger it up to 2 times per shot."),
    827: _card("Phantom Shot IV",
        "Unlock 【Free Pursuit】. Breaks 1, 3 and 5 on the same weak point cost no Reckoning. Each pursuit deals {mastery} damage."),
    912: _card("Graceful Recovery", "Weapon precision hits restore 2 extra 【Solar Projection】."),
    902: _card("Forbidden Word",
        "Casting Blaze or Ward grants 15% damage resistance for 3s. With Ward · Shadow, only the stronger effect applies."),
    904: _card("Book of the Dead",
        "Casting Blaze or Ward grants 1 stack of 【Master's Might】. Each adds 3% weapon precision damage for 12s, up to 10 stacks."),
    2195: _card("Wildfire",
        "Phoenix contact damage rises by 35%. Weapon 【Overload】 damage rises by 25%.\n"
        "Overload also deals splash damage within 5m to up to 3 other enemies."),
    2197: _card("Soul Harvest",
        "【Searing Plumes】 damage per stack rises from 15% to 19%, up to 304%.\n"
        "Bonus damage from breaking an 【Exposed Weak Point】 rises from 100% to 120% of that shot's damage."),
    2201: _card("Rebirth",
        "Either Ward follow-up or Super speeds up 【Solar Projection】 recovery. Blade hits also restore Solar Projection.",
        "During Ward · Phoenix, Ward · Shadow or either Super, recover 5 【Solar Projection】 per second and 4 per weapon hit.\n"
        "Graceful Recovery and the first 5 shots after marking an 【Exposed Weak Point】 each restore 4 extra. Rebirth does not stack.\n"
        "The first hit of each 【Dawn Slash】 restores 4 extra Solar Projection."),
    2209: _card("Passage",
        "The first two blades build 【Passage】. At full stacks, the third blade and its 【Solar Resonance】 hit harder. Weapon 【Overload】 also detonates a Prominence Orb.",
        "Each of the first two blade hits grants 1 【Passage】 stack. The third blade gains 60% hit radius and height. At full stacks it deals 100% more direct and 【Solar Resonance】 damage.\n"
        "Weapon 【Overload】 detonates 1 extra Prominence Orb on the target for 100% of its normal damage without applying an 【Exposed Weak Point】."),
    2205: _card("Revival",
        "Raise the 【Dawn Slash】 limit from 12 to 18. Each blade that hits refunds 9 Super energy, up to 144.\n"
        "Your weapon damage bonus against enemies in 【Fire Ring】 rises from 10% to 24%."),
    2206: _card("Law",
        "Press F again during your Super to summon a 【Time Echo】 that repeats the last 4s of attacks. Limit 1 per Super.",
        "Press F again during your Super to summon a 【Time Echo】. Limit 1 per Super.\n"
        "【Attack Replay】 Over 4s, the echo repeats attacks from the last 4s of this Super.\n"
        "Daybreak repeats blade hits and 【Solar Resonance】.\n"
        "Eye of Horus repeats weapon hits and 【Exposed Weak Point】 breaks.\n"
        "The echo deals 50% of the original damage and can switch targets."),
    62113: _card("Alternating Radiance",
        "Alternate Blaze and Ward follow-ups within 8s to gain 【Alternating Radiance】. Increase ability damage and healing by {alternate} for 6s."),
    2203: _card("Dawn Slash",
        "Chain sword swings to launch a Phoenix blade on the third strike. Hits can trigger 【Solar Resonance】.",
        "The first two 【Dawn Slash】 strikes deal {sword} each. The third deals {finisher} and can trigger 【Overload】 on a direct hit against a marked enemy.\n"
        "With an Empowered Phoenix, hits trigger 【Solar Resonance】 and store 【Afterglow】."),
    2204: _card("Icarus Dash", "Press Q during either Super to use 【Icarus Dash】."),
    2207: _card("Phoenix Dive", "Dive to recover health.",
        "【Phoenix Dive】 deals {dive} and heals for {dive_heal}. For 6s, deal 20% more damage to enemies hit."),
    2208: _card("Resume Hover", "Return to a hover after 【Phoenix Dive】."),
}
for _sid, _rank in ((822, "II"), (826, "III"), (828, "V")):
    CARDS[_sid] = _card("Phantom Shot " + _rank, "Pursuit base damage increases to {mastery}.")

SHARED = {"Summon": 48, "Shield": 58, "Light Shield": 59, "Control Immunity": 14}
LABELS = {
    "特技": "Ability", "超能": "Super", "被动": "Passive", "人枪合一": "Weapon Mastery",
    "特性": "Trait", "天赋": "Talent", "升华": "Ascension",
}
NOTES = {
    "113_a1_03": "Phoenix contact damage", "113_a1_04": "Prominence Orb impact",
    "113_a2_03": "Ward · Phoenix initial heal", "113_a2_04": "Ward · Phoenix healing per second",
    "113_a2_05": "Precision Heal", "113_a2_06": "Phoenix Guard damage",
    "113_s1_03": "Opening blade damage", "113_s1_04": "Third blade damage",
    "113_s1_05": "Phoenix Dive damage", "113_s1_06": "Phoenix Dive healing",
    "113_prime_1": "Alternating Radiance",
    **{f"113_g1_{i:02d}": "Pursuit base damage" for i in range(1, 6)},
}


def install(relic):
    """Install the English copy at startup, before the first h113 batch."""
    if not relic.t38.ECHO or set(relic.CARDS) != set(CARDS):
        raise ValueError("English relic copy requires the complete V40 skill set")
    order = [n for n, _ in relic.TERMS.values()]
    if set(order) != set(TERMS):
        raise ValueError("Incompatible V40 term IDs")
    links = {**SHARED, **{TERMS[n][0]: n for n in order}}
    if sorted(links.values()) != sorted(relic.GLOSSARY.values()):
        raise ValueError("Incompatible V40 native glossary")
    relic.TITLE = TITLE
    relic.CARDS = {k: dict(v) for k, v in CARDS.items()}
    relic.TERMS = {TERMS[n][0]: (n, TERMS[n][1]) for n in order}
    relic.GLOSSARY = links


def localize(rows):
    """Finish the English journal, labels and comparison notes on these rows only."""
    journal = rows["RoleReliquaryCfgData"][0][2]
    if journal["id"] != 113:
        raise ValueError("Expected the Osiris journal")
    journal.update(name="Book of the Dead", introduction=(
        "Open the Book of the Dead. Spend Solar Projection on Blaze and Ward. "
        "After Ascension, alternate their follow-ups to gain Alternating Radiance."))
    for _, _, skill in rows["SkillLite/SkillInfo"]:
        skill["skillUIType"] = LABELS[skill["skillUIType"]]
    for _, pid, row in rows["SkillLiteParamData"]:
        row["note"] = NOTES[pid]
        if "growthTag" in row:
            row["growthTag"] = {"治疗": "Healing", "伤害": "Damage"}[row["growthTag"]]
