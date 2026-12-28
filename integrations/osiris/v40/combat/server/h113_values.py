"""Local PvE estimates, not official h113 values.
V22 uses the practice table's 309_a1_12 for sustain and the 301_s1_01
growth ratios for all three super hits, rounded to the displayed unit.
Dawn revision V33 doubles each V31 displayed sword and finisher value,
including the previous rounding at intermediate levels. The direct QV
impact alone is scaled from 75..300 to 1125..4500. Weak-point breaks and
overloading stay separate.
"""
from collections import namedtuple

Stats = namedtuple('Stats', 'burn flare weak_bonus initial_heal heal_tick precision_heal ward '
                           'sword finisher dive dive_heal light pulse')
LEVELS = {
    1: Stats(65, 1125, 80, 35, 38, 25, 90, 600, 960, 220, 35, 450, 130),
    2: Stats(70, 1215, 86, 38, 41, 27, 97, 648, 1038, 238, 38, 600, 140),
    3: Stats(77, 1335, 94, 41, 44, 30, 106, 708, 1134, 260, 41, 750, 153),
    4: Stats(83, 1440, 102, 45, 48, 32, 115, 768, 1230, 282, 45, 900, 166),
    5: Stats(90, 1560, 111, 49, 52, 35, 125, 834, 1336, 306, 49, 1050, 181),
    6: Stats(98, 1695, 120, 53, 56, 38, 135, 900, 1440, 330, 53, 1200, 195),
    7: Stats(106, 1830, 130, 57, 61, 41, 147, 978, 1566, 359, 57, 1350, 212),
    8: Stats(115, 1995, 142, 62, 66, 44, 159, 1062, 1698, 389, 62, 1500, 230),
    9: Stats(125, 2160, 154, 67, 72, 48, 173, 1152, 1842, 422, 67, 1650, 250),
    10: Stats(135, 2340, 166, 73, 78, 52, 187, 1248, 1998, 458, 73, 1800, 270),
    11: Stats(147, 2550, 181, 79, 85, 57, 203, 1356, 2170, 497, 79, 1950, 294),
    12: Stats(159, 2760, 196, 86, 92, 61, 221, 1470, 2352, 539, 86, 2100, 319),
    13: Stats(173, 3000, 213, 93, 100, 67, 239, 1596, 2554, 585, 93, 2250, 346),
    14: Stats(188, 3255, 231, 101, 108, 72, 260, 1734, 2776, 636, 101, 2400, 376),
    15: Stats(203, 3525, 250, 110, 118, 78, 282, 1878, 3006, 689, 110, 2550, 407),
    16: Stats(221, 3825, 272, 119, 127, 85, 306, 2040, 3264, 748, 119, 2700, 442),
    17: Stats(241, 4170, 296, 130, 139, 93, 333, 2220, 3552, 814, 130, 2950, 481),
    18: Stats(260, 4500, 320, 140, 150, 100, 360, 2400, 3840, 880, 140, 3200, 520),
}
SLOTS = (21, 22, 1)  # Q, V, super
SKILL_SLOT = {1841: 21, 1842: 21, 1845: 21, 1848: 22, 1849: 22, 1851: 22,
              171: 1, 2203: 1, 2204: 1, 2207: 1, 2208: 1}


def _level(session, slot):
    levels = getattr(getattr(session, 'relics', None), 'levels', {}).get('h113', {})
    n = levels.get(slot, levels.get(str(slot), 1))
    return n if type(n) is int and n in LEVELS else 1


def owner_levels(session):
    return tuple(_level(session, slot) for slot in SLOTS)


def combat_row(session, skill):
    slot = SKILL_SLOT.get(skill)
    if slot is None or session.characters.role != 'h113':
        return LEVELS[1]
    return LEVELS[_level(session, slot)]
