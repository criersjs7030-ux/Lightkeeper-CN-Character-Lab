"""H315 • Solo CN practice. Keep unrelated characters and native slots untouched.

CN records establish the skill, effect and buff associations. The formulas,
field geometry, stack triggers and damage numbers are local test assumptions.
"""
from dataclasses import dataclass, field
import math
import time

Q, EQ, Z, EZ, END, SUPER, ATTACK = 1350, 1371, 1351, 1397, 1398, 1352, 1396
LATENT = (1335, 1336, 1347, 1348, 1349)
PACK, READY, GUARD, SWORDS, MARK, SLOW, DOT, GROW = 2040,2041,2070,2100,2152,2063,2064,2173
SKILLS, SLOT = 'SkillLite_skillData', 'Slot_slotData'
MAIN = {Q:Q, EQ:Q, Z:Z, EZ:Z, SUPER:SUPER, ATTACK:ATTACK}
SLOTS = {Q:(51,56), Z:(53,54), SUPER:(3,)}
DELAYS = {Q:13., Z:13., SUPER:12.}
SPELLS = {Q:{755,757,760,762,763,764}, Z:{751,777,802}, ATTACK:{795,796,797,798,799}}
ALL_SPELLS = set().union(*SPELLS.values())
# Trial tuning: independent from h308's awakening and from the player's campaign.
Q_DMG, PULSE, Z_DMG, EXTRA, CUT, SPLIT = 235., 42., 500., 188., 265., 48.
Q_RADIUS, FIELD_TIME, SHIELD = 4.4, 4., 250.


@dataclass
class Cast:
    skill: int
    start: float
    released: float | None = None
    cancelled: bool = False
    enhanced: bool = False
    targets: set = field(default_factory=set)
    count: int = 0
    placed: bool = False
    center: tuple | None = None
    rush: bool = False
    native: bool = False
    fallback: bool = False
    step: int = 0


def point(p):
    return isinstance(p,(list,tuple)) and len(p)==3 and all(isinstance(x,(int,float)) and math.isfinite(x) for x in p)


class Wolf315:
    def __init__(self,session):
        self.s=session
        self.buffs={}
        self.shield=0.
        self.reset()

    def reset(self):
        # A respawn clears server timers. Refill only the H315 slots previously
        # debited by this instance, including the paired enhanced button.
        if getattr(self,'cds',None) and getattr(self.s.characters,'role',None)=='h315':
            for k in self.cds:
                if k in SLOTS:
                    self.recharge(k,True)
        if getattr(self,'arm_at',None) is not None and getattr(self.s.characters,'role',None)=='h315':
            self.sync(90,0.)
            self.sync(95,0.)
        for area in getattr(self,'fields',()):
            self.clear_fx(area[-1])
        for key in list(self.buffs):
            self.remove(*key)
        if self.shield:
            self.protect(0.)
        self.shield_until=0.
        self.arm_at=None
        self.casts,self.contexts,self.effects,self.bullets={},{},{},{}
        self.cds={}
        self.stacks=self.swords=self.chain=0
        self.in_super=False
        self.fields=[]
        self.next_sweep=0.
        self.fx_number=0

    def remaining(self,skill,now):
        return max(0., self.cds.get(skill,0.)-now)

    def loadout(self,data):
        slots,skills=data[SLOT],data[SKILLS]
        if 1335 not in skills:
            return
        for key in LATENT:
            skills[key]['cid']=self.contexts.get(key,0)
        slots[90].update(curEnergy=40.*self.stacks, refreshTime=time.time())
        slots[90]['rateData']['base']['rate']=0.
        slots[95].update(maxEnergy=6.,curEnergy=float(self.swords),refreshTime=time.time())
        slots[95]['rateData']['base']['rate']=0.
        now=time.monotonic()
        for skill,indices in SLOTS.items():
            for idx in indices:
                row=slots[idx]
                rate=row['maxEnergy']/DELAYS[skill]
                row['rateData']['base']['rate']=rate
                row.update(curEnergy=max(0.,row['maxEnergy']-self.remaining(skill,now)*rate),refreshTime=time.time())

    def recharge(self,skill,full):
        for idx in SLOTS[skill]:
            self.sync(idx, (300. if skill==SUPER else 100.) if full else 0.)

    def active(self):
        s = self.s
        return (getattr(getattr(s, 'characters', None), 'role', None) == 'h315'
                and s.arrived and not s.beginner and not s.combat.dead)

    def visible(self, owner):
        return owner in getattr(self.s, 'guids', {}) and self.s.avatar_id in self.s.guids

    def log(self, line):
        self.s.log('h315 ' + line)

    def cid(self):
        return 31500000 + 2 * next(self.s.combat.numbers)

    def sync(self, slot, value):
        a = self.s.abilities
        entry = a.known.get('Slot_slotData', {}).get(slot)
        if entry is not None:
            entry.update(curEnergy=float(value), refreshTime=time.time())
            if self.visible(self.s.avatar_id):
                a.charge({'FireType': slot}, value)

    def has(self, owner, buff, now):
        record = self.buffs.get((owner, buff))
        return bool(record and record[1] > now)

    def remove(self, owner, buff):
        record = self.buffs.pop((owner, buff), None)
        if record and self.visible(owner):
            for name in ('BuffLite_syncBuffData', 'BuffLite_detailBuffData'):
                self.s.set_attr(owner, [name, record[0]], None)

    def add(self, owner, buff, duration, count=1, cap=1):
        s = self.s
        cid, expires = self.buffs.get((owner, buff), (None, 0.))
        now, stamp = time.monotonic(), time.time()
        if cid and expires > now and self.visible(owner):
            s.set_attr(owner, ['BuffLite_syncBuffData', cid, 'stackNum'], count)
            s.set_attr(owner, ['BuffLite_detailBuffData', cid, 'duration'], duration)
            s.set_attr(owner, ['BuffLite_detailBuffData', cid, 'endTime'], stamp + duration)
        else:
            self.remove(owner, buff)
            cid = self.cid()
            if self.visible(owner):
                s.set_attr(owner, ['BuffLite_syncBuffData', cid], dict(
                    cid=cid, buffID=buff, buffLevel=1, stackNum=count, casterID=s.avatar_id.decode()))
                s.set_attr(owner, ['BuffLite_detailBuffData', cid], dict(
                    cid=cid, maxStackNum=cap, casterCamp=2, startTime=stamp, endTime=stamp + duration,
                    duration=float(duration), effectInterval=0., cancelType=0, KeepMaxDuration=0,
                    targetID=owner.decode()))
        self.buffs[owner, buff] = (cid, now + duration)

    def fx(self, name, pos, life=.55, scale=1., key=None):
        if not point(pos) or not self.visible(self.s.avatar_id):
            return
        self.fx_number = (self.fx_number + 1) % 128
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key or f'h315_{self.fx_number}', name,
                           list(map(float, pos)), [0., 0., 0.], float(life), [float(scale)] * 3,
                           eid=self.s.avatar_id)

    def clear_fx(self, key):
        if self.visible(self.s.avatar_id):
            self.s.entity_call('SFX.ClearEffectInWorldByServer', key, eid=self.s.avatar_id)


    def enter(self):
        self.in_super=True
        self.chain=0
        self.log('transform=21 enter')

    def exit(self):
        self.in_super=False
        self.chain=0
        self.remove(self.s.avatar_id,GROW)
        for c in self.casts.values():
            if c.skill==ATTACK:
                c.cancelled=True
        self.log('transform=21 exit')

    def protect(self,value):
        value=max(0.,value)
        s,me=self.s,self.s.avatar_id
        if self.visible(me):
            if value>self.shield:
                s.set_attr(me,['finalValue','temporaryShield'],value)
            s.set_props(me,{'temporaryShield':value})
        self.shield=value
        if not value:
            self.remove(me,GUARD)

    def absorb(self,damage):
        if self.shield and self.active() and damage>0:
            import combat
            if time.monotonic()>=self.shield_until:
                self.protect(0.)
            caught=min(self.shield,damage*combat.SHIELD_RATE)
            self.protect(self.shield-caught)
            return max(0.,damage-caught/combat.SHIELD_RATE)
        return damage

    def pack(self,n):
        me=self.s.avatar_id
        before=self.stacks
        self.stacks=min(n,3)
        if self.stacks:
            self.add(me,PACK,12.,self.stacks,3)
        else:
            self.remove(me,PACK)
        self.sync(90,self.stacks*40.)
        if self.stacks==3:
            self.add(me,READY,12.)
        else:
            self.remove(me,READY)
        if before!=self.stacks:
            self.log('pack='+str(self.stacks))

    def blades(self,n):
        self.swords=n
        if n:
            self.add(self.s.avatar_id,SWORDS,8.,n,6)
        else:
            self.remove(self.s.avatar_id,SWORDS)
        self.sync(95,n)
        self.log('swords='+str(n))

    def enhanced(self,now):
        return self.stacks==3 and self.has(self.s.avatar_id,PACK,now)

    def allowed(self,skill,now):
        a=self.s.abilities
        if skill==ATTACK:
            return self.in_super and not a.leaving and now<a.until
        return (skill in a.own and not self.in_super and not self.remaining(MAIN[skill],now)
                and (skill not in (EQ,EZ) or self.enhanced(now)))

    def release(self,root,now):
        c=self.casts[root]
        if c.cancelled or c.released is not None:
            return
        if not self.active() or not self.allowed(c.skill,now):
            c.cancelled=True
            return
        c.released=now
        group=MAIN[c.skill]
        a=self.s.abilities
        if group in (Q,Z):
            c.enhanced=self.enhanced(now)
            if c.enhanced:
                self.pack(0)
                self.shield_until=now+4.
                self.protect(SHIELD)
                self.add(self.s.avatar_id,GUARD,4.)
                self.log('guard=4s')
        if group!=ATTACK:
            self.cds[group]=now+DELAYS[group]
        a.cast(c.skill,root)
        if group in (Q,Z):
            self.recharge(group,False)
        self.log(f'release skill={c.skill} root={root} enhanced={int(c.enhanced)}')

    def event(self,command,d):
        now,cid=time.monotonic(),d.get(1)
        if command==1:
            skill=d.get(10)
            if skill in MAIN:
                if self.active() and isinstance(cid,int) and cid not in self.casts:
                    c=self.casts[cid]=Cast(skill,now)
                    if not self.allowed(skill,now):
                        c.cancelled=True
                        self.log(f'blocked={skill} ready={self.stacks}')
                    elif skill==SUPER:
                        self.release(cid,now)
                return True
            return skill in LATENT or skill==END
        if command==5 and cid in self.casts:
            c=self.casts[cid]
            if d.get(57)==3:
                self.release(cid,now)
            elif d.get(57) in (4,5) and c.released is None:
                c.cancelled=True
            return True
        if command==23 and isinstance(d.get(205),dict):
            vals=d[205]
            for pair in d.get(203) or ():
                if not isinstance(pair,(list,tuple)) or len(pair)!=2:
                    continue
                root,event=pair
                c=self.casts.get(root)
                if (event==3811 and c and c.skill in (Z,EZ) and not c.cancelled and c.released is None
                        and vals.get(17)=='centerPosClient_1351_1397' and point(vals.get(18))):
                    c.center=tuple(vals[18])
        if command==2 and isinstance(cid,int):
            parent,spell=d.get(3),d.get(11)
            if spell in ALL_SPELLS:
                root=self.effects[parent][0] if parent in self.effects else parent
                if root not in self.casts and isinstance(d.get(64),(list,tuple)) and d[64]:
                    root=d[64][0]
                self.effects.setdefault(cid,(root,spell,now,set()))
                c=self.casts.get(root)
                if c and c.skill in (Z,EZ) and spell==777:
                    c.rush=True
            elif 14 in d and spell is None:
                self.bullets.setdefault(cid,(now,set()))
        return False

    def nearby(self,pos,radius):
        if not point(pos):
            return []
        s=self.s
        return [e for e in list(s.monsters) if s.monsters.get(e,0.)>0 and point(s.places.get(e))
                and math.dist(pos,s.places[e])<=radius]

    def damage(self,target,skill,amount,hit=None,weak=False):
        s=self.s
        before=s.monsters.get(target,0.)
        if before<=0 or not self.active():
            return 0.
        if hit is None:
            if not point(s.places.get(target)):
                return 0.
            x,y,z=s.places[target]
            hit={27:[x,y+1.,z]}
        kind={Q:'activeSkill_1', EQ:'activeSkill_1', Z:'activeSkill_2', EZ:'activeSkill_2', ATTACK:'superAbility'}.get(skill)
        if kind:
            amount*=s.combat.skilled(kind)
        s.damage(target,hit,amount,weak,how=skill)
        hp=s.monsters.get(target,0.)
        if hp>=before:
            return 0.
        self.log(f'hit skill={skill} damage={before-hp:.2f} hp={hp:.1f}')
        return before-hp

    def weapon(self,target,hit,amount,weak,weapon):
        if not self.active() or self.in_super:
            return
        if not self.damage(target,weapon,amount,hit,weak):
            return
        import combat
        if combat.table('WeaponData').get(weapon,{}).get('gunType') not in (7,20):
            return
        now=time.monotonic()
        me=self.s.avatar_id
        self.pack(1+(self.stacks if self.has(me,PACK,now) else 0))
        if self.swords>=6 and self.has(me,SWORDS,now):
            self.blades(0)
            if self.damage(target,1336,EXTRA,hit):
                self.fx('e315a2_hit',hit.get(27),.4,.65)
        else:
            self.blades(1+(self.swords if self.has(me,SWORDS,now) else 0))

    def slow(self,target,now):
        return .5 if self.has(target,SLOW,now) else 1.

    def pulse(self,field,now,initial=False):
        pos,next_at,end,skill,boost,key=field
        for e in self.nearby(pos,Q_RADIUS):
            if not initial and not self.damage(e,skill,PULSE*boost):
                continue
            m=self.s.enemies.find(e)
            if self.s.monsters.get(e,0.)<=0 or (m and getattr(m,'immune',False)):
                continue
            if now<end:
                for status in (SLOW,DOT):
                    self.add(e,status,min(1.15,end-now))

    def field(self,c,target,now,hit):
        pos=self.s.places.get(target)
        if not point(pos):
            pos=hit.get(27)
        if c.placed or not point(pos):
            return
        c.placed=True
        pos=tuple(pos)
        key=f'h315_field_{self.cid()}'
        field=[pos,now+1.,now+FIELD_TIME,c.skill,1.5 if c.enhanced else 1.,key]
        self.fields.append(field)
        self.fx('e315a1_mf_idle',pos,FIELD_TIME,.9,key)
        self.pulse(field,now,True)
        self.log('field started')

    def slash(self,c,target,hit=None):
        if c.count >= (6 if c.enhanced else 3):
            return
        # h308 and h315 share the slash skill. Use the CN PvE slash value.
        if self.damage(target,c.skill,Z_DMG,hit):
            c.count+=1
            if c.fallback and point(self.s.places.get(target)):
                x,y,z=self.s.places[target]
                self.fx('e315a2_attack_'+str(1+(c.count-1)%3),(x,y+1,z),.38,.9)
            self.log(f'slash={c.count} route={"center" if c.fallback else "native"}')

    def pending_rush(self,c,now):
        # Some builds supply the preview centre and start Spell777 but never
        # report a collision. Resolve at that location only, with a short grace
        # period for native reports. No fallback after any reported contact.
        if not c.rush or c.native or c.cancelled or c.released is None or not c.center:
            return
        age=now-c.released
        if age<.32 or age>1.75 or not point(self.s.position) or math.dist(c.center,self.s.position)>31.:
            return
        c.fallback=True
        while c.step<(6 if c.enhanced else 3) and age>=.32+.135*c.step:
            enemies=sorted(self.nearby(c.center,10.),key=lambda e:math.dist(self.s.places[e],c.center))[:3]
            if enemies:
                self.slash(c,enemies[c.step%len(enemies)])
            c.step+=1

    def contact(self,effect,target,hit):
        now=time.monotonic()
        if effect in self.bullets:
            t,targets=self.bullets[effect]
            if target in targets or now-t>6 or not self.active():
                return True
            targets.add(target)
            return False
        if effect not in self.effects:
            return False
        root,spell,born,seen=self.effects[effect]
        c=self.casts.get(root)
        if not self.active() or not c or c.cancelled or c.released is None or now-born>3.:
            return True
        group=MAIN[c.skill]
        if spell not in SPELLS.get(group,()):
            return True
        if group==Z:
            if spell==777 and now-c.released<=2.5 and not c.fallback:
                c.native=True
                self.slash(c,target,hit)
            return True
        if target in seen:
            return True
        seen.add(target)
        if group==Q and spell in (755,760,762,764) and now-c.released<=4. and target not in c.targets:
            c.targets.add(target)
            if self.damage(target,c.skill,Q_DMG*(1.5 if c.enhanced else 1.),hit):
                if self.s.monsters.get(target,0.)>0:
                    self.add(target,MARK,8.)
                self.field(c,target,now,hit)
        elif group==ATTACK and spell in (795,796) and self.allowed(ATTACK,now):
            me=self.s.avatar_id
            if not self.has(me,GROW,now):
                self.chain=0
            amount=(CUT if spell==795 else SPLIT)*(1.+.1*self.chain)
            if self.damage(target,ATTACK,amount,hit):
                self.chain=min(10,self.chain+1)
                self.add(me,GROW,5.,self.chain,10)
                self.log(f'attack={spell} chain={self.chain}')
        return True

    def tick(self,now):
        if not self.active():
            if self.arm_at is not None or self.buffs or self.casts or self.fields or self.bullets:
                self.reset()
            return
        s,me=self.s,self.s.avatar_id
        if self.arm_at is None:
            self.arm_at=now+1.4
        if not self.contexts and now>=self.arm_at and self.visible(me):
            skills=s.abilities.known.get(SKILLS,{})
            if 1335 in skills:
                for key in LATENT:
                    cid=self.contexts[key]=self.cid()
                    skills[key]['cid']=cid
                    s.abilities.set(SKILLS,key,'cid',value=cid)
                self.sync(90,self.stacks*40.)
                self.sync(95,self.swords)
                self.log('ready pack=2040 mastery=2100 Q=1350 V=1351')
        for field in self.fields[:]:
            while field[1]<=min(now,field[2]):
                self.pulse(field,field[1])
                field[1]+=1.
            if now>=field[2]:
                self.clear_fx(field[-1])
                self.fx('e315a1_mf_end',field[0],.5,.9)
                self.fields.remove(field)
                self.log('field ended')
        for c in self.casts.values():
            if c.skill in (Z,EZ):
                self.pending_rush(c,now)
        for (owner,buff),(_,until) in list(self.buffs.items()):
            if now>=until or (owner!=me and s.monsters.get(owner,0.)<=0):
                self.remove(owner,buff)
        if self.stacks and not self.has(me,PACK,now):
            self.pack(0)
        if self.swords and not self.has(me,SWORDS,now):
            self.blades(0)
        if self.shield and now>=self.shield_until:
            self.protect(0.)
        if self.chain and not self.has(me,GROW,now):
            self.chain=0
        if now>=self.next_sweep:
            self.next_sweep=now+2.
            for mapping,age in ((self.casts,lambda c:c.start),(self.effects,lambda e:e[2]),
                                (self.bullets,lambda b:b[0])):
                for k,v in list(mapping.items()):
                    if now-age(v)>45.:
                        del mapping[k]
