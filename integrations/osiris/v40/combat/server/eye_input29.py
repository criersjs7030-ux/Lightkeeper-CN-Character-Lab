"""Local PC F for Horus. No sword transform or change to the active gun."""
import math
from pathlib import Path
from route_feed28 import FRAME
from enhanced27 import FLARE

REQUEST=0x39455945
HOLD=3125
SUPER=171
DAWN=100
ROOT=Path(__file__).resolve().parent


def live_file():
    if ROOT.name!='server_hand23' or ROOT.parent.name!='play_avatar16':return None
    from roster18 import require_profile
    path=require_profile(ROOT).with_name('eye29.intent')
    if path.resolve()!=path or path.is_symlink():return None
    st=path.stat()
    if st.st_size!=FRAME.size or st.st_nlink!=1:return None
    return path.read_bytes()


def accept(a, now, data):
    if not data or len(data)!=FRAME.size:return False
    magic,role,skill,flag,stamp,end=FRAME.unpack(data)
    if ((magic,role,skill,flag)!=(REQUEST,113,FLARE,0)
            or not math.isfinite(stamp) or not math.isfinite(end)
            or not 0.<=now-stamp<.45 or not end-8.<=stamp<=now<end
            or stamp<=a.eye27.request29 or not a.active() or not a.ready()
            or a.enhanced27.route28(now)!=FLARE
            or abs((end-now)-a.enhanced27.left28(now))>1.e-5):
        return False
    # Consume each edge once, even if the player is out of power.
    a.eye27.request29=stamp
    ctl=a.s.abilities
    cid=-29000000-a.eye27.serial
    if a.resolve(SUPER,cid)!=SUPER:return False
    a.eye27.local29=True
    try:
        ctl.cast(SUPER,cid)
    finally:
        a.eye27.local29=False
        getattr(ctl,'skills',{}).pop(cid,None)
    return bool(a.eye27.until)


def poll(a,now):
    if a.enhanced27.route28(now)!=FLARE or a.eye27.until or a.super_on():return
    try:data=live_file()
    except (OSError,RuntimeError,ValueError):return
    if data:accept(a,now,data)


def gun_slot(s, fallback=None):
    ammo=getattr(s,'ammo',{})
    for slot in (getattr(s,'slot',None),fallback,'kinetic','energy','power','heavy'):
        if slot and slot!='superability' and slot in ammo and not str(ammo[slot][1]).startswith('relic'):
            return slot


def restore(a,why,*,predicted=False):
    """Clear a pending native sword state before restoring Q/V and the firearm.

    A physical Eye input did not start form 100. Only a late native 171
    input needs cancellation on entry. End always clears the flight state.
    """
    s=a.s
    if not a.ready() or s.characters.role!='h113' or a.super_on():return
    slot=gun_slot(s,a.eye27.gun29)
    if predicted:
        a.unbuff(s.avatar_id,HOLD)
        s.entity_call('SuperAbility.ExitTransformServer',DAWN,eid=s.avatar_id)
        s.set_props(s.avatar_id,{'SuperAbility_preExiting':False,'SuperAbility_transformID':0})
    if slot:
        a.eye27.gun29=slot
        s.slot=slot
        s.set_props(s.avatar_id,{'Weapon_usingSlot':slot})
        if predicted and not s.combat.dead and getattr(s,'draw',None):
            s.draw(slot)
        if len(s.ammo[slot])==4 and getattr(s,'show_ammo',None):s.show_ammo(slot)
    s.log(f'h113 eye29 {why} cancelSword={predicted} slot={slot}')
