# Osiris material and pose adapter

For an interactive preview, start with the [standalone viewer](../preview). This directory contains its reusable rendering code. Both shader variants use the [feather and crystal functions](../presentation). The local model conversion supplies the split coat, feather cards and texture coordinates that these materials expect. Changing the vertex order breaks the collar mask.

## Build and check

Run the following from this directory with Python 3.10 or newer. Replace `/work/osiris` with the output of the [preview build](../preview/build.py).

~~~sh
python -I -B test_render.py
python -I -B build.py /work/osiris/shaders --rig /work/osiris/rig
python -I -B build.py /work/osiris/gl --api opengl
cc -std=c11 -O2 -I/work/osiris/headers check.c -lm -o /work/osiris/check
/work/osiris/check
~~~

The first test works without a model or graphics device. The second command validates the converted mesh and texture lengths, then writes standalone Vulkan GLSL. With glslangValidator on PATH, add --spirv to emit two Vulkan shader modules. The third command creates OpenGL 4.3 sources. The C11 test uses the generated idle_motion.h and idle_pose.h to sample 721 poses, including the loop boundary and transitions out of the preview. The shader builder uses only the Python standard library and also works without --rig.

## Buffers

Call `load_rig(path)` in [build.py](build.py) on the rig directory. It returns three byte strings, in vertex, index and texture order. All buffers use little-endian values.

* The loader checks and removes a 16-byte header containing four uint32 values. The tag is 0x38534f4d and this revision requires 24,277 vertices, 113,319 indices and 68 skin matrices.
* Bind the vertices at offset zero with a 64-byte stride. Draw all 32-bit unsigned indices as a two-sided triangle list without a base vertex offset.
* Bind the texture data as a read-only fragment storage buffer at binding 1. It concatenates atlas.rgba, emission.rgba and normal.rgba. Each is a 2048 by 2048 RGBA8 image, 16 MiB, with the top row first. Preserve the packed bytes. The fragment shader handles unpacking, interpolation and colour conversion.

| Location | Shader input | Byte offset | Format |
| --- | --- | --- | --- |
| 0 | pos | 0 | float32 x 3 |
| 1 | norm | 12 | float32 x 3 |
| 2 | uv | 24 | float32 x 2 |
| 3, 4 | joints, joints2 | 32, 36 | uint8 x 4 each, integer |
| 5, 6 | weights, weights2 | 40, 44 | uint8 x 4 each, normalized |
| 7 | tint | 48 | float32 x 4 |

## Drawing a frame

Bind pose data as a read-only vertex storage buffer at binding 0. Both Vulkan storage buffers use set 0. Allocate 4,096 bytes per actor, up to 128 actors. Include [actor.h](actor.h) with the generated headers on the compiler include path. For the first slot use the following call.

~~~c
float pose[1024];
unsigned crystal_vertices = h113_preview(pose, seconds);
~~~

Upload all 1,024 floats. Draw the indexed model with first instance 0. For a nonzero crystal count, issue a second draw with the same shaders and bindings, first vertex 0, no indices, one instance and first instance 128. For another slot add its index to both first instances. OpenGL uses the integer uniform firstInstance instead of a draw parameter. Set it before each call. The GL variant adapts Vulkan clip coordinates to a bottom-left origin and the default OpenGL depth range.

The reference camera uses reversed depth. Clear depth to 0, test greater, enable depth writes and disable face culling. The fragment shader writes HDR colour to location 0 and auxiliary normal, albedo, material and depth outputs to 1–4. A standalone viewer can attach only an RGBA16F colour target at location 0 and a depth buffer, then tone map the result for display. Different exposure and bloom settings change the final look.

## Other poses

For a host with its own animation, populate the [pose rows](../presentation) with a camera and matching skin matrices. Call `h113_field(pose, seconds, mode)` to clear stale crystal state, set time and choose a material. Use 0 for third person, −1 for the glowing solar mantle and skirt, or 2 for first-person arms. The arms mode requires a host-selected subset of the mesh. This adapter supplies rendering and animation math only. It has no client loader, character selection, combat animation feed or automatic connection to the practice server.
