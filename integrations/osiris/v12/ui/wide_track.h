/* The expanded list scrolls independently of the character being inspected.
 * Keep row geometry (strictly one frame) separate from page selection. */
static int wide_border(int slot){
    int x=card_box[slot].l,first=0;
    for(int y=98;y<508;y+=2){
        bool white=false;
        for(int i=x-1;i<=x+3;i++){
            const unsigned char *p=pt(i,y);
            if(p[0]>157 && p[1]>157 && p[2]>157){white=true;break;}
        }
        if(!white)first=0;
        else if(!first)first=y;
        else if(y-first>=12)return first;
    }
    return 0;
}
static bool wide_helmet(int center,int foot){
    int chin=0,eyes=0;
    for(int y=foot-33;y<foot-22;y+=2)for(int x=center-10;x<center+10;x+=2){
        const unsigned char *p=pt(x,y);
        int r=p[ui.rgba?0:2],b=p[ui.rgba?2:0];
        chin+=r>70 && 10*r>17*p[1] && 20*r>33*b;
    }
    if(chin<17)return false;
    if(foot<158)return true; // the visor has already scrolled out
    for(int y=foot-62;y<foot-48;y++)
        for(int x=center-23;x<center+23;x++)eyes+=green_edge(x,y);
    return eyes>=4;
}
static int wide_row(void){
    /* The two portrait frames end at the same five-pixel copper bar.
     * The left deployed card has a lime border just above this bar.
     * The right portrait is never inferred from that border alone. */
    int run=0;
    for(int y=98;y<509;y++){
        int copper=0;
        for(int x=181;x<266;x+=5){
            const unsigned char *p=pt(x,y);
            int r=p[ui.rgba?0:2],g=p[1],b=p[ui.rgba?2:0];
            copper+=r>104 && g>60 && r>g+24 && g>b+24;
        }
        run=copper>=13 ? run+1 : 0;
        if(run!=4)continue;
        int foot=y-3,green=0;
        for(int j=foot-5;j<foot;j++)for(int x=58;x<132;x+=4)
            green+=green_edge(x,j);
        if(green<10)continue;
        if(foot>=135 && !wide_helmet(223,foot))continue;
        if(foot>=135 && pair_deployed && !wide_helmet(96,foot))continue;
        return foot;
    }
    return 0;
}
static bool wide_track(int slot,int previous){
    /* The filter and sorting text stay put even after the first row is
     * fully offscreen. Both reads fit the small bottom-left probe. */
    if(cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,53,639,85,655)<12 ||
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,118,646,190,656)<12 ||
       // Native entrance flames sometimes light the two boxes in the
       // narrow list. Check the dark inset above the sort text too.
       cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,118,636,190,645)>9)
        return false;
    expanded=true;
    int foot=wide_row();
    if(foot){
        shift_y=foot-204;
        Face f=faces[slot];
        int top=f.t+shift_y;
        face_visible=f.b+shift_y>98;
        pair_trial=pair_deployed;
        ui.prime_badge=top>=96 && cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_GOLD,
                                               f.l+22,top+1,f.l+36,top+12)>=20;
    }
    int left=wide_border(7),right=wide_border(8);
    if(foot && (left || right)){
        int y=left?left:right;
        if(y>=foot-106 && y<foot+32 && (!left || pair_deployed))
            face_selection=left?7:8;
    }else if((left && left>102) || (right && right>102)){
        /* A visible white rail elsewhere is a new native selection.
         * At the clip line the nameplate is stronger evidence: the white
         * frame outlasts the portrait by 33 pixels as it scrolls away. */
        face_selection=0;
    }else if(match_set(&overview,1)>=0){
        bool trial=pair_deployed &&
            cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_PALE,912,98,1091,118)>=6;
        face_selection=trial?7:8;
    }else if(previous==7 || previous==8){
        // A hidden row stays selected across tabs until a different
        // visible border, owner change or explicit selection replaces it.
        face_selection=previous;
    }else if(!pair_deployed && match_set(&tree_title,1)>=0){
        face_selection=8;
    }
    trial_selected=face_selection==7;
    return true;
}
