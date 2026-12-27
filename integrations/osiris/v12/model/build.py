"""Stage the V12 presentation headers in a private copy of the loader sources."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import shutil
import struct
import tempfile


HERE = Path(__file__).resolve().parent
H113 = HERE.parents[3] / "profiles" / "h113"
PC = H113 / "lightkeeper"


def _module(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fire_mesh(path):
    """Match the layout checked by the renderer before it creates GPU buffers."""
    with path.open("rb") as source:
        header = source.read(16)
        if len(header) != 16:
            raise ValueError("Incomplete fire mesh header")
        magic, vertices, indices, reserved = struct.unpack("<4I", header)
        if (magic != 0x3852464D or reserved or not 24277 <= vertices <= 180000
                or not 90000 <= indices <= 800000 or indices % 3
                or path.stat().st_size != 16 + vertices * 48 + indices * 4):
            raise ValueError("Unexpected fire mesh geometry")
        source.seek(16 + 40 * vertices)
        skin = source.read(8 * vertices)
        if any(max(skin[j::8]) >= 68 for j in range(4, 8)):
            raise ValueError("Unknown fire mesh joint")
        if any(i >= vertices for i, in struct.iter_unpack("<I", source.read())):
            raise ValueError("Fire mesh index outside the vertex buffer")


def _draw(common):
    # Share the field, shadow and both levels of detail with the standalone
    # renderer. V12 uses the visible card to choose the preview and its camera.
    source = (PC / "mesh_draw.h").read_text("utf8")
    source, separator, _ = source.partition("// The host's preview sword")
    if not separator:
        raise ValueError("Expected the h113 overview camera before the field dispatcher")
    source = common.once(source, "static void m_overview(float *pose) {",
                         "static void m_overview(float *pose, bool crystal) {")
    source = common.once(source, "    h113_preview(pose, m_time());", """    float time = m_time();
    memset(pose, 0, 1024 * sizeof(float));
    idle_motion(pose, time);
    h113_idle(pose, time, crystal);""")
    return source + '#include "v12_view.h"\n'


def stage(target: Path, preview: Path, spirv_dir: Path | None = None):
    """Populate an existing loader/src. Keep the generated headers local."""
    target = Path(target).resolve(strict=True)
    preview = Path(preview).resolve(strict=True)
    if not target.is_dir() or target.is_relative_to(preview) or target.is_relative_to(HERE.parents[3]):
        raise ValueError("Use a separate loader source directory")
    common = _module("v12_lightkeeper", PC / "prepare.py")
    render = _module("v12_render", H113 / "render" / "build.py")
    fp = common.regions(render, preview / "rig")
    _fire_mesh(preview / "rig" / "fire_mesh.dat")
    with tempfile.TemporaryDirectory() as directory:
        dest = Path(directory)
        for name in ("model_device.h", "orbit_pose.h", "v12_view.h"):
            shutil.copyfile(HERE / name, dest / name)
        for name in ("idle_pose.h", "idle_motion.h"):
            shutil.copyfile(preview / "headers" / name, dest / name)
        for name in ("mesh_gpu.h", "fp_arms.h"):
            shutil.copyfile(PC / name, dest / name)
        shutil.copyfile(H113 / "presentation" / "idle.h", dest / "h113_idle.h")
        actor = (H113 / "render" / "actor.h").read_text("utf8")
        actor = common.once(actor, '"../presentation/idle.h"', '"h113_idle.h"')
        (dest / "actor.h").write_text(actor, encoding="utf8", newline="\n")
        model = (PC / "model_pass.h").read_text("utf8")
        model = common.once(model, '#include "owner.h"', '#include <stdio.h>')
        model = common.once(model, "    VkPipeline pipe;", "    VkPipeline pipe;\n    VkExtent2D ext;")
        (dest / "model_pass.h").write_text(model, encoding="utf8", newline="\n")
        (dest / "mesh_draw.h").write_text(_draw(common), encoding="utf8", newline="\n")
        (dest / "fp_regions.h").write_text(fp, encoding="ascii", newline="\n")
        common.shaders(dest, Path(spirv_dir) if spirv_dir is not None else None)
        for path in dest.iterdir():
            output = target / path.name
            if output.exists() or output.is_symlink():
                raise FileExistsError(output)
        for path in dest.iterdir():
            shutil.copyfile(path, target / path.name)
