"""Plan a one-time loadout for the V40 full practice profile.

No launcher, network, server imports, persistence or live profile operations.
Call configure(profile) then plan(root, source=full_path). The caller owns any backup and commit.
"""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import math

P = Path(__file__).resolve().parent
LIVE = P/'runtime'/'training_hand23.json'
SEED = P/'restore'/'seed_hand23.json'
T = P/'runtime'/'tables'
ROLE='h113'
# A solar rapid-fire scout and a solar burst linear fusion rifle. The third
# slot is a runtime relic, so it must never be persisted as another gun.
GUNS = {
    'kinetic': ('aw03a04', ('648', '312'), 5002012),
    'energy':  ('aw05a02', ('648', '390'), 5002011),
}
def require(ok, why):
    if not ok:
        raise ValueError('V23 full h113 weapons: '+why)

@lru_cache(None)
def table(name):
    return json.loads((T/(name+'.json')).read_bytes())

def uid(slot, index=0):
    return sha256(f'V23.full.h113.pair1/{slot}/{index}'.encode()).hexdigest()[:24]

def module_defs(slot):
    return ((5002, GUNS[slot][2], 5002021),   # precision and short/mid range
            (5006, 5006011, 5006021),          # all shots and rate (1273)
            (7203, 5010012, 5010021))          # elite-above / Captain, one adept

def weapon(slot, team, now):
    # gate.weapon_record, rewards.new_weapon, weaponry.most_stars, combat.magazine.
    wid, perks, _ = GUNS[slot]
    row = table('WeaponData')[wid]
    role = table('RoleData')[ROLE]
    n = {'kinetic':1,'energy':2}[slot]
    family = 'primarySlotGunType' if n==1 else 'heavySlotGunType'
    require(row['energyType']==n and row['gunType'] in role[family], 'slot conflict')
    item = table('ItemData')[str(row['itemID'])]
    require(item.get('isPublish') and item['quality']==5 and row['elementType']==2, 'unavailable gun')
    season = max(map(int,table('BountySeasonRewardData')))
    levels = table('WeaponLevelData')['5']
    level = max(int(k) for k,v in levels.items() if v.get('teamLevel',0)<=team and v.get('seasonID',0)<=season)
    stars = max(r['level'] for r in table('WeaponStarData').values() if r['equipLevel']<=level)
    require((level, stars)==(120, 5) and 'seasonWeaponDamageIncRate' in
            table('WeaponStarAcquisitionData')['5']['5'], 'unexpected level cap')
    for (pool,count),perk in zip(row['AccPerk'],perks,strict=True):
        choices=table('PerkDropData')[pool]['PerkDropGroup']
        require(int(count)==1 and any(p['perkID']==perk and p['weight']>0 for p in choices), 'perk pool')
        require(perk+'et1' in table('PerkItemData'), 'missing enhanced perk')
    arm=table('FixPerkData')[row['fixPerkPropID']]['Weapon']
    mag=int(arm['capacity'])
    reserve=math.ceil(mag*(arm.get('maxBulletNum') or 11))-mag
    return dict(uid=uid(slot), weaponID=wid, level=level, exp=0, enhanceLevel=stars,
                fixPerk=row['fixPerkPropID'], masterWorkPerk=row['featurePerk'], catalystPerk='',
                gotTime=now, isNew=0, isFocus=True, isSpare=False, equipTime=now,
                bulletNum=mag, bulletNumMask=0, ammoNum=reserve, score=0, dyeColor=0,
                perkList=list(perks), canSelectFixPerkList=[], canSelectPerkList=[],
                enhanceCost={}, moduleDict={}, perkLevel=[1,1], resonancePerk={},
                exoticResonance={}, perkEchoLevel=0)

def component(slot, index, gun, team, now):
    # rewards.new_mod and weaponry.fits. Each gun has three separate modules.
    num, a, b = module_defs(slot)[index-1]
    d=table('WeaponModuleData')[str(num)]
    gun_type=table('WeaponData')[gun['weaponID']]['gunType']
    require(d['slot']==index and gun_type in d['weaponType'], 'wrong component')
    require(d['quality']==6 and bool(d.get('rare'))==(index==3), 'adept rule')
    require(table('ItemData')[str(d['itemID'])].get('isPublish'), 'unpublished module')
    for attr,pool in zip((a,b),d['attrPool'],strict=True):
        pick=table('WeaponModuleAttrData')[str(attr)]
        require(pick['attrPoolID']==pool and pick['weight']>0, 'attribute pool')
    skill,=table('WeaponModuleSkillData')[str(d['skillID'])].values()
    values=[]
    for key in ('value1','value2'):
        if key in skill:
            allowed=[int(i) for i,w in skill['dropWeight'].items() if w>0]
            values.append(max(allowed,key=lambda i:skill[key][i]))
    costs=table('WeaponModuleRefiningCostData')['6']
    max_level=max(map(int,costs))
    require(max_level==16 and all(table('UnlockConditionData')[str(step['conditionID'])].get('teamLevel',0)<=team
                                  for step in costs.values()), 'refinement level')
    return dict(uid=uid(slot,index), id=num, skillNum=1, skillValues=values, refining=max_level,
                attr={str(a):1,str(b):1}, traitLevel=0, traitPerk='',getTime=now,usingWeapon=[gun['uid']])

def plan(profile, *, source, variant='full'):
    """Return a fresh JSON root. Never alter the input or write a save."""
    path=Path(source).absolute()
    require(variant=='full' and path in (LIVE,SEED) and path.resolve()==path, 'wrong profile path')
    require(not path.exists() or (path.is_file() and path.stat().st_nlink==1), 'shared profile')
    out=deepcopy(profile)
    require(isinstance(out,dict) and isinstance(out.get('avatars'),dict) and len(out['avatars'])==1,'ambiguous avatar')
    avatar=next(iter(out['avatars'].values()))
    hero=avatar['roles'][ROLE]
    rank=hero['reliquaryData']['levelData']
    require(avatar['teamLevel']==120 and hero['primeLevel']==5 and
            all(rank[str(i)]==18 for i in (1,21,22)) and
            all(rank[str(i)]==1 for i in (*range(41,46),*range(51,54),*range(61,67))), 'not a max practice profile')
    guns=avatar['weapons']
    mods=avatar.setdefault('mods',{})
    levels=avatar.setdefault('modLevels',{})
    equips=avatar.setdefault('equips',{})
    expected={uid(slot):v[0] for slot,v in GUNS.items()}
    components={uid(slot,index):d[0] for slot in GUNS for index,d in enumerate(module_defs(slot),1)}
    allkeys=set(expected)|set(components)
    if allkeys & (set(guns)|set(mods)):
        # Existing migrated profiles keep subsequent user swaps and edits.
        require(all(guns.get(u,{}).get('weaponID')==name and guns[u].get('uid')==u for u,name in expected.items())
            and all(mods.get(u,{}).get('id')==i and mods[u].get('uid')==u for u,i in components.items()),
            'partial grant or identifier collision')
        return out
    refs={u for row in equips.values() for u in row.values()}
    require(not allkeys.intersection(refs, ) and not allkeys.intersection(
            set(avatar.get('gone',())) | set(avatar.get('artifacts',{})) | set(avatar.get('modTags',{}))),
            'identifier already referenced')
    # The game stores refinement globally per module number. Never raise a
    # pre-existing non-max module attached to another character as a side effect.
    for number in set(components.values()):
        require(levels.get(str(number),16)==16 and
                all(v.get('refining')==16 for v in mods.values() if v.get('id')==number),
                'shared refinement would change existing gear')
    now=max([int(avatar['createTime']),*(int(w.get('gotTime',0)) for w in guns.values())])
    team=avatar['teamLevel']
    for slot in GUNS:
        gun=weapon(slot,team,now)
        for i in range(1,4):
            mod=component(slot,i,gun,team,now)
            gun['moduleDict'][str(i)]=mod['uid']
            mods[mod['uid']]=mod
            levels[str(mod['id'])]=mod['refining']
        guns[gun['uid']]=gun
        equips.setdefault(ROLE,{})[slot]=gun['uid']
    return out

"""Pure one-time CN V23 h113 artifact plan. Compatible with the combined gear module."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json

# 305017 and 406017 are the Solar, quality-6 individual artifacts. The
# corresponding S5 suit rows 1112/1139 verify identity; no suit is granted.
ARTIFACTS25 = {3: (305017, 1575), 4: (406017, 1691)}
ATTRS25 = ('204', '205', '208', '209')
P = Path(__file__).resolve().parent
_PATHS25 = (P/'runtime'/'training_hand23.json',
            P/'restore'/'seed_hand23.json')


def artifact_uid25(slot):
    return sha256(f'V23.full.h113.artifacts25/{slot}'.encode('ascii')).hexdigest()[:24]


def _ensure25(ok, reason):
    if not ok:
        raise ValueError('V23 full h113 artifacts: '+reason)


@lru_cache(None)
def _table25(name):
    return json.loads((P/'runtime'/'tables'/(name+'.json')).read_bytes())


def _piece25(slot, team, when):
    mid, skill = ARTIFACTS25[slot]
    mod = _table25('ArtifactModuleLaunchData')[str(mid)]
    item = _table25('ItemData')[str(mod['itemID'])]
    _ensure25(mod['slotID']==slot and mod['id']==mid and mod['skillID']==skill and
              mod['quality']==item['quality']==6 and item['isPublish'] and
              mod['elementType']==item['elementType']==_table25('RoleData')['h113']['elementType']==2 and
              'h113' not in mod.get('disableRoles',()), 'incompatible artifact')
    pool = _table25('ArtifactAttrPoolLaunchData')[str(mod['attrPoolID'])]
    _ensure25(len(ATTRS25)==len(set(ATTRS25))==mod['quality']-2 and
              all(pool[k]['attributeID']==int(k) and pool[k]['weight']>0 for k in ATTRS25), 'attribute pool')
    levels = _table25('ArtifactLevelExpLaunchData')['6']
    gear = max(int(k) for k,v in levels.items() if not v.get('delFlag') and int(k)<=team)
    stars = _table25('ArtifactStarLevelUpData')['6'][str(gear)]
    top = max(int(k) for k,v in stars.items() if not v.get('delFlag') and v.get('teamLevel',0)<=team)
    step = stars[str(top)]
    size = _table25('ArtifactAttrIntervalRandomData')[str(gear)]
    base, extra = size['high'], size['refinedMax']
    _ensure25(gear==100 and top==step['starMaxLevel']==5 and step['atrAddRatio']==1 and
              not size.get('delFlag') and base==size['highS4']==60 and extra==90, 'unexpected caps')
    # randAttr already contains the rolled points. fixAttr identifies the
    # original part for transfers. Star bonus is applied later by points().
    return dict(id=mid, uid=artifact_uid25(slot), exp=0, level=gear, enExp=0, enLevel=top,
                isNew=False, lockFlag=False, randAttr=dict.fromkeys(ATTRS25,base+extra),
                fixAttr=dict.fromkeys(ATTRS25,base), gotTime=when, suitID=0)


def plan_artifacts25(profile, *, source):
    """Return a fresh full-root object. No file, launch, network or DB writes."""
    path = Path(source).absolute()
    _ensure25(path in _PATHS25 and path.resolve()==path, 'wrong profile path')
    _ensure25(not path.exists() or path.is_file() and path.stat().st_nlink==1, 'shared profile')
    _ensure25(isinstance(profile,dict) and isinstance(profile.get('avatars'),dict)
              and len(profile['avatars'])==1, 'ambiguous profile')
    result = deepcopy(profile)
    avatar, = result['avatars'].values()
    hero = avatar.get('roles',{}).get('h113',{})
    ranks = hero.get('reliquaryData',{}).get('levelData',{})
    _ensure25(avatar.get('teamLevel')==120 and hero.get('primeLevel')==5 and
              hero.get('roleId','h113')=='h113' and all(ranks.get(k)==18 for k in ('1','21','22')) and
              all(ranks.get(str(i))==1 for i in (*range(41,46),*range(51,54),*range(61,67))),
              'not a full practice profile')
    owned = avatar.setdefault('artifacts',{})
    wanted = {artifact_uid25(slot):mid for slot,(mid,skill) in ARTIFACTS25.items()}
    present = wanted.keys() & owned.keys()
    _ensure25(all(owned[k].get('uid')==k and owned[k].get('id')==wanted[k] for k in present),
              'artifact identifier collision')
    _ensure25(all(not set(wanted).intersection(avatar.get(field,{}))
                  for field in ('weapons','mods','modTags')), 'foreign item identifier')
    if present:
        # An earlier grant remains valid after equipping a different piece,
        # transferring attributes or dismantling one of the two artifacts.
        return result
    refs = {u for r in avatar['roles'].values() for u in r.get('artifactDict',{}).values()}
    _ensure25(not set(wanted).intersection(refs) and
              all(not set(wanted).intersection(avatar.get(field,{}))
                  for field in ('artifactOffers','artifactTags','gone')), 'stale item reference')
    now = max([int(avatar['createTime']),*(int(v.get('gotTime',0)) for v in owned.values())])
    pieces = [_piece25(i,avatar['teamLevel'],now) for i in ARTIFACTS25]
    # Deliberately leave the previous pair in inventory. No new avatar-level
    # flags, effect overrides, replacement of artifact tags or shared records.
    updated = deepcopy(hero)
    slots = updated.setdefault('artifactDict',{})
    for slot,record in zip(ARTIFACTS25,pieces,strict=True):
        owned[record['uid']] = record
        slots[str(slot)] = record['uid']
    avatar['roles']['h113'] = updated
    return result

def configure(profile):
    global P, T, SEED, LIVE, _PATHS25
    P = Path(profile).absolute()
    if P.name != 'play_avatar16' or not P.is_dir() or P.resolve()!=P:
        raise ValueError('Expected a local play_avatar16 profile')
    T = P/'runtime'/'tables'
    SEED = P/'restore'/'seed_hand23.json'
    LIVE = P/'runtime'/'training_hand23.json'
    _PATHS25 = (LIVE, SEED)
    table.cache_clear()
    _table25.cache_clear()
