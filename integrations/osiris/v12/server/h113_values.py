"""V12 PvE estimates, scaled from the 104_a1_02 curve."""
from collections import namedtuple

Stats = namedtuple('Stats', 'burn flare weak_bonus initial_heal heal_tick precision_heal ward '
                           'sword finisher dive dive_heal light')
LEVELS = {
    1: Stats(65, 75, 30, 35, 20, 25, 55, 100, 160, 110, 35, 450),
    2: Stats(70, 81, 32, 38, 22, 27, 59, 108, 173, 119, 38, 600),
    3: Stats(77, 89, 35, 41, 24, 30, 65, 118, 189, 130, 41, 750),
    4: Stats(83, 96, 38, 45, 26, 32, 70, 128, 205, 141, 45, 900),
    5: Stats(90, 104, 42, 49, 28, 35, 76, 139, 222, 153, 49, 1050),
    6: Stats(98, 113, 45, 53, 30, 38, 83, 150, 240, 165, 53, 1200),
    7: Stats(106, 122, 49, 57, 33, 41, 90, 163, 261, 179, 57, 1350),
    8: Stats(115, 133, 53, 62, 35, 44, 97, 177, 283, 195, 62, 1500),
    9: Stats(125, 144, 58, 67, 38, 48, 106, 192, 307, 211, 67, 1650),
    10: Stats(135, 156, 62, 73, 42, 52, 114, 208, 333, 229, 73, 1800),
    11: Stats(147, 170, 68, 79, 45, 57, 124, 226, 362, 249, 79, 1950),
    12: Stats(159, 184, 74, 86, 49, 61, 135, 245, 392, 270, 86, 2100),
    13: Stats(173, 200, 80, 93, 53, 67, 146, 266, 426, 293, 93, 2250),
    14: Stats(188, 217, 87, 101, 58, 72, 159, 289, 462, 318, 101, 2400),
    15: Stats(203, 235, 94, 110, 63, 78, 172, 313, 501, 344, 110, 2550),
    16: Stats(221, 255, 102, 119, 68, 85, 187, 340, 544, 374, 119, 2700),
    17: Stats(241, 278, 111, 130, 74, 93, 204, 370, 592, 407, 130, 2950),
    18: Stats(260, 300, 120, 140, 80, 100, 220, 400, 640, 440, 140, 3200),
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
