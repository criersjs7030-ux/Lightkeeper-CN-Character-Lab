"""H113-only native text and level values for the private V33 practice profile.
The h113 source supplies skill names. The descriptions explain this local build."""
from pathlib import Path
from copy import deepcopy
import json,re
import h113_values, kit20
from kit20 import PRIME, MASTERY, TALENTS
from identity20 import RELIC_KEY,material_rows,ROLE_FIELDS,RELIC_FIELDS

PARAMETERS = {
    1841: ("a1", ("burn","flare")),
    1848: ("a2", ("initial_heal","heal_tick","precision_heal","ward")),
    171: ("s1", ("sword","finisher","dive","dive_heal"))
}
LINKS = {1842:1841,1845:1841,1849:1848,1851:1848,2203:171,2207:171}
MASTERY_OWNER = 1841
MASTERY_TEMPLATE = '108_g1_05'  # CN flat mastery damage tied to the first active skill.
SKILLS = (1841,1848,171,813,*MASTERY,912,902,904,*TALENTS,1842,1845,1849,1851,2203,2204,2207,2208,RELIC_KEY)

# Use the CN IconList of the actual gesture. Unlike the formal rows, most
# of the h113 prototypes have no separate single icon for their relic page.
# Original Buff 1274 and 2707 art, plus shared UI icons for energy and precision.
SKILL_ICONS={1841:'104c1',1842:'103b1',1845:'308a1_special',1848:'206n4',1849:'101a2',
             1851:'102',171:'105s1',2203:'308a2',2204:'207t6',2207:'107a2',2208:'107a2'}
SUPPORT_ICONS={813:'b205',912:'buff_ability_recharge',
               902:'109b1_1',904:'buff_weapon_precision_damage',
               **dict.fromkeys(MASTERY,'guide_solarwind'),
               2195:SKILL_ICONS[1845],2197:SKILL_ICONS[1842],2201:'basic_solarEnergy01b',
               2209:SKILL_ICONS[2203],2205:SKILL_ICONS[1849],2206:'basic_solarEnergy04b',
               RELIC_KEY:'basic_solarEnergy04'}
# Match the type used by published CN rows for each levelled PvE quantity.
# The local copies use the common display row shape. Nothing is written to
# the source rows. Breaks scale from actual gun hits, not skill levels.
PREVIEWS={
    'burn':(9,'火凤单次接触伤害'),'flare':(9,'日珥球命中伤害'),
    'initial_heal':(2,'禁·凤首次治疗'),'heal_tick':(2,'禁·凤每秒治疗'),
    'precision_heal':(2,'精准治疗'),'ward':(9,'禁·影单次拦截伤害'),
    'sword':(8,'前两段剑光单次伤害'),'finisher':(8,'第三段凤凰剑光伤害'),
    'dive':(8,'凤凰俯冲伤害'),'dive_heal':(2,'凤凰俯冲治疗')}
LABELS={**dict.fromkeys((1841,1848,1842,1845,1849,1851),'特技'),
        **dict.fromkeys((171,2203,2204,2207,2208),'超能'),
        813:'被动',**dict.fromkeys(MASTERY,'人枪合一'),
        **dict.fromkeys((912,902,904),'特性'),**dict.fromkeys(TALENTS,'天赋'),RELIC_KEY:'升华'}
# The CN SkillUINameData entries have exactly two fields. 1814 is a
# published row with this shape. No original skill name is replaced.
NAME_TEMPLATE=1814
NAME_TABLE='SkillUINameData'
# Published CN rows use outlined white ability names, gold numerical values,
# and pale gold text links. Reuse the two existing glossary entries, rather
# than allocating new dictionary keys in untranslated client files.
GLOSSARY = {'召唤物': 48, '护盾': 58, '光盾': 59}
REFERENCE = 'Glossary.SkillTerms.'
_VALUE = r'\{(\w+)\}'
_LABEL = r'【([^【】\n]+)】'
_NUMBER = r'\d+(?:\.\d+)?%?'
_ATOMS = re.compile(_VALUE + '|' + _LABEL + '|(' + _NUMBER + ')')
_NATIVE = re.compile(_VALUE + r'|【#l\(CL\|([^|】]+)\|(\d+)\)】|' + _LABEL)
def render(text, tokens, titles, glossary=GLOSSARY):
    """Produce the two CN label fields and their native token order together."""
    if not text.strip() or '#' in text or 'TID_' in text:
        raise ValueError('Expected plain, localized h113 text')
    metadata = []
    def rich(m):
        value, name, number = m.groups()
        if value:
            metadata.append(tokens[value])
            return '#o204#cffdd44{' + tokens[value] + '}#cend#oe'
        if name:
            if name in glossary:
                link = glossary[name]
                metadata.append(REFERENCE + 'SkillUILinkData.' + str(link))
                return f'#o255#bold#cffeeb9【#l(CL|{name}|{link})】#cend#bend#oe'
            if name in titles:
                metadata.append(REFERENCE + 'SkillUINameData.' + str(titles[name]))
            return f'#o255#bold#cf5f5f5【{name}】#cend#bend#oe'
        return '#cffdd44' + number + '#cend'
    return _ATOMS.sub(rich, text), metadata

def parse_metadata(text, titles, glossary=GLOSSARY):
    """Read back the parameter and glossary references from the finished field."""
    refs = []
    for value, name, key, title in _NATIVE.findall(text):
        if value:
            refs.append(value)
        elif name:
            if str(glossary.get(name)) != key:
                raise ValueError('Wrong h113 term link')
            refs.append(REFERENCE + 'SkillUILinkData.' + key)
        elif title in titles:
            refs.append(REFERENCE + 'SkillUINameData.' + str(titles[title]))
    return refs

def parameter_id(group, index):
    return f'113_{group}_{index:02d}'

def parameters():
    mapping={};params=[]
    for key,(group,fields) in PARAMETERS.items():
        tokens=mapping[key]={}
        for j,field in enumerate(fields,3):
            pid=parameter_id(group,j)
            tokens[field]='skill_'+pid
            values={("PVEVal" if n==1 else f"PVEVal_{n}"):float(getattr(h113_values.LEVELS[n],field)) for n in range(1,19)}
            kind,note=PREVIEWS[field]
            params.append(("104_a1_03",pid,dict(paramID=pid,skillID=key,baseVal=values["PVEVal"],
                          paramType=kind,growthTag='治疗' if kind==2 else '伤害',
                          decimalNum=0,is_percent=False,note=note,**values)))
    # The mastery card selects a rank. Its parameter owner selects the
    # current Q level, without putting a new comparison row on the Q card.
    for rank,sid in enumerate(MASTERY,1):
        pid=parameter_id('g1',rank)
        mapping[sid]=dict(mastery='skill_'+pid)
        values={('PVEVal' if n==1 else f'PVEVal_{n}'):float(kit20.mastery_base33(rank,n))
                for n in range(1,19)}
        params.append((MASTERY_TEMPLATE,pid,dict(paramID=pid,skillID=MASTERY_OWNER,
                       baseVal=values['PVEVal'],is_percent=False,decimalNum=0,paramType=7,
                       growthTag='伤害',note='清算单次追击基础伤害',**values)))
    pid='113_prime_1'
    mapping[RELIC_KEY]=dict(alternate='skill_'+pid)
    pct={("PVEVal" if n==1 else f"PVEVal_{n}"):v for n,v in enumerate(PRIME) if n}
    params.append(('104_prime_1',pid,dict(paramID=pid,skillID=RELIC_KEY,baseVal=PRIME[-1],is_percent=True,
                    note='交替辉光',decimalNum=1,**pct)))
    return params,mapping

def validate_display(rows, glossary=GLOSSARY):
    """Reject a mismatched branch title, donor pointer or cross-level token."""
    named=NAME_TABLE in rows
    info=rows["SkillLite/SkillInfo"]
    names=rows.get(NAME_TABLE,())
    if [dst for src,dst,v in info]!=list(SKILLS):
        raise ValueError('Incorrect h113 skill roster')
    if named and [dst for src,dst,v in names]!=list(SKILLS):
        raise ValueError('Incorrect h113 name roster')
    params={dst:v for src,dst,v in rows['SkillLiteParamData']}
    titles={v['skillName']:sid for _,sid,v in names}
    if len(titles)!=len(names):
        raise ValueError('Ambiguous h113 title')
    used=set()
    for i,(src,sid,v) in enumerate(info):
        title=v['tipTitle']
        if (src!=(2524 if sid==RELIC_KEY else sid) or v.get('SkillID',sid)!=sid
                or title!=v['SkillName'] or v.get('tipVideo') is not None):
            raise ValueError('Incorrect h113 skill presentation')
        icon=SKILL_ICONS[sid] if sid in SKILL_ICONS else SUPPORT_ICONS[sid]
        if v['icon']!=icon or v['IconList']!=[icon]:
            raise ValueError('Inconsistent h113 icon')
        if v['tipsTitleID']!=(sid if named else None):
            raise ValueError('Incorrect h113 title reference')
        if named and names[i]!=(NAME_TEMPLATE,sid,dict(skillID=sid,skillName=title)):
            raise ValueError('Inconsistent h113 title')
        if v['TEXT_TOKEN']!=v['ALL_TEXT_TOKEN']:
            raise ValueError('Inconsistent h113 token metadata')
        for field in ('tipDesc','detailedDesc'):
            text=v[field]
            refs=re.findall(r'{(\w+)}',text)
            if sid in MASTERY:
                rank=MASTERY.index(sid)+1
                pid=parameter_id('g1',rank)
                p=params.get(pid,{})
                if (refs!=['skill_'+pid] or '%' in text or p.get('is_percent') is not False
                        or p.get('paramType')!=7 or p.get('decimalNum')!=0 or p.get('baseVal')!=p.get('PVEVal')
                        or any(p.get('PVEVal' if n==1 else f'PVEVal_{n}')!=kit20.mastery_base33(rank,n)
                               for n in range(1,19))):
                    raise ValueError('Wrong mastery base damage')
            if field=='detailedDesc' and sid in PARAMETERS:
                group, nameset = PARAMETERS[sid]
                if refs!=['skill_'+parameter_id(group,j) for j in range(3,3+len(nameset))]:
                    raise ValueError('Missing or out-of-order h113 preview quantity')
            if (parse_metadata(text,titles,glossary)!=v['TEXT_TOKEN'][field] or text.count('{')!=len(refs) or
                    text.count('}')!=len(refs) or 'TID_' in text):
                raise ValueError('Unresolved h113 text')
            for ref in refs:
                key=ref.removeprefix('skill_')
                owner=MASTERY_OWNER if sid in MASTERY else LINKS.get(sid,sid)
                if (not ref.startswith('skill_113_') or key not in params or
                        params[key]['skillID']!=owner or params[key]['paramID']!=key):
                    raise ValueError('Wrong h113 comparison owner')
                used.add(key)
    if used!=set(params):
        raise ValueError('Missing h113 comparison value')

def apply(rows, *, named=True, captions=None, glossary=GLOSSARY):
    role=rows['RoleData'][0][2]
    book=rows['ReliquaryData'][0][2]
    journal=rows['RoleReliquaryCfgData'][0][2]
    if (role.get('roleId'),book.get('reliquaryID'),journal.get('id'))!=('h113',113,113):
        raise ValueError('Wrong local record')
    info=captions if captions is not None else json.loads(Path(__file__).with_name('h113_text25.json').read_text('utf8'))
    if set(info)!=set(map(str,SKILLS)):raise ValueError('Incomplete or extra skill captions')
    role.update(deepcopy(ROLE_FIELDS))
    book.update(deepcopy(RELIC_FIELDS))
    for i,sid in enumerate(TALENTS,1):book['talent_'+str(i)]=str(sid)
    for i,sid in enumerate(MASTERY,1):book['passive2_'+str(i)]=[str(sid)]
    journal.update(name=book['name'],introduction='展开《亡者之书》，以烈日投影施展【焚】与【禁】。交替施放两种特技，可在升华后获得【交替辉光】。',
                   icon='course_role_solar',story=[])
    rows.update(material_rows())
    params,owners=parameters()
    skills=[];names=[]
    titles = {info[str(n)]['tipTitle']:n for n in SKILLS} if named else {}
    # Keep a direct tipTitle and SkillName for views that read either
    # field rather than following tipsTitleID. No distinct SkillUINameData
    # title exists for these h113 rows in the retained CN declarations.
    if NAME_TABLE in rows:
        raise ValueError('Refusing to replace an existing skill-name batch')
    for sid in SKILLS:
        readout=info[str(sid)]
        tokens=owners.get(LINKS.get(sid,sid),{})
        title=readout['tipTitle']
        if not isinstance(title,str) or not title.strip() or title.isdecimal() or title.startswith('TID_'):
            raise ValueError(f'No direct h113 title for {sid}')
        if named:
            names.append((NAME_TEMPLATE,sid,dict(skillID=sid,skillName=title)))
        icon=SKILL_ICONS[sid] if sid in SKILL_ICONS else SUPPORT_ICONS[sid]
        values=dict(tipsTitleID=sid if named else None,tipTitle=title,SkillName=title,
                    skillUIType=LABELS[sid],icon=icon,IconList=[icon])
        if sid!=RELIC_KEY:
            values.update(roleType='[113]Osiris')
        if sid in PARAMETERS or sid in LINKS or sid in (2204,2208):
            values.update(tipImage='course_role_solar',tipVideo=None)
        table={}
        for field in ('tipDesc','detailedDesc'):
            # A single source for the normal and level comparison pages.
            values[field],table[field]=render(readout[field],tokens,titles,glossary)
        values.update(TEXT_TOKEN=table,ALL_TEXT_TOKEN=deepcopy(table))
        if sid==RELIC_KEY:
            values.update(SkillID=sid,tipVideo=None)
        skills.append((2524 if sid==RELIC_KEY else sid,sid,values))
    rows["SkillLiteParamData"]=params
    if named:rows[NAME_TABLE]=names
    rows["SkillLite/SkillInfo"]=skills
    validate_display(rows,glossary)
