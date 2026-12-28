"""Private CN V23 roster adapter for KIexster/Project-Lightkeeper osiris 1d1dabed.
CN already has both choices per gesture. Use V23 native Chinese descriptions.
Only the local test client uses these role and relic rows. Never touch h104.
"""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
ROLE = dict(roleId="h113", charid="a113",  # V16_A113
             name="奥西里斯", sortName="Osiris", reliquary=113,
            isFormal=True,isPublish=True,temporaryRoleFlag=False,
            newRoleIcon="role_head_RedSea_People06",newRoleIconN="role_head_RedSea_People06",roleIcon="role_head_RedSea_People06",roleItem=None,constellationItem=None)
RELIC = dict(reliquaryID=113, name="亡者之书", visible=True, skillPairDict=[],
             weaponID="relic113",modelIDList=["relic113"])
ROLE_FIELDS = ('primarySlotGunType','heavySlotGunType','Slot1Weapon','Slot1Weapon2',
               'Slot2Weapon','Slot2Weapon2','elementType','roleType','faction','rarity')
RELIC_FIELDS = ('activeSkill_1','activeSkill_2','activeSkill_3','activeSkill_4','superAbility',
                'passiveSkill','passive2_1','passive2_2','passive2_3','passive2_4','passive2_5',
                'speciality_1','speciality_2','speciality_3')

# framework18: isolated practice roster
import roster18, identity20, draw113_36, look36
import talents38
_USE_EN = talents38.ECHO and os.getenv("H113_LANG", "cn") == "en"
if _USE_EN:
    import hud_en40
    hud_en40.install_role(ROLE, RELIC)
ROLE.update(identity20.ROLE_FIELDS)
RELIC.update(identity20.RELIC_FIELDS)
ROLE_FIELDS += tuple(f'weaponMasteryUpCost{i}' for i in range(1,6)) + tuple(f'traitUnlockCost{i}' for i in range(1,4))
RELIC_FIELDS += tuple(f'talent_{i}' for i in range(1,7))
_ACTOR = roster18.OSIRIS
_SERVER = Path(__file__).absolute().parent
_DB = roster18.require_profile(_SERVER)

def enabled():
    try:
        return _DB == roster18.require_profile(_SERVER)
    except (RuntimeError, OSError):
        return False

def local_table(name, data):
    if name not in ("BaseModel", "RoleData", "ReliquaryData", "DressData", "GachaPoolData", *identity20.CREATED):
        return data
    if not enabled():
        raise RuntimeError("Inactive V23 roster")
    if name in identity20.CREATED:
        data = identity20.material_table(name,data)
    else:
        data = roster18.overlay(name, data, _ACTOR, ROLE, RELIC)
    return look36.overlay(name,draw113_36.overlay(name,data))

def register(session):
    if not enabled():
        raise RuntimeError("Use the isolated V23 launcher")
    import gate
    role=gate.game_table("RoleData")['h113']
    relic=gate.game_table("ReliquaryData")['113']
    assert role['charid']=='a113' and relic['activeSkill_1']==['1841','1842','1845']
    assert relic['activeSkill_2']==['1848','1849','1851'] and str(relic['superAbility'])=='171'
    models=gate.game_table("BaseModel")
    assert models["a113"]["charID"]=="a113" and models["a103"]["charID"]=="a103"
    if (models["relic113"].get("idleEffectIDDict") != {} or
            models["relic104"].get("idleEffectIDDict") != {"6":["e104_carry_6"]}):
        raise ValueError("Inconsistent relic carry effect owner")
    # Independent logical appearance id; carries compatible animation and equipment data.
    rows=roster18.rows_for(_ACTOR, ROLE, RELIC, ROLE_FIELDS, RELIC_FIELDS, role, relic)
    import relic35
    rows=relic35.apply(rows)
    identity20.ensure(rows)
    import hud_rows22
    hud_rows22.apply(rows)
    session.log(f'h113 relic UI shared super=171 glossary={len(rows[relic35.TABLE])}')
    session.log("V23 h104=a103 h113=a113, compatible rig, separate book idle effect")
    roster18.validate_rows(rows, _ACTOR)
    session.log("Roster18 active h104=a103 h113=a113 db=" + _DB.name)
    rows=draw113_36.apply(rows,gate.game_table)
    rows=look36.appearance(rows,gate.game_table)
    if _USE_EN:
        hud_en40.localize_items(rows)
    identity20.ensure(rows)
    session.log('H113 CN optional draws and Sagira ready, own V35 combat and idle')
    _appearance_rows(session,rows)
    session.log('native16 V35 single relic page, both combat routes preserved')


def orb_look(session, *, login=False):
    if not enabled():
        raise RuntimeError("Expected solo V23 profile")
    import flare23,gate
    flare23.sync(session,gate.game_table('BaseModel'),_appearance_rows,login=login)


def _appearance_rows(session,rows):
    import hotfix
    batch=hotfix.rows(rows)
    if len(batch)!=sum(len(group) for group in rows.values()):
        raise RuntimeError("Incomplete CN roster data")
    hotfix.send(session,batch,session.entity_id)
