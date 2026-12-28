#pragma once
#include "samples40.h"
#include <stddef.h>
#include "mirror_stance40.h"
/* V40 local model. Samples are the finished third-person skin transforms.
   Never retain a camera matrix, a player's inventory or a render target. */
typedef struct { uint32_t magic,route; double start,hit; float goal[3]; uint32_t serial; double due; float destination[3]; uint32_t launch; } Echo40Frame;
_Static_assert(sizeof(Echo40Frame)==64 && offsetof(Echo40Frame,due)==40 && offsetof(Echo40Frame,hit)==16,"pose clock");
static Echo40Frame echo_clock40(double now){
    static double next;
    static Echo40Frame stamp;
    if(now<next && next-now<.05)return stamp;
    next=now+.025;
    HANDLE h=CreateFileW(L"runtime\\pose40.bin",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                       NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    DWORD n=0;
    if(h!=INVALID_HANDLE_VALUE){
        Echo40Frame v={0};
        if(ReadFile(h,&v,sizeof(v),&n,NULL) && (n==16 || n==40 || n==sizeof(v)))stamp=v;
        else stamp.magic=0;
        CloseHandle(h);
    }else stamp.magic=0;
    return stamp;
}
static bool echo_profile40(void){
    static int enabled=-1;
    if(enabled<0){
        WCHAR opt[2]={0};
        enabled=GetEnvironmentVariableW(L"H113_TALENTS40",opt,2)==1 && opt[0]==L'1';
    }
    return enabled!=0;
}
// Full 68-joint h113 sample for first-person use. Never use the partial
// arm palette, gun projection, light matrix or shadow camera as a body.
static _Thread_local struct { long seq; float bones[816]; } mirror40_cast;
static void mirror_shadow40(long seq,const float *src){
    static const uint8_t ids[68]={
        72,63,36, 5,50,57,78,28, 9,28,68,31,30,43,14,82,
        48,70,81, 2,53,55, 8,71,79,84,51,91,90, 6,75,37,
        16,86, 4,64, 1,69,59,47,79,85,61,62,83,22,60,89,
        34,12,26,62, 0,11,54,80,88,17,58,15,23,10, 5,25,
        73,19,13,65
    };
    if(!echo_profile40() || model_target!=(113*256+90))return;
    for(unsigned j=0;j<68;j++){
        const float *m=src+12*ids[j];
        float sq=m[0]*m[0]+m[1]*m[1]+m[2]*m[2];
        if(!(sq>.35f && sq<2.f) || !(fabsf(m[3])+fabsf(m[7])+fabsf(m[11])<12.f))return;
    }
    for(unsigned j=0;j<68;j++)memcpy(mirror40_cast.bones+12*j,src+12*ids[j],48);
    mirror40_cast.seq=seq;
}
static void mirror_grip40(float *p,float *world){
    // The origin is frozen when the wave leaves the weapon.
    const float *grip=p+32+12*25;
    float q[3];
    for(int j=0;j<3;j++,grip+=4)
        q[j]=.381661f*grip[0]+1.070322f*grip[1]-.368245f*grip[2]+grip[3];
    for(int j=0;j<3;j++){
        const float *m=p+16+j*4;
        world[j]=m[0]*q[0]+m[1]*q[1]+m[2]*q[2]+m[3];
    }
}
static void echo_body40(VkCommandBuffer cb,mpipe *p,long seq,const float *pose){
    static long prev;
    static Samples40 samples;
    static double boot,last,activeStamp,receipt,shown;
    static unsigned ticks,gaps;
    static double predicted,departure;
    static float source[3];
    bool fp=pose && pose[31]==2.f;
    if(!echo_profile40() || !pose || p->colors!=5 || prev==seq || model_target!=(113*256+90))return;
    LARGE_INTEGER q,hz;
    if(!QueryPerformanceFrequency(&hz)||!QueryPerformanceCounter(&q))return;
    const double now=q.QuadPart/(double)hz.QuadPart;
    if(!boot)boot=now;
    if(seq<prev || (last && now-last>1.0))samples40_clear(&samples);
    prev=seq; last=now;
    samples40_record(&samples,now,pose+32);
    Echo40Frame notice=echo_clock40(now);
    if(notice.magic!=0x45433430 || (notice.route!=1842 && notice.route!=1845)
       || !(notice.start>=boot && now>=notice.start && now<notice.start+4.)){
#ifdef TRACE_ROSTER
        if(activeStamp)LOGI("H113Replay40 finished frames=%u gaps=%u",ticks,gaps);
#endif
        activeStamp=0; ticks=0; gaps=0; return;
    }
    if(activeStamp!=notice.start){
        activeStamp=notice.start;ticks=0;gaps=0;receipt=predicted=0.;
        LOGI("H113Replay40 route=%u",notice.route);
    }
    unsigned extra=gpu.slot%128;
    float *e=(float*)(gpu.pose.data+extra*4096);
    if(!samples40_get(&samples,now,e+32)){
        ++gaps;
        if(notice.route!=1845)return;
        memcpy(e+32,pose+32,816*sizeof(float));
    }
    ++gpu.slot;
    memcpy(e,pose,32*sizeof(float));
    memset(e+848,0,(1024-848)*sizeof(float));
    e[1020]=pose[1020];
    // Private mode: age, interval after a confirmed contact, route and phase.
    e[31]=-40.f;
    e[1016]=(float)(now-notice.start);
    e[1017]=10.f;
    e[1018]=notice.route==1842 ? 1.f : 0.f;
    if(notice.serial && notice.hit>=notice.start && notice.hit<=now && now-notice.hit<.39){
        memcpy(e+1012,notice.goal,sizeof(notice.goal));
        // Age a flash from its first displayable frame, not from a blocked
        // render thread. Never replay missed shots in a late burst.
        if(receipt!=notice.hit){
            receipt=notice.hit;
            shown=now;
        }
        e[1017]=(float)(now-shown);
        e[1019]=(float)(notice.serial%12);
#ifdef TRACE_ROSTER
        static double lastImpact;
        if(lastImpact!=notice.hit){
            lastImpact=notice.hit;
            LOGI("H113Replay40 pulse=%u route=%u delay=%.3f goal=(%.2f %.2f %.2f)",
                notice.serial,notice.route,now-notice.hit,e[1012],e[1013],e[1014]);
        }
#endif
    }
    // Keep today's view and actor anchor. Move the echo a body width right
    // and slightly forward in world space. Do not replay camera movement.
    float x=pose[0],z=pose[2],d=sqrtf(x*x+z*z);
    if(!(d>.0001f))return;
    x/=d;z/=d;
    float sign=(pose[12]*(-z)+pose[14]*x)>0.f?1.f:-1.f;
    const float across=notice.route==1842 ? 2.75f : 1.43f;
    e[19]+=across*x-.68f*z*sign;
    e[27]+=across*z+.68f*x*sign;
    if(fp){
        // Keep the floating copy inside the actual field of view. The
        // previous offset placed it almost 65 degrees off the boresight.
        float dx=0.f,dy=0.f,dz=0.f;
        for(int i=0;i<3;i++){dx+=pose[i]*pose[i];dy+=pose[4+i]*pose[4+i];dz+=pose[12+i]*pose[12+i];}
        if(!(dx>.05f && dy>.05f && dz>.45f && dz<2.f))return;
        // A gun blocks the lower-right quadrant at hip fire. ADS occupies
        // the center. Compress the projection along the sight line at steep
        // angles, preserving angular size and real depth testing.
        float focal=sqrtf(dy);
        bool scoped=focal>2.82f;
        float sx=scoped?.585f:-.307f,sy=scoped?.105f:.21f;
        float pitch=fmaxf(0.f,-pose[13]/sqrtf(dz));
        float span=scoped?2.22f:2.68f;
        float depth=fminf(3.26f,1.22f/(pitch+.45f));
        float scale=depth/(span*focal);
        for(int i=0;i<3;i++){
            for(int j=0;j<3;j++)e[16+i*4+j]*=scale;
            e[19+i*4]=pose[28+i]+depth*(pose[12+i]/sqrtf(dz)+
                     sx*pose[i]/dx+sy*pose[4+i]/dy)-(i==1?1.11f*scale:0.f);
        }
#ifdef TRACE_ROSTER
        if(ticks%30==0)LOGI("H113Replay40 firstPerson frame=%u shadowAge=%ld depth=%.3f",ticks,seq-mirror40_cast.seq,depth);
#endif
    }
    if(notice.route==1842 && notice.launch && notice.due>=notice.start
         && notice.due>=now-.15 && notice.due<=now+.31){
        if(predicted!=notice.due){
            predicted=notice.due;
            departure=now;
            mirror_grip40(e,source);
#ifdef TRACE_ROSTER
            LOGI("H113Replay40 wave=%u lead=%.3f from=(%.2f %.2f %.2f) to=(%.2f %.2f %.2f)",
                notice.launch,predicted-departure,source[0],source[1],source[2],
                notice.destination[0],notice.destination[1],notice.destination[2]);
#endif
        }
        if(predicted>departure){
            memcpy(e+952,source,sizeof source);
            e[955]=(float)fmin(1.,(now-departure)/(predicted-departure));
            memcpy(e+956,notice.destination,12);
            e[959]=(float)(notice.launch%3+1);
        }
    }
#ifdef TRACE_ROSTER
    if(ticks++%10==0)
        LOGI("H113Replay40 body frame=%u lag=%.3f right=(%.3f %.3f) bones=%.4f,%.4f,%.4f",
             ticks,now-notice.start,x,z,e[32+22*12+3],e[32+49*12+7],e[32+48*12+11]);
#endif
    m_emit(cb,p,extra,0);
}

static void mirror_fp40(VkCommandBuffer cb,mpipe *p,long seq,const float *vp){
    if(model_target!=(113*256+90) || !echo_profile40() || !vp)return;
    float out[1024]={0};
    memcpy(out,vp,31*sizeof(float));
    out[31]=2.f;
    out[1020]=(float)(GetTickCount64()%60000)*.001f;
    if(mirror40_cast.seq>0 && seq>=mirror40_cast.seq && seq-mirror40_cast.seq<=2)
        memcpy(out+32,mirror40_cast.bones,sizeof(mirror40_cast.bones));
    else mirror40_stance(out+32,out[1020]);
    echo_body40(cb,p,seq,out);
}
