#ifndef LK_HUD40_H
#define LK_HUD40_H
/* Draw into an owned, top-down 16:9 HUD viewport. The host identifies
   a live h113 battle. It also owns all memory and screen presentation. */
#include "route_clock28.h"
#include "route_paint28.h"
static bool paint_hud40(unsigned char *dst,int pitch,int w,int h,bool rgba,bool battle113){
    if(!battle113 || !dst || w<640 || h<360 || w>16384 || h>9216 ||
       pitch<4*w || (size_t)pitch>((size_t)-1)/(size_t)h ||
       w*9-h*16>16 || h*16-w*9>16)return false;
    int ms=0;
    bool active=false,muted=false,ready=false;
    int route=current_hud35(&ms,&active,&muted,&ready);
    if(!route && !ready)return false;
    int x=((route?19:107)*w+640)/1280;
    int y=((route?574:615)*h+360)/720;
    int width=((route?104:147)*w+640)/1280-x;
    int height=((route?659:655)*h+360)/720-y;
    unsigned char *p=dst+(size_t)y*pitch+4*x;
    if(route)return route_paint28(p,pitch,width,height,rgba,route,ms,active,muted);
    return q_rim35(p,pitch,width,height,rgba);
}
#endif
