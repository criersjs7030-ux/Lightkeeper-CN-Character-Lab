"""Create one new practice file from a disposable, completed tutorial. Never edit an existing file."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gear


def single(p, directory=False):
    p = Path(p).absolute()
    info = p.lstat()
    if (p.resolve(strict=True) != p or p.is_symlink()
            or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR(info.st_mode) if directory else
                    stat.S_ISREG(info.st_mode) and info.st_nlink == 1)):
        raise ValueError(f'Use a separate local copy of {p.name}')
    return p


def location(home, growth):
    home = single(home, True)
    if home.name != 'play_avatar16' or home.parent.name != 'roster113' or home.parents[1].name != 'local':
        raise ValueError('Expected a new practice root under local/roster113/play_avatar16')
    single(home / 'server_hand23', True)
    return single(home / 'runtime', True) / ('training_hand23_growth.json' if growth else 'training_hand23.json')


def customize(db, growth):
    avatars = db.get('avatars')
    if not isinstance(avatars, dict) or len(avatars) != 1:
        raise ValueError('Use a fresh single-avatar practice profile')
    role_id, a = next(iter(avatars.items()))
    if (not str(role_id).isdecimal() or str(a.get('roleid')) != role_id or
            a.get('login_step', 30) != 30 or not a.get('name') or not a.get('createTime')):
        raise ValueError('Complete character creation and the tutorial first')
    roles = a.setdefault('roles', {})
    if 'h113' in roles and a.get('role') == 'h113':
        raise ValueError('Start with a fresh disposable tutorial profile')
    a.update(role='h113', teamLevel=120, teamExp=0, tanInventoryV1=True)
    a['stars'] = ['h113'] + [r for r in a.get('stars', []) if r != 'h113']
    public = a.setdefault('pub_info', {})
    public.update(teamLevel=120)
    public.setdefault('name', a['name'])
    public.setdefault('region', a.get('region', 0))
    public.setdefault('lastOnline', a['createTime'])
    a.setdefault('weapons', {})
    a.setdefault('equips', {}).pop('h113', None)
    items = a.setdefault('items', {})
    stock = {'2000001': 2000000, '4200001': 99, '4200004': 99, '4200006': 99,
             '4200008': 99, '4500032': 10, '4510001': 6}
    if growth:
        stock.update({'4310113': 7, '4320113': 999})
    for item, count in stock.items():
        items[item] = max(items.get(item, 0), count)
    levels = {'1': 1 if growth else 18, '21': 3 if growth else 18,
              '22': 1 if growth else 18, '23': 1, '24': 1, '25': 0, '31': 1}
    for n in (*range(41,46), *range(51,54), *range(61,67)):
        levels[str(n)] = int(not growth)
    levels.update({str(n): 0 for n in range(71,78)})
    roles['h113'] = dict(level=120, exp=0, primeLevel=0 if growth else 5, maxScore=0,
                         reliquaryData={'levelData': levels}, artifactDict={})
    if growth:
        return db
    return gear.plan_artifacts25(gear.plan(db, source=gear.LIVE), source=gear.LIVE)


def seed(home, growth):
    target = location(home, growth)
    if target.exists() or target.is_symlink():
        raise FileExistsError(f'Kept existing {target.name}')
    probe = single(single(home / 'restore', True) / 'probe.json')
    gear.configure(home)
    single(gear.T, True)
    for key, expected in (('RoleData', 'h113'), ('ReliquaryData','113')):
        if expected not in json.loads(single(gear.T / (key+'.json')).read_bytes()):
            raise ValueError(f'Wrong CN table for {expected}')
    data = customize(json.loads(probe.read_bytes()), growth)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        pending = Path(temp) / target.name
        pending.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding='utf8')
        if json.loads(pending.read_bytes()) != data:
            raise ValueError('Profile readback mismatch')
        if os.name == 'nt':
            pending.rename(target)
        else:
            os.link(pending, target)
    print('Created', target.name, 'in the new practice directory')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('profile', type=Path)
    cli.add_argument('--growth', action='store_true')
    args = cli.parse_args()
    seed(Path(os.path.abspath(args.profile)), args.growth)
