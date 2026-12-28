/* In-memory HUD unit checks, zero windows, files or device contexts. */
#define WIN32_LEAN_AND_MEAN
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "route_clock28.h"

static void pixels(int w,int h,bool rgba,bool ready){
    static unsigned char data[192*192*4],orig[192*192*4];
    int pitch=w*4+16;
    int r=rgba?0:2,b=2-r;
    memset(data,47,sizeof(data));
    for(int j=0;j<h;j++)for(int i=0;i<w;i++){
        unsigned char *p=data+pitch*j+i*4;
        if(i>w/3 && i<2*w/3 && j>h/4 && j<3*h/4)
            p[0]=p[1]=p[2]=253;
        else {
            p[r]=ready?203:92;
            p[1]=97;
            p[b]=ready?31:92;
        }
    }
    memcpy(orig,data,sizeof(data));
    assert(q_rim35(data,pitch,w,h,rgba)==ready);
    int touched=0;
    for(int j=0;j<h;j++){
        for(int i=0;i<w;i++){
            const unsigned char *p=data+pitch*j+i*4,*q=orig+pitch*j+i*4;
            assert(p[3]==q[3] && p[r]>=q[r] && p[b]>=q[b] && p[1]>=q[1]);
            if(!memcmp(p,q,3))continue;
            assert(ready && (i<=w/6 || i>=w-1-w/6 || j<=h/6 || j>=h-1-h/6));
            touched++;
        }
        assert(!memcmp(data+j*pitch+w*4,orig+j*pitch+w*4,16));
    }
    assert(!memcmp(data+h*pitch,orig+h*pitch,sizeof(data)-h*pitch));
    assert((touched>w*h/10)==ready);
}

int main(void){
    Route28 v={0x38324653u,113,0,0,500.,501.25};
    bool lit=false,muted=false;
    int left=0;
    assert(read_q35(&v,500.) && read_q35(&v,501.2499));
    assert(!read_q35(&v,501.25) && !read_q35(&v,499.99));
    assert(!read_route28(&v,500.1,&left,&lit,&muted) && !lit && !muted && !left);
    v.actor=104;assert(!read_q35(&v,500.));
    v.actor=113;v.route=1842;assert(!read_q35(&v,500.));
    v.route=1845;assert(!read_q35(&v,500.));
    v.route=0;v.end=v.stamp;assert(!read_q35(&v,500.));
    v.end=INFINITY;assert(!read_q35(&v,500.));
    const int widths[]={16,20,30,40,50,60,80,120};
    for(int i=0;i<8;i++)for(int rgba=0;rgba<2;rgba++)for(int ready=0;ready<2;ready++){
        pixels(widths[i],widths[i],rgba!=0,ready!=0);
        pixels(widths[i],widths[i]+1,rgba!=0,ready!=0);
    }
    puts("PASS Q35 clocks and 64 HUD layouts");
    return 0;
}
