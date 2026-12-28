#ifndef LK_ROSTER_CRYSTAL_OFFER_H
#define LK_ROSTER_CRYSTAL_OFFER_H
#include <math.h>

/* Apply to the regenerated preview palette in actor space, after idle_motion()
   and before c12_place(). Never accumulate on the previous frame's palette. */
static inline float offer_mix(float t,float a,float b){
    float w=fminf(1.f,fmaxf(0.f,(t-a)/(b-a)));
    return w*w*(3.f-2.f*w);
}

static inline void offer_yaw(float *m,float px,float pz,float c,float s){
    /* Rotate the existing 3x4 skin transform about a posed joint, leaving Y intact. */
    for(int k=0;k<4;k++){
        float cx=(k==3)?px:0.f,cz=(k==3)?pz:0.f;
        float x=m[k]-cx,z=m[k+8]-cz;
        m[k]=cx+c*x+s*z;
        m[k+8]=cz-s*x+c*z;
    }
}

static inline float offer_coord(const float *r,float x,float y,float z){
    return r[0]*x+r[1]*y+r[2]*z+r[3];
}

static inline void offer_pose(float *pose,float seconds){
    float t=fmodf(seconds,12.f);
    float w=offer_mix(t,2.35f,4.10f)*(1.f-offer_mix(t,7.30f,9.21f));
    if(w<=0.f)return;
    /* Left upper arm -> forearm -> hand -> index/middle/ring/pinky/thumb.
       One rigid correction preserves elbow, cuff and finger articulation. */
    static const unsigned char chain[]={49,52,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64};
    float *m=pose+32+12*49;
    float x=offer_coord(m,  -.18573789f,1.48472033f,.02667868f);
    float z=offer_coord(m+8,-.18573789f,1.48472033f,.02667868f);
    const float deg=.01745329252f;
    float a=32.f*deg*w,c=cosf(a),s=sinf(a);
    for(unsigned i=0;i<sizeof(chain)/sizeof(chain[0]);i++)
        offer_yaw(pose+32+12*chain[i],x,z,c,s);
    /* A smaller eye-line adjustment shared by both neck segments and head. */
    m=pose+32+12*66;
    x=offer_coord(m,  .000000206f,1.58065346f,.03015166f);
    z=offer_coord(m+8,.000000206f,1.58065346f,.03015166f);
    static const unsigned char neck[]={66,13,12};
    static const float yaw[]={2.f,6.f,12.f};
    for(int i=0;i<3;i++){
        a=yaw[i]*deg*w;
        offer_yaw(pose+32+12*neck[i],x,z,cosf(a),sinf(a));
    }
}
#endif
