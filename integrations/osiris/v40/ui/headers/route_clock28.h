#ifndef LK_ROUTE_CLOCK28
#define LK_ROUTE_CLOCK28
#include <windows.h>
#include <math.h>
#include <stdbool.h>
/* Same QPC epoch as the local practice host. This file carries no commands. */
typedef struct { DWORD magic, actor, route, lit; double stamp, end; } Route28;
_Static_assert(sizeof(Route28)==32, "route28 wire layout");

static int read_route28(const Route28 *v, double now, int *ms, bool *active, bool *muted){
    *ms=0; *active=false; *muted=false;
    if (!v || v->magic!=0x38324653u || v->actor!=113 ||
        (v->route!=1842 && v->route!=1845) || v->lit>2 ||
        !isfinite(now) || !isfinite(v->stamp) || !isfinite(v->end) ||
        v->stamp<=0. || now<v->stamp) return 0;
    if (v->lit==1){
        if(v->end!=v->stamp || now-v->stamp>=1.25) return 0;
        *active=true;
    }else{
        if (v->end-v->stamp>8.000001 || now>=v->end) return 0;
        *muted=v->lit==2;
        *ms=(int)ceil((v->end-now)*1000.);
        if (*ms>8000) *ms=8000;
    }
    return (int)v->route;
}
/* A short, renewable lease on an otherwise idle HUD frame. Never a
   selection or input. An absent publisher and old idle frames stay dark. */
static bool read_q35(const Route28 *v, double now) {
    return v && v->magic==0x38324653u && v->actor==113 && !v->route && !v->lit &&
           isfinite(v->stamp) && isfinite(v->end) && v->stamp>0. &&
           fabs(v->end-v->stamp-1.25)<.000001 && now>=v->stamp && now<v->end;
}
static int current_hud35(int *ms, bool *active, bool *muted, bool *qready){
    static _Thread_local Route28 value;
    static _Thread_local ULONGLONG next;
    static _Thread_local LARGE_INTEGER hz;
    const ULONGLONG t=GetTickCount64();
    if (t>=next) {
        next=t+30;
        HANDLE f=CreateFileW(L"runtime\\route28.bin",GENERIC_READ,
            FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
        if (f!=INVALID_HANDLE_VALUE) {
            Route28 frame;
            DWORD n=0;
            if(GetFileSize(f,NULL)==sizeof(frame) && ReadFile(f,&frame,sizeof(frame),&n,NULL) &&
                n==sizeof(frame)) value=frame;
            else value.magic=0;
            CloseHandle(f);
        } else value.magic=0;
    }
    *ms=0; *active=false; *muted=false;
    if(qready)*qready=false;
    if(!value.magic)return 0;
    LARGE_INTEGER tick;
    if ((!hz.QuadPart && !QueryPerformanceFrequency(&hz)) || !QueryPerformanceCounter(&tick))return 0;
    const double now=tick.QuadPart/(double)hz.QuadPart;
    if(qready)*qready=read_q35(&value,now);
    return read_route28(&value,now,ms,active,muted);
}
static int current_route28(int *ms, bool *active, bool *muted){
    return current_hud35(ms,active,muted,NULL);
}

/* A thin gold rim inside the existing Q square, on the same small HUD
   strip as F. Require the orange ready artwork and its white glyph; never
   outline a hidden bar or grey cooldown. Leave the actual icon intact. */
static bool q_rim35(unsigned char *dst, int pitch, int w, int h, bool rgba) {
    if (!dst || w<16 || h<16 || w>512 || h>512 || pitch<w*4 ||
        (size_t)pitch>((size_t)-1)/(size_t)h) return false;
    const int r=rgba?0:2,b=2-r;
    int amber=0,ink=0;
    for(int j=0;j<h;j++) {
        const unsigned char *p=dst+(size_t)j*pitch;
        for(int i=0;i<w;i++,p+=4) {
            amber+=p[r]>154 && p[1]>56 && p[1]<170 && p[b]<105 && p[r]>p[1]+45;
            ink+=p[0]>194 && p[1]>194 && p[2]>194;
        }
    }
    if (amber*4<w*h || ink*14<w*h || ink*2>w*h) return false;
    const float unit=40.f/(w<h?w:h);
    for(int j=0;j<h;j++) {
        unsigned char *p=dst+(size_t)j*pitch;
        const float y=(j+.5f)*40.f/h;
        const float dy=y<20.f?y:40.f-y;
        for(int i=0;i<w;i++,p+=4) {
            const float x=(i+.5f)*40.f/w;
            const float dx=x<20.f?x:40.f-x;
            const float edge=dx<dy?dx:dy;
            if(edge>=5.5f) continue;
            const float corner=fmaxf(0.f,1.f-(dx+dy)/11.f);
            const float core=fminf(1.f,fmaxf(0.f,.5f+(.85f+.6f*corner-fabsf(edge-1.55f))/unit));
            const float feather=1.f-edge/5.5f;
            const float tint=core+(1.f-core)*.7f*feather*feather;
            const float green=166.f+65.f*core+17.f*corner;
            const float blue=38.f+98.f*core+68.f*corner;
            /* Add light without darkening white ink near the border. */
            p[r]=(unsigned char)(p[r]+(255.f-p[r])*tint+.5f);
            if(p[1]<green)p[1]=(unsigned char)(p[1]+(green-p[1])*tint+.5f);
            if(p[b]<blue)p[b]=(unsigned char)(p[b]+(blue-p[b])*tint+.5f);
        }
    }
    return true;
}
/* The body already owns the Dawn material (mode -1). Eye borrows only
   that material. No sword switch, camera mutation or suppression of casts. */
static bool eye31_mantle(int role,int mode) {
    if(role!=113 || mode!=90)return false;
    int ms=0; bool active=false,muted=false;
    int route=current_route28(&ms,&active,&muted);
    return route==1845 && active && !muted;
}
#endif
