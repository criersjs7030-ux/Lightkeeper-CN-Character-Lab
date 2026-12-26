"""Stage an opt-in h113 source build of the Project Lightkeeper PC renderer."""
import argparse
import importlib.util
import shutil
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RENDER = HERE.parent / "render"
UPSTREAM = "7c5bd1898d095dcb9ac17c75a05afdc2039a0f81"


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"Expected loader {UPSTREAM} near {old[:64]!r}")
    return src.replace(old, new)


def device(src):
    anchor = "static PFN_vkGetDeviceProcAddr p_gdpa;"
    src = once(src, anchor, anchor + '\n#include "h113/device.h"')
    src = once(src, "g_pd = pd; g_dev = *out;", "g_pd = pd; g_dev = *out; h113_device();")
    anchor = "long n = InterlockedIncrement(&g_presents);"
    return once(src, anchor, "h113_present();\n    " + anchor)


def follow(src):
    # Use the existing renderer's command recording and mapped uniform buffers.
    # Keep unrelated image, queue and frame dump behavior at the upstream defaults.
    def before(key, line):
        nonlocal src
        src = once(src, key, line + "\n" + key)

    src = once(src, "    X(CmdDraw) X(CmdDrawIndexed)",
               "    X(CmdBindVertexBuffers) X(CmdBindIndexBuffer) X(CmdDraw) X(CmdDrawIndexed)")
    before("static SYSV VkResult h_CreateImage(", '#include "h113/model_pass.h"')
    before("    SET(g_modules, *out, yes);", "    if (h113_enabled()) m_module(*out,ci);")
    before("        SET(g_pipes, out[i], yes);", "        if (h113_enabled()) m_pipeline(d,out[i],ci+i);")
    before("    NEXT(UpdateDescriptorSets,", "    if (h113_enabled()) m_update(n,w);")
    before("    NEXT(CmdBindPipeline, cb, p, pipe);",
           "    if (h113_enabled() && p==VK_PIPELINE_BIND_POINT_GRAPHICS) { m_cb(cb); mr.pipe=pipe; }")
    before("    NEXT(CmdBindDescriptorSets, cb, p, l, first, n, sets, nd, dyn);",
           "    if (h113_enabled() && p==VK_PIPELINE_BIND_POINT_GRAPHICS) m_sets(cb,l,first,n,sets,nd,dyn);")
    src = once(src, "if (!replaced(cb)) NEXT(CmdDrawIndexed,",
               "if (!replaced(cb) && !m_draw(cb,n,i,f,o,fi)) NEXT(CmdDrawIndexed,")
    src = once(src, "if (!replaced(cb)) NEXT(CmdDraw,",
               "if (!replaced(cb) && !m_overview_fx(cb,v,false)) NEXT(CmdDraw,")
    for start, end in (("if (g_fsr3) { buffer_info", "if (g_fsr3 || h113_enabled()) { buffer_info"),
                       ("if (r == VK_SUCCESS && g_fsr3) { mapped_info",
                        "if (r == VK_SUCCESS && (g_fsr3 || h113_enabled())) { mapped_info"),
                       ("if (g_fsr3) { mapped_info", "if (g_fsr3 || h113_enabled()) { mapped_info")):
        src = once(src, start, end)
    return once(src, "if ((!g_frame_dump_n && !g_fsr3) || !fn) return fn;", """if (!fn) return fn;
    if (!g_frame_dump_n && !g_fsr3) {
        if (!h113_enabled()) return fn;
        static const char *const names[] = {
            "vkCreateShaderModule","vkCreateGraphicsPipelines","vkUpdateDescriptorSets",
            "vkCmdBindPipeline","vkCmdBindDescriptorSets","vkCmdBindVertexBuffers",
            "vkCmdBindIndexBuffer","vkCmdDrawIndexed","vkCmdDraw","vkBindBufferMemory",
            "vkBindBufferMemory2","vkBindBufferMemory2KHR","vkMapMemory","vkUnmapMemory"
        };
        bool needed=false;
        for (size_t k=0;k<sizeof names/sizeof *names;++k)
            if (!strcmp(name,names[k])) { needed=true; break; }
        if (!needed) return fn;
    }""")


def regions(render, rig):
    vertices, indices, _ = render.load_rig(rig)
    # The first-person pass uses triangles fully weighted to either limb group.
    limits = ({49,52,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64,61,
               22,21,25,55,2,23,7,51,47,9,43,1,19,50,31,15,34,54,57},
              {5,20,39,48,4,41,11,28,60,65,33})
    runs, totals = [], []
    for group in limits:
        used = [all(j in group or w == 0 for j, w in zip(row[8:16], row[16:24]))
                for row in render.VERTEX.iter_unpack(vertices)]
        first, count = None, 0
        for tri, (a, b, c) in enumerate(struct.iter_unpack("<3I", indices)):
            if used[a] and used[b] and used[c]:
                if first is None:
                    first = tri * 3
                count += 3
            elif first is not None:
                runs.append((first, tri * 3 - first))
                first = None
        if first is not None:
            runs.append((first, len(indices)//4 - first))
        totals.append(count)
    if totals != [40740, 13068]:
        raise ValueError(f"Unexpected first person index counts {totals}")
    return ("enum { FP_INDEX_COUNT=%d, FP_LEG_COUNT=%d };\n" % tuple(totals)
            + "static const unsigned fp_runs[][2]={\n"
            + "".join("    {%d,%d},\n" % run for run in runs) + "};\n")


def shaders(target, spirv):
    with tempfile.TemporaryDirectory() as tmp:
        if not spirv:
            spirv = Path(tmp)
            subprocess.run([sys.executable, "-I", "-B", str(RENDER / "build.py"),
                            str(spirv), "--spirv"], check=True)
        for stage in ("vert", "frag"):
            name = "model." + stage
            data = (spirv / (name + ".spv")).read_bytes()
            if data[:4] != b"\x03\x02\x23\x07" or len(data) % 4:
                raise ValueError("Expected SPIR-V from render/build.py")
            words = [str(n) for n, in struct.iter_unpack("<I", data)]
            lines = [",".join(words[i:i+16]) for i in range(0, len(words), 16)]
            (target / (name + ".h")).write_text(
                "static const uint32_t model_" + stage + "[]={\n" + ",\n".join(lines) + "\n};\n", "ascii")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--loader", type=Path, required=True, help="clean upstream loader directory")
    p.add_argument("--preview", type=Path, required=True, help="local output from preview/build.py")
    p.add_argument("--out", type=Path, required=True, help="a new folder outside both input directories")
    p.add_argument("--spirv-dir", type=Path, help="use your own locally compiled model.vert.spv and model.frag.spv")
    args = p.parse_args()
    base = args.loader.resolve(strict=True)
    preview = args.preview.resolve(strict=True)
    out = args.out.resolve()
    if out.exists() or any(out.is_relative_to(path) for path in (base, preview, HERE.parents[2])):
        p.error("Use a fresh directory outside the loader, preview and repository")
    if not (base / "CMakeLists.txt").is_file():
        p.error("--loader must refer to the upstream loader directory")
    spec = importlib.util.spec_from_file_location("h113_render", RENDER / "build.py")
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)
    fp = regions(render, preview / "rig")
    if not (preview / "rig/fire_mesh.dat").is_file():
        p.error("Rebuild your rig to generate the solar mesh")
    edits = {name: fn((base / "src" / name).read_text("utf8"))
             for name, fn in (("vulkan.c", device), ("vk_follow.c", follow))}
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp) / "loader"
        root.mkdir()
        shutil.copy2(base / "CMakeLists.txt", root)
        for directory in ("src", "fsr3", "tests", "shaders"):
            shutil.copytree(base / directory, root / directory)
        for name, code in edits.items():
            (root / "src" / name).write_text(code, encoding="utf8", newline="\n")
        target = root / "src/h113"
        target.mkdir()
        for name in ("owner.h", "device.h", "mesh_gpu.h", "model_pass.h", "mesh_draw.h", "fp_arms.h"):
            shutil.copyfile(HERE / name, target / name)
        for name in ("idle_pose.h", "idle_motion.h"):
            shutil.copyfile(preview / "headers" / name, target / name)
        (root / "src/presentation").mkdir()
        shutil.copyfile(RENDER / "actor.h", target / "actor.h")
        shutil.copyfile(HERE.parent / "presentation/idle.h", root / "src/presentation/idle.h")
        (target / "fp_regions.h").write_text(fp, "ascii")
        shaders(target, args.spirv_dir)
        root.rename(out)
    print("Ready for an isolated CMake build in", out)


if __name__ == "__main__":
    main()
