"""Validate the H113 UI in memory. Optionally compile the standalone Windows HUD tests."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def batch():
    """Build a synthetic roster input with no client tables or save files."""
    import hud_rows22, identity20, native_text15, relic35, roster18
    role = dict(roleId='h113', charid='a113', name='奥西里斯', reliquary=113, elementType=2,
                roleIcon=identity20.FACE, newRoleIcon=identity20.FACE, newRoleIconN=identity20.FACE)
    book = dict(name='亡者之书', reliquaryID=113, weaponID='relic113', modelIDList=['relic113'],
                skillPairDict=[], superAbility='171')
    if os.environ['H113_LANG'] == 'en':
        import hud_en40
        hud_en40.install_role(role, book)
    rows = roster18.rows_for(roster18.OSIRIS, role, book, (), (), role, book)
    rows = relic35.apply(rows)
    hud_rows22.apply(rows)
    roster18.validate_rows(rows, roster18.OSIRIS)
    identity20.ensure(rows)
    native_text15.validate_display(rows, relic35.GLOSSARY)
    hud_rows22.validate(rows)
    return rows


def check(level, prime, show, lang):
    import hud_rows22 as hud
    import native_text15 as ui
    import relic35 as relic
    import kit20
    rows = batch()
    assert relic.t38.ECHO
    cards = {key: data for _, key, data in rows['SkillLite/SkillInfo']}
    terms = {key: data for _, key, data in rows[relic.TABLE]}
    params = {key: data for _, key, data in rows['SkillLiteParamData']}
    assert len(cards) == 27 and len(terms) == 23 and len(params) == 16
    en = lang == 'en'
    title = cards[171]['tipTitle']
    assert (('Horus' in title and 'Daybreak' in title) if en else title == '黎明神剑/荷鲁斯之眼')
    assert 812 not in cards
    echo = 'Time Echo' if en else '时间分身'
    replay = terms[113817]['linkTitle']
    assert terms[113816]['linkTitle'] == echo and replay and replay != echo
    assert hud.LABELS['law'].name == echo and hud.LABELS['law'].seconds == 4
    assert len(rows[hud.TABLE]) == 9
    assert all('往世' not in str(card) for card in cards.values())
    assert all(f'#l(CL|{echo}|113816)' in cards[s]['detailedDesc'] for s in (171, 2206))
    assert f'#l(CL|{replay}|113817)' in cards[2206]['detailedDesc']
    if en:
        import hud_en40
        assert rows['RoleData'][0][2]['name'] == 'Osiris'
        assert rows['ReliquaryData'][0][2]['name'] == hud_en40.BOOK
        # Only inspect the outgoing display fields. CN search aliases stay usable.
        display = ('tipTitle','tipDesc','detailedDesc','linkTitle','linkContent',
                   'BuffUIName','BuffTips','name','roleDesc','powerTeamDes','getDesc',
                   'getHint','desc','introduction','note','SkillName','skillName')
        for table, group in rows.items():
            for _, key, row in group:
                for field in display:
                    assert not re.search(r'[\u3400-\u9fff]', str(row.get(field,''))), (table, key, field)
        probe = {'ItemData': [(0, k, {'itemID': k, 'name':'old'}) for k in (*hud_en40.ITEMS, 4310006)]}
        hud_en40.localize_items(probe)
        for _, key, item in probe['ItemData']:
            if key != 4310006:
                assert (item['name'], item['desc']) == hud_en40.ITEMS[key]
            else:
                assert item == {'itemID':4310006, 'name':'old'}
    for i, sid in enumerate(kit20.MASTERY, 1):
        param = params[ui.parameter_id('g1', i)]
        assert param['skillID'] == 1841
        for n in range(1, 19):
            assert param['PVEVal' if n == 1 else 'PVEVal_' + str(n)] == kit20.mastery_base33(i, n)
    for sid, tokens in ui.PARAMETERS.items():
        group, fields = tokens
        for index, field in enumerate(fields, 3):
            param = params[ui.parameter_id(group, index)]
            assert param['skillID'] == sid
            for n in range(1, 19):
                expected = getattr(ui.h113_values.LEVELS[n], field)
                assert param['PVEVal' if n == 1 else 'PVEVal_' + str(n)] == expected
    for rank, amount in enumerate(kit20.PRIME[1:], 1):
        assert params['113_prime_1']['PVEVal' if rank == 1 else 'PVEVal_' + str(rank)] == amount
    # Compare the source captions to the native parameter references independently.
    for n in range(1, 19):
        for sid, card in relic.CARDS.items():
            values = ui.h113_values.LEVELS[n]._asdict()
            if sid in kit20.MASTERY:
                values['mastery'] = kit20.mastery_base33(kit20.MASTERY.index(sid) + 1, n)
            values['alternate'] = f'{100 * kit20.PRIME[prime]:g}%'
            for key in ('tipDesc', 'detailedDesc'):
                rendered = card[key].format(**values)
                assert rendered.strip() and '{' not in rendered and 'TID_' not in rendered
                slots = re.findall(r'{(\w+)}', card[key])
                ids = re.findall(r'{skill_(\w+)}', cards[sid][key])
                assert len(slots) == len(ids), (sid, key)
                for slot, pid in zip(slots, ids):
                    rank = prime if slot == 'alternate' else n
                    value = params[pid]['PVEVal' if rank == 1 else 'PVEVal_' + str(rank)]
                    shown = f'{100 * value:g}%' if params[pid]['is_percent'] else value
                    assert values[slot] == shown, (sid, key, slot, n)
                if n == level and show and key == 'detailedDesc':
                    print(f"\n[{sid}] {card['tipTitle']}\n{rendered}")
    print(f'PASS V40 {lang.upper()} roster, 27 skill cards, 23 linked terms, 9 HUD rows, 18 upgrades, 5 mastery ranks')


def windows_checks():
    import route_feed28 as feed
    import echo_input40 as echo
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/'runtime').mkdir()
        for name, t in [('full', 100.), ('growth', 200.)]:
            f = feed.frame
            seq = [f(1842, False, 8., t), f(0, False, 0., t+2),
                   f(1845, False, 8., t+8.5), f(1845, True, 0., t+9.5),
                   f(1842, False, 8., t+20, muted=True), f(1842, False, 6., t+22),
                   f(1842, True, 0., t+22.01), f(0, False, 0., t+23)]
            (work/(name+'.bin')).write_bytes(b''.join(seq))
        for stem in ('check_q35', 'check_hud40', 'check_f40'):
            exe = work / (stem + '.exe')
            subprocess.run(['cl.exe','/nologo','/O2','/std:c17','/utf-8',
                            '/I'+str(HERE/'headers'), str(HERE/'tests'/(stem+'.c')),
                            '/Fe:'+str(exe), '/link', 'Gdi32.lib', 'User32.lib'],
                           cwd=work, check=True)
            subprocess.run([str(exe)], cwd=work, check=True, timeout=30)
        for route, name in [(1842, 'dawn'), (1845, 'eye')]:
            data = (work/(name+'.bin')).read_bytes()
            _, _, _, _, press, lease = feed.FRAME.unpack(data)
            assert data == echo.intent(route, press, lease)
        print('PASS both second-F packets match the Python host')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable validation')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', type=Path, default=HERE.parent/'combat/server')
    parser.add_argument('--msvc', action='store_true', help='use an x64 Native Tools prompt')
    parser.add_argument('--show', action='store_true', help='print skill captions with level values')
    parser.add_argument('--lang', choices=('cn','en'), default='cn')
    parser.add_argument('--level', type=int, choices=range(1, 19), default=18)
    parser.add_argument('--prime', type=int, choices=range(1, 6), default=5)
    args = parser.parse_args()
    os.environ.update(H113_LANG=args.lang, H113_TALENTS40='1', H113_TALENTS39='0', H113_TALENTS38='0')
    sys.path[:0] = [str(args.server.resolve()), str(HERE), str(HERE.parent/'locale')]
    check(args.level, args.prime, args.show, args.lang)
    if args.msvc:
        windows_checks()
