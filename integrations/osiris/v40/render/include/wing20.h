#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include <string.h>
// An immutable snapshot, not an emitter. Each record has one visible center.
enum { W20_LIMIT=10, W20_VERTS=(12*12+8*10+4*8+28*7*2+18*5*2+8*5*2)*6 };
typedef struct {
    uint32_t tag,charges;
    double born;
    float duration,a[3],end[3],bend[3],arc[17];
    uint32_t pad;
} W20Shot;
typedef struct {
    uint32_t magic,count;
    uint64_t serial;
    double stamp;
    W20Shot shots[W20_LIMIT];
} W20Record;
typedef char wing20_record_size[(sizeof(W20Record)==1304 && sizeof(W20Shot)==128)?1:-1];

static float w20_smooth(float x){
    x=fminf(1.f,fmaxf(0.f,x));
    return x*x*(3.f-2.f*x);
}
static bool w20_valid(const W20Shot *s){
    if(!(s->duration>0.f && s->duration<=15.f && isfinite(s->born) &&
        s->charges>0 && s->charges<=10 && s->arc[0]==0.f))return false;
    for(int i=0;i<3;i++){
        if(!(fabsf(s->a[i])<1.e6f && fabsf(s->end[i])<1.e6f && fabsf(s->bend[i])<=1.f))return false;
    }
    for(int i=1;i<=16;i++)
        if(!(s->arc[i]>=s->arc[i-1] && s->arc[i]<1.e4f))return false;
    return true;
}
static float w20_tangent(const W20Shot *s,int k,float step){
    float v=0.f;
    for(int j=0;j<3;++j){
        float x=s->end[j]-s->a[j]+(4.f-.5f*k)*s->bend[j];
        v+=x*x;
    }
    return fminf(2.5f,16.f*step/fmaxf(1.e-8f,sqrtf(v)));
}
static unsigned w20_sample(const W20Record *r,double now,const float *vp,float *pose){
    if(!r || !vp || r->magic!=0x30574750u || r->count>W20_LIMIT ||
            !(now-r->stamp>=-.014 && now-r->stamp<=.32))return 0;
    for(int i=0;i<16;i++)if(!isfinite(vp[i]))return 0;
    // Only real world view-projection rows. Never use the ADS/weapon lens.
    float mag=vp[12]*vp[12]+vp[13]*vp[13]+vp[14]*vp[14];
    if(!(mag>.45f&&mag<2.f))return 0;
    unsigned written=0;
    memcpy(pose+848,vp,16*sizeof(float));
    for(unsigned j=0;j<r->count;j++){
        const W20Shot *s=r->shots+j;
        double age=now-s->born;
        if(!w20_valid(s) || !(age>=0.&&age<s->duration))continue;
        float phase=(float)(age/s->duration),t=phase,total=s->arc[16];
        if(total>1.e-6f){
            float goal=total*phase;
            int k=1;
            while(k<16&&goal>s->arc[k])++k;
            float step=fmaxf(1.e-9f,s->arc[k]-s->arc[k-1]);
            float u=fminf(1.f,fmaxf(0.f,(goal-s->arc[k-1])/step));
            // Keep velocity continuous when moving to the next arc interval.
            u+=u*(1.f-u)*((1.f-u)*(w20_tangent(s,k-1,step)-1.f)-u*(w20_tangent(s,k,step)-1.f));
            t=((float)(k-1)+u)/16.f;
        }
        float *p=pose+864+written*12;
        float len=0;
        for(int i=0;i<3;i++){
            float delta=s->end[i]-s->a[i];
            p[i]=s->a[i]+t*delta+4.f*t*(1.f-t)*s->bend[i];
            p[4+i]=delta+(4.f-8.f*t)*s->bend[i];
            len+=p[4+i]*p[4+i];
        }
        if(!(len>.000001f))continue;
        for(int i=0;i<3;i++)p[4+i]/=sqrtf(len);
        float d=vp[12]*p[0]+vp[13]*p[1]+vp[14]*p[2]+vp[15];
        if(!(d>.23f))continue;
        // Do not cover the reticle at spawn. Once clear of the weapon the
        // size is fixed in metres and subject to the scene's perspective.
        float spread=.38f+.18f*w20_smooth((total-2.f)/6.f);
        p[3]=fminf(spread,.114f*d)*(.57f+.43f*w20_smooth(phase/.245f));
        p[7]=phase;
        p[8]=(float)age;
        p[9]=(float)s->charges;
        p[10]=total;
        p[11]=(float)(s->tag&255);
        if(s->tag & 0x80000000u){
            // QV uses the same travelling pose, in a separate key space.
            // Grow only after leaving the glove. Limit the foreground disk
            // to ~3 degrees radius and give distant arcs a legible hot core.
            p[11]=-1.f;
            float radius=.205f+.053f*w20_smooth((d-8.f)/17.f);
            p[3]=fminf(radius,.052f*d)*(.47f+.53f*w20_smooth(phase/.15f));
        }
        ++written;
    }
    return written;
}

/* Interpolate the target of the current shot, never the rendered image.
   Tracks are keyed by a flight id plus its birth counter. No particles,
   copies, decaying sprites or history draws are retained. */
typedef struct {uint32_t id;double born,last;float at[3];} W20Track;
typedef struct {W20Track track[W20_LIMIT];unsigned count;} W20Motion;
static unsigned w20_follow(W20Motion *m,const W20Record *r,double now,const float *vp,float *pose){
    if(!r || !r->count || r->magic!=0x30574750u || r->count>W20_LIMIT ||
       !(now-r->stamp>=-.014 && now-r->stamp<=.32)){m->count=0;return 0;}
    W20Record sample=*r;
    W20Motion fresh={0};
    for(unsigned j=0;j<sample.count;j++){
        W20Shot *s=sample.shots+j;
        if(!w20_valid(s))continue;
        W20Track *t=fresh.track+fresh.count++;
        t->id=s->tag; t->born=s->born; t->last=now;
        for(unsigned k=0;k<m->count;k++){
            const W20Track *old=m->track+k;
            double dt=now-old->last;
            if(old->id!=s->tag || fabs(old->born-s->born)>.032 || dt<0. || dt>.115)continue;
            t->born=s->born=old->born;
            float remain=(float)(s->born+s->duration-now);
            float retain=expf(-36.f*(float)dt)*w20_smooth(remain/.058f);
            for(int i=0;i<3;i++)s->end[i]+=retain*(old->at[i]-s->end[i]);
            break;
        }
        memcpy(t->at,s->end,12);
    }
    *m=fresh;
    return w20_sample(&sample,now,vp,pose);
}

#ifndef W20_TEST
static inline double w20_clock(void){
    static _Thread_local LARGE_INTEGER freq;
    LARGE_INTEGER n;
    if(!freq.QuadPart && (!QueryPerformanceFrequency(&freq) || !freq.QuadPart))return 0.;
    if(!QueryPerformanceCounter(&n))return 0.;
    return n.QuadPart/(double)freq.QuadPart;
}
// No input handling, external traffic, object handles or access to user saves.
static unsigned w20_update(long seq,const float *vp,float *pose){
    static _Thread_local W20Record latest;
    static _Thread_local W20Motion motion;
    static _Thread_local double next;
    static _Thread_local long emitted;
    if(seq<=0||seq==emitted||model_target!=((113<<8)|90))return 0;
    double now=w20_clock();
    if(!(now>0.))return 0;
    if(now>=next){
        HANDLE f=CreateFileW(L"runtime\\wing23.bin",GENERIC_READ,
                FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
        if(f!=INVALID_HANDLE_VALUE){
            W20Record buf;
            DWORD got=0;
            BOOL ok=ReadFile(f,&buf,sizeof buf,&got,NULL);
            CloseHandle(f);
            if(ok&&got==sizeof buf)latest=buf;
        }
        next=now+(latest.count&&now-latest.stamp<=.32?.012:.024);
    }
    unsigned n=w20_follow(&motion,&latest,now,vp,pose);
    if(n)emitted=seq;
    return n;
}
static inline void w20_draw(VkCommandBuffer cb,unsigned slot,unsigned n){
    if(n)M_FN(CmdDraw)(cb,W20_VERTS,n,0,slot*16+256);
}
#endif
