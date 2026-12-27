"""Solar hammer 201. Local solo combat experiment based on CN seven tooltips.
All numeric values are provisional. Actions are borrowed, only this module scores them.
"""
from math import sin, cos, dist
import time

Q,V,F,SHOT = 1792,1147,1148,1157
SLOTS = {Q:(51,100.,12.), V:(50,100.,10.), F:(3,120.,65.)}
PULSES, STEP, PERIOD, FLARE = 6, 2.5, .42, 270.
HOT, COST, STOP, BONUS = 14., .06, .20, 1.30
SPOT, BURN, HEAL = 5., 65., .18
DRAIN, PRICE, SHATTER = 8., 12., 3


class HammerKit:
    def __init__(self,session):
        self.s = session
        self.serial = 0
        self.body = None
        self.reset()

    def log(self,msg):
        self.s.log('hammer201 '+msg)

    def ready(self):
        s = self.s
        return (getattr(getattr(s,'characters',None),'role',None)=='h212' and s.arrived
                and not s.beginner and not s.combat.dead and s.position is not None)

    def ignited(self,now):
        return self.stop>now and self.ready()

    def reset(self):
        if self.body:
            self.end_hot()
        for k in getattr(self,'spots',{}):
            self.clear(k)
        self.stop=self.due=self.energy=self.last=self.hud=0.
        self.cool=dict.fromkeys(SLOTS,0.)
        self.spots,self.roots,self.effects,self.shots = {},{},{},{}
        self.fragments=[]
        self.last_throw=None
        self.wave=None
        self.locked=None

    def loadout(self,data):
        slots=data.get('Slot_slotData',{})
        if slots.get(51,{}).get('skillID')!=Q:
            return
        now=time.monotonic()
        for skill,(index,full,cd) in SLOTS.items():
            slot=slots[index]
            slot['rateData']['base']['rate']=full/cd
            slot.update(curEnergy=full*max(0.,1.-max(0.,self.cool[skill]-now)/cd),refreshTime=time.time())

    def world(self,asset,p,life=.65):
        self.serial+=1
        key=f'hammer201_{self.serial}'
        self.s.entity_call('SFX.PlayEffectInWorldByServer',key,asset,list(p),
                           [0.,0.,0.],life,[1.]*3,eid=self.s.avatar_id)
        return key

    def clear(self,key):
        self.s.entity_call('SFX.ClearEffectInWorldByServer',key,eid=self.s.avatar_id)

    def end_hot(self):
        self.stop=0.
        if self.body:
            self.s.entity_call('SFX.ClearEffectByServer',self.body,True,eid=self.s.avatar_id)
            self.body=None
            self.log('hot off')

    def enter(self):
        self.energy,self.last,self.hud=100.,time.monotonic(),0.
        self.last_throw=None
        self.world('e201s12',self.s.position,1.1)
        self.log('enter 100')

    def exit(self):
        self.energy=0.
        self.log('exit')

    def lock(self,target):
        if isinstance(target,str) and target:
            self.locked=target.encode(),time.monotonic()

    def slow(self,enemy,now):
        return 1.

    def absorb(self,damage,enemy=None,skill=None):
        return damage

    def places(self):
        s=self.s
        return {u:p for u,p in s.places.items() if s.monsters.get(u,0.)>0 and p and
                not s.guarded(u) and not getattr(s.enemies.find(u),'immune',False)}

    def spot(self,p,now):
        for obj in self.spots.values():
            if dist(obj[0],p)<1.6:
                obj[1]=now+SPOT
                return
        # Very close patches share a clock, so overlapping visual effects cannot multiply damage.
        self.spots[self.world('e201p11',p,SPOT+.5)]=[p,now+SPOT,now+1.]
        self.log('sunspot count='+str(len(self.spots)))

    def weapon(self,target,hit,amount,weak,weapon):
        import combat
        now=time.monotonic()
        hot=self.ignited(now) and combat.table('WeaponData').get(weapon,{}).get('elementType')==2
        p=self.places().get(target)
        self.s.damage(target,hit,amount*(BONUS if hot else 1.),weak,how=weapon)
        if p and hot and self.s.monsters.get(target,0.)<=0:
            self.spot(tuple(p),now)

    def area(self,p,radius,value,kind,source,now,exclude=None):
        s=self.s
        coeff=s.combat.skilled('activeSkill_1' if source==Q else 'superAbility')
        amount=value*coeff*(BONUS if self.ignited(now) else 1.)
        held=False
        for u,point in self.places().items():
            if dist(point,p)>radius or (exclude is not None and u in exclude):
                continue
            before=s.monsters[u]
            s.damage(u,{27:[point[0],point[1]+1.,point[2]]},amount,how=source)
            hp=s.monsters.get(u,0.)
            if hp<before:
                held |= hp>0
                self.log(f'{kind} loss={before-hp:.1f} hp={hp:.1f}')
                if exclude is not None:
                    exclude.add(u)
        if kind!='burn':
            self.spot(p,now)
        return held

    def impact(self,cid,now,target=None):
        job=self.shots.pop(cid,None)
        if not job:
            return
        _,origin,yaw=job
        bodies=self.places()
        if target is None and self.locked and now-self.locked[1]<.7:
            target=self.locked[0]
        if target is None:
            best=45.
            for u,(x,y,z) in bodies.items():
                dx,dz=x-origin[0],z-origin[2]
                along=dx*sin(yaw)+dz*cos(yaw)
                side=abs(dx*cos(yaw)-dz*sin(yaw))
                if 0.<along<best and side<.9+along*.12 and abs(y-origin[1])<4.:
                    best,target=along,u
        p=bodies.get(target)
        if not p or dist(p,origin)>45.:
            self.log('miss')
            return
        p=tuple(p)
        self.world('e201s15',p)
        self.area(p,4.5,850.,'hammer',SHOT,now)
        for i in range(SHATTER):
            t=i*6.283185/SHATTER+yaw
            c=(p[0]+sin(t)*1.5,p[1],p[2]+cos(t)*1.5)
            self.fragments.append((now+.20+i*.11,c))

    def throw(self,cid,now):
        s=self.s
        if not self.ready() or not s.abilities.form or self.energy<PRICE:
            return
        if self.last_throw is not None and now-self.last_throw < .35:
            return
        self.last_throw=now
        self.energy-=PRICE
        self.hud=0.
        self.shots[cid]=(now+.65,tuple(s.position),s.yaw)
        self.log(f'throw root={cid} energy={self.energy:.1f}')

    def event(self,command,d):
        now=time.monotonic()
        cid=d.get(1)
        if command==1:
            skill=d.get(10)
            if skill not in (Q,V,F,SHOT):
                return False
            if not self.ready() or not isinstance(cid,int) or cid in self.roots:
                return True
            self.roots[cid]=(skill,now)
            s=self.s
            if skill==SHOT:
                self.throw(cid,now)
                return True
            if s.abilities.form:
                return True
            if skill==V and self.ignited(now):
                self.end_hot()
                self.cool[V]=now+SLOTS[V][2]
                s.abilities.charge({'FireType':50},0.)
                return True
            if self.cool[skill]>now:
                return True
            self.cool[skill]=now+SLOTS[skill][2]
            s.abilities.cast(skill,cid)
            self.log(f'cast={skill} root={cid}')
            if skill==Q:
                self.wave=[now+.94,tuple(s.position),s.yaw,PULSES]
                self.world('e201a11',s.position)
            elif skill==V:
                self.stop,self.due=now+HOT,now+1.
                self.serial+=1
                self.body=f'hammer201_hot_{self.serial}'
                self.s.entity_call('SFX.PlayEffectCharIDByServer',self.body,'e201a24',eid=s.avatar_id)
                s.abilities.charge({'FireType':50},100.)
                self.log('hot on')
            return True
        if command==23:
            # A held 1157 reports event 3382 before each hammer but only
            # one CMD_START. Its first 3382 shares the CMD_START timestamp.
            for pair in d.get(203) or ():
                if isinstance(pair,(tuple,list)) and len(pair)==2 and pair[1]==3382:
                    if self.roots.get(pair[0],(None,))[0]==SHOT:
                        self.throw(pair[0],now)
                        return True
        if command==5 and cid in self.roots:
            return True
        if command==2 and isinstance(cid,int):
            parent=d.get(3)
            root=self.effects.get(parent,parent)
            if root not in self.roots and isinstance(d.get(64),(tuple,list)) and d[64]:
                root=d[64][0]
            if root in self.roots:
                self.effects[cid]=root
                return True
        return False

    def contact(self,effect,target,hit):
        root=self.effects.get(effect,effect)
        if root not in self.roots:
            return False
        if self.ready() and root in self.shots and target in self.places():
            self.impact(root,time.monotonic(),target)
        return True

    def tick(self,now):
        if not self.ready():
            if self.roots or self.spots or self.body:
                self.reset()
            return
        s=self.s
        c=s.combat
        if self.body:
            while self.due<=min(now,self.stop):
                self.due+=1.
                hp,cap=c.life['hp'],c.full['hp']
                paid=min(cap*COST,max(0.,hp-max(1.,cap*STOP)))
                if paid:
                    c.show(hp=hp-paid)
                    self.log(f'cost={paid:.1f} hp={hp-paid:.1f}')
            if self.stop<=now:
                self.end_hot()
                self.cool[V]=now+SLOTS[V][2]
                s.abilities.charge({'FireType':50},0.)
        while self.wave and self.wave[0]<=now:
            at,p,yaw,count=self.wave
            self.world('e201a14',p)
            held=self.area(p,2.9,FLARE,'flare',Q,now)
            if not held:
                p=(p[0]+STEP*sin(yaw),p[1],p[2]+STEP*cos(yaw))
            self.wave=[at+PERIOD,p,yaw,count-1] if count>1 else None
            self.log(f'pulse={PULSES-count+1} held={held}')
        for root,(at,p,yaw) in list(self.shots.items()):
            if at<=now:
                self.impact(root,now)
        for job in self.fragments[:]:
            if job[0]<=now:
                self.fragments.remove(job)
                self.world('e201a14',job[1],.45)
                self.area(job[1],2.5,140.,'ember',SHOT,now)
        burned=set()
        for key,(p,end,at) in list(self.spots.items()):
            if now>=end:
                self.clear(key)
                del self.spots[key]
            elif dist(p,s.position)<=1.7 and c.life['hp']<c.full['hp']:
                hp=c.life['hp']
                c.heal(c.full['hp']*HEAL)
                self.log(f'absorb hp={hp:.1f}->{c.life["hp"]:.1f}')
                self.clear(key)
                del self.spots[key]
            elif now>=at:
                self.spots[key][2]+=1.
                self.area(p,2.6,BURN,'burn',Q,now,burned)
        a=s.abilities
        if any(now-start>32. for _,start in self.roots.values()):
            self.roots={k:v for k,v in self.roots.items() if now-v[1]<24.}
            self.effects={k:root for k,root in self.effects.items() if root in self.roots}
        if a.form and a.form['skillID']==F and self.last:
            self.energy=max(0.,self.energy-DRAIN*max(0.,now-self.last))
            self.last=now
            if self.energy and self.energy<PRICE:
                self.energy=0.
            a.until=now+self.energy/DRAIN
            if now>=self.hud or not self.energy:
                a.charge({'FireType':10},a.form['maxEnergy']*self.energy/100.)
                self.hud=now+.4
            if not self.energy:
                self.last=0.
