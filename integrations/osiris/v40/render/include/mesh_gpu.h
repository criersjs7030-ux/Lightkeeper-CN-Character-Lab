#include "body16.h"
#include "model.vert.h"
#include "model.frag.h"
#include "menu_bind.h"
#define M_FN(x) ((PFN_vk##x)model_proc(model_dev,"vk" #x))
#define M_REQUIRE(cmd) do {VkResult result_=(cmd);if(result_!=VK_SUCCESS){LOGW("M8 %s returned %d",#cmd,result_);return false;}}while(0)
typedef struct {VkDeviceMemory mem;VkBuffer buf;unsigned char *data;} mbuf;
static struct {
    mbuf mesh,pose,tex[3],solar;
    uint32_t fire_v,fire_i;
    VkDeviceSize shadow_skin;
    VkShaderModule vs,fs;
    VkPipelineLayout layout;
    VkDescriptorSet set;
    VkDescriptorSetLayout sl;
    VkDescriptorPool pool;
    unsigned nv,ni,slot;
    int ready;
} gpu;
static SRWLOCK m_graphics_lock=SRWLOCK_INIT;
static bool m_alloc(mbuf *dst,size_t size,VkBufferUsageFlags flags){
    VkBufferCreateInfo ci={VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=size,.usage=flags};
    M_REQUIRE(M_FN(CreateBuffer)(model_dev,&ci,0,&dst->buf));
    VkMemoryRequirements req;
    M_FN(GetBufferMemoryRequirements)(model_dev,dst->buf,&req);
    for(unsigned pass=0;pass<2;pass++)for(unsigned i=0;i<model_memory.memoryTypeCount;i++){
        unsigned want=pass?6u:7u;
        if((req.memoryTypeBits&(1u<<i))&&(model_memory.memoryTypes[i].propertyFlags&want)==want){
            VkMemoryAllocateInfo ai={VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=i};
            if(M_FN(AllocateMemory)(model_dev,&ai,0,&dst->mem))continue;
            M_REQUIRE(M_FN(BindBufferMemory)(model_dev,dst->buf,dst->mem,0));
            M_REQUIRE(M_FN(MapMemory)(model_dev,dst->mem,0,req.size,0,(void**)&dst->data));
            return true;
        }
    }
    return false;
}
enum { M20_NV=65761,M20_NI=323082 };
static mbuf m20_studio;
static bool m20_has_studio;
static bool m20_load_studio(void){
    FILE *f=fopen("../native16/suite23/studio20.dat","rb");
    if(!f)return false;
    uint32_t h[4]={0};
    size_t bytes=64ull*M20_NV+4ull*M20_NI;
    bool ok=fread(h,4,4,f)==4 && h[0]==0x30443253u && h[1]==M20_NV && h[2]==M20_NI && h[3]==68 &&
        m_alloc(&m20_studio,bytes,VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_INDEX_BUFFER_BIT) &&
        fread(m20_studio.data,1,bytes,f)==bytes && fgetc(f)==EOF && !ferror(f);
    fclose(f);
    if(!ok)return false;
    const uint32_t *indices=(const uint32_t*)(m20_studio.data+M20_NV*64);
    for(unsigned i=0;i<M20_NI;++i)if(indices[i]>=M20_NV)return false;
    for(unsigned i=0;i<M20_NV;++i){
        const unsigned char *v=m20_studio.data+64*i;
        unsigned sum=0;
        for(int j=0;j<8;++j){if(v[32+j]>=68)return false;sum+=v[40+j];}
        if(sum!=255)return false;
    }
    return true;
}
#include "lod23.h"
static bool m_fire_init(void){
    FILE *f=fopen(body16_osiris.silhouette,"rb");
    if(!f)return false;
    uint32_t h[4];
    if(fread(h,4,4,f)!=4 || h[0]!=0x3852464d || h[1]<24277 || h[1]>180000 ||
       h[2]<90000 || h[2]>800000 || h[2]%3 || h[3]){
        fclose(f);return false;
    }
    size_t bytes=48ull*h[1]+4ull*h[2];
    // Keep geometry and indices shared with the fire layer. Only stream 2
    // changes in the depth pass, so append the new skin after the indices.
    // The depth-only material may discard back faces. Add the other
    // winding for this pass only so that thin cloth casts from both sides.
    const size_t skin_offset=(bytes+4ull*h[2]+7u)&~(size_t)7;
    bool ok=m_alloc(&gpu.solar,skin_offset+16ull*h[1],VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_INDEX_BUFFER_BIT)
            &&fread(gpu.solar.data,1,bytes,f)==bytes && fgetc(f)==EOF;
    fclose(f);
    if(!ok)return false;
    uint32_t *indexes=(uint32_t *)(gpu.solar.data+48*h[1]);
    for(unsigned i=0;i<h[2];++i)if(indexes[i]>=h[1])return false;
    for(unsigned i=0;i<h[2];i+=3){
        uint32_t *t=indexes+h[2]+i;
        t[0]=indexes[i];t[1]=indexes[i+2];t[2]=indexes[i+1];
    }
    gpu.fire_v=h[1];gpu.fire_i=h[2];
    // 39021 -> 3342. Matched 64 of 68 joints exactly across 88 poses,
    // including the airborne cast. The low-detail skeleton omits the first
    // two ring-finger joints per hand, so use the adjacent middle fingers.
    static const uint8_t shadow_joint[68]={
        72,63,36, 5,50,57,78,28, 9,28,68,31,30,43,14,82,
        48,70,81, 2,53,55, 8,71,79,84,51,91,90, 6,75,37,
        16,86, 4,64, 1,69,59,47,79,85,61,62,83,22,60,89,
        34,12,26,62, 0,11,54,80,88,17,58,15,23,10, 5,25,
        73,19,13,65
    };
    const uint8_t *src=gpu.solar.data+40ull*h[1];
    uint8_t *dst=gpu.solar.data+skin_offset;
    for(unsigned i=0;i<h[1];++i,src+=8,dst+=8){
        memcpy(dst,src,4);
        for(unsigned j=4;j<8;++j){
            if(src[j]>=sizeof shadow_joint)return false;
            dst[j]=shadow_joint[src[j]];
        }
        /* V23: separate weight stream after the existing shadow weights. */
        b23_skin(dst+8ull*h[1],src);
    }
    gpu.shadow_skin=skin_offset;
    return true;
}
// Never split a 33 x 33 page across Vulkan storage-buffer bindings.
enum {b8a=(3*87376+29000*1089)*4,b8b=29000*1089*4,b8c=310712196-b8a-b8b};
static bool m_maps8(void){
    FILE *fp=fopen("../native16/hd/full8192.bin","rb");
    if(!fp)return false;
    const size_t sz[3]={b8a,b8b,b8c};
    bool ok=true;
    for(int i=0;i<3 && ok;i++){
        mbuf* dst=&gpu.tex[i];
        ok=m_alloc(dst,sz[i],VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
        if(!ok)break;
        ok=fread(dst->data,1,sz[i],fp)==sz[i];
        M_FN(UnmapMemory)(model_dev,dst->mem);dst->data=NULL;
    }
    ok=ok && fgetc(fp)==EOF && !ferror(fp);
    fclose(fp);
    if(ok)LOGI("Full16 8192x8192 RGBA normal emission AO, 7 levels, wrist emission off");
    return ok;
}
static bool m_init(void){
    FILE *f=fopen(body16_osiris.mesh,"rb");
    if(!f)return false;
    unsigned h[4]={0};
    if(fread(h,4,4,f)!=4 || h[0]!=0x38534f4d || h[1]!=24277 || h[2]!=113319 || h[3]!=68){fclose(f);return false;}
    gpu.nv=h[1];gpu.ni=h[2];
    size_t size=h[1]*64+h[2]*4;
    bool ok=m_alloc(&gpu.mesh,size,VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_INDEX_BUFFER_BIT)
            &&fread(gpu.mesh.data,1,size,f)==size&&fgetc(f)==EOF;
    fclose(f);
    if(!ok||!m_fire_init()||!m_alloc(&gpu.pose,4096*128,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT)||!m_maps8())return false;
    VkShaderModuleCreateInfo sm={VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=sizeof model_vert,.pCode=model_vert};
    M_REQUIRE(M_FN(CreateShaderModule)(model_dev,&sm,0,&gpu.vs));
    sm.codeSize=sizeof model_frag;sm.pCode=model_frag;
    M_REQUIRE(M_FN(CreateShaderModule)(model_dev,&sm,0,&gpu.fs));
    VkDescriptorSetLayoutBinding bindings[4];
    for(unsigned k=0;k<4;k++)bindings[k]=(VkDescriptorSetLayoutBinding){k,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,k?VK_SHADER_STAGE_FRAGMENT_BIT:VK_SHADER_STAGE_VERTEX_BIT,0};
    VkDescriptorSetLayoutCreateInfo si={VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=4,.pBindings=bindings};
    M_REQUIRE(M_FN(CreateDescriptorSetLayout)(model_dev,&si,0,&gpu.sl));
    VkPipelineLayoutCreateInfo li={VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&gpu.sl};
    M_REQUIRE(M_FN(CreatePipelineLayout)(model_dev,&li,0,&gpu.layout));
    VkDescriptorPoolSize ps={VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,4};
    VkDescriptorPoolCreateInfo pc={VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=1,.pPoolSizes=&ps};
    M_REQUIRE(M_FN(CreateDescriptorPool)(model_dev,&pc,0,&gpu.pool));
    VkDescriptorSetAllocateInfo al={VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=gpu.pool,.descriptorSetCount=1,.pSetLayouts=&gpu.sl};
    M_REQUIRE(M_FN(AllocateDescriptorSets)(model_dev,&al,&gpu.set));
    VkDescriptorBufferInfo buf[4]={{gpu.pose.buf,0,4096*128},{gpu.tex[0].buf,0,b8a},{gpu.tex[1].buf,0,b8b},{gpu.tex[2].buf,0,b8c}};
    VkWriteDescriptorSet w[4]={0};
    for(int i=0;i<4;i++){
        w[i].sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;w[i].dstSet=gpu.set;w[i].dstBinding=i;
        w[i].descriptorCount=1;w[i].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;w[i].pBufferInfo=&buf[i];
    }
    M_FN(UpdateDescriptorSets)(model_dev,4,w,0,0);
    // Load once during normal model initialization. No per-page file I/O.
    m20_has_studio=m20_load_studio();
    LOGI("Studio20 mesh loaded=%d hi=%u base=%u",m20_has_studio,M20_NI/3,gpu.ni/3);
    LOGI("M8 ready: %u vertices and %u indices",gpu.nv,gpu.ni);
    return true;
}
static VkPipeline m_make(const VkGraphicsPipelineCreateInfo *src){
    if(!model_dev||!model_proc||!src->pColorBlendState||src->pColorBlendState->attachmentCount!=5)return 0;
    AcquireSRWLockExclusive(&m_graphics_lock);
    if(!gpu.ready){gpu.ready=m_init()?1:-1;if(gpu.ready<0)LOGW("M8 model unavailable");}
    ReleaseSRWLockExclusive(&m_graphics_lock);
    if(gpu.ready<0)return 0;
    VkPipelineShaderStageCreateInfo stages[2]={{VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=gpu.vs,.pName="main"},
        {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_FRAGMENT_BIT,.module=gpu.fs,.pName="main"}};
    VkVertexInputBindingDescription bind={0,64,VK_VERTEX_INPUT_RATE_VERTEX};
    VkVertexInputAttributeDescription attrib[8]={
        {0,0,VK_FORMAT_R32G32B32_SFLOAT,0},{1,0,VK_FORMAT_R32G32B32_SFLOAT,12},{2,0,VK_FORMAT_R32G32_SFLOAT,24},
        {3,0,VK_FORMAT_R8G8B8A8_UINT,32},{4,0,VK_FORMAT_R8G8B8A8_UINT,36},{5,0,VK_FORMAT_R8G8B8A8_UNORM,40},
        {6,0,VK_FORMAT_R8G8B8A8_UNORM,44},{7,0,VK_FORMAT_R32G32B32A32_SFLOAT,48}};
    VkPipelineVertexInputStateCreateInfo vi={VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO,.vertexBindingDescriptionCount=1,.pVertexBindingDescriptions=&bind,.vertexAttributeDescriptionCount=8,.pVertexAttributeDescriptions=attrib};
    VkGraphicsPipelineCreateInfo cfg=*src;
    VkPipelineRasterizationStateCreateInfo rs=*src->pRasterizationState;rs.cullMode=VK_CULL_MODE_NONE;
    cfg.layout=gpu.layout;cfg.pVertexInputState=&vi;cfg.stageCount=2;cfg.pStages=stages;cfg.pRasterizationState=&rs;
    cfg.flags=0;cfg.basePipelineHandle=VK_NULL_HANDLE;cfg.basePipelineIndex=-1;
    VkPipeline p=0;
    VkResult status=M_FN(CreateGraphicsPipelines)(model_dev,0,1,&cfg,0,&p);
    LOGI("V40 pipeline status %d",status);
    return status==VK_SUCCESS?p:0;
}
