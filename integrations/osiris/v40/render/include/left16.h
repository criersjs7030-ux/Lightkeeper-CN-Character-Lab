#pragma once
// Optional end-of-pass bridge. No state survives a change of actor or a menu.
// Never draw a gun, an entire hand pair, or a second copy over a normal frame.
static _Thread_local struct {
    long armSeq,seen,armed,late,done;
    VkCommandBuffer cb;
    VkPipeline pipeline;
    float arm[1024],eye[3];
} c16f;
static void c16begin(VkCommandBuffer cb,VkSubpassContents contents){
    c16f.cb=contents==VK_SUBPASS_CONTENTS_INLINE?cb:NULL;
    c16f.armed=c16f.late=0;
    c16f.pipeline=0;
    if(model_target!=((113<<8)|90))c16f.armSeq=0;
}
static void c16watch(VkCommandBuffer cb,long seq,unsigned n){
    if(model_target!=((113<<8)|90)){c16f.armSeq=0;return;}
    if(n==17229||n==12024||n==17814||n==39021){c16f.seen=seq;return;}
    if(!c16f.armSeq||seq<=c16f.armSeq||seq-c16f.armSeq>42||c16f.seen==seq||
       c16f.cb!=cb||mr.cb!=cb||!mr.pipe||gpu.ready!=1||fp_ready!=1)return;
    mpipe r;
    if(n!=576 && n!=7041)return;
    if(!v40_bound(&r)||r.colors!=5||r.stride!=24)return;
    if(n==576&&r.vs==0x3e207b6e&&r.fs==0x76e5588e&&r.replacement){
        const float *u=m_pose();if(!u)return;
        float delta=0,alignment=0;
        for(int i=0;i<3;i++){
            float d=u[4+i]-c16f.arm[28+i];
            delta+=d*d;
            alignment+=u[1568+i]*c16f.arm[12+i];
        }
        // Camera still close to the helmet, and not swinging away into TPS.
        if(!(delta<.09f && alignment>.91f))return;
        memcpy(c16f.eye,u+4,12);c16f.armed=seq;c16f.pipeline=r.replacement;
    }else if(n==7041&&c16f.armed==seq&&r.vs==0xb8e1d660&&r.fs==0xf60e8390)c16f.late=seq;
}
static void c16finish(VkCommandBuffer cb){
    long seq=model_seq;
    if(model_target!=((113<<8)|90)||c16f.cb!=cb||mr.cb!=cb||c16f.seen==seq||c16f.done==seq||
       seq<=0||c16f.armed!=seq||c16f.late!=seq||!c16f.pipeline||!mr.pipe||!mr.ibo||!mr.vbo[0]||
       !mr.s[0]||!mr.s[1]||!mr.lay[0]||!mr.lay[1]||gpu.ready!=1||fp_ready!=1)return;
    // Rebuild from the unmodified FP palette, never from the previous correction.
    float posed[1024];memcpy(posed,c16f.arm,sizeof posed);
    float d[3];
    for(int j=0;j<3;j++){
        d[j]=c16f.eye[j]-posed[28+j];
        posed[19+4*j]+=d[j];posed[28+j]=c16f.eye[j];
    }
    for(int k=0;k<16;k+=4)posed[k+3]-=posed[k]*d[0]+posed[k+1]*d[1]+posed[k+2]*d[2];
    if(cast16_motion(posed,true,seq)<.05f)return;
    // This pass is only for a verified recent first-person palette.
    if(!g20length((unsigned)c16_selected))return;
    unsigned slot=gpu.slot++%128;
    memcpy(gpu.pose.data+4096ull*slot,posed,sizeof posed);
    const VkDeviceSize zero=0;
    M_FN(CmdBindPipeline)(cb,0,c16f.pipeline);
    M_FN(CmdBindDescriptorSets)(cb,0,gpu.layout,0,1,&gpu.set,0,0);
    M_FN(CmdBindVertexBuffers)(cb,0,1,&fp_vertices.buf,&zero);
    M_FN(CmdBindIndexBuffer)(cb,fp_index.buf,0,VK_INDEX_TYPE_UINT32);
    M_FN(CmdDrawIndexed)(cb,C16_LEFT_COUNT,1,FP_ALL_COUNT,0,slot);
    // Restore every binding disturbed by the draw. No changes to viewport,
    // scissor, depth bias, push constants, or non-graphics state.
    M_FN(CmdBindPipeline)(cb,0,mr.pipe);
    for(unsigned j=0;j<6;j++)if(mr.s[j] && mr.lay[j])
        M_FN(CmdBindDescriptorSets)(cb,0,mr.lay[j],j,1,&mr.s[j],mr.nd[j],mr.dd[j]);
    M_FN(CmdBindVertexBuffers)(cb,0,1,mr.vbo,mr.vb);
    M_FN(CmdBindIndexBuffer)(cb,mr.ibo,mr.ib,mr.it);
    c16f.done=seq;
#ifdef TRACE_ROSTER
    LOGI("Cast16 left-only skill=%d seq=%ld prior=%ld",c16_selected,seq,c16f.armSeq);
#endif
}
