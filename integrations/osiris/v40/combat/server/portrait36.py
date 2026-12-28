"""H113 portrait state only. No animation, texture loading or UI hooks.

The CN client reads dynamicIcon from Role_roleData. Its native sprite path
returns to the existing static portrait when avatarFrameNum is absent.
Unlock, display preference and the availability of animation frames are
independent. Never use the prototype's or the development row's face.
"""

ROLE = 'h113'
KEY = 'dynamicIcon'
TALENTS = range(61, 67)

# A future integration can supply (frame count, registered frame names)
# from an already available native atlas. A loose sheet, individual files,
# and the unmodified development row's nominal 75 frames are not proof of
# registration. The base CN resource list has no H113 portrait atlas.
NATIVE = None


def fields():
    """RoleData overrides for both the local role and the native roster."""
    count = None
    if NATIVE is not None:
        total, names = NATIVE
        if (type(total) is int and 1 < total <= 999 and len(names) == total
                and set(names) == {f'yx_h113_ori_{i:03d}.png' for i in range(1, total + 1)}):
            count = total
    return dict(avatarFrameNum=count, avatarFrameNumEx=None)


def unlocked(relics):
    """Derive the unlock from the same saved slots as the talent screen."""
    levels = relics.levels.get(ROLE, {})
    return all(levels.get(i, levels.get(str(i), 0)) == 1 for i in TALENTS)


def enabled(relics):
    # A user-selected off state is authoritative. Do not persist an automatic
    # off result for an incomplete tree or it would block the sixth unlock.
    row = relics.session.avatar.get('roles', {}).get(ROLE, {})
    return unlocked(relics) and row.get(KEY, True) in (True, 1)


def login(relics, props):
    """Project the saved talent state into this login, never into other roles."""
    s = relics.session
    cards = props['Role_roleData']
    row = cards.get(ROLE)
    if not row or row.get('roleId', ROLE) != ROLE:
        return
    flag = enabled(relics)
    # Keep even an aliased input from writing computed values into the save.
    cards[ROLE] = {**row, KEY:flag}
    s._portrait36 = {k:v.get(KEY) for k,v in cards.items()}
    members = props.get('Team_teamData', {}).get('teamMemberDict', {})
    # This profile creates a solo fireteam. Never edit a peer's member data.
    me = props.get('Team_teamData', {}).get('leaderID')
    member = members.get(me) if len(members) == 1 else None
    s._portrait36_team = member is not None and member.get('roleID') == ROLE
    if s._portrait36_team:
        member[KEY] = flag
    elif member and KEY in member and member.get('roleID') in cards:
        # Some profiles already carry a fireteam-specific display preference.
        # Keep its original type/value when returning to that character.
        s._portrait36[member['roleID']] = member[KEY]
    if hasattr(s, 'log'):
        s.log(f'h113 portrait36 unlocked={int(unlocked(relics))} enabled={int(flag)} '
              f'frames={fields()["avatarFrameNum"] or 0}')


def team(s, role):
    """Send only H113's own flag, or restore the incoming role on leaving."""
    icons = getattr(s, '_portrait36', None)
    if not icons or role not in icons or s.characters.role != role:
        return
    if role != ROLE and not s._portrait36_team:
        return
    s._portrait36_team = role == ROLE
    me = s.avatar_id
    # None deletes this optional member field for roles that never had it.
    s.set_attr(me, ['Team_teamData', 'teamMemberDict', me.decode(), KEY], icons[role])


def refresh(relics, role):
    """After the normal sixth-talent purchase, before the page notification."""
    if role != ROLE or role not in relics.levels:
        return
    s = relics.session
    icons = getattr(s, '_portrait36', None)
    flag = enabled(relics)
    if icons is not None:
        if icons.get(role) is flag:
            return
        icons[role] = flag
    s.set_attr(s.avatar_id, ['Role_roleData', role, KEY], flag)
    team(s, role)


def preference(relics, on, save):
    """Explicit local preference only. There is no CN toggle RPC in this build.

    The caller provides the profile's ordinary save callback. Keep the
    original selection in memory if the save cannot be committed.
    """
    if type(on) is not bool or not unlocked(relics):
        return False
    rows = relics.session.avatar.get('roles', {})
    row = rows.get(ROLE)
    if (not isinstance(row, dict) or row.get('roleId', ROLE) != ROLE
            or any(other is row for k, other in rows.items() if k != ROLE)):
        return False
    if row.get(KEY) is not on:
        had, previous = KEY in row, row.get(KEY)
        row[KEY] = on
        try:
            save()
        except Exception:
            if had:row[KEY] = previous
            else:row.pop(KEY)
            raise
    refresh(relics, ROLE)
    return True
