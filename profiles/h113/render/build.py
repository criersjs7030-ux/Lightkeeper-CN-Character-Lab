"""Expand the h113 model shaders and validate local model_build outputs."""
import argparse
import math
from pathlib import Path
import struct
import subprocess


HERE = Path(__file__).resolve().parent
VERTEX = struct.Struct("<8f8B8B4f")
HEADER = struct.Struct("<4I")
EXPECTED = (0x38534F4D, 24277, 113319, 68)
LAYERS = ("atlas.rgba", "emission.rgba", "normal.rgba")
INCLUDES = {"vert": ("feather.glsl", "crystal.vert.glsl"),
            "frag": ("crystal.frag.glsl",)}


def shader(stage, api="vulkan"):
    """Return standalone GLSL using the same presentation functions for both APIs."""
    if stage not in INCLUDES or api not in ("vulkan", "opengl"):
        raise ValueError("Expected vert or frag and vulkan or opengl")
    source = (HERE / ("model." + stage)).read_text(encoding="utf8")
    for name in INCLUDES[stage]:
        marker = f'#include "../presentation/{name}"\n'
        if source.count(marker) != 1:
            raise ValueError(f"Missing or repeated shader include {name}")
        piece = (HERE.parent / "presentation" / name).read_text(encoding="utf8")
        source = source.replace(marker, piece.rstrip("\n") + "\n")
    if api == "opengl":
        source = source.replace("#version 450", "#version 430 core")
        source = source.replace("layout(set=0,", "layout(")
        if stage == "vert":
            # gl_InstanceID excludes the first instance in desktop OpenGL.
            source = source.replace("#version 430 core", "#version 430 core\nuniform int firstInstance;")
            source = source.replace("gl_InstanceIndex", "(gl_InstanceID + firstInstance)")
            source = source.replace("gl_VertexIndex", "gl_VertexID")
            # Both the crystal and the indexed model go through this conversion.
            source = source.replace("void main()", "void modelMain()")
            source += """
void main(){
    modelMain();
    gl_Position.y = -gl_Position.y;
    gl_Position.z = 2.0 * gl_Position.z - gl_Position.w;
}
"""
    return source


def _read_exact(path, size):
    with path.open("rb") as f:
        data = f.read(size + 1)
    if len(data) != size:
        raise ValueError(f"{path.name} must be exactly {size} bytes")
    return data


def _mesh(data):
    if len(data) < HEADER.size or HEADER.unpack_from(data) != EXPECTED:
        raise ValueError("Unsupported actor.dat layout or topology")
    _, nv, ni, bones = EXPECTED
    start = HEADER.size + VERTEX.size * nv
    if len(data) != start + 4 * ni:
        raise ValueError("Unexpected mesh length")
    vertices, indices = data[HEADER.size:start], data[start:]
    for i, row in enumerate(VERTEX.iter_unpack(vertices)):
        if max(row[8:16]) >= bones or sum(row[16:24]) != 255:
            raise ValueError(f"Invalid joints or weights on vertex {i}")
        if not all(map(math.isfinite, row[:8] + row[24:])):
            raise ValueError(f"Non-finite attribute on vertex {i}")
    if any(k >= nv for k, in struct.iter_unpack("<I", indices)):
        raise ValueError("Index outside the model vertex buffer")
    return vertices, indices


def load_rig(path):
    """Load a locally converted rig directory. Return VBO, IBO, texture SSBO bytes."""
    path = Path(path)
    _, nv, ni, _ = EXPECTED
    mesh_bytes = HEADER.size + VERTEX.size * nv + 4 * ni
    vertices, indices = _mesh(_read_exact(path / "actor.dat", mesh_bytes))
    textures = b"".join(_read_exact(path / name, 2048 * 2048 * 4) for name in LAYERS)
    return vertices, indices, textures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="local directory for expanded shaders")
    parser.add_argument("--rig", type=Path, help="also check actor.dat and all three textures")
    parser.add_argument("--api", choices=("vulkan", "opengl"), default="vulkan")
    parser.add_argument("--spirv", action="store_true", help="compile Vulkan GLSL with glslangValidator")
    args = parser.parse_args()
    if args.spirv and args.api != "vulkan":
        parser.error("--spirv requires --api vulkan")
    if args.output.resolve() == HERE:
        parser.error("Choose an output folder separate from the shader sources")
    if args.rig:
        v, i, t = load_rig(args.rig)
        print(f"Validated {len(v)//64} vertices, {len(i)//3//4} triangles and {len(t)//1048576} MiB of textures")
    args.output.mkdir(parents=True, exist_ok=True)
    for stage in INCLUDES:
        out = args.output / ("model." + stage)
        out.write_text(shader(stage, args.api), encoding="utf8", newline="\n")
        if args.spirv:
            subprocess.run(["glslangValidator", "-V", str(out), "-o", str(out) + ".spv"], check=True)
        print(out)


if __name__ == "__main__":
    main()
