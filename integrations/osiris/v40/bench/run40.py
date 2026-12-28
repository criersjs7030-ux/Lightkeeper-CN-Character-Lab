"""Check 32 V40 rotations and 96 reference windows against a prepared offline profile."""
import argparse
import csv
import tempfile
import runpy
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if not (__debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode):
    raise SystemExit("Run python -I -B bench/run40.py <play_avatar16> without -O")

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('profile', type=Path, help='Fresh play_avatar16 directory made by combat/prepare.py')
parser.add_argument('--tables', type=Path, help='Read-only CN table directory, defaults to PROFILE/runtime/tables')
parser.add_argument('--fine', action='store_true', help='Use a 10 ms simulation step instead of 20 ms')
parser.add_argument('--csv', type=Path, help='Optional new file for the 96 aggregate result rows')
args = parser.parse_args()
profile = args.profile.resolve(strict=True)
tables = (args.tables or profile / 'runtime' / 'tables').resolve(strict=True)
server = profile / 'server_hand23'
if profile.name != 'play_avatar16' or not server.is_dir() or not (tables / 'WeaponData.json').is_file():
    parser.error('Supply a fresh prepared V40 profile and matching CN tables')
if args.csv and (args.csv.exists() or args.csv.is_symlink() or args.csv.resolve().is_relative_to(profile)
                 or args.csv.resolve().is_relative_to(tables) or args.csv.suffix.lower() != '.csv'):
    parser.error('Choose an unused .csv file outside the profile and table directories')

# Run only the Python modules in an isolated folder. The project's HUD
# channels must never be opened by this in-memory clock.
scratch = tempfile.TemporaryDirectory(prefix='v40-bench-')
staged = Path(scratch.name) / 'bench_server'
staged.mkdir()
manifest = runpy.run_path(str(HERE.parent / 'combat' / 'prepare.py'))
expected = {**manifest['EXPECTED'], **manifest['PATCHED'], **manifest['MODULES']}
for name, checksum in expected.items():
    source = server / name
    if source.resolve() != source:
        parser.error('Use a dedicated profile without linked modules')
    (staged / name).write_bytes(manifest['checked'](source, checksum))
os.environ.update(V40_TABLES=str(tables), V40_SERVER=str(staged), H113_TALENTS40='1',
                  H113_TALENTS38='0', H113_TALENTS39='0')
os.environ.pop('DRGATE_DB', None)
sys.path[:0] = [str(HERE), str(HERE.parent / 'practice'), str(HERE.parent / 'combat' / 'checks')]
import gear
import lab
gear.configure(profile)
# Read only the unmodified external tables for the equipment constructors.
gear.table = gear._table25 = lab.base
import combat40 as c


def close(a,b):return math.isclose(a,b,rel_tol=1.e-9,abs_tol=1.e-5)
def packed(rows):
    return [(r['how'],r['t'],r['amount'],r['precision']) for r in rows if r['how'] not in c.ECHOES]
def check_echo(route,t,log,actions):
    f2=t['f2_at']
    echoed=[r for r in log if r['how'] in c.ECHOES]
    flare=[r for r in log if r['how']==40004]
    overload=[r for r in log if r['how']==33002]
    if route=='eye' and t['talents']>=4:
        assert flare and len(flare)==len(overload),("eruption",t['name'],len(flare),len(overload))
        assert [(r['t'],r['marked']) for r in flare]==[(r['t'],r['marked']) for r in overload]
        assert len([r for r in log if r['how']==1845])==sum(a['action']=='flare' for a in actions)
    else:assert not flare
    if not t['second']:
        assert not echoed and not f2
        return {'count':0,'sum':0.,'share_pct':0.}
    assert t['talents']==6 and f2 is not None
    checks=[a for a in actions if a['action']=='f2_check' and a['second']]
    assert len(checks)==1 and checks[0]['t']==f2
    old={40061:(2203,),40062:(33003,)} if route=='dawn' else {40063:tuple(c.WID.values()),40064:(33001,)}
    assert all(r['how'] in old and r['t']>=f2 for r in echoed)
    required=8 if route=='dawn' else 10
    sums=[]
    for code,originals in old.items():
        src=[r for r in log if r['how'] in originals and f2-4<=r['t']<f2 and r['in_'+route]]
        hits=[r for r in echoed if r['how']==code]
        assert len(src)==len(hits)==required,(route,code,[r['t'] for r in src],[r['t'] for r in hits])
        for first,copy in zip(src,hits):
            assert close(copy['amount'],.5*first['amount']),(first,copy)
            assert 4.-.000001<=copy['t']-first['t']<=4.+t['step']+.000001,(first,copy)
        sums.append(math.fsum(q['amount'] for q in hits))
    return dict(count=len(echoed), sum=math.fsum(sums))


opts={'dawn':dict(follow=True,exit_wait=.35,old_bird=True),'eye':dict(ring=True,repeat_qv=True)}
cases={k+suffix:dict(spec,buff=bool(suffix)) for suffix in ('','_buff') for k,spec in opts.items()}
runs = [(n,False) for n in range(7)] + [(6,True)]
windows = ['w10','w30','afterF']
dt = .01 if args.fine else .02
curve = []
counter = echoes = 0
for name,spec in cases.items():
    route=name.split('_')[0]
    series=[]
    for n,on in runs:
        t=c.replay(name,route,rank=n,step=dt,second=on,**spec)
        log=t.pop('ledger');actions=t.pop('actions')
        t['talents']=n
        t['variant']='t6_f2' if on else f't{n}'
        t['echo']=check_echo(route,t,log,actions)
        states=[{k:v for k,v in a.items() if k not in ('second','input')} for a in actions]
        if n==5: t5=t; original=packed(log); original_states=states
        if n==6:
            assert states==original_states,('changed actions or resources',name,t['variant'])
            assert packed(log)==original,('changed primary hits',name,t['variant'])
            assert close(t['native_total']-t5['native_total'],t['echo']['sum'])
        assert close(t['native_total'],math.fsum(r['amount'] for r in log))
        assert t['native_count']==len(log)
        t['delta']={}
        for key in windows:
            x=t[key]
            x['guns']=x['counts']['linear']+x['counts']['primary']
            assert x['hits']==sum(x['counts'].values())
            assert close(sum(x['damage'].values()),x['total'])
            assert x['guns']==x['shots']==x['precision']
            pct=100*(x['dps']/series[-1][key]['dps']-1) if series else 0.
            t['delta'][key]=pct
            curve.append(dict(case=name,variant=t['variant'],talents=n,f2=t['f2_at'],clock=key,
                              dps=round(x['dps'],4),gain_pct=round(pct,4),total=round(x['total'],4),
                              hits=x['hits'],guns=x['guns'],**{s:round(v,4) for s,v in x['sharePct'].items()}))
        counter+=len(log)
        echoes+=t['echo']['count']
        series.append(t)
    print(name, '30 s DPS', *(f"{t['variant']}={t['w30']['dps']:.1f}" for t in series),
          f"second F +{series[-1]['delta']['w30']:.3f}%", flush=True)
assert counter == 5383 and echoes == 72, (counter, echoes)
if args.csv:
    with args.csv.open('x', encoding='utf-8', newline='') as stream:
        out = csv.DictWriter(stream, fieldnames=curve[0])
        out.writeheader()
        out.writerows(curve)

# Compare the new run against the archived aggregate reference, independent of the time step.
with (HERE / 'reference.csv').open(encoding='utf-8', newline='') as stream:
    reference = list(csv.DictReader(stream))
assert len(curve) == len(reference) == 96
for row, ref in zip(curve, reference, strict=True):
    for key in ('case', 'variant', 'clock', 'hits', 'guns'):
        assert str(row[key]) == ref[key], (row['case'], row['variant'], key, row[key], ref[key])
    assert abs(row['dps'] - float(ref['dps'])) < .001, (row['case'], row['variant'], row['clock'], row['dps'], ref['dps'])
scratch.cleanup()
print('PASS', len(cases)*len(runs), 'rotations,', counter, 'credits,', echoes, 'echo hits,', len(curve), 'DPS windows')
