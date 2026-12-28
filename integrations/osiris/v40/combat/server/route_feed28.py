"""Transient HUD clocks for the standalone H113 practice renderer only."""
import math
import os
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

from enhanced27 import FIRE, FLARE, WINDOW

FRAME = struct.Struct('<4I2d')
MAGIC = 0x38324653
assert FRAME.size == 32
Q_LEASE = 1.25  # No F selection plus a short positive lease = first Q ready.


def ready_q35(a, now, cost):
    """Only outline the live primer. Do not touch charge, bindings or buffs."""
    if (not a.active() or not a.ready() or a.mode or a._aim20 is not None
            or a._in_form20 or a.super_on() or a.eye27.active(now)
            or a.energy < cost or a.enhanced27.owner(now) is not None):
        return False
    data=a.s.abilities.known
    q=data.get('SkillLite_skillData',{}).get(1841,{})
    slot=data.get('Slot_slotData',{}).get(51,{})
    return bool(q.get('button')==10 and q.get('enable') and slot.get('skillID')==1841
                and not slot.get('disable') and not slot.get('forbid'))


def snapshot(a, now):
    if a.active():
        if a.eye27.active(now):
            return FLARE, True, 0.
        if a.super_on() and a._in_form20 and now < getattr(a.s.abilities,'until',math.inf):
            return FIRE, True, 0.
        skill = a.enhanced27.route28(now)
        if skill:
            return skill, False, min(WINDOW, a.enhanced27.left28(now))
    return 0, False, 0.


def frame(route, active, seconds, stamp, muted=False, *, qready=False):
    if (not math.isfinite(stamp) or stamp <= 0 or route not in (0,FIRE,FLARE)
            or not math.isfinite(seconds) or (not route and active) or (muted and (active or not route))
            or (route and qready)
            or (seconds!=0. if active or not route else not 0.<seconds<=WINDOW)):
        raise ValueError('Invalid local HUD state')
    # Preserve the 32-byte format. Older readers ignore route 0 entirely.
    return FRAME.pack(MAGIC,113,route,2 if muted else int(active),stamp,stamp+(Q_LEASE if qready else seconds))


def write_frame(root, data):
    from roster18 import require_profile
    dst=require_profile(root).with_name('route28.bin')
    if dst.is_symlink() or dst.resolve()!=dst or (dst.exists() and dst.stat().st_nlink!=1):
        raise ValueError('Not a private HUD clock')
    with NamedTemporaryFile(dir=dst.parent,prefix='.route28-',delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data)
            f.close()
            os.replace(tmp,dst)
        finally:
            tmp.unlink(missing_ok=True)


class Feed28:
    """Never extend an unlock while repainting. An active form uses short leases."""
    def __init__(self, sink=None, clock=None):
        self.last=None
        self.sink=sink
        self.clock=clock
        if sink is None:
            root=Path(__file__).resolve().parent
            if root.name=='server_hand23' and root.parent.name=='play_avatar16':
                self.sink=lambda data:write_frame(root,data)

    def publish(self, state, now, *, muted=False, qready=False):
        if self.sink is None:return
        route,active,seconds=state
        # Use the exact combat deadline across redraws and held secondary inputs.
        if self.last is not None:
            prior,lit,end,sent,dim,prior_q=self.last
            if (route,active,muted,qready)==(prior,lit,dim,prior_q) and now>=sent:
                if active or qready:
                    if now-sent<.40:return
                elif not route or abs(end-(now+seconds)) < .000001:return
        try:
            # Production monotonic time and clock20 use the same QPC
            # epoch. Do not add the cost of a release to its selection time.
            stamp=now if self.clock is None else self.clock()
            self.sink(frame(route,active,seconds,stamp,muted,qready=qready))
            self.last=(route,active,now+seconds,now,muted,qready)
        except (OSError,RuntimeError,ValueError):
            # Cosmetic I/O cannot cancel an accepted cast or change energy.
            return
