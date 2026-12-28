/* Headless Win32 regression test for the actual practice HUD, built with C17. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "hud40.h"
#include "route_paint28.h"
#include "eye_input29.h"
volatile LONG model_target;
static int pressed30,released30;
static void practice_action(int key,bool down,int repeat) {
    assert(key==45 && !repeat);
    if(down) ++pressed30;
    else ++released30;
    assert(pressed30-released30==0 || pressed30-released30==1);
}

static unsigned tests;
static unsigned exercise(const Route28 *frame, double elapsed, int expected_ms, int scale) {
    int ms=0;
    bool lit=false,muted=false;
    int choice=read_route28(frame,frame->stamp+elapsed,&ms,&lit,&muted);
    assert(ms==expected_ms);
    assert(choice==((ms>0 || lit)?(int)frame->route:0));
    if(choice){
        assert(lit==(frame->lit==1));
        assert(muted==(frame->lit==2));
    }
    int width=85*scale/2,height=85*scale/2,pitch=4*width+40;
    size_t len=(size_t)pitch*height;
    unsigned char *dst=malloc(len),*right=malloc(len);
    assert(dst && right);
    memset(dst,32,len);
    memset(right,32,len);
    assert(route_paint28(dst,pitch,width,height,false,choice,ms,lit,muted)==(choice!=0));
    assert(route_paint28(right,pitch,width,height,true,choice,ms,lit,muted)==(choice!=0));
    unsigned digest=0;
    for(int j=0;j<height;j++){
        for(int i=0;i<width;++i){
            unsigned char *p=dst+j*pitch+i*4,*q=right+j*pitch+i*4;
            assert(p[3]==32 && q[3]==32);
            for(int ch=0;ch<3;++ch){
                assert(p[ch]==q[2-ch]);
                digest=digest*33u+(p[ch]^32);
            }
        }
        for(int k=4*width;k<pitch;k++)assert(dst[j*pitch+k]==32 && right[j*pitch+k]==32);
    }
    free(dst);free(right);
    assert((digest!=0)==(choice!=0));
    ++tests;
    return digest;
}
int main(void) {
    for(int profile=0;profile<2;++profile){
        Route28 frames[8];
        FILE *fp=NULL;
        assert(fopen_s(&fp,profile?"growth.bin":"full.bin","rb")==0);
        assert(fread(frames,sizeof(frames),1,fp)==1 && fgetc(fp)==EOF);
        fclose(fp);
        assert(frames[0].route==1842 && frames[2].route==1845);
        for(int scale=1;scale<=6;scale++){
            unsigned last[2]={0};
            for(int j=0;j<8;j++){
                unsigned a=exercise(&frames[0],j,8000-1000*j,scale);
                unsigned b=exercise(&frames[2],j,8000-1000*j,scale);
                assert(a!=b && a!=last[0] && b!=last[1]);
                last[0]=a;last[1]=b;
            }
            assert(exercise(&frames[0],7.9995,1,scale));
            assert(!exercise(&frames[0],8.,0,scale));
            assert(!exercise(&frames[2],8.,0,scale));
            assert(!exercise(&frames[1],0.,0,scale));
            assert(exercise(&frames[4],2.,6000,scale)!=exercise(&frames[5],0.,6000,scale));
            assert(exercise(&frames[3],0.,0,scale)!=exercise(&frames[6],0.,0,scale));
            assert(!exercise(&frames[6],1.25,0,scale));
            assert(!exercise(&frames[7],0.,0,scale));
            Route28 wrong=frames[0];wrong.actor=104;
            assert(!exercise(&wrong,0.,0,scale));

        }
    }
    LARGE_INTEGER freq,stamp;
    assert(QueryPerformanceFrequency(&freq) && QueryPerformanceCounter(&stamp));
    double now=stamp.QuadPart/(double)freq.QuadPart;
    Route28 sample={0x38324653u,113,1845,0,now,now+8.};
    FILE *clock=NULL;
    assert(fopen_s(&clock,"runtime/route28.bin","wb")==0);
    assert(fwrite(&sample,sizeof(sample),1,clock)==1);
    fclose(clock);
    int left=0;bool lit=false,muted=false;
    assert(current_route28(&left,&lit,&muted)==1845 && left>0 && left<=8000 && !lit && !muted);
    static unsigned char viewport[720*1280*4];
    assert(!paint_hud40(viewport,5120,1280,720,true,false));
    assert(!paint_hud40(viewport,5119,1280,720,true,true));
    assert(!paint_hud40(viewport,5120,1280,640,true,true));
    assert(paint_hud40(viewport,5120,1280,720,true,true));
    int ink=0;
    for(int j=0;j<720;j++)for(int i=0;i<1280;i++){
        unsigned char *pixel=viewport + 4*(1280*j+i);
        if(pixel[0] || pixel[1] || pixel[2]){
            assert(i>=19 && i<104 && j>=574 && j<659);
            ++ink;
        }
    }
    assert(ink>0);
    FILE *intent=NULL;
    Route28 zero={0},readback={0};
    assert(fopen_s(&intent,"runtime/eye29.intent","wb")==0);
    assert(fwrite(&zero,sizeof(zero),1,intent)==1);
    fclose(intent);
    model_target=(104<<8)|90;
    assert(!h113_eye_input29(34,true,0));
    model_target=(113<<8)|12;
    assert(!h113_eye_input29(34,true,0));
    model_target=(113<<8)|90;
    assert(!h113_eye_input29(33,true,0));
    assert(h113_eye_input29(34,true,0));
    assert(h113_eye_input29(34,true,1));
    assert(h113_eye_input29(34,false,0));
    assert(!h113_eye_input29(34,false,0));
    assert(fopen_s(&intent,"runtime/eye29.intent","rb")==0);
    assert(fread(&readback,sizeof(readback),1,intent)==1);
    fclose(intent);
    assert(readback.magic==0x39455945u && readback.actor==113 && readback.route==1845 &&
        readback.stamp>=now && readback.stamp<sample.end && readback.end==sample.end);
    /* Its first active frame owns the one automatic lift. A duplicated
       frame, a different hero, an expired deadline and an ordinary Q cannot. */
    Route28 active30=sample;
    double ack=readback.stamp+.070;
    active30.end=active30.stamp=ack;active30.lit=1;
    eye30_step(practice_action,ack-.02,&sample);
    eye30_step(practice_action,ack+.05,&active30);
    assert(!pressed30 && !released30);
    eye30_step(practice_action,ack+.11,&active30);
    assert(pressed30==1 && !released30);
    eye30_step(practice_action,ack+.12,&active30);
    assert(pressed30==1 && !released30);
    eye30_step(practice_action,ack+.17,&active30);
    eye30_step(practice_action,ack+.23,&active30);
    assert(pressed30==1 && released30==1);
    eye30_arm(ack-.02);
    eye30_step(practice_action,ack+.075,NULL);
    assert(eye30_pressed && !eye30_down);
    eye30_step(practice_action,ack+.41,&active30);
    assert(pressed30==2 && released30==1);
    eye30_step(practice_action,ack+.47,&active30);
    assert(released30==2);
    eye30_arm(ack-.02);
    eye30_step(practice_action,ack+.59,&active30);
    assert(!eye30_pressed && !eye30_down);
    eye30_arm(ack+.01);
    eye30_step(practice_action,ack+.15,&active30);
    eye30_arm(ack-.03);
    h113_eye_input29(45,true,0);h113_eye_input29(45,false,0);
    eye30_step(practice_action,ack+.17,&active30);
    eye30_arm(ack-.02);
    model_target=(104<<8)|90;
    eye30_tick(practice_action);
    assert(!eye30_pressed);
    model_target=(113<<8)|90;
    assert(pressed30==2 && released30==2);
    assert(!eye31_mantle(113,90));
    /* Pass live frames through the exact material selector used in the body draw. */
    for(int kind=0;kind<8;++kind){
        Sleep(35);
        assert(QueryPerformanceCounter(&stamp));
        double at=stamp.QuadPart/(double)freq.QuadPart;
        Route28 v={0x38324653u,113,1845,1,at,at};
        if(kind==1){v.lit=0; v.end+=8.;}
        if(kind==2){v.lit=2; v.end+=8.;}
        if(kind==3)v.route=1842;
        if(kind==4)v.actor=104;
        if(kind==5){v.end-=1.26;v.stamp=v.end;}
        if(kind==7){v.route=0;v.lit=0;}
        assert(fopen_s(&clock,"runtime/route28.bin","wb")==0);
        assert(fwrite(&v,sizeof(v),1,clock)==1);
        fclose(clock);
        assert(!eye31_mantle(104,90) && !eye31_mantle(113,13) && !eye31_mantle(113,14));
        assert(eye31_mantle(113,90)==(kind==0 || kind==6));
    }
    sample.route=1842;
    assert(fopen_s(&clock,"runtime/route28.bin","wb")==0);
    assert(fwrite(&sample,sizeof(sample),1,clock)==1);
    fclose(clock);
    assert(!h113_eye_input29(34,true,0));


    printf("PASS %u paired BGRA/RGBA renders with two clock origins, 6 scales, normal + missed-frame lift, 8 mantle transitions, no late or duplicate action, never visible.\n",tests);
    return 0;
}
