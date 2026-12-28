"""The four optional lanes in the isolated CN h113 practice profile.

No automatic attacks or fictitious target hits. F9 is an opt-in, nonlethal
wound exercise and starts only on a real outgoing hit. Only live exercise
totals are held. Do not attach this object to quest, public or main profiles.
"""
import collections
import math
import os
from pathlib import Path
import stat

MAIL=Path(__file__).resolve().parents[1]/'runtime'/'range23.bin'
CAPTAIN='Common_Fallen_Captain_Rifle_Head'
CAP=20000000.
LABELS=('','单靶','横移','三靶','生存')
EXPOSURE=0.105
PULSES=10
SOFT_HP=600.
DOUBLE_TAP=1.6
def read_command(path):
    try:
        f=path.lstat()
        if f.st_size!=8 or f.st_nlink!=1 or not stat.S_ISREG(f.st_mode) or (
            getattr(f,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT) or path.resolve()!=path:return
        with path.open('rb',buffering=0) as b:r=b.read(9)
    except (ValueError,OSError):return
    if (len(r)==8 and r[:3]==b'L21' and 1<=r[3]<=4 and
            r[7]==(0xba ^ r[3]^r[4]^r[5]^r[6])):return r
def practice(manager):
    if (not manager.practice113 or manager.session.spaceno!=100201 or
        os.environ.get('DRGATE_OSIRIS_RANGE')!='1' or os.environ.get('DRGATE_OSIRIS')!='1' or
        os.environ.get('H113_VARIANT') not in ('full','growth')):return None
    # roster18.require_profile has already checked the isolated save location.
    return Lanes(manager,MAIL)
class Lanes:
    def __init__(self,manager,path):
        self.manager=manager
        self.session=manager.session
        self.path=path
        self.seen=read_command(path)
        self.index=0
        self.roster={}
        self.pending=None
        self.here=None
        self.who=None
        self.silent=True
        self.scoring=False
        self.started=0.
        self.attacked=0.
        self.next=None
        self.left=0
        self.main=None
        self.count=0
        self.fragile=None
        self.broken=None
        self.arm_at=-math.inf
        self.dir=1
        self.reset_stats()
    def reset_stats(self):
        self.sums=collections.Counter()
        self.launched=self.charges=self.downed=0
        self.overkill=0.
        self.outcome=None
        self.packets=collections.Counter()
        self.scoring=False
        self.started=self.attacked=0.
    def tell(self,text):
        if not self.silent:self.session.entity_call('ShowTips',text,eid=self.session.avatar_id)
    def score(self):
        n=self.packets
        return dict(lane=self.index,role=self.who,total=sum(self.sums.values()),
          seconds=round(max(0.,self.attacked-self.started),3),hits=sum(n.values()),
          qq=n[1842],chase=n[824],sword=n[2203],chase_damage=self.sums[824],
          flights=self.launched,charges=self.charges,downed=self.downed,soft=bool(self.fragile),overkill=self.overkill)
    def observe21(self,shot,merged):
        # A second charge may join a visible wing. Count each trigger, but
        # count the visual launch only once, irrespective of splash recipients.
        if (self.scoring and self.who=='h113' and shot['lane21']==self.count and
                shot['body'] is self.roster.get(shot['target']) and self.session.characters.role==self.who):
            self.charges+=1
            if not merged:self.launched+=1
    def break_target(self,monster,now):
        if monster==self.fragile and self.broken is None:
            self.broken=now
            self.downed+=1
    def retire(self,now):
        if self.broken is None or now-self.broken<2.:return
        m=self.manager;own=self.roster.get(self.fragile)
        for g in m.groups[:]:
            if len(g.members)==1 and g.members[0] is own:
                m.remove(g);m.groups.remove(g)
                self.roster.pop(self.fragile,None)
                break
        self.broken=None
    def report(self,show):
        if not self.scoring:return
        q=self.score()
        self.session.log('practice21 result '+str(q)+' skills='+str(dict(self.sums)))
        if show:
            detail=(f"  ·  QQ {q['qq']} 段  ·  清算 {q['charges']} 次 / {q['flights']} 只 / {q['chase']} 段"
                    if q['role']=='h113' else f"  ·  命中 {q['hits']} 段")
            if self.outcome is not None:
                hp,shield=self.outcome
                detail=f"  ·  结束时生命 {hp:.0f}  ·  护盾 {shield:.0f}"
            if q['downed']:detail+='  ·  击杀 1'
            self.tell(f"{LABELS[self.index]} {q['total']:,.0f}"+detail)
        self.reset_stats()
    def finish(self):
        self.report(False)
        self.next=None
        self.left=0
        self.who=None
        self.roster.clear()
        self.fragile=None
        self.broken=None
        self.arm_at=-math.inf
    def hit(self,monster,how,amount,now):
        """Called after immunity, marks and summons but before ordinary HP loss."""
        s=self.session
        if not self.index or monster not in self.roster or amount<=0 or not math.isfinite(amount):return False
        if s.spaceno!=100201 or not self.manager.practice113:return False
        if self.who!=s.characters.role:
            self.report(False)
            self.who=s.characters.role
            self.left=0;self.next=None
        if self.manager.find(monster) is not self.roster[monster]:return False
        if not self.scoring:
            self.started=now
            self.scoring=True
            if self.index==4 and self.left==PULSES and self.next is None:
                self.next=now+1.
        self.attacked=now
        if monster==self.fragile:
            loss=min(amount,s.monsters.get(monster,0.))
            self.overkill+=amount-loss
            amount=loss
        self.sums[how]+=amount
        self.packets[how]+=1
        return True
    def switch(self,n,player,now,*,initial=False):
        m,s=self.manager,self.session
        # Keep the original training origin on resets so a second benchmark
        # starts at the same coordinates. Never remove a quest or an NPC.
        if self.here is None:self.here=tuple(player)
        x,y,z=self.here
        if not initial and math.dist(player,self.here)>15:
            self.tell('请回到练习区再换靶')
            return
        soft=(n==3 and self.index==3 and not self.scoring and self.who==s.characters.role
              and 0.<=now-self.arm_at<=DOUBLE_TAP)
        known=self.roster.copy()
        for group in m.groups[:]:
            if group.members and all(known.get(e.eid) is e for e in group.members):
                m.remove(group);m.groups.remove(group)
        self.finish()
        self.index=n
        self.silent=initial
        self.who=s.characters.role
        self.dir=1
        self.count+=1
        if n==3 and not soft:self.arm_at=now
        x-=.27;z+=2.65 if n==4 else 4.15
        self.center=(x,y,z)
        positions=[(x,y,z)]
        if n==3:positions.extend(((x-1.95,y,z+.85),(x+1.95,y,z+.85)))
        for i,point in enumerate(positions):
            eid=m.add(CAPTAIN,list(point),180.,SOFT_HP if soft and not i else CAP)
            if soft and not i:self.fragile=eid
            self.roster[eid]=m.find(eid)
            if not i:self.main=eid
        if n==4:
            self.left=PULSES
            vitality=s.combat
            vitality.show(hp=vitality.full['hp'],shield=vitality.full['shield'])
        s.log(f'practice21 reset={self.count} slot=F{n+5} targets={len(self.roster)} role={self.who}')
        if soft:
            self.tell('击杀练习 · 中靶 600 血，两侧为长效靶 · 再按 F8 恢复')
            return
        self.tell(('','单靶 · 持续回满','横移 · 左右各 4 米','三靶 · 立即再按 F8 测击杀延长',
                   '生存 · VV 可击退近靶，命中后连续受击 10 次，最低保留 1 点生命')[n])
    def repel22(self,origin):
        # F9 has a fixed, previously used training strip. No changes to F6-F8 target geometry.
        if self.index!=4 or self.who!='h113':return
        enemy=self.manager.find(self.main)
        if not enemy or enemy is not self.roster.get(self.main) or not math.isfinite(enemy.wait):return
        if self.main not in self.session.guids or self.session.monsters.get(self.main,0.)<=0:return
        if enemy.immune or self.session.guarded(self.main) or self.session.characters.role!='h113':return
        if math.dist(origin,enemy.pos)>4. or abs(origin[1]-self.here[1])>.75:return
        x,_,z=enemy.pos
        dx,dz=x-origin[0],z-origin[2]
        length=math.hypot(dx,dz)
        if length<.05:return
        # The first push takes the near dummy to the regular training distance.
        # Keep the entire path inside the same measured lane.
        for step in (1.5,1.,.5):
            p=[x+step*dx/length,self.here[1],z+step*dz/length]
            if abs(p[0]-self.center[0])>2. or not self.here[2]+1. <=p[2]<=self.here[2]+4.151:continue
            self.manager.walk(enemy,[p],'RunF')
            self.session.log(f'h113 F9 repel distance={step:.1f}')
            return
    def move(self):
        m,s=self.manager,self.session
        enemy=m.find(self.main)
        if (not enemy or enemy is not self.roster.get(self.main) or self.main not in s.guids
            or not math.isfinite(enemy.wait)):return
        if not enemy.way:
            x,y,z=self.center
            m.walk(enemy,[[x+4.*self.dir,y,z]],'RunF')
            self.dir=-self.dir
        info=m.advance(enemy,False)
        m.practice_position(info)
    def stop_pressure(self,announce):
        self.next=None;self.left=0
        c=self.session.combat
        if announce:
            self.outcome=c.life['hp'],c.life['shield']
            if self.scoring:
                self.report(True)
            else:self.tell(f"生存结束  ·  生命 {c.life['hp']:.0f}  ·  护盾 {c.life['shield']:.0f}")
        self.session.log(f"practice21 end hp={c.life['hp']:.3f} shield={c.life['shield']:.3f}")
    def pressure(self,now,player):
        s=self.session
        c=s.combat
        if c.dead or math.dist(player,self.here)>15 or s.characters.role!=self.who:
            self.stop_pressure(False)
            return
        if self.next is None or now<self.next:return
        # Match Combat.wound's shield:hp = 1:0.5, including the live guard
        # factor. Never kill a player, including when defense is debuffed.
        guard=max(1.,float(s.abilities.guard))
        limit=(c.life['shield']+max(0.,c.life['hp']-1.)*2.)/guard
        raw=(c.full['shield']+2*c.full['hp'])*EXPOSURE
        if c.life['hp']<=1.00001 or limit<=1.e-5:
            self.stop_pressure(True)
            return
        c.wound(None,min(raw,limit),None)
        self.left-=1
        if self.left<=0 or c.life['hp']<=1.00001:
            self.stop_pressure(True)
        else:
            # A delayed game tick must not stack several wounds in one frame.
            self.next=max(self.next+1.,now+.90)
    def tick(self,now,player):
        m,s=self.manager,self.session
        if not m.practice113 or s.spaceno!=100201:
            self.finish()
            self.index=0
            return
        field=read_command(self.path)
        if field and field!=self.seen:
            self.pending=field[3]
            self.seen=field
        if not s.arrived or now-m.since<=1.2 or s.combat.dead:
            self.next=None
            self.left=0
            return
        if self.index and self.who!=s.characters.role:
            self.report(False)
            self.who=s.characters.role
            self.left=0;self.next=None
        if self.pending or not self.index:
            request=self.pending
            self.pending=None
            self.switch(request or 1,player,now,initial=not request)
        self.retire(now)
        for eid,obj in self.roster.items():
            if eid==self.fragile:continue
            current=s.monsters.get(eid,0.)
            if 0.<current<CAP*.75 and m.find(eid) is obj:
                s.monsters[eid]=CAP
                s.set_props(eid,{'hp':CAP})
        if self.index==2:self.move()
        if self.index==4:
            e=m.find(self.main)
            if e and self.roster.get(self.main) is e and self.main in s.guids and e.way:
                m.practice_position(m.advance(e,False))
            if self.left:self.pressure(now,player)
        if self.scoring and not self.next and now-self.attacked>=4.:self.report(True)
