"""Geometry and test-only values for the early shield record 207.

The original seven tooltips contain numeric placeholders, not these values.
"""
from math import sin, cos, dist

CD = {228: 10., 1632: 9., 2540: 65.}
SLOT = {228: (50,100.),1632: (51,20.),2540: (3,300.)}
SHIELD_SECS, DRAIN, BLOCK_DRAIN = 6., 100./14., 5.
PICK_RADIUS, DROP_SECS, BLUE_SECS, BLUE_FRACTION = 2.5, 12., 7., .3
THROWS, RECHARGE, REFUND = 2., 5., .5


def project(origin, yaw, target):
    dx, dy, dz = (b-a for a,b in zip(origin,target))
    return dx*sin(yaw)+dz*cos(yaw), dx*cos(yaw)-dz*sin(yaw), dy


def in_plane(origin, yaw, target):
    front, side, up = project(origin, yaw, target)
    return 0. <= front <= 2.1 and abs(side) <= 2.3 and abs(up) <= 2.6


def blocks(origin, yaw, shooter):
    # The projectile segment ending at the player must cut the front rectangle.
    front, side, up = project(origin, yaw, shooter)
    return front >= .7 and abs(side) <= 1.35*front and abs(up) <= 1.8*front


def select(origin, yaw, places, reach, locked=None):
    if locked is not None:
        return locked if locked in places and dist(origin,places[locked]) <= reach else None
    def candidates():
        for key,p in places.items():
            front, side, up = project(origin, yaw, p)
            if 0.<=front and abs(side) <= max(1.4,front*.9) and abs(up)<=3. and dist(origin,p)<=reach:
                yield key
    return min(candidates(), key=lambda k:dist(origin,places[k]),default=None)


def rebound(first, places):
    # Do not double-hit the same target in one throw.
    remaining = dict(places)
    result = []
    while first in remaining and len(result) < 5:
        result.append(first)
        p = remaining.pop(first)
        first = min((k for k in remaining if dist(remaining[k],p)<=8.),key=lambda k:dist(remaining[k],p),default=None)
    return result
