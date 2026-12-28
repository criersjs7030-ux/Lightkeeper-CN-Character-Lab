"""A second F edge for the local V40 profile, on the existing Eye input file.

The packet never supplies targeting, damage, talent rank or recorded attacks.
Both timestamps share the local combat clock. Only a live frame from this
particular Super may authorize one request.
"""
import math

import eye_input29
import talents38
from enhanced27 import FIRE, FLARE
from route_feed28 import FRAME, snapshot

REQUEST = 0x30484345


def intent(route, stamp, frame_time=None):
    """Pack a captured key press using the same layout as the PC binding."""
    return FRAME.pack(REQUEST, 113, route, 1, stamp,
                      stamp if frame_time is None else frame_time)


def accept(a, now, data):
    if not talents38.ECHO or not data or len(data) != FRAME.size:
        return False
    magic, role, route, state, stamp, lease = FRAME.unpack(data)
    if ((magic, role, state) != (REQUEST, 113, 1) or route not in (FIRE, FLARE)
            or not all(map(math.isfinite, (now, stamp, lease)))
            or not 0. <= now - stamp < .45 or not 0. <= stamp - lease < 1.25
            or lease <= 0 or stamp <= getattr(a, '_last_f40', -math.inf)):
        return False
    # A stale or empty press cannot replay later when a new hit arrives.
    a._last_f40 = stamp
    echo = getattr(a, 'echo40', None)
    if (echo is None or echo.started is None or lease < echo.started
            or not a.active() or not a.ready() or not a.talent20(6)
            or snapshot(a, now)[:2] != (route, True)):
        return False
    return bool(echo.activate(now))


def poll(a, now):
    if not talents38.ECHO:
        return False
    echo = getattr(a, 'echo40', None)
    if (echo is None or echo.started is None or not a.talent20(6)
            or not (a.super_on() or a.eye27.active(now))):
        return False
    try:
        data = eye_input29.live_file()
    except (OSError, RuntimeError, ValueError):
        return False
    return accept(a, now, data)
