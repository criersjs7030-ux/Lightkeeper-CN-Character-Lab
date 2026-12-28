"""Use the real offline skills, loadout, shield, XP tables, artifacts and cast path.
Input, range, health of targets, base gun damage and clock remain controlled.
No client launch, live profile, connections or UI emulation.
"""
import os,sys,math,json,types,contextlib,runpy,collections,functools,copy
from pathlib import Path
from unittest.mock import patch
S=Path(__file__).resolve().parent;sys.path.insert(0,str(S))
from lab import (funcs,Lab,Obj,noop,artifacts,combat,gate,relics,rewards,read,timer,table,ME,MOB,wing20,osiris,seen,SERV)
H='h113'
@functools.lru_cache(None)
def modules():
    f=runpy.run_path(str(SERV/'artifacts.py'))
    a=types.ModuleType('art20');vars(a).update(f)
    p=types.ModuleType('prologue')
    p.SHOOT_SKILL=100001;p.MELEE_SKILL=120003;p.FIST_DAMAGE=60.;p.KEY_HIT_POS=27
    with patch.dict(sys.modules,{'prologue':p}):m=runpy.run_path(str(SERV/'abilities.py'))
    ab=types.ModuleType('ab20');vars(ab).update(m)
    for k in ('cast','enter','leave','charge','tick','first'):
        getattr(ab.Abilities,k).__globals__['time']=timer
    p.skills,=funcs('prologue',dict(SHOOT_SKILL=100001,MELEE_SKILL=120003,JUMP_SKILL=200002,JUMP_COOLDOWN=1.5,
                FLAMES_COOLDOWN=13.,FLAMES_SKILL=1792,abilities=ab,table=table,math=math),'skills')
    return a,ab

@contextlib.contextmanager
def exercise(level=18, rank=5, talents=6, traits=3, prime=5, gear=False, team=120,
             distance=3.4, others=(), hp=1.e8):
    a,ab=modules()
    worn,slots={},{}
    with patch.dict(vars(artifacts),{k:v for k,v in vars(a).items() if not k.startswith('__')}):
        l=Lab(level=level,rank=rank,talents=talents,traits=traits,prime=prime,hp=hp,distance=distance,others=others)
        s,c=l.s,l.s.combat
        s.avatar.update(teamLevel=team,artifacts=worn)
        s.avatar['roles'][H]['artifactDict']=slots if gear else {}
        s.avatar['roles']['h104']={'artifactDict':{}}
        r=s.relics=relics.Relics(s);r.measure=noop
        r.levels={H:{**dict.fromkeys(relics.FIELDS,0),**l.levels},'h104':dict.fromkeys(relics.FIELDS,1)}
        l.levels=r.levels[H]
        s.artifacts=a.Artifacts(s)
        grow,force,skilled,wound=funcs('combat',dict(table=table,artifacts=artifacts,SKILL=125.,time=timer,
                                SHIELD_RATE=1.,HEALTH_RATE=.5,TAKEN=3001),
                                'Combat.grow','Combat.force','Combat.skilled','Combat.wound')
        c.grow=lambda:grow(c);c.skilled=lambda k:skilled(c,k);c.force=lambda *args:force(c,*args)
        c.wound=lambda damage:wound(c,None,damage,None)
        c.life={};c.hurt=0;c.grow()
        s.abilities=g=ab.Abilities(s)
        l.a=g.osiris
        l.a._visual20.publish=lambda owner,now,**kw:l.pose.append((now,wing20.record20(owner._master17.values(),now,now,len(l.pose))))
        s.set_props=lambda *args:l.attrs.append(args)
        g.first(H,'aw03c01')
        l.pulse=g.tick;l.pulse(l.now)
        yield l
