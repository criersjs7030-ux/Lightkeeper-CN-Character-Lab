#pragma once
#include "lod23.h"
#include <stdint.h>
#include <math.h>
/* The test server publishes this 16-byte record for its local actor.
   A movement event narrows the search. It never chooses the owner. */
typedef struct {uint32_t magic,skill;double stamp;} B23Notice;
_Static_assert(sizeof(B23Notice)==16, "dawn23 wire");
typedef struct {
    long checked,record,anchor;
    B23Notice notice;
    uint64_t when;
    float center[3];
    actor_draw mid[3];
    uint64_t age[3];
    long alternate[3];
    uint64_t alternateMS[3], firstMS[3];
} B23Frame;
static _Thread_local B23Frame b23f;
static int b23_mid(unsigned n){return n==27153 || n==6006 || n==3360;}
static int b23_alt(mpipe p){
    return p.colors==1 && p.stride==24 && p.vs==0x37276d6e && p.fs==0x868d81ca;
}
static unsigned b23_event(B23Notice rec,double now){
    double dt=now-rec.stamp;
    if(rec.magic!=0x334e5744u || !(rec.stamp>0) || !(dt>=0))return 0;
    double duration=rec.skill==2204?.98:rec.skill==2207?1.80:
                    rec.skill==171?1.80:rec.skill==1849?1.20:rec.skill==2208?.62:0.;
    return duration>0 && dt<=duration ? rec.skill:0;
}
#ifdef FIELD23_TEST
static B23Notice mock23;
static B23Notice b23_read(void){return mock23;}
#else
static B23Notice b23_read(void){
    B23Notice r={0};
    HANDLE f=CreateFileW(L"runtime\\dawn23.bin",GENERIC_READ,
         FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f!=INVALID_HANDLE_VALUE){
        unsigned char data[17];
        DWORD got=0;
        if(ReadFile(f,data,sizeof data,&got,NULL) && got==sizeof r)
            memcpy(&r,data,sizeof r);
        CloseHandle(f);
    }
    return r;
}
#endif
static unsigned b23_skill(long seq){
    if(b23f.record!=seq){
        b23f.record=seq;
        b23f.notice=b23_read();
    }
    return b23_event(b23f.notice,w20_clock());
}
static void b23_tick(long seq){
    if(!b22f.active || seq<=0 || tr17_lastMenu==seq){
        if(b23f.checked)b23f=(B23Frame){0};
        return;
    }
    if(b23f.checked==seq)return;
    if(seq<b23f.checked || seq-b23f.checked>2)b23f=(B23Frame){0};
    b23f.checked=seq;
}
enum {B23_LOD,B23_SKIN,B23_DASH,B23_DUPE,B23_REJECT,B23_NOEVENT,B23_UNSEEN,B23_MAX};
static void b23_note(long seq,unsigned n,mpipe p,unsigned event,unsigned kind){
    static _Thread_local long last[B23_MAX];
    if(last[kind] && seq>=last[kind] && seq-last[kind]<18)return;
    last[kind]=seq;
    const char *names[B23_MAX]={"lod","solar","single","duplicate","foreign","expired","unknown"};
    LOGI("Field23 %s seq=%ld part=%u skill=%u vs=%08x fs=%08x streams=%u",
          names[kind],seq,n,event,p.vs,p.fs,p.fireStreams);
}
/* Keep a world-space contact point, not a frozen character pose. */
static void b23_anchor(long seq,const float *p){
    if(!b22_local(seq))return;
    b23f.anchor=seq;
    b23f.when=GetTickCount64();
    for(unsigned i=0;i<3;i++)b23f.center[i]=p[19+4*i];
}
static int b23_edge(const float *u,int parent,int child,float x,float y,float z){
    const float *a=u+20+12*b23_joint[parent], *b=u+20+12*b23_joint[child];
    float d=0;
    for(int i=0;i<12;i+=4){
        float f=(a[i]-b[i])*x+(a[i+1]-b[i+1])*y+(a[i+2]-b[i+2])*z+a[i+3]-b[i+3];
        d+=f*f;
    }
    return d<.000025f;
}
static int b23_rig(const float *u){
    /* Pelvis, spine and both shoulders must meet at the same point in
       the current animation. A high-detail palette fails these checks. */
    for(int i=0;i<68;i++){
        const float *a=u+20+12*b23_joint[i];
        float scale=a[0]*a[0]+a[1]*a[1]+a[2]*a[2];
        if(!(scale>.90f && scale<1.03f))return 0;
        for(int k=0;k<12;k++)if(!(fabsf(a[k])<20.f))return 0;
    }
    return b23_edge(u,48,4,0,1.0910353f,-.0118021f)
        && b23_edge(u,28,42,0,1.2893521f,.0021122f)
        && b23_edge(u,59,22,.185738f,1.484717f,.026679f)
        && b23_edge(u,63,49,-.185738f,1.484720f,.026679f)
        && b23_edge(u,48,5,.111900f,1.004350f,-.030107f)
        && b23_edge(u,48,65,-.111900f,1.004350f,-.030107f);
}
static int b23_near(const float *u,long seq,unsigned event){
    if(!u || !b22_local(seq))return 0;
    const float *p=u+1556;
    for(int i=0;i<28;i++)if(!(fabsf(p[i])<1.e6f))return 0;
    float x=p[19],y=p[23],z=p[27];
    float w=p[12]*x+p[13]*y+p[14]*z+p[15];
    float h=p[0]*x+p[1]*y+p[2]*z+p[3];
    float dx=x-u[4],dy=y-u[5],dz=z-u[6];
    float dist=dx*dx+dy*dy+dz*dz;
    /* Mid-detail field camera, near its own view axis. Never claim the
       world LOD merely because another character uses the same mesh. */
    if(!(dist>18.f && dist<121.f && w>2.f && fabsf(h)<.40f*w))return 0;
    uint64_t ms=GetTickCount64();
    if(b23f.anchor>0 && seq>=b23f.anchor && seq-b23f.anchor<=5 &&
       ms>=b23f.when && (ms-b23f.when<=140
#ifndef FIELD23_TEST
        || (event==171 && echo_profile40() && seq-b23f.anchor<=2 && ms-b23f.when<=750)
#endif
       )){
        float bound=.32f+.080f*(float)(ms-b23f.when>140?140:ms-b23f.when);
        dx=x-b23f.center[0];dy=y-b23f.center[1];dz=z-b23f.center[2];
        return dx*dx+dy*dy+dz*dz<bound*bound;
    }
#ifndef FIELD23_TEST
    if(event==171 && echo_profile40() && model_target==(113*256+90) &&
       b23f.anchor && seq>=b23f.anchor && seq-b23f.anchor<60 && ms>=b23f.when &&
       ms-b23f.when<1200 && fabsf(h)<.21f*w){
        // The player's own body may disappear briefly in a camera cut.
        float a=x-b23f.center[0],b=y-b23f.center[1],c=z-b23f.center[2];
        if(a*a+b*b+c*c<100.f)return 1;
    }
#endif
    /* The first third-person frame can arrive before any high-detail body. */
    return (event==171 || event==1849) && fp_last_arms>0 &&
           seq>=fp_last_arms && seq-fp_last_arms<=3 && fabsf(h)<.12f*w;
}
static int b23_layer(VkCommandBuffer cb,long seq,unsigned n,mpipe p,int mid,unsigned event){
    int k=mid?(n==27153?0:n==3360?1:2):m_part(n);
    actor_draw a=mid?b23f.mid[k]:base_part[k];
    uint64_t ms=mid?b23f.age[k]:b22f.age[k];
    if(!b22_exact(a) || a.sequence<=0 || a.sequence>seq)return 0;
    /* Q may temporarily have the single-attachment layer ONLY. Follow a
       continuous chain of exactly matching parts, never the old pose. A
       chain cannot start without a recent color draw, survive a gap or
       change geometry. The material uses its own fresh animation. */
    int alt=!mid && b23_alt(p);
    uint64_t now=GetTickCount64();
    int first=b22_recent(seq,a.sequence,ms);
    int chain=alt && event && a.sequence<=b23f.alternate[k] &&
              b22_recent(seq,b23f.alternate[k],b23f.alternateMS[k]) &&
              now>=b23f.firstMS[k] && now-b23f.firstMS[k]<=1800;
    int leading=alt && first && last_solar>0 && seq>=last_solar && seq-last_solar<=2;
    if(!first && !chain)return 0;
    if(!event && !leading && a.sequence!=seq)return 0;
    if(k==0){
        unsigned streams=p.fireStreams;
        VkDeviceSize offset=mid?gpu.shadow_skin+8ull*gpu.fire_v:40ull*gpu.fire_v;
        if((streams==7 || streams==5) && m_cutout(cb,streams,gpu.solar.buf,offset,false)){
            if(!b23_alt(p))last_solar=seq;
            b23_note(seq,n,p,event,b23_alt(p)?B23_DASH:B23_SKIN);
        }else if(a.sequence==seq){
            /* Color already emitted for the same part; an unsupported
               secondary layer must not reintroduce its host silhouette. */
            b23_note(seq,n,p,event,B23_DUPE);
        }else return 0;
    }
    if(alt){
        if(first)b23f.firstMS[k]=ms;
        b23f.alternate[k]=seq;
        b23f.alternateMS[k]=now;
    }
    return 1;
}
static bool b23_draw(VkCommandBuffer cb,unsigned n,long seq,mpipe p){
    if(!b22_local(seq) || m8_showcase || m8_talent || m8_relic)return false;
    int mid=b23_mid(n);
    if(!mid && !(b22_part(n) && b23_alt(p)))return false;
    unsigned event=b23_skill(seq);
#ifndef FIELD23_TEST
    // The V40 super's far camera keeps the medium mesh long after the brief
    // entry gesture ends. Refresh from the local super clock, on h113 only.
    if(mid && model_target==113*256+90 && (!event || event==2207 || event==2204)){
        int ms=0;bool active=false,muted=false;
        int route=current_route28(&ms,&active,&muted);
        if(active && route==1842 && echo_profile40())event=171;
    }
#endif
    if(!mid){
        int ok=b23_layer(cb,seq,n,p,0,event);
        if(!ok)b23_note(seq,n,p,event,B23_UNSEEN);
        return ok!=0;
    }
    if(!event){b23_note(seq,n,p,event,B23_NOEVENT);return false;}
    if(p.stride!=24)return false;
    if(b23_alt(p) || (p.vs==0x36644d17 && p.fs==0x09bb9647 && (p.colors==1 || p.colors==5)))
        return b23_layer(cb,seq,n,p,1,event)!=0;
    if(p.vs!=0x3e207b6e || p.fs!=0x76e5588e || !p.replacement ||
       p.colors!=5 || !mr.s[0] || !mr.s[1]){
        b23_note(seq,n,p,event,B23_UNSEEN);return false;
    }
    const float *u=m_pose();
    int k=n==27153?0:n==3360?1:2;
    int owned=b23_near(u,seq,event);
#ifndef FIELD23_TEST
    // A fast plunge may move beyond the ordinary anchor radius for one
    // frame. Keep only the exact, recently confirmed local mesh and rig.
    if(!owned && u && event==171 && echo_profile40() && model_target==(113*256+90)
       && b23f.anchor>0 && seq>=b23f.anchor && seq-b23f.anchor<=12
       && b23f.mid[k].sequence>0 && seq>=b23f.mid[k].sequence
       && seq-b23f.mid[k].sequence<=12 && b22_exact(b23f.mid[k])
       && GetTickCount64()-b23f.when<=750 && GetTickCount64()-b23f.age[k]<=750){
        const float *v=u+1556;
        float a=v[19],b=v[23],c=v[27];
        float w=v[12]*a+v[13]*b+v[14]*c+v[15];
        float x=v[0]*a+v[1]*b+v[2]*c+v[3];
        float da=a-b23f.center[0],db=b-b23f.center[1],dc=c-b23f.center[2];
        owned=w>1.5f && w<12.f && fabsf(x)<.40f*w && da*da+db*db+dc*dc<42.25f;
    }
#ifdef TRACE_ROSTER
    if(!owned && !k && u && event==171 && seq%18==0){
        const float *v=u+1556;
        LOGI("Field23 plunge seq=%ld prev=%ld same=%d at=(%.2f %.2f %.2f) anchor=(%.2f %.2f %.2f)",seq,b23f.anchor,
             b22_exact(b23f.mid[k]),v[19],v[23],v[27],b23f.center[0],b23f.center[1],b23f.center[2]);
    }
#endif
#endif
    if(!owned || (!k && !b23_rig(u))){
        b23_note(seq,n,p,event,B23_REJECT);return false;
    }
    b23f.mid[k]=(actor_draw){seq,mr.vbo[0],mr.ibo,mr.vb[0],mr.ib};
    b23f.age[k]=GetTickCount64();
    if(k)return true;
    unsigned slot=(gpu.slot++)%128;
    float *pose=(float*)(gpu.pose.data+slot*4096);
    memcpy(pose,u+1556,28*sizeof(float));
    memcpy(pose+28,u+4,12);
    pose[31]=event==1849?0.f:-1.f;
    for(unsigned i=0;i<68;i++)memcpy(pose+32+i*12,u+20+12*b23_joint[i],48);
    pose[1020]=(float)(GetTickCount64()%60000)*.001f;
    pose[1008]=pose[1009]=pose[1010]=pose[1011]=0.f;
    b23_anchor(seq,pose);
    unsigned flights=w20_update(seq,pose,pose);
    m_emit(cb,&p,slot,flights);
    echo_body40(cb,&p,seq,pose);
    b23_note(seq,n,p,event,B23_LOD);
    return true;
}
