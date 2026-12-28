"""Typed communication from accepted local cast events to the standalone renderer."""
import os, math, struct, tempfile
from pathlib import Path
from wing20 import clock20

MAGIC=0x3243474F
TAP, ENTER, FINISH, ABORT, CLEAR=0,1,2,3,4
VALID=(0,1841,1848,1842,1845,1849,1851)
FORMAT=struct.Struct('<4I3d')
assert FORMAT.size==40

def motion_record(skill, mode, start, end, now):
    if skill not in VALID or mode not in range(5): raise ValueError('unknown gesture')
    if not all(math.isfinite(v) and v >= 0 for v in (start,end,now)): raise ValueError('time')
    if mode in (FINISH,ABORT):
        if not start <= end <= now:raise ValueError('order')
    elif mode==ENTER and (not start or end or start>now):raise ValueError('hold')
    return FORMAT.pack(MAGIC,113,skill,mode,start,end,now)

def cast16_notify(skill, mode=TAP, start=0.):
    root=Path(__file__).resolve().parent
    # No writes in import tests, exported data or other profiles.
    if root.name!='server_hand23' or root.parent.name!='play_avatar16':return 0.
    from roster18 import require_profile
    now=0.
    try:
        dest=require_profile(root).with_name('gesture23.bin')
        if dest.is_symlink():return 0.
        now=clock20()
        if mode in (TAP,ENTER,CLEAR) or not start:start=now
        blob=motion_record(skill,mode,start,now if mode in (FINISH,ABORT) else 0.,now)
        f=tempfile.NamedTemporaryFile(dir=dest.parent,prefix='gesture20-',delete=False)
        tmp=Path(f.name)
        try:
            with f:f.write(blob)
            os.replace(tmp,dest)
        finally:
            tmp.unlink(missing_ok=True)
    except (OSError,ValueError,AttributeError):pass
    return now

# Isolated local renderer. Only already accepted h113 super movement events.
DAWN23=struct.Struct('<IId')
def movement_record23(skill,stamp):
    if skill not in (0,171,1849,2204,2207,2208) or not math.isfinite(stamp) or stamp < 0:
        raise ValueError('Invalid Dawnblade movement')
    return DAWN23.pack(0x334E5744,skill,stamp)

def pose_notice23(skill, stamp, previous):
    """A sword stroke can continue its own fresh form, never start one."""
    if skill != 2203:
        return movement_record23(skill, stamp)
    if not previous or len(previous) != DAWN23.size:
        return None
    tag, kind, start = DAWN23.unpack(previous)
    if tag != 0x334E5744 or kind != 171 or not start > 0:
        return None
    # Match the renderer's 171 lifetime. Don't reclaim a stale transform,
    # overwrite a dash/dive/hover or transmit 2203 as a movement skill.
    if not .10 <= stamp - start < 1.80:
        return None
    return movement_record23(171, stamp)

# Only a successful in-process publication can be renewed. A previous
# session's file cannot authorize a stroke, even just after a restart.
_shown23 = None

def notify_movement23(skill):
    global _shown23
    if skill != 2203:
        # Retire before attempting I/O, including on a failed leave write.
        _shown23 = None
    home=Path(__file__).resolve().parent
    if home.name!='server_hand23' or home.parent.name!='play_avatar16':return
    from roster18 import require_profile
    try:
        dest=require_profile(home).with_name('dawn23.bin')
        if dest.resolve()!=dest or (dest.exists() and (not dest.is_file() or dest.stat().st_nlink!=1)):
            return
        frame=pose_notice23(skill,clock20(),_shown23)
        if frame is None:return
        if skill == 2203:
            with dest.open('rb') as prior:
                if prior.read(DAWN23.size + 1) != _shown23:
                    _shown23 = None
                    return
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=dest.parent,prefix='dawn23-',delete=False) as stream:
                tmp=Path(stream.name)
                stream.write(frame)
            os.replace(tmp,dest)
            _shown23 = frame if skill in (171,2203) else None
        finally:
            if tmp is not None:tmp.unlink(missing_ok=True)
    except (OSError,RuntimeError,ValueError,AttributeError):
        # The previous notice has a bounded lifetime. Never interrupt combat.
        return
