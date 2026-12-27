#pragma once
// A navigation request only. No skill, level, price or purchase command crosses
// this boundary. The actual purchase originates in the native relic panel.
extern volatile LONG m9_user_gesture;
extern volatile LONG m9_tap_position;
extern volatile LONG m9_gun_armed,m9_gun_tap;
extern bool m9_pick_editor(LONG gesture,int x,int y);
static struct {
    int active,focus,next,row,weapon,panel;
    DWORD serial,sent,acknowledged,since,changed,away;
    LONG gesture;
} book;
static bool book_acked(void){
    char line[96]={0};
    DWORD got=0;
    HANDLE f=CreateFileW(L"runtime\\editor.applied",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE)return false;
    BOOL ok=ReadFile(f,line,95,&got,NULL);
    CloseHandle(f);
    unsigned serial;int active,focus;
    return ok&&got&&sscanf(line,"%u %d %d",&serial,&active,&focus)==3 &&
        serial==book.serial && active==book.active && focus==book.next;
}
static void book_select(int focus,int row,DWORD now){
    char line[96];
    DWORD serial=now&0x7fffffff;if(!serial)serial=1;
    int len=snprintf(line,sizeof line,"%lu %d %d\n",(unsigned long)serial,book.active,focus);
    HANDLE f=CreateFileW(L"runtime\\editor.intent",GENERIC_WRITE,0,NULL,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE)return;
    DWORD count=0;
    BOOL ok=WriteFile(f,line,len,&count,NULL);CloseHandle(f);
    if(!ok || count!=(DWORD)len)return;
    book.serial=serial;book.next=focus;book.row=row;book.sent=now;book.acknowledged=book.away=0;
    book.gesture=InterlockedCompareExchange(&m9_user_gesture,0,0);
    LOGI("M9 native book active=%d request=%d row=%d",book.active,focus,row);
}
// Run once for every native frame; never change the deployed HUD identity.
static void book_owner(int actual,bool hud){
    DWORD now=GetTickCount();
    if(!pair_deployed || book.active!=actual){
        memset(&book,0,sizeof book);
        if(pair_deployed)book.active=actual;
    }
    if(!book.active)return;
    if(book.serial && !book.acknowledged && book_acked()){
        book.focus=book.next;book.acknowledged=now;
        LOGI("M9 book ack %d %d",book.active,book.focus);
    }
    if(!hud && book.focus)owner=217-actual;
}
static void book_navigate(int kind,bool hud){
    static LONG used_tap;
    LONG tap=InterlockedCompareExchange(&m9_list_tap,0,0);
    LONG xy=InterlockedCompareExchange(&m9_tap_position,0,0);
    LONG tile=InterlockedExchange(&m9_gun_tap,0);
    InterlockedExchange(&m9_gun_armed,0);
    if(!book.active || hud || book.serial)used_tap=tap;
    if(!book.active)return;
    DWORD now=GetTickCount();
    int row=expanded?7:4;
    bool menu=role_page && !hud && kind>=4 && kind<=26;
    bool relic=menu && match_set(&tree_title,1)>=0;
    bool home=menu && !expanded && match_set(&overview,1)>=0;
    // One released tap opens the entire editable page. Scrolling, initial
    // focus and the deferred native navigation cannot generate such a tap.
    if(tap!=used_tap && now-(DWORD)(tap&~3L)<340 && menu && pair_trial &&
       (home || expanded) && face_selection==row && trial_selected && !book.serial){
        int px=xy&65535,py=xy>>16;
        int top=expanded?109+shift_y:trial_y;
        if(px>=(expanded?47:30) && px<=(expanded?148:115) &&
           py>=top-5 && py<=top+(expanded?99:82) && py>=(expanded?99:186)){
            used_tap=tap;
            book.weapon=0;
            book.panel=!book.focus;
            LOGI("M9 open editable overview active=%d focus=%d expanded=%d",book.active,book.panel,(int)expanded);
            book_select(book.panel,2,now);
            return;
        }
    }
    if(home && !book.focus && !book.serial && face_selection==4 && trial_selected && pair_trial){
        InterlockedExchange(&m9_gun_armed,(LONG)now);
        if(tile==1 || tile==2){
            book.weapon=tile;
            book_select(1,2,now);
            return;
        }
    }
    if(book.serial){
        if(!book.acknowledged && now-book.sent>1500){
            book_select(0,0,now);
            return;
        }
        if(!book.acknowledged || now-book.acknowledged<115)return;
        bool pending=book.row && book.gesture==InterlockedCompareExchange(&m9_user_gesture,0,0);
        if(pending && menu && pair_trial && (book.row!=2 || relic || home || expanded) &&
           (face_selection==(book.row==2?row:row+1) || (book.row==1 && !face_selection && !expanded))){
            int x=expanded?(book.row==2?224:95):71;
            int y=expanded?155+shift_y:trial_y+36+(book.row==2?103:0);
            if(!expanded && y<196 && y+38>=187)y=(186+y+46)/2;
            if(y>=(expanded?105:190) && y<=(expanded?266:485) &&
               m9_pick_editor(book.gesture,x,y))
                LOGI("M9 editor selection x=%d y=%d",x,y);
        }else if(pending && !hud && now-book.acknowledged<750 &&
                 (!menu || !face_selection || !pair_trial))return;
        book.serial=0;book.changed=now;book.since=0;
        return;
    }
    if(book.focus && hud){book.panel=0;book_select(0,0,now);return;}
    if(book.weapon){
        if(!book.focus || (DWORD)(now-book.changed)>1450 ||
           book.gesture!=InterlockedCompareExchange(&m9_user_gesture,0,0)){
            book.weapon=0;
        }else{
            if(home && face_selection==5 && now-book.changed>=390){
                if(m9_pick_editor(book.gesture,book.weapon==1?987:1180,497))
                    LOGI("M9 native weapon page hero=%d slot=%d",book.active,book.weapon);
                book.weapon=0;book.changed=now;
            }
            return;
        }
    }
    if(now-book.changed<420)return;
    // The tree title is read before any translated labels have been drawn.
    // Slowing down by a few frames avoids reacting to page transitions.
    if(relic && pair_trial && trial_selected && face_selection==row){
        if(!book.since)book.since=now;
        if(now-book.since>=105){
            book.panel=0;
            book_select(!book.focus,2,now);
            book.since=0;
        }
    }else book.since=0;
    if(!book.focus)return;
    if(book.panel){
        // A child page has no visible roster. Keep its owner until a real
        // selection outside the pair or an exit to the deployed HUD.
        if(menu && !face_selection && pair_trial){
            if(!book.away)book.away=now;
            if(now-book.away>330){book.panel=0;book_select(0,0,now);}
        }else book.away=0;
        return;
    }
    if(menu && (!relic || !face_selection)){
        if(!book.away)book.away=now;
        // On returning from the skill details the side rail reappears
        // before the title. Don't unbind and rebind on that animation.
        if(now-book.away>=(home?85:520))
            book_select(0,face_selection==row+1?1:0,now);
    }else book.away=0;
}
