/* Select the card actually framed in white. Do not infer the page from
   the last RPC: selecting a trial card emits no "seen" notification. */
#include "features.h"
typedef struct {int l,t,r,b;} CardBox;
static const CardBox card_box[9]={{0},{0},{0},{0},
    {25,192,116,283},{25,295,116,386},{25,208,116,299},
    {40,100,152,237},{167,100,279,237}};
static const unsigned char *pt(int x,int y){
    int row=((2*y+1)*ui.h)/1440, col=((2*x+1)*ui.w)/2560;
    return ui.mapped+4*((size_t)row*ui.w+col);
}
static int white_line(int horizontal,int fixed,int from,int to){
    int hits=0, total=0;
    for(int v=from+14;v<to-14;v+=2){
        total++;
        for(int j=-1;j<=1;j++){
            const unsigned char *p=horizontal?pt(v,fixed+j):pt(fixed+j,v);
            if(p[0]>195 && p[1]>195 && p[2]>195){ hits++;break; }
        }
    }
    return hits*100/total;
}
#include "current.h"
static bool selected(int k){
    CardBox b=card_box[k];
    return white_line(1,b.t,b.l,b.r)>=68 && white_line(1,b.b-1,b.l,b.r)>=68 &&
        (white_line(0,b.l,b.t,b.b)>=65 || white_line(0,b.r-1,b.t,b.b)>=65);
}
/* Coarse light coverage of the localized, unmodified title. Scores are
   computed on the game surface before our labels are submitted. */
static int match_glyphs(const Glyph *glyphs,int count,int threshold,int confidence){
    const Glyph *g=glyphs;
    unsigned char current[512];
    int used=0;
    for(int y=g->y;y<g->y+g->height;y+=4)
        for(int x=g->x;x<g->x+g->width;x+=4){
            int light=0;
            for(int j=0;j<4;j++)for(int i=0;i<4;i++){
                const unsigned char *p=pt(x+i,y+j);
                light+=p[0]>=threshold && p[1]>=threshold && p[2]>=threshold;
            }
            current[used++]=(unsigned char)light;
        }
    int best=-1,top=0;
    for(int z=0;z<count;z++){
        int same=0,sum=0;
        for(int k=0;k<used;k++){
            int a=current[k],b=glyphs[z].coverage[k];
            same+=a<b?a:b;sum+=a+b;
        }
        int score=sum?200*same/sum:0;
        if(score>top){top=score;best=glyphs[z].kind;}
    }
    return top>=confidence?best:-1;
}
static int match_set(const Glyph *g,int count){
    int hit=match_glyphs(g,count,g->limit,66);
    return hit>=0 ? hit : match_glyphs(g,count,82,56);
}
#include "track.h"
static int relic_mode(int mode){
    // 4..8 portrait only, 13..17 portrait + name, 22..26 portrait +
    // relic summary, 30..37 skill details. Invalidate on unrelated UI.
    static ULONGLONG confirmed;
    static bool inspecting;
    static int previous;
    static VkSwapchainKHR last_surface;
    static int detail=-1;
    static int candidate=-1;
    static int name_slot;
    static ULONGLONG name_seen;
    ULONGLONG now=GetTickCount64();
    bool rebuilt=last_surface!=ui.surface;
    last_surface=ui.surface;
    if(rebuilt && inspecting && detail>=0 && mode==0 &&
       match_set(&heading,1)>=0 &&
       match_set(node_titles,sizeof(node_titles)/sizeof(node_titles[0]))==detail)
        confirmed=now;
    if(mode>=4 && mode<=8){
        detail=candidate=-1;
        if(face_selection==mode){
            bool have_name=match_set(&overview,1)>=0;
            if(have_name || (name_slot==mode && now-name_seen<60 && match_set(&tree_title,1)<0)) {
                if(have_name){name_slot=mode;name_seen=now;}
                inspecting=false;
                return mode+9;
            }
            if(match_set(&tree_title,1)>=0){
                confirmed=now;
                inspecting=true;
                previous=mode;
                return mode+18;
            }
        }else{
            inspecting=false;
            previous=0;
            name_slot=0;
        }
        return mode;
    }
    if(!inspecting || now-confirmed>1800 || mode!=0) {
        inspecting=false;
        detail=-1;
        return mode;
    }
    if(detail>=0 && detail<=2 && match_set(&success,1)>=0 &&
        cn_coverage(ui.mapped,ui.w,ui.h,ui.rgba,CN_ORANGE,580,307,707,324)>75){
        confirmed=now;
        return 40+detail;
    }
    if(match_set(&heading,1)<0){
        if(detail>=0 && now-confirmed<85 && match_set(node_titles,sizeof(node_titles)/sizeof(node_titles[0]))==detail)
            return 30+detail;
        return mode;
    }
    int kind=match_set(node_titles,sizeof(node_titles)/sizeof(node_titles[0]));
    if(!previous)return mode;
    if(kind<0)return detail>=0 && now-confirmed<100 ? 30+detail : 70;
    if(detail<0 && candidate!=kind &&
       match_glyphs(node_titles,sizeof(node_titles)/sizeof(node_titles[0]),155,72)<0){
        candidate=kind;
        return 70;
    }
    /* During a title crossfade a short two-character label can match a
       different slot for one frame. Retain the last complete detail. */
    if(detail>=0 && kind!=detail && kind!=candidate && now-confirmed<90){
        candidate=kind;
        return 30+detail;
    }
    candidate=-1;
    detail=kind;
    confirmed=now;
    return 30+kind;
}
