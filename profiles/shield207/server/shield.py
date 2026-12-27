"""Shared practice adapter interface, bound only to the old 207 sentinel kit."""
import math
import time
import shield_rules as rules

Q, V, F, MELEE = 228, 1632, 2540, 2582


class ShieldKit:
    def __init__(self, session):
        self.s = session
        self.seq = 0
        self.wall = self.blue = self.super = False
        self.first_person = False
        self.drops = []
        self.reset()

    def log(self, text):
        self.s.log('shield207 ' + text)

    def ready(self):
        s = self.s
        return (getattr(getattr(s,'characters',None),'role',None)=='h212' and
                s.arrived and not s.beginner and not s.combat.dead and s.position is not None)

    def reset(self):
        self.lower()
        if self.blue:
            self.protect(0.)
        for _, _, key in self.drops:
            self.remove(key)
        self.drops = []
        self.super = False
        self.energy = self.expire = self.next_sync = self.last = self.combo_at = 0.
        self.cool = dict.fromkeys(rules.CD, 0.)
        self.combo = 0
        self.melee_root = None
        self.charges = rules.THROWS
        self.pending = self.locked = None
        self.next_throw = 0.
        self.inside = set()
        self.muted, self.roots, self.effects = {}, {}, {}
        self.bounces = []

    def loadout(self, data):
        slots = data['Slot_slotData']
        if slots.get(50,{}).get('skillID') != Q:
            return
        for skill,(slot,full) in rules.SLOT.items():
            rate = full/rules.CD[skill]
            slots[slot]['rateData']['base']['rate'] = rate
            slots[slot].update(curEnergy=max(0.,full-rate*max(0.,self.cool[skill]-time.monotonic())),
                               refreshTime=time.time())

    def charge(self, skill, fraction):
        slot, full = rules.SLOT[skill]
        self.s.abilities.charge({'FireType':slot}, max(0.,min(1.,fraction))*full)

    def sync(self, skill, now):
        self.charge(skill, 1.-max(0.,self.cool[skill]-now)/rules.CD[skill])

    def world(self, asset, pos, life=1.):
        self.seq += 1
        key = f'shield207_{self.seq}'
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key, asset,
                           list(pos), [0., 0., 0.], float(life), [1.]*3, eid=self.s.avatar_id)
        return key

    def remove(self, key):
        self.s.entity_call('SFX.ClearEffectInWorldByServer',key,eid=self.s.avatar_id)

    def raise_wall(self, now):
        self.seq += 1
        self.wall = f'shield207_raise_{self.seq}'
        self.until = math.inf if self.super else now + rules.SHIELD_SECS
        # e204a1_shield is the recipient buff, not the active shield. Use the
        # native left-grip effect and remove it on lowering or changing roles.
        self.show_shield()
        self.charge(Q,1.)
        self.log(f'raise super={self.super}')

    def show_shield(self):
        # Keep the solid mesh away from the gun camera.
        asset = 'e204a1_shield' if self.first_person else 'e202s1_shield_idle'
        self.s.entity_call('SFX.PlayEffectCharIDByServer', self.wall,asset,eid=self.s.avatar_id)

    def perspective(self, mode):
        if self.first_person == (mode == 1):
            return
        self.first_person = mode == 1
        if self.wall:
            self.s.entity_call('SFX.ClearEffectByServer',self.wall,True,eid=self.s.avatar_id)
            self.show_shield()

    def lower(self):
        if self.wall:
            self.s.entity_call('SFX.ClearEffectByServer',self.wall,True,eid=self.s.avatar_id)
            self.wall = None
            self.inside.clear()
            self.log('lower')

    def enter(self):
        self.super = True
        self.melee_root = None
        self.energy, self.charges = 100., rules.THROWS
        self.last = time.monotonic()
        self.combo = self.combo_at = self.next_sync = 0
        if self.wall:
            self.until = math.inf
        self.charge(Q,1.)
        self.charge(V,1.)
        self.log('enter super')

    def exit(self):
        self.lower()
        self.super = False
        self.energy = 0.
        self.bounces.clear()
        self.sync(Q,time.monotonic())
        self.sync(V,time.monotonic())
        self.log('exit super')

    def guard(self, now):
        if self.wall:
            self.lower()
            if not self.super:
                self.sync(Q,now)
        else:
            self.raise_wall(now)

    def protect(self, amount):
        self.blue = max(0.,amount)
        me = self.s.avatar_id
        self.s.set_attr(me,['finalValue','temporaryShield'],max(self.blue,self.s.combat.full.get('hp',250.)))
        self.s.set_props(me,{'temporaryShield':self.blue})

    def suppressed(self, eid, now):
        return self.muted.get(eid,0.) > now

    def slow(self, eid, now):
        return 0. if self.suppressed(eid,now) else 1.

    def absorb(self, damage, enemy=None, skill=None):
        if not self.ready() or damage<=0.:
            return damage
        import combat
        now = time.monotonic()
        gun = getattr(enemy,'gun',None)
        if self.wall and now < self.until and gun and gun.skill==skill:
            if rules.blocks(self.s.position,self.s.yaw,enemy.pos):
                self.log(f'block amount={damage:.2f}')
                return 0.
        if self.blue:
            if now>=self.expire:
                self.protect(0.)
            else:
                used = min(self.blue,damage*combat.SHIELD_RATE)
                damage = max(0.,damage-used/combat.SHIELD_RATE)
                self.protect(self.blue-used)
        return damage

    def weapon(self,target,hit,amount,weak,weapon):
        self.s.damage(target,hit,amount,weak,how=weapon)

    def places(self):
        s=self.s
        return {k:p for k,p in s.places.items() if s.monsters.get(k,0.)>0 and
                not getattr(s.enemies.find(k),'immune',False) and not s.guarded(k)}

    def hit(self,key,source,value,now):
        s=self.s
        pos=s.places.get(key)
        hp=s.monsters.get(key,0.)
        if hp<=0 or pos is None:
            return False
        place = {Q:'activeSkill_1',V:'activeSkill_2',MELEE:'superAbility'}[source]
        s.damage(key,{27:[pos[0],pos[1]+1.,pos[2]]},value*s.combat.skilled(place),how=source)
        after=s.monsters.get(key,0.)
        if after>=hp:
            return False
        self.log(f'hit skill={source} amount={hp-after:.2f} hp={after:.1f}')
        if after<=0:
            if self.super:
                self.charges=min(rules.THROWS,self.charges+rules.REFUND)
                if self.charges>=1.:
                    self.charge(V,1.)
            orb=self.world('e204a1_buff',pos,rules.DROP_SECS)
            self.drops.append((tuple(pos),now+rules.DROP_SECS,orb))
            self.log('drop')
            return True
        return False

    def strike(self,now):
        _,_,pos,yaw = self.pending
        self.pending = None
        places = self.places()
        first = rules.select(pos,yaw,places,9.,self.locked)
        self.locked = None
        if first is None:
            self.log('bash missed')
            return
        center = places[first]
        self.world('e204a1_emit_boom',center)
        self.muted[first] = now+2.
        targets=[k for k,p in places.items() if math.dist(p,center)<=4.5]
        kills=sum(self.hit(k,V,780.,now) for k in targets)
        if kills:
            self.cool[F]=max(now,self.cool[F]-min(.25,kills*.1)*rules.CD[F])
            self.sync(F,now)
        self.log(f'bash targets={len(targets)} suppressed=2 kills={kills}')

    def punch(self,now):
        if now-self.combo_at<.3 or self.energy<8.:
            return
        self.combo = (self.combo%3)+1 if now-self.combo_at<2. else 1
        self.combo_at = now
        self.energy -= 8.
        self.next_sync=0.
        places = self.places()
        first = rules.select(self.s.position,self.s.yaw,places,7.)
        self.log(f'combo={self.combo} energy={self.energy:.1f} contact={first is not None}')
        if first is not None:
            center=places[first]
            self.world('e204a1_touch',center)
            for k,p in places.items():
                if math.dist(center,p)<=3.5:
                    self.hit(k,MELEE,(650.,790.,1050.)[self.combo-1],now)

    def throw(self,now):
        if self.charges<1. or now < getattr(self,'next_throw',0.):
            return
        self.next_throw=now+.45
        self.charges-=1.
        self.charge(V,float(self.charges>=1.))
        places=self.places()
        first=rules.select(self.s.position,self.s.yaw,places,25.)
        chain=rules.rebound(first,places)
        self.log(f'throw targets={len(chain)} charges={self.charges:.2f}')
        self.bounces.extend((now+.2*(i+1),k) for i,k in enumerate(chain))

    def lock(self,target):
        if self.pending and isinstance(target,str) and target:
            self.locked=target.encode()

    def event(self,command,d):
        now=time.monotonic()
        cid=d.get(1)
        if command==1:
            skill=d.get(10)
            if skill not in (Q,V,F,MELEE):
                return False
            if not self.ready() or not isinstance(cid,int) or cid in self.roots:
                return True
            self.roots[cid]=(skill,now)
            if self.super:
                if skill==MELEE:
                    self.melee_root = cid
                    self.punch(now)
                elif skill==V:
                    self.throw(now)
                elif skill==Q:
                    self.guard(now)
                return True
            if skill==MELEE:
                return True
            if skill==Q and self.wall:
                self.guard(now)
                return True
            if now<self.cool[skill]:
                return True
            self.cool[skill]=now+rules.CD[skill]
            self.s.abilities.cast(skill,cid)
            self.log(f'cast skill={skill}')
            if skill==Q:
                self.guard(now)
            if skill==V:
                self.pending=(cid,now,tuple(self.s.position),self.s.yaw)
            return True
        if command==23 and self.super and self.melee_root is not None:
            # One native start covers the whole combo. The first 1858 event
            # accompanies that start, later 1858s are new swings. punch() has
            # a 300 ms guard. 1878 only marks the third animation.
            for pair in d.get(203) or ():
                if isinstance(pair, (list, tuple)) and tuple(pair)==(self.melee_root,1858):
                    if self.ready():
                        self.punch(now)
                    return True
        if command==5 and cid in self.roots:
            return True
        if command==2 and isinstance(cid,int):
            parent=d.get(3)
            root=self.effects.get(parent,(parent,None))[0]
            if root not in self.roots and isinstance(d.get(64),(list,tuple)) and d[64]:
                root=d[64][0]
            if root in self.roots:
                self.effects[cid]=(root,d.get(11))
                return True
        return False

    def contact(self,effect,target,hit):
        root, spell=self.effects.get(effect,(effect,None))
        if self.pending and self.pending[0]==root and spell==946 and self.ready():
            self.locked=target
            self.strike(time.monotonic())
        return root in self.roots

    def tick(self,now):
        if not self.ready():
            if self.roots or self.drops or self.super or self.blue:
                self.reset()
            return
        if self.pending and now>=self.pending[1]+.5:
            self.strike(now)
        if self.wall:
            if now>=self.until:
                self.guard(now)
            else:
                inside={k for k,p in self.places().items() if rules.in_plane(self.s.position,self.s.yaw,p)}
                for key in inside-self.inside:
                    self.hit(key,Q,400.,now)
                self.inside=inside
        if self.blue and now>=self.expire:
            self.protect(0.)
        for item in self.drops[:]:
            pos,end,key=item
            if now>=end or math.dist(pos,self.s.position)<=rules.PICK_RADIUS:
                self.drops.remove(item)
                self.remove(key)
                if now<end:
                    maximum=self.s.combat.full.get('hp',250.)
                    self.protect(min(maximum,self.blue+maximum*rules.BLUE_FRACTION))
                    self.expire=now+rules.BLUE_SECS
                    self.log(f'pickup blue={self.blue:.1f}')
        if self.super:
            for item in self.bounces[:]:
                if item[0]<=now:
                    self.bounces.remove(item)
                    if item[1] in self.places():
                        self.world('e204a1_emit_boom',self.s.places[item[1]])
                        self.hit(item[1],MELEE,820.,now)
            delta=max(0.,now-self.last)
            self.last=now
            before=self.charges
            self.charges=min(rules.THROWS,before+delta/rules.RECHARGE)
            if before<1.<=self.charges:
                self.charge(V,1.)
            self.energy=max(0.,self.energy-delta*(rules.DRAIN+(rules.BLOCK_DRAIN if self.wall else 0.)))
            a=self.s.abilities
            if self.energy>0.:
                a.until=now+self.energy/rules.DRAIN
            elif a.until>now:
                a.until=now
            if now>=self.next_sync:
                a.charge({'FireType':10},3.*self.energy)
                self.next_sync=now+.4
        if any(now-t>35. for _,t in self.roots.values()):
            self.roots={k:v for k,v in self.roots.items() if now-v[1]<30.}
            self.effects={k:v for k,v in self.effects.items() if v[0] in self.roots}
            self.muted={k:v for k,v in self.muted.items() if now<v}
