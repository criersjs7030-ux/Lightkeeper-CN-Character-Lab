"""Build the two V40 portrait mip-0 files. Run in an x64 Visual Studio developer shell."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', type=Path)
    parser.add_argument('--image', type=Path, default=HERE.parents[1] / 'v12' / 'osiris_avatar.png')
    opt = parser.parse_args()
    home = Path(os.path.abspath(opt.profile))
    if home.name != 'play_avatar16' or home.resolve(strict=True) != home or os.name != 'nt':
        raise ValueError('Expected an independent Windows play_avatar16 directory')
    names = {'avatar148.bc7': 21904, 'avatar60.bc7': 3600}
    for name in names:
        if (home/name).exists() or (home/name).is_symlink():
            raise FileExistsError(name)
    with tempfile.TemporaryDirectory(dir=home) as stage:
        tmp = Path(stage)
        shutil.copyfile(opt.image, tmp/'osiris_avatar.png')
        subprocess.run(['cl','/nologo','/std:c++17','/EHsc','/O2','/W4',str(HERE/'portrait.cpp'),
                        '/link','/incremental:no','windowscodecs.lib','ole32.lib',
                        'd3d11.lib','d3dcompiler.lib'], cwd=tmp, check=True)
        subprocess.run([str(tmp/'portrait.exe')], cwd=tmp, check=True)
        for name, size in names.items():
            if (tmp/name).stat().st_size != size:
                raise ValueError(name)
        for name in names:
            (tmp/name).rename(home/name)


if __name__ == '__main__':
    main()
