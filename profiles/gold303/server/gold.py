"""Old 303 text prototype. Native actions, independent kills and effects.
All numbers here are practice tuning, not recovered official coefficients.
"""
import math
import time

Q, V, F, SHOT, STEP = 1895, 1652, 385, 371, 702
# fire slot, cooldown, full energy
SLOTS = {Q:(51, 8., 100.), V:(50, 12., 100.), F:(3, 60., 300.)}
MAG, SHOT_DAMAGE, WEAK = 6, 1250., 2.5
BEES, BEE_DAMAGE, MARK_TIME, BLAST, RADIUS = 6, 155., 8., 500., 5.


class GoldKit:
    def __init__(self, session):
        self.s = session
        self.seq = 0
        self.reset()

    def reset(self):
        self.ready = {skill:0. for skill in SLOTS}
        self.effects, self.roots, self.marks = {}, {}, {}
        self.swarm = []
        self.impact = None
        self.grenade = None
        self.recover = self.dodge_until = 0.
        self.chamber = 0
        self.golden = False
        self.shots = {}

    def active(self):
        s = self.s
        return (getattr(getattr(s, 'characters', None), 'role', None) == 'h212'
                and s.arrived and not s.beginner and not s.combat.dead and s.position is not None)

    def log(self, event):
        self.s.log('gold303 '+event)

    def loadout(self, data):
        slots = data.get('Slot_slotData', {})
        if slots.get(51, {}).get('skillID') != Q or slots.get(50, {}).get('skillID') != V:
            return
        now = time.monotonic()
        for skill,(slot, cd, full) in SLOTS.items():
            row = slots[slot]
            row['rateData']['base']['rate'] = full/cd
            row.update(curEnergy=max(0.,full*(1.-max(0.,self.ready[skill]-now)/cd)), refreshTime=time.time())

    def fx(self, key, pos, length=.45):
        self.seq += 1
        self.s.entity_call('SFX.PlayEffectInWorldByServer', 'early303_'+str(self.seq), key,
                           [pos[0],pos[1]+1.,pos[2]], [0.,0.,0.], length, [1.]*3, eid=self.s.avatar_id)

    def enter(self):
        self.golden, self.chamber = True, MAG
        self.log('enter magazine=6')

    def exit(self):
        self.log(f'exit magazine={self.chamber}')
        self.golden, self.chamber = False, 0
        self.shots.clear()

    def lock(self, target):
        pass

    def slow(self, enemy, now):
        return 1.

    def absorb(self, damage, enemy=None, skill=None):
        return damage

    def dodge(self, now):
        s, a = self.s, self.s.abilities
        self.dodge_until = now+4.
        slot = s.slot
        if slot not in s.ammo and len(s.ammo)==1:
            slot = next(iter(s.ammo))
        loaded = 0
        if slot in s.ammo:
            import prologue
            before = s.ammo[slot][2]
            if before < prologue.magazine(s.ammo[slot][1])[0]:
                s.cs_Weapon__OnReloadEnd(s.avatar_id, slot)
            loaded = s.ammo[slot][2]-before
        if self.golden and a.form:
            self.chamber = min(MAG, self.chamber+1)
            a.until = min(now+a.form['keepEnergy'], a.until+1.5)
            a.charge({'FireType':10}, a.form['maxEnergy']*(a.until-now)/a.form['keepEnergy'])
        self.log(f'dodge refill={loaded} golden={self.golden} magazine={self.chamber} seconds={max(0.,a.until-now):.2f}')

    def targets(self):
        s = self.s
        for eid,p in list(s.places.items()):
            if (p and s.monsters.get(eid,0.) > 0 and not s.guarded(eid)
                    and not getattr(s.enemies.find(eid), 'immune',False)):
                yield eid, p

    def cone(self, angle, reach):
        s = self.s
        choices = []
        x,y,z = s.position
        yaw = s.yaw or 0.
        for eid,p in self.targets():
            dx,dz = p[0]-x,p[2]-z
            dist = math.dist(p,s.position)
            along = dx*math.sin(yaw)+dz*math.cos(yaw)
            off = abs(dx*math.cos(yaw)-dz*math.sin(yaw))
            if dist<=reach and along>=0. and off<=.45+along*math.tan(math.radians(angle)) and abs(y-p[1])<6.:
                choices.append((off,dist,eid))
        return [eid for _,_,eid in sorted(choices)]

    def use(self, eid, damage, skill, label, now, weak=False, hit=None):
        s = self.s
        hp = s.monsters.get(eid,0.)
        pos = s.places.get(eid)
        if hp<=0. or not pos:
            return
        if skill in (SHOT,V):
            damage *= s.combat.skilled('superAbility' if skill == SHOT else 'activeSkill_2')
        s.damage(eid, hit or {27:[pos[0],pos[1]+1.,pos[2]]}, damage, weak, how=skill)
        after = s.monsters.get(eid,0.)
        if after >= hp:
            return
        self.log(f'{label} loss={hp-after:.1f} hp={after:.1f} weak={weak} magazine={self.chamber}')
        if label=='bee':
            self.marks[eid]=now+MARK_TIME
            self.fx('e303a1fire',pos)
        if label=='shot':
            self.fx('e303s1hit',pos)
        if after<=0.:
            self.killed(eid, pos, skill, now)

    def deploy(self, pos, now, mode):
        self.impact=tuple(pos)
        self.grenade=None
        self.swarm=[(now+.12+.22*i,i,now+4.) for i in range(BEES)]
        self.log(f'cluster mode={mode} count={BEES}')

    def killed(self, eid, pos, skill, now):
        s = self.s
        if self.golden and skill==SHOT:
            self.chamber = min(MAG, self.chamber+1)
            self.log(f'kill refund magazine={self.chamber}')
        if self.dodge_until>now:
            self.dodge_until = 0.
            self.ready[Q] = now
            s.abilities.charge({'FireType':51},100.)
            self.log('kill refresh dodge')
        c = s.combat
        if c.life.get('hp',0.) <= c.full.get('hp',0.)*.35 and now>=self.recover:
            import combat
            self.recover=now+10.
            c.hurt=now-max(combat.HEALTH_AFTER,combat.SHIELD_AFTER)-.1
            self.log('recover after kill')
        if self.marks.pop(eid,0.)>now:
            self.fx('e303yanwubaozha',pos,.8)
            self.log('venom burst')
            for target,p in self.targets():
                if math.dist(pos,p)<=RADIUS:
                    self.use(target,BLAST,V,'blast',now)

    def weapon(self, target, hit, amount, weak, weapon):
        self.use(target,amount,weapon,'weapon',time.monotonic(),weak,hit)

    def shot(self, root, now, target=None, hit=None):
        if self.shots.pop(root,None) is None or not self.golden:
            return
        if target is None:
            candidates = self.cone(4.,60.)
            if not candidates:
                self.log('miss')
                return
            target = candidates[0]
        weak = False
        if hit is not None:
            import combat
            enemy = self.s.enemies.find(target)
            part = hit.get(combat.KEY_HIT_PART)
            if enemy and part:
                weak = any(part==name or part in spot.get('activeBoneList',[])
                           for name,spot in combat.weak_spots(enemy.prefab_id).items() if spot.get('isWeak'))
        self.use(target,SHOT_DAMAGE*(WEAK if weak else 1.),SHOT,'shot',now,weak,hit)

    def event(self, command, d):
        now,cid = time.monotonic(), d.get(1)
        if command==1:
            skill = d.get(10)
            if skill not in (Q,V,F,SHOT,STEP):
                return False
            if not self.active() or not isinstance(cid,int) or cid in self.roots:
                return True
            self.roots[cid]=(skill,now)
            if skill==SHOT:
                if self.golden and self.chamber>0:
                    self.chamber-=1
                    self.shots[cid]=now+.50
                    self.log(f'fire root={cid} magazine={self.chamber}')
                return True
            if skill==STEP:
                if not self.golden:
                    return True
                skill=Q
            if self.ready[skill]>now or (self.golden and skill!=Q):
                return True
            self.ready[skill]=now+SLOTS[skill][1]
            self.s.abilities.cast(skill,cid)
            self.log(f'cast={skill} root={cid}')
            if skill==Q:
                self.dodge(now)
            elif skill==V:
                # Native missile contact determines the cluster origin where reported.
                # The offline practice client does not report every surface collision.
                aims = self.cone(7.,25.)
                x,y,z=self.s.position
                yaw=self.s.yaw or 0.
                ground=(x+8.*math.sin(yaw),y,z+8.*math.cos(yaw))
                self.grenade=(cid,now+.95,tuple(self.s.places[aims[0]]) if aims else ground)
            return True
        if command==5 and cid in self.roots:
            return True
        if command==2 and isinstance(cid,int):
            parent=d.get(3)
            root=self.effects.get(parent,parent)
            if root not in self.roots and isinstance(d.get(64),(list,tuple)) and d[64]:
                root=d[64][0]
            if root in self.roots:
                self.effects[cid]=root
                return True
        return False

    def contact(self, effect, target, hit):
        root=self.effects.get(effect,effect)
        if root not in self.roots:
            return False
        if root in self.shots and self.active() and target in self.s.places:
            self.shot(root,time.monotonic(),target,hit)
        if self.grenade and self.grenade[0]==root and target in self.s.places:
            self.deploy(self.s.places[target],time.monotonic(),'contact')
        return True

    def tick(self, now):
        if not self.active():
            if self.roots or self.golden:
                self.reset()
            return
        for root,deadline in list(self.shots.items()):
            if now>=deadline:
                self.shot(root,now)
        if self.grenade and self.grenade[1]<=now:
            self.deploy(self.grenade[2],now,'aim')
        while self.swarm and self.swarm[0][0]<=now:
            at,index,expiry=self.swarm.pop(0)
            if now>expiry:
                continue
            targets=[eid for eid,p in self.targets() if math.dist(self.impact,p)<=8.]
            if targets:
                self.use(targets[index%len(targets)],BEE_DAMAGE,V,'bee',now)
            else:
                self.swarm.insert(0,(now+.1,index,expiry))
                break
        self.marks={e:t for e,t in self.marks.items() if t>now}
        if any(now-t>30. for _,t in self.roots.values()):
            self.roots={k:v for k,v in self.roots.items() if now-v[1]<22.}
            self.effects={k:v for k,v in self.effects.items() if v in self.roots}
