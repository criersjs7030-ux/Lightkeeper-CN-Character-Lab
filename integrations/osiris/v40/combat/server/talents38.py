"""Optional CN training preset. No changes to saved talents or ownership."""
import os
ECHO = os.environ.get('H113_TALENTS40') == '1'
SPLIT = ECHO or os.environ.get('H113_TALENTS39') == '1'
TRIAL = SPLIT or os.environ.get('H113_TALENTS38') == '1'

# V39 assigns every source to exactly one talent. V38 remains a control.
ORB_HIT = 2.4
RING_WEAPON = 1.24
FINISHER = 2.5
RESONANCE = 1.4

# Bonuses are additive within the same source. A recorded gun hit already
# includes its original multipliers. Never multiply those a second time.
FIRE_DIRECT = .35
SPREAD = .25
FEATHER = .19
BREAK = .20
CHASE = .25
MIDDLE_BLADES, MIDDLE_REFUND, MIDDLE_CAP = 15, 6., 84.
FIRE_UPGRADE = .25
OVERLOAD = .25
CYCLED = .30
GUN_LAW = .08 if TRIAL else .15
SKILL_LAW = .15

def mark_factors(actor, cycled):
    if not TRIAL:
        return 1., .5 if actor.talent20(1) else 0.
    weak = 1. + (BREAK if actor.talent20(2) else 0.)
    if SPLIT:
        return weak, SPREAD if actor.talent20(1) else 0.
    if cycled and actor.talent20(5):
        weak += CYCLED
    extra = (SPREAD if actor.talent20(1) else 0.) + (OVERLOAD if actor.talent20(4) else 0.)
    return weak, extra
