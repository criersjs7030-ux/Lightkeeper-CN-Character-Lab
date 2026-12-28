#ifndef SAMPLES40_H
#define SAMPLES40_H

#include <stdbool.h>
#include <math.h>
#include <string.h>

/* Single-threaded cache. Use zero-initialized, persistent storage; clear at
   ownership/scene changes. All timestamps are monotonic seconds. */
enum { SAMPLES40_FLOATS = 68 * 12, SAMPLES40_CAP = 560 };
typedef struct {
    double first, last; /* Both ends of an uninterrupted identical-pose run. */
    float m[SAMPLES40_FLOATS];
} Samples40Frame;
typedef struct {
    unsigned head, count;
    double due;
    Samples40Frame frame[SAMPLES40_CAP];
} Samples40;
_Static_assert(sizeof(Samples40) <= 2000000, "pose cache too large");

static inline void samples40_clear(Samples40 *s) {
    if (s) {
        s->head = s->count = 0;
        s->due = 0.;
    }
}

static inline void samples40_record(Samples40 *s, double now, const float *bones) {
    const double step = 1. / 128., epsilon = 1.e-7;
    if (!s || !bones || !isfinite(now)) return;
    if (s->count) {
        double last = s->frame[(s->head + s->count - 1) % SAMPLES40_CAP].last;
        if (now < last - epsilon || now > last + 4.25) samples40_clear(s);
        else if (now <= last + epsilon || now + epsilon < s->due) return;
    }
    for (unsigned i = 0; i < SAMPLES40_FLOATS; ++i)
        if (!isfinite(bones[i])) return;

    /* Advance on the sampling grid. A 144 Hz stream should yield ~128
       samples per second, even when it jitters across frame boundaries. */
    if (!s->count || now >= s->due + step) s->due = now;
    s->due += step;
    while (s->count > 1 &&
           s->frame[(s->head + 1) % SAMPLES40_CAP].first <= now - 4.25) {
        s->head = (s->head + 1) % SAMPLES40_CAP;
        --s->count;
    }
    if (s->count) {
        Samples40Frame *last = &s->frame[(s->head + s->count - 1) % SAMPLES40_CAP];
        if (now - last->last <= .125 + epsilon &&
            memcmp(last->m, bones, sizeof last->m) == 0) {
            last->last = now;
            return;
        }
    }
    if (s->count == SAMPLES40_CAP) {
        s->head = (s->head + 1) % SAMPLES40_CAP;
        --s->count;
    }
    Samples40Frame *f = &s->frame[(s->head + s->count) % SAMPLES40_CAP];
    f->first = f->last = now;
    memcpy(f->m, bones, sizeof f->m);
    ++s->count;
}

/* Read the original pose at now - 4.0. A miss leaves the output untouched.
   Interpolate neighboring skinning matrices in their own local space so
   changes in camera or world origin never blend into the sampled pose. */
static inline bool samples40_get(const Samples40 *s, double now, float *bones) {
    const double t = now - 4., epsilon = 1.e-7;
    if (!s || !s->count || !bones || !isfinite(now)) return false;
    unsigned lo = 0, hi = s->count;
    while (lo < hi) {
        unsigned mid = lo + (hi - lo) / 2;
        if (s->frame[(s->head + mid) % SAMPLES40_CAP].first <= t + epsilon)
            lo = mid + 1;
        else hi = mid;
    }
    if (!lo) return false;
    const Samples40Frame *a = &s->frame[(s->head + lo - 1) % SAMPLES40_CAP];
    if (t <= a->last + epsilon) {
        memcpy(bones, a->m, sizeof a->m);
        return true;
    }
    if (lo >= s->count) return false;
    const Samples40Frame *b = &s->frame[(s->head + lo) % SAMPLES40_CAP];
    double gap = b->first - a->last;
    if (gap <= 0. || gap > .125 + epsilon) return false;
    double w = (t - a->last) / gap;
    for (unsigned i = 0; i < SAMPLES40_FLOATS; ++i)
        bones[i] = (float)((1. - w) * a->m[i] + w * b->m[i]);
    return true;
}
#endif
