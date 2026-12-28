/* The normal practice binding in an ephemeral local directory.
   No window, global keyboard state or external process access. */
#define WIN32_LEAN_AND_MEAN
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <windows.h>
#include "eye_input29.h"

volatile LONG model_target;
static double monotonic(void) {
    LARGE_INTEGER tick, hz;
    assert(QueryPerformanceFrequency(&hz) && QueryPerformanceCounter(&tick));
    return tick.QuadPart / (double)hz.QuadPart;
}
static void put(const char *name, const Route28 *v) {
    FILE *f=NULL;
    assert(!fopen_s(&f,name,"wb"));
    assert(fwrite(v,sizeof(*v),1,f)==1);
    assert(!fclose(f));
}
static Route28 packet(void) {
    FILE *f=NULL;
    Route28 v={0};
    assert(!fopen_s(&f,"runtime/eye29.intent","rb"));
    assert(fread(&v,sizeof(v),1,f)==1);
    assert(fgetc(f)==EOF && !fclose(f));
    return v;
}
static Route28 arm(DWORD route,DWORD lit,double age) {
    double now=monotonic()-age;
    Route28 v={0x38324653u,113,route,lit,now,lit==1?now:now+8.};
    put("runtime/route28.bin",&v);
    return v;
}
static bool key(bool down,int rep) {return h113_eye_input29(34,down,rep);}
static void press(bool consumed) {
    assert(key(true,0)==consumed);
    assert(key(true,1)==consumed);
    assert(key(false,0)==consumed);
}
static void pass(DWORD route,const char *name) {
    bool gun=route==1845;
    Route28 nil={0};
    model_target=(113<<8)|90;
    put("runtime/eye29.intent",&nil);
    assert(SetEnvironmentVariableW(L"H113_TALENTS40",L"0"));
    arm(route,1,0.);
    press(gun);
    assert(!packet().magic);
    assert(SetEnvironmentVariableW(L"H113_TALENTS40",L"1"));
    arm(route,1,1.5);
    press(false);
    assert(!packet().magic);
    arm(route,2,0.);
    press(gun);
    assert(!packet().magic);
    model_target=(104<<8)|90;
    arm(route,1,0.);
    press(false);
    model_target=(113<<8)|12;
    press(false);
    assert(!packet().magic);
    model_target=(113<<8)|90;
    arm(route,0,0.);
    assert(key(true,0)==gun);
    Route28 old=packet();
    assert(old.magic==(gun?0x39455945u:0u));
    if (gun) {
        assert(eye30_pressed==old.stamp);
        // Simulate completion of the initial Eye lift.
        eye30_pressed=0.;
    }
    Route28 lease=arm(route,1,0.);
    for(int i=0;i<64;i++)assert(key(true,1)==gun);
    assert(key(false,0)==gun);
    Route28 same=packet();
    assert(!memcmp(&same,&old,sizeof(old)));
    assert(!h113_eye_input29(45,true,0) && !h113_eye_input29(45,false,0));
    assert(!h113_eye_input29(50,true,0) && !h113_eye_input29(50,false,0));
    assert(key(true,0));
    Route28 edge=packet();
    assert(edge.magic==0x30484345u && edge.route==route && edge.lit==1 && edge.actor==113);
    assert(edge.end==lease.stamp && edge.stamp>=lease.stamp && !eye30_pressed);
    for(int i=0;i<64;i++)assert(key(true,1));
    arm(route,0,0.);
    assert(key(false,0) && !key(false,0));
    same=packet();
    assert(!memcmp(&same,&edge,sizeof(edge)) && !eye30_pressed);
    put(name,&edge);
}
int main(void) {
    pass(1842,"dawn.bin");
    pass(1845,"eye.bin");
    puts("PASS both first casts, 256 repeats, stale/muted, H104, preview, Q/V, V39, and both independent V40 F edges");
    return 0;
}
