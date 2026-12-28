"""Plain local table rows. h113 uses its own costs, materials and progress.
Only for the separate V22 practice save. No replacement of a released item."""
from copy import deepcopy

CRYSTAL, FRAGMENT = 4310113, 4320113
RELIC_KEY = 62113
FACE = 'role_head_RedSea_People06'
# The supplied CN data did not assign item IDs to this role. Use real generic
# solar/fragment pictures rather than another character's face.
CREATED = {
    'ItemData': [
        (4310006, CRYSTAL, dict(itemID=CRYSTAL,itemType=431,clsParam=dict(roleID='h113'),
            name='奥西里斯光晶', desc='激活奥西里斯的天赋。',
            icon='icon_Golden_CrystalFlame',bitSetIndex=6431,accessData2=[],maxStack=7)),
        (4320006, FRAGMENT, dict(itemID=FRAGMENT,itemType=432,
            name='奥西里斯凝脂',desc='用于奥西里斯的升华。',
            icon='item_fragment_weizhi',bitSetIndex=6432,accessData2=[],maxStack=999))],
    'RoleFragmentData': [(4320006, FRAGMENT, dict(fragmentId=FRAGMENT,roleId='h113',type=1))],
}
def material_rows():
    return deepcopy(CREATED)
def material_table(kind, data):
    if kind not in CREATED:return data
    result=data.copy()
    bits={v.get('bitSetIndex') for v in data.values()}
    for source,key,values in CREATED[kind]:
        if str(key) in data or key in data or (kind=='ItemData' and values['bitSetIndex'] in bits):
            raise ValueError('Reserved local material is no longer free')
        base=data[str(source)]
        if kind=='ItemData' and base['itemType'] != values['itemType']:raise ValueError('Material type changed')
        if kind=='RoleFragmentData' and (base.get('roleId')!='h104' or any(r.get('roleId')=='h113' for r in data.values())):
            raise ValueError('Review existing role fragment')
        result[str(key)]=deepcopy({**base, **values})
    return result
ROLE_TEXT='强化【焚·凤】后可施放【黎明神剑】，腾空斩击。强化【焚·影】后可施放【荷鲁斯之眼】，升空射击。'
RELIC_TEXT='强化火凤每秒叠加【炽羽】，火凤击杀或枪械精准命中可延长持续时间，最长10秒。强化日珥球制造的【显著弱点】可击破6次，【荷鲁斯之眼】期间可循环击破。【黎明神剑】结束后，留场的强化火凤退场才可再次强化【焚】。'
ROLE_FIELDS=dict(roleDesc=ROLE_TEXT,roleNameList=['Osiris','osiris','奥西里斯','奥斯里斯','欧西里斯'],
                 roleItem=None,constellationItem=CRYSTAL,constellationIcon='icon_Golden_CrystalFlame_s',
                 avatarFrameNum=None,avatarFrameNumEx=None,roleCardPortrait=FACE)
# An h113 record uses different values in the source tables and in the UI,
# where the new row starts from a complete h104. Supply the same identity to
# both places. These three values are present on the original CN h113.
ROLE_FIELDS.update(Race='human',ghostID=6110113,relic_attach_modify_in_action=False)
import portrait36
ROLE_FIELDS.update(portrait36.fields())
# The development row has an arc breakthrough list despite solar element=2,
# the five fire proficiency prices and the solar relic. Keep the published
# element-wide cost keys in sync on both sides. This is a display reference,
# not another set of debits in the server's normal trait purchase path.
ROLE_FIELDS['breakThroughTier']=[
    dict(consume=f'brt_solar_lv{i}',unlockSpeciality=unlock)
    for i,unlock in enumerate((1,0,2,0,3,0),1)]
# Existing 104 rig, neutral idle only. h113 has no recorded innate entrance.
# The actual visible body uses the independent 68-joint studio pose.
RIG_IDLE='ui_unarm_104_select_idle'
PAGES=('role_relics_enter_anim','role_relics_idle_anim','role_tree_enter_anim','role_tree_idle_anim',
       'role_idle_anim','role_enter_anim','avatar_idle_anim','role_idle_1_anim','role_idle_2_anim',
       'role_idle_3_anim','role_touch_idle_1_anim','role_touch_idle_2_anim','role_ghost_idle_1_anim',
       'role_ghost_idle_2_anim','role_end_show_anim','role_social_to_enter',
       'match_idle_anim','match_idle_to_prepare_anim','match_prepare_anim',
       'match_prepare_to_idle_anim','settlementShowAnim','settlementAnim')
ROLE_FIELDS.update(dict.fromkeys(PAGES,RIG_IDLE))
# Original development h113 names a different (108) actor's montage set.
# The UI prototype would instead supply the h104 sword entrance. Clear that
# reference for this role on both sides. Leave MVP and finisher compatibility
# alone; independent h113 versions of those assets are not available.
MONTAGES = dict(fightMontage=None, MVPMontage='iec_mvp_tan2', finishCfgID=10401)
ROLE_FIELDS.update(MONTAGES)
# No Tan-2 or h308 portrait leak. Optional outfit and quest backgrounds may be
# absent in this build (as on h301). The tall archive panel has no h113 art.
ROLE_FIELDS.update(roleBodyImg=None,roleTaskBagBg=None,relicsUIAudio=None,
                   rolePortrait=FACE,driftbottleIcon=FACE,energySquadIconNew=FACE,
                   role_gacha_share_to_chat='course_role_solar',gachaImage=FACE,
                   img_card='bg_hp_archive_empty')
RELIC_FIELDS=dict(shareGraph='113',relicParam={},powerEffect=None,haloTargetID=None,
                  **{'halo_'+str(i):None for i in range(7)},
                  passivePrimeSkill=[str(RELIC_KEY)],pieces={},powerTeamDes=RELIC_TEXT,
                  relicTags=[],getDesc='亡者之书',getHint='独立测试角色',canTest=False,
                  modelRotate=[0.,0.,0.],fromP=[0.,0.,2.],toP=[0.,0.,0.],uiIcon='icon_solar_l')
# All 25 CN relic templates share these panel coefficients. Development
# h113 omits them. UI cloning from 104 had them, but the local table did
# not. These values do not change the hit or perk calculations.
PANEL = dict(ability=100, abilityCoef=1.5, efficient=100, efficientCoef=1.6,
             strength=100, strengthCoef=1.4)
# The local entry combines development and fan-authored material. Do not
# carry the prototype's internal author string onto it. Originals are left
# untouched and remain available in both of the original source rows.
RELIC_FIELDS.update(PANEL, canTreat=True, Developer=None)
def ensure(rows):
    role=rows['RoleData'][0][2]
    book=rows['ReliquaryData'][0][2]
    if role.get('roleId')!='h113' or role.get('reliquary')!=113 or book.get('reliquaryID')!=113:
        raise ValueError('Invalid h113 UI owner')
    if role.get('constellationItem')!=CRYSTAL or book.get('passivePrimeSkill')!=[str(RELIC_KEY)]:
        raise ValueError('Shared item or prime caption')
    if (role.get('elementType')!=2 or role.get('breakThroughTier')!=ROLE_FIELDS['breakThroughTier']):
        raise ValueError('Inconsistent solar progression')
    if (not all(k in role and role[k]==v for k,v in MONTAGES.items()) or
            not all(book.get(k)==v for k,v in PANEL.items()) or book.get('canTreat') is not True):
        raise ValueError('Inconsistent montage or relic panel defaults')
    if not all(role.get(k)==RIG_IDLE for k in PAGES):
        raise ValueError('Unexpected role animation in an h113 preview')
    for k in ('rolePortrait','img_card','roleBodyImg','roleTaskBagBg','energySquadIconNew',
              'driftbottleIcon','role_gacha_share_to_chat','gachaImage','roleCardPortrait',
              'roleIcon','newRoleIcon','newRoleIconN'):
        if any(owner in str(role.get(k,'')) for owner in ('h104','h308')):
            raise ValueError('Wrong illustration on h113')
    if book.get('relicParam') or book.get('powerEffect') or any(book.get(f'halo_{i}') for i in range(7)):
        raise ValueError('Prototype extras may not follow the new actor')
    if any(role.get(k) != FACE for k in ('roleCardPortrait','rolePortrait','roleIcon',
                                         'newRoleIcon','newRoleIconN','driftbottleIcon',
                                         'energySquadIconNew','gachaImage')):
        raise ValueError('Inconsistent h113 portrait')
    if any(str(dst) in ('104','h104','a103','2524','4310006','4320006') for entries in rows.values() for _,dst,_ in entries):
        raise ValueError('Attempt to write another role')
    for group in rows.values():
        if len({str(dst) for _,dst,_ in group})!=len(group):
            raise ValueError('Two local overrides share an ID')

import os
import talents38
if talents38.ECHO and os.getenv("H113_LANG", "cn") == "en":
    import hud_en40
    hud_en40.install_identity(globals())
