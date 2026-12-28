"""Reflect h113's own transient effects into native BuffLite slots.
Only the state machine decides when effects apply. No combat timers live here.
"""
from hud_rows22 import LABELS

# The older "extra" data-only path is intentionally not selectable in this
# profile. Only the original h113 classes and the general immunity are used.
EXTRA = False
def active_rows(a, now):
    items={}
    eye_hold=a.hold27.active(now)
    held = (a._hold22 is not None and now < a._hold_stop22) or eye_hold
    def add(name, end=None, count=1, span=None, freeze=held):
        if count<=0 or (end is not None and end<=now):return
        spec=LABELS[name]
        duration=span if span is not None else spec.seconds
        items[spec.bid]=(min(count,spec.count),spec.count,end,duration,freeze and end is not None)
    # Use the real Eye deadline. It cannot freeze itself. The target mark
    # is held by Eye only, not Dawn, and its spent charges never grow back.
    if a.eye27.active(now):
        add('eye',a.eye27.until,freeze=False)
    mark=a.hold27.visible_mark(now)
    if mark:
        _,end,count,span=mark
        add('weak',end,count,span,freeze=eye_hold)
    # Three offensive slots (including the two mutually exclusive states).
    if a.stacks and a.rank20():add('reckoning',count=a.stacks)
    echo=getattr(a,'echo40',None)
    if echo and echo.until>now:add('law',echo.until,span=4.,freeze=False)
    elif echo and echo.history and echo.recording(now):add('law_stack')
    elif a.law20(now):add('law',a._law_to20)
    elif a._law_count20 and a.talent20(6):add('law_stack',a._law_at20,a._law_count20)
    if a.wisdom and a.unlocked20(53):add('wisdom',a._wisdom_until,a.wisdom)
    # Support and its temporary shield share the VQ timer. Normal shield
    # restoration and surplus absorption still use the actual shield bar.
    if a._support_until>now and a._support_scene22==a.scene22():
        end=a._support_until
        add('support',end,span=min(16.,max(8.,16.+end-a._support_cap)))
    if a.guard_active23(now):
        # 1037 is a separate existing control-immunity record. The attack
        # counter can reach zero earlier. Neither implies a fourth intercept.
        add('intercept',a._ward_until,a._ward_left)
    elif a._words_until>now and a.unlocked20(52):
        add('words',a._words_until)
    return items

class CombatStatus:
    def refresh_status22(self, now):
        if not self.ready() or not self.active():return
        s=self.s
        owner=s.avatar_id
        prev=self._ui22
        rows=active_rows(self,now)
        # 1037 is the existing general immunity buff, with its own native
        # label. Retain its exact ID and timer separate from extended defense.
        if (owner,1037) in self._native and now<self._ward_until and self._ward_source21 and self._ward_source21.scene==self.scene22():
            rows[1037]=(1,1,self._ward_until,8.,
                        (self._hold22 is not None and now<self._hold_stop22) or self.hold27.active(now))
        # Keep the two clocks and real immunity. Under pressure the ward
        # already has the immunity timer, so clip its extra intercept count
        # first. Only suppress the wisdom display if all seven still compete.
        # Do not remove the law/cleansing, support or charge records: those
        # classes also have client-side effects when their instance starts.
        for name in ('intercept','wisdom'):
            if len(rows)>6:rows.pop(LABELS[name].bid,None)
        for key in tuple(prev):
            if key[0]!=owner or key[1] not in rows:
                if key[1]!=1037:self.unbuff(*key)
                prev.pop(key,None)
        for bid,(count,limit,end,total,held) in rows.items():
            key=(owner,bid)
            cid=self._native.get(key)
            old=prev.get(key)
            # Keep one persistent native instance per effect. Do not send a
            # remove/add pair on each bullet, stack change, or frame of F.
            left=-1. if end is None else max(.001,end-now)
            if held:left=max(.55,left)
            total=max(total,left)
            if cid is None:
                self.buff(owner,bid,left,stacks=count,limit=limit)
                cid=self._native.get(key)
                if cid is None:continue
                if total>left+1.e-5:self.retime(cid,total,left)
            elif old is None or old[0]!=cid:
                if end is not None:self.retime(cid,total,left)
            else:
                _,was,deadline,full,frozen,updated=old
                dirty=False
                if count!=was:
                    s.set_attr(owner,['BuffLite_syncBuffData',cid,'stackNum'],count)
                    dirty=True
                if end is not None:
                    # During a freeze the authoritative deadline moves by dt.
                    # Update at most every .30 s unless an actual extension or
                    # state transition occurs. Prevent sub-tick expiry in F.
                    changed=abs(total-full)>1.e-5 or held!=frozen
                    if held:
                        changed |= now-updated>=.299 or abs((end-now)-(deadline-updated))>.02
                    else:
                        changed |= deadline is None or abs(end-deadline)>1.e-5
                    if changed:self.retime(cid,total,left,resize=abs(total-full)>1.e-5)
                    elif dirty:
                        prev[key]=(cid,count,deadline,full,frozen,updated)
                        continue
                    else:continue
                elif not dirty:continue
            prev[key]=(cid,count,end,total,held,now)
        # One short line per change of membership, never spam each tick
        # during a freeze. This describes transport, not rendered pixels.
        state=tuple(sorted(b for b in rows if (owner,b) in self._native))
        if state!=self._bar_ids22:
            self._bar_ids22=state
            s.log(f'h113 HUD rows_sent={len(state)} ids={state}')
