"""Offline checks for the published V40 renderer. No game, SDK or assets needed."""
from pathlib import Path
import argparse
import hashlib
import re
import runpy
import tempfile

HERE = Path(__file__).resolve().parent
HEADERS = HERE / 'include'
SHADERS = {
    'model.vert': '18e4f0ec468efd83e6c105b08ab6354931b7e98a0d6a755ff3de648d5071b816',
    'model.frag': 'a2189b47dd61150ea8daaf30d747fc6544a788bd5647aa5e100da61bf05f361a',
}


def require(test, msg):
    if not test:
        raise ValueError(msg)


def check_sources():
    allowed = {'route_clock28.h', 'model.vert.h', 'model.frag.h'}
    require((HERE.parent / 'ui/headers/route_clock28.h').is_file(), 'Missing UI route clock')
    pending = ['v40.h']
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen or name in allowed:
            continue
        require(name == Path(name).name and '\\' not in name, name)
        seen.add(name)
        code = (HEADERS / name).read_text('utf8')
        pending.extend(re.findall(r'^#include "([^"]+)"', code, re.MULTILINE))
    require({p.name for p in HEADERS.iterdir() if p.suffix in ('.h','.inc')} == seen, 'Header closure')
    for name, expected in SHADERS.items():
        data = (HERE / name).read_bytes().replace(b'\r\n', b'\n')
        require(hashlib.sha256(data).hexdigest() == expected, 'Modified reference shader ' + name)
    for name, columns in [('idle_motion', 12), ('studio20', 13)]:
        for suffix in range(3):
            rows = (HEADERS / f'{name}_{suffix}.inc').read_text('utf8').splitlines()
            require(len(rows) == 200, 'Truncated keyframe table')
            for row in rows:
                values = [int(x) for x in re.findall(r'-?\d+', row)]
                require(len(values) == columns * 7 and min(values) >= -32768 and max(values) < 32768,
                        'Unexpected quaternion and displacement data')
    print(f'PASS {len(seen)} renderer files, 1200 animation keys and both golden shader sources')


def check_build(args):
    build = runpy.run_path(str(HERE / 'build.py'))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'include'
        build['stage'](out, args.compiler, args.node_glslang)
        for name in SHADERS:
            header = (out / (name + '.h')).read_text('ascii')
            binary = (out / (name + '.spv')).read_bytes()
            require(header.endswith('={' + build['header'](binary) + '};\n'), name)
        try:
            build['stage'](out, args.compiler, args.node_glslang)
        except FileExistsError:
            print('PASS shader build, C array round trip and existing directory guard')
        else:
            raise RuntimeError('The compiler reused the output directory')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compile', action='store_true')
    tool = parser.add_mutually_exclusive_group()
    tool.add_argument('--compiler', default='glslangValidator')
    tool.add_argument('--node-glslang', type=Path)
    args = parser.parse_args()
    check_sources()
    if args.compile:
        check_build(args)
