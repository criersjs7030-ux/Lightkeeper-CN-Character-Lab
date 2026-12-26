#pragma once
#include "fp_regions.h"

// Reuse the full-body vertices and materials. Upload the arm index list
// once to avoid issuing 30 individual draw calls when looking down sights.
static mbuf fp_index;
static volatile LONG fp_ready;
static _Thread_local long fp_last_arms;
enum { FP_ALL_COUNT=FP_INDEX_COUNT+FP_LEG_COUNT };
static bool fp_init(void){
    if(!gpu.mesh.data || gpu.nv!=24277 || gpu.ni!=113319)return false;
    const uint32_t *src=(const uint32_t *)(gpu.mesh.data+64ull*gpu.nv);
    if(!m_alloc(&fp_index,FP_ALL_COUNT*sizeof(uint32_t),VK_BUFFER_USAGE_INDEX_BUFFER_BIT))return false;
    uint32_t *dst=(uint32_t *)fp_index.data;
    unsigned count=0;
    for(unsigned j=0;j<sizeof(fp_runs)/sizeof(fp_runs[0]);++j){
        const unsigned first=fp_runs[j][0],length=fp_runs[j][1];
        if(first+length>gpu.ni || count+length>FP_ALL_COUNT)return false;
        memcpy(dst+count,src+first,length*sizeof(*src));
        count+=length;
    }
    if(count!=FP_ALL_COUNT)return false;
    LOGI("h113 first person mesh ready, %u arm and %u leg indices",FP_INDEX_COUNT,FP_LEG_COUNT);
    return true;
}
static bool fp_bindable(void){
    if(!InterlockedCompareExchange(&fp_ready,0,0)){
        AcquireSRWLockExclusive(&m_graphics_lock);
        if(!fp_ready)InterlockedExchange(&fp_ready,fp_init()?1:-1);
        ReleaseSRWLockExclusive(&m_graphics_lock);
    }
    return fp_ready>0;
}
static void fp_emit(VkCommandBuffer cb,const mpipe *p,unsigned slot,bool legs){
    const VkDeviceSize zero=0;
    M_FN(CmdBindPipeline)(cb,0,p->replacement);
    M_FN(CmdBindDescriptorSets)(cb,0,gpu.layout,0,1,&gpu.set,0,0);
    M_FN(CmdBindVertexBuffers)(cb,0,1,&gpu.mesh.buf,&zero);
    M_FN(CmdBindIndexBuffer)(cb,fp_index.buf,0,VK_INDEX_TYPE_UINT32);
    M_FN(CmdDrawIndexed)(cb,legs?FP_LEG_COUNT:FP_INDEX_COUNT,1,legs?FP_INDEX_COUNT:0,0,slot);
    M_FN(CmdBindPipeline)(cb,0,mr.pipe);
    for(unsigned j=0;j<2;++j)M_FN(CmdBindDescriptorSets)(cb,0,mr.lay[j],j,1,&mr.s[j],mr.nd[j],mr.dd[j]);
    M_FN(CmdBindVertexBuffers)(cb,0,1,mr.vbo,mr.vb);
    M_FN(CmdBindIndexBuffer)(cb,mr.ibo,mr.ib,mr.it);
}

// First person uses its own local projection at row 5 and its palette
// starts at row 9. The 34 hand bones are contiguous, left hand first.
// The other draw contributes the upper arms and forearm twist bones.
// In the sample the two draws swapped order during a weapon transition.
static bool fp_draw(VkCommandBuffer cb,unsigned n,long seq){
    mpipe p;
    if(!get(&mps,(uint64_t)mr.pipe,&p,sizeof p) || !p.replacement ||
       p.fs!=0x76e5588e || p.stride!=24 || p.colors!=5)return false;
    if(n==17814){
        // This leg draw is also used by the menu. Only take it after
        // confirming the local first-person arm pass of the same actor.
        if(p.vs!=0x3e207b6e || fp_last_arms<=0 || seq<fp_last_arms || seq-fp_last_arms>1)return false;
        const float *leg=m_pose();
        if(!leg || !fp_bindable())return false;
        unsigned k=m_slot();
        float *out=(float*)(gpu.pose.data+k*4096);
        memcpy(out,leg+1556,28*sizeof(float));
        memcpy(out+28,leg+4,3*sizeof(float));h113_field(out, m_time(), 0);
        static const unsigned char leg_id[12]={5,20,39,48,4,0,41,11,28,60,65,33};
        for(int j=0;j<12;++j)if(leg_id[j])
            memcpy(out+32+12*leg_id[j],leg+20+12*j,48);
        fp_emit(cb,&p,k,true);
        if(seq%30==0)LOGI("h113 first person legs seq=%ld slot=%u",seq,k);
        return true;
    }
    if(p.vs!=0xa0257461)return false;
    const float *u=m_pose();
    if(!u || !fp_bindable())return false;
    static _Thread_local struct {
        long seq;unsigned mask;
        float hand[34][12],sleeve[10][12];
    } pair;
    if(pair.seq!=seq){pair.seq=seq;pair.mask=0;}
    if(n==12024){memcpy(pair.sleeve,u+36,sizeof pair.sleeve);pair.mask|=1;}
    else if(n==17229){memcpy(pair.hand,u+36,sizeof pair.hand);pair.mask|=2;}
    else return false;
    if(pair.mask!=3)return true;
    pair.mask=0;
    static const unsigned char hand_id[34]={
        52,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64,
        21,25,55,2,23,7,51,47,9,43,1,19,50,31,15,34,54};
    unsigned slot=m_slot();
    float *pose=(float*)(gpu.pose.data+slot*4096);
    memcpy(pose,u+20,16*sizeof(float));
    memcpy(pose+16,u+1572,12*sizeof(float));
    memcpy(pose+28,u+4,3*sizeof(float));h113_field(pose, m_time(), 2);
    for(unsigned i=0;i<34;i++)memcpy(pose+32+12*hand_id[i],pair.hand[i],48);
    memcpy(pose+32+12*49,pair.sleeve[4],48);
    memcpy(pose+32+12*22,pair.sleeve[1],48);
    memcpy(pose+32+12*61,pair.sleeve[3],48);
    memcpy(pose+32+12*57,pair.sleeve[9],48);
    fp_emit(cb,&p,slot,false);
    fp_last_arms=seq;
    if(seq%30==0)LOGI("h113 first person arms seq=%ld slot=%u",seq,slot);
    return true;
}
