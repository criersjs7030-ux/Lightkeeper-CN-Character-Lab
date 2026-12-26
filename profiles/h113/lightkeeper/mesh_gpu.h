#include "model.vert.h"
#include "model.frag.h"

#define M_FN(x) ((PFN_vk##x)model_proc(model_dev,"vk" #x))
#define M_REQUIRE(cmd) do {VkResult result_=(cmd);if(result_!=VK_SUCCESS){LOGW("h113 %s returned %d",#cmd,result_);return false;}}while(0)
typedef struct {VkDeviceMemory mem;VkBuffer buf;unsigned char *data;} mbuf;
// The more distant camera can switch from the 39021-index body to 27153.
// The latter has 71 palette entries in a different order. Match the common
// joints through the shadow pose and the four remaining ring-finger joints
// by their articulation centres. The result indexes the 27153 palette.
static const uint8_t lod_joint[68]={
    39, 8,15,50,30,21,24, 6,25,52, 2,49,41,48,19,62,
     9,65,42,26,13,59,57,27,43, 1,29, 3,55,16,44, 7,
    11,63,28,12,60,38,56,46,47,61,58,53,37,54,18,10,
    22,20,51,17,31,32,23,33,45,40, 5,35,36,64, 4, 0,
    67,14,34,66
};
static struct {
    mbuf mesh,pose,tex,solar;
    uint32_t fire_v,fire_i;
    VkDeviceSize shadow_skin, lod_skin;
    VkShaderModule vs,fs;
    VkPipelineLayout layout;
    VkDescriptorSet set;
    VkDescriptorSetLayout sl;
    VkDescriptorPool pool;
    unsigned nv,ni;
    volatile LONG slot;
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
static bool m_texture(const char *file,unsigned char *dest){
    FILE *f=fopen(file,"rb");
    if(!f)return false;
    bool ok=fread(dest,1,16777216,f)==16777216&&fgetc(f)==EOF;
    fclose(f);return ok;
}
static bool m_fire_init(void){
    FILE *f=fopen("rig/fire_mesh.dat","rb");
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
    uint8_t *lod=dst+8ull*h[1];
    for(unsigned i=0;i<h[1];++i,src+=8,dst+=8,lod+=8){
        memcpy(dst,src,4);
        memcpy(lod,src,4);
        for(unsigned j=4;j<8;++j){
            if(src[j]>=sizeof shadow_joint)return false;
            dst[j]=shadow_joint[src[j]];
            lod[j]=lod_joint[src[j]];
        }
    }
    gpu.shadow_skin=skin_offset;
    gpu.lod_skin=skin_offset+8ull*h[1];
    return true;
}
static bool m_init(void){
    FILE *f=fopen("rig/actor.dat","rb");
    if(!f)return false;
    unsigned h[4]={0};
    if(fread(h,4,4,f)!=4 || h[0]!=0x38534f4d || h[1]!=24277 || h[2]!=113319 || h[3]!=68){fclose(f);return false;}
    gpu.nv=h[1];gpu.ni=h[2];
    size_t size=h[1]*64+h[2]*4;
    bool ok=m_alloc(&gpu.mesh,size,VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_INDEX_BUFFER_BIT)
            &&fread(gpu.mesh.data,1,size,f)==size&&fgetc(f)==EOF;
    fclose(f);
    if (!ok) return false;
    for (unsigned i=0; i<gpu.nv; ++i) {
        const uint8_t *v = gpu.mesh.data + i*64;
        unsigned total=0;
        for (unsigned j=0; j<8; ++j) {
            if (v[32+j]>=68) return false;
            total += v[40+j];
        }
        if (total!=255) return false;
    }
    const uint32_t *ii = (const uint32_t *)(gpu.mesh.data+gpu.nv*64);
    for (unsigned i=0; i<gpu.ni; ++i) if (ii[i]>=gpu.nv) return false;
    if(!m_fire_init()||!m_alloc(&gpu.tex,50331648,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT)
          ||!m_alloc(&gpu.pose,4096*128,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT)
          ||!m_texture("rig/atlas.rgba",gpu.tex.data)
          ||!m_texture("rig/emission.rgba",gpu.tex.data+16777216)
          ||!m_texture("rig/normal.rgba",gpu.tex.data+33554432))return false;
    VkShaderModuleCreateInfo sm={VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=sizeof model_vert,.pCode=model_vert};
    M_REQUIRE(M_FN(CreateShaderModule)(model_dev,&sm,0,&gpu.vs));
    sm.codeSize=sizeof model_frag;sm.pCode=model_frag;
    M_REQUIRE(M_FN(CreateShaderModule)(model_dev,&sm,0,&gpu.fs));
    VkDescriptorSetLayoutBinding bindings[2]={{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_VERTEX_BIT,0},{1,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_FRAGMENT_BIT,0}};
    VkDescriptorSetLayoutCreateInfo si={VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=2,.pBindings=bindings};
    M_REQUIRE(M_FN(CreateDescriptorSetLayout)(model_dev,&si,0,&gpu.sl));
    VkPipelineLayoutCreateInfo li={VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&gpu.sl};
    M_REQUIRE(M_FN(CreatePipelineLayout)(model_dev,&li,0,&gpu.layout));
    VkDescriptorPoolSize ps={VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2};
    VkDescriptorPoolCreateInfo pc={VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=1,.pPoolSizes=&ps};
    M_REQUIRE(M_FN(CreateDescriptorPool)(model_dev,&pc,0,&gpu.pool));
    VkDescriptorSetAllocateInfo al={VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=gpu.pool,.descriptorSetCount=1,.pSetLayouts=&gpu.sl};
    M_REQUIRE(M_FN(AllocateDescriptorSets)(model_dev,&al,&gpu.set));
    VkDescriptorBufferInfo buf[2]={{gpu.pose.buf,0,4096*128},{gpu.tex.buf,0,50331648}};
    VkWriteDescriptorSet w[2]={0};
    for(int i=0;i<2;i++){
        w[i].sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;w[i].dstSet=gpu.set;w[i].dstBinding=i;
        w[i].descriptorCount=1;w[i].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;w[i].pBufferInfo=&buf[i];
    }
    M_FN(UpdateDescriptorSets)(model_dev,2,w,0,0);
    LOGI("h113 ready: %u vertices and %u indices",gpu.nv,gpu.ni);
    return true;
}
static VkPipeline m_make(const VkGraphicsPipelineCreateInfo *src){
    if(!src->pRasterizationState||!model_dev||!model_proc||!src->pColorBlendState||src->pColorBlendState->attachmentCount!=5)return 0;
    AcquireSRWLockExclusive(&m_graphics_lock);
    if(!gpu.ready){gpu.ready=m_init()?1:-1;if(gpu.ready<0)LOGW("h113 model unavailable");}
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
    return status==VK_SUCCESS?p:0;
}
