/* Same-frame composition. Never paint a mode from a previous frame.
 * Each image has separate semaphores for sampling and presentation. */
static volatile LONG64 guard_stamp, roster_until;
void roster_wake(void) {
    InterlockedExchange64(&roster_until,(LONG64)GetTickCount64()+1300);
}
static void input_page(int page) {
    LONG64 stamp=page?((LONG64)GetTickCount64()<<8)|page:0;
    InterlockedExchange64(&guard_stamp,stamp);
}
bool osiris_block_video(int x,int y,int w,int h){
    if(w<=0 || h<=0)return false;
    x=MulDiv(x,1280,w);y=MulDiv(y,720,h);
    if(x>1150 && y<100)roster_wake();
    LONG64 stamp=InterlockedCompareExchange64(&guard_stamp,0,0);
    if(!stamp || (LONG64)GetTickCount64()-(stamp>>8)>400)return false;
    int page=(int)(stamp&255);
    bool detail=page>=30 && page<38;
    bool cmp=page>=50 && page<58;
    bool summary=page==22 || page==23 || page==24 || page==25 || page==26;
    bool blocked=page==70 && x>=821 && x<1269 && y>=162 && y<458;
    if(detail || cmp){
        int node=page%10;
        bool q_alternate=node==0 && x>=312 && x<(cmp?337:434) && y>=144 && y<242;
        int dy=abs(y-360);
        bool super_alternate=node==2 && x>=284 && x<(cmp?337:417) && dy<93 &&
            (x>=355-dy || (x<322 && y>=268 && y<298));
        blocked=q_alternate || super_alternate ||
                (x>=302 && x<338 && y>=201 && y<228) ||
                (x>=287 && x<329 && y>=393 && y<424) ||
                (x>=821 && x<1269 && y>=162 && y<458);
    }
    if(summary)blocked=(x>=974 && x<1005 && y>=229 && y<255) ||
                       (x>=960 && x<998 && y>=386 && y<414);
    return blocked;
}

static VkCommandBuffer panel_commands(int i,int action,VkBufferImageCopy *rects,unsigned count){
    /* action 0: full probe, 1: small HUD probe, 2: dynamic paint */
    VkCommandBuffer *slot=&ui.commands[i][action];
    if(*slot && action!=2)return *slot;
    DEV_FN(vkAllocateCommandBuffers);DEV_FN(vkBeginCommandBuffer);DEV_FN(vkEndCommandBuffer);
    DEV_FN(vkResetCommandBuffer);DEV_FN(vkCmdPipelineBarrier);
    DEV_FN(vkCmdCopyImageToBuffer);DEV_FN(vkCmdCopyBufferToImage);
    if(!*slot){
        VkCommandBufferAllocateInfo ai={VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ai.commandPool=ui.pool;ai.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ai.commandBufferCount=1;
        if(vkAllocateCommandBuffers(g_dev,&ai,slot))return NULL;
    }else if(vkResetCommandBuffer(*slot,0))return NULL;
    VkCommandBuffer cb=*slot;
    VkCommandBufferBeginInfo bi={VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    if(vkBeginCommandBuffer(cb,&bi))return NULL;
    bool paint=action==2;
    VkImageMemoryBarrier b={VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
    b.oldLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
    b.newLayout=paint?VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL:VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
    b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
    b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT|VK_ACCESS_MEMORY_READ_BIT;
    b.dstAccessMask=paint?VK_ACCESS_TRANSFER_WRITE_BIT:VK_ACCESS_TRANSFER_READ_BIT;
    b.image=g_sc.img[i];b.subresourceRange.aspectMask=VK_IMAGE_ASPECT_COLOR_BIT;
    b.subresourceRange.levelCount=b.subresourceRange.layerCount=1;
    vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,NULL,0,NULL,1,&b);
    if(paint)vkCmdCopyBufferToImage(cb,ui.buffer,b.image,b.newLayout,count,rects);
    else{
        vkCmdCopyImageToBuffer(cb,b.image,b.newLayout,ui.buffer,action==1?1:11,ui.regions);
        if(action==1)vkCmdCopyImageToBuffer(cb,b.image,b.newLayout,ui.buffer,1,&ui.regions[10]);
        VkMemoryBarrier host={VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        host.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
        host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,NULL,0,NULL);
    }
    b.oldLayout=b.newLayout;b.srcAccessMask=b.dstAccessMask;
    b.newLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;b.dstAccessMask=0;
    vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,NULL,0,NULL,1,&b);
    if(vkEndCommandBuffer(cb))return NULL;
    return cb;
}

/* A successful submit consumes the original waits. Even on a later failure
 * the caller still presents the last completed stage, never the old waits. */
static bool panel_send(VkQueue q,VkPresentInfoKHR *pi,VkCommandBuffer cmd,VkSemaphore *done,VkFence fence){
    if(!cmd)return false;
    DEV_FN(vkQueueSubmit);
    VkPipelineStageFlags stages[16];
    for(int k=0;k<16;k++)stages[k]=VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
    VkSubmitInfo si={VK_STRUCTURE_TYPE_SUBMIT_INFO};
    si.waitSemaphoreCount=pi->waitSemaphoreCount;si.pWaitSemaphores=pi->pWaitSemaphores;si.pWaitDstStageMask=stages;
    si.commandBufferCount=1;si.pCommandBuffers=&cmd;
    si.signalSemaphoreCount=1;si.pSignalSemaphores=done;
    if(vkQueueSubmit(q,1,&si,fence)!=VK_SUCCESS)return false;
    pi->waitSemaphoreCount=1;pi->pWaitSemaphores=done;
    return true;
}
