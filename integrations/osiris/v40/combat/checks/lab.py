"""In-memory combat harness. No sockets, game process, credentials, SDK or live save.
The local runtime tables and V20 implementation are read normally; transport,
clock, enemies, awards, weapon base damage and progression storage are fixtures."""
from pathlib import Path
import sys, os, json, time, itertools, collections, math, ast, functools, copy, struct, random
from types import SimpleNamespace as Obj, ModuleType
S=Path(__file__).resolve().parent
sys.path.insert(0,str(S))
SERV=Path(os.environ["V40_SERVER"]).resolve()
TABLES=Path(os.environ["V40_TABLES"]).resolve()
def read(p):
    return p.read_bytes()
sys.path.insert(0,str(SERV))
def fake(name, **fields):
    m=sys.modules[name]=ModuleType(name);vars(m).update(fields)
    return m

import roster18,identity20,kit20,h113_values,native_text15,wing20
# Take just the declarative data from the profile. No server startup or scripts sent to clients.
def data_only(p):
    ns={}
    for n in ast.parse(read(SERV/p)).body:
        if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name):
            k=n.targets[0].id
            if k in ('ROLE','RELIC','ROLE_FIELDS','RELIC_FIELDS'):
                exec(compile(ast.Module([n],[]),p,'exec'),ns)
    ns['ROLE'].update(identity20.ROLE_FIELDS)
    ns['RELIC'].update(identity20.RELIC_FIELDS)
    ns['ROLE_FIELDS']+=tuple(f'weaponMasteryUpCost{i}' for i in range(1,6))+tuple(f'traitUnlockCost{i}' for i in range(1,4))
    ns['RELIC_FIELDS']+=tuple(f'talent_{i}' for i in range(1,7))
    return Obj(**{k:v for k,v in ns.items() if k.isupper()})
profile=data_only('cn113.py')
@functools.lru_cache(None)
def base(name):
    p=TABLES/(name+'.json')
    return json.loads(read(p)) if p.exists() else {}
@functools.lru_cache(None)
def table(name):
    value=identity20.material_table(name,base(name))
    return roster18.overlay(name,value,roster18.OSIRIS,profile.ROLE,profile.RELIC)
def rows():
    r=roster18.rows_for(roster18.OSIRIS,profile.ROLE,profile.RELIC,profile.ROLE_FIELDS,profile.RELIC_FIELDS,
                        table('RoleData')['h113'],table('ReliquaryData')['113'])
    import relic35
    r=relic35.apply(r)
    identity20.ensure(r)
    roster18.validate_rows(r,roster18.OSIRIS)
    return r

def funcs(name, env, *pieces):
    ns=dict(env)
    path=SERV/(name+'.py')
    body=ast.parse(read(path))
    result=[]
    for k in pieces:
        owner, _, method=k.rpartition('.')
        where=next(n for n in body.body if isinstance(n,ast.ClassDef) and n.name==owner).body if owner else body.body
        result.append(next(n for n in where if isinstance(n,ast.FunctionDef) and n.name==method))
    exec(compile(ast.Module(result, []),str(path),'exec'),ns)
    return [ns[f.name] for f in result]
fake('artifacts',HEALING='heal',POWER=1,PRIMARY=0,skills=lambda x:x,suits=lambda x:{})
fake('gate',game_table=table,DB=Obj(save=lambda:None))
fake('combat',table=table,explodes=lambda k:False)
fake('characters',everybody=lambda:['h104','h113'])
import artifacts,combat,gate,relics,rewards,osiris,osiris_effects,osiris_native,summons,phoenix_radius
ME,MOB=b'me',b'captain'
FIRE,FLARE,HEAL,WARD=kit20.CHOICES
seen={}
def owner_class(name,method):
    source=ast.parse(read(SERV/(name+'.py')))
    return next(c.name for c in source.body if isinstance(c,ast.ClassDef)
                and any(isinstance(x,ast.FunctionDef) and x.name==method for x in c.body))

def clock():
    return seen['lab'].now
timer=Obj(monotonic=clock,time=lambda:clock()+100000.)
for m in (osiris,osiris_native,osiris_effects,kit20,phoenix_radius):
    m.time=timer
osiris.cast16_notify=lambda *args:seen['lab'].motion.append((clock(),*args))
osiris._camera18=lambda state:seen['lab'].camera.append((clock(),state))

env=dict(CMD_START=1,CMD_EFFECT=2,CMD_HIT=3,CMD_SKILL=5,KEY_ID=1,KEY_BULLET=14,KEY_SKILL=10,
         KEY_SHOT=210,KEY_BLAST=71,KEY_TARGET_ID=21,KEY_HIT_POS=27,KEY_HIT_WEAK=40,KEY_HIT_RATIO=51,
         KEY_ELEMENT_TYPE=87,KEY_SOURCE_TYPE=103,KEY_IS_KILLED=168,GRENADE=-250,FLAMES_SKILL=-454,
         JUMP_SKILL=200002,SKILL_DAMAGE=summons.SKILL_DAMAGE,combat=combat,time=timer,math=math)
packet_name='cs_SkillLite__HandleTotalSkillLiteEventFromRPC'
prefix=owner_class('prologue',packet_name)+'.'
packet,shoot,hits,apply_hp=funcs('prologue',env,prefix+packet_name,prefix+'shoot','hits_in',prefix+'damage')
strength,heal,show=funcs('combat',dict(weapon=lambda key:(None,{'maxHitDamageMonster':10.,'hitRatio':2.}),
    artifacts=artifacts,table=lambda key:{},better=lambda mine:1.,HEALED='healed',
    weak_spots=lambda key:{'head':{'isWeak':True,'activeBoneList':['b00']}},
    KEY_HIT_PART=26,KEY_HIT_POS=27,math=math),'Combat.strength','Combat.heal','Combat.show')
place,=funcs('abilities',dict(combat=combat),'Abilities.place')

def noop(*a,**k):pass
class Lab:
    def __init__(self,level=18,rank=5,talents=0,traits=3,prime=0,contracts=False,distance=3.4,
                 hp=10**8,others=(),ready=True,quantity=1):
        seen['lab']=self
        self.logs=[];self.calls=[];self.pose=[];self.motion=[];self.camera=[];self.attrs=[]
        self.now=12.;self.start=self.now
        self.damage=[];self.serial=itertools.count(20,4)
        self.bodies={};self.effects=[];self.quantity=quantity
        self.profile=dict(level=level,rank=rank,talents=talents,traits=traits,prime=prime)
        self.levels={1:level,21:level,22:level,31:1}
        for start,n,m in [(41,rank,5),(51,traits,3),(61,talents,6)]:
            self.levels.update({start+j:int(j<n) for j in range(m)})
        gun=Obj(osiris=None,known={'SkillLite_skillData':{},'Slot_slotData':{}},form=None,
                hit=lambda *a:1.,spell=noop,set=noop,charge=noop,cast=self.cast)
        c=Obj(dead=False,skilled=lambda where:1.,numbers=itertools.count(1),force=lambda *args:1.,
              life=dict(hp=20000.,shield=10000.),full=dict(hp=20000.,shield=10000.),bonuses=collections.Counter())
        self.s=s=Obj(avatar_id=ME,guids={ME:ME} if ready else {},characters=Obj(role='h113'),
            relics=Obj(levels={'h113':self.levels,'h104':{1:2,21:4,22:2}}),
            avatar={'roles':{'h113':dict(primeLevel=prime)}},space_id='test-a',arrived=True,
            beginner=False,position=(0.,0.,0.),yaw=0.,combat=c,abilities=gun,
            places={},monsters={},enemies=Obj(find=self.bodies.get),guarded=lambda who:False,
            damage=self.deal,log=self.logs.append,entity_call=self.call,grenades=set(),
            slot='main',ammo={'main':[1,'range-gun',999999]},show_ammo=noop,weapons={},weaponry=Obj(extra=lambda *a:0.),
            set_attr=lambda *a:self.attrs.append(a),set_props=noop,
            strikes=Obj(counts=collections.Counter(),dealt=noop,kills=0),bounties=Obj(hit=noop),
            rewards=Obj(leave=noop),race=Obj(killed=noop),more_ammo=noop,way=(0.,0.,0.),fight=(),to_come=(),
            artifacts=Obj(worn=lambda role:{1690:5,1691:5} if contracts else {}),dungeon=0)
        c.session=s
        gun.session=s
        gun.place=lambda skill:place(gun,skill)
        s.shoot=lambda *args:shoot(s,*args)
        c.strength=lambda *args:strength(c,*args)
        c.heal=lambda x:heal(c,x)
        c.show=lambda **d:show(c,**d)
        c.burst=noop
        self.spawn(MOB,(.45,0.,distance),hp)
        for i,pos in enumerate(others):
            self.spawn(f'add{i}'.encode(),pos,hp)
        self.a=gun.osiris=osiris.Osiris(s)
        self.a.tick(self.now)
        self.a._visual20.path=None
        self.a._visual20.publish=lambda owner,now,**kw: self.pose.append((now,wing20.record20(owner._master17.values(),now,now,len(self.pose))))
    def spawn(self,name,pos,hp=1.e8):
        self.s.places[name]=pos
        self.s.monsters[name]=hp
        self.bodies[name]=Obj(immune=False,prefab_id='captain',bursts=True)
        self.s.guids[name]=name
    def call(self,method,*args,**kw):
        if method=='SFX.PlayEffectInWorldByServer':self.effects.append((self.now,args))
        self.calls.append((self.now,method,args))
    def cast(self,skill,root):
        if skill==171 and not self.a.super_on():
            route=self.a.enhanced27.route28(self.now)
            if self.a._aim20 is not None or self.a.eye27.active(self.now):return
            if route==1845:
                self.a.eye27.start(root,self.now)
                return
            if route!=1842:return
            self.s.abilities.form={'skillID':171,'ReplaceSkills':[2203,2204,2207,2208]}
            self.a.enter()
    def leave(self):
        self.s.abilities.form=None
        self.a.leave()
    def deal(self,target,hit,amount,weak=False,**kw):
        before=self.s.monsters.get(target,0)
        apply_hp(self.s,target,hit,amount,weak=weak,**kw)
        lost=before-self.s.monsters.get(target,0)
        if lost>0:
            self.damage.append(dict(t=round(self.now-self.start,6),target=target.decode(),how=kw.get('how'),
                                    amount=round(lost,6),base=round(amount,6),weak=weak,summon=kw.get('summon') is not None))
    def sum(self,kind=None,*,target=None,before=1.e9):
        return round(sum(x['amount'] for x in self.damage if (kind is None or x['how']==kind)
                         and (target is None or x['target']==target.decode()) and x['t']<=before+1.e-7),5)
    def pkt(self,*pairs):
        seen['lab']=self
        packet(self.s,ME,[[ME.decode(),c,d] for c,d in pairs])
    def press(self,skill):
        cid=next(self.serial);self.pkt((1,{1:cid,10:skill}))
        return cid
    def release(self,root):
        self.pkt((5,{1:root,57:3}))
        return root
    def cancel(self,root):
        self.pkt((5,{1:root,57:4}))
    def input(self,skill):
        return self.release(self.press(skill))
    def dawn27(self):
        # Replay real button events. Do not fabricate a route, projectile
        # impact, or new selection over an existing enhanced QV window.
        if self.a.enhanced27.route28(self.now)==1845:
            raise ValueError('Enhanced QV owns the active super window')
        if (not self.a.enhanced27.route28(self.now) and not self.a.super_on()
                and not self.a.eye27.active(self.now) and self.a._aim20 is None):
            if not self.a.mode:self.input(1841)
            if self.a.mode==1841:self.input(1842)
        return self.input(171)
    def pair(self,which):
        first,second=which.lower()
        index={'q':1841,'v':1848}
        self.input(index[first])
        return self.input(index[second])
    def spell(self,root,number,**args):
        cid=next(self.serial)
        self.pkt((2,{1:cid,3:root,11:number,**{int(k):v for k,v in args.items()}}))
        return cid
    def hit(self,cid,target=MOB,part='body'):
        pos=self.s.places[target]
        self.pkt((3,{1:cid,16:[{21:target.decode(),26:part,27:[pos[0],pos[1]+1.56,pos[2]]}],71:1}))
    def gun(self,part='body',target=MOB,*,parent=None,bullet=None):
        if parent is None:
            parent=next(self.serial)
            self.pkt((5,{1:parent,210:parent,57:3}))
        if bullet is None:
            bullet=next(self.serial)
            self.pkt((2,{1:bullet,14:1201,3:parent}))
        self.hit(bullet,target,part)
        return parent,bullet
    def mark(self):
        root=self.pair('qv')
        self.hit(self.spell(root,1018))
        return root
    def bird(self):
        root=self.pair('qq')
        cid=self.spell(root,982)
        return root,cid
    def at(self,t,step=.04):
        seen['lab']=self
        dest=self.start+t
        if dest+1.e-7<self.now:raise ValueError('cannot reverse the clock')
        while self.now+step<dest-1.e-7:
            self.now+=step
            getattr(self,'pulse',self.a.tick)(self.now)
        self.now=dest
        getattr(self,'pulse',self.a.tick)(self.now)
    def advance(self,seconds,step=.04):self.at(self.now-self.start+seconds,step)
