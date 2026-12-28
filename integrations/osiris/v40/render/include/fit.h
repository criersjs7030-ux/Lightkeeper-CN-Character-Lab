#ifndef LK_ROSTER_FIT_COLLAR_H
#define LK_ROSTER_FIT_COLLAR_H
#include <math.h>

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
#endif
