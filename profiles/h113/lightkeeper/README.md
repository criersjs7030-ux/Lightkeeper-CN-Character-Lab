# Optional Osiris model for the Lightkeeper PC renderer

> [Osiris V12](../../../integrations/osiris/v12) · [中文版](../../../integrations/osiris/v12/README.zh-CN.md) — For the portrait, switching and progression, follow the V12 guide. This page covers the earlier standalone experiment.

Build this in a separate workspace for the h113 test profile. The [standalone preview](../preview) lets you check the model without starting the game. This extra step adds model drawing to a local PC loader. It does not add portraits, rewrite the CN character tables or supply an entire roster interface.

Use the [Lightkeeper PC loader at 7c5bd18](https://github.com/KIexster/Project-Lightkeeper/tree/7c5bd1898d095dcb9ac17c75a05afdc2039a0f81/loader). This is the graphics source revision. The Python practice server still uses the [separate revision specified in the lab instructions](../../../README.md). Keep both checkouts intact.

## Build a second executable

On Windows x64 use a Visual Studio x64 developer shell with Clang, CMake 3.25+, Ninja, Python 3.10+ and the Vulkan SDK, including glslangValidator. First finish the [preview build](../preview/build.py) with the local model and motion inputs. Use a new destination outside both source trees. Run these PowerShell commands from this directory, adjusting the sample paths to your own checkout and output.

~~~powershell
$loader = 'D:\Source\Project-Lightkeeper\loader'
$preview = 'D:\Work\OsirisPreview'
$source = 'D:\Work\OsirisPC\loader'
$build = 'D:\Work\OsirisPC\build'
$profile = 'D:\Lab\local\h113\practice'

python -I -B prepare.py --loader $loader --preview $preview --out $source
cmake -S $source -B $build -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_ASM_COMPILER=clang -DCMAKE_CXX_COMPILER=NOTFOUND -DCMAKE_BUILD_TYPE=Release
cmake --build $build --target drloader
~~~

Use the prepared h113 directory containing run.py for `$profile`. The example path is a placeholder. Stop if a command fails. If you previously compiled the two [Vulkan shaders](../render) yourself, `--spirv-dir` accepts a directory containing model.vert.spv and model.frag.spv instead of running glslangValidator again.

This minimal CMake configuration disables optional FSR3. A clean build was tested with Clang 19 through Zig, the MSVC linker, Ninja and locally compiled SPIR-V. The in-game test used a separate build with FSR3 available. Both use the same model code.

The script validates the mesh, computes first-person index ranges and adds source to a new copy of the loader. It reads the locally generated idle headers. The build directory therefore includes derived data from your local inputs. Keep it private.

## Install in the separate profile

Use a fresh prepared profile. Keep the normal loader and main game folder unchanged.

~~~powershell
$exe = Join-Path $profile 'drloader-h113.exe'
$rig = Join-Path $profile 'rig'
if ((Test-Path -LiteralPath $exe) -or (Test-Path -LiteralPath $rig)) {
    throw 'Use a fresh profile or move the previous optional build to a backup first.'
}
New-Item -ItemType Directory -Path $rig | Out-Null
foreach ($name in 'actor.dat','fire_mesh.dat','atlas.rgba','normal.rgba','emission.rgba') {
    Copy-Item -LiteralPath (Join-Path $preview "rig\$name") -Destination $rig -ErrorAction Stop
}
Copy-Item -LiteralPath (Join-Path $build 'drloader.exe') -Destination $exe -ErrorAction Stop
Set-Location -LiteralPath $profile
python -I -B run.py --range113 --graphics113
~~~

The launcher opts into the second executable and sets `DRGATE_H113_RENDER=1` for that process. The renderer uses the custom mesh only while the current profile's `runtime/portrait.owner` contains `h113`. Other identifiers, including `h104`, leave the original actor visible. For a baseline launch remove `--graphics113` and keep the same save and other options.

Choose the [roster variant](../roster) if you intend to switch characters. It updates this marker on deployment. The original h113 practice launcher sets a fixed h113 marker for its single-character session.

## What to check

1. In the practice range, switch to third person. Look for `h113 renderer owner 113`, `h113 ready` and `h113 model pass 39021` in the loader log. In first person check the gloves and sleeves.
2. If the host exposes the matching overview, look for `h113 model pass 15762`. A twelve-second idle uses the generated hand and neck pose, waving feathers and crystal. The camera assumes a 16:9 overview.
3. Try Daybreak in third person to inspect the solar material and lower robe. As the camera pulls back, some CN builds switch from the 39,021-index body to a 27,153-index version. The second body uses a different joint order. Both the visible actor and its Solar layer use the matching palette. Check for `h113 solar` with `part=39021` or `part=27153` and a nonzero index count. Damage and skill timing come from the server.
4. With the optional roster profile, switch back to Tan and check that the marker changes. A fresh launch without the graphics option always selects the standard loader.

## Scope and limitations

The code uses the open-source loader's existing Vulkan command recording and mapped uniform buffers. A draw must match the known CN mesh, shader pipeline and vertex layout. A different client revision can produce no match. The matched actor is identified by the profile marker and draw signatures, so multiple copies of the same actor on screen cannot be distinguished reliably. The dedicated single-character test is the baseline.

The model adapter has no custom UI, preview selection tracker, camera controls, private save integration or alternate combat animations. Entry effects and first-person transitions can still show parts of the host character. The reference idle is independent of the client's menu animation. Test this experimental build separately before adding optional roster changes.

After updating the renderer source, generate a fresh loader directory, rebuild and install the resulting executable in a separate practice profile. The camera-distance fix reuses the original local mesh, texture and animation outputs.
