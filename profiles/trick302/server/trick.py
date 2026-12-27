"""Old 302. Local experimental timings and numbers, not a live talent table."""
import math
import time

SMOKE, KNIFE, SHOW = 2620, 737, 481
# slot, maximum, price, seconds per charge
BUTTON = {SMOKE:(50,100.,100.,12.), KNIFE:(51,300.,100.,8.), SHOW:(3,120.,120.,65.)}
RADIUS, DURATION, SLOW = 4.5, 6., .4
REFILL, CAP = 15., 45.
DIRECT, CRIT, DETONATE = 460., 805., 640.
REPEAT, BLAST, GROW = 330., 850., .18
MARK, LIMIT, LOCKS, VOLLEY = 5., 24., 5, 10


class TrickKit:
    def __init__(self, session):
        self.s = session
        self.seq = 0
        self.clouds = {}
        self.reset()

    def log(self, line):
        self.s.log('trick302 '+line)

    def ready(self):
        s = self.s
        return (getattr(getattr(s,'characters',None),'role',None)=='h212' and
                s.arrived and not s.beginner and not s.combat.dead and s.position is not None)

    def reset(self):
        for key in list(self.clouds):
            self.clear(key)
        self.energy = {k:(v[1],0.) for k,v in BUTTON.items()}
        self.casts, self.effects, self.marks = {}, {}, {}
        self.jobs = []
        self.current = None

    def value(self, skill, now):
        amount, at = self.energy[skill]
        _, full, cost, cd = BUTTON[skill]
        return min(full,amount+max(0.,now-at)*cost/cd)

    def charge(self, skill, delta, now):
        slot, full, cost, cd = BUTTON[skill]
        value = min(full,max(0.,self.value(skill,now)+delta))
        self.energy[skill] = value, now
        self.s.abilities.charge({'FireType':slot},value)
        return value

    def loadout(self, data):
        slots = data.get('Slot_slotData',{})
        if slots.get(50,{}).get('skillID') != SMOKE:
            return
        for skill,(slot,full,cost,cd) in BUTTON.items():
            rec = slots[slot]
            rec['rateData']['base']['rate'] = cost/cd
            rec.update(maxEnergy=full, useEnergy=cost, curEnergy=self.value(skill,time.monotonic()),
                       refreshTime=time.time())

    def fx(self, asset, p, life=.65):
        self.seq += 1
        key = 'trick302_'+str(self.seq)
        self.s.entity_call('SFX.PlayEffectInWorldByServer',key,asset,list(p),[0.]*3,
                           float(life),[1.]*3,eid=self.s.avatar_id)
        return key

    def clear(self, key):
        self.clouds.pop(key,None)
        if getattr(self.s,'avatar_id',None):
            self.s.entity_call('SFX.ClearEffectInWorldByServer',key,eid=self.s.avatar_id)

    def live(self):
        s = self.s
        return {who:p for who,p in s.places.items() if s.monsters.get(who,0)>0
                and not getattr(s.enemies.find(who),'immune',False) and not s.guarded(who)}

    def aim(self, pos, yaw, many=False):
        # The offline position stream carries yaw, not the vertical reticle.
        choices = []
        for who,p in self.live().items():
            dx,dz = p[0]-pos[0],p[2]-pos[2]
            dist = math.dist(pos,p)
            along = dx*math.sin(yaw)+dz*math.cos(yaw)
            side = abs(dx*math.cos(yaw)-dz*math.sin(yaw))
            if 0 < along and dist <= LIMIT and side <= (along*1.2 if many else .8+.12*along):
                choices.append((side/along,dist,who))
        return [who for _,_,who in sorted(choices)[:LOCKS if many else 1]]

    def slow(self, who, now):
        p = self.s.places.get(who)
        if p is not None and any(c['end']>now and math.dist(p,c['pos'])<=RADIUS for c in self.clouds.values()):
            return 1.-SLOW
        return 1.

    def absorb(self, damage, enemy=None, skill=None):
        return damage

    def weapon(self, target, hit, amount, weak, weapon):
        self.s.damage(target,hit,amount,weak,how=weapon)

    def cloud(self, pos, now, via):
        key = self.fx('e302a13' if via==SMOKE else 'e302s10',pos,DURATION)
        self.clouds[key] = dict(pos=tuple(pos),end=now+DURATION,seen=set(),via=via)
        self.log(f'smoke source={via} center={tuple(round(x,2) for x in pos)}')
        self.cover(self.clouds[key],now)

    def cover(self, c, now):
        if c['via'] != SMOKE:
            return
        fresh = {k for k,v in self.live().items() if math.dist(v,c['pos'])<=RADIUS} - c['seen']
        if not fresh:
            return
        import combat
        n = len(c['seen'])
        c['seen'].update(fresh)
        refund = min(CAP,REFILL*len(c['seen']))-min(CAP,n*REFILL)
        self.charge(SMOKE,refund,now)
        fight = self.s.combat
        # Permit the native recovery tick immediately, without removing respawn protection.
        if fight.hurt <= now:
            fight.hurt = now-max(combat.SHIELD_AFTER,combat.HEALTH_AFTER)-.1
        self.log(f'covered={len(fresh)} refund={refund} recovery=ready')

    def damage(self, target, amount, skill, kind, weak=False):
        s = self.s
        p, hp = s.places.get(target), s.monsters.get(target,0.)
        if hp<=0 or p is None:
            return False
        got = amount*s.combat.skilled('superAbility' if skill==SHOW else 'activeSkill_2')
        s.damage(target,{27:[p[0],p[1]+1.,p[2]]},got,weak,how=skill)
        left = s.monsters.get(target,0.)
        if left<hp:
            self.log(f'{kind} loss={hp-left:.1f} hp={left:.1f} crit={int(weak)}')
        return left<=0

    def blade(self, target, point, now, repeats=None, weak=False):
        superknife = repeats is not None
        kind = SHOW if superknife else KNIFE
        killed = False
        if target in self.live():
            self.fx('e302a23',point)
            if superknife:
                prior = repeats.get(target,0)
                repeats[target] = prior+1
                killed = self.damage(target,REPEAT*(1.+GROW*prior),kind,'tracking')
            else:
                killed = self.damage(target,CRIT if weak else DIRECT,kind,'knife',weak)
            if not killed:
                self.marks[target] = now+MARK
                self.fx('e302a24',point,MARK)
        for key,c in list(self.clouds.items()):
            if c['end']>now and math.dist(point,c['pos'])<=RADIUS:
                self.clear(key)
                self.fx('e302a22',c['pos'],1.1)
                for who,p in self.live().items():
                    if math.dist(p,c['pos'])<=RADIUS:
                        killed |= self.damage(who,BLAST if superknife else DETONATE,kind,'explosion')
        if killed and not superknife:
            self.charge(KNIFE,100.,now)
            self.log('knife refunded')

    def resolve(self, c, now, target=None, hit=None):
        if c['done']:
            return
        c['done'] = True
        origin,yaw = c['origin'],c['yaw']
        if c['skill']==SHOW:
            targets = self.aim(origin,yaw,True)
            self.log(f'fireworks locks={len(targets)}')
            if not targets:
                return
            for who in targets:
                self.cloud(self.s.places[who],now,SHOW)
            c['targets'],c['repeat'] = targets,{}
            for i in range(VOLLEY):
                self.jobs.append((now+.55+i*.22,i,c))
            return
        if target is None:
            aimed = self.aim(origin,yaw)
            target = c.get('lock') or (aimed[0] if aimed else None)
        p = self.live().get(target)
        if p is None:
            p = (origin[0]+8*math.sin(yaw),origin[1],origin[2]+8*math.cos(yaw))
        if c['skill']==SMOKE:
            self.cloud(p,now,SMOKE)
        else:
            weak = False
            if hit and target in self.live():
                import combat
                part = hit.get(26)
                spots = combat.weak_spots(self.s.enemies.find(target).prefab_id)
                weak = any(rec['isWeak'] and (name==part or part in rec.get('activeBoneList',[]))
                           for name,rec in spots.items())
            self.blade(target,p,now,weak=weak)

    def lock(self, target):
        c = self.casts.get(self.current)
        if c and not c['done'] and isinstance(target,str) and target:
            c['lock'] = target.encode()

    def event(self, command, d):
        cid, now = d.get(1),time.monotonic()
        if command==1 and d.get(10) in BUTTON:
            if not self.ready() or not isinstance(cid,int) or cid in self.casts:
                return True
            skill = d[10]
            c = self.casts[cid] = dict(start=now, skill=skill, origin=tuple(self.s.position),
                                       yaw=self.s.yaw or 0., done=True)
            cost = BUTTON[skill][2]
            if self.value(skill,now)+1.e-5 < cost:
                self.log(f'blocked skill={skill}')
                return True
            self.current = cid
            c['done'] = False
            c['at'] = now+{SMOKE:.82,KNIFE:.69,SHOW:.48}[skill]
            self.s.abilities.cast(skill,cid)
            left = self.charge(skill,-cost,now)
            self.log(f'cast={skill} remaining={left:.1f}')
            return True
        if command==2 and isinstance(cid,int):
            parent = d.get(3)
            root = self.effects.get(parent,parent)
            if root not in self.casts and isinstance(d.get(64),(tuple,list)) and d[64]:
                root = d[64][0]
            if root in self.casts:
                self.effects[cid] = root
                return True
        return command==5 and cid in self.casts

    def contact(self, effect, target, hit):
        c = self.casts.get(self.effects.get(effect,effect))
        if not c:
            return False
        if not c['done'] and c['skill']!=SHOW and target in self.live() and self.ready():
            self.resolve(c,time.monotonic(),target,hit)
        return True

    def tick(self, now):
        if not self.ready():
            if self.casts or self.clouds:
                self.reset()
            return
        for key,c in list(self.clouds.items()):
            if now>=c['end']:
                self.clear(key)
            else:
                self.cover(c,now)
        for c in self.casts.values():
            if not c['done'] and now>=c['at']:
                self.resolve(c,now)
        for at,i,c in self.jobs[:]:
            if now<at:
                continue
            self.jobs.remove((at,i,c))
            targets=[who for who in c['targets'] if who in self.live()]
            if targets:
                who = targets[i%len(targets)]
                self.fx('e302s13' if i%2==0 else 'e302s14',self.s.position,.35)
                self.blade(who,self.s.places[who],now,c['repeat'])
        self.marks = {k:until for k,until in self.marks.items() if until>now and self.s.monsters.get(k,0)>0}
        if any(now-c['start']>35. for c in self.casts.values()):
            self.casts = {k:c for k,c in self.casts.items() if now-c['start']<30.}
            self.effects = {k:v for k,v in self.effects.items() if v in self.casts}
