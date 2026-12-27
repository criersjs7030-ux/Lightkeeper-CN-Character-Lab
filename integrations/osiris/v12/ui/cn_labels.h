// Corrections for the local CN rules only. Match small regions of the game's
// own swapchain, never the desktop. No frame is saved or exported here.
#include "cn_panels.h"
#include <string.h>
#include "slot_art.h"
#include "content.h"

typedef struct {
    VkDevice device;
    VkSwapchainKHR surface;
    VkCommandPool pool;
    VkDeviceMemory memory;
    VkBuffer buffer;
    VkCommandBuffer commands[16][3];
    VkSemaphore done[16],painted[16];
    VkFence probe;
    VkBufferImageCopy text[SHEET_END+18], regions[11];
    bool portrait_ok,prime_badge;
    unsigned char *mapped;
    int w,h,mode,mem_type;
    int keys[11],last[3],before[3],compare_key;
    bool rgba, valid;
} cn_panel;
static cn_panel ui;
#include "detect.h"
#include "hud_face.h"
#include "swap_hide.h"
#include "draw.h"

static void panel_end(void) {
    if (ui.device && ui.device==g_dev) {
        DEV_FN(vkDeviceWaitIdle); DEV_FN(vkDestroyBuffer); DEV_FN(vkFreeMemory);
        DEV_FN(vkUnmapMemory); DEV_FN(vkDestroySemaphore); DEV_FN(vkDestroyFence); DEV_FN(vkDestroyCommandPool);
        if (ui.pool) vkDeviceWaitIdle(g_dev);
        for (int i=0;i<16;i++) if (ui.done[i]) vkDestroySemaphore(g_dev,ui.done[i],NULL);
        for (int i=0;i<16;i++) if (ui.painted[i]) vkDestroySemaphore(g_dev,ui.painted[i],NULL);
        if (ui.pool) vkDestroyCommandPool(g_dev,ui.pool,NULL);
        if (ui.probe) vkDestroyFence(g_dev,ui.probe,NULL);
        if (ui.mapped) vkUnmapMemory(g_dev,ui.memory);
        if (ui.buffer) vkDestroyBuffer(g_dev,ui.buffer,NULL);
        if (ui.memory) vkFreeMemory(g_dev,ui.memory,NULL);
    }
    int last[3],before[3];
    memcpy(last,ui.last,sizeof last);memcpy(before,ui.before,sizeof before);
    memset(&ui,0,sizeof ui);
    memcpy(ui.last,last,sizeof last);memcpy(ui.before,before,sizeof before);
}

static VkBufferImageCopy panel_box(int l, int t, int r, int b) {
    VkBufferImageCopy box={0};
    box.imageSubresource.aspectMask=VK_IMAGE_ASPECT_COLOR_BIT;
    box.imageSubresource.layerCount=1;
    box.imageOffset.x=MulDiv(l,ui.w,1280); box.imageOffset.y=MulDiv(t,ui.h,720);
    box.imageExtent.width=MulDiv(r,ui.w,1280)-box.imageOffset.x;
    box.imageExtent.height=MulDiv(b,ui.h,720)-box.imageOffset.y;
    box.imageExtent.depth=1;
    return box;
}

static bool paint_text(int idx, const wchar_t *text, COLORREF bg, COLORREF fg, int size) {
    VkBufferImageCopy b=ui.text[idx];
    int w=b.imageExtent.width, h=b.imageExtent.height;
    bool title=idx>=SHEET_END+16;
    int factor=(idx>=9 && !title && idx!=SHEET_END+4 && ui.w<=2048)?2:1;
    w*=factor; h*=factor;
    BITMAPINFO bi={0};
    bi.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth=w; bi.bmiHeader.biHeight=-h;
    bi.bmiHeader.biPlanes=1; bi.bmiHeader.biBitCount=32;
    void *bits=NULL;
    HDC dc=CreateCompatibleDC(NULL);
    if (!dc) return false;
    HBITMAP bmp=CreateDIBSection(dc,&bi,DIB_RGB_COLORS,&bits,NULL,0);
    HFONT font=CreateFontW(-MulDiv(size,ui.h,720),0,0,0,FW_MEDIUM,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,DEFAULT_PITCH,L"Microsoft YaHei UI");
    RECT rect={0,0,w,h};
    bool ok=false;
    if (font && bmp && bits) {
        HGDIOBJ ob=SelectObject(dc,bmp),of=SelectObject(dc,font);
        SetBkColor(dc,bg); SetTextColor(dc,fg);
        ExtTextOutW(dc,0,0,ETO_OPAQUE,&rect,NULL,0,NULL);
        SetBkMode(dc,TRANSPARENT);
        for (int pts=size; pts>=10; pts--) {
            SIZE span;
            GetTextExtentPoint32W(dc,text,(int)wcslen(text),&span);
            if (span.cx<=w-2 && span.cy<=h+1) break;
            HFONT smaller=CreateFontW(-MulDiv(pts-1,ui.h,720),0,0,0,FW_MEDIUM,FALSE,FALSE,FALSE,
                DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,DEFAULT_PITCH,L"Microsoft YaHei UI");
            if (!smaller) break;
            SelectObject(dc,smaller); DeleteObject(font); font=smaller;
        }
        ok=DrawTextW(dc,text,-1,&rect,DT_CENTER|DT_VCENTER|DT_SINGLELINE|DT_NOPREFIX)!=0;
        if(!title && idx>=9 && idx!=SHEET_END+4){relic_draw(dc,w,h,idx,(unsigned char *)bits);ok=true;}
        else if(!title && idx>=4)ok=osiris_portrait(dc,0,0,w>h?w:h);
        GdiFlush();
        unsigned char *out=ui.mapped+b.bufferOffset;
        if(factor==2){
            for(int j=0;j<h;j+=2)for(int i=0;i<w;i+=2){
                unsigned char *s=(unsigned char*)bits+4*(j*w+i);
                for(int c=0;c<3;c++){
                    int ch=ui.rgba?2-c:c;
                    out[c]=(unsigned char)((s[ch]+s[ch+4]+s[ch+w*4]+s[ch+w*4+4]+2)>>2);
                }
                out[3]=255;out+=4;
            }
        }else for (int i=0;i<w*h;i++) {
            unsigned char *s=(unsigned char*)bits+i*4;
            out[0]=s[ui.rgba?2:0];out[1]=s[1];out[2]=s[ui.rgba?0:2];out[3]=255;out+=4;
        }
        SelectObject(dc,of);SelectObject(dc,ob);
    }
    if(font)DeleteObject(font);
    if(bmp)DeleteObject(bmp);
    DeleteDC(dc);
    return ok;
}

static bool panel_start(VkQueue q) {
    ui.device=g_dev;ui.surface=g_sc.sc;ui.w=g_sc.ext.width;ui.h=g_sc.ext.height;
    if (ui.w<810 || ui.h<454 || ui.w>4096 || ui.h>2400 || g_sc.n>16) return false;
    ui.rgba=g_sc.fmt==VK_FORMAT_R8G8B8A8_UNORM||g_sc.fmt==VK_FORMAT_R8G8B8A8_SRGB;
    if (!ui.rgba && g_sc.fmt!=VK_FORMAT_B8G8R8A8_UNORM && g_sc.fmt!=VK_FORMAT_B8G8R8A8_SRGB) return false;
    uint32_t family=UINT32_MAX;
    for(int i=0;i<g_nqueues;i++) if(g_queues[i].q==q)family=g_queues[i].family;
    if(family==UINT32_MAX)return false;
    ui.regions[0]=panel_box(1158,14,1262,78);
    ui.regions[1]=panel_box(770,75,1093,186);
    ui.regions[2]=panel_box(770,186,1277,447);
    ui.regions[3]=panel_box(378,510,676,640);
    ui.regions[4]=panel_box(513,135,715,413);
    ui.regions[5]=panel_box(880,447,1277,674);
    ui.regions[6]=panel_box(715,173,770,182);
    ui.regions[7]=panel_box(0,0,513,510);
    ui.regions[8]=panel_box(184,510,378,601);
    ui.regions[9]=panel_box(1093,94,1230,186);
    ui.regions[10]=panel_box(24,584,193,657);
    for(int i=0;i<11;i++){
        VkBufferImageCopy *b=&ui.regions[i];
        b->bufferOffset=4ULL*(b->imageOffset.y*ui.w+b->imageOffset.x);
        b->bufferRowLength=ui.w;
    }
    ui.text[1]=panel_box(899,100,961,125);
    ui.text[2]=panel_box(922,321,1259,350);
    ui.text[3]=panel_box(500,242,1118,276);
    VkDeviceSize bytes=4ULL*ui.w*ui.h;
    for(int i=4;i<PORTRAIT_N;i++){
        Face f=faces[i];ui.text[i]=panel_box(f.l,f.t,f.r,f.b);
    }
    for(int i=TAG_BASE;i<TAG_END;i++){
        SlotTile t=tags[i-TAG_BASE];
        ui.text[i]=panel_box(t.l,t.t,t.r,t.b);
    }
    for(int i=SHEET_BASE;i<SHEET_END;i++)ui.text[i]=panel_box(818,94,1270,458);
    for(int i=SHEET_END;i<SHEET_END+3;i++)ui.text[i]=panel_box(333,447,948,652);
    ui.text[SHEET_END+3]=panel_box(337,94,789,458);
    ui.text[SHEET_END+4]=panel_box(1210,21,1254,65);
    ui.text[SHEET_END+5]=panel_box(314,179,346,204);
    ui.text[SHEET_END+6]=panel_box(289,395,327,422);
    ui.text[SHEET_END+7]=panel_box(74,201,108,219);
    ui.text[SHEET_END+8]=panel_box(907,94,1132,121);
    ui.text[SHEET_END+9]=panel_box(975,231,1004,253);
    ui.text[SHEET_END+10]=panel_box(962,388,996,412);
    ui.text[SHEET_END+11]=panel_box(74,196,114,199);
    ui.text[SHEET_END+12]=panel_box(110,199,114,218);
    ui.text[SHEET_END+13]=panel_box(109,104,149,107);
    ui.text[SHEET_END+14]=panel_box(146,107,149,128);
    ui.text[SHEET_END+15]=panel_box(109,109,144,128);
    ui.text[SHEET_END+16]=panel_box(153,17,241,51);
    ui.text[SHEET_END+17]=panel_box(151,19,219,48);
    for (int i=1;i<SHEET_END+18;i++){
        ui.text[i].bufferOffset=bytes;
        bytes+=4ULL*ui.text[i].imageExtent.width*ui.text[i].imageExtent.height;
    }
    DEV_FN(vkCreateBuffer); DEV_FN(vkGetBufferMemoryRequirements); DEV_FN(vkBindBufferMemory);
    DEV_FN(vkAllocateMemory); DEV_FN(vkMapMemory); DEV_FN(vkCreateCommandPool);
    DEV_FN(vkCreateSemaphore); DEV_FN(vkCreateFence);
    VkBufferCreateInfo bi={VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bi.size=bytes;bi.usage=VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    if (vkCreateBuffer(g_dev,&bi,NULL,&ui.buffer))return false;
    VkMemoryRequirements mr;
    vkGetBufferMemoryRequirements(g_dev,ui.buffer,&mr);
    VkMemoryAllocateInfo ai={VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    ai.allocationSize=mr.size;
    /* This buffer is read intensively by the CPU before being submitted
       back to the renderer. A write-combined upload heap penalizes reads. */
    PFN_vkGetPhysicalDeviceMemoryProperties getprops=(void *)p_gipa(g_vk_last_instance,"vkGetPhysicalDeviceMemoryProperties");
    VkPhysicalDeviceMemoryProperties props;
    if(!getprops)return false;
    getprops(g_pd,&props);
    VkMemoryPropertyFlags required=VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    ui.mem_type=-1;
    for(unsigned m=0;m<props.memoryTypeCount;m++){
        VkMemoryPropertyFlags flags=props.memoryTypes[m].propertyFlags;
        if(!(mr.memoryTypeBits&(1u<<m)) || (flags&required)!=required)continue;
        if(ui.mem_type<0)ui.mem_type=(int)m;
        if(flags&VK_MEMORY_PROPERTY_HOST_CACHED_BIT){ui.mem_type=(int)m;break;}
    }
    if(ui.mem_type<0)return false;
    ai.memoryTypeIndex=(uint32_t)ui.mem_type;
    if (vkAllocateMemory(g_dev,&ai,NULL,&ui.memory)||vkBindBufferMemory(g_dev,ui.buffer,ui.memory,0)
        || vkMapMemory(g_dev,ui.memory,0,bytes,0,(void**)&ui.mapped))return false;
    if (!paint_text(1,L"9.0秒",RGB(24,15,12),RGB(214,210,208),18)
        ||!paint_text(2,L"每3关开箱必得   ·   角色元素凝质 ×1",RGB(51,49,83),RGB(255,226,142),17)
        ||!paint_text(3,L"每3关开箱必得角色元素凝质 ×1   ·   无专属凝质的角色随机获得一份",RGB(30,31,39),RGB(255,227,146),18))return false;
    for(int i=TAG_BASE;i<TAG_END;i++)
        if(!paint_text(i,L" ",0,0,18))return false;
    LOGI("Sunbook: 18 ranks and eight nodes ready");
    ui.portrait_ok=paint_text(SHEET_END+4,L" ",0,0,18);
    if(!paint_text(SHEET_END+16,L"/奥西里斯",RGB(1,1,1),RGB(187,187,187),18))return false;
    if(!paint_text(SHEET_END+17,L"/奥西里斯",RGB(11,11,11),RGB(198,198,198),15))return false;
    for(int i=4;i<PORTRAIT_N;i++)
        if(!paint_text(i,L" ",0,0,18))ui.portrait_ok=false;
    LOGI("Portrait: available=%d, %dx%d",(int)ui.portrait_ok,ui.w,ui.h);
    VkCommandPoolCreateInfo pool={VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};pool.queueFamilyIndex=family;
    pool.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    VkFenceCreateInfo fc={VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VkSemaphoreCreateInfo sc={VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    if (vkCreateCommandPool(g_dev,&pool,NULL,&ui.pool)||vkCreateFence(g_dev,&fc,NULL,&ui.probe))return false;
    for (int i=0;i<g_sc.n;i++)if(vkCreateSemaphore(g_dev,&sc,NULL,&ui.done[i]))return false;
    for (int i=0;i<g_sc.n;i++)if(vkCreateSemaphore(g_dev,&sc,NULL,&ui.painted[i]))return false;
    return true;
}
