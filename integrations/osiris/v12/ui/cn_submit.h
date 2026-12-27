#include "stream.h"
#include "trial_tags.h"
#include "battle_nodes.h"
#include "native_editor.h"
volatile LONG m8_showcase,m8_relic,m8_talent;
volatile LONG m9_orbit_enabled;
extern volatile LONG osiris_orbit_mdeg;
extern volatile LONG osiris_display_tap_x,osiris_display_tap_y,osiris_display_tap_time;
extern volatile LONG model_target;
extern volatile LONG m9_deploy_tap;
extern bool m9_focus_current(LONG token,int x,int y);
static void sync_deployed_preview(int kind){
    static int prior,waiting;
    static DWORD changed;
    static LONG release;
    int state=pair_deployed?book.active:-owner;
    if(book.focus || book.serial){prior=state;waiting=0;return;}
    DWORD now=GetTickCount();
    LONG tap=InterlockedCompareExchange(&m9_deploy_tap,0,0);
    if(state && state!=prior){
        // Negative state means a third hero is active. Toggling the
        // favorite there never constitutes a deployment.
        waiting=0;
        if(pair_deployed && prior && tap && now-(DWORD)tap<=900){
            waiting=state;changed=now;release=tap;
        }
        prior=state;
    }
    if(!waiting)return;
    if(state!=waiting || release!=tap || now-changed>850 || kind==90 || kind>=22){
        waiting=0;
        return;
    }
    if(!role_page || !pair_trial || now-changed<115)return;
    // A true first-row selection or a new click wins. Native refresh may
    // clear the white frame entirely but leave the reserve in the preview.
    int current=expanded?7:4,reserve=expanded?8:5;
    if(face_selection==current){waiting=0;return;}
    if(face_selection!=reserve || match_set(&overview,1)<0)return;
    int y=expanded?155+shift_y:trial_y+36;
    // Returning from a third hero scrolls the paired row up by 87px.
    // The native hit rectangle extends eight pixels below the copper
    // edge; use the middle of the visible strip, never the row below.
    if(!expanded && y<196 && trial_y+74>=187)
        y=(186+trial_y+74+8)/2;
    if(y<(expanded?108:190) || y>(expanded?280:360))return;
    if(m9_focus_current(release,expanded?96:71,y))
        LOGI("M9 roster refocus owner=%d expanded=%d y=%d",state,(int)expanded,y);
    waiting=0;
}
static void studio_page(int kind){
    static DWORD lastTap,armedAt;
    static int armed;
    static bool node;
    DWORD now=GetTickCount(),tap=(DWORD)InterlockedCompareExchange(&osiris_display_tap_time,0,0);
    int prior=InterlockedCompareExchange(&model_target,0,0)&255;
    InterlockedExchange(&m8_relic,kind>=22 && kind<=26);
    if(tap!=lastTap){
        int x=osiris_display_tap_x,y=osiris_display_tap_y;
        lastTap=tap;
        armed=0;
        if(!m8_showcase && !m8_talent && now-tap<480 && (prior==13||prior==14)){
            bool overview=ui.mode>=13 && ui.mode<=17;
            bool grid=ui.mode>=4 && ui.mode<=8;
            bool display=overview && x>=683 && x<=865 && y>=485 && y<=568;
            bool talent=grid && x>=422 && x<=1220 && y>=269 && y<=633;
            if(display || talent){node=talent;armed=prior;armedAt=tap;}
        }
    }
    // The rightmost talent nodes receive native mouse-down directly.
    // A slight pointer shift can cancel our release even though the game
    // has opened the detail page. Confirm its three-character heading.
    if(!armed && !m8_showcase && !m8_talent && kind==0 &&
       (prior==13 || prior==14) && ui.mode>=4 && ui.mode<=8 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_WHITE,102,21,167,45)>=36 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_WHITE,151,21,169,45)>=11 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,179,21,239,45)>=11){
        armed=prior;node=true;armedAt=now;
    }
    bool closed=kind==90 || kind>=22 || !owner;
    if(armed && (now-armedAt>1100 || closed || owner!=(armed==13?113:104)))armed=0;
    int hidden=m8_showcase?m8_showcase:m8_talent;
    if(hidden && (closed || owner!=(hidden==13?113:104) ||
                  (kind>=13 && kind<=17) || (role_page && kind>=4 && kind<=8 && face_selection))){
        LOGI("M8 detail exit %d -> %d",hidden,kind);
        InterlockedExchange(&m8_showcase,0);
        InterlockedExchange(&m8_talent,0);
    }
    if(armed && !m8_showcase && !m8_talent && kind==0){
        InterlockedExchange(node?&m8_talent:&m8_showcase,armed);
        LOGI("M8 %s enter %d",node?"talent":"showcase",armed);
        armed=0;
    }
    if(!m8_showcase && !m8_talent && !armed && (closed || (kind>=4 && kind<=8 &&
          face_selection && face_selection!=(owner==113?4:5) && face_selection!=(owner==113?7:8))))
        InterlockedExchange(&osiris_orbit_mdeg,0);
}
static int pick_mode(void){
    int kind=cn_panel_kind(ui.mapped,ui.w,ui.h,ui.rgba);
    role_page=false;
    if(!kind && ui.portrait_ok)kind=portrait_kind();
    if(ui.portrait_ok)kind=relic_mode(kind);
    if(kind>=30 && kind<=42){
        int id=kind>=40?kind-40+8:kind-30;
        int key=appearance_key(kind);
        if(!key)return 0;
        if(ui.keys[id]!=key || (live.compare && ui.compare_key!=key*4+id)){
            if(!paint_text(SHEET_BASE+id,L" ",0,0,18) ||
               (live.compare && !paint_text(SHEET_END+3,L" ",0,0,18)))return 0;
            ui.keys[id]=key;
            if(live.compare)ui.compare_key=key*4+id;
            LOGI("Sunbook: node=%d rank=%d preview=%d simple=%d old=%d",id,live.level,live.target,live.compact,live.old);
        }
        if(live.compare)kind+=20;
    }
    static ULONGLONG chaos_seen;
    ULONGLONG t=GetTickCount64();
    if(kind==2)chaos_seen=t;
    if(kind==3 && ui.mode!=2 && ui.mode!=3 && (!chaos_seen || t-chaos_seen>750))kind=0;
    if(kind==3)chaos_seen=t;
    return kind;
}
static void panel_frame(VkQueue q,VkPresentInfoKHR *pi) {
    extern bool g_fit_window;
    if(!g_fit_window || !g_sc.sc || pi->swapchainCount!=1 || pi->pSwapchains[0]!=g_sc.sc
       || pi->pImageIndices[0]>=g_sc.n || pi->waitSemaphoreCount>16 || swapchain_size_changed(g_sc.sc))return;
    if(ui.surface!=g_sc.sc){
        input_page(0);
        panel_end();
        ui.valid=panel_start(q);
        if(!ui.valid)LOGW("CN panel: not enabled on this surface");
    }
    if(!ui.valid)return;
    int i=pi->pImageIndices[0];
    const LONG64 now=(LONG64)GetTickCount64();
    /* HUD-only frames copy two narrow strips. A roster click, a key,
       leaving the HUD or resizing switches to full menu inspection. */
    bool small=ui.mode==90 && now>InterlockedCompareExchange64(&roster_until,0,0);
    VkCommandBuffer probe=panel_commands(i,small?1:0,NULL,0);
    DEV_FN(vkResetFences);DEV_FN(vkWaitForFences);
    if(!panel_send(q,pi,probe,&ui.done[i],ui.probe) ||
       vkWaitForFences(g_dev,1,&ui.probe,VK_TRUE,UINT64_MAX)!=VK_SUCCESS ||
       vkResetFences(g_dev,1,&ui.probe)!=VK_SUCCESS){
        input_page(0);ui.valid=false;LOGW("Osiris HUD: probe failed");return;
    }
    static ULONGLONG owner_checked;
    static int actual;
    if(!small || !owner || now-owner_checked>200){
        actual=portrait_owner();owner_checked=now;
    }
    owner=actual;
    bool hud=ui.portrait_ok && hud_matches();
    book_owner(actual,hud);
    if(hud && osiris_deployed)battle_sample();
    int kind=hud?90:(small?0:pick_mode());
    /* The active character is always editable. No trial slot or edit gesture. */

    studio_page(kind);
    bool allow_orbit=kind>=13 && kind<=17 && role_page && !m8_showcase && !m8_talent;
    InterlockedExchange(&m9_orbit_enabled,allow_orbit);
    if(!allow_orbit)InterlockedExchange(&osiris_orbit_mdeg,0);
    if(!kind || kind==90) {
        /* Empty frames must not leak selection geometry into input. */
        face_selection=0;
    }
    if(kind!=ui.mode)LOGI("CN panel: %d -> %d",ui.mode,kind);
    ui.mode=kind;
    VkBufferImageCopy spans[100];
    unsigned n=0;
    // The caption ends before the native yellow power icon. Only paint
    // the deployed Osiris editor in the two-tab weapon inventory.
    if(kind==0 && book.active==113 && book.focus && !m8_showcase && !m8_talent &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_WHITE,102,21,149,46)>18 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,158,21,215,46)>9 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_GOLD,220,21,265,46)>6 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,25,101,143,123)>7)
        spans[n++]=ui.text[SHEET_END+17];
    if(m8_showcase && kind==0 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,103,21,149,45)>7)
        spans[n++]=ui.text[SHEET_END+16];
    if(m8_talent && kind==0 &&
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,103,21,166,45)>7){
        VkBufferImageCopy name=ui.text[SHEET_END+16];
        // The artifact inventory opens from the same character view
        // but has a two-character heading, one glyph shorter than talents.
        bool short_title=cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_WHITE,151,21,169,45)<11;
        name.imageOffset.x=MulDiv(short_title?151:176,ui.w,1280);
        spans[n++]=name;
    }
    if(kind==90){
        if(osiris_deployed)n=hud_spans(ui.text[SHEET_END+4],spans);
    }else if(kind==70){
        spans[n++]=ui.text[TAG_BASE+2];
    }else if(kind){
        if(kind<4)spans[n++]=ui.text[kind];
        else {
            n=relic_spans(kind,spans);

            if((kind>=22 && kind<=26)||(kind>=30 && kind<38)||(kind>=50 && kind<58))
                n+=battle_nodes(spans+n,kind);
        }
    }
    if(n && !panel_send(q,pi,panel_commands(i,2,spans,n),&ui.painted[i],VK_NULL_HANDLE)){
        input_page(0);ui.valid=false;LOGW("Osiris HUD: paint failed");return;
    }
    input_page(kind==70 ? 70 : (kind>=22 && kind<58?kind:0));
}
