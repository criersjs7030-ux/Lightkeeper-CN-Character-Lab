#pragma once
/* Per-draw-thread ownership. The borrowed rig can switch straight from the
   first-person arms to a solar body. Keep no game pointers between frames.
   All stale-data paths are bounded by BOTH a presentation count and time. */
#include <stdint.h>
#include <string.h>

typedef struct {
    unsigned active;
    long checked, serial;
    uint64_t age[3], poseMS;
    long poseSeq;
    float body[848];         /* raw unmodified camera and 68 joints */
} B22Field;
static _Thread_local B22Field b22f;

static int b22_part(unsigned n) {
    return n==39021 || n==4656 || n==17982;
}
static int b22_exact(actor_draw a) {
    return a.vb && a.ib && a.vb==mr.vbo[0] && a.ib==mr.ibo &&
           a.vo==mr.vb[0] && a.io==mr.ib;
}
static int b22_recent(long seq,long stamp,uint64_t when) {
    if(stamp<=0 || seq<stamp || seq-stamp>2)return 0;
    uint64_t now=GetTickCount64();
    return now>=when && now-when<=52;
}
static void b22_tick(long seq,long target,int slots) {
    int active=seq>0 && (slots&TR17_FIELD) && target==((113<<8)|90);
    if(b22f.checked==seq && active==b22f.active)return;
    if(!active || !b22f.active || seq<b22f.checked || seq-b22f.checked>2){
        b22f.poseSeq=b22f.serial=last_solar=0;
        memset(base_part,0,sizeof base_part);
    }
    b22f.checked=seq;
    b22f.active=active;
}
static int b22_local(long seq) {
    return b22f.active && b22f.checked==seq && seq>0 && tr17_lastMenu!=seq &&
        b21_owner(&b21_frame,seq,t17_transitionSlots,model_target)==((113<<8)|90);
}
/* Print only the anonymous rendering event and shader kind, never server
   data. Continuous runs of the same failure produce at most one line / 120f. */
enum { B22_WARM, B22_EARLY, B22_ORDER, B22_CACHED, B22_AUX, B22_UNBOUND,
       B22_NOSKIN, B22_MISS, B22_SHAPE, B22_STREAMS, B22_SEEN, B22_N };
static void b22_note(int why,long seq,unsigned n,mpipe p) {
    static _Thread_local long logged[B22_N];
    long before=logged[why];
    if(before && seq>=before && seq-before<120)return;
    logged[why]=seq;
    const char *names[B22_N]={"warm","arms","order","cached","aux","unbound",
                              "no-pose","mismatch","variant","streams","solar"};
    LOGI("Field22 %s seq=%ld part=%u vs=%08x fs=%08x colors=%u streams=%u",
         names[why],seq,n,p.vs,p.fs,p.colors,p.fireStreams);
}
/* Only an exact field actor can be the source of the backup. Storing it
   before gesture / projectile processing avoids applying either twice. */
static void b22_stash(long seq,unsigned n) {
    int k=m_part(n);
    base_part[k]=(actor_draw){seq,mr.vbo[0],mr.ibo,mr.vb[0],mr.ib};
    b22f.age[k]=GetTickCount64();
    if(k==0)b22f.serial=seq;
}
static void b22_pose(long seq,const float *pose) {
    if(!b22_local(seq))return;
    memcpy(b22f.body,pose,sizeof b22f.body);
    b22f.poseSeq=seq;
    b22f.poseMS=GetTickCount64();
}
static int b22_cached(long seq) {
    return b22_local(seq) && b22_exact(base_part[0]) &&
        b22_recent(seq,b22f.poseSeq,b22f.poseMS) && b22f.poseSeq==b22f.serial &&
        !(fp_last_arms>=b22f.poseSeq && fp_last_arms<seq);
}
/* A flame may be recorded before its color skin or without the color
   descriptors. Only the three field parts, and only a verified solar
   pipeline with the correct, complete set of vertex streams. No guesses
   based only on an index count. Never accept a conflicting live body. */
static int b22_claim_solar(long seq,unsigned n,mpipe p) {
    if(!b22_part(n) || !b22_local(seq) || p.fireStreams!=7 ||
       p.vs!=0x36644d17 || p.fs!=0x09bb9647 || (p.colors!=1 && p.colors!=5) ||
       p.stride!=24 || !mr.vbo[0] || !mr.vbo[1] || !mr.vbo[2] || !mr.ibo)
        return 0;
    int k=m_part(n);
    actor_draw a=base_part[k];
    if(b22_recent(seq,a.sequence,b22f.age[k])) {
        if(!b22_exact(a))return 0;
        return B22_WARM+1;
    }
    /* First color frame after a switch from the verified local arms. A
       rising solar pass can be earlier than even the first body part. */
    if(fp_last_arms>0 && seq>=fp_last_arms && seq-fp_last_arms<=3)
        return B22_EARLY+1;
    /* At least one other verified field part has already arrived. */
    for(int j=0;j<3;j++)if(j!=k && base_part[j].sequence==seq)return B22_ORDER+1;
    return 0;
}
