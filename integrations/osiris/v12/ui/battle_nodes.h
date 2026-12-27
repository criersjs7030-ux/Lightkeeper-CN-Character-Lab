/* Keep only the coverage of the four white in-game glyphs. The sample is
   ephemeral, taken on the local renderer before menu changes. Do not carry
   transient cooldowns, background colours or sub-skills into the menu. */
typedef struct { int w,h; unsigned char ink[224*192]; } BattleMark;
static BattleMark marks[4];
static bool marks_ready;
static int hud_ink(const unsigned char *p,int slot){
    int v=p[0]<p[1]?p[0]:p[1];
    v=v<p[2]?v:p[2];
    int lo=slot==3?195:slot==2?126:58;
    if(v<=lo)return 0;
    return v>=247?255:255*(v-lo)/(247-lo);
}
static void battle_sample(void){
    if(marks_ready)return;
    static int good;
    int count[4]={0};
    const int boxes[4][4]={{111,620,143,651},{154,619,186,650},{30,591,94,643},{104,603,117,616}};
    int amber=0;
    for(int y=620;y<650;y+=2)for(int x=111;x<186;x+=2){
        const unsigned char *p=pt(x,y);
        amber+=p[ui.rgba?0:2]>165 && p[1]>63 && p[1]<143 && p[ui.rgba?2:0]<83;
    }
    if(amber<269){good=0;return;}
    for(int i=0;i<4;i++){
        const int *b=boxes[i];
        VkBufferImageCopy area=panel_box(b[0],b[1],b[2],b[3]);
        BattleMark *m=&marks[i];
        m->w=area.imageExtent.width;m->h=area.imageExtent.height;
        if(m->w*m->h>(int)sizeof(m->ink))return;
        for(int y=0;y<m->h;y++)for(int x=0;x<m->w;x++){
            const unsigned char *p=swap_pixel(x+area.imageOffset.x,y+area.imageOffset.y);
            int ink=hud_ink(p,i);
            if(i==3 && x>=m->w*96/100)ink=0;
            m->ink[y*m->w+x]=(unsigned char)ink;
            count[i]+=ink>177;
        }
        count[i]=1000*count[i]/(m->w*m->h);
    }
    if(count[0]<174||count[0]>395||count[1]<106||count[1]>390||
       count[2]<168||count[2]>530||count[3]<60||count[3]>535){good=0;return;}
    if(++good>=5){
        marks_ready=true;
        LOGI("Sunbook: HUD glyph coverage Q=%d V=%d super=%d passive=%d",count[0],count[1],count[2],count[3]);
    }
}
static float mark_at(BattleMark *m,float u,float v){
    float sx=u*m->w-.5f,sy=v*m->h-.5f;
    if(sx<0 || sy<0 || sx>=m->w-1 || sy>=m->h-1)return 0.f;
    int x=(int)sx,y=(int)sy;
    const unsigned char *p=m->ink+y*m->w+x;
    float f=p[0]+(sx-x)*(p[1]-p[0]),t=p[m->w]+(sx-x)*(p[m->w+1]-p[m->w]);
    float c=(f+(t-f)*(sy-y))/255.f;
    c=(c-.5f)*1.24f+.5f;
    return c<0?0:c>1?1:c;
}
static VkBufferImageCopy node_box(int l,int t,int r,int b){
    VkBufferImageCopy c=panel_box(l,t,r,b);
    c.bufferOffset=4ULL*((size_t)c.imageOffset.y*ui.w+c.imageOffset.x);
    c.bufferRowLength=ui.w;
    return c;
}
/* Compose in the host-visible scratch image. Submit nonoverlapping rows,
   so an arrow repair and an icon never fight for the same destination. */
static void merge_piece(VkBufferImageCopy p){
    int w=p.imageExtent.width, pitch=p.bufferRowLength?(int)p.bufferRowLength:w;
    for(int y=0;y<(int)p.imageExtent.height;y++)
        memcpy(ui.mapped+4*((size_t)(p.imageOffset.y+y)*ui.w+p.imageOffset.x),
               ui.mapped+p.bufferOffset+4*y*pitch,4*w);
}
static void single_node(int node){
    if(node!=0 && node!=2)return;
    bool q=node==0;
    int mirror=MulDiv(q?830:832,ui.w,1920)-1;
    VkBufferImageCopy a=q?panel_box(318,133,448,253):panel_box(286,271,428,447);
    int left_limit=MulDiv(162,ui.w,1280);
    int rank_line=MulDiv(423,ui.h,720);
    for(int y=a.imageOffset.y;y<a.imageOffset.y+(int)a.imageExtent.height;y++){
        float dy=(y+.5f)*720.f/ui.h-(q?193.3f:359.5f);
        if(dy<0)dy=-dy;
        for(int x=a.imageOffset.x;x<a.imageOffset.x+(int)a.imageExtent.width;x++){
            float dx=(x+.5f)*1280.f/ui.w-(q?276.67f:277.33f);
            if(q ? dx<47 : dx+dy<73)continue;
            /* Preserve the original rank and keep the left passive's
               diamond out of the right-hand background. */
            if(!q && y>=rank_line && dx<30)continue;
            int source=mirror-x;
            if(!q && source<left_limit && dy<42)
                source=left_limit+(left_limit-source)/2;
            unsigned char *p=ui.mapped+4*((size_t)y*ui.w+x);
            const unsigned char *s=swap_pixel(source,y);
            float fade=q?(170-dx)/10.f:(150-dx)/12.f;
            if(!q && dx>110 && dy>29 && (dx+dy)>147){
                float margin=(175-dx-dy)/28.f;
                if(margin<fade)fade=margin;
            }
            float edge=(q?60.f:87.f)-dy;
            if(edge<fade*7.f)fade=edge/7.f;
            if(fade>=1.f)memcpy(p,s,4);
            else if(fade>0)for(int c=0;c<3;c++)p[c]=(unsigned char)(p[c]+fade*(s[c]-p[c])+.5f);
        }
    }
}
static void battle_icon(int i,int cx,int cy,bool tree,int node){
    float scale=tree?.814f:1.f;
    float width=(i==2?86:i==3?55:63)*scale;
    float height=i==2?width*.8125f:width;
    int radius=(int)(48*scale)+1;
    VkBufferImageCopy a=panel_box(cx-radius,cy-radius,cx+radius,cy+radius);
    for(int y=a.imageOffset.y;y<a.imageOffset.y+(int)a.imageExtent.height;y++){
        float dy=((y+.5f)*720.f/ui.h-cy)/scale;
        for(int x=a.imageOffset.x;x<a.imageOffset.x+(int)a.imageExtent.width;x++){
            float dx=((x+.5f)*1280.f/ui.w-cx)/scale;
            float ax=dx>0?dx:-dx,ay=dy>0?dy:-dy,r2=dx*dx+dy*dy;
            if(i==2 ? (ax+ay>65 || ay>42) : i==3 ? (ax+ay>42 || r2>913) : r2>1235)continue;
            /* Leave the actual V change control untouched. */
            if(i==1 && dx>28 && dy>10 && (tree || node!=1))continue;
            float k=mark_at(&marks[i],.5f+dx*scale/width,.5f+dy*scale/height);
            int br=i==3?84:i==2?205:198;
            int bg=i==3?85:i==2?111:94;
            int bb=i==3?86:i==2?54:30;
            int glow=i==3?0:(int)(r2*(i==2?.006f:.005f));
            br+=glow;bg+=glow/2;
            unsigned char *p=ui.mapped+4*((size_t)y*ui.w+x);
            if(i==2){
                /* Retain the animated solar edge. Replace the sword's neutral
                   highlights, feathering into the original warm background. */
                float edge=(ax+ay-30.f)/25.f;
                if(edge<0)edge=0;
                if(edge>1)edge=1;
                int rr=p[ui.rgba?0:2],gg=p[1],bl=p[ui.rgba?2:0];
                int hot=(int)(edge*(dy>14?45:28));
                br=205+hot;bg=111+hot*3/5;bb=54+hot/3;
                float tint=(100.f-bl)/27.f;
                if(tint>1)tint=1;
                if(tint>0){
                    br+=(int)((rr-br)*tint);
                    bg+=(int)((gg-bg)*tint);
                    bb+=(int)((bl-bb)*tint);
                }
            }
            p[ui.rgba?0:2]=(unsigned char)(br+k*(255-br)+.5f);
            p[1]=(unsigned char)(bg+k*(255-bg)+.5f);
            p[ui.rgba?2:0]=(unsigned char)(bb+k*(255-bb)+.5f);
        }
    }
}
static unsigned battle_nodes(VkBufferImageCopy *out,int mode){
    bool tree=mode<30;
    int node=tree?-1:mode%10;
    VkBufferImageCopy repair[2];
    if(tree)hide_tree_swaps(repair);else hide_swaps(repair,mode);
    merge_piece(repair[0]);merge_piece(repair[1]);
    if(!tree)single_node(node);
    if(marks_ready){
        int x=tree?954:277;
        battle_icon(0,x,tree?223:193,tree,node);
        battle_icon(1,x,tree?497:527,tree,node);
        battle_icon(2,x,360,tree,node);
        battle_icon(3,tree?811:102,360,tree,node);
    }
    if(tree){
        out[0]=node_box(903,177,1012,267);
        out[1]=node_box(903,307,1016,417);
        out[2]=node_box(903,449,1010,541);
        out[3]=node_box(778,327,844,393);
    }else{
        out[0]=node_box(228,131,live.compare?337:450,256);
        out[1]=node_box(205,268,live.compare?337:429,447);
        out[2]=node_box(232,482,live.compare?337:332,571);
        out[3]=node_box(65,322,140,398);
    }
    return 4;
}
