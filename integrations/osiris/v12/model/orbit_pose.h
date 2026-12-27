#ifndef LK_V8_ORBIT_POSE_H
#define LK_V8_ORBIT_POSE_H
#include <math.h>

/* Call on a fresh idle_pose each frame. Positive yaw turns the front toward
 * screen right. Only rotate the post-skinning model transform. The view,
 * lighting camera, breathing palette, and material mode remain untouched. */
static inline void orbit_pose(float *pose, float yaw_radians)
{
    if (!isfinite(yaw_radians)) return;
    const float a = remainderf(yaw_radians, 6.2831853071795864769f);
    if (a == 0.0f) return;
    const float c = cosf(a), s = sinf(a);
    /* The idle pelvis entry is the unmoving root transform in this palette.
     * Its translation is the stance origin even when the torso breathes. */
    const float *root = pose + 32u + 12u * 48u;
    const float x = root[3], z = root[11];
    /* W' = W * T(root) * Ry(a) * T(-root), row major, column vectors. */
    for (unsigned i = 0; i < 3; ++i) {
        float *row = pose + 16u + 4u * i;
        const float old_x = row[0], old_z = row[2];
        if (old_x == 0.0f && old_z == 0.0f) continue;
        row[0] = old_x*c - old_z*s;
        row[2] = old_x*s + old_z*c;
        row[3] += (old_x-row[0])*x + (old_z-row[2])*z;
    }
}
#endif
