"""Isolated CN 113 adapter. Slot numbers/skill IDs are from the supplied data.

The 10 s input window, 40 point cost, regeneration schedule and effect amounts
are local PvE estimates. The client's skill and projectile reports own timing.
"""
import math
import os
import time
import energy29
import talents38 as t38
import eye_input29
if t38.ECHO:
    from echo40 import Echo40
    import echo_input40

from h113_values import combat_row
from osiris_effects import FIRE, RESONANCE33, OsirisEffects, _lane21, _Targets21
from osiris_native import OsirisNative
from phoenix_radius import Radius
from summons import Contracts, Source

PASSIVE, MASTERY, SUPER = 813, 824, 171
INITIAL, COST, REGEN, CHOICE_TIME = 200., 40., 3., 10.
CYCLE_REGEN38 = 5.
COLUMNS = {0: (1841, 1848), 1841: (1842, 1845), 1848: (1849, 1851)}
BRANCHES = (1842, 1845, 1849, 1851)
BUTTONS = COLUMNS[0] + BRANCHES
TRAITS = (912, 902, 904)
SOLAR = BUTTONS + (PASSIVE, MASTERY) + TRAITS
ATTACKS = (2203, 2204, 2207, 2208)
NAMES = {1841: '焚', 1848: '禁', 1842: '焚 · 凤 追踪', 1845: '焚 · 影 弱点',
         1849: '禁 · 凤 环绕回复', 1851: '禁 · 影 7米索敌'}



# camera18 server camera marker

def _camera18(state):
    # Local state only. No polling in the server and no changes to a profile.
    import ctypes, os, struct, tempfile
    from pathlib import Path
    file = Path(__file__).resolve().parents[1]/"runtime"/"camera18.form"
    try:
        stamp = ctypes.windll.kernel32.GetTickCount() & 0xffffffff
        with tempfile.NamedTemporaryFile(dir=file.parent, prefix='cam18-',delete=False) as h:
            tmp = Path(h.name)
            h.write(struct.pack('<III',113,state,stamp))
        try:
            os.replace(tmp,file)
        finally:
            tmp.unlink(missing_ok=True)
    except (OSError,AttributeError):
        pass

from gesture_feed20 import cast16_notify, ENTER, FINISH, ABORT, CLEAR
# The on-hit and targeting spells are children. Only a confirmed projectile
# can stand in for a missing release. No inference from the preview.
REAL20 = {1842:(982,),1845:(1018,),1849:(1041,),1851:(512,),2203:(1178,1181)}
HOLD_LIMIT20 = 45.
# QA captured 328 same-press sword gaps, 300 ms minimum. A retransmission
# with a fresh child ID within half that interval is still the same swing.
# An input (or its release) does not count as a sword until it produces
# an actual 1178/1181 launch.
from dawn23 import MIN_INTERVAL as SWORD_DUPLICATE21, EPS as SWORD_EPS
# CN hit reports identify the shared projectile as BulletData 999. Use its
# 130 m range at 50 m/s plus the previous .45 s tolerance as an upper bound
# for real contacts only. Never extend an estimated forward-cone hit to 130 m.
SWORD_RANGE22, SWORD_SPEED22 = 130., 50.
SWORD_TTL22 = SWORD_RANGE22 / SWORD_SPEED22 + .45

class Osiris(OsirisEffects, OsirisNative):
    def __init__(self, session):
        self.s = session
        from route_feed28 import Feed28
        self._feed28 = Feed28()
        self.radius = Radius(self)
        # A still flying QV must not turn into ordinary gunfire on a swap.
        self._recent_flare23 = {}
        self.mode = self.passive_cid = 0
        self.reset()

    # stat_tuning: h113. Read the real owner, never the borrowed UI card.
    def pve(self, skill):
        return combat_row(self.s, skill)

    def ready(self):
        return getattr(self.s, 'avatar_id', None) in getattr(self.s, 'guids', {})

    def active(self):
        s = self.s
        return s.characters.role == 'h113' and s.arrived and not s.beginner and not s.combat.dead

    def super_on(self):
        form = self.s.abilities.form
        return bool(form and form.get('skillID') == SUPER)

    def reset(self):
        if getattr(self,'echo40',None) is not None:self.echo40.cancel()
        self.echo40=Echo40(self) if t38.ECHO else None
        # Role swaps normally call leave() first. A scene reset or death can
        # arrive before that event. Retire this transform once, never another
        # character's form, and make delayed transform-end messages harmless.
        if hasattr(self,'eye27') and self.eye27.until:self.eye27.stop(time.monotonic(),True)
        if getattr(self,'_in_form20',False):
            ctl=getattr(self.s,'abilities',None)
            if ctl is not None and self.super_on() and callable(getattr(ctl,'leave',None)):
                ctl.leave()
            if self._in_form20:
                from gesture_feed20 import notify_movement23
                notify_movement23(0)
                _camera18(2)
        self._in_form20 = False
        if getattr(self,'_motion20',False):
            cast16_notify(0,CLEAR)
        self._motion20 = False
        self._aim20 = None
        self._origin20 = 0.
        self._aborted20 = set()
        if self.mode:
            self.switch(0)
        if self.passive_cid:
            self.context(0)
        self.mode, self.deadline = 0, 0.
        self.energy, self.stacks = INITIAL, 0
        self._denied29={}
        self._tip29=0.
        self._ready29=False
        self.regen_at = self.arm_at = None
        self.passive_cid = self.fx_number = 0
        self.started, self.effects, self.bullets, self.shots = {}, {}, {}, {}
        self.fired, self.released = {}, set()
        self.sword_sources, self._swing20 = {}, {}
        self._retired_bird23 = {}
        self._dawn22 = {}
        self._round21, self._retired21 = _lane21(self.s), set()
        self._scene28 = None
        self.sweep_at = 0.
        self.clear_native()
        self.reset_effects()
        from astral25 import Astral25
        self.astral25 = Astral25(self)
        self.contracts = Contracts(self)
        from dawn23 import Dawn23
        self.dawn23 = Dawn23(self)
        from eye27 import Eye27
        self.eye27=Eye27(self)
        self._feed28.publish((0, False, 0.),time.monotonic())
        if getattr(getattr(self.s,'abilities',None),'osiris',None) is self:
            self.gate27()

    def _publish28(self, now):
        from route_feed28 import snapshot, ready_q35
        state=snapshot(self,now)
        muted=bool(state[0] and not state[1] and (self._aim20 is not None or not self.power_ready28()))
        self._feed28.publish(state,now,muted=muted,qready=not state[0] and ready_q35(self,now,COST))

    def context(self, cid):
        a = self.s.abilities
        entry = a.known.get('SkillLite_skillData', {}).get(PASSIVE)
        if entry is None:
            return
        if self.ready():
            a.set('SkillLite_skillData', PASSIVE, 'cid', value=cid)
        entry['cid'] = self.passive_cid = cid
        self._sync_context20(bool(cid))
        self.s.log(f'h113 passive native={bool(cid)} slots=90,95,91,92,93')

    def _sync_context20(self, live=True):
        # Keep slots 91..93/95 aligned with genuine progression. Merely
        # having a skill row does not mean the player unlocked it.
        flags = (bool(self.rank20()), *(self.unlocked20(k) for k in (51,52,53))) if live else (False,)*4
        self._flags20 = flags
        a = self.s.abilities
        for skill,enabled in zip((MASTERY,*TRAITS),flags):
            row = a.known.get('SkillLite_skillData',{}).get(skill)
            if row is None or bool(row.get('cid'))==enabled:continue
            cid = 11300000 + 2 * next(self.s.combat.numbers) if enabled else 0
            row['cid'] = cid
            if self.ready():a.set('SkillLite_skillData',skill,'cid',value=cid)
        if not flags[2] and self._words_until:
            self._words_until=0.
        if not flags[3] and self.wisdom:
            self.wisdom=0;self._wisdom_until=0.

    def loadout(self, data):
        skills = data['SkillLite_skillData']
        skills[PASSIVE]['cid'] = self.passive_cid
        for skill in (MASTERY, *TRAITS):
            skills[skill]['cid'] = self.s.abilities.known.get('SkillLite_skillData', {}).get(skill, {}).get('cid', 0)
        data['Slot_slotData'][90]['curEnergy'] = self.energy
        data['Slot_slotData'][95]['curEnergy'] = self.stacks * 10.
        bindings = dict(zip(COLUMNS[self.mode], (10, 9)))
        for skill in BUTTONS:
            skills[skill]['button'] = bindings.get(skill, 0)

        if 3 in data['Slot_slotData']:
            old=self.s.abilities.known.get('Slot_slotData',{}).get(3,{})
            if old.get('skillID')==SUPER:
                for k in ('curEnergy','refreshTime','rateData'):
                    if k in old:data['Slot_slotData'][3][k]=old[k]
            data['Slot_slotData'][3]['forbid']=self.enhanced27.route28(time.monotonic()) is None or self._aim20 is not None
        self.eye27.loadout(data)
        self.projection29(data)

    def projection29(self,data=None,force=False):
        energy29.sync(self,time.monotonic(),COST,data,force)

    def power_ready28(self):
        row=self.s.abilities.known.get('Slot_slotData',{}).get(3,{})
        if row.get('skillID')!=SUPER:
            return not row  # simulation-only fixture without a native slot
        rate=row.get('rateData',{}).get('base',{}).get('rate',0.)
        value=row.get('curEnergy',0.)+max(0.,time.time()-row.get('refreshTime',0.))*rate
        return value+1.e-6>=row.get('useEnergy',100.)

    def gate27(self,now=None):
        ctl=self.s.abilities
        row=ctl.known.get('Slot_slotData',{}).get(3)
        if not row or row.get('skillID')!=SUPER:return
        if now is None:now=time.monotonic()
        blocked=self.enhanced27.route28(now) is None or self._aim20 is not None
        if row.get('forbid')!=blocked:
            row['forbid']=blocked
            if self.ready():
                ctl.set('Slot_slotData',3,'forbid',value=blocked)
                self.s.entity_call('Slot.UpdateSlot',[3],True,eid=self.s.avatar_id)

    def tip(self, text):
        if t38.ECHO and os.getenv("H113_LANG", "cn") == "en":
            from tips_en40 import localized_tip
            text = localized_tip(text)
        if self.ready():
            self.s.entity_call('ShowTips', text, eid=self.s.avatar_id)

    def switch(self, mode):
        # Unbind both old buttons before binding the replacement pair. Keep
        # other slots (especially the firearm and jump) unchanged.
        a = self.s.abilities
        data = a.known.get('SkillLite_skillData', {})
        bindings = dict(zip(COLUMNS[mode], (10, 9)))
        for skill in (*[k for k in BUTTONS if k not in bindings], *bindings):
            value = bindings.get(skill, 0)
            if skill in data and data[skill]['button'] != value:
                data[skill]['button'] = value
                if self.ready():
                    a.set('SkillLite_skillData', skill, 'button', value=value)
        self.mode = mode
        self.gate27()
        self.deadline = time.monotonic() + CHOICE_TIME if mode else 0.
        if self.ready():
            self.s.entity_call('Slot.UpdateSlot', [50,51,52,53,54,55], True, eid=self.s.avatar_id)
        self.s.log(f'h113 buttons mode={mode} Q={COLUMNS[mode][0]} V={COLUMNS[mode][1]}')

    def sync_slot(self, slot, value):
        a = self.s.abilities
        record = a.known.get('Slot_slotData', {}).get(slot)
        if record:
            record['curEnergy'] = float(value)
            a.charge({'FireType': slot}, value)

    def sync_stacks(self):
        self.sync_slot(95, self.stacks * 10.)

    def change(self, delta, source, now):
        old = self.energy
        self.energy = max(0., min(INITIAL, old + delta))
        if self.energy != old:
            if delta < 0 and (self.regen_at is None or old==INITIAL):
                self.regen_at = now + 1.
            self.sync_slot(90, self.energy)
            if (old<COST)!=(self.energy<COST):
                if self.energy<COST:energy29.close_pending(self,now,BUTTONS)
                self.projection29()
            self.s.log(f'h113 solar {source} {old:g}->{self.energy:g}')

    def _practice21(self):
        # A new practice layout reuses the same room. Retire pending hits
        # before the first tick or input, including a held attack and queued
        # gun pellets. Preserve the player's loadout, energy and transform.
        lane = _lane21(self.s)
        scene = self.scene22()
        if self._scene28 is None:
            self._scene28 = scene
        if lane == self._round21 and scene == self._scene28:
            return
        self._scene28, self._round21 = scene, lane
        if self.echo40:self.echo40.cancel()
        self.eye27.stop(time.monotonic(),True)
        self._publish28(time.monotonic())
        self.gate27()
        for target in list(self.weak):self._forget_weak(target)
        self._abort20(time.monotonic())
        if self.mode:
            self.switch(0)
        self._aborted20.update(self.started)
        self._retired21.update(self.shots)
        self._retired21.update(self.bullets)
        self._dawn22.clear()
        self._swing20.clear()
        self.sword_sources.clear()
        self._pending.clear()
        self._diving.clear()
        self._phases.clear()
        self._paths.clear()
        self._flares23.clear()
        self._sword_step, self._sword_until = 0, 0.
        self.clear_guard22()
        self._support_until = 0.
        self._ward_until = self._respond_until21 = self._guard_until21 = 0.
        self._ward_source21 = self._ward_root = self._locked = self._ward_owner20 = None
        self._ward_left = 0
        self._ward_shots21.clear()
        self.end_field()
        for root in tuple(self._phoenix):
            self.finish_phoenix(root,'round')
        if self._master17:
            for shot in self._master17.values():
                if shot['handle'] is not None:
                    shot['handle'].cancel()
            self._master17.clear()
        self._visual20.publish(self,time.monotonic(),force=True)
        self.refresh_status22(time.monotonic())

    def resolve(self, skill, cid):
        if skill not in BUTTONS + ATTACKS + (SUPER,):
            return skill
        if not self.active() or cid in self.started:
            return None
        self._practice21()
        now = time.monotonic()
        self.eye27.tick(now)
        if self.eye27.active(now):
            if skill==SUPER and not self.eye27.hover and self.ready():
                eye_input29.restore(self,'duplicate-native',predicted=True)
                self.eye27.ui(True)
            return self.eye27.resolve(skill,now)
        if self.super_on():
            # The inherited 3 s grace period is for the last swing only.
            # Do not allow a new sword, dive or dash after energy runs out.
            ctl=self.s.abilities
            if getattr(ctl,'leaving',False) or time.monotonic()>=getattr(ctl,'until',float('inf')):
                return None
            if skill == 2203 and not self.dawn23.can_pay(time.monotonic()):
                return None
            return skill if skill in ATTACKS else None
        if skill in ATTACKS:
            return None
        if skill == SUPER:
            if self.mode and now>=self.deadline:self.switch(0)
            if self.enhanced27.route28(now) is None or self._aim20 is not None:
                self.gate27(now)
                eye_input29.restore(self,'rejected-native',predicted=True)
                return None
            if not self.power_ready28():
                eye_input29.restore(self,'empty-native',predicted=True)
                return None
            return SUPER
        if self._denied29.get(cid,0.)>now:return None
        if self.energy<COST:
            energy29.reject(self,cid,now,COST,BUTTONS)
            return None
        # One accepted second press owns the branch until release/cancel.
        # Key-repeat and a second skill cannot steal the pending projectile.
        now = time.monotonic()
        if self._aim20 is not None:
            if self._holding20(now):
                return None
            self._abort20(now)
        if self.mode and now >= self.deadline:
            self.switch(0)
        if self.mode and skill in COLUMNS[0]:
            # A build may send the initial skill until its UI has refreshed.
            skill = COLUMNS[self.mode][COLUMNS[0].index(skill)]
        if skill not in COLUMNS[self.mode]:
            return None
        return skill

    def enter(self):
        self.enhanced27.spend28()
        self.gate27()
        for cid in self._dawn22:
            self._pending.pop((2203,cid),None)
            self._phases.pop(cid,None)
        self._dawn22.clear()
        self._abort20(time.monotonic())
        # A physical key can stay down across a transform. Do not turn a late
        # key-up into a fresh primer once the normal skill bar reappears.
        # Already released branches keep their projectiles and timers.
        self._aborted20.update(key for key,(skill,_) in self.started.items()
                               if skill in BUTTONS and key not in self.released)
        self._in_form20 = True
        cast16_notify(0,CLEAR)
        self._motion20 = False
        if self.mode:
            self.switch(0)
        self.buff(self.s.avatar_id, 3125, -1.)
        now = time.monotonic()
        self.dawn23.enter(now)
        if self.echo40:self.echo40.begin(now,1842)
        self._publish28(now)
        self.astral25.cast(now)
        self.super_enter(now)
        self.refresh_status22(time.monotonic())
        self.tip('黎明神剑   左键 剑光    Q 突进    V 俯冲')
        self.s.log('h113 transform=100 enter')
        _camera18(1)

    def leave(self):
        self._in_form20 = False
        if not self.active():
            self._dawn22.clear()
        self._aborted20.update(key for key,(skill,_) in self.started.items() if skill in ATTACKS)
        self._swing20.clear()
        # A sword already in flight may still report a contact just after
        # returning to the gun. Keep only those concrete projectile IDs.
        self.sword_sources = {k:v for k,v in self.sword_sources.items() if v in self._dawn22}
        self.dawn23.leave()
        self._publish28(time.monotonic())
        self.super_leave(time.monotonic())
        self.unbuff(self.s.avatar_id, 3125)
        self.refresh_status22(time.monotonic())
        self.s.log('h113 transform=100 exit')
        _camera18(2)

    def _holding20(self, now):
        skill, pressed = self.started.get(self._aim20,(None,0.))
        return (skill in BRANCHES and skill in COLUMNS[self.mode] and pressed < self.deadline
                and 0. <= now-pressed < HOLD_LIMIT20 and not self.super_on() and self.active())

    def _abort20(self, now):
        root = self._aim20
        if root is None:return
        skill = self.started[root][0]
        self._aborted20.add(root)
        self._aim20 = None
        self.gate27()
        self._publish28(now)
        cast16_notify(skill,ABORT,self._origin20)
        self._origin20 = 0.
        if self.mode and now >= self.deadline:
            self.switch(0)

    def release(self, root, now, *, projectile=False):
        if root in self.released or root in self._aborted20 or root not in self.started:
            return
        skill, stamp = self.started[root]
        if root in self.eye27.moves:return
        if skill in ATTACKS:
            ctl = self.s.abilities
            expired = getattr(ctl,'leaving',False) or now >= getattr(ctl,'until',math.inf)
            if not self.super_on() or expired:return
        if skill in BRANCHES:
            if self._aim20 != root:return
            if not self._holding20(now) or self.energy<COST:
                self._abort20(now)
                return
            self._aim20 = None
            cast16_notify(skill,FINISH,self._origin20)
            self._origin20 = 0.
            self.started[root] = (skill, now) # keep full post-flight lifetime
        self.released.add(root)
        if skill in BUTTONS:
            if self.super_on() or skill not in COLUMNS[self.mode]:
                return
            if skill in COLUMNS[0]:
                self.switch(skill)
                self.prime_traits(now)
                note = f'    宗师之威 {self.wisdom}层' if self.wisdom else ''
                self.tip(f'{NAMES[skill]}   ·   Q 凤    V 影' + note)
            else:
                self.switch(0)
                if self.energy < COST:
                    return
                self.change(-COST, 'branch', now)
                self.contracts.cast(now)
                self.astral25.cast(now)
                empowered = self.cast_effect(skill, root, now)
                self.gate27(now)
                self._publish28(now)
                projection30 = (f'投影不足 {self.energy:g}/{COST:g}，射击命中可加速回复' if self.energy<COST
                                else f'投影 {self.energy:g}/200')
                if skill in (1842,1845):
                    if empowered:
                        label = '强化焚·凤' if skill==1842 else '强化焚·影'
                        note = '超能可用' if self.power_ready28() else '超能尚未充满'
                    else:
                        label = '普通焚·凤' if skill==1842 else '普通焚·影'
                        remaining,linked = self.enhancement_lock30(now)
                        note = ('火凤退场后可强化' if linked else
                                f'{remaining:.1f}秒后可强化' if remaining>0. else '下次可强化')
                    self.tip(f'{label}    {note}    {projection30}')
                elif self.energy<COST:
                    self.tip(f'{NAMES[skill]}    {projection30}')
                elif skill == 1849:
                    self.tip(f'禁·凤  {self._support_note}    持续治疗 8秒    精准可续时')
                else:
                    self.tip(f'{NAMES[skill]}    投影 {self.energy:g}/200    清算 {self.stacks}')
        elif skill in ATTACKS and self.super_on():
            if skill == 2203:
                self._swing20[root] = (None, now)
                from gesture_feed20 import notify_movement23
                notify_movement23(2203)
            else:
                self.cast_effect(skill, root, now)
        else:
            return
        if skill in COLUMNS[0]:
            cast16_notify(skill)
            self._motion20 = True
        if skill in BUTTONS:self.refresh_status22(now)
        self.s.log(f'h113 release skill={skill} cid={root}')

    def _capsule22(self, source, origin, yaw):
        # V21's fourth talent adds 60% to the third strike's path, not its
        # splash. Supplement only the extra shell, never ordinary misses.
        if origin is None or self._phases.get(source)!=3 or not self.talent20(4):
            return None
        fwd = (math.sin(yaw), math.cos(yaw))
        # Test the expanded portion before choosing its nearest candidate.
        # A closer enemy off that path cannot mask an eligible contact.
        for mob in self._near(origin, 50.):
            x,y,z=(a-b for a,b in zip(self.s.places[mob],origin))
            if x*fwd[0]+z*fwd[1] <= 0:continue
            lateral=abs(x*fwd[1]-z*fwd[0])
            if lateral<=1.6 and abs(y)<=4.8 and (lateral>1. or abs(y)>3.):
                return mob
        return None

    def _trace_sword22(self, source, now):
        key = (2203,source)
        if key not in self._pending or source in self._dawn22:
            return
        _, origin, yaw = self._pending[key]
        until = now + SWORD_TTL22
        self._pending[key] = (until, origin, yaw)
        self._dawn22[source] = dict(until=until, origin=origin, phase=self._phases.get(source,1),
                                    targets=_Targets21(self.s), radius=SWORD_RANGE22+6.)
        mob=self._capsule22(source,origin,yaw)
        if mob is not None:
            # Prefer a confirmed hit, but let an enlarged collision catch a
            # near miss if the same target is still in the shell on arrival.
            delay=math.dist(self.s.places[mob],origin)/SWORD_SPEED22+.45
            self._dawn22[source]['extra']=(mob,now+delay)

    def _sword21(self, root, cid, spell, now):
        # A held attack can emit dozens of projectiles from ONE release.
        # Each accepted 1178/1181 owns a pending hit and all its AoE children.
        # Exact event IDs were already deduplicated by event().
        if root not in self._swing20:return
        previous, stamp = self._swing20[root]
        age = now-stamp
        if previous is not None and age + SWORD_EPS < SWORD_DUPLICATE21:
            self.sword_sources[cid] = previous
            return
        ctl = self.s.abilities
        expired = getattr(ctl,'leaving',False) or now >= getattr(ctl,'until',math.inf)
        if expired or not self.dawn23.can_launch(now):
            self.sword_sources[cid] = None
            return
        self._swing20[root] = (cid,now)
        self.sword_sources[cid] = cid
        # Trust a native finisher, never promote three normal reports to one.
        phase = 2 if self._sword_step == 1 and now < self._sword_until else 1
        self.sword_phase(cid,3 if spell == 1181 else phase)
        self.cast_effect(2203,cid,now)
        if (2203,cid) not in self._pending:
            self.sword_sources[cid]=None
            return
        self._trace_sword22(cid,now)
        self.s.log(f'h113 sword spell={spell} root={root} strike={cid}')

    def stale_flare23(self, command, cid, selected):
        if not self._recent_flare23 or cid is None:return False
        if command in (1,2):
            # A new cast or bullet can legitimately reuse the same local ID.
            self._recent_flare23.pop(cid,None)
            return False
        if command!=3 or cid not in self._recent_flare23:return False
        if time.monotonic() >= self._recent_flare23[cid]:
            del self._recent_flare23[cid]
            return False
        return not selected or cid not in self.effects

    def event(self, command, d):
        self._practice21()
        if command == 3:
            # A floor impact has no monster ID and skips the regular hit loop.
            if isinstance(d,dict) and self.eye27.pending:
                cid=d.get(1)
                spell,root=self.effects.get(cid,(None,None))
                if spell==1018 and root in self.eye27.pending:
                    hits=d.get(16)
                    if isinstance(hits,(list,tuple)):
                        for h in hits:
                            if isinstance(h,dict) and not h.get(21) and h.get(27) is not None:
                                self.eye27.impact(root,cid,None,h,time.monotonic())
                                break
            self.radius.observe(d)
            return
        if command not in (1, 2, 5, 11) or not isinstance(d, dict) or not self.active():
            return
        cid, now = d.get(1), time.monotonic()
        if cid is None:
            return
        if self.eye27.cast31 and command in (5,11) and cid==self.eye27.cast31['root']:
            self.eye27.phase31(cid,5 if command==11 else d.get(57),now)
            return
        if (command == 11 or (command == 5 and d.get(57) in (4,5))) and cid in self.started:
            if cid not in self.released:
                if cid == self._aim20:self._abort20(now)
                else:self._aborted20.add(cid)
                return
            if self.started[cid][0] == 2203:
                # A confirmed stop ends this hold. Child hit reports for a
                # projectile that has already paid its debit remain valid.
                self._swing20.pop(cid,None)
                return
        if command == 11:
            spell, root = self.effects.get(cid, (None, None))
            if spell == 982 and self._phoenix.get(root, {}).get('cid') == cid:
                self.finish_phoenix(root, 'client')
        elif command == 1 and d.get(10) in BUTTONS + ATTACKS + (SUPER,):
            if cid in self.started:return
            skill = d[10]
            if self.eye27.active(now) and skill in (2204,2208,1845):
                self.eye27.press(skill,cid,now)
                return
            if skill in BRANCHES:
                if self._aim20 is not None or skill not in COLUMNS[self.mode] or now >= self.deadline or self.super_on() or self.energy < COST:
                    return
                self._aim20 = cid
                self.gate27()
                self._publish28(now)
                self._motion20 = True
                self._origin20 = cast16_notify(skill,ENTER) or 0.
            self.started[cid] = (skill, now)
        elif command == 5 and d.get(57) == 3:
            if cid in self.started:
                self.release(cid, now)
            elif 210 in d:
                # One held trigger has a stable command ID but a fresh
                # Weapon_shot sequence in field 210 for every round.
                number = d[210]
                if type(number) is not int:
                    return
                if cid in self._retired21 and number != self._shot_number22.get(cid):
                    self._retired21.discard(cid)
                import combat
                ammo = self.s.ammo.get(self.s.slot)
                shot = (cid, number)
                if ammo and shot not in self._rounds24:
                    gun = combat.table('WeaponData').get(ammo[1], {})
                    self._rounds24[shot] = (gun.get('gunType') == 5, now)
                self._shot_number22[cid] = number
                self.shots[cid] = now
        elif command == 2:
            parent, spell = d.get(3), d.get(11)
            if spell is None and 14 in d and parent in self.shots:
                # Bind once: a repeat effect after the next release must
                # never reassign this bullet to a different round.
                if cid in self.bullets or cid in self.effects:
                    return
                self.bullets[cid] = now
                self._parents20[cid] = (parent, self._shot_number22.get(parent))
                if parent in self._retired21:
                    self._retired21.add(cid)
                return
            if cid in self.effects:
                return
            root = self.effects[parent][1] if parent in self.effects else parent
            if root not in self.started:
                if spell==982 and self._denied29.get(root,0.)>now:
                    energy29.retire(self,cid,now)
                # Never let a duplicate or rejected 1018 turn into gun damage.
                if spell in (985,1018):
                    self._recent_flare23[cid]=now+2.
                return
            skill = self.started[root][0]
            self.effects[cid] = (spell, root)
            if skill==1845 and spell in (985,1018):
                self._recent_flare23={k:v for k,v in self._recent_flare23.items() if v>now}
                self._recent_flare23[cid]=now+2.
            if root in self.eye27.moves:
                if skill==1845 and spell==1018:self.eye27.rocket(root,cid,d,now)
                return
            if skill == 2203 and spell in (1177,1180) and self.sword_sources.get(parent) in self._dawn22:
                self.sword_sources[cid] = self.sword_sources[parent]
                return
            if root in self._aborted20 or (skill in ATTACKS and not self.super_on()):
                if spell==982 and skill==FIRE:energy29.retire(self,cid,now)
                return
            if spell in REAL20.get(skill,()):
                self.release(root, now, projectile=True)
            if root not in self.released:
                if spell==982 and skill==FIRE:energy29.retire(self,cid,now)
                return
            if skill == 1851 and spell == 512 and root == self._ward_root and self._ward_left:
                self._ward_shots21[cid] = self._ward_left
            if skill==FIRE and spell==982 and root in self._retired_bird23:
                scene,expiry=self._retired_bird23.pop(root)
                if self.scene22()==scene and now<=expiry:
                    self.field_event(10,{1:cid})
                return
            if skill == FIRE and spell == 982 and root in self._phoenix:
                bird = self._phoenix[root]
                if bird['cid'] is None:
                    bird['cid'] = cid
                    bird['appeared25'] = now
                    self.contracts.summoned(bird, Source(self.s.avatar_id, 'h113', root, cid, FIRE), now)
            if skill == 1845 and spell == 1018:
                self.launch_flare23(root, cid, now)
            if parent in self.sword_sources:
                self.sword_sources[cid] = self.sword_sources[parent]
            elif skill == 2203 and spell in (1178,1181):
                self._sword21(root,cid,spell,now)

    def hit(self, cid, target, hit):
        # A confirmed gun hit can also be repeated by the client. Consume
        # that duplicate before the generic weapon damage path sees it.
        if cid in self._retired21 or (cid, target) in self.fired:
            return True
        if cid not in self.effects:
            return False
        spell, root = self.effects[cid]
        skill = self.started[root][0]
        if root in self.eye27.moves:
            if skill==1845 and spell==1018 and self.active():
                self.eye27.impact(root,cid,target,hit,time.monotonic())
            return True
        if skill == 2203 and spell in (1177,1178,1180,1181) and self.active():
            strike = self.sword_sources.get(cid)
            if strike in self._dawn22:
                self.effect_hit(skill, strike, target, hit, time.monotonic())
                return True
        if root in self._aborted20 or not self.active() or (skill in ATTACKS and not self.super_on()):
            return True
        # FindTarget and preview reports must never damage an enemy.
        valid = {1842: (982,), 1845: (1018,), 1849: (1041,511), 1851: (512,),
                 2203: (1177,1178,1180,1181)}
        if skill in valid and spell in valid[skill] and root in self.released:
            if skill == FIRE and self._phoenix.get(root, {}).get('cid') != cid:
                return True
            if skill == 1845 and self._flares23.get(root,(None,None))[0] != cid:
                return True
            # Ward uses the same root across three separately timed shots.
            # A duplicate or late 512 packet cannot consume the next lock.
            if skill == 1851 and self._ward_shots21.get(cid) != self._ward_left:
                return True
            source = self.sword_sources.get(cid, root)
            if source is not None:
                self.effect_hit(skill, source, target, hit, time.monotonic())
        return True

    def gun_hit(self, cid, target):
        if not self.active() or self.super_on() or cid not in self.bullets or (cid,target) in self.fired:
            return False
        self.fired[cid,target] = time.monotonic()
        return True

    def tick(self, now):
        if not self.active():
            if self.echo40 and self.echo40.started is not None:self.echo40.cancel()
            if self.arm_at is not None or self.started or self.shots or self.mode or self.stacks or self._ui22 or self._support_until:
                self.reset()
            return
        self._practice21()
        # Eye.tick closes the form before this tick's due pulses are paid.
        # Snapshot its window so an exact tenth pulse or a late frame still
        # receives the earned rate, without carrying it into subsequent shots.
        eye40 = None
        if t38.ECHO and self.eye27.until and self.eye27.scene == self.scene22():
            from eye27 import SECONDS
            eye40 = self.eye27.until - SECONDS, self.eye27.until
        self.eye27.tick(now)
        if self.echo40:
            echo_input40.poll(self,now)
            self.echo40.advance(now)
        eye_input29.poll(self,now)
        self.gate27(now)
        self._publish28(now)
        if self._ready29 != self.ready():
            self._ready29=self.ready()
            if self._ready29:self.projection29(force=True)
        if self.arm_at is None:
            self.arm_at = now + 1.4
            self.regen_at = now + 1.
            self.sync_slot(90, self.energy)
            self.sync_stacks()
        if not self.passive_cid and self.ready() and now >= self.arm_at:
            self.context(11300000 + 2 * next(self.s.combat.numbers))
            self.sync_slot(90, self.energy)
            self.tip('强化焚后 8 秒内按 F    QQ 黎明神剑    QV 荷鲁斯之眼')
            self.arm_at = now + 4.
        if self.passive_cid and self.ready():
            flags=(bool(self.rank20()),*(self.unlocked20(k) for k in (51,52,53)))
            if flags!=getattr(self,'_flags20',None):
                self._sync_context20()
        if now >= self.regen_at:
            elapsed = 1 + int(now-self.regen_at)
            # A pulse pays for the second just elapsed. Count the last
            # complete second of a defense, even if this tick was delayed.
            # Once ordinary regen alone fills the pool no catch-up scan is needed.
            gain = REGEN * elapsed
            if self.energy + gain < INITIAL and self.talent20(3):
                self.hold22(now)
                cycles = sum(self.cycle38(math.nextafter(self.regen_at+i,-math.inf), eye40)
                             for i in range(elapsed))
                gain += (CYCLE_REGEN38 - REGEN) * cycles
            self.regen_at += elapsed
            self.change(gain, 'regen', now)
        if self._aim20 is not None and not self._holding20(now):
            self._abort20(now)
        if self.mode and now >= self.deadline and self._aim20 is None:
            self.switch(0)
            self.tip('起手已结束    Q 焚    V 禁')
        if self._in_form20:self.dawn23.power(now)
        self.tick_effects(now)
        self.refresh_status22(now)
        for source, shot in tuple(self._dawn22.items()):
            if now >= shot['until']:
                self._dawn22.pop(source,None)
        if now < self.sweep_at:
            return
        self.sweep_at = now + 3.
        self._denied29={k:end for k,end in self._denied29.items() if end>now}
        self._recent_flare23={k:end for k,end in self._recent_flare23.items() if end>now}
        self._retired_bird23={k:v for k,v in self._retired_bird23.items() if v[1]>=now}
        for cache in (self.shots, self.bullets, self.fired):
            for key, stamp in list(cache.items()):
                if now - stamp > 12.:
                    del cache[key]
        self.started = {key:v for key,v in self.started.items() if now - v[1] <= 45. or key in self._phoenix}
        self.released.intersection_update(self.started)
        if self._retired21:
            self._retired21.intersection_update(self.shots.keys() | self.bullets.keys())
        self._aborted20.intersection_update(self.started)
        self._swing20 = {k:v for k,v in self._swing20.items() if k in self.started}
        self.effects = {key:v for key,v in self.effects.items() if v[1] in self.started}
        self.sword_sources = {key:v for key,v in self.sword_sources.items() if key in self.effects}

    def damage(self, target, hit, base, skill, weak=False, *, summon=None, primary40=True):
        s = self.s
        before = s.monsters.get(target, 0)
        if before <= 0 or target not in s.places:
            return False
        enemy = s.enemies.find(target)
        if not enemy or enemy.immune or s.guarded(target):
            return False
        hit = hit or {}
        pos = hit.get(27)
        if not (isinstance(pos, (tuple,list)) and len(pos)==3 and
                all(isinstance(x,(int,float)) and math.isfinite(x) for x in pos)):
            x,y,z = s.places[target]
            pos = [x,y+1.,z]
        if skill == MASTERY:
            # A confirmed gun hit already contains equipment, precision and
            # generic effects. Only the summon contract applies at arrival.
            if summon is None:return False
            amount = base
        else:
            # Resonance is a burst at the phoenix's current per-tick value.
            # It shares QQ's scaling; keep a separate training source ID.
            if skill == RESONANCE33 and summon is None:
                return False
            origin = FIRE if skill == RESONANCE33 else (1845 if skill == 40004 else skill)
            place = 'superAbility' if origin in ATTACKS else s.abilities.place(origin)
            now = time.monotonic()
            multiplier = self.solar20(now) * (1.+t38.SKILL_LAW if self.law20(now) else 1.)
            amount = base * s.combat.skilled(place) * multiplier
        receipt = s.damage(target, {**hit, 27:list(pos)}, amount, weak=weak, how=skill, summon=summon)
        after = s.monsters.get(target,0)
        if self.echo40 and skill in (2203,RESONANCE33):
            paid=receipt if isinstance(receipt,(int,float)) else before-after
            if paid>0.:
                if primary40:self.echo40.direct(target)
                self.echo40.credit(now,40061 if skill==2203 else 40062,paid,target,enemy,primary40)
        if isinstance(receipt,(float,int)) and receipt>0:
            s.log(f'h113 damage skill={skill} credited={receipt:.2f} hp={after:.2f}')
            return True
        if before > after:
            s.log(f'h113 damage skill={skill} lost={before-after:.2f} hp={after:.2f}')
            return True
        return False

    def neighbors(self, target, radius):
        s = self.s
        origin = s.places.get(target)
        if origin is None:
            return []
        candidates = []
        for eid, pos in list(s.places.items()):
            if eid == target or s.monsters.get(eid,0) <= 0:
                continue
            d = math.dist(pos, origin)
            if d <= radius:
                enemy = s.enemies.find(eid)
                if enemy and not enemy.immune and not s.guarded(eid):
                    candidates.append((d,eid))
        return [eid for _,eid in sorted(candidates)]

    def fx(self, name, pos, life, scale=1., key=None):
        if not self.ready() or pos is None:
            return
        if key is None:
            self.fx_number = (self.fx_number + 1) % 32
            key = f'h113_fx_{self.fx_number}'
        x,y,z = pos
        self.s.entity_call('SFX.PlayEffectInWorldByServer', key, name, [float(x),float(y)+.85,float(z)],
                           [0.,0.,0.], float(life), [float(scale)]*3, eid=self.s.avatar_id)
