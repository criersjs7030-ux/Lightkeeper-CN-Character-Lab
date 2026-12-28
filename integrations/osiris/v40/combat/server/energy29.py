"""Projection gates for the local h113 action bar. No client or saves.

Slot 90 owns projection. Each of the six normal cards has its own native
cooldown pool, so only its enable/forbid bits mirror the 40 point threshold.
"""
CARDS = ((51,1841),(50,1848),(52,1842),(53,1845),(54,1849),(55,1851))


def sync(actor, now, cost, data=None, force=False):
    """Apply to a new loadout silently, or publish existing row changes once."""
    s=actor.s
    if s.characters.role!='h113':
        return
    ctl=s.abilities
    publish=data is None and actor.ready()
    if data is None:
        data=ctl.known
    rows=data.get('SkillLite_skillData',{})
    slots=data.get('Slot_slotData',{})
    enough=actor.energy>=cost
    eye=actor.eye27
    special=eye.active(now)
    dirty=[]
    for kind,skill in CARDS:
        row,slot=rows.get(skill),slots.get(kind)
        if not row or not slot or slot.get('skillID')!=skill:
            continue
        # Eye reuses the QV row for a single free projectile. While active,
        # it owns that row irrespective of projection, including on gun swaps.
        enabled=not eye.used if special and skill==1845 else enough
        if force or row.get('enable')!=enabled:
            row['enable']=enabled
            if publish:ctl.set('SkillLite_skillData',skill,'enable',value=enabled)
            dirty.append(kind)
        if force or slot.get('forbid')!= (not enabled):
            slot['forbid']=not enabled
            if publish:ctl.set('Slot_slotData',kind,'forbid',value=not enabled)
            if kind not in dirty:dirty.append(kind)
    if publish and dirty:
        s.entity_call('Slot.UpdateSlot',dirty,True,eid=s.avatar_id)


def close_pending(actor,now,buttons):
    """Only unfinished presses lose their right to release. Never cancel a paid flight."""
    if actor._aim20 is not None:
        actor._abort20(now)
    for root,(skill,_) in actor.started.items():
        if skill in buttons and root not in actor.released and root not in actor.eye27.moves:
            actor._aborted20.add(root)
    if actor.mode:
        actor.switch(0)


def reject(actor,cid,now,cost,buttons):
    """Retain a rejected press briefly, even if energy returns before its key-up."""
    close_pending(actor,now,buttons)
    actor._denied29[cid]=now+45.
    if now>=actor._tip29:
        actor.tip(f'烈日投影不足 {actor.energy:g}/{cost:g}，射击命中或等待回复')
        actor._tip29=now+1.


def retire(actor,cid,now):
    """Use the same native end event as a retired QQ, not a fake damage event."""
    actor._recent_flare23[cid]=now+12.
    actor.field_event(10,{1:cid})
