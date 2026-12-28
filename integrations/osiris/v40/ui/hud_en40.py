"""English display strings for the H113 practice roster, local items and buffs.

Apply during the English V40 setup only. Never replace a source table name,
skill identifier, timing, entitlement, owner, visual asset or saved field.
"""
ROLE_NAME = 'Osiris'
BOOK = 'Book of the Dead'
ROLE_TEXT = (
    'Empower Blaze · Phoenix to take flight and wield Daybreak. '
    'Empower Blaze · Shadow to fire from the air with Eye of Horus.'
)
RELIC_TEXT = (
    'The Empowered Phoenix gains Searing Plumes every second. '
    'Phoenix kills and precision shots extend its duration up to 10s. '
    'An empowered Prominence Orb creates an Exposed Weak Point with six breaks. '
    'Eye of Horus lets you repeat the cycle. After Daybreak, wait for the '
    'Empowered Phoenix to leave before empowering Blaze again.'
)
LABELS = {
    'support': ('Ward · Phoenix',
                'Excess healing becomes an overshield. Precision hits heal you and extend the effect.'),
    'words': ('Forbidden Word',
              'Take 15% less damage. Only the stronger reduction applies while Ward · Shadow is active.'),
    'wisdom': ("Master's Might",
               'Gain 3% weapon precision damage per stack. Stacks up to 10 times.'),
    'reckoning': ('Reckoning',
                  'Spend stacks on weapon hits to trigger Phoenix Pursuit, dealing summon damage. '
                  'Linear fusion rifles can trigger it twice per shot. Holds up to 10 stacks.'),
    'intercept': ('Phoenix Guard',
                  'Intercept and slow enemies within 7 m. Intercepts can trigger precision healing '
                  'during Ward · Phoenix. Stacks show remaining interceptions.'),
    'law_stack': ('Law', 'Press F again to replay your last 4s of attacks. Once per Super.'),
    'law': ('Time Echo', 'Replay eligible hits at 50% of their original damage.'),
    'eye': ('Eye of Horus',
            'Gain 2 Reckoning stacks per second. Your buffs and weak point timers pause. '
            'Shoot anywhere on a marked target for repeated breaks. Every third break triggers Overload.'),
    'weak': ('Exposed Weak Point',
             'Shows remaining breaks and duration on the last living target marked. '
             'Eye of Horus repeats the six-break cycle. Only unused original breaks remain afterward.'),
}
ITEMS = {
    4300113: (ROLE_NAME, 'A Warlock who wields the Book of the Dead.'),
    4310113: ('Osiris Light Crystal', "Unlocks a talent for Osiris."),
    4320113: ('Osiris Essence', 'Used to ascend Osiris.'),
    6110113: ('Sagira', "Osiris's Ghost."),
}


def install_hud(labels):
    if labels.keys() != LABELS.keys() or labels['law'].seconds != 4.:
        raise ValueError('Expected the H113 Time Echo label set')
    labels.update({key: row._replace(name=LABELS[key][0], tip=LABELS[key][1])
                   for key, row in labels.items()})


def install_role(role, relic):
    if (role.get('roleId'), relic.get('reliquaryID')) != ('h113', 113):
        raise ValueError('Expected the h113 role and relic')
    role['name'] = ROLE_NAME
    relic['name'] = BOOK


def localize_items(rows):
    for _, dst, row in rows.get('ItemData', ()):
        if dst in ITEMS:
            if row.get('itemID') != dst:
                raise ValueError('Mismatched H113 display item')
            row['name'], row['desc'] = ITEMS[dst]


def install_identity(fields):
    if (fields['CRYSTAL'], fields['FRAGMENT']) != (4310113, 4320113):
        raise ValueError('Unknown H113 material IDs')
    fields['ROLE_TEXT'], fields['RELIC_TEXT'] = ROLE_TEXT, RELIC_TEXT
    fields['ROLE_FIELDS']['roleDesc'] = ROLE_TEXT
    fields['RELIC_FIELDS'].update(powerTeamDes=RELIC_TEXT, getDesc=BOOK,
                                   getHint='Practice character')
    localize_items(fields['CREATED'])
