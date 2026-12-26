#ifndef H113_RENDER_ACTOR_H
#define H113_RENDER_ACTOR_H
#include <math.h>
#include <string.h>
#include "idle_motion.h"   /* Generated locally, add its directory to the include path. */
#include "../presentation/idle.h"

/* One slot is exactly 256 std430 vec4 rows. Every frame starts with a fresh
   palette. The return value is the vertex count of the crystal draw. */
static inline unsigned h113_preview(float pose[1024], float seconds) {
    if (!isfinite(seconds) || seconds < 0.f) seconds = 0.f;
    seconds = fmodf(seconds, 60.f);
    memset(pose, 0, 1024 * sizeof(float));
    idle_motion(pose, seconds);
    pose[31] = 1.f;
    return h113_idle(pose, seconds, 1);
}

/* When the host supplies its own 68 skinning matrices and camera, leave them
   intact. mode is 0 for third person, -1 for the solar material, 2 for arms.
   An arms pass requires the host to bind its own subset of the indices. */
static inline void h113_field(float pose[1024], float seconds, int mode) {
    pose[31] = mode == -1 ? -1.f : (mode == 2 ? 2.f : 0.f);
    (void)h113_idle(pose, seconds, 0);
}

#endif
