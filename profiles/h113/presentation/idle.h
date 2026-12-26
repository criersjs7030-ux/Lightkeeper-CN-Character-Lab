#ifndef LK_H113_IDLE_H
#define LK_H113_IDLE_H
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

/* Use once, after offer_pose() on the regenerated preview palette, before orbit.
   The face wrap follows b_head while the scarf is weighted to b_spine_3.
   Bias the turn toward the chin instead of letting the jaw sweep into the scarf. */
static inline float fit_ramp(float a,float b,float t){
    float u=fminf(1.f,fmaxf(0.f,(t-a)/(b-a)));
    return u*u*(3.f-2.f*u);
}
static inline void fit_collar(float *pose,float seconds){
    float t=fmodf(seconds,12.f);
    float active=fit_ramp(2.35f,3.16f,t)*(1.f-fit_ramp(8.35f,9.21f,t));
    if(active<=0.f)return;
    const float *chest=pose+32+12*42;
    const float *head=pose+32+12*12;
    /* Project the skull's Z axis into current chest space. The neutral gaze
       already has about 12 degrees yaw, two degrees pitch. */
    float z[3];
    for(int j=0;j<3;j++)z[j]=chest[j]*head[2]+chest[j+4]*head[6]+chest[j+8]*head[10];
    const float deg=.01745329252f;
    float yaw=atan2f(z[0],z[2]);
    float nod=asinf(fminf(1.f,fmaxf(-1.f,z[1])));
    float a=active*fminf(1.05f,fmaxf(0.f,(yaw-12.f*deg)/(35.f*deg)));
    float b=active*fminf(1.05f,fmaxf(0.f,(nod-2.f*deg)/(20.f*deg)));
    float dx=.068f*a,dy=.055f*(.60f*a+.40f*b),dz=.014f*a;
    static const unsigned char id[3]={66,13,12};
    static const float weight[3]={.20f,.60f,1.f};
    for(int n=0;n<3;n++){
        float *m=pose+32+12*id[n];
        float w=weight[n],angle=3.f*deg*w*b;
        float s=sinf(angle),c=cosf(angle);
        for(int j=0;j<3;j++){
            float *r=m+4*j;
            const float *q=chest+4*j;
            /* A slight upward pitch about the head joint, without scaling. */
            float y=r[1],z0=r[2];
            r[1]=y*c+z0*s;
            r[2]=z0*c-y*s;
            r[3]+=(y-r[1])*1.67677f+(z0-r[2])*.004f+w*(q[0]*dx+q[1]*dy+q[2]*dz);
        }
    }
}

// Rows 252 and 255 lie after the 68 animated 3x4 matrices.
static float c12_smooth(float a,float b,float t){
    float u=fminf(1.f,fmaxf(0.f,(t-a)/(b-a)));
    return u*u*(3.f-2.f*u);
}
static void c12_place(float *pose,float seconds){
    float t=fmodf(seconds,12.f);
    float formed=c12_smooth(3.19f,4.17f,t);
    // Latest possible spark is gone by 6.91 + .64*(.95-1/3) + .145 + .79*1.2.
    if(formed<.001f||t>=8.42f)return;
    const float *w=pose+32+12*27;
    const float anchor[3]={-.409f,1.121f,-.351f};
    float *p=pose+1008;
    for(int i=0;i<3;++i){
        const float *r=w+4*i;
        p[i]=r[0]*anchor[0]+r[1]*anchor[1]+r[2]*anchor[2]+r[3];
    }
    p[0]+=.020f*formed;
    p[1]+=.118f+formed*(.064f+.009f*sinf(4.1f*t));
    p[2]+=.025f;
    // Detach the cloud at the last stable point of the hand path. Dissipation
    // affects each shard independently. The master mesh never scales down.
    float release=c12_smooth(7.14f,7.58f,t);
    p[0]+=(.372f-p[0])*release;
    p[1]+=(1.627f-p[1])*release;
    p[2]+=(.475f-p[2])*release;
    p[3]=formed;
    p[4]=t>=6.68f?1.f:0.f;
}

/* Call once per fresh pose, including when a slot is reused for a different
   character. Return the vertex count for a non-indexed crystal draw. */
static inline unsigned h113_idle(float pose[1024], float seconds, int preview113) {
    for (int i=1008; i<=1012; ++i) pose[i]=0.f;
    if (!isfinite(seconds) || seconds<0.f) seconds=0.f;
    pose[1020]=fmodf(seconds,60.f);
    if (!preview113) return 0;
    offer_pose(pose,pose[1020]);
    fit_collar(pose,pose[1020]);
    c12_place(pose,pose[1020]);
    if (pose[1011]<=.001f) return 0;
    return 3u*(20u+(pose[1012]>.5f ? 4u*36u*2u : 4u));
}
#endif
