# Osiris idle motion and crystal

This directory contains the pose corrections and shader functions from the local CN character preview. They run on an existing rig and renderer. The public Python launcher runs the practice profile separately. Installing its server patch alone will still show the character provided by your client.

## What the code does

- [idle.h](idle.h) turns the left arm and neck during a twelve-second idle. The jaw correction follows the relative rotation of the skull and upper chest. It keeps the face wrap clear of the collar when looking down.
- [feather.glsl](feather.glsl) offsets feather tips before skinning. The bases stay fixed. The different wave phases continue when the character stands still. Third-person gameplay uses 74% of the preview amplitude.
- [crystal.vert.glsl](crystal.vert.glsl) follows the palm and splits each of four faces into 36 triangles. The corners separate first. Each shard rotates and drifts independently.
- [crystal.frag.glsl](crystal.frag.glsl) lights the palm and nearby cloth, shades the facets and fades the fragments into sparks. The crystal forms at 3.19–4.17 s. Separation begins around 7 s and the last sparks clear by 8.42 s. The crystal stays at full scale during separation.

## Host requirements

The reference rig uses metres and Y up. The shader's vertex ranges, joint numbers, hand anchor, rest-space pivots and release position are specific to that rig. Retarget them for your own geometry. Follow the [standalone build guide](../preview) to regenerate the model and motion locally, then use the [renderer](../render). The repository contains no game files, model, textures or source motion archive.

Each slot has 1,024 floats. Rows 0–3 are view-projection rows, 4–6 the object transform, and 7 contains the eye position and render mode. The 68 joint matrices start at float 32. Each contains three rows of four floats. Supply a fresh animated pose every frame. Call `h113_idle(pose, seconds, preview113)` once after animation and before rotating the model for the camera. Use the same clock for the idle and effects. Enable the crystal only for the h113 preview.

Reserve rows 252–253 for the crystal and row 255 for time. In the vertex shader the host supplies the storage array `rows`, bind-space `pos`, material `tint`, and the following varyings shared with the fragment shader.

| Location | Name | Type |
| --- | --- | --- |
| 0 | vUV | vec2 |
| 1 | vNormal | vec3 |
| 2 | vView | vec3, eye minus fragment position |
| 3 | vTint | vec4 |
| 4 | vMode | flat int |
| 5 | vLocal | vec4 |
| 6 | lampEye | flat vec4, declared by the crystal files |

Include the GLSL functions before the shader entry points. For a slot index in 0–127 the host vertex entry point starts with the following logic.

```glsl
int b = (gl_InstanceIndex & 127) * 256;
float seconds = rows[b+255].x;
int mode = int(rows[b+7].w);
vec4 lamp = mode == 1 ? rows[b+252] : vec4(0.);
float t = mod(seconds, 12.);
float gain = 1. - smoothstep(7.05, 8.21, t);
lampEye = vec4(rows[b+7].xyz - pointToWorld(b, lamp.xyz), lamp.w * gain);
if (gl_InstanceIndex >= 128) {
    drawGem(b, lamp, t);
    return;
}
```

For the character call `featherMotion(p, bindNormal, seconds, mode)` on its bind-space position and normal before skinning. Skip mode 2 (first-person arms). Draw the crystal after the character with the vertex count returned by `h113_idle`, first vertex zero, instance count one and first instance `slot + 128`. Use a triangle list with depth testing and two-sided rendering. Skip a zero count.

The fragment entry point calls `shadeGem()` and returns immediately for mode 3. The reference pipeline declares five vec4 outputs `co0` through `co4` for HDR colour, normal, albedo, material and depth. Adapt these to your own targets. For mode 1, add `crystalReflection(N, V)` to the character's lighting before tone mapping, with a world-space unit normal and view direction.

## Check the idle clock

Compile [check_idle.c](check_idle.c) with a C11 compiler. The test uses synthetic matrices and checks 721 pose samples, loop continuity, full-size release, vertex counts and slot reuse. It requires no game assets or graphics device.

```sh
cc -std=c11 -Wall -Wextra check_idle.c -lm -o check_idle
./check_idle
```
