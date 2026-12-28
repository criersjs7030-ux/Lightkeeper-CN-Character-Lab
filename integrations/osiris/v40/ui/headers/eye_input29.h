/* F binding in this application's practice window only. The gun-based Super
   must not issue the client's Dawn transform or its camera change. A press
   carries the exact deadline shown by the HUD, never a target or damage. */
#ifndef OSIRIS_EYE_INPUT29_H
#define OSIRIS_EYE_INPUT29_H
#include "route_clock28.h"
extern volatile LONG model_target;
/* QV -> F is one PC action. Complete the lift only after the practice
   server has activated Eye and published its short-lived takeoff binding.
   Never send input outside this practice window or to the desktop. */
typedef void (*Eye30Action)(int,bool,int);
static SRWLOCK eye30_lock=SRWLOCK_INIT;
static double eye30_pressed,eye30_down;
static bool eye30_hand;
static void eye30_arm(double stamp) {
    AcquireSRWLockExclusive(&eye30_lock);
    if(!eye30_down && !eye30_hand) eye30_pressed=stamp;
    ReleaseSRWLockExclusive(&eye30_lock);
}
static bool eye30_local(int code,bool down,int repeat) {
    if(code!=45 && code!=4 && code!=37 && code!=61 && code!=111)return false;
    AcquireSRWLockExclusive(&eye30_lock);
    if(down && !repeat)eye30_pressed=0.;
    bool consume=false;
    if(code==45) {
        if(!repeat)eye30_hand=down;
        consume=eye30_down>0.;
    }
    ReleaseSRWLockExclusive(&eye30_lock);
    return consume;
}
static void eye30_step(Eye30Action action,double now,const Route28 *frame) {
    if(eye30_down>0.) {
        if(now-eye30_down>=.045 || !frame || eye30_hand) {
            action(45,false,0);
            eye30_down=0.;
        }
        return;
    }
    if(!eye30_pressed)return;
    if(now<eye30_pressed || now-eye30_pressed>=.56 || eye30_hand) {
        eye30_pressed=0.;
        return;
    }
    /* A temporary clock miss cannot consume F. A confirmed switch
       still cancels it. The local binding lives for 700 ms. */
    if(!frame)return;
    int ms=0; bool active=false,muted=false;
    if(read_route28(frame,now,&ms,&active,&muted)!=1845 || muted) {
        eye30_pressed=0.;
        return;
    }
    if(!active)return;
    if(frame->stamp<eye30_pressed || frame->stamp-eye30_pressed>=.45 ||
       now-frame->stamp>=.54) {
        eye30_pressed=0.;
        return;
    }
    if(now-frame->stamp<.095)return;
    eye30_pressed=0.;
    eye30_down=now;
    action(45,true,0);
}
static void eye30_tick(Eye30Action action) {
    AcquireSRWLockExclusive(&eye30_lock);
    if(eye30_pressed || eye30_down) {
        Route28 v;DWORD n=0; bool ok=false;
        LONG target=InterlockedCompareExchange(&model_target,0,0);
        if(target && target!=((113<<8)|90)) eye30_pressed=0.;
        if(target==((113<<8)|90)) {
            HANDLE f=CreateFileW(L"runtime\\route28.bin",GENERIC_READ,
                 FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
            if(f!=INVALID_HANDLE_VALUE){
                ok=ReadFile(f,&v,sizeof(v),&n,NULL) && n==sizeof(v);
                CloseHandle(f);
            }
        }
        LARGE_INTEGER hz,tick;
        if(QueryPerformanceFrequency(&hz) && QueryPerformanceCounter(&tick))
            eye30_step(action,tick.QuadPart/(double)hz.QuadPart,ok?&v:NULL);
        else eye30_step(action,0.,NULL);
    }
    ReleaseSRWLockExclusive(&eye30_lock);
}
/* Only the V40 local preset understands the second press. Reuse the existing
   fixed-size request file. The extra timestamp is the lease in which F was
   pressed, so an old request cannot be used to start a different Super. */
static bool echo40_enabled(void) {
    WCHAR value[2];
    return GetEnvironmentVariableW(L"H113_TALENTS40",value,2)==1 && value[0]==L'1';
}
static bool h113_eye_input29(int code,bool down,int repeat){
    static bool consumed;
    if(code!=34)return eye30_local(code,down,repeat);
    if(!down){bool old=consumed; consumed=false; return old;}
    if(repeat)return consumed;
    consumed=false;
    if(InterlockedCompareExchange(&model_target,0,0)!=((113<<8)|90))return false;
    HANDLE f=CreateFileW(L"runtime\\route28.bin",GENERIC_READ,
        FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE)return false;
    Route28 v;DWORD n=0;
    BOOL ok=ReadFile(f,&v,sizeof(v),&n,NULL);CloseHandle(f);
    LARGE_INTEGER hz,tick;
    if(!ok || n!=sizeof(v) || !QueryPerformanceFrequency(&hz) || !QueryPerformanceCounter(&tick))return false;
    const double now=tick.QuadPart/(double)hz.QuadPart;
    int ms;bool active,muted;
    const int route=read_route28(&v,now,&ms,&active,&muted);
    const bool echo=active && echo40_enabled();
    if(!echo && route!=1845)return false;
    consumed=true;
    if((active && !echo) || muted)return true;
    v.magic=echo?0x30484345u:0x39455945u;
    v.stamp=now;
    HANDLE dst=CreateFileW(L"runtime\\eye29.intent",GENERIC_WRITE|FILE_READ_ATTRIBUTES,
        FILE_SHARE_READ|FILE_SHARE_WRITE,NULL,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,NULL);
    if(dst==INVALID_HANDLE_VALUE)return true;
    BY_HANDLE_FILE_INFORMATION info;
    if(GetFileType(dst)==FILE_TYPE_DISK && GetFileInformationByHandle(dst,&info) &&
       !(info.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY)) &&
       info.nNumberOfLinks==1 && !info.nFileSizeHigh && info.nFileSizeLow==sizeof(v))
        if(WriteFile(dst,&v,sizeof(v),&n,NULL) && n==sizeof(v) && !echo)eye30_arm(now);
    CloseHandle(dst);
    return true;
}
#endif
