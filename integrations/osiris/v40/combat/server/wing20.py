"""Local-only visual feed. The renderer interpolates one continuous moving mesh.
Fixed-length typed coordinates, no game commands, process access or network.
"""
import math, os, struct, tempfile
from pathlib import Path

MAGIC=0x30574750
HEADER=struct.Struct('<IIQd')
RECORD=struct.Struct('<IId27f4x')
LIMIT=10
REFRESH=.12
assert HEADER.size==24 and RECORD.size==128

def origin20(start, end, bump, phase, lengths):
    """Reparameterize the curved path by distance, preserving exact endpoints."""
    t=min(1., max(0., phase))
    if 0. < t < 1. and lengths[-1] > 1.e-6:
        from bisect import bisect_left
        goal=lengths[-1]*t
        k=bisect_left(lengths, goal, 1)
        step=max(1.e-9,lengths[k]-lengths[k-1])
        u=min(1.,max(0.,(goal-lengths[k-1])/step))
        # Interpolate inverse arc length with matching endpoint velocities.
        # Piecewise-linear timing had a small speed step every 1/16 segment.
        def slope(index):
            speed=math.sqrt(sum((b-a+(4.-.5*index)*d)**2 for a,b,d in zip(start,end,bump)))
            return min(2.5,16.*step/max(1.e-8,speed))
        u+=u*(1.-u)*((1.-u)*(slope(k-1)-1.)-u*(slope(k)-1.))
        t=(k-1+u)/16.
    return [u+t*(v-u)+4.*t*(1.-t)*w for u,v,w in zip(start,end,bump)]

def clock20():
    # The native renderer uses this counter, not the wall clock.
    import ctypes
    count, freq = ctypes.c_longlong(), ctypes.c_longlong()
    api = ctypes.windll.kernel32
    if not api.QueryPerformanceCounter(ctypes.byref(count)) or not api.QueryPerformanceFrequency(ctypes.byref(freq)):
        raise OSError('Missing performance counter')
    return count.value/freq.value

def record20(flights, stamp, now, serial):
    out=[]
    for info in flights:
        born=stamp-(now-info['born'])
        elapsed=now-info['born']
        if not (0.<=elapsed<info['duration']<=15.):continue
        xyz=tuple(v+d for v,d in zip(info['last'],info['offset']))
        data=info['a']+xyz+info['bend']+tuple(info['lengths'])
        if len(data)!=26 or not all(math.isfinite(x) and abs(x)<1.e6 for x in data):
            continue
        out.append(RECORD.pack(info['id']&0xffffffff,min(10,len(info['charges'])),born,info['duration'],*data))
        if len(out)==LIMIT:break
    return HEADER.pack(MAGIC,len(out),serial,stamp)+b''.join(out)+bytes((LIMIT-len(out))*RECORD.size)

class FlightFeed:
    def __init__(self):
        self.path=None
        self.serial=0
        self._last=-math.inf
        self._sent=None
        self.failed=False
        directory=Path(__file__).resolve().parent
        if directory.name=='server_hand23' and directory.parent.name=='play_avatar16':
            import roster18
            self.path=roster18.require_profile(directory).with_name('wing23.bin')

    def publish(self, owner, now, *, force=False):
        if self.path is None:return
        # Only 824 summons travel through this channel. QV has a physical 1018.
        items=list(owner._master17.values())[:LIMIT]
        if not items and not self._sent:return
        current=tuple((x['id'],len(x['charges']),x['last']) for x in items)
        if current==self._sent and (not items or now-self._last < REFRESH):return
        if not force and now-self._last<.015:return
        try:
            self.serial+=1
            frame=record20(items,clock20(),now,self.serial)
            if self.path.is_symlink():raise OSError('symbolic file')
            f=tempfile.NamedTemporaryFile(dir=self.path.parent, prefix='wing20-',delete=False)
            temp=Path(f.name)
            try:
                with f:
                    f.write(frame)
                try:
                    os.replace(temp,self.path)
                except PermissionError:
                    # A second process can hold the previous name briefly.
                    # One immediate retry only: never block the combat tick.
                    os.replace(temp,self.path)
            finally:
                temp.unlink(missing_ok=True)
            self._sent=current
            self._last=now
            self.failed=False
        except (OSError,ValueError,OverflowError,struct.error) as e:
            if not self.failed:owner.s.log('h113 visual record unavailable '+type(e).__name__)
            self.failed=True
