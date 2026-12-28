/* Generated with suite20/fold.py from CC0 Quaternius UAL motion,
 * retargeted and exported by KinemIQ. See the renderer README for credits. */
#ifndef LK_V8_IDLE_MOTION_H
#define LK_V8_IDLE_MOTION_H
#include <stdint.h>
#include "idle_pose.h"
static inline void idle_motion(float *pose, float seconds){
    static const unsigned char groups[68]={8,11,11,8,0,12,12,11,12,11,8,12,5,4,8,11,8,8,8,11,12,10,9,11,8,11,8,8,1,12,12,11,12,12,11,12,8,12,12,12,8,12,2,11,12,12,8,11,12,6,11,11,7,12,11,11,12,12,8,2,12,12,8,2,8,12,3,12};
    static const int16_t keys[600][12][7]={
#include "idle_motion_0.inc"
#include "idle_motion_1.inc"
#include "idle_motion_2.inc"
    };
    if(!isfinite(seconds)) seconds=0.f;
    float t=fmodf(seconds,20.f);
    if(t<0.f)t+=20.f;
    float exact=t*30.f;
    unsigned i=(unsigned)exact%600u, j=(i+1)%600u;
    float w=exact-floorf(exact), mat[12][12];
    idle_pose(pose,0.f);
    for(unsigned k=0;k<12;++k){
        float q[7];
        for(unsigned a=0;a<7;++a)q[a]=keys[i][k][a]+w*(keys[j][k][a]-keys[i][k][a]);
        float x=q[0],y=q[1],z=q[2],s=q[3],f=2.f/(x*x+y*y+z*z+s*s);
        float *r=mat[k];
        r[0]=1.f-f*(y*y+z*z);r[1]=f*(x*y-z*s);r[2]=f*(x*z+y*s);
        r[4]=f*(x*y+z*s);r[5]=1.f-f*(x*x+z*z);r[6]=f*(y*z-x*s);
        r[8]=f*(x*z-y*s);r[9]=f*(y*z+x*s);r[10]=1.f-f*(x*x+y*y);
        for(unsigned a=0;a<3;++a)r[4*a+3]=q[4+a]*.0001f;
    }
    for(unsigned n=0;n<68;++n){
        if(groups[n]>=12)continue; /* Keep root, legs and feet rigidly planted. */
        const float *r=mat[groups[n]];
        float *m=pose+32+12*n;
        for(unsigned a=0;a<4;++a){
            float x=m[a],y=m[a+4],z=m[a+8];
            m[a]=r[0]*x+r[1]*y+r[2]*z+(a==3?r[3]:0.f);
            m[a+4]=r[4]*x+r[5]*y+r[6]*z+(a==3?r[7]:0.f);
            m[a+8]=r[8]*x+r[9]*y+r[10]*z+(a==3?r[11]:0.f);
        }
    }
}
#endif
