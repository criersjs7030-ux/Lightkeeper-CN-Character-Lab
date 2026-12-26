/* Compile this after generating idle_motion.h. No device or application required. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "actor.h"

int main(void) {
    float first[1024], pose[1024], previous[1024];
    assert(sizeof pose == 4096);
    unsigned n = h113_preview(first, 0.f);
    assert(n == 0);
    for (int frame = 0; frame <= 720; ++frame) {
        float t = frame / 60.f;
        n = h113_preview(pose, t);
        for (int i = 0; i < 1024; ++i) assert(isfinite(pose[i]));
        assert(pose[31] == 1.f && pose[1020] == t);
        assert(n == 0 || n == 72 || n == 924);
        if (t <= 3.19f || t >= 8.42f) assert(!n);
        if (t >= 4.2f && t <= 6.67f) assert(n == 72);
        if (t >= 6.69f && t <= 8.41f) assert(n == 924);
        if (t == 12.f) {
            for (int i = 0; i < 848; ++i) assert(fabsf(first[i] - pose[i]) < .0001f);
        }
        memcpy(previous, pose, sizeof pose);
        h113_field(pose, t, -1);
        assert(pose[31] == -1.f);
        for (int i = 1008; i <= 1012; ++i) assert(pose[i] == 0.f);
        for (int i = 32; i < 848; ++i) assert(previous[i] == pose[i]);
    }
    h113_preview(pose, NAN);
    for (int i = 0; i < 1024; ++i) assert(first[i] == pose[i]);
    puts("Checked 721 preview poses, loop and field transitions.");
    return 0;
}
