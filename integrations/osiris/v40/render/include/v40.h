#pragma once
// Include in one Windows C17 translation unit. Host supplies its own device,
// active draw state, current role and palette. No command interception.
#include <windows.h>
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include <string.h>
#ifndef LOGI
#define LOGI(...) ((void)0)
#endif
#ifndef LOGW
#define LOGW(...) ((void)0)
#endif
#include "body16_runtime.h"
volatile LONG model_seq,model_target,t17_transitionSlots,tr17_lastMenu;
volatile LONG m9_orbit_enabled,osiris_orbit_mdeg,m8_showcase,m8_talent,m8_relic,e19_epoch;
static VkDevice model_dev;
static VkPhysicalDeviceMemoryProperties model_memory;
static PFN_vkGetDeviceProcAddr model_proc;
typedef struct {
    unsigned int vs,fs,colors,stride,fireStreams,shadowStreams;
    bool shadowCull;
    VkPipeline replacement;
} mpipe;
typedef struct {
    VkCommandBuffer cb;
    VkPipeline pipe;
    VkExtent2D ext;
    VkBuffer vbo[8],ibo;
    VkDeviceSize vb[8],ib;
    VkIndexType it;
    VkDescriptorSet s[6];
    uint32_t dd[6][12],nd[6];
    VkPipelineLayout lay[6];
} mrec;
static _Thread_local mrec mr;

static _Thread_local mpipe v40_pipe;
static _Thread_local const float *v40_palette;
static _Thread_local size_t v40_bytes;
static bool v40_bound(mpipe *out){
    if (!mr.pipe) return false;
    *out=v40_pipe;
    return true;
}
#include "mesh_gpu.h"
#include "mesh_draw.h"

static void v40_device(VkDevice dev, VkPhysicalDeviceMemoryProperties mem, PFN_vkGetDeviceProcAddr proc) {
    model_dev=dev;
    model_memory=mem;
    model_proc=proc;
}
// vs and fs are FNV-1a values over 32-bit SPIR-V words, not bytes.
static unsigned v40_shader_id(const uint32_t *words,size_t count) {
    uint32_t hash=2166136261u;
    for(size_t i=0;i<count;++i)hash=(hash^words[i])*16777619u;
    return hash;
}
static mpipe v40_pipeline(const VkGraphicsPipelineCreateInfo *ci,unsigned vs,unsigned fs) {
    mpipe p={.vs=vs,.fs=fs};
    if(!ci || !ci->pRasterizationState)return p;
    p.colors=ci->pColorBlendState?ci->pColorBlendState->attachmentCount:0;
    p.stride=ci->pVertexInputState&&ci->pVertexInputState->vertexBindingDescriptionCount?
        ci->pVertexInputState->pVertexBindingDescriptions[0].stride:0;
    if((p.vs==0x3e207b6e||p.vs==0xa0257461)&&p.fs==0x76e5588e)p.replacement=m_make(ci);
    // The first few frames of the cast use the five-attachment pass.
    // The same skin and solar shaders then move to a single attachment.
    bool solar=p.vs==0x36644d17 && p.fs==0x09bb9647 && (p.colors==1||p.colors==5);
    bool shadow=p.vs==0x57328f53 && p.fs==0xf2be3069 && !p.colors;
    bool dash23=p.vs==0x37276d6e && p.fs==0x868d81ca && p.colors==1 && p.stride==24;
    if((solar||shadow||dash23) && ci->pVertexInputState){
        const VkPipelineVertexInputStateCreateInfo *vi=ci->pVertexInputState;
        const unsigned strides[3]={24,16,8};
        unsigned streams=0;
        for(unsigned j=0;j<vi->vertexBindingDescriptionCount;++j){
            const VkVertexInputBindingDescription *in=&vi->pVertexBindingDescriptions[j];
            if(solar)LOGI("M8 solar input %u stride %u",in->binding,in->stride);
            if(in->binding<3 && in->stride==strides[in->binding] && !in->inputRate)
                streams|=1u<<in->binding;
        }
        if(solar)p.fireStreams=streams;
        if(dash23 && ((streams==7 && vi->vertexBindingDescriptionCount==3) ||
                      (streams==5 && vi->vertexBindingDescriptionCount==2)))p.fireStreams=streams;
        if(shadow && streams==7 && vi->vertexBindingDescriptionCount==3)p.shadowStreams=streams;
        if(p.shadowStreams && ci->pRasterizationState)
            p.shadowCull=ci->pRasterizationState->cullMode!=VK_CULL_MODE_NONE;
    }
    return p;
}

// Pass an explicit local card snapshot for custom hosts. Pass NULL to
// consume the companion server's body16.slot file instead.
static void v40_frame(const Body16Snapshot *card,int mode,int role_page,
                      int showcase,int talent,int relic,int orbit,int yaw_mdeg,unsigned epoch){
    m8_showcase=showcase;
    m8_talent=talent;
    m8_relic=relic;
    m9_orbit_enabled=orbit;
    osiris_orbit_mdeg=yaw_mdeg;
    e19_epoch=(LONG)epoch;
    int b21Studio=model_seq>0 && tr17_lastMenu==model_seq;
    int b21Mode=b21Studio && mode==90 ? 0 : mode;
    Body16Snapshot snap=card?*card:b21_frame_card(b21Mode,b21Studio || role_page);
    // Native H104/other previews require their own body even when H113 is deployed.
    // Hold menu identity throughout subpages where the roster disappears.
    // The actual arm/leg palette establishes menu context, independent of text.
    static bool menu;
    int wasMenu=menu;
    bool valid=body16_valid(snap);
    int slots=valid?((snap.active==B16_OSIRIS?TR17_FIELD:0) |
                     (snap.selected==B16_OSIRIS?TR17_MENU:0)):0;
    menu=tr17_context(menu,valid,b21Mode,role_page,m8_showcase,m8_talent,
                      model_seq>0 && tr17_lastMenu==model_seq);
    static E21Card e21_card;
    extern volatile LONG m8_relic;
    int action21=e21_select(&e21_card,snap,menu,b21Mode,role_page,
                             m8_talent || m8_showcase || m8_relic);
    if(action21==E21_ARM)InterlockedExchange(&e21_ticket,0);
    if(action21==E21_START)InterlockedExchange(&e21_ticket,(LONG)e21_stamp(GetTickCount64()));
    InterlockedExchange(&t17_transitionSlots,slots);
    int target=body16_route(snap,menu,b21Mode,m8_showcase,m8_talent);
    if(menu!=wasMenu)LOGI("Transition17 menu=%d selected=%08x active=%08x kind=%d",
        (int)menu,snap.selected,snap.active,mode);
    LONG before=InterlockedExchange(&model_target,target);
    if(before!=target)LOGI("Body16 target=%d source=%d previous=%d",target>>8,target&255,(int)before);
    InterlockedIncrement(&model_seq);
}

// Record a single local actor draw only if it belongs to this renderer.
// The pointer is valid for this call only. Return false to draw normally.
static bool v40_draw(const mrec *state,mpipe pipeline,const float *palette,size_t bytes,
                     bool indexed,unsigned n,unsigned instances,unsigned first,int base,unsigned fi){
    if(!state || !state->cb || !state->pipe || !model_dev || !model_proc)return false;
    for(unsigned i=0;i<6;i++)
        if(state->nd[i]>12 || (state->s[i] && !state->lay[i]))return false;
    mr=*state;
    v40_pipe=pipeline;
    v40_palette=palette;
    v40_bytes=bytes;
    bool handled=indexed?m_draw(mr.cb,n,instances,first,base,fi):m_intro(mr.cb,n,false);
    v40_palette=NULL;
    v40_bytes=0;
    return handled;
}

static void v40_release_buffer(mbuf *b){
    if(b->data)M_FN(UnmapMemory)(model_dev,b->mem);
    if(b->buf)M_FN(DestroyBuffer)(model_dev,b->buf,NULL);
    if(b->mem)M_FN(FreeMemory)(model_dev,b->mem,NULL);
    memset(b,0,sizeof *b);
}

// The host must wait for its device to go idle, then destroy its cached
// mpipe.replacement pipelines before calling this once at shutdown.
static void v40_shutdown(void){
    if(!model_dev || !model_proc)return;
    if(gpu.pool)M_FN(DestroyDescriptorPool)(model_dev,gpu.pool,NULL);
    if(gpu.layout)M_FN(DestroyPipelineLayout)(model_dev,gpu.layout,NULL);
    if(gpu.sl)M_FN(DestroyDescriptorSetLayout)(model_dev,gpu.sl,NULL);
    if(gpu.vs)M_FN(DestroyShaderModule)(model_dev,gpu.vs,NULL);
    if(gpu.fs)M_FN(DestroyShaderModule)(model_dev,gpu.fs,NULL);
    v40_release_buffer(&fp_index);
    v40_release_buffer(&fp_vertices);
    v40_release_buffer(&m20_studio);
    v40_release_buffer(&gpu.mesh);
    v40_release_buffer(&gpu.pose);
    v40_release_buffer(&gpu.solar);
    for(int i=0;i<3;i++)v40_release_buffer(&gpu.tex[i]);
    memset(&gpu,0,sizeof gpu);
    model_dev=VK_NULL_HANDLE;
    model_proc=NULL;
}
