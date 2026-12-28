#pragma once
#include <math.h>
#include <stdbool.h>
// Procedural left-arm gesture on the already computed palette. Rotation about
// the posed joints preserves the wrist, sleeve seam and the firearm hand.
typedef struct {float x,y,z;} c16v;
static c16v c16add(c16v a,c16v b){return(c16v){a.x+b.x,a.y+b.y,a.z+b.z};}
static c16v c16mul(c16v a,float k){return(c16v){a.x*k,a.y*k,a.z*k};}
static c16v c16sub(c16v a,c16v b){return c16add(a,c16mul(b,-1));}
static float c16dot(c16v a,c16v b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static c16v c16cross(c16v a,c16v b){return(c16v){a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
static c16v c16norm(c16v a){return c16mul(a,1.f/sqrtf(fmaxf(1.e-12f,c16dot(a,a))));}
static float c16smooth(float x){x=fmaxf(0.f,fminf(1.f,x));return x*x*(3.f-2.f*x);}
static c16v c16joint(float *p,int joint,c16v a){
    float* m=p+32+12*joint;
    return(c16v){m[0]*a.x+m[1]*a.y+m[2]*a.z+m[3],m[4]*a.x+m[5]*a.y+m[6]*a.z+m[7],m[8]*a.x+m[9]*a.y+m[10]*a.z+m[11]};
}
static c16v c16local(const float *p,c16v v){
    return (c16v){p[16]*v.x+p[20]*v.y+p[24]*v.z,p[17]*v.x+p[21]*v.y+p[25]*v.z,p[18]*v.x+p[22]*v.y+p[26]*v.z};
}
static c16v c16dir(const float *p,int offset){
    return c16local(p,(c16v){p[offset],p[offset+1],p[offset+2]});
}
static void c16turn(float *p,const unsigned char *ids,int count,c16v pivot,c16v axis,float angle){
    if(c16dot(axis,axis)<1.e-10f)return;
    axis=c16norm(axis);
    float cs=cosf(angle),sn=sinf(angle);
    for(int j=0;j<count;j++){
        float *m=p+32+12*ids[j];
        for(int k=0;k<4;k++){
            c16v pt={m[k],m[k+4],m[k+8]};
            if(k==3)pt=c16sub(pt,pivot);
            c16v t=c16add(c16mul(pt,cs),c16add(c16mul(c16cross(axis,pt),sn),c16mul(axis,(1.f-cs)*c16dot(axis,pt))));
            if(k==3)t=c16add(t,pivot);
            m[k]=t.x;m[k+4]=t.y;m[k+8]=t.z;
        }
    }
}
#include "pose17.h"
#include "settle.h"
static float c16pose(float *p,bool first,int skill,float sec){
    // Accepted taps and held branches share the same controls. Each of the six
    // choices has its own duration, lateral sweep, elevation and palm roll.
    const float gestures[][5]={
        {1841,.48f,.18f,.12f,-.28f},{1848,.51f,.16f,.17f,.32f},
        {1842,.69f,.13f,.17f,-.68f},{1845,.65f,.20f,.13f,.56f},
        {1849,.76f,.23f,.18f,.74f},{1851,.72f,.14f,.14f,-.45f}};
    const float *g=NULL;
    for(int i=0;i<6;i++)if((int)gestures[i][0]==skill)g=gestures[i];
    if(!g||sec<=0||sec>=g[1])return 0;
    float t=sec/g[1];
    float w=c16smooth(t/((first&&skill!=1841&&skill!=1848)?.36f:.449f))*(1.f-c16smooth((t-.544f)/.456f));
    float wave=c16smooth((t-.172f)/.435f);
    /* A small preparatory motion before the release. The projection in
       camera space stays coherent even when the camera tilts mid-cast. */
    float wind=p17_pulse(t,.025f,.145f,.154f,.34f);
    float offer=p17_pulse(t,.36f,.563f,.596f,.81f);
    float settle=p17_pulse(t,.675f,.795f,.806f,.97f);
    static const unsigned char arm[]={49,52,61,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64};
    c16v shoulder=c16joint(p,49,(c16v){-.18573789f,1.48472033f,.02667868f});
    const c16v bind={-.39177f,1.15587f,-.29187f};
    c16v wrist=c16joint(p,27,bind);
    c16v initial=c16sub(wrist,shoulder);
    float length=c16dot(initial,initial);
    if(!(length>.012f&&length<.85f))return 0;
    float sweep=(.5f-wave)*(skill==1849||skill==1845?-.14f:.14f);
    c16v x=c16dir(p,0),y=c16dir(p,4),z=c16norm(c16dir(p,12));
    c16v target;
    if(first){
        // Intersect a left-of-reticle camera ray with the shoulder sphere.
        // This keeps the wrist on screen with the narrower ADS projection.
        c16v eye=c16local(p,(c16v){p[28]-p[19],p[29]-p[23],p[30]-p[27]});
        c16v v=c16sub(eye,shoulder);
        float ax=(-g[2]-sweep)*2.25f,ay=(g[3]-.205f)*4.1f+.076f*(1.f-wave);
        ax+=(-.028f*wind+.026f*offer-.016f*settle);
        ay+=(-.064f*wind+.040f*offer-.026f*settle);
        c16v ray=c16norm(c16add(z,c16add(c16mul(x,ax/fmaxf(c16dot(x,x),.001f)),c16mul(y,ay/fmaxf(c16dot(y,y),.001f)))));
        float d=c16dot(v,ray),disc=length-c16dot(v,v)+d*d;
        float dist=-d+sqrtf(fmaxf(0.f,disc));
        target=c16add(v,c16mul(ray,fmaxf(.18f,dist)));
    }else{
        // Actor-space forward changes with the character's yaw and the
        // third-person rig is not aligned with the model's rest frame.
        target=c16add(c16mul(z,.43f),c16add(c16mul(c16norm(x),-.09f-sweep),
               c16mul(c16norm(y),g[3]-.05f)));
    }
    c16v axis=c16cross(initial,target);
    float angle=atan2f(sqrtf(c16dot(axis,axis)),c16dot(initial,target));
    c16turn(p,arm,19,shoulder,axis,w*fminf(angle,first?1.55f:1.12f));
    wrist=c16joint(p,27,bind);
    c16v elbow=c16joint(p,52,(c16v){-.32422f,1.2738f,-.07679f});
    c16v fore=c16sub(wrist,elbow);
    // Rotate the wrist twist joint as well as the palm, with no movement in
    // the aiming hand and no change to the weapon, trigger or camera state.
    float twist=c16smooth((t-.025f)/.198f)*(.62f+.38f*wave-.11f*wind+.055f*offer);
    c16turn(p,arm+2,17,wrist,fore,g[4]*w*twist);
    if(first)p17_cast(p,skill,t,w);
    return w;
}

#include "motion20.h"
