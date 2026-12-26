"""Client-facing effects for the local h113 test. Combat remains server owned."""
import math
import time


def point(p):
    return (isinstance(p, (tuple, list)) and len(p) == 3 and
            all(isinstance(x, (int, float)) and math.isfinite(x) for x in p))


class OsirisNative:
    def clear_native(self):
        for owner, buff in list(getattr(self, '_native', {})):
            self.unbuff(owner, buff)
        if getattr(self, '_field', None):
            self.end_field()
        self._native = {}
        self._paths = {}
        self._arrivals = {}
        self._feedback_at = 0.

    def unbuff(self, owner, buff):
        cid = self._native.pop((owner, buff), None)
        if cid is not None and owner in self.s.guids:
            # Client CancelBuff is registered on the sync map. Keep detail
            # alive for OnFinalize (notably 3125.LeaveSkillFloatState).
            for field in ('BuffLite_syncBuffData', 'BuffLite_detailBuffData'):
                self.s.set_attr(owner, [field, cid], None)
            self.s.log(f'h113 buff remove={buff} cid={cid}')

    def buff(self, owner, buff, duration, *, stacks=1, limit=1, **custom):
        s = self.s
        self.unbuff(owner, buff)
        if owner not in s.guids or not self.ready():
            return
        stamp = time.time()
        cid = 11300000 + 2 * next(s.combat.numbers)
        self._native[owner, buff] = cid
        sync = dict(cid=cid, buffID=buff, buffLevel=1, stackNum=stacks, casterID=s.avatar_id.decode())
        detail = dict(cid=cid, maxStackNum=limit, casterCamp=2, startTime=stamp,
                      endTime=stamp + duration if duration > 0 else -1., duration=float(duration),
                      effectInterval=0., cancelType=0, KeepMaxDuration=0, targetID=owner.decode())
        if custom:
            detail['customArgs'] = custom
        s.set_attr(owner, ['BuffLite_syncBuffData', cid], sync)
        s.set_attr(owner, ['BuffLite_detailBuffData', cid], detail)
        s.log(f'h113 buff add={buff} cid={cid} duration={duration:g}')

    def hud(self, buff, count, cap, duration=None):
        """Update an existing BuffLite row in place. Keep one set of listeners."""
        s = self.s
        owner = s.avatar_id
        if not count:
            self.unbuff(owner, buff)
            return
        cid = self._native.get((owner, buff))
        if cid is None:
            self.buff(owner, buff, -1. if duration is None else duration, stacks=count, limit=cap)
        elif self.ready():
            s.set_attr(owner, ['BuffLite_syncBuffData', cid, 'stackNum'], count)
            if duration is not None:
                self.retime(cid, duration, duration)
        s.log(f'h113 hud buff={buff} stacks={count}')

    def retime(self, cid, duration, left):
        # The HUD clamps the displayed remaining time to the supplied duration.
        path = ['BuffLite_detailBuffData', cid]
        self.s.set_attr(self.s.avatar_id, [*path, 'duration'], float(duration))
        self.s.set_attr(self.s.avatar_id, [*path, 'endTime'], time.time() + left)

    def extend_support(self, now):
        new_end = min(self._support_cap, self._support_until + 2.)
        if new_end <= self._support_until:
            return
        self._support_until = new_end
        cid = self._native.get((self.s.avatar_id, 2703))
        if cid and self.ready():
            self.retime(cid, new_end - (self._support_cap - 15.), new_end - now)

    def flare_path(self, root, d, now):
        key = (1845, root)
        if key not in self._pending or key in self._paths:
            return
        # 1018 reports its actual launch point, direction, and (for a lock)
        # 985's target. Never use the preview as an authoritative impact.
        a, direction = d.get(106), d.get(107)
        if not point(a) or not point(direction) or not .5 < math.hypot(*direction) < 1.5:
            return
        end = (d.get(4) or {}).get(7) if isinstance(d.get(4), dict) else None
        if not point(end) or not .5 < math.dist(a, end) <= 32.:
            end = [x + v*14. for x, v in zip(a, direction)]
        duration = min(.85, max(.38, math.dist(a, end)/22.))
        self._pending[key] = (now + duration + .12, *self._pending[key][1:])
        self.travel(key, 'e104a1_pro', a, end, now, duration, .34)

    def travel(self, key, effect, a, b, now, duration, scale):
        self._paths[key] = (effect, tuple(a), tuple(b), now, duration, scale)
        self.s.log(f'h113 flight skill={key[0]} duration={duration:.2f}')
        self.render_path(key, now)

    def render_path(self, key, now):
        effect, a, b, start, duration, scale = self._paths[key]
        f = min(1., max(.12, (now-start)/duration))
        xyz = [x + (y-x)*f for x, y in zip(a, b)]
        xyz[1] -= .85  # fx() adds this for effects at an entity's feet
        self.fx(effect, xyz, .16, scale * (.55 if f < .2 else 1.))
        if f >= 1.:
            del self._paths[key]

    def tick_paths(self, now):
        for key in list(self._paths):
            self.render_path(key, now)
        for key, (target, hit) in list(self._arrivals.items()):
            if key not in self._paths:
                del self._arrivals[key]
                if key in self._pending:
                    self._resolve(key, target, hit, now, 'client')

    def field_event(self, command, data):
        if self.ready():
            self.s.entity_call('SkillLite.HandleTotalSkillLiteEventFromRPC',
                               [[self.s.avatar_id.decode(), command, data]], eid=self.s.avatar_id)

    def start_field(self, root):
        self.end_field()
        me = self.s.avatar_id.decode()
        self._field = 11300000 + 2 * next(self.s.combat.numbers)
        self.field_event(2, {1:self._field, 2:me, 3:root, 50:me, 11:1035})

    def end_field(self):
        if self._field is not None:
            self.field_event(10, {1:self._field})
            self._field = None

    def lock_target(self, target, now):
        self._locked = target
        self._ward_at = now + .29
        if self._field:
            self.field_event(4, {1:self._field, 21:target.decode(), 16:[{21:target.decode()}]})
        self.s.log(f'h113 lock id={target!r} left={self._ward_left}')
        self.tip(self.text("lock", count=self._ward_left))
        x,y,z = self.s.position
        angle = self.s.yaw + (self._ward_left - 2)*2.0944
        u,v,w = self.s.places[target]
        self.fx('e113a1_circle_preview', (u,v+.35,w), .42, .55)
        self.travel((1851, self._ward_root, self._ward_left), 'e113a2_enhance_bullet',
                    (x+.8*math.cos(angle), y+1.6, z-.8*math.sin(angle)),
                    (u, v+1.2, w), now, .29, 2.2)
