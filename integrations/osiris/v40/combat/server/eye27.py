"""Single shared super slot. The ranged branch keeps the existing gun slots."""
import math
import eye_input29
from gesture_feed20 import notify_movement23
from hold27 import Hold27
from enhanced27 import Enhanced27
from ring27 import Ring27

Q,V,HOVER,DASH,ORB = 1841,1848,2208,2204,1845
PAIR=(HOVER,DASH)
FIRE_TYPES=(58,56)
LIFT_WINDOW=.70
DASH_CD=1.  # 2204 local SkillInfo. Separate from super charge.
SECONDS=10.
# Only the enemy visual goes dark. There is no corresponding gun cooldown.
MARK_GAP35=.065
MARK_VISIBLE35=.085
def point(p):
    return isinstance(p,(tuple,list)) and len(p)==3 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in p)

class Eye27:
    def __init__(self,a):
        self.a=a
        a.hold27=Hold27(a)
        a.enhanced27=Enhanced27()
        a.ring27=Ring27(a)
        self.until=0.
        self.scene=None
        self.hover=False
        self.used=False
        self.token=None
        self.lift_until30=0.
        self.dash_at30=0.
        self.air_seen30=False
        self.raise_cid30=None
        self.raise_time30=0.
        self.pending={}
        self.owned={}
        self.cast31=None
        self.ground=None
        self.moves=set()
        self.serial=0
        self.local29=False
        self.gun29=None
        self.request29=0.

    def active(self,now):
        return self.until>now and self.a.active() and self.scene==self.a.scene22()

    def bind(self,data,enabled):
        skills=data.get('SkillLite_skillData',{})
        buttons={(HOVER if self.lift_until30 else DASH):10,ORB:9} if enabled else {Q:10,V:9}
        for k in (Q,V,1842,1845,1849,1851,HOVER,DASH):
            if k not in skills:continue
            skills[k]['button']=buttons.get(k,0)
        if enabled and ORB in skills:skills[ORB]['enable']=not self.used

    def loadout(self,data):
        if not self.until:return
        import prologue
        extra=prologue.skills(PAIR,buttons={DASH:0,HOVER:0})
        for k,ids in [('SkillLite_skillData',PAIR),('Slot_slotData',FIRE_TYPES)]:
            for n in ids:
                data[k][n]=extra[k][n]
        self.bind(data,True)

    def ui(self,on):
        a=self.a
        ctl=a.s.abilities
        data=ctl.known
        rows=data.get('SkillLite_skillData',{})
        if Q not in rows:return
        slots=data['Slot_slotData']
        added=on and HOVER not in rows
        if added:
            self.loadout(data)
        self.bind(data,on)
        if ORB in rows:rows[ORB]['enable']=not on or not self.used
        a.projection29(force=True)
        if a.ready():
            # Clear the previous button owner first. The last row bound
            # wins on the native action bar, including on exit.
            keys=[k for k in (Q,V,1842,1845,1849,1851,HOVER,DASH) if k in rows]
            if added:
                for k in PAIR:ctl.set('SkillLite_skillData',k,value=dict(rows[k],button=0))
                for k in FIRE_TYPES:ctl.set('Slot_slotData',k,value=slots[k])
            for k in sorted(keys,key=lambda k:bool(rows[k]['button'])):
                ctl.set('SkillLite_skillData',k,'button',value=rows[k]['button'])
            if ORB in rows:ctl.set('SkillLite_skillData',ORB,'enable',value=rows[ORB]['enable'])
        if not on:
            for name,d,keys in [('SkillLite_skillData',rows,PAIR),('Slot_slotData',slots,FIRE_TYPES)]:
                for key in keys:
                    if d.pop(key,None) is not None and a.ready():ctl.set(name,key,value=None)
        if a.ready():a.s.entity_call('Slot.UpdateSlot',[50,51,52,53,54,55,*FIRE_TYPES],True,eid=a.s.avatar_id)

    def _raise30(self,now):
        """Touch activation or missed PC acknowledgement. Ask the client's movement skill to handle lift,
        collisions and altitude; never synthesize a position or landing."""
        s=self.a.s
        if not self.a.ready():return
        self.raise_cid30=cid=11300000+2*next(s.combat.numbers)
        self.raise_time30=now
        self.a.field_event(1,{1:cid,10:HOVER,202:True})
        for cmd in (1,2):self.a.field_event(5,{1:cid,57:cmd})

    def _finish_raise30(self,now,abort=False):
        cid=self.raise_cid30
        if cid is None or (not abort and now-self.raise_time30<.52):return
        self.raise_cid30=None
        if self.scene==self.a.scene22() and self.a.s.characters.role=='h113':
            self.a.field_event(5,{1:cid,57:4 if abort else 3})
            self.a.field_event(5,{1:cid,57:5})

    def _bind_dash30(self,why):
        if not self.lift_until30:return
        self.lift_until30=0.
        self.ui(True)
        self.a.s.log(f'h113 eye30 lift={why} Q=2204')

    def start(self,root,now):
        a=self.a
        if a.enhanced27.route28(now)!=ORB or self.until or a._aim20 is not None or a.super_on():return False
        self.gun29=eye_input29.gun_slot(a.s)
        a.enhanced27.spend28()
        a._aborted20.update(key for key,(skill,_) in a.started.items()
                            if skill in (Q,V) and key not in a.released)
        a.switch(0)
        self.serial+=1
        self.token=(root,self.serial)
        self.scene=a.scene22()
        self.used=False
        self.cast31=None
        self.hover=True
        self.air_seen30=False
        self.lift_until30=now+LIFT_WINDOW if self.local29 else 0.
        self.dash_at30=now
        self.until=now+SECONDS
        if getattr(a,"echo40",None):a.echo40.begin(now,1845)
        self.reckoning30=0
        # PC Eye uses the gun path. A native touch or a stale 171 command
        # may have predicted a sword transform before server confirmation.
        eye_input29.restore(a,'pc' if self.local29 else 'native',predicted=not self.local29)
        self.ground=a.s.position[1] if getattr(a.s,'landed',True) and point(a.s.position) else None
        a.astral25.cast(now)
        a.hold27.begin(now,self.until)
        a.ring27.open(self.token,now)
        # 3125 runs LeaveSkillFloatState on finalization. Keep a finite
        # instance throughout lift, even before OnLandedChanged(False).
        # Do not add 1488 or transform 100: either hides/replaces the gun.
        a.buff(a.s.avatar_id,eye_input29.HOLD,SECONDS)
        self.ui(True)
        # Eye V is free, even if the QV round used slot 53 just before F.
        slot=a.s.abilities.known.get('Slot_slotData',{}).get(53,{})
        if a.ready() and slot.get('skillID')==ORB and slot.get('maxEnergy',0)>0:
            a.s.abilities.charge({'FireType':53},slot['maxEnergy'])
        notify_movement23(HOVER)
        if not self.local29:self._raise30(now)
        # The PC view schedules one native 2208 on this edge. Publish it
        # after slot updates, never when Q still belongs to a regular skill.
        a._publish28(now)
        a.refresh_status22(now)
        a.tip('荷鲁斯之眼  10秒    自动升空    Q 伊卡洛斯突进    V 炽日狩猎')
        a.s.log('h113 eye27 enter duration=10')
        return True

    def break_marker35(self,target,hit,state,count,now):
        """Reflect a *confirmed* Eye break without granting a new QV or proc.

        The native 2711 collision handles a direct hit itself. A promoted
        body hit does not reach that callback, and every sixth hit needs a
        fresh native counter even if the sixth was a direct contact.
        """
        from guneye27 import EyeContact35
        body=isinstance(hit,EyeContact35)
        a=self.a
        a.s.log(f'h113 mark35 contact={"body" if body else "native"} left={count} ordinal={state["spent"]}')
        if not body and count!=6:return
        cid=a._native.get((target,2711))
        # Shots while dark still count. Keep one deadline and read the
        # newest count at reappearance so continuous fire cannot delay it.
        if cid is None or 'rearm35' in state:return
        state.setdefault('hud35',cid)
        if now < state.get('visible35',0.) or self.until-now<.2:
            # No new blackout in rapid bursts or just before Eye exits.
            self._show_mark35(target,state,now)
            return
        a.unbuff(target,2711)
        state['rearm35']=now+MARK_GAP35

    def _show_mark35(self,target,state,now):
        a=self.a
        was_hidden=state.pop('rearm35',None) is not None
        left=a.weak.get(target,0.)-now
        count=a._weak_charges.get(target,0)
        body=a._charge_owner20.get(target)
        if (left<=0 or not count or a._weak33.get(target) is not state
                or not a.active() or self.scene!=a.scene22() or a.s.monsters.get(target,0)<=0
                or body is None or body is not a.s.enemies.find(target)):return
        # Buff2711 reads customArgs.weakCnt on start. Do not call mark20:
        # that would reset the 8 s deadline, refund budget and overload trio.
        a.buff(target,2711,max(.55,left) if self.active(now) else left,weakCnt=count)
        if was_hidden:state['visible35']=now+MARK_VISIBLE35
        a.s.log(f'h113 mark35 rearm={count} ordinal={state["spent"]} left={left:.3f}')

    def stop(self,now,reset=False):
        a=self.a
        if self.until:
            if reset:a.hold27.clear()
            else:a.hold27.end(now)
            a.close_marks33()
            # close_marks33 removed all looping marks. Only an unspent
            # original mark can survive a normal exit; never rearm on reset.
            for target,state in tuple(a._weak33.items()):
                if 'rearm35' not in state:continue
                if reset:a._forget_weak(target)
                else:self._show_mark35(target,state,now)
            a.ring27.close()
            self._finish_raise30(now,abort=True)
            self.lift_until30=self.dash_at30=0.
            a.unbuff(a.s.avatar_id,eye_input29.HOLD)
            notify_movement23(0)
            self.until=0.
            eye_input29.restore(a,'reset' if reset else 'expired',predicted=True)
            self.gun29=None
            a._publish28(now)
            self.hover=False
            self.ui(False)
            a.refresh_status22(now)
            a.s.log('h113 eye27 exit')
        if reset:
            self.cast31=None
            self.owned.clear()
            self.pending.clear()
            self.moves.clear()
            a.hold27.clear()
            a.enhanced27.clear()
            a.ring27=Ring27(a)

    def resolve(self,skill,now):
        # A stale 2208 is never a second raise or a free dash.
        if skill==HOVER:return HOVER if self.lift_until30 else None
        if skill in (Q,DASH):
            return DASH if not self.lift_until30 and now>=self.dash_at30 else None
        if skill in (V,ORB) and not self.used and self.cast31 is None:return ORB
        return None

    def press(self,skill,root,now):
        a=self.a
        a.started[root]=(skill,now)
        a.released.add(root)
        self.moves.add(root)
        if skill==ORB:
            # Reserve V without forbidding its own projectile. Rebinding all
            # slots on CMD_START used to cancel 1845 before 1018 was sent.
            if not self.used and self.cast31 is None:
                self.cast31=dict(root=root,deadline=None,released=False,scene=self.scene,
                                 ground=self.ground,position=tuple(a.s.position) if point(a.s.position) else None)
                a.s.log(f'h113 ring31 ready root={root}')
        elif skill==HOVER:
            self._bind_dash30('ack')
        elif skill==DASH:
            self.dash_at30=now+DASH_CD
            notify_movement23(DASH)
            if point(a.s.position):a.fx('e113p_mirage',a.s.position,.42,.6)
            a.s.log(f'h113 eye30 dash=2204 root={root}')

    def phase31(self,root,phase,now):
        v=self.cast31
        if not v or root!=v['root']:return
        if phase==4 or (phase==5 and not v['released']):
            self.cast31=None
            self.owned.pop(root,None)
            if v['released']:self.a.ring27.cancel31(root,now,self.active(now))
            self.a.s.log(f'h113 ring31 cancel root={root}')
        elif phase==1 and not v['released'] and v['deadline'] is None:
            # The PC tap-only event ends at phase 1 in some airborne poses.
            v['deadline']=now+.65
        elif phase==2 and not v['released']:
            v['deadline']=None  # explicit aim, wait for release
        elif phase==3 and not v['released']:
            if not self.a.ring27.launch(root,now):
                self.cast31=None
                return
            self.owned[root]=now+1.1
            v['released']=True
            v['deadline']=now+.38

    def _spend31(self,root,why,now):
        self.cast31=None
        self.used=True
        # Don't rebind Q or reset the whole bar. Sync only changed flags.
        if self.active(now):self.a.projection29()
        self.a.s.log(f'h113 ring31 fire={why} root={root}')

    def _ground31(self,now):
        v=self.cast31
        if not v:return
        root=v['root']
        if not self.a.active() or v['scene']!=self.a.scene22():
            self.cast31=None
            return
        if v['deadline'] is None:
            if not self.until:self.cast31=None
            return
        if now<v['deadline']:return
        # For a confirmed V tap without flight data, use the ground directly
        # beneath the cast. Never pick an enemy, or assume an unknown floor.
        pos,floor=v['position'],v['ground']
        if point(pos) and floor is not None and -.5<=pos[1]-floor<=12.:
            self.phase31(root,3,now)
            if self.a.ring27.land(root,now,pos=(pos[0],floor,pos[2])):
                self._spend31(root,'ground',now)
                return
        self.phase31(root,4,now)

    def rocket(self,root,cid,d,now):
        if not self.cast31 or root!=self.cast31['root']:return
        self.phase31(root,3,now)
        if root not in self.owned or root in self.pending or now>=self.owned[root]:return
        if not self.a.ring27.confirm(root,now):return
        self.owned[root]=now+1.1
        start=d.get(106)
        dst=d.get(4)
        end=dst.get(7) if isinstance(dst,dict) else None
        due=None
        if point(start) and point(end) and .3<math.dist(start,end)<=70:
            due=now+math.dist(start,end)/80.+.1
        elif point(start) and self.ground is not None:
            direction=d.get(107)
            if point(direction) and direction[1]<-.01 and .5<math.hypot(*direction)<1.5:
                travel=(self.ground-start[1])/direction[1]
                if .3<travel<35.:
                    end=tuple(p+v*travel for p,v in zip(start,direction))
                    due=now+math.dist(start,end)/80.+.1
        self.pending[root]=(cid,due,end)
        self._spend31(root,'projectile',now)

    def impact(self,root,cid,target,hit,now):
        if root not in self.owned:return False
        rec=self.pending.get(root)
        if rec and rec[0]==cid and self.owned[root]>now:
            if self.a.ring27.land(root,now,target=target,pos=hit.get(27)):
                self.pending.pop(root,None)
        return True

    def tick(self,now):
        a=self.a
        if self.until:
            if not a.active() or self.scene!=a.scene22():
                self.stop(now,True)
                return
            a.hold27.tick(now)
            # Sample elapsed combat time, not frame count or the frozen
            # buff clock. Pay the tenth second before the normal exit.
            elapsed=min(int(SECONDS),int(now-(self.until-SECONDS)+1.e-7))
            if elapsed>self.reckoning30:
                due=elapsed-self.reckoning30
                self.reckoning30=elapsed
                added=a.grant_reckoning30(ORB,2*due)
                if added:
                    a.s.log(f'h113 eye30 reckoning second={elapsed} added={added} stacks={a.stacks}')
            if now>=self.until:self.stop(now)
            else:
                for target,state in a._weak33.items():
                    if 'rearm35' in state and now>=state['rearm35']:
                        self._show_mark35(target,state,now)
                self._finish_raise30(now)
                if self.lift_until30 and now>=self.lift_until30:
                    # The PC dispatch window closed. Only a still-grounded
                    # actor with no 2208 receipt can take this one fallback.
                    if (now-self.lift_until30<.5 and not self.air_seen30 and
                            getattr(a.s,'landed',None) is True and self.raise_cid30 is None):
                        self._raise30(now)
                        self._bind_dash30('fallback')
                    else:self._bind_dash30('timeout')
                if not self.air_seen30 and getattr(a.s,'landed',True) is False:
                    self.air_seen30=True
                    a.s.log(f'h113 eye30 airborne after={now-self.until+SECONDS:.3f}')
        self._ground31(now)
        for root,(cid,due,end) in list(self.pending.items()):
            if due is not None and now>=due and due<self.owned[root]:
                a.ring27.land(root,now,pos=end)
                self.pending.pop(root,None)
            elif now>=self.owned[root]:self.pending.pop(root,None)
        a.ring27.tick(now)
        if len(self.moves)>64:
            self.moves.intersection_update(a.started)
            self.owned={k:v for k,v in self.owned.items() if k in self.moves}
