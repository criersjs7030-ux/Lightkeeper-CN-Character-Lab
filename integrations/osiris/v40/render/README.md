# V40 renderer · time echo

[中文说明](README.zh-CN.md) · [Model builder](../model/) · [HUD](../ui/) · [Combat](../combat/)

The second **F** replays four seconds of attacks. Daybreak sends a curved gold blade from the reflection's sword to the target. Eye of Horus uses a gold tracer. The glow travels across the blade, with an amber bevel, fine feather filaments and small moving flecks. The hit flash waits for a separate combat receipt. The renderer has no damage or input authority.

These are the GLSL sources used by the lab's golden build, its pose and draw code, and a new explicit C interface for Windows Vulkan hosts. The public interface accepts a host-owned palette and draw state. It ships without a game client, loader, executable, private rig or test data. A host developer must connect the interface below. The V12 renderer targets a different material, binding layout and roster.

## Build and test from this directory

Use Python 3.11+, a Vulkan SDK with `glslangValidator` on PATH, and an x64 Visual Studio Developer PowerShell with C17 support. Pick a new build folder outside the checkout.

```powershell
$out = Join-Path $env:TEMP ("v40-" + [guid]::NewGuid())
python -I -B check.py --compile
python -I -B build.py $out
cl /nologo /utf-8 /std:c17 /O1 /DV40_HOST "/I$out" "/I$env:VULKAN_SDK\Include" "/Fo$out\test.obj" "/Fe$out\test.exe" test_pose.c
& "$out\test.exe"
```

Stop if a command fails. `check.py` alone verifies the include graph, CC0-derived motion key counts and reference shader hashes. For both Python commands you can use `--node-glslang PATH` with your local `@webgpu/glslang/dist/node-devel/glslang.js` instead of the SDK compiler. Generated SPIR-V and C arrays stay in your chosen output directory. The CPU test needs no GPU or model. On Linux and macOS run `cc -std=c17 -O1 test_pose.c -lm -o /tmp/v40-test && /tmp/v40-test` to exercise the portable pose code.

## Connect a local Vulkan host

1. Use the [V40 model builder](../model/build.py) and work from the practice profile next to `model_v8/` and `native16/`. The five files read by the renderer are `../model_v8/rig/{actor.dat,fire_mesh.dat}`, `../native16/hd/full8192.bin`, `../native16/hands/gloves.dat` and `../native16/suite23/studio20.dat`. Start the matching practice server and renderer with `H113_TALENTS40=1` and the same local `runtime/` clock directory.
2. Add the output folder to the C include path. Include [v40.h](include/v40.h) in one translation unit. Use one device and a serialized render thread. Call `v40_device(device, memoryProperties, getDeviceProcAddr)` once. Call `v40_pipeline(info, vs, fs)` during graphics pipeline creation and cache each returned `mpipe`. The stage identifiers are computed by `v40_shader_id(words, wordCount)` on your host's own SPIR-V. Unknown layouts pass through. The skin path requires five color attachments, a depth attachment and four storage-buffer bindings. The first is a 128-slot pose ring, the others hold tiled 8K texture data. Synchronize the GPU before reusing any in-flight slot.
3. Call `v40_frame(card, mode, rolePage, showcase, talent, relic, orbit, yawMilliDegrees, epoch)` once per frame. A null card reads `runtime/body16.slot` from the practice server. Alternatively pass a valid `Body16Snapshot` with separate active and selected ids. Use mode 90 in combat and 13 on the overview. Mark the current subpage and increment the epoch when re-entering the studio. The host owns UI selection and orbit input.
4. Use `c16begin(cb, contents)` at the start of a render pass. Before a local character draw, populate `mrec` with the current command buffer, graphics pipeline, buffers, offsets, index type, descriptor sets, pipeline layouts and dynamic offsets. Call `v40_draw(&state, pipe, palette, bytes, indexed, count, instances, first, baseVertex, firstInstance)`. Supply the host's current bound float palette, 6,340 bytes for the field and hand routes or 6,256 for shadows. Use null with zero bytes when absent. The pointer is borrowed for this call only. Draw the original batch when the result is false. Finish the pass with `c16finish(cb)` before ending it. The arm fallback requires a recent verified pair of first-person arm samples.
5. At shutdown wait for device idle, destroy each non-null cached `mpipe.replacement` pipeline once, then call `v40_shutdown()` before destroying the device.

## Timing and limits

- [samples40.h](include/samples40.h) keeps up to 560 local 68-joint poses. It samples at up to 128 Hz and declines to interpolate gaps over 125 ms. The four-second replay keeps the present camera. First-person rendering uses the matching shadow pose or a locally solved two-arm stance.
- [pose_echo40.h](include/pose_echo40.h) reads little-endian `runtime/pose40.bin` with a 16-byte clock, optional 24-byte hit receipt and optional 24-byte wave launch. Times use the local performance counter in seconds. [motion40.py](../combat/server/motion40.py) publishes this clock. Gesture, wing, Dawn and HUD signals use `gesture23.bin`, `wing23.bin`, `dawn23.bin` and `route28.bin`.
- The delayed body uses mode −40. The gold pass uses mode 40, a base instance of `4096 + slot` and 144 procedural quads. A late final impact can lose its gold flash at the four-second cutoff. Fast shots can share a visible flash if rendering stalls. Damage is accounted for independently.
- The integrated lab build was tested in an isolated CN range. The exported adapter has separate compile and CPU checks. This package has not been run end to end with a new third-party host.

The crossed-arm motion uses Quaternius's Universal Animation Library exported by KinemIQ under CC0. The lab retargeted and blended the motion and authored the entrance, crystal and reading gestures. The six `.inc` files are C initializer lists for these tracks. See the [V12 preview credits](../../../../profiles/h113/preview/) for original input details.
