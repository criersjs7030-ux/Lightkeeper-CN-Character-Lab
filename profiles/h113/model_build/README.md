# Build the Osiris model locally

This step produces an editable Blender scene, skinned meshes and textures for the [h113 presentation code](../presentation). A standalone build only needs the avatar package and the tools below. It works offline after you have the inputs.

## Prepare the inputs

1. Obtain the original **second Unity package** for [Osiris, The Phoenix on VRCMods, item 8464](https://vrcmods.com/item?id=8464). Virtue3d posted the package and credits Bungie for the assets. Leave the archive intact. You can rename it to `osiris.unitypackage`.
2. Install Blender 4.5 LTS with its bundled FBX importer, Python, NumPy and OpenImageIO. The converter uses Blender in background mode. Unity and VRChat are unnecessary.
3. Install NumPy in the separate Python environment that runs `build.py`. The tested configuration is 64-bit Windows, Python 3.12.14, NumPy 2.3.5 and Blender 4.5.14. Allow at least 300 MB of free disk space for the output.

The accepted package is 68,735,497 bytes with SHA-256 `98835939208c6f5c124d3e01db50fb73161ab780142aa5a8db4e1c06b037c925`. The exact revision matters because the feather and garment regions depend on vertex order.

## Build

Run from the repository root. Point `--package` at your local package. Choose a **new** output directory outside the checkout. Replace the executable name with a full path if Blender is absent from your PATH.

```sh
python -m pip install numpy==2.3.5
python -B profiles/h113/model_build/build.py --package "../osiris.unitypackage" --blender "blender" --out "../osiris-build"
```

The script reads five assets and selected metadata by GUID. It never executes package scripts. Blender imports the FBX, checks the hierarchy and skin, packs the textures, saves the scene and reopens it for verification. The converter then builds the two meshes and writes `build.json` on success. To retry a failed conversion, choose a fresh directory.

Open `../osiris-build/Osiris_H113.blend` to inspect the geometry. It starts in a T-pose with approximate Blender materials. The preview renderer uses the separate files under `rig/` for posing and lighting. Keep generated files local. No step here modifies a game installation or save.

## Two alignment options

- **Standalone**, the default, derives a neutral pose from the FBX. The arms, fingers, shoulders and feet may move differently from the reference build. Use this option if you only have the public avatar.
- **Reference** uses a static alignment from another character. If you already have the decoded `n_sjureido_female_lv1.anim` clip, append `--reference "../n_sjureido_female_lv1.anim"` to the command above and select a new output path. The tool recognizes the 21,616-byte clip with SHA-256 `f8eefde10a78ebba29fb02062cafc3583668dc4297e350faa91f008e8dc76f65`. It reads only constant tracks and checks the 104 shared joints. This is an estimate of a neutral pose. No original Osiris game rig was available.

The default uses the same palette and mesh layout as the reference. Keep motion and mesh files from the same build together. The converter rebuilds the avatar assets. The game-specific roster, live renderer integration, base idle motion and client are outside this step.

## Outputs

| Path | Purpose |
| --- | --- |
| `Osiris_H113.blend` | Editable scene with 92 original bones and 51 helpers. The original skin weights and blink morph remain editable. |
| `rig/actor.dat` | 24,277 render vertices, 113,319 indices, 68 palette slots. The 176 hem vertices follow the pelvis and legs. |
| `rig/fire_mesh.dat` | A separate four-influence mesh with cutouts approximated by clipping geometry against the alpha texture. |
| `rig/atlas.rgba`, `normal.rgba`, `emission.rgba`, `ao.rgba` | 2048 × 2048 RGBA8, top-left origin, straight alpha. Interpret albedo RGB as sRGB. |
| `rig/osiris.bin`, `rig/relaxed.bin`, `rig/game_tailor.bin` and associated JSON | Original, relaxed and final fitted geometry with per-joint bind and inverse bind matrices. Use [read_mesh.py](read_mesh.py) from Python with `OSIRIS_BUILD_ROOT` set to the output directory. |
| `rig/tps_pose.npy`, `rig/slots.json`, `headers/menu_bind.h` | Skin transforms for fitting, joint names mapped to the 68 slots, and a mapping to the split menu palettes. |
| `build.json`, `rig/validation.json`, `rig/textures.json` | Build mode, source and output checksums, skinning error against Blender and texture metadata. |

The actor format uses little-endian values. Read four uint32 values (magic `0x38534F4D`, vertex count, index count, palette size), then 64 bytes per vertex, then uint32 triangle indices. Each vertex has eight floats (position XYZ, normal XYZ, UV), eight byte joint indices, eight byte weights summing to 255 and four floats (linear RGB tint, material flag). The flag is 0 for opaque, 1 for feathers and 2 for the hem. The coordinate system uses metres, +Y up, −Z forward and −X toward the character's left hand.

## Check the build

The reference conversion reproduced the local V12 actor, fire mesh and four textures byte for byte in the tested environment. Two standalone runs also agreed. Compare the checksums in `build.json` with the values below for that environment. Differences in floating-point libraries can change hashes on other machines.

| Build | SHA-256 of actor.dat | SHA-256 of fire_mesh.dat |
| --- | --- | --- |
| Standalone | `c14bf8e658cf70604cb88742fb2c92ed32d1b5d54235e5c4a7994be8398603f9` | `c205a7736f0472f16a2000cacddd899fbf3487be4d02ed02c0567e421c318d89` |
| Reference | `272a7a4ec84980c4ef8925b67f4901bef517d5c7d3ae578583cb6edaf751774f` | `b63f4414dcef1945197254076f8a814d03b34b52782d126eebf5256a487ccc68` |
