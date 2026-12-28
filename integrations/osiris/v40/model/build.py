"""Build the three V40 geometry and texture files from a local V12 preview."""
import argparse
from hashlib import sha256, file_digest
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RIG = ('actor.dat', 'fire_mesh.dat', 'atlas.rgba', 'emission.rgba', 'normal.rgba')
NEW = ('native16/hd/full8192.bin', 'native16/hands/gloves.dat', 'native16/suite23/studio20.dat')
FILES = ['model_v8/rig/' + name for name in RIG] + list(NEW)
TEXTURES = ('atlas.png', 'normal.png', 'emission.png', 'ao.png')
REFERENCE = '272a7a4ec84980c4ef8925b67f4901bef517d5c7d3ae578583cb6edaf751774f'
REFERENCE_OUTPUT = ('dcc2aa74a916e65960cf5d70f287df69d6497ad0b20ee05aec547f8fd0490326',
                    '97082dfa609cc3c303ef404f00e8195412a229df8a879e29859b931696608efb',
                    '7fc624a9d6e1e06a8250b8abebca6dc5eecc939bac844a395425d3bc36530c17')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def require(test, msg):
    if not test:
        raise ValueError(msg)


def check_rig(rig):
    data = (rig / 'actor.dat').read_bytes()
    require(len(data) == 2007020 and struct.unpack_from('<4I', data) ==
            (0x38534F4D, 24277, 113319, 68), 'Expected a V12 actor')
    for offset in range(16, 16+24277*64, 64):
        require(max(data[offset+32:offset+40]) < 68 and sum(data[offset+40:offset+48]) == 255,
                'Unexpected rig weights')
    require(max(struct.unpack_from('<113319I', data, 16+24277*64)) < 24277,
            'Out-of-range actor index')
    fire = (rig / 'fire_mesh.dat').read_bytes()
    tag, nv, ni, padding = struct.unpack_from('<4I', fire)
    require(tag == 0x3852464D and padding == 0 and 24277 <= nv <= 180000
            and 90000 <= ni <= 800000 and ni % 3 == 0 and len(fire) == 16 + 48*nv + 4*ni,
            'Unexpected fire mesh')
    require(max(struct.unpack_from('<%dI' % ni, fire, 16+48*nv)) < nv, 'Invalid fire index')
    for name in RIG[2:]:
        require((rig / name).stat().st_size == 2048**2 * 4, name)
    return sha256(data).hexdigest()


def verify(root):
    actor = check_rig(root / 'model_v8/rig')
    for idx, (name, size) in enumerate(zip(NEW, (310712196, 2671964, 5501048))):
        path = root / name
        require(path.stat().st_size == size, name)
        actual = digest(path)
        print(name, actual)
        if idx == 0:
            require(actual == REFERENCE_OUTPUT[0], 'Expected the matching #2 texture pack')
            continue
        data = path.read_bytes()
        if idx == 1:
            require(struct.unpack_from('<4s4I', data) == (b'FP17', 32631, 87792, 13068, 45030),
                    'Unexpected glove mesh')
            offset, nv, ni = 20, 32631, 145890
        else:
            require(struct.unpack_from('<4I', data) == (0x30443253, 65761, 323082, 68),
                    'Unexpected studio mesh')
            offset, nv, ni = 16, 65761, 323082
        require(max(struct.unpack_from('<%dI' % ni, data, offset+nv*64)) < nv, name)
        for n in range(offset, offset+nv*64, 64):
            require(max(data[n+32:n+40]) < 68 and sum(data[n+40:n+48]) == 255, name)
        if actor == REFERENCE and actual != REFERENCE_OUTPUT[idx]:
            print('Note: reference topology matches, but floating point results differ from the lab.')


def build(preview, textures, root, blender):
    compiler = shutil.which('cl.exe')
    require(compiler, 'Open an x64 Visual Studio developer shell')
    require(blender.is_file(), 'Missing Blender executable')
    rig = preview / 'rig'
    check_rig(rig)
    textures = [str((textures / name).resolve(strict=True)) for name in TEXTURES]
    for name in FILES:
        dst = root / name
        require(dst == dst.resolve() and not dst.exists() and not dst.is_symlink(),
                f'Use a fresh standalone output directory. Cannot write {dst}')
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix='bake-') as tmp:
        temp = Path(tmp)
        runenv = dict(os.environ, TMP=tmp, TEMP=tmp, OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        def run(*args):
            subprocess.run(list(args), check=True, cwd=tmp, env=runenv)
        for name in FILES:
            (temp / name).parent.mkdir(parents=True, exist_ok=True)
        for name in RIG:
            shutil.copyfile(rig / name, temp / 'model_v8/rig' / name)
        actor = temp / 'model_v8/rig/actor.dat'
        run(sys.executable, '-I', '-B', HERE/'gloves.py', actor)
        run(blender, '--background', '--factory-startup', '--disable-autoexec', '-noaudio',
            '--python-exit-code', '1', '--python', HERE / 'studio.py', '--', actor)
        run(compiler, '/nologo', '/std:c++17', '/EHsc', '/O2', '/W4', HERE/'atlas.cpp',
            '/link', '/incremental:no', 'windowscodecs.lib', 'ole32.lib')
        run(temp/'atlas.exe', *textures)
        for name in NEW:
            (temp / Path(name).name).rename(temp / name)
        verify(temp)
        for name in FILES:
            dst = root / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            require(dst.resolve() == dst, 'Output redirection is unsupported')
            with (temp/name).open('rb') as src, dst.open('xb') as out:
                shutil.copyfileobj(src, out)
    verify(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', type=Path, help='V12 preview directory')
    parser.add_argument('--textures', type=Path, help='Override the source PNG directory')
    parser.add_argument('--output', type=Path, required=True, help='Private local/roster113 directory')
    parser.add_argument('--blender', type=Path, help='Path to blender.exe')
    parser.add_argument('--check', action='store_true', help='Only verify the local output')
    opts = parser.parse_args()
    root = Path(os.path.abspath(opts.output))
    if opts.check:
        verify(root)
        return
    if opts.blender is None or opts.preview is None:
        parser.error('Supply --preview and --blender for a new build')
    preview = opts.preview.resolve(strict=True)
    require(not root.resolve().is_relative_to(preview) and not preview.is_relative_to(root.resolve()),
            'Keep the preview separate from the V40 build')
    build(preview, opts.textures or preview / 'source', root, opts.blender.resolve(strict=True))


if __name__ == '__main__':
    main()
