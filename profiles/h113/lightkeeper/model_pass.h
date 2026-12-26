#include "owner.h"
extern volatile LONG model_seq,model_target;
extern VkDevice model_dev;
extern VkPhysicalDeviceMemoryProperties model_memory;
extern PFN_vkGetDeviceProcAddr model_proc;
static table mps,mss,msh;
typedef struct {
    unsigned int vs,fs,colors,stride,fireStreams,shadowStreams;
    bool shadowCull;
    VkPipeline replacement;
} mpipe;
typedef struct {
    struct {VkBuffer buf; VkDeviceSize off,len; int dyn; } b[12];
} mset;
typedef struct {
    VkCommandBuffer cb;
    VkPipeline pipe;
    VkBuffer vbo[8],ibo;
    VkDeviceSize vb[8],ib;
    VkIndexType it;
    VkDescriptorSet s[6];
    uint32_t dd[6][12],nd[6];
    VkPipelineLayout lay[6];
} mrec;
static _Thread_local mrec mr;
static void m_cb(VkCommandBuffer cb){if(mr.cb!=cb){memset(&mr,0,sizeof mr);mr.cb=cb;}}
static SYSV void h_CmdBindVertexBuffers(VkCommandBuffer cb,uint32_t b,uint32_t n,const VkBuffer *buf,const VkDeviceSize *off){
    m_cb(cb);
    for(unsigned j=0;j<n&&j+b<8;j++){mr.vbo[j+b]=buf[j];mr.vb[j+b]=off[j];}
    NEXT(CmdBindVertexBuffers,cb,b,n,buf,off);
}
static SYSV void h_CmdBindIndexBuffer(VkCommandBuffer cb,VkBuffer b,VkDeviceSize off,VkIndexType it){
    m_cb(cb);mr.ibo=b;mr.ib=off;mr.it=it;
    NEXT(CmdBindIndexBuffer,cb,b,off,it);
}
static void m_update(uint32_t n,const VkWriteDescriptorSet *w){
    AcquireSRWLockExclusive(&g_lock);
    for(unsigned i=0;i<n;i++){
        if(w[i].dstArrayElement || !w[i].pBufferInfo || w[i].dstBinding>=12 || w[i].descriptorType<6 || w[i].descriptorType>9)continue;
        mset *s=put(&mss,(uint64_t)w[i].dstSet,sizeof(mset));
        for(unsigned k=0;k<w[i].descriptorCount && w[i].dstBinding+k<12;k++){
            const VkDescriptorBufferInfo *f=w[i].pBufferInfo+k;
            __typeof__(s->b[0]) *b=&s->b[w[i].dstBinding+k];
            b->buf=f->buffer;b->off=f->offset;b->len=f->range;b->dyn=w[i].descriptorType>=8;
        }
    }
    ReleaseSRWLockExclusive(&g_lock);
}
static void m_sets(VkCommandBuffer cb,VkPipelineLayout lay,unsigned first,unsigned n,const VkDescriptorSet*sets,unsigned nd,const unsigned *dyn){
    m_cb(cb);unsigned at=0;
    for(unsigned j=0;j<n&&j+first<6;j++){
        int id=j+first;mr.s[id]=sets[j];mr.lay[id]=lay;
        unsigned count=0;
        if(nd && n==1)count=nd;
        else if(nd>at){
            set_info a;
            if(get(&g_sets,(uint64_t)sets[j],&a,sizeof a))count=__builtin_popcountll(a.dynamic);
        }
        if(count>12||at+count>nd){mr.s[id]=VK_NULL_HANDLE;continue;}
        mr.nd[id]=count;
        if(count)memcpy(mr.dd[id],dyn+at,count*4);
        at+=count;
    }
}
static void m_module(VkShaderModule mod,const VkShaderModuleCreateInfo*ci){
    const uint32_t *w=ci->pCode;
    unsigned size=ci->codeSize/4,id=2166136261;
    for(unsigned i=0;i<size;i++)id=(id^w[i])*16777619;
    SET(msh,mod,id);
}
#include "mesh_gpu.h"
static void m_pipeline(VkDevice dev,VkPipeline handle,const VkGraphicsPipelineCreateInfo *ci){
    mpipe p={0};
    p.colors=ci->pColorBlendState?ci->pColorBlendState->attachmentCount:0;
    p.stride=ci->pVertexInputState&&ci->pVertexInputState->vertexBindingDescriptionCount?ci->pVertexInputState->pVertexBindingDescriptions[0].stride:0;
    for(unsigned j=0;j<ci->stageCount;j++){
        unsigned id=0;
        get(&msh,(uint64_t)ci->pStages[j].module,&id,4);
        if(ci->pStages[j].stage==VK_SHADER_STAGE_VERTEX_BIT)p.vs=id;
        if(ci->pStages[j].stage==VK_SHADER_STAGE_FRAGMENT_BIT)p.fs=id;
    }

    if(dev==model_dev && (p.vs==0x3e207b6e||p.vs==0xa0257461)&&p.fs==0x76e5588e)p.replacement=m_make(ci);
    // The first few frames of the cast use the five-attachment pass.
    // The same skin and solar shaders then move to a single attachment.
    bool solar=p.vs==0x36644d17 && p.fs==0x09bb9647 && (p.colors==1||p.colors==5);
    bool shadow=p.vs==0x57328f53 && p.fs==0xf2be3069 && !p.colors;
    if((solar||shadow) && ci->pVertexInputState){
        const VkPipelineVertexInputStateCreateInfo *vi=ci->pVertexInputState;
        const unsigned strides[3]={24,16,8};
        unsigned streams=0;
        for(unsigned j=0;j<vi->vertexBindingDescriptionCount;++j){
            const VkVertexInputBindingDescription *in=&vi->pVertexBindingDescriptions[j];
            if(in->binding<3 && in->stride==strides[in->binding] && !in->inputRate)
                streams|=1u<<in->binding;
        }
        if(solar)p.fireStreams=streams;
        if(shadow && streams==7 && vi->vertexBindingDescriptionCount==3)p.shadowStreams=streams;
        if(p.shadowStreams && ci->pRasterizationState)
            p.shadowCull=ci->pRasterizationState->cullMode!=VK_CULL_MODE_NONE;
    }
    SET(mps,handle,p);
}
#include "mesh_draw.h"
