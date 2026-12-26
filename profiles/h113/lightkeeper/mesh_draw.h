#include "actor.h"
static unsigned m_slot(void){ return (unsigned)InterlockedIncrement(&gpu.slot)&127u; }
static float m_time(void){ return (float)(GetTickCount64()%60000)*.001f; }
static void m_emit(VkCommandBuffer cb,mpipe *p,unsigned slot){
    const VkDeviceSize zero=0;
    M_FN(CmdBindPipeline)(cb,0,p->replacement);
    M_FN(CmdBindDescriptorSets)(cb,0,gpu.layout,0,1,&gpu.set,0,0);
    M_FN(CmdBindVertexBuffers)(cb,0,1,&gpu.mesh.buf,&zero);
    M_FN(CmdBindIndexBuffer)(cb,gpu.mesh.buf,64*gpu.nv,VK_INDEX_TYPE_UINT32);
    M_FN(CmdDrawIndexed)(cb,gpu.ni,1,0,0,slot);
    const float *gem_pose=(const float*)(gpu.pose.data+slot*4096);
    if(gem_pose[1011]>.001f){
        unsigned faces=gem_pose[1012]>.5f?4*36*2:4;
        M_FN(CmdDraw)(cb,3*(20+faces),1,0,slot+128);
    }
    M_FN(CmdBindPipeline)(cb,0,mr.pipe);
    for(unsigned j=0;j<2;j++)M_FN(CmdBindDescriptorSets)(cb,0,mr.lay[j],j,1,&mr.s[j],mr.nd[j],mr.dd[j]);
    M_FN(CmdBindVertexBuffers)(cb,0,1,mr.vbo,mr.vb);
    M_FN(CmdBindIndexBuffer)(cb,mr.ibo,mr.ib,mr.it);
}
static const float *m_pose_buffer(size_t bytes){
    mset set;
    if(!mr.s[0]||!get(&mss,(uint64_t)mr.s[0],&set,sizeof set))return NULL;
    __typeof__(set.b[0]) b=set.b[0];
    if(!b.buf||b.len!=bytes||(b.dyn&&!mr.nd[0]))return NULL;
    return follow_read(b.buf,b.off+(b.dyn?mr.dd[0][0]:0),b.len);
}
static const float *m_pose(void){return m_pose_buffer(6340);}
#include "fp_arms.h"
// The solar material is a second draw on the actor's exact skinned buffers.
// Confirm the corresponding base draw before substituting geometry. The sword
// and the independent particle systems retain their own draw calls.
typedef struct {long sequence; VkBuffer vb,ib; VkDeviceSize vo,io;} actor_draw;
static _Thread_local actor_draw base_part[6];
static _Thread_local long last_solar;
static int m_part(unsigned n){
    switch(n){
    case 39021:return 0; case 4656:return 1; case 17982:return 2;
    case 27153:return 3; case 3360:return 4; case 6006:return 5;
    default:return -1;
    }
}
// Draw the cutout silhouette using the caller's lighting pass and animation.
// A reduced skeleton can supply its own compact stream of skin weights.
static bool m_cutout(VkCommandBuffer cb,unsigned streams,VkBuffer skin,VkDeviceSize skin_offset,bool double_side){
    if((streams&5)!=5 || !gpu.fire_i || !skin)return false;
    const VkDeviceSize offsets[3]={0,24ull*gpu.fire_v,skin_offset};
    const VkBuffer buffers[3]={gpu.solar.buf,gpu.solar.buf,skin};
    for(unsigned j=0;j<3;j++)if((streams&(1u<<j))&&!mr.vbo[j])return false;
    for(unsigned j=0;j<3;j++)if(streams&(1u<<j))
        M_FN(CmdBindVertexBuffers)(cb,j,1,&buffers[j],&offsets[j]);
    M_FN(CmdBindIndexBuffer)(cb,gpu.solar.buf,48ull*gpu.fire_v,VK_INDEX_TYPE_UINT32);
    M_FN(CmdDrawIndexed)(cb,gpu.fire_i*(double_side?2:1),1,0,0,0);
    for(unsigned j=0;j<3;j++)if(streams&(1u<<j))
        M_FN(CmdBindVertexBuffers)(cb,j,1,&mr.vbo[j],&mr.vb[j]);
    M_FN(CmdBindIndexBuffer)(cb,mr.ibo,mr.ib,mr.it);
    return true;
}
static bool m_solar(VkCommandBuffer cb,unsigned n,long seq,unsigned streams,int part){
    actor_draw a=base_part[part];
    if(a.sequence!=seq || a.vb!=mr.vbo[0] || a.ib!=mr.ibo || a.vo!=mr.vb[0] || a.io!=mr.ib)
        return false;
    if((streams&5)!=5 || !gpu.fire_i)return false;
    bool body=part==0 || part==3;
    if(body){
        VkDeviceSize offset=part==3 ? gpu.lod_skin : 40ull*gpu.fire_v;
        if(!m_cutout(cb,streams,gpu.solar.buf,offset,false))return false;
        last_solar=seq;
    }
    if(seq%30==0)LOGI("h113 solar seq=%ld part=%u indices=%u",seq,n,body?gpu.fire_i:0);
    return true;
}
// The field shadow draw comes before the actor's color pass. Its own
// 93-joint pose and light matrix are already current, even while airborne.
static bool m_shadow(VkCommandBuffer cb,unsigned n,long seq){
    mpipe p;
    if(!get(&mps,(uint64_t)mr.pipe,&p,sizeof p) || !p.shadowStreams ||
       !gpu.shadow_skin || !mr.vbo[1] || !mr.vbo[2])return false;
    const float *u=m_pose_buffer(6256);
    if(!u)return false;
    if(n==5976)return true; // caller verified the stowed relic
    // Also check the scale of the actor's pelvis and the last joint in
    // each palette. Avoid consuming unrelated small scene meshes.
    unsigned first=n==3342?34:13, last=n==3342?92:34;
    for(unsigned j=first;j<=last;j+=last-first){
        const float *r=u+12*j;
        float s=r[0]*r[0]+r[1]*r[1]+r[2]*r[2];
        if(!(s>.90f && s<1.03f))return false;
    }
    // The 312-index accessory shares the pelvis and world transform.
    // The cutout mesh includes both head and garment, so draw only once.
    if(n==3342 && !m_cutout(cb,p.shadowStreams,gpu.solar.buf,gpu.shadow_skin,p.shadowCull))return false;
    return true;
}

// A fixed overview camera independent of any game animation data.
// Right-handed perspective, 15 degree vertical field, 16:9, reverse Z.
static void m_overview(float *pose) {
    h113_preview(pose, m_time());
    const float y=7.59575f, x=y*(9.f/16.f), c=.9988061f, s=.0488498f;
    const float camera[32]={
        x,0,0,-x*.20f,
        0,y*c,-y*s,-y*(1.5f*c-8.3f*s),
        0,.00719f*s,.00719f*c,.200f-.00719f*(1.5f*s+8.3f*c),
        0,-s,-c,1.5f*s+8.3f*c,
        .96f,0,0,0, 0,.96f,0,0, 0,0,.96f,0,
        .2f,1.5f,8.3f,1.f
    };
    memcpy(pose,camera,sizeof camera);
}

// The host's preview sword and the field Super share a mesh. Preview-only
// emitters can precede the body. Use the previous frame until the next field
// draw. The UI glyph, caption and nine-slice pipelines are never filtered.
static volatile LONG overview_frame;
static bool m_overview_fx(VkCommandBuffer cb,unsigned n,bool indexed) {
    if (model_target!=113 || gpu.ready!=1 || !mr.pipe || cb!=mr.cb) return false;
    LONG overview=InterlockedCompareExchange(&overview_frame,0,0),seq=model_seq;
    if (overview<=0 || seq<overview || seq-overview>1) return false;
    mpipe p;
    if (!get(&mps,(uint64_t)mr.pipe,&p,sizeof p)) return false;
    if (n==24264 && (p.vs==0x241f254f || p.vs==0xcf8d1b62)) {
        if (seq%120==0) LOGI("h113 overview sword omitted at frame %ld",seq);
        return true;
    }
    if ((n==10797 || n==378) &&
        (p.vs==0x3e207b6e || p.vs==0xcf8d1b62 || p.vs==0xb9fdcb0c)) return true;
    if (n==402 && p.vs==0xedccf2cd && p.fs==0x69a0e456) return true;
    if (n==6 && p.vs==0xde48701f && p.fs==0xa466d9dc) return true;
    if (p.colors!=1) return false;
    if (!indexed && p.stride==24 && p.vs==0xab7f1ea9 && p.fs==0x567d29c0) return true;
    if (!indexed && n==6 && p.stride==24 && p.vs==0x536b6d5c && p.fs==0x103a48ff) return true;
    if (indexed && n==6 && p.stride==8 && p.fs==0x48c31a15 &&
        (p.vs==0xe065ef40 || p.vs==0x7712cbd1)) return true;
    // Single-target ribbons and shimmering edges of the host entrance.
    switch (p.vs) {
    case 0x4a3adc11: case 0x57dc2e3e: case 0x95a6416d: case 0xea88678f:
    case 0x491c9fbd: case 0x880fe6db: case 0x0e5c6838: case 0x6caa69a3:
    case 0x67178160: case 0x75fc0788: return true;
    default: return false;
    }
}
static bool m_draw(VkCommandBuffer cb,unsigned n,unsigned instances,unsigned start,int base,unsigned fi){
    if (model_target!=113 || gpu.ready!=1 || !mr.pipe || cb!=mr.cb) return false;
    const LONG seq=model_seq;
    if (m_overview_fx(cb,n,true)) return true;
    if (!mr.vbo[0] || !mr.ibo || !mr.s[0] || !mr.s[1] || instances!=1 || base || start || fi)
        return false;
    if(n==12024 || n==17229 || n==17814){
        if(fp_draw(cb,n,seq)){
            InterlockedExchange(&overview_frame,0);
            return true;
        }
    }
    static _Thread_local long stow_frame;
    bool stowed=stow_frame>0 && seq>=stow_frame && seq-stow_frame<=1;
    if(n==3342 || n==312 || (n==5976 && stowed))return m_shadow(cb,n,seq);
    mpipe p;
    if (!get(&mps,(uint64_t)mr.pipe,&p,sizeof p)) return false;
    if(n==28440){
        bool face=p.vs==0x3589d9b4 && p.fs==0x5235bc33;
        if(face)stow_frame=seq;
        return face || (p.vs==0x252515b5 && p.fs==0xf8c24a6f);
    }
    if(n==24264 && stowed && p.vs==0x241f254f && p.fs==0x0b1ed367 && p.colors==5)return true;

    const int part=m_part(n);
    const bool field=part>=0;
    const bool preview=n==15762 || n==17814 || n==16899 || n==1152;
    if(!field && !preview)return false;
    if(preview && p.vs==0xcf8d1b62 && p.fs==0xf8c24a6f &&
       overview_frame>0 && seq>=overview_frame && seq-overview_frame<=1) return true;
    if(field && p.fireStreams)return m_solar(cb,n,seq,p.fireStreams,part);
    if(!p.replacement || p.vs!=0x3e207b6e || p.fs!=0x76e5588e)return false;
    if(part>=3 && (p.stride!=24 || p.colors!=5))return false;
    const float *u=m_pose();
    if(!u)return false;
    if(field)base_part[part]=(actor_draw){seq,mr.vbo[0],mr.ibo,mr.vb[0],mr.ib};
    // The menu emits separate upper and lower body draws. Submit the full
    // mesh once, on the upper-body draw. The first-person pass took priority.
    if(part!=0 && part!=3 && n!=15762)return true;
    const unsigned slot=m_slot();
    float *pose=(float*)(gpu.pose.data+slot*4096);
    if(preview) {
        InterlockedExchange(&overview_frame,seq);
        m_overview(pose);
    } else {
        InterlockedExchange(&overview_frame,0);
        memcpy(pose,u+1556,28*sizeof(float));
        memcpy(pose+28,u+4,3*sizeof(float));
        if(part==3){
            for(unsigned j=0;j<68;++j)
                memcpy(pose+32+12*j,u+20+12*lod_joint[j],48);
        } else memcpy(pose+32,u+20,68*48);
        bool solar=last_solar>0 && seq>=last_solar && seq-last_solar<=1;
        h113_field(pose,m_time(),solar?-1:0);
    }
    m_emit(cb,&p,slot);
    static _Thread_local long last;
    if(last!=n || seq%300==0)LOGI("h113 model pass %u at frame %ld",n,seq);
    last=n;
    return true;
}
