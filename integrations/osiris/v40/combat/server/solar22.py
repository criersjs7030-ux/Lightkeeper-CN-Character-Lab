"""Only transient h113 buffs in this practice world. No mission or account timers."""
import math

# Identified role-control rows in the CN BuffInfo snapshot, excluding mission mechanics.
CONTROL = frozenset((691,1055,1130,1131,1146,1147,1223,1775,1776,1780,1783,1784,1786,
                     1787,1789,1790,1793,1795,1796,1931,1939,2439,2570,2571,2628,2871,
                     2872,2873,2960,3426))
NEGATIVE = CONTROL | {1318,1767,1770,1773,2059,2060,2061,2093,2567,2568,2569,3289,3290,3291,3292}
OWNER_CDS = ('_support_until','_ward_until','_words_until','_wisdom_until','_law_at20',
             '_law_to20','_support_cap','_guard_until21',
             '_respond_until21','_prime_to20')

class Solar22:
    def clear_guard22(self):
        self.trim_shield22()
        self._support_scene22 = None
        self.unbuff(self.s.avatar_id,1037)

    def trim_shield22(self):
        import light23
        light23.clear(getattr(self.s, 'combat', None), self)

    def light_active23(self, now):
        if not self.active() or self._support_scene22 != self.scene22():
            return False
        self.hold22(now)
        return now < self._support_until

    def purge22(self,control_only=False):
        negatives=CONTROL if control_only else NEGATIVE
        count=0
        for owner,kind in list(self._native):
            if owner == self.s.avatar_id and kind in negatives:
                self.unbuff(owner,kind)
                count+=1
        self.s.log(f'h113 cleanse control_only={int(control_only)} cleared={count}')

    def begin_hold22(self,now):
        self.purge22()
        self._hold22=now
        self._hold_stop22=getattr(self.s.abilities,'until',now+30.) or now+30.
        self._hold_scene22=self.scene22()
        # Original natural deadline, before any paid sword shortens the form.
        self._natural26 = self._hold_stop22
        for bird in self._phoenix.values():
            bird.pop('bank26', None)
        self.hold22(now)

    def sword_bird26(self, now):
        self.hold22(now)
        if self._hold22 is None:
            return
        for root, bird in self._phoenix.items():
            if (not bird.get('enhanced27',True) or bird['cid'] is None or now + 1.e-7 >= bird['expiry']
                    or bird['targets21'].scene != self._hold_scene22):
                continue
            # Growth and lifetime are independent. Hitting the growth cap
            # never suppresses the remaining seconds of post-form stasis.
            bird['growth26'] = min(16, bird.get('growth26', 0) + 1)
            bird['bank26'] = min(18, bird.get('bank26', 0) + 1)
            self.s.log(f'h113 sword phoenix root={root} growth={bird["growth26"]} bank={bird["bank26"]}')

    def hold22(self,now,*,leaving=False):
        prior=self._hold22
        if prior is None:return
        if self._hold_scene22!=self.scene22():
            self._hold22=None
            return
        at=min(now,self._hold_stop22)
        dt=max(0.,at-prior)
        # Shift deadlines, never pulse clocks, projectile travel, gun gates, or enemy debuffs.
        for name in OWNER_CDS:
            end=getattr(self,name)
            if end<=prior:continue
            setattr(self,name,end+dt)
        if self.contracts.until>prior:self.contracts.until+=dt
        if self.astral25.until>prior:self.astral25.until+=dt
        side,last=self._last20
        if side is not None and last+8.>prior:self._last20=(side,last+dt)
        finish = leaving or now >= self._hold_stop22
        for bird in self._phoenix.values():
            if not bird.get('enhanced27',True):continue
            paused = bird.get('paused26', prior)
            # A second transformation cannot freeze the same second twice.
            if bird['end'] is not None and bird['expiry'] > prior:
                freeze = max(0., at - max(prior, paused))
                bird['expiry'] += freeze
                bird['end'] += freeze
            if finish:
                bank = bird.pop('bank26', 0)
                if (not bank or bird['expiry'] <= at or
                        bird['targets21'].scene != self._hold_scene22):
                    continue
                # Use the energy deadline even when the exit packet is late.
                until = min(self._natural26, at + bank)
                extra = max(0., until - max(at, paused))
                if extra > 0.:
                    bird['paused26'] = until
                    if bird['end'] is not None:
                        bird['expiry'] += extra
                        bird['end'] += extra
                    self.s.log(f'h113 phoenix retained={extra:.3f} bank={bank}')
        self._hold22=None if finish else max(prior,at)

    def push22(self):
        # Ordinary grounded enemies only. Walk a short known segment; never teleport across unknown ground.
        import combat
        s=self.s
        mgr=s.enemies
        origin=s.position
        if origin is None:return
        training=getattr(s,'training',None)
        if training and training.active() and training.config['still']:return
        if getattr(mgr,'practice113',False):
            lane=getattr(mgr,'lanes21',None)
            if lane and hasattr(lane,'repel22'):lane.repel22(origin)
            return
        if not hasattr(mgr,'ground'):return
        for eid in self._near(origin,4.):
            e=mgr.find(eid)
            if (not e or getattr(e,'flies',True) or e.led or e.arrival or e.post or e.strike
                or not math.isfinite(e.wait) or not getattr(e,'in_sight',False)
                or not e.prefab_id.startswith('Common_')
                or combat.table('BasePrefab/MonsterPrefab').get(e.prefab_id,{}).get('numericTier',6)>3):
                continue
            x,y,z=e.pos
            dx,dz=x-origin[0],z-origin[2]
            dist=math.hypot(dx,dz)
            if dist<.05 or abs(y-origin[1])>1.5:continue
            for length in (2.,1.5,1.,.5):
                tx,tz=x+length*dx/dist,z+length*dz/dist
                ty=mgr.ground.heights.get((round(tx),round(tz)))
                if ty is None or abs(ty-y)>.45:continue
                to=[tx,ty,tz]
                if not mgr.ground.knows(e.pos,to) or not mgr.allowed(e,to):continue
                if any(k!=eid and s.monsters.get(k,0)>0 and math.dist(p,to)<.85 for k,p in s.places.items()):continue
                mgr.walk(e,[to],'RunF')
                e.wait=max(e.wait,self._ward_at+.15)
                e.shoots=max(e.shoots,self._ward_at+.15)
                s.log(f'h113 ward repel distance={length:.1f}')
                break
