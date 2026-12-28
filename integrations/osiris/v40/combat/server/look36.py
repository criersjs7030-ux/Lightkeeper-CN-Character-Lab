"""H113's local wardrobe default. Only declarative CN rows and display properties.

Project Lightkeeper 0d08a27 uses g1028 as the Ghost template and n368's shell.
The CN NPC has both the shell and its matching eye. No replacement of any
existing shell, outfit, character body, idle animation or inventory record.
"""
from copy import deepcopy

ROLE, SAGIRA, SHELL = 'h113', 6110113, 'g1113'
BIT = 6433
TEMPLATE, MODEL, NPC = 6110028, 'g1028', 'n368'
SOURCES = {'BaseModel': (MODEL, SHELL), 'DressData': (TEMPLATE, SAGIRA),
           'ItemData': (TEMPLATE, SAGIRA)}


def _check(row, **fields):
    if not row or any(row.get(k) != v for k, v in fields.items()):
        raise ValueError('Unexpected CN Sagira appearance data')


def _fields(name, data):
    src = data.get(str(SOURCES[name][0]))
    if name == 'BaseModel':
        npc = data.get(NPC)
        _check(src, charID=MODEL, skeletonFile='Char/player/char_ghost/char_ghost.skeleton')
        _check(npc, charID=NPC, name='萨吉拉', skeletonFile=src['skeletonFile'])
        parts = npc.get('modelFile')
        if (not parts or len(parts)!=2 or not parts[0].startswith('char/ghost/g_sagira_shell_')
                or parts[1:] != src.get('modelFile', [])[1:]):
            raise ValueError('Incompatible CN Ghost shell or eye')
        return dict(charID=SHELL, name=npc['name'], modelFile=list(parts))
    if name == 'DressData':
        _check(src, itemID=TEMPLATE, ghostID=MODEL, roleId=['h115'])
        return dict(itemID=SAGIRA, ghostID=SHELL, roleId=[ROLE])
    _check(src, itemID=TEMPLATE, itemType=610)
    return dict(itemID=SAGIRA, name='萨吉拉', desc='奥西里斯的机灵。', bitSetIndex=BIT)


def overlay(name, data):
    """The practice profile's read-only view of a native table."""
    if name == 'RoleData':
        role = data.get(ROLE)
        _check(role, roleId=ROLE, charid='a113', reliquary=113)
        if role.get('ghostID') not in (6110012, SAGIRA):
            raise ValueError('Review an independent CN Ghost for h113')
        return {**data, ROLE:{**role, 'ghostID': SAGIRA}}
    if name not in SOURCES:
        return data
    src, dst = SOURCES[name]
    ident = 'charID' if name == 'BaseModel' else 'itemID'
    if str(dst) in data or dst in data or any(str(row.get(ident)) == str(dst) for row in data.values()):
        raise ValueError('Sagira ID already occupied: '+name)
    if name == 'ItemData' and any(row.get('bitSetIndex') == BIT for row in data.values()):
        raise ValueError('Reserved Sagira item bit already occupied')
    fields = _fields(name, data)
    return {**data, str(dst):deepcopy({**data[str(src)], **fields})}


def appearance(rows, table):
    """Append three local appearance rows after the base roster validation."""
    roles = rows['RoleData']
    if len(roles)!=1 or roles[0][1]!=ROLE:
        raise ValueError('Missing h113 appearance record')
    origin, dest, values = roles[0]
    _check(values, roleId=ROLE, charid='a113', reliquary=113)
    _check(table('RoleData').get(ROLE), ghostID=SAGIRA)
    result = {**rows, 'RoleData':[(origin, dest, {**values, 'ghostID':SAGIRA})]}
    for name, (src, dst) in SOURCES.items():
        data = table(name)
        fields = _fields(name, data)
        _check(data.get(str(dst)), **fields)
        prior = rows.get(name, ())
        if any(str(item[1]) == str(dst) for item in prior):
            raise ValueError('Duplicate appearance row: '+name)
        result[name] = [*prior, (src, dst, fields)]
    return result


def login(props, current, avatar, table):
    """Preview uses the role's own slot. In-world display uses the current slot.
    A default Ghost is a role feature, not a new item in the player's bag.
    """
    import sparrow
    row = props['Role_roleData'].get(ROLE)
    if row is None or table('RoleData').get(ROLE, {}).get('ghostID') != SAGIRA:
        return None
    dresses = dict(row.get('dresses') or {})
    saved = avatar.get('looks', {}).get(ROLE, {})
    chosen = saved.get('dresses', {}).get('ghost') or dresses.get('ghost')
    ghost = SAGIRA
    # Keep an explicitly owned, compatible cosmetic. In particular the old
    # h108-only placeholder cannot be worn by this character.
    if chosen and chosen != SAGIRA and str(chosen) in avatar.get('wardrobe', {}):
        dress = table('DressData').get(str(chosen), {})
        if dress.get('ghostID') and (not dress.get('roleId') or ROLE in dress['roleId']):
            ghost = chosen
    row['dresses'] = {**dresses, 'ghost':ghost}
    row.setdefault('dressSuitIndex', saved.get('outfit', -1))
    shown = props.get('Dress_dressData', {})
    prior = shown.get('ghost') or sparrow.DRESSES['ghost']
    if prior == SAGIRA:
        prior = sparrow.DRESSES['ghost']
    if current == ROLE or shown.get('ghost') == SAGIRA:
        props['Dress_dressData'] = {**shown, 'ghost':ghost if current==ROLE else prior}
    return ghost, prior


def switch(session, state, previous, current):
    """Mirror just the changed slot on entering or leaving h113."""
    if not state or previous == current or ROLE not in (previous, current):
        return
    ghost, prior = state
    if ghost != prior:
        session.set_attr(session.avatar_id, ['Dress_dressData','ghost'],
                         ghost if current == ROLE else prior)
