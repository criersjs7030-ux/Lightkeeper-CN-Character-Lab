"""Local H113 replay. Only successful receipts from this particular super are copied."""
from collections import deque
from dataclasses import dataclass
import math

WINDOW = 4.
SCALE = .5
SWORD, RESONANCE, SHOT, MARK = 40061, 40062, 40063, 40064


@dataclass(frozen=True, slots=True)
class Credit:
    at: float
    source: int
    amount: float
    target: object
    owner: object
    primary: bool


class Echo40:
    def __init__(self, actor):
        self.a = actor
        self.motion = None
        self.started = self.scene = self.route = None
        self.used = False
        self.history = deque(maxlen=4096)
        self.queue = deque()
        self.until = self.trigger = 0.
        self.focus = None

    def visual(self, name, *args):
        if self.motion is None:
            return
        try:
            getattr(self.motion, name)(*args)
        except Exception as error:
            self.a.s.log(f'h113 echo40 motion {name} unavailable {type(error).__name__}: {error}')
            obj,self.motion = self.motion,None
            if name != 'cancel':
                try: obj.cancel()
                except Exception as cleanup:
                    self.a.s.log(f'h113 echo40 cleanup failed {type(cleanup).__name__}')

    def cancel(self):
        self.visual('cancel')
        self.__init__(self.a)

    def begin(self, now, route):
        self.cancel()
        if not self.a.talent20(6):
            return
        self.started, self.route, self.scene = now, route, self.a.scene22()
        from motion40 import Motion40
        self.motion = Motion40(self.a)

    def recording(self, now):
        a = self.a
        if self.started is None or self.used or now < self.started or not a.active():
            return False
        if a.scene22() != self.scene or not a.talent20(6):
            return False
        if self.route == 1845:
            return a.eye27.active(now)
        return a._in_form20 and a.super_on() and not getattr(a.s.abilities,'leaving',False) and now < a.s.abilities.until

    def prune(self, now):
        while self.history and self.history[0].at < now-WINDOW:
            self.history.popleft()

    def credit(self, now, source, amount, target, owner, primary=True):
        if not self.recording(now) or not math.isfinite(amount) or amount <= 0.:
            return
        if source not in ((SWORD, RESONANCE) if self.route==1842 else (SHOT, MARK)):
            return
        self.prune(now)
        self.history.append(Credit(now,source,amount,target,owner,primary))

    def activate(self, now):
        if not self.recording(now):
            return False
        self.prune(now)
        if not self.history:
            self.a.tip('时间分身    尚无可重现的攻击')
            return False
        self.used = True
        self.trigger, self.until = now, now + WINDOW
        # Exact four-second displacement, including quiet intervals. The copy
        # is immutable: further hits cannot enter it or generate another copy.
        self.queue, self.history = self.history, deque(maxlen=4096)
        self.visual('start',now)
        self.a.s.log(f'h113 echo40 route={self.route} events={len(self.queue)} t={now:.6f}')
        self.a.tip('律法    时间分身  4秒')
        return True

    def select(self, item):
        a,s = self.a,self.a.s
        def valid(eid,body):
            return s.enemies.find(eid) is body and a._valid(eid)
        if not item.primary:
            # Splash receipts can never collapse onto the new primary.
            if self.focus is not None and self.focus[0] == item.target:return None
            return item.target if valid(item.target,item.owner) else None
        if self.focus and valid(*self.focus):return self.focus[0]
        original = item.target if valid(item.target, item.owner) else None
        origin = s.position
        if not origin:return original
        yaw = getattr(s,'yaw',None)
        if yaw is None or not math.isfinite(yaw):return original
        x,z = math.sin(yaw),math.cos(yaw)
        scoped=[]
        for eid in a._near(origin,130.):
            if eid==item.target and not original:continue
            px,py,pz=(v-o for v,o in zip(s.places[eid],origin))
            distance=math.hypot(px,pz)
            direction=(x*px+z*pz)/max(distance,.01)
            if direction >= .985 and abs(py)<max(6.,distance*.75):
                scoped.append((direction,-distance,eid))
        if scoped:return max(scoped)[2]
        return original

    def direct(self, target):
        # A new player hit is also an explicit request to switch targets.
        if self.until and self.a._valid(target):
            self.focus=(target,self.a.s.enemies.find(target))

    def advance(self, now):
        if self.started is None:return
        a,s = self.a,self.a.s
        if not a.active() or a.scene22()!=self.scene or not a.talent20(6):
            self.cancel()
            return
        if not self.used:
            if not self.recording(now):self.cancel()
            else:self.prune(now)
            return
        # A normal form exit must not cancel pending attacks. A scene change,
        # loss of ownership or a training-target reset always does.
        if now>self.until+.5:
            self.cancel()
            return
        self.visual('advance',now)
        while self.queue and self.queue[0].at + WINDOW <= now + 1e-8:
            item = self.queue.popleft()
            target = self.select(item)
            if target is None:continue
            if item.primary:self.focus=(target,s.enemies.find(target))
            x,y,z=s.places[target]
            amount=item.amount*SCALE
            if item.primary:self.visual('impact',now,target,item.source)
            s.damage(target,{27:[x,y+1.,z]},amount,weak=item.source==MARK,how=item.source)
            s.log(f'h113 echo40 hit={item.source} amount={amount:.6f} due={item.at+WINDOW:.6f} t={now:.6f}')
            if not a.active() or a.scene22()!=self.scene:
                self.cancel()
                return
        if now+1e-8>=self.until:
            self.cancel()
