"""Replay a V40 practice rotation in memory. No profile, client or network."""
from contextlib import contextmanager
import collections, functools, heapq, itertools, math, runpy, sys
from unittest.mock import patch

import timing as tm
import gear
import lab
from lab import MOB, ME, combat, funcs, table, apply_hp, gate
from core20 import exercise, modules
import eye_input29 as pc
import cn_range, training, weaponry

ROLE = "h113"
training.time = lab.timer
gate.LIST_APPEND = 20
gate.PROP_AMAP = 10
combat.weapon, combat.magazine, combat.better = funcs(
    'combat', dict(table=table, math=math), 'weapon', 'magazine', 'better')
combat.NEAR, combat.FAR = 15., 30.
art = lab.Obj(**runpy.run_path(str(lab.SERV / 'artifacts.py')))
strength, spots = funcs('combat', dict(
    table=table, functools=functools, artifacts=art, weapon=combat.weapon,
    better=combat.better, KEY_HIT_POS=27, KEY_HIT_PART=26, math=math),
    'Combat.strength', 'weak_spots')

def attach(l,locked=True):
    s=l.s
    s.spaceno=9982
    s.training=t=training.Training(s)
    t.data=b'world'
    t.scene='default'
    t.config['immortal']=locked
    t.targets={MOB}
    s.monsters[MOB]=5000000.
    mob=s.enemies.find(MOB)
    mob.prefab_id=cn_range.CAPTAIN
    mob.way=[];mob.speed=0.
    s.places[MOB]=(0.,0.,7.4)
    s.strikes.dealt=lambda *a:(_ for _ in ()).throw(AssertionError('strike progress'))
    s.bounties.hit=lambda *a:(_ for _ in ()).throw(AssertionError('bounty progress'))
    s.damage=lambda *a,**kw:apply_hp(s,*a,**kw)
    l.a._practice21()
    return t

CAP = cn_range.CAPTAIN
WEAK = next(k for k, row in spots(CAP).items() if row.get("isWeak"))
assert WEAK == "Common_Fallen_WeakSpot_b00"
E, K = "energy", "kinetic"
SLOTS = (E,K)
IDS = {k:gear.uid(k) for k in SLOTS}
WID = {k:gear.GUNS[k][0] for k in SLOTS}
assert WID == {E:"aw05a02",K:"aw03a04"}
GUN = {slot:combat.weapon(w)[0] for slot,w in WID.items()}
MUZZLE = {slot:table("WeaponData")[w]["bulletID"] for slot,w in WID.items()}
NAMES = {WID[E]:"linear",WID[K]:"primary",824:"chase",1842:"phoenix",2203:"sword",1851:"ring",1845:"flare",33001:"mark",33002:"overload",33003:"resonance"}
NAMES.update({40004:'eruption',40061:'echo_sword',40062:'echo_resonance',40063:'echo_gun',40064:'echo_mark'})
ECHOES = {40061,40062,40063,40064}
CODES = tuple(NAMES.values())
ECHO_DELAY = {'dawn': .150, 'eye': .103}

def second_f(l, route):
    import echo_input40 as inp
    frame = inp.intent(1842 if route == "dawn" else 1845, l.now)
    assert inp.accept(l.a, l.now, frame), "Second F was rejected"
    return "F"


def equip(s):
    # Assemble only the records consulted by the damage path. No login, UID
    # from a real player, seed file, save folder or inventory transaction.
    s.weapons = {}
    s.avatar['mods'] = {}
    s.avatar['modLevels'] = {}
    for slot in SLOTS:
        gun = gear.weapon(slot, 120, 0)
        s.weapons[IDS[slot]] = gun
        for i in (1, 2, 3):
            mod = gear.component(slot, i, gun, 120, 0)
            s.avatar['mods'][mod['uid']] = mod
            gun['moduleDict'][i] = mod['uid']
            s.avatar['modLevels'][str(mod['id'])] = mod['refining']
    s.weaponry = weaponry.Weaponry(s)
    for i in gear.ARTIFACTS25:
        item = gear._piece25(i, 120, 0)
        s.avatar['artifacts'][item['uid']] = item
        s.avatar['roles'][ROLE]['artifactDict'][str(i)] = item['uid']


reload_end, change_slot = funcs("prologue", dict(magazine=combat.magazine),
    lab.prefix+"cs_Weapon__OnReloadEnd", lab.prefix+"cs_Weapon__OnSetWeapon")
MINOR = 1e-7
TIMESTEP = .02
# 1 ms clearance past the 8 s lock. Rounding absolute times alone can
# leave the third release a few floating point ulps before the deadline.
QQ_STARTS = (0.,8.001,16.002,24.003)

@contextmanager
def prepared(slot=E,rank=6):
    with patch.dict(sys.modules,{"prologue":modules()[1].prologue}), exercise(
            level=18, rank=5, talents=rank, traits=3, prime=5, team=120, gear=False, distance=7.4) as l:
        s, a = l.s, l.a
        equip(s)
        s.slot = slot
        s.equipped = {k:(IDS[k],WID[k]) for k in SLOTS}
        s.ammo = {k:[*s.equipped[k],*combat.magazine(WID[k])] for k in SLOTS}
        assert all(l.levels[k] == 18 for k in (1, 21, 22))
        s.shot = 119
        s.landed = True
        s.combat.strength = lambda *args: strength(s.combat,*args)
        s.combat.grow()
        s.abilities.hold(WID[slot])
        tr = attach(l)
        assert tr.active() and tr.config == cn_range.DEFAULTS and tr.targets == {MOB}
        assert s.monsters == {MOB:5_000_000.} and s.places[MOB] == (0.,0.,7.4)
        assert a.astral25.changed()==5 and a.contracts.equipped()=={1691:5}
        assert a.energy==200 and a.stacks==0 and not a.weak and not a.wisdom and a.power_ready28()
        assert not a.astral25.bonus(l.now) and not a._phoenix and not a.law20(l.now)
        assert all(bool(a.talent20(i))==(i<=rank) for i in range(1,7))
        yield l,tr

def window(rows,actions,begin,duration):
    end=round(begin+duration,6)
    subset=[r for r in rows if begin<=r["t"]<end]
    sums={k:math.fsum(r["amount"] for r in subset if r["source"]==k) for k in CODES}
    counts={k:sum(r["source"]==k for r in subset) for k in CODES}
    total=math.fsum(sums.values())
    assert math.isclose(total,math.fsum(r["amount"] for r in subset),abs_tol=1e-5)
    commands=[a for a in actions if begin<=a["t"]<end]
    return dict(begin=begin,end_exclusive=end,total=total,dps=total/duration,
        damage=sums,counts=counts,hits=len(subset),
        shots=sum(a["action"]=="fire" for a in commands),
        precision=sum(r["precision"] and r["source"] in ("linear","primary") for r in subset),
        reloads=sum(a["action"]=="reload_end" for a in commands),
        first=subset[0]["t"] if subset else None,last=subset[-1]["t"] if subset else None)

def replay(name,route,*,slot=E,buff=False,ring=False,old_bird=False,
           follow=False,no_swap=False,repeat_qv=False,repeat_qq=False,exit_wait=None,step=TIMESTEP,rank=6,hold12=False,second=False):
    """Schedule key press/release, contact, ammunition and legal time in order.
    'follow' returns to firearms after 12 or 18 swords. 'repeat_qv' takes a separate
    QV action between volleys after leaving the super, if resources permit.
    """
    assert route in ("eye","dawn","gun","qq")
    assert not repeat_qq or route=="qq"
    assert not repeat_qv or route=="eye"
    assert exit_wait is None or (route=="dawn" and follow and exit_wait>=.35)
    assert not ring or route=="eye"
    assert not second or rank==6 and (route=='dawn' or route=='eye' and ring)
    f2_at=None
    pre=tm.LEAD if buff else 0.
    F=round(pre+(tm.EYE if route=="eye" else tm.DAWN),6) if route in ("eye","dawn") else None
    # A complete 30 s window, plus a separate F-relative 10 s window within it.
    limit=30.
    nblades=18 if rank>=5 else 12
    refunds=144 if rank>=5 else 0
    exit_t=round((300-nblades*18+refunds)/10.,6)
    queue=[]; order=itertools.count()
    actions=[]; rows=[]; shots=collections.Counter()
    def push(t,action,*args):
        t=round(t,6)
        if t<limit: heapq.heappush(queue,(t,next(order),action,args))
    def pair(offset,inputs):
        for skill,key,release in inputs:
            push(offset+key,"press",skill)
            push(offset+release,"release",skill)
    def reserve_qq(t,duration,now):
        # A full three-round burst must end at least .35 s before a fixed QQ
        # opener. Reload and weapon-switch periods cannot overlap a QQ either.
        if repeat_qq:
            for start in QQ_STARTS[1:]:
                if start>now and t+duration>start+MINOR:
                    return round(start+tm.QQ[-1][2]+.50,6)
        return t
    def fresh_burst(t,now,slot):
        cfg=GUN[slot]
        duration=cfg["prepareTime"]+(cfg["semiNumber"]-1)*cfg.get("semiTime",0.)+.35
        push(reserve_qq(t,duration,now)+cfg["prepareTime"],"fire",0)
    if buff:pair(0,tm.DEFENCE)
    if route=="eye":
        pair(pre,tm.QV)
        push(pre+tm.QV_HIT,"flare")
        push(F,"eye")
        push(F+.488,"lift")
        push(F+1.009,"air")
        push(F+10.,"ground")
        if ring:
            push(F+1.130,"ring_press")
            push(F+1.273,"ring_release")
            push(F+1.400,"ring_contact")
        # With V, charge only after release + 0.50 s recovery.
        first=max(1.890,1.773+GUN[slot]["prepareTime"]) if ring else 1.890
        push(F+first,"fire",0)
    elif route=="dawn":
        pair(pre,tm.QQ)
        if old_bird:
            for t in tm.BIRD_CADENCE:push(pre+t/1000,"phoenix")
        else:
            for j in range(150):push(pre+tm.QQ_HIT+j*.2,"phoenix")
        push(F,"dawn")
        push(F+1.420,"press",2203)
        push(F+1.447,"release",2203)
        for idx,(launch,contact) in enumerate(tm.SWORD[:nblades],1):
            push(F+launch/1000,"launch",idx)
            push(F+contact/1000,"sword",idx)
        push(F+exit_t,"end_dawn")
        if follow:
            if exit_wait is None:exit_wait=GUN[slot]["switchInTime"]
            push(F+(12. if hold12 else exit_t)+exit_wait+GUN[slot]["prepareTime"],"fire",0)
    elif route=="qq":
        assert not buff
        for start in (QQ_STARTS if repeat_qq else (0.,)):
            pair(start,tm.QQ)
            for j in range(25):push(start+tm.QQ_HIT+j*.2,"phoenix")
        fresh_burst(tm.QQ[-1][2]+.50,0.,slot)
    else:
        push(GUN[slot]["prepareTime"],"fire",0)
    push(10,"checkpoint")
    with prepared(slot,rank) as (l,tr):
        a,s=l.a,l.s
        ctl=s.abilities
        counter=s.damage
        def record(target,hit,amount,weak=False,**kw):
            before,native_hits=(tr.count or {}).get("totalDamage",0.),tr.hits
            value=counter(target,hit,amount,weak,**kw)
            assert target==MOB and value>0 and s.monsters[MOB]==5_000_000
            assert tr.hits==native_hits+1 and math.isclose(tr.count['totalDamage']-before,value,abs_tol=1.e-5), (kw['how'], tr.hits, native_hits)

            how=kw["how"]
            source=NAMES[how]
            rows.append(dict(t=round(l.now-l.start,6),source=source,how=how,amount=value,
                precision=bool(weak),stacks=a.stacks,proj=a.energy,law=a.law20(l.now),in_eye=a.eye27.active(l.now),
                solar=a.solar20(l.now),sense=l.now<a.contracts.until,pre_credit=amount,
                in_dawn=a.super_on(),wisdom=a.wisdom,marked=a._weak_charges.get(MOB,0),
                star=a.astral25.bonus(l.now),ring=a.ring27.contains(MOB,l.now)))
            return value
        s.damage=record
        handles={};next_ready={};children={}
        num=0; qv_earliest=None;start_stacks=None
        initial={key:s.ammo[key][2:].copy() for key in SLOTS}
        while queue:
            t,_,kind,args=heapq.heappop(queue)
            l.at(t,step)
            info=dict(t=t,action=kind)
            if kind in ("press","release"):
                skill,=args
                info["skill"]=skill
                if kind=="press":
                    assert t+MINOR>=next_ready.get(skill,0)
                    handles[skill]=l.press(skill)
                    next_ready[skill]=t+modules()[1].info(skill).get("cd",0)
                else:
                    root=l.release(handles[skill])
                    assert root in a.released and a.started[root][0]==skill
                    if skill==1842:
                        bird=l.spell(root,982)
                        assert a._phoenix[root]["enhanced27"]
                        info["enhanced"]=True
                    elif skill==1845:
                        orb=l.spell(root,1018)
                        qv_earliest=t+8.
            elif kind=="flare":
                l.hit(orb)
                assert a._weak_charges.get(MOB)==6
            elif kind=="eye":
                assert a.power_ready28()
                start_stacks=a.stacks
                req=pc.FRAME.pack(pc.REQUEST,113,1845,0,l.now,l.now+a.enhanced27.left28(l.now))
                assert pc.accept(a,l.now,req) and a.eye27.active(l.now)
            elif kind=="lift":
                lift=l.press(2208)
            elif kind=="air":
                l.release(lift)
                s.landed=False
                s.position=(0.,3.,0.)
            elif kind=="ground":
                assert not a.eye27.active(l.now+MINOR)
                s.landed=True
                s.position=(0.,0.,0.)
            elif kind=="ring_press":
                rv=l.press(1845)
            elif kind=="ring_release":
                rv_proj=l.spell(l.release(rv),1018)
            elif kind=="ring_contact":
                l.hit(rv_proj)
                assert a.ring27.contains(MOB,l.now)
            elif kind=="dawn":
                assert a.power_ready28()
                start_stacks=a.stacks
                l.input(171)
                assert a.super_on() and a.dawn23.energy==300.
            elif kind=="end_dawn":
                assert math.isclose(ctl.until,l.now,abs_tol=1.e-6), (rank, round(ctl.until-l.now,4), exit_t, nblades, a.dawn23.spent, a.dawn23.refunded)
                assert (a.dawn23.spent,a.dawn23.refunded)==(nblades,refunds), (rank,a.dawn23.spent,a.dawn23.refunded,nblades,refunds)
                ctl.leave()
                assert not a.super_on()
                info.update(energy_return=a.dawn23.refunded,sword_costs=a.dawn23.spent,
                            linked_for=a.enhancement_lock30(l.now)[0])
            elif kind=="phoenix":
                l.hit(bird)
            elif kind=="launch":
                idx,=args
                children[idx]=l.spell(handles[2203],1181 if idx%3==0 else 1178)
                assert a.dawn23.spent==idx
                info.update(phase=(idx-1)%3+1,index=idx)
            elif kind=="sword":
                idx,=args
                l.hit(children.pop(idx))
                info["index"]=idx
                phoenix=next(iter(a._phoenix.values()))
                info.update(bird_growth=phoenix["growth26"],bird_stored=phoenix["bank26"],
                            energy_return=a.dawn23.refunded)
                assert info["bird_stored"]==idx and info["bird_growth"]==min(idx,16)
                if idx==18:
                    push(t+ECHO_DELAY[route],"f2_check")
            elif kind=="f2_check":
                assert rank>=5 and f2_at is None
                f2_at=t
                assert math.isclose(t,pre+(12.780 if route=='dawn' else 7.710),abs_tol=.00001)
                assert a.super_on() if route=='dawn' else a.eye27.active(l.now)
                if second:
                    info['input']=second_f(l,route)
                    assert a.super_on() if route=='dawn' else a.eye27.active(l.now)
                info.update(second=second)

            elif kind=="reload_end":
                assert s.ammo[s.slot][2]==0 and s.ammo[s.slot][3]>0 and not a.eye27.active(l.now)
                reload_end(s,ME,s.slot)
                fresh_burst(t,t,s.slot)
            elif kind=="switch":
                assert s.slot==E and s.ammo[E][2:]==[0,0]
                change_slot(s,ME,K)
                fresh_burst(t,t,K)
            elif kind=="fire":
                phase,=args
                current=s.slot
                cfg=GUN[current]
                ammo=s.ammo[current]
                assert not a.super_on() and ammo[2]>0
                loaded_before=sum(ammo[2:])
                number=120+num
                proj=20000+num
                parent=10001 if current==E else 10002
                n=len(rows)
                l.pkt((5,{1:parent,57:3,247:1,210:number}),(2,{1:proj,3:parent,14:MUZZLE[current]}))
                l.hit(proj,part=WEAK)
                assert rows[n]["how"]==WID[current] and rows[n]["precision"]
                assert sum(s.ammo[current][2:])==loaded_before-1
                info.update(phase=phase+1,number=num+1,hit=True)
                num+=1;shots[current]+=1
                if num==12 and rank>=5 and route=='eye' and ring and current==E:
                    push(t+ECHO_DELAY[route],"f2_check")

                if ammo[2]==0:
                    if ammo[3]>0:
                        push(reserve_qq(t,cfg["reloadTime"],t)+cfg["reloadTime"],"reload_end")
                    elif current==E and not no_swap:
                        switch=cfg["switchOutTime"]+GUN[K]["switchInTime"]
                        push(reserve_qq(t,switch,t)+switch,"switch")
                else:
                    phase=(phase+1)%cfg["semiNumber"]
                    dt=cfg["semiTime"] if phase else cfg["intervalTime"]+cfg["prepareTime"]
                    if repeat_qv and phase==0 and t>F+10 and t+.35+.623>=qv_earliest and a.energy>=40:
                        pair(t+.35,tm.QV)
                        push(t+.35+tm.QV_HIT,"flare")
                        push(t+.35+.623+.50+cfg["prepareTime"],"fire",0)
                    elif repeat_qq and phase==0:fresh_burst(t+cfg["intervalTime"],t,current)
                    else:push(t+dt,"fire",phase)
            elif kind=="checkpoint":
                pass
            else:raise ValueError(kind)
            info.update(slot=s.slot,ammo=s.ammo[s.slot][2:].copy(),stacks=a.stacks,proj=a.energy,
                       law=a.law20(l.now),marked=a._weak_charges.get(MOB,0),dawnEnergy=a.dawn23.energy)
            actions.append(info)
        l.at(limit,step)
        final={key:s.ammo[key][2:].copy() for key in SLOTS}
        assert not children and sum(initial[E])-sum(final[E])==shots[E]
        assert 0<=final[K][0]<=initial[K][0] and 0<=final[K][1]<=initial[K][1],(initial[K],final[K],shots[K])
        assert math.isclose(math.fsum(r["amount"] for r in rows),tr.count["totalDamage"],abs_tol=1.e-5)
        assert len(rows)==tr.hits and s.monsters=={MOB:5_000_000.}
        if route=="dawn":
            assert sum(r["source"]=="sword" for r in rows)==nblades
            assert sum(r["source"]=="phoenix" for r in rows)>45
            assert sum(r["source"]=="resonance" for r in rows)==nblades
        if route=="qq":
            assert sum(r["source"]=="phoenix" for r in rows)==(100 if repeat_qq else 25)
        if ring:assert sum(r["source"]=="ring" for r in rows)==5
        if route=="eye":
            assert sum(r["source"]=="mark" and r["in_eye"] for r in rows)==sum(r["source"] in ("linear","primary") and r["in_eye"] for r in rows)>0
        out=dict(name=name,route=route,buffs=buff,ring=ring,slot=slot,follow=follow,exit_wait=exit_wait,
                 repeat_qv=repeat_qv,repeat_qq=repeat_qq,old_bird=old_bird,no_swap=no_swap,F=F,F_stacks=start_stacks,
                 initial_ammo=initial,end_ammo=final,step=step,shots=shots,
                 blade_limit=nblades if route=="dawn" else 0,refund=refunds if route=="dawn" else 0,exit_s=exit_t if route=="dawn" else 10.,
                 native_total=tr.count["totalDamage"],native_count=tr.hits,
                 w10=window(rows,actions,0,10),w30=window(rows,actions,0,30),
                 afterF=window(rows,actions,F,10) if F else None,ledger=rows,actions=actions)
        assert not a.eye27.active(l.now) and not a.super_on()
        for k in ("w10","w30","afterF"):
            w=out[k]
            if not w:continue
            w["sharePct"]={src:100.*value/w["total"] for src,value in w["damage"].items()}
            assert w["shots"]==w["precision"]
        out['second']=second
        out['f2_at']=f2_at if second else None
        out['f2_check']=f2_at
        return out
