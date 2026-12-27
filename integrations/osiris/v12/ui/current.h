#include "preview.h"
#include "preview_hd.h"
/* The probe is local to our own Vulkan output, before labels. Target levels do
   not make a server request until paid, so read the existing +/- value. */
static int target_rank(void){
    return v12_preview_rank(ui.w==1920 && ui.h==1080);
}
static bool compare_open(void){
    int n=0;
    for(int x=441;x<767;x+=8){
        const unsigned char *p=pt(x,177);
        if(p[1]>31 && p[1]>p[ui.rgba?0:2]+13 && p[1]>p[ui.rgba?2:0]+14)n++;
    }
    return n>30;
}
static int checked(int x,int cy){
    int hits=0;
    for(int y=cy-8;y<cy+8;y+=2)for(int i=x-6;i<x+7;i+=2){
        const unsigned char *p=pt(i,y);
        if(p[ui.rgba?0:2]>138&&p[1]>108)hits++;
    }
    return hits>19;
}
static int osiris_level(int k){
    static ULONGLONG timestamp;
    static unsigned ranks[3];
    static bool valid;
    ULONGLONG now=GetTickCount64();
    if(!timestamp || now-timestamp>=65){
        timestamp=now;
        HANDLE f=CreateFileW(L"runtime\\portrait.levels",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
            NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
        valid=false;
        if(f==INVALID_HANDLE_VALUE)return 0;
        DWORD len=0;char src[16]={0};
        BOOL ok=ReadFile(f,src,15,&len,NULL);CloseHandle(f);
        if(!ok||len<5||len>8)return 0;
        char *s=src;
        for(int i=0;i<3;i++){
            int n=0;
            while(*s>='0' && *s<='9')n=n*10+*s++-'0';
            if(n<1 || n>18 || (i==2?*s!=0:*s++!=' '))return 0;
            ranks[i]=n;
        }
        valid=true;
    }
    return valid?ranks[k]:0;
}
static int node_index;
static int appearance_key(int kind){
    int k=kind>=40?kind-40:kind-30;
    node_index=k;
    live=(Appearance){0};
    if(k>=3)return 1;
    int rank=osiris_level(k);
    if(!rank)return 0;
    live.level=rank;
    // A successful purchase updates the local record before the old
    // details fade. Keep its predecessor until the next rank change.
    if(ui.last[k]!=rank){
        ui.before[k]=ui.last[k]<rank?ui.last[k]:0;
        ui.last[k]=rank;
    }
    if(kind>=40){
        live.old=ui.before[k];
    }else{
        live.target=target_rank();
        if(live.target<=rank)live.target=0;
        live.compare=live.target && compare_open();
        // The trial card, like a capped skill, has no purchase controls.
        int cy=live.target?473:622;
        live.compact=!live.compare && checked(1248,cy) && !checked(1172,cy);
    }
    return rank+32*live.target+1024*live.compact+2048*live.compare+4096*live.old;
}
