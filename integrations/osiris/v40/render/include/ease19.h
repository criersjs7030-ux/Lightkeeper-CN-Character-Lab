#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

// A short intent bridges the native tab's animation, not a second input path.
// The caller only supplies taps already observed by the V18 controls.
typedef struct {
    uint32_t seen, start;
    int pending, hidden, holding;
} E19Tab;

// Preview mode 13 belongs to the displayed h113 body. It remains 13 on
// the artifact, talent-tree and ascension tabs even when their UI kind is 4.
static inline int e19_tab_context(int rolePage,int wide,int kind,int prior,int detail,int showcase){
    return rolePage && !wide && kind!=7 && kind!=8 && prior==13 && !detail && !showcase;
}

static inline int e19_tab(E19Tab *s,uint32_t now,uint32_t tap,int x,int y,
                          int selected,int page,int kind,int original){
    if(!selected || kind==90){
        *s=(E19Tab){.seen=tap};
        return original;
    }
    int fresh=tap && tap!=s->seen && now-tap<=130u;
    s->seen=tap;
    int in_tabs=page && x>=165 && x<=305 && y>=177 && y<=508;
    int to_relic=in_tabs && y>=248 && y<=299;
    if(fresh && in_tabs){
        s->pending=to_relic;
        s->start=now;
        s->hidden=s->holding=0;
    }
    if(kind>=22 && kind<=26){
        s->pending=s->hidden=s->holding=0;
        return original;
    }
    if(s->pending && now-s->start>=500u){
        s->pending=0;
        if(!kind)return 0;
    }
    if(s->pending)return 1;
    // When leaving a relic detail the body reappears before the tab caption.
    // Hold framing across this brief 22 -> 0 -> 4 -> 22 sequence only.
    if(!kind && original){s->hidden=1;return original;}
    if(kind>=4 && kind<=8){
        if(s->hidden){s->hidden=0;s->holding=1;s->start=now;}
        if(s->holding && now-s->start<440u)return 1;
    }
    s->hidden=s->holding=0;
    return original;
}

enum { E19_NORMAL, E19_RELIC, E19_TALENT, E19_SHOW };
typedef struct {
    float zoom,x,y,center,yaw;
} E19View;
typedef struct {
    double last,age,duration;
    uint32_t epoch;
    E19View current,from,to;
    int ready,mode,moving;
} E19Camera;

static inline E19View e19_target(int mode,float yaw){
    if(mode==E19_RELIC)return (E19View){1.82f,-.036f,-.681f,0,0};
    if(mode==E19_TALENT)return (E19View){1.47f,-.219f,-.412f,0,0};
    if(mode==E19_SHOW)return (E19View){1,0,0,.352f,0};
    return (E19View){.959f,-.019f,-.036f,0,yaw};
}

static inline float e19_weight(float u){
    // A finite constant-speed middle limits peak displacement at 30/60 Hz.
    const float a=.20f;
    if(u<=0)return 0;
    if(u>=1)return 1;
    if(u<a)return u*u/(2*a*(1-a));
    if(u>1-a)return 1-(1-u)*(1-u)/(2*a*(1-a));
    return (u-.5f*a)/(1-a);
}
static inline float e19_mix(float a,float b,float w){return a+w*(b-a);}
static inline E19View e19_update(E19Camera *s,double now,uint32_t epoch,int mode,float yaw){
    E19View want=e19_target(mode,yaw);
    double dt=now-s->last;
    if(!s->ready || s->epoch!=epoch || dt<0. || dt>.45){
        *s=(E19Camera){.last=now,.epoch=epoch,.ready=1,.mode=mode,.current=want};
        return want;
    }
    s->last=now;
    if(mode!=s->mode){
        s->from=s->current;
        s->to=want;
        const float rad=6.28318530718f;
        s->from.yaw=want.yaw+remainderf(s->from.yaw-want.yaw,rad);
        s->duration=(mode==E19_RELIC)?.315:(s->mode==E19_RELIC)?.295:
            (mode==E19_SHOW || s->mode==E19_SHOW)?.25:.235;
        float delta=fabsf(s->from.yaw-want.yaw);
        // Returning from a rear view takes a little longer than a front-facing tab change.
        if(delta>1.55f)s->duration+=.10*(double)(delta-1.55f);
        s->age=0.;
        s->moving=1;
        // The first frame uses the last presented projection. A hitch during
        // native widget creation must not skip half the zoom.
        dt=0.;
    }
    s->mode=mode;
    if(!s->moving)return s->current=want;
    if(dt>.034)dt=.034;
    s->age+=dt;
    if(s->age>=s->duration){
        s->moving=0;
        return s->current=want;
    }
    float w=e19_weight((float)(s->age/s->duration));
    E19View a=s->from,b=s->to;
    E19View v={e19_mix(a.zoom,b.zoom,w),e19_mix(a.x,b.x,w),
               e19_mix(a.y,b.y,w),e19_mix(a.center,b.center,w),e19_mix(a.yaw,b.yaw,w)};
    // Once the Overview tab allows dragging again, follow fresh pointer motion.
    if(mode==E19_NORMAL && yaw!=s->to.yaw)v.yaw=yaw;
    return s->current=v;
}

static inline void e19_project(float *pose,E19View v){
    pose[3]+=v.center;
    for(int k=0;k<4;k++){
        pose[k]=v.zoom*pose[k]+v.x*pose[12+k];
        pose[4+k]=v.zoom*pose[4+k]+v.y*pose[12+k];
    }
}

#ifndef E19_CHECK
extern volatile LONG e19_epoch;
// Preserve the previous minute's animation phase, with sub-frame timing.
static inline double e19_clock(void){
    static _Thread_local LARGE_INTEGER frequency,start;
    static _Thread_local double base;
    LARGE_INTEGER tick;
    if(!frequency.QuadPart){
        if(!QueryPerformanceFrequency(&frequency) || !frequency.QuadPart)
            return .001*(double)GetTickCount64();
        QueryPerformanceCounter(&start);
        base=.001*(double)GetTickCount64();
    }
    QueryPerformanceCounter(&tick);
    return base+(double)(tick.QuadPart-start.QuadPart)/(double)frequency.QuadPart;
}
#endif
