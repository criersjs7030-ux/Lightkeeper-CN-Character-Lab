#pragma once
#ifndef TR17_CHECK
extern volatile LONG t17_transitionSlots,tr17_lastMenu;
#endif
enum { TR17_FIELD=1, TR17_MENU=2 };
static int tr17_context(int previous,int valid,int mode,int page,int showcase,int talent,int menuMesh){
    if(!valid||mode==90)return 0;
    return previous||menuMesh||page||showcase||talent||mode==13||mode==22;
}
static int tr17_for_draw(int prior,unsigned n,int slots,int fpLeg,int centered){
    // Actual geometry is a better signal than the previous presented image.
    // 17814 is shared; all 290 observed FP leg batches followed their own
    // arm pair in the same frame. There is no FP palette in a menu.
    if(n==15762||n==16899||n==1152||(n==17814&&!fpLeg))
        return slots&TR17_MENU ? (113<<8)|13 : 0;
    if(n==12024||n==17229||(n==17814&&fpLeg))
        return slots&TR17_FIELD ? (113<<8)|90 : 0;
    // 4656 is shared by both palettes and 17982 can appear on other heroes.
    // Leave them on the owner already chosen for the current page.
    if(n==39021){
        if(centered) return slots&TR17_MENU ? (113<<8)|13 : 0;
        return slots&TR17_FIELD ? (113<<8)|90 : 0;
    }
    return prior;
}
