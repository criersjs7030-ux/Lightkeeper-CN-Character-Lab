"""Compile the two V40 shader stages and stage headers in a new directory."""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
NODE = """
const fs = require('fs');
const [modulePath, src, stage, dst] = process.argv.slice(1);
const words = require(modulePath)().compileGLSL(fs.readFileSync(src, 'utf8'), stage);
const bytes = Buffer.alloc(4 * words.length);
words.forEach((word, index) => bytes.writeUInt32LE(word, 4 * index));
fs.writeFileSync(dst, bytes);
"""


def header(binary):
    words = struct.unpack(f'<{len(binary)//4}I', binary)
    if len(words) < 5 or words[0] != 0x07230203 or not words[3]:
        raise ValueError('Missing or invalid SPIR-V')
    return ','.join(map(str, words))


def stage(destination, compiler='glslangValidator', node_glslang=None):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('Choose a new directory for the renderer headers')
    destination = destination.resolve()
    clock = HERE.parent / 'ui/headers/route_clock28.h'
    if not clock.is_file():
        raise FileNotFoundError('Keep the sibling V40 ui/headers/ directory when staging')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        out = Path(work) / 'include'
        shutil.copytree(HERE / 'include', out)
        shutil.copyfile(clock, out / clock.name)
        for name, kind in [('model.vert', 'vertex'), ('model.frag', 'fragment')]:
            src, dst = HERE / name, out / (name + '.spv')
            if node_glslang:
                subprocess.run(['node', '-e', NODE, node_glslang.resolve(strict=True),
                                src, kind, dst], check=True)
            else:
                subprocess.run([compiler, '-V', str(src), '-o', str(dst)], check=True)
            words = header(dst.read_bytes())
            code = 'static const uint32_t ' + name.replace('.', '_') + '[]={' + words + '};\n'
            (out / (name + '.h')).write_text(code, encoding='ascii', newline='\n')
            print(f'{name} compiled to {dst.stat().st_size // 4} SPIR-V words')
        out.rename(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    tool = parser.add_mutually_exclusive_group()
    tool.add_argument('--compiler', default='glslangValidator')
    tool.add_argument('--node-glslang', type=Path,
                      help='Path to a local @webgpu/glslang dist/node-devel/glslang.js')
    args = parser.parse_args()
    stage(args.destination, args.compiler, args.node_glslang)
