#ifndef H113_MIRROR40_STANCE_H
#define H113_MIRROR40_STANCE_H
#include <math.h>
#include <string.h>

/* Local fallback for the time echo when a view supplies only hands and legs.
   Input time is in seconds. Output is 68 affine skin matrices, 3x4 row-major.
   No view, actor transform, equipment or recorded animation is embedded.

   Solved in the h113 bind space, uniform scale .96. The two-link arm lengths
   are .26180 and .24424 m. The elbow poles point down and out. Forearm roll
   is split between elbow and wrist. Trigger and support contacts (metres):
   (-.145,1.302,.188) and (-.126,1.349,.460), facing local +Z. */
static inline void mirror40_stance(float *bones, float t) {
    static const unsigned char group[68] = {
        10,  6,  6, 10,  1,  0,  1,  6,  1,  6, 10,  0,  2,  2, 10,  6, 10,
        10, 10,  6,  0,  4,  3,  6, 10,  6, 10, 10,  1,  1,  1,  6,  1,  0,
         6,  1, 10,  1,  1,  0, 10,  0,  1,  6,  1,  1, 10,  6,  0,  7,  6,
         6,  8,  1,  6,  6,  1,  5, 10,  1,  0,  9, 10,  1, 10,  0,  2,  1
    };
    static const float rest[11][12] = {
        /* Pelvis and legs, yaw -14 degrees */
        {-0.93148390f,  0.00000000f,  0.23224502f,  0.00000000f,
          0.00000000f,  0.96000000f,  0.00000000f,  0.00000000f,
         -0.23224502f,  0.00000000f, -0.93148390f,  0.00000000f},
        /* Chest and clavicles, yaw -26 degrees */
        {-0.86284228f,  0.00000000f,  0.42083630f,  0.00222538f,
          0.00000000f,  0.96000000f,  0.00000000f,  0.00000000f,
         -0.42083630f,  0.00000000f, -0.86284228f,  0.00080997f},
        /* Neck and head, looking along +Z */
        {-0.96000000f,  0.00000000f,  0.00000000f,  0.01491359f,
          0.00000000f,  0.96000000f,  0.00000000f,  0.00000000f,
          0.00000000f,  0.00000000f, -0.96000000f,  0.00373928f},
        /* Right upper arm */
        {-0.92644879f,  0.19071034f,  0.16407989f, -0.26226193f,
          0.23677323f,  0.87258865f,  0.32268789f,  0.07719460f,
         -0.08503577f,  0.35187868f, -0.88912896f, -0.58330096f},
        /* Right forearm */
        {-0.59887361f, -0.56708630f, -0.49128762f,  0.54648733f,
         -0.00292004f,  0.63035337f, -0.72404841f,  0.38308837f,
          0.75029452f, -0.45018636f, -0.39495616f,  0.20548623f},
        /* Right wrist twist */
        {-0.54434987f, -0.67212584f, -0.41656942f,  0.66834662f,
         -0.15156967f,  0.58504222f, -0.74589023f,  0.48732367f,
          0.77608624f, -0.35717287f, -0.43785578f,  0.07534920f},
        /* Right grip */
        {-0.83093303f, -0.47365849f, -0.08244957f,  0.64873841f,
         -0.36495710f,  0.72858286f, -0.50751683f,  0.47458219f,
          0.31298021f, -0.40793952f, -0.81069645f,  0.20663889f},
        /* Left upper arm */
        {-0.62306050f,  0.50506038f,  0.52755059f, -0.70595831f,
          0.39345302f,  0.81633462f, -0.31684777f,  0.29483523f,
         -0.61529694f,  0.01057400f, -0.73681603f, -0.05437045f},
        /* Left forearm */
        { 0.27046563f,  0.91712458f,  0.08562033f, -0.97508247f,
          0.80159315f, -0.19039322f, -0.49274623f,  1.69602509f,
         -0.45375849f,  0.21031624f, -0.81943292f, -0.26277227f},
        /* Left wrist twist */
        { 0.58258053f,  0.75941689f,  0.07406699f, -0.67388770f,
          0.74126980f, -0.54120938f, -0.28144536f,  2.13956248f,
         -0.18088397f,  0.22798772f, -0.91482380f, -0.20413588f},
        /* Left grip */
        { 0.53423041f,  0.74543256f,  0.28377485f, -0.61545833f,
          0.72659925f, -0.59570675f,  0.19694415f,  2.33643442f,
          0.32901581f,  0.10518441f, -0.89570354f,  0.14315284f}
    };
    /* A small breathing rotation around the first spine joint keeps both
       grips and the muzzle coherent while the lower body stays planted. */
    const float phase = isfinite(t) ? fmodf(t,4.f) * 1.570796327f : 0.f;
    const float angle = .011f*sinf(phase) + .002f*sinf(2.f*phase);
    const float c = cosf(angle), s = sinf(angle);
    const float py = 1.0473984f, pz = .01099151f;
    for (unsigned i=0; i<68; ++i) {
        const unsigned g = group[i];
        const float *m = rest[g];
        float *out = bones+12*i;
        memcpy(out, m, 12*sizeof(float));
        if (!g) continue;
        for (unsigned j=0; j<4; ++j) {
            const float y = m[4+j], z = m[8+j];
            out[4+j] = c*y-s*z;
            out[8+j] = s*y+c*z;
        }
        out[7]  += (1.f-c)*py + s*pz;
        out[11] += (1.f-c)*pz - s*py;
    }
}
#endif
