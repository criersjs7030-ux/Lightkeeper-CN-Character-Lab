"""A pre-stocked practice save. Only the client chooses what to spend or wear."""
import os,time
from pathlib import Path
import tan_flow
from h113_values import owner_levels

HOME = Path(__file__).resolve().parents[1]
# framework18: isolated practice roster
import roster18
PAIR = roster18.PAIR
def provision(avatar):
    import gate, rewards
    roster18.require_profile(Path(__file__).absolute().parent)
    roster18.validate_state(avatar)
    if avatar.get("tanInventoryV1"):
        return
    avatar["teamLevel"]=20
    avatar.setdefault("items",{}).update({"2000001":6400,"4200001":12})
    for name,record in (("weapons",rewards.new_weapon(30003205,1)),("artifacts",rewards.new_artifact(7301043,1))):
        uid=gate.object_id().hex()
        record.update(uid=uid,isNew=False)
        avatar.setdefault(name,{})[uid]=record
    avatar["tanInventoryV1"]=True
    gate.DB.save()

def state(s):
    roster18.validate_state(s.avatar, s.characters.equips)
    def one(r):
        d=s.avatar["roles"].get(r,{})
        return dict(levels=[s.relics.levels[r][i] for i in (1,21,22)],
             artifacts=sorted(int(k) for k,v in d.get("artifactDict",{}).items() if v),
             weapons=[s.weapons[uid]["weaponID"] for uid in s.characters.equips[r].values()])
    return dict(roles={r:one(r) for r in PAIR},items=[s.avatar["items"].get(str(k),0) for k in (2000001,4200001)])


PROJECT=False
OSIRIS=roster18.OSIRIS.role

def init_display(s,props):
    pass

def view_path(s,path):
    return path

def client_args(s,name,args):
    return args

def replace_display(tmp,dest):
    # A simultaneous portrait read on Windows can briefly deny the rename.
    # Keep publication atomic and bound the wait to a single short retry burst.
    for delay in (0.001,0.002,0.004,0.008,0.016):
        try:
            return tmp.replace(dest)
        except PermissionError:
            time.sleep(delay)
    return tmp.replace(dest)

# stat_tuning: h113. These three numbers always refer to h113, even as reserve.
def publish_levels(s):
    try:
        tmp = HOME / "runtime/portrait.levels.tmp"
        tmp.write_bytes(" ".join(map(str, owner_levels(s))).encode("ascii"))
        replace_display(tmp, HOME / "runtime/portrait.levels")
    except OSError as e:
        print("Roster levels unavailable:", e)

def paired_weapon_request(s,args,refuse):
    """Check the selected native row, including an off-field preview."""
    import gate
    uid,owner=args[:2]
    if not isinstance(uid,str):
        return refuse("武器不存在，未更换")
    item=s.weapons.get(uid)
    if not item or not isinstance(item.get("weaponID"),str):
        return refuse("武器不存在，未更换")
    weapon=item["weaponID"]
    gear=gate.game_table("WeaponData").get(weapon,{})
    role=gate.game_table("RoleData").get(owner,{})
    energy=gear.get("energyType")
    field={1:"primarySlotGunType",2:"heavySlotGunType"}.get(energy)
    if not field or gear.get("gunType") not in (role.get(field) or ()):
        return refuse("该武器与所选角色不匹配")
    slot_name=gate.weapon_slot(weapon)
    own=s.characters.equips.get(owner,{})
    if slot_name not in own or own[slot_name] not in s.weapons:
        return refuse("角色武器栏尚未就绪")
    if uid==own[slot_name]:
        return refuse("已装备该武器")
    if any(uid in slots.values() for slots in s.characters.equips.values()):
        return refuse("请选择背包中闲置的武器，不会替换其他角色的装备")
    return args

def dispatch(s,handler,name,eid,args):
    if name=="Role.ChangeRoleIsNewFlag" and args and isinstance(args[0],str):
        import panel10
        panel10.preview(args[0])
        import body16_display
        body16_display.publish(s.characters.role, args[0])
    if not name.startswith(("Reliquary.","Artifact.","Backpack.PutOn","RolePrime.","Role.SwitchRole","Dress.SetHelmetShowFlag")):
        return handler(eid,*args)
    idx=1 if name=="Backpack.PutOn" else 0
    role=args[idx] if len(args)>idx and isinstance(args[idx],str) else ""
    def refuse(why):
        tan_flow.record(s,"refused",method=name,why=why)
        s.entity_call("ShowTips",why,eid=s.avatar_id)
    if not getattr(s,"tan_ready",False):
        if role in PAIR and name!="Role.SwitchRole":
            return refuse("角色资料正在载入，请稍后重试")
        return handler(eid,*args)
    if name=="Backpack.PutOn":
        if role in PAIR:
            args=paired_weapon_request(s,args,refuse)
            if args is None:return
        elif args and any(args[0] in s.characters.equips[r].values() for r in PAIR):
            return refuse("请先在原持有角色上卸下这件武器")
    if name in ("Artifact.PutOnArtifactFragment","Artifact.PutOnArtifactFragmentQuick"):
        pieces=args[1] if name.endswith("Quick") and len(args)>1 else ({args[1]:args[2]} if len(args)>2 else None)
        if not isinstance(pieces,dict) or any(owner!=role and (owner in PAIR or role in PAIR)
                for uid in pieces.values() for owner,_ in s.artifacts.wearers(uid)):
            return refuse("请先卸下其他角色持有的神器")
    if role==OSIRIS:
        if name=="Dress.SetHelmetShowFlag":
            return refuse("奥西里斯暂不支持更换头盔")
        if name=="Reliquary.TrySkillLevelUp":
            args=skill_request(s,args)
            if args is None:return
        elif name in _NODE_LIMITS or name == _ASCEND:
            # Use the actual menu's owner and its ordinary Relics method.
            # Do not switch characters, write the levels here, or pay twice.
            args=node_request(s,name,args,refuse)
            if args is None:return
        elif name.startswith(("Reliquary.","RolePrime.")) and any(k in name for k in ("Unlock","Upgrade","Reset","Awake")):
            return refuse("该养成操作尚未开放，未消耗材料")
    before=state(s)
    result=handler(eid,*args)
    if name=="Reliquary.TrySkillLevelUp" and role==OSIRIS:
        publish_levels(s)
    tan_flow.record(s,"request",selected=role,native=role,method=name,before=before,after=state(s))
    return result

# The menu sends zero-based steps. RolePrime sends a use-common-materials
# choice, not a step number. Enforce ownership before looking up a price.
_NODE_LIMITS={
    "Reliquary.UnlockPassiveSkill2":(41,5),
    "Reliquary.UnlockSpecialNode":(51,3),
    "Reliquary.UnlockTalentNode":(61,6),
}
_ASCEND="RolePrime.UpgradePrime"

def node_request(s,name,args,refuse):
    import relics,identity20
    from combat import table
    ready=getattr(s,"settled",False) and getattr(s,"tan_ready",False)
    owner=s.avatar.get("roles",{}).get(OSIRIS)
    live=s.relics.levels.get(OSIRIS)
    if (not ready or not owner or owner.get("roleId",OSIRIS)!=OSIRIS or not live
            or not args or args[0]!=OSIRIS or live is s.relics.levels.get("h104")):
        return refuse("请等待奥西里斯角色资料载入，未消耗材料")
    if name==_ASCEND:
        common=args[1] if len(args)>1 else False
        if type(common) not in (int,bool) or common not in (0,1):
            return refuse("请确认是否使用通用凝脂，未消耗材料")
        level=owner.get("primeLevel",0)
        if type(level) is not int or not 0<=level<5:
            return refuse("升华已满级或等级无效，未消耗材料")
        fragment=identity20.FRAGMENT
        kinds=table("RoleFragmentData")
        own=[k for k,v in kinds.items() if v.get("roleId")==OSIRIS]
        if own!=[str(fragment)] or not relics.mythic(OSIRIS):
            return refuse("未找到奥西里斯的专属凝脂，未消耗材料")
        cost=table("RolePrimeLevelData").get(str(level+1),{}).get("fragment")
        if type(cost) is not int or cost<=0:
            return refuse("升华费用缺失，未消耗材料")
        items=s.avatar.get("items",{})
        count=int(items.get(str(fragment),0))
        if common:
            count+=sum(int(items.get(k,0)) for k,v in kinds.items() if "roleId" not in v)
        if count<cost:
            return refuse("升华凝脂不足，未消耗材料")
        return (OSIRIS,bool(common),*args[2:])
    start,n=_NODE_LIMITS[name]
    step=args[1] if len(args)>1 else None
    if type(step) is not int or step not in range(n):
        return refuse("请选择有效节点，未消耗材料")
    place=start+step
    if live.get(place)!=0:
        return refuse("节点已激活或资料未就绪，未消耗材料")
    if start in (41,61) and any(live.get(i)!=1 for i in range(start,place)):
        return refuse("请先点亮前一节点，未消耗材料")
    ids=relics.abilities(OSIRIS,place)
    if not ids or any(relics.place_of(OSIRIS,x)!=place for x in ids):
        return refuse("遗物节点与角色不符，未消耗材料")
    if start==61:
        price=relics.talent_price(OSIRIS,step)
        if (relics.crystal(OSIRIS)!=identity20.CRYSTAL or type(price) is not int or price<=0
                or s.relics.crystals(OSIRIS)<price):
            return refuse("奥西里斯光晶不足或不匹配，未消耗材料")
    # Standard master() and trait() check the score/team gates and spend
    # the same fire-element prices as the preview. No synthetic unlock.
    return args

_TITLES = {21:"Q 焚",22:"V 禁",1:"超能 凤凰冲击"}

def skill_hint(s, text):
    s.entity_call("ShowTips",text,eid=s.avatar_id)

def skill_request(s, args):
    import relics
    from combat import table
    def stop(text):
        tan_flow.record(s,"refused",method="Reliquary.TrySkillLevelUp",why=text)
        skill_hint(s,text)
    if (len(args)<2 or args[0]!=OSIRIS
            or not getattr(s,"settled",False)):
        return stop("请重新选择奥西里斯，未消耗材料")
    display=str(args[1])
    place=relics.place_of(OSIRIS,display)
    if place not in _TITLES:return stop("此位置未开放，未扣材料")
    real=relics.abilities(OSIRIS,place)
    if not real or relics.place_of(OSIRIS,real[0])!=place:
        return stop("奥西里斯技能槽不匹配，未扣材料")
    old=s.relics.levels[OSIRIS][place]
    # Native buttons send a specific positive target. An implicit 'one more'
    # could be charged twice if a request is delivered twice.
    target=args[2] if len(args)>2 else None
    if type(target) is not int or target<=0:return stop("目标等级无效，未扣材料")
    team=s.relics.team_level
    cap=min(table("RoleTeamLevelData").get(str(team),{}).get("skillLevel",1),
            relics.MOST if team>=relics.FOR_LAST else relics.LAST_LEVELS-1)
    if not 1<=old<target<=cap:return stop("请检查奥西里斯等级和战队上限，未扣材料")
    from collections import Counter
    cost=Counter()
    for level in range(old,target):
        step=dict(relics.growth(OSIRIS,level,level+1))
        if not step or any(int(v)<=0 for v in step.values()):
            return stop("升级费用缺失或不一致，未扣材料")
        cost.update(step)
    if dict(cost)!=dict(relics.growth(OSIRIS,old,target)):
        return stop("总费用不一致，未扣材料")
    if any(int(s.avatar.get("items",{}).get(str(k),0))<n for k,n in cost.items()):
        return stop("奥西里斯材料不足，未自动合成")
    return (OSIRIS,display,target,*args[3:])
