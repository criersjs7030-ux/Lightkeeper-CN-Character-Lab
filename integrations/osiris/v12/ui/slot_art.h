/* Local roster display. Never query desktop windows or client memory.
 * Values are inside the 1280x720 reference layout, before resolution scaling. */
#include "osiris_paint.h"
enum { PORTRAIT_N=9 };
typedef struct {int l,t,r,b; bool trial;} Face;
static const Face faces[PORTRAIT_N]={
    {0},{0},{0},{0},
    {35,201,108,273,true},   /* narrow, trial */
    {32,302,111,378,false},  /* narrow, reserve */
    {32,215,111,291,false},  /* selected reserve auto-scrolled to the top */
    {50,109,144,201,true},   /* expanded, trial */
    {173,106,274,204,false}  /* expanded, reserve */
};

static bool tan_marker(const unsigned char *pixels,int w,int h,bool rgba,Face f) {
    int red=0, marks=0, n=0;
    for(int y=f.t;y<f.b;y+=2){
        const unsigned char *line=pixels+4*(size_t)(((2*y+1)*h)/1440)*w;
        for(int x=f.l;x<f.r;x+=2) {
            const unsigned char *p=line+4*(((2*x+1)*w)/2560);
            int r=p[rgba?0:2],g=p[1],b=p[rgba?2:0];
            red+=(r>110 && 2*g<r && 2*b<r);
            if(f.trial)marks+=(x>=f.r-34 && y<f.t+19 && r>167 && g+43<r && b>67);
            else marks+=(x<f.l+24 && y<f.t+22 && r>172 && g>131 && b<97);
            n++;
        }
    }
    if(red*100<n*6 || marks<(f.trial?65:10))return false;
    /* Tan's green visor separates the actual face from fiery selection effects. */
    int eyes=0;
    for(int y=f.t+(f.b-f.t)*33/100;y<f.t+(f.b-f.t)*48/100;y++){
        const unsigned char *line=pixels+4*(size_t)(((2*y+1)*h)/1440)*w;
        for(int x=f.l+(f.r-f.l)*24/100;x<f.l+(f.r-f.l)*76/100;x++){
            const unsigned char *p=line+4*(((2*x+1)*w)/2560);
            eyes+=p[1]>=84 && p[1]>p[0]+25 && p[1]>p[2]+25;
        }
    }
    return eyes>=3;
}

/* owner describes the paired card, not necessarily the deployed hero. */
static bool osiris_deployed, pair_deployed;
static int portrait_owner(void) {
    osiris_deployed=pair_deployed=false;
    HANDLE f=CreateFileW(L"runtime\\portrait.owner",GENERIC_READ,
        FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE)return 0;
    char id[6]; DWORD got=0;
    BOOL good=ReadFile(f,id,sizeof(id),&got,NULL);
    CloseHandle(f);
    if(!good || !(got==4 || (got==5 && id[4]=='0')))return 0;
    bool active=!memcmp(id,"h113",4);
    if(!active && memcmp(id,"h104",4))return 0;
    pair_deployed=got==4;
    osiris_deployed=active && pair_deployed;
    return active?113:104;
}

static int shift_y, trial_y, face_selection;
static bool face_visible, pair_trial;

/* Omit native badges and the element triangle. Group equal spans so
   the uploaded bitmap stays constant while controls and levels stay live. */
static unsigned portrait_spans(int kind,VkBufferImageCopy in,VkBufferImageCopy *out,bool prime_badge,int screen_h) {
    unsigned w=in.imageExtent.width,h=in.imageExtent.height,count=0;
    if(!w || h<12 || h>512)return 0;
    Face f=faces[kind];
    int ref=f.r-f.l;
    int clip_top=MulDiv(kind<=6?186:98,screen_h,720);
    int clip_bottom=MulDiv(kind<=6?608:622,screen_h,720);
    for(unsigned y=0;y<h;y++){
        int v=(int)(y*(f.b-f.t)/h);
        int l=0,r=ref;
        /* Trial is only a backing slot. Retain the actual prime and element badges. */
        if(!f.trial){
            int radius=ref>90?13:11;
            int c=radius+1;
            int d=v-c;
            if(d>=-radius && d<=radius){
                int dx=0;
                while((dx+1)*(dx+1)+d*d<=radius*radius)dx++;
                l=c+dx;
            }else if(v<2)l=8;
        }
        // Leave the actual native badge intact, including the text to the
        // right of the star. A trial card can have both badges at once.
        if(prime_badge && v<(ref>90?20:(f.trial?13:15)))
            l=ref>90?49:(f.trial?38:41);
        int dy=f.b-f.t-v;
        if(dy<=(ref>90?19:16))l=(ref>90?21:19)-dy/2;
        unsigned left=(unsigned)MulDiv(l,w,ref),right=(unsigned)MulDiv(r,w,ref);
        if(right<=left)continue;
        if(in.imageOffset.y+(int)y<clip_top || in.imageOffset.y+(int)y>=clip_bottom)continue;
        if(count && out[count-1].imageOffset.x==in.imageOffset.x+(int)left &&
                 out[count-1].imageExtent.width==right-left) {
            out[count-1].imageExtent.height++;
            continue;
        }
        VkBufferImageCopy row=in;
        row.imageOffset.x+=left;row.imageOffset.y+=y;
        row.bufferOffset+=4ULL*(w*y+left);row.bufferRowLength=w;
        row.imageExtent.width=right-left;row.imageExtent.height=1;
        if(count>=64)return 0;
        out[count++]=row;
    }
    return count;
}
