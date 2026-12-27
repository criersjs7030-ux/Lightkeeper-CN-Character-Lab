/* Detect the two paired cards on the unpainted frame. Coordinates are logical,
   so the list can move independently of the outer window size. */
static int owner;
extern volatile LONG m9_list_tap;
static bool role_page,trial_selected,expanded;
static bool green_edge(int x,int y){
    const unsigned char *p=pt(x,y);
    return p[1]>58 && p[1]>p[0]+23 && p[1]>p[2]+23;
}
static bool tan_chin(int base){
    int n=0;
    for(int y=base-23;y<base-15;y+=2)for(int x=60;x<78;x+=2){
        const unsigned char *p=pt(x,y);
        int r=p[ui.rgba?0:2],b=p[ui.rgba?2:0];
        n+=r>72 && 10*r>17*p[1] && 20*r>33*b;
    }
    return n>=11;
}
static bool green_eyes(int base){
    int n=0;
    for(int y=base-50;y<base-37;y++)
        for(int x=54;x<88;x++)n+=green_edge(x,y);
    return n>=4;
}
static int white_card(int bottom){
    int n=0,visible=0;
    for(int y=bottom-74;y<bottom;y+=3){
        if(y<188 || y>=492)continue;
        visible++;
        for(int x=24;x<=28;x++){
            const unsigned char *p=pt(x,y);
            if(p[0]>149 && p[1]>149 && p[2]>149){n++;break;}
        }
    }
    if(visible>3 && n*2>=visible)return 1;
    return bottom>=182 && bottom<481 && white_line(1,bottom+8,25,116)>=59;
}
/* Offscreen cards no longer provide a portrait or a title in the artifact,
 * talent, ascension and story tabs. A new selection in the visible list
 * produces two white rails. Ignore the small remnant at the clipping line. */
static bool narrow_new_selection(void){
    int run=0;
    for(int y=187;y<509;y+=2){
        bool left=false,right=false;
        for(int x=24;x<=28;x++){
            const unsigned char *p=pt(x,y);
            if(p[0]>149 && p[1]>149 && p[2]>149){left=true;break;}
        }
        if(left)for(int x=112;x<=117;x++){
            const unsigned char *p=pt(x,y);
            if(p[0]>149 && p[1]>149 && p[2]>149){right=true;break;}
        }
        run=left&&right?run+1:0;
        if(run>=7 && y-2*(run-1)>195)return true;
    }
    return false;
}
/* After deployment the list can stop 87px up with only the trial row's
 * copper foot still visible. The client sometimes does not draw its last
 * white pixel row. Confirm the native trial-level caption before painting
 * over it. Its two runs of text distinguish it from orange entrance FX. */
static bool clipped_current(int bottom){
    if(!pair_deployed || bottom>198)return false;
    for(int y=bottom+6;y<=bottom+10;y++)
        if(y>=188 && white_line(1,y,25,116)>=68)return true;
    if(match_set(&overview,1)<0)return false;
    int left=cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,912,98,982,118);
    int right=cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,984,98,1062,118);
    return left>=9 && left<=66 && right>=9 && right<=66;
}
#include "wide_track.h"
static int portrait_kind(void) {
    static int selected_slot;
    static int old_owner;
    static int prior_trial;
    static bool star_focus;
    static bool last_tan_reserve;
    static ULONGLONG last_seen;
    static LONG consumed_list_tap;
    const ULONGLONG now=GetTickCount64();
    LONG tap=InterlockedCompareExchange(&m9_list_tap,0,0);
    bool list_click=tap!=consumed_list_tap && (DWORD)now-(DWORD)(tap&~3L)<300 &&
                    (expanded || (tap&3)==1);
    consumed_list_tap=tap;
    shift_y=trial_y=face_selection=0;
    face_visible=pair_trial=role_page=trial_selected=expanded=false;
    ui.prime_badge=false;
    bool flipped=last_tan_reserve && !pair_deployed && owner==104;
    last_tan_reserve=!pair_deployed && owner==113;
    if(ui.mode==90 || list_click){star_focus=false;selected_slot=old_owner=prior_trial=0;}
    if(pair_deployed || owner!=104)star_focus=false;
    else if(flipped)star_focus=true;
    if(!pair_deployed && owner!=104){
        selected_slot=old_owner=prior_trial=0;
        return 0;
    }
    if(!owner || cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,81,21,129,47)<10 ||
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,24,64,182,69)<18)return 0;
    role_page=true;
    int k=owner==113?4:5;
    int big=owner==113?7:8;
    int prior_wide=pair_deployed ? ((old_owner==owner && selected_slot)?selected_slot+3:0) : (star_focus?8:0);
    if(wide_track(big,prior_wide)){
        if(!pair_deployed)star_focus=face_selection==8;
        else {old_owner=owner;selected_slot=face_selection>=7?face_selection-3:0;}
        return big;
    }
    int trial=0,other=0,run=0,rows=0,fragment=0;
    /* Bottom orange bar is 5px high. The upper border is only 2px high. */
    for(int y=185;y<483;y++){
        int n=0;
        for(int x=52;x<103;x+=3){
            const unsigned char *p=pt(x,y);
            int r=p[ui.rgba?0:2],g=p[1],b=p[ui.rgba?2:0];
            n+=r>104 && g>60 && r>g+24 && g>b+24;
        }
        run=n>=11?run+1:0;
        if(run!=4)continue;
        int bottom=y-3,green=0;
        rows++;
        /* At the very top only the 5px gold foot can remain. Follow it
           only from a previously identified paired slot on the same page. */
        if(bottom<212 && prior_trial && old_owner==owner && now-last_seen<=130 &&
           prior_trial+103<276 && abs(bottom-(prior_trial+103))<68)
            fragment=bottom;
        for(int j=bottom-5;j<bottom;j++)for(int x=50;x<98;x+=3)green+=green_edge(x,j);
        if(green>=12 && bottom<376){
            if(bottom<209 || green_eyes(bottom) || tan_chin(bottom) ||
               cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_GOLD,55,bottom-76,70,bottom-62)>12)
                trial=bottom;
        }else if(!other && bottom>=202 && bottom<=485 &&
                 ((bottom<237 && tan_chin(bottom)) ||
                  (tan_chin(bottom)&&green_eyes(bottom))))other=bottom;
        if(trial && other)break;
    }
    if(!pair_deployed){
        /* Non-pair occupants of the green first tile are native heroes.
           Follow only the red/green visor on the visible starred reserve. */
        old_owner=prior_trial=selected_slot=0;
        if(!other){
            // Scroll changes geometry only. Keep the actual selection
            // on every tab, without painting over the replacement row.
            if(narrow_new_selection())star_focus=false;
            else if(match_set(&overview,1)>=0 || match_set(&tree_title,1)>=0)
                star_focus=true;
            if(star_focus){
                face_selection=5;
                return 5;
            }
            return 0;
        }
        shift_y=other-378;
        face_visible=true;
        int top=faces[5].t+shift_y;
        ui.prime_badge=top>=180 && cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_GOLD,55,top+1,70,top+12)>=18;
        if(white_card(other))star_focus=true;
        else if(white_card(other-103) || (other<389 && white_card(other+103)) ||
                (other<286 && white_card(other+206)))star_focus=false;
        face_selection=star_focus?5:0;
        return 5;
    }
    if(trial && (!other || abs(other-trial-103)>2))other=trial+103;
    if(!trial && other && other<300)trial=other-103;
    if(!trial && fragment){other=fragment;trial=other-103;}
    if(!trial){
        /* A selected row can flash white on press. Its side rails remain green. */
        for(int y=187;y<372;y++){
            if(green_edge(109,y) && green_edge(33,y) && green_edge(109,y-2))trial=y+2;
        }
        if(trial && trial>=186 && !(green_eyes(trial) || tan_chin(trial) || trial<212))trial=0;
        if(trial)other=trial+103;
    }
    if (!trial && !rows && prior_trial && now-last_seen<=80 && old_owner==owner) {
        trial=prior_trial;other=trial+103;
    } else if(trial) {prior_trial=trial;last_seen=now;}
    if(!trial){
        if(narrow_new_selection())selected_slot=0;
        if(old_owner==owner && selected_slot==k){
            face_selection=k;
            trial_selected=k==4;
            return k;
        }
        if(now-last_seen>1000)selected_slot=0;
        return 0;
    }
    int base=k==4?trial:other;
    pair_trial=false;
    trial_y=trial-74;
    shift_y=base-(k==4?275:378);
    face_visible=base>186 && base<500;
    int top=faces[k].t+shift_y;
    ui.prime_badge=top>=180 && cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_GOLD,55,top+1,70,top+12)>=18;
    if(old_owner!=owner){selected_slot=0;old_owner=owner;}
    if(match_set(&overview,1)>=0 && cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_WHITE,1044,641,1132,667)>=12)selected_slot=4;
    else if(white_card(trial) || clipped_current(trial))selected_slot=4;
    else if(white_card(other))selected_slot=5;
    else if((other+103<558 && white_card(other+103)) ||
            (other+206<558 && white_card(other+206)))selected_slot=0;
    else if(!selected_slot && match_set(&overview,1)>=0){
        selected_slot=0;
    }
    trial_selected=selected_slot==4;
    face_selection=selected_slot;
    return k;
}
