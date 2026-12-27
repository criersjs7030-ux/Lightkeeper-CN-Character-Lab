# Run Osiris locally

> [Osiris V12](../../../integrations/osiris/v12) · [中文版](../../../integrations/osiris/v12/README.zh-CN.md) — Build this preview first, then return to V12 for the in-game setup.

This viewer plays the 12-second idle on the locally converted model. It does not need a game install, a server or Unity. The [practice profile](../roster) and [optional game renderer](../lightkeeper) are separate steps if you want to play.

## Get the two inputs

1. Download the original **#2** package from [Virtue3d's Osiris page, VRCMods item 8464](https://vrcmods.com/item?id=8464). The page credits Bungie. Choose the original 65.6 MB download. Other revisions and the auto-fixed package have different contents. Save it as `osiris.unitypackage`.
2. Download [KinemIQ's GLB archive v1.0](https://github.com/Kinemiq/free-game-animations/releases/download/v1.0/KinemIQ_Free_Animations_CC0_GLB.zip). Keep both files intact. This project uses two [CC0 clips from Quaternius, converted by KinemIQ](https://github.com/Kinemiq/free-game-animations), `Idle_relaxed` for breathing and `Idle_talking` for the left arm. The script reads joint tracks only.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Original #2 | 68,735,497 | `98835939208c6f5c124d3e01db50fb73161ab780142aa5a8db4e1c06b037c925` |
| GLB zip | 2,224,141 | `64ca5ab4a92c9da079c5e88ca509391b0a58a24ccf2a1307b16e2f0fc6b23ffc` |

## Build and open the viewer

The tested tools are Windows x64, Python 3.12, Blender 4.5 LTS, Visual Studio 2022 with the C++ desktop workload and an OpenGL 4.3 GPU. Open the **x64 Native Tools Command Prompt** in the repository root. Put the two downloads one directory above the checkout. Use a new output folder. If Blender is missing from PATH, replace `blender` below with its full executable path.

~~~bat
py -3.12 -m venv ..\osiris-env
call ..\osiris-env\Scripts\activate.bat
python -m pip install -r profiles/h113/preview/requirements.txt
python -B profiles/h113/preview/build.py --blender blender --package "../osiris.unitypackage" --motion "../KinemIQ_Free_Animations_CC0_GLB.zip" --out "../OsirisPreview"
python -B profiles/h113/preview/view.py "../OsirisPreview"
~~~

Drag to rotate, scroll to zoom, press **Space** to pause, **S** to inspect the Solar material and **R** to reset. The Solar key is a material preview only. Cast the Super in the practice profile for combat and movement. The standalone display uses its own camera, background and tone mapping.

To check six views offscreen and save a new contact sheet locally, use this command. It checks the GPU output, character coverage and the loop boundary.

~~~bat
python -B profiles/h113/preview/view.py "../OsirisPreview" --check "../check.png"
~~~

## What the build produces

- [model_build](../model_build) checks the archive, loads the FBX in background Blender and creates the editable scene, skinned mesh and textures. Standalone alignment uses the model's own skeleton. For the same alignment as the CN test, optionally add `--reference` with the matching local static pose described in that guide.
- [motion.py](motion.py) reconstructs the arm and upper-body movement with joint lengths from your new rig. It writes `headers/idle_pose.h` and `headers/idle_motion.h`. The feet stay planted as the left palm turns upward. The [pose and shader code](../presentation) handles the collar, waving feathers and 144 fragments.
- [bake.c](bake.c) evaluates the [C adapter](../render/actor.h) at 60 Hz. It checks 721 samples including the loop boundary and saves 720 frames to `idle60.bin` through the builder. To rebuild motion after an edit, replace `--package "../osiris.unitypackage"` with `--reuse-rig` and keep the same `--out` and `--motion`.
- Keep the build directory local. Only the source is part of the repository. The creator's original package, textures, derived meshes, animation archives, loader binaries, game files and player data are excluded.
