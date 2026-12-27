"""Historical 101/107 text rules, in an isolated h113 practice session.
All tuning below is provisional. Native button/animation IDs identify carriers only.
"""
import math
import time


PASSIVE = 813
TUNE = {
  "cap": 100, "hit": 5, "kill": 15, "air_time": 8, "air_cd": 10, "extend": 1.5,
  "dive_cap": 30, "heal_per": 2, "sun_cd": 10, "sun_time": 5, "sun_cap": 40,
  "radius": 3, "radius_per": 0.05, "tick": 130, "slow": 0.3, "blast_radius": 3,
  "blast_damage": 450, "zone_bonus": 0.2, "eye_bonus": 0.25, "eye_time": 10,
  "eye_cap": 50, "eye_seconds": 0.1, "eye_cd": 60
}
INITIAL=0.
HOVER,DIVE,FLARE,EYE=2208,2207,1845,1848
KEYS={HOVER:10,DIVE:0,FLARE:9,EYE:12,PASSIVE:0}
SLOTS={HOVER:58,DIVE:57,FLARE:53,EYE:50}

def point(p):
    return (isinstance(p, (tuple, list)) and len(p) == 3 and
            all(isinstance(x, (int, float)) and math.isfinite(x) for x in p))

class AirKit:
    def __init__(self,session):
        self.s=session
        self.reset()

    def ready(self):
        return getattr(self.s, 'avatar_id', None) in getattr(self.s, 'guids', {})

    def active(self):
        s = self.s
        return s.characters.role == 'h113' and s.arrived and not s.beginner and not s.combat.dead

    def tip(self, text):
        if self.ready():
            self.s.entity_call('ShowTips', text, eid=self.s.avatar_id)

    def sync_slot(self, slot, value):
        a = self.s.abilities
        record = a.known.get('Slot_slotData', {}).get(slot)
        if record:
            record['curEnergy'] = float(value)
            a.charge({'FireType': slot}, value)

    def gun_hit(self, cid, target):
        if not self.active() or cid not in self.bullets or (cid,target) in self.fired:
            return False
        self.fired[cid,target] = time.monotonic()
        return True

    def damage(self, target, hit, base, skill, weak=False):
        s = self.s
        before = s.monsters.get(target, 0)
        if before <= 0 or target not in s.places:
            return False
        enemy = s.enemies.find(target)
        if not enemy or enemy.immune or s.guarded(target):
            return False
        hit = hit or {}
        pos = hit.get(27)
        if not (isinstance(pos, (tuple,list)) and len(pos)==3 and
                all(isinstance(x,(int,float)) and math.isfinite(x) for x in pos)):
            x,y,z = s.places[target]
            pos = [x,y+1.,z]
        place = s.abilities.place(skill)
        s.damage(target, {**hit, 27:list(pos)}, base * s.combat.skilled(place), weak=weak, how=skill)
        after = s.monsters.get(target,0)
        if before > after:
            s.log(f'air107 damage skill={skill} lost={before-after:.2f} hp={after:.2f}')
            return True
        return False

    def fx(self, name, pos, life, scale=1., key=None):
        if not self.ready() or pos is None:
            return
        if key is None:
            self.fx_number = (self.fx_number + 1) % 32
            key = f'air107_fx_{self.fx_number}'
        x,y,z = pos
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key, name, [float(x),float(y)+.85,float(z)],
                           [0.,0.,0.], float(life), [float(scale)]*3, eid=self.s.avatar_id)

    def unbuff(self, owner, buff):
        cid = self._native.pop((owner, buff), None)
        if cid is not None and owner in self.s.guids:
            # Client CancelBuff is registered on the sync map. Keep detail
            # alive for OnFinalize (notably 3125.LeaveSkillFloatState).
            for field in ('BuffLite_syncBuffData', 'BuffLite_detailBuffData'):
                self.s.set_attr(owner, [field, cid], None)
            self.s.log(f'air107 buff remove={buff} cid={cid}')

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
        s.log(f'air107 buff add={buff} cid={cid} duration={duration:g}')

    def travel(self, key, effect, a, b, now, duration, scale):
        self._paths[key] = (effect, tuple(a), tuple(b), now, duration, scale)
        self.s.log(f'air107 flight skill={key[0]} duration={duration:.2f}')
        self.render_path(key, now)

    def render_path(self, key, now):
        effect, a, b, start, duration, scale = self._paths[key]
        f = min(1., max(.12, (now-start)/duration))
        xyz = [x + (y-x)*f for x, y in zip(a, b)]
        xyz[1] -= .85  # fx() adds this for effects at an entity's feet
        self.fx(effect, xyz, .16, scale * (.55 if f < .2 else 1.))
        if f >= 1.:
            del self._paths[key]

    def _heal(self, amount, source):
        c = self.s.combat
        if not c.life or c.dead:
            return 0.
        before = c.life['hp']
        c.heal(amount)
        gain = c.life["hp"]-before
        self.s.log(f'air107 heal skill={source} hp=+{gain:.2f}')
        return gain

    def _valid(self, target):
        s = self.s
        if target not in s.places or s.monsters.get(target, 0) <= 0:
            return False
        enemy = s.enemies.find(target)
        return bool(enemy and not enemy.immune and not s.guarded(target))

    def _near(self, origin, radius):
        if origin is None:
            return []
        close = []
        for mob, pos in self.s.places.items():
            distance = math.dist(origin, pos)
            if distance <= radius and self._valid(mob):
                close.append((distance, mob))
        return [mob for _, mob in sorted(close)]


    def tick_paths(self,now):
        for key in list(self._paths):
            self.render_path(key,now)

    def reset(self):
        for owner,buff in list(getattr(self,'_native',{})):
            self.unbuff(owner,buff)
        self._native, self._paths = {}, {}
        self.started, self.effects, self.bullets, self.shots = {}, {}, {}, {}
        self.fired, self.released = {}, set()
        self.passive_cid = self.fx_number = 0
        self.sweep_at = 0.
        self.energy=INITIAL
        self.air_end=self.eye_end=self.reload_at=self.air_ready=self.sun_ready=self.eye_ready=0.
        self.hover=False
        self.dive_until=self.foot_y=None
        self.zone=None
        self.orbs={}
        self.announced=False
        self.walk_enabled=None

    def note(self, s):
        self.s.log('air107 '+s)

    def loadout(self,data):
        missing = set(KEYS).difference(data.get('SkillLite_skillData', {}))
        if missing:
            raise ValueError(f"Missing CN skill rows for Horus: {sorted(missing)}")
        slots=data['Slot_slotData']
        slots[90].update(curEnergy=self.energy,maxEnergy=TUNE['cap'])
        for skill,num in SLOTS.items():
            key=KEYS[skill]
            if skill in (HOVER,DIVE):
                key=10 if (skill==DIVE)==self.hover else 0
            data['SkillLite_skillData'][skill]['button']=key
            if skill==HOVER:
                data['SkillLite_skillData'][skill]['enable']=not self.s.landed and time.monotonic()>=self.air_ready
            cd={FLARE:TUNE['sun_cd'],EYE:TUNE['eye_cd']}.get(skill,1.)
            slots[num]['rateData']['base']['rate']=100./cd
        data['SkillLite_skillData'][PASSIVE]['cid']=self.passive_cid

    def set_hover(self,on):
        if self.hover==on:return
        self.hover=on
        if self.ready():
            if on:self.buff(self.s.avatar_id,3125,-1.)
            else:self.unbuff(self.s.avatar_id,3125)
        a=self.s.abilities
        for k in ((HOVER,DIVE) if on else (DIVE,HOVER)):
            current=a.known.get('SkillLite_skillData',{}).get(k)
            if current is None:continue
            button=10 if (k==DIVE)==on else 0
            current['button']=button
            if self.ready():a.set('SkillLite_skillData',k,'button',value=button)
        if self.ready():self.s.entity_call('Slot.UpdateSlot',[57,58],True,eid=self.s.avatar_id)
        self.note(f'hover={on} landed={self.s.landed}')

    def alter(self,amount,why):
        old=self.energy
        self.energy=min(TUNE['cap'],max(0.,old+amount))
        if self.energy!=old:
            self.sync_slot(90,self.energy)
            self.note(f'energy {old:g}->{self.energy:g} {why}')
        return abs(old-self.energy)

    def expire(self,now):
        if self.air_end and now>=self.air_end:
            self.air_ready=self.air_end+TUNE['air_cd']
            self.air_end=0.
            self.set_hover(False)
            self.note('walk expired')
        if self.dive_until and now>self.dive_until:self.dive_until=None
        enabled=not self.s.landed and now>=self.air_ready and not self.dive_until
        entry=self.s.abilities.known.get('SkillLite_skillData',{}).get(HOVER)
        if self.ready() and entry is not None and entry['enable']!=enabled:
            entry['enable']=enabled
            self.s.abilities.set('SkillLite_skillData',HOVER,'enable',value=enabled)
            self.s.entity_call('Slot.UpdateSlot',[58],True,eid=self.s.avatar_id)

    def resolve(self,skill,cid):
        if skill not in SLOTS:return skill
        if not self.active() or cid in self.started:return None
        now=time.monotonic()
        self.expire(now)
        if skill in (HOVER,DIVE):
            if self.s.landed:
                self.tip('Air Walk | Jump first')
                self.note('rejected on ground')
                return None
            if self.dive_until:return None
            skill=DIVE if self.hover else HOVER
        deadline={HOVER:self.air_ready,DIVE:0.,FLARE:self.sun_ready,EYE:self.eye_ready}[skill]
        if now<deadline:
            self.tip(f'Recharging | {deadline-now:.1f}s')
            return None
        return skill

    def release(self,root,now):
        if root in self.released or root not in self.started:return
        self.released.add(root)
        k=self.started[root][0]
        self.note(f'cast={k} id={root} airborne={not self.s.landed}')
        if k==HOVER:
            if self.s.landed:return
            if not self.air_end:self.air_end=now+TUNE['air_time']
            self.set_hover(True)
            self.fx('e101a1_jump',self.s.position,.6,.8)
            self.tip(f'Air Walk | Q to dive | {self.air_end-now:.1f}s')
        elif k==DIVE:
            self.set_hover(False)
            self.dive_until=now+2.5
            if self.s.landed:self.landing()
        elif k==EYE:
            spent=self.alter(-TUNE['eye_cap'],'eye')
            duration=TUNE['eye_time']+spent*TUNE['eye_seconds']
            self.eye_end=now+duration
            self.eye_ready=now+TUNE['eye_cd']
            self.reload_at=now+.4
            self.fx('e101s1_open',self.s.position,.85,.8)
            self.tip(f'Eye of Horus | Airborne shots count as precision | {duration:g}s')
        elif k==FLARE:
            self.sun_ready=now+TUNE['sun_cd']
            spent=self.alter(-TUNE['sun_cap'],'sun')
            radius=TUNE['radius']+spent*TUNE['radius_per']
            self.orbs[root]={'radius':radius,'until':now+1.35,'end':None}
            self.tip(f'Solar field | Radius {radius:g} m')

    def landing(self):
        now=time.monotonic()
        if self.dive_until and now<=self.dive_until and self.active():
            spent=self.alter(-TUNE['dive_cap'],'dive')
            gain=self._heal(spent*TUNE['heal_per'],DIVE) if spent else 0.
            self.note(f'dive landed healing={gain:g}')
            self.fx('e107a1_heal',self.s.position,.64,.9)
            self.tip(f'Dive | Restored {gain:g} HP')
        self.dive_until=None
        if self.hover:self.set_hover(False)

    def event(self,cmd,d):
        if not self.active():return
        cid=d.get(1)
        if cid is None:return
        now=time.monotonic()
        if cmd==1 and d.get(10) in SLOTS:
            self.started[cid]=(d[10],now)
            self.release(cid,now)
        elif cmd==5 and 210 in d:
            self.shots[cid]=now
        elif cmd==2:
            parent=d.get(3)
            if 14 in d and parent in self.shots and 11 not in d:
                self.bullets[cid]=now
                return
            root=self.effects.get(parent,(None,parent))[1]
            if root not in self.started:return
            spell=d.get(11)
            self.effects[cid]=(spell,root)
            if root not in self.orbs or spell!=1018:return
            orb=self.orbs[root]
            start=d.get(106)
            dst=d.get(4)
            end=dst.get(7) if isinstance(dst,dict) else None
            if not point(start):return
            if not point(end) or not .3<math.dist(start,end)<70:
                direction=d.get(107)
                if not point(direction) or not .5<math.hypot(*direction)<1.5:return
                # Predict a floor contact only when the launch ray points downward.
                dy=direction[1]
                t=(self.foot_y-start[1])/dy if self.foot_y is not None and dy<-.01 else None
                if t is None or not .3<t<35:return
                end=[x+y*t for x,y in zip(start,direction)]
            dt=min(1.,max(.16,math.dist(start,end)/24))
            orb.update(end=tuple(end),until=now+dt+.15)
            self.travel((FLARE,root),'t08500',start,end,now,dt,.44)

    def hit(self,cid,target,hit):
        if (cid,target) in self.fired:return True
        if cid not in self.effects:return cid in self.started
        spell,root=self.effects[cid]
        if root in self.orbs and spell==1018 and self._valid(target):
            pos=hit.get(27)
            if not point(pos):pos=self.s.places[target]
            raised=self.s.places[target][1]>(self.foot_y or 0.)+1.
            self.impact(root,tuple(pos) if raised else tuple(self.s.places[target]),raised,time.monotonic())
        return True

    def impact(self,root,pos,blast,now):
        orb=self.orbs.pop(root,None)
        if not orb:return
        self._paths.pop((FLARE,root),None)
        self.fx('er101a203' if blast else 'er101a204',pos,.7,.85)
        self.note(f'impact kind={"burst" if blast else "zone"} radius={orb["radius"]:.2f}')
        if blast:
            for target in self._near(pos,TUNE['blast_radius']):
                self.damage(target,{},TUNE['blast_damage'],FLARE)
        else:
            self.zone=[pos,orb['radius'],now+TUNE['sun_time'],now+1]
            self.fx('er101a205',(pos[0],pos[1]-.8,pos[2]),TUNE['sun_time'],orb['radius']/3.)

    def inside(self,target,now):
        return bool(self.zone and self.zone[2]>=now and target in self.s.places and
                    math.dist(self.zone[0],self.s.places[target])<=self.zone[1])

    def move_factor(self,target):
        return 1.-TUNE['slow'] if self.inside(target,time.monotonic()) else 1.

    def weak_contact(self,target,hit):
        return self.active() and not self.s.landed and time.monotonic()<self.eye_end

    def rifle_factor(self,target,weak):
        now=time.monotonic()
        extra=TUNE['zone_bonus'] if self.inside(target,now) else 0.
        if weak and now<self.eye_end:extra+=TUNE['eye_bonus']
        return 1.+extra

    def weapon_hit(self,target,hit,marked,accurate):
        now=time.monotonic()
        killed=self.s.monsters.get(target,0)<=0
        self.note(f'gun air={not self.s.landed} forced={marked} precise={accurate} kill={killed}')
        if self.s.landed:return
        if accurate:self.alter(TUNE['kill'] if killed else TUNE['hit'],'precision')
        if self.hover and killed and now<self.air_end:
            self.air_end+=TUNE['extend']
            self.note('walk extended')

    def tick(self,now):
        if not self.active():
            if self.announced or self.started or self.zone:self.reset()
            return
        if not self.announced and self.ready():
            self.announced=True
            self.sync_slot(90,self.energy)
            self.tip('Jump + Q: hover or dive   V: Solar field   F: Eye of Horus')
            self.note('ready')
        self.expire(now)
        if self.s.landed and self.s.position:
            self.foot_y=self.s.position[1]
            if self.hover or self.dive_until:self.landing()
        if self.eye_end>now>=self.reload_at:
            self.reload_at=now+.55
            slot=self.s.slot
            if slot in self.s.ammo:
                import prologue
                _,weapon,loaded,reserve=self.s.ammo[slot]
                if reserve>0 and loaded<prologue.magazine(weapon)[0]:
                    self.s.cs_Weapon__OnReloadEnd(self.s.avatar_id,slot)
                    self.note(f'refill {loaded}->{self.s.ammo[slot][2]}')
        self.tick_paths(now)
        for root,orb in list(self.orbs.items()):
            if now>=orb['until']:
                dest=orb['end']
                if not dest:
                    self.orbs.pop(root)
                    self.note('no collision report')
                else:
                    self.impact(root,dest,self.foot_y is None or abs(dest[1]-self.foot_y)>1.,now)
        if self.zone:
            pos,r,end,due=self.zone
            while due<=min(end,now)+1e-6:
                targets=self._near(pos,r)
                for target in targets:self.damage(target,{},TUNE['tick'],FLARE)
                self.note(f'zone tick targets={len(targets)}')
                due+=1.
            self.zone[3]=due
            if now>end:self.zone=None
        if now>=self.sweep_at:
            self.sweep_at=now+3.
            for cache in (self.shots,self.bullets,self.fired):
                for key,t in list(cache.items()):
                    if now-t>12:del cache[key]
            self.started={cid:v for cid,v in self.started.items() if now-v[1]<30}
            self.released.intersection_update(self.started)
            self.effects={cid:v for cid,v in self.effects.items() if v[1] in self.started}
