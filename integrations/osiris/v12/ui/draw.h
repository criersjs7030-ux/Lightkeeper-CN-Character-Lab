/* Local UI, only on the original h113 projection. All geometry uses 1280x720. */
#define WHT RGB(248,245,241)
#define SOFT RGB(196,189,184)
#define GILT RGB(255,221,63)
#define GAIN RGB(159,215,43)
#define IVORY RGB(255,236,187)
#define BRONZE RGB(94,44,18)
typedef struct {HDC dc;int w,h,rw,rh;} Paper;
static int px(Paper v,int x){return MulDiv(x,v.w,v.rw);}
static int py(Paper v,int y){return MulDiv(y,v.h,v.rh);}
static void rect_ink(Paper v,int l,int t,int r,int b,COLORREF c){
    RECT z={px(v,l),py(v,t),px(v,r),py(v,b)};
    SetBkColor(v.dc,c);
    ExtTextOutW(v.dc,0,0,ETO_OPAQUE,&z,NULL,0,NULL);
}
static const WCHAR* cn_typeface(int weight){
    static int ready;
    if(!ready){
        int regular=AddFontResourceExW(L"fonts\\w7arial.ttf",FR_PRIVATE,0);
        int heavy=AddFontResourceExW(L"fonts\\w9arial.ttf",FR_PRIVATE,0);
        ready=regular&&heavy?1:-1;
        LOGI("M9 font W7=%d W9=%d",regular,heavy);
    }
    if(ready<1)return L"Microsoft YaHei UI";
    return weight>=FW_BOLD?L"RisingCN bold":L"Rising CN Medium Medium";
}
static HFONT face(Paper v,int size,int weight){
    return CreateFontW(-py(v,size),0,0,0,weight,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,DEFAULT_PITCH,cn_typeface(weight));
}
static int typeset(Paper v,int x,int y,int width,int size,BOOL center,const WCHAR *s){
    // Inline type runs. The number substitution has already happened.
    for(int pt=size;pt>=12;pt--){
        HFONT regular=face(v,pt,FW_NORMAL),bold=face(v,pt,FW_BOLD);
        if(!regular||!bold){if(regular)DeleteObject(regular);if(bold)DeleteObject(bold);return 0;}
        HGDIOBJ old=SelectObject(v.dc,regular);
        int len=0;
        for(int pass=0;pass<2;pass++){
            if(pass && len>px(v,width))break;
            int start=px(v,x)+(pass&&center?(px(v,width)-len)/2:0);
            COLORREF c=SOFT;
            len=0;
            for(const WCHAR *p=s;*p;){
                if(*p==L'^'||*p==L'~'||*p==L'@'||*p==L'!'||*p==L'*'){
                    c=(*p==L'^')?GILT:(*p==L'~')?SOFT:(*p==L'!')?GAIN:(*p==L'*')?IVORY:WHT;
                    SelectObject(v.dc,c==SOFT?regular:bold);p++;continue;
                }
                const WCHAR *q=p+1;
                while(*q && *q!=L'^'&&*q!=L'~'&&*q!=L'@'&&*q!=L'!'&&*q!=L'*')q++;
                SIZE span={0};
                GetTextExtentPoint32W(v.dc,p,(int)(q-p),&span);
                if(pass){
                    SetTextColor(v.dc,c);
                    TextOutW(v.dc,start+len,py(v,y)-span.cy/2,p,(int)(q-p));
                }
                p=q;len+=span.cx;
            }
        }
        SelectObject(v.dc,old);DeleteObject(regular);DeleteObject(bold);
        if(len<=px(v,width)){
            if(pt<size-1)LOGI("Sunbook: font fit y=%d from %d to %d",y,size,pt);
            return pt;
        }
    }
    LOGW("Sunbook: overflow y=%d",y);return 0;
}
static void tag_badge(Paper v,int x,int y,int w,const WCHAR *s){
    rect_ink(v,x,y,x+w,y+26,BRONZE);
    typeset(v,x+1,y+13,w-2,16,TRUE,s);
}
static void line_run(Paper v,int y,const WCHAR *text){typeset(v,7,y,435,18,FALSE,text);}
/* Procedural fine grain and a soft brown light falloff. No game artwork in the tiles. */
static void copper(Paper v,unsigned char *bits,int style){
    unsigned seed=0x1467;
    GdiFlush();
    for(int j=0;j<v.h;j++){
        int y=j*364/v.h;
        for(int i=0;i<v.w;i++){
            int x=i*452/v.w;
            seed=seed*1664525u+1013904223u;
            int d=(int)(seed>>30)-1, u=(x<344?x:344-(x-344)*2);
            int r=15+y*28/364+u*12/344, g=9+y*20/364+u*7/344,b=6+y*15/364+u*6/344;
            if(style==1){r=4+y*8/364+u/180;g=3+y*6/364;b=2+y*6/364;}
            if(style==2){r=36+y/32;g=29+y/22;b=27+y/19;}
            if(style==3){r=7+y/260;g=6+y/290;b=6;}
            if(style==4){r=41-y/20+u/13;g=33-y/32+u/29;b=31-y/30+u/28;}
            if(style==5){r=4;g=3;b=3;}
            if(y>150 && style==0 && !(y%4))d--;
            if(style<=1 && (seed>>19)==0)d+=13;
            bits[0]=(unsigned char)(b+d);bits[1]=(unsigned char)(g+d);bits[2]=(unsigned char)(r+d);bits[3]=255;
            bits+=4;
        }
    }
}
static const WCHAR *const statName[11]={L"火凤碰撞伤害",L"日珥球伤害",L"击破追加伤害",L"即时治疗",L"每秒治疗",L"精准治疗",L"近防伤害",L"剑光伤害",L"终段伤害",L"俯冲伤害",L"落地治疗"};
static void skill_lines(Paper v,int k,int level,int simple,int compare){
    WCHAR a[160];const int *m=growth[level];
    if(k==0){
        if(!compare){tag_badge(v,8,71,49,L"@追踪");tag_badge(v,63,71,50,L"@弱点");tag_badge(v,119,71,65,L"@召唤物");}
        line_run(v,130,L"@【焚·凤】~  Q → Q   火凤追击敌人，命中后持续^5~秒。");
        wsprintfW(a,L"每次造成^%d~点召唤物伤害，同一目标间隔^0.2~秒。",m[0]);line_run(v,155,a);
        if(!simple)line_run(v,180,L"判定半径^3~米。击杀延长^1~秒，最长持续^10~秒。");
        line_run(v,simple?199:219,L"@【焚·影】~  Q → V     发射日珥球。");
        wsprintfW(a,L"命中造成^%d~点基础伤害，附加*【显著弱点】~。",m[1]);line_run(v,simple?224:244,a);
        wsprintfW(a,L"击破弱点追加^%d~点伤害，并转移弱点位置。",m[2]);line_run(v,simple?249:269,a);
    }else if(k==1){
        if(!compare){tag_badge(v,8,71,49,L"@治疗");tag_badge(v,63,71,50,L"@减伤");}
        line_run(v,130,L"@【禁·凤】~  V → Q     召唤火凤环绕自身。");
        wsprintfW(a,L"立即回复^%d~点生命，随后每秒回复^%d~点。",m[3],m[4]);line_run(v,155,a);
        wsprintfW(a,L"精准命中额外回复^%d~点，持续时间延长^2~秒。",m[5]);line_run(v,180,a);
        line_run(v,219,L"@【禁·影】~  V → V     受到的伤害降低^25%~。");
        wsprintfW(a,L"火凤锁定^5~米内的敌人，每次造成^%d~点基础伤害，",m[6]);line_run(v,244,a);
        line_run(v,269,simple?L"附加*【减速】~，最多攻击^3~次。":L"使其减速^35%~，持续^3~秒，最多攻击^3~次。");
    }else{
        if(!compare){tag_badge(v,8,71,49,L"@爆发");tag_badge(v,63,71,50,L"@滞空");}
        line_run(v,130,L"唤出@【黎明神剑】~，腾空挥剑，释放剑光。");
        wsprintfW(a,L"前两段各造成^%d~点基础伤害，第三段释放凤凰",m[7]);line_run(v,155,a);
        wsprintfW(a,L"形态的剑光，造成^%d~点基础伤害。",m[8]);line_run(v,180,a);
        line_run(v,219,L"@【伊卡洛斯突进】~  Q    在空中快速移动。");
        wsprintfW(a,L"@【凤凰俯冲】~  V    对落点周围造成^%d~点伤害，",m[9]);line_run(v,244,a);
        wsprintfW(a,L"同时回复自身^%d~点生命。",m[10]);line_run(v,269,a);
    }
    if(compare){
        const int *base=growth[live.level];
        int start=k==0?0:k==1?3:7;
        int n=k==0?3:4;
        for(int i=0;i<n;i++){
            int j=start+i;
            wsprintfW(a,L"%s   ^%d!(+%d↑)",statName[j],m[j],m[j]-base[j]);
            typeset(v,7+(i%2)*222,312+(i/2)*26,217,17,FALSE,a);
        }
    }else{
        rect_ink(v,7,293,443,294,RGB(88,68,53));
        if(simple && live.target){
            if(!k)wsprintfW(a,L"@Lv.%d   ~  火凤 ^%d~　日珥球 ^%d~　击破 ^%d",live.target,growth[live.target][0],growth[live.target][1],growth[live.target][2]);
            if(k==1)wsprintfW(a,L"@Lv.%d   ~  即时 ^%d~　每秒 ^%d~　精准 ^%d~　近防 ^%d",live.target,growth[live.target][3],growth[live.target][4],growth[live.target][5],growth[live.target][6]);
            if(k==2)wsprintfW(a,L"@Lv.%d   ~  剑光 ^%d~　终段 ^%d~　俯冲 ^%d~　治疗 ^%d",live.target,growth[live.target][7],growth[live.target][8],growth[live.target][9],growth[live.target][10]);
            typeset(v,7,316,435,17,FALSE,a);
            typeset(v,7,344,433,16,FALSE,L"点右上角等级，查看各项提升。");
        }else if(simple){
            line_run(v,316,k==0?L"消耗^40~点*【烈日投影】~，弱点持续^6~秒。":k==1?L"火凤持续^7~秒。":L"超能持续^30~秒。");
        }else{
            line_run(v,316,k==0?L"在^10~秒内选定分支，消耗^40~点*【烈日投影】~。":k==1?L"火凤持续^7~秒。禁·凤最多延长至^15~秒。":L"超能持续^30~秒，结束后恢复常规技能。");
            typeset(v,7,343,436,17,FALSE,k==0?L"*【显著弱点】~持续^6~秒，最多可击破^6~次。":k==1?L"施展分支后获得^3~层*【清算】~，最多叠加^10~层。":L"剑光对目标周围^6~米内的敌人造成范围伤害。");
        }
    }
}

static void passive_lines(Paper v,int k){
    WCHAR str[130];
    if(k==3){
        line_run(v,105,L"特技@【焚】~与@【禁】~共用*【烈日投影】~。");
        line_run(v,130,L"能量上限为^200~点，每秒恢复^5~点。");
        line_run(v,175,L"先选择@【焚】~或@【禁】~，再选择@【凤】~或@【影】~。");
        line_run(v,200,L"起手不消耗能量。施展分支时消耗^40~点能量，");
        line_run(v,225,L"随后恢复起手技能。");
        line_run(v,270,L"枪械命中恢复^4~点能量，精准命中额外恢复^4~点。");
    }else if(k==4){
        line_run(v,104,L"施展分支后获得^3~层*【清算】~，最多叠加^10~层。");
        line_run(v,129,L"枪械造成伤害时消耗^1~层，召唤火凤追击目标。");
        const int scores[]={800,1400,2000,2800,3600};
        for(int i=0;i<5;i++){
            int y=166+i*36;
            rect_ink(v,7,y-13,82,y+13,RGB(75,64,59));
            wsprintfW(str,L"@◇ Lv.%d",i+1);typeset(v,10,y,68,16,TRUE,str);
            wsprintfW(str,L"^✦ %d",scores[i]);typeset(v,91,y,79,17,FALSE,str);
            typeset(v,178,y,252,17,FALSE,i==0?L"追击造成^44~点基础伤害。":L"该阶效果尚未开放。");
        }
    }else if(k==5){
        line_run(v,105,L"使用枪械精准命中敌人时，额外恢复^4~点");
        line_run(v,130,L"*【烈日投影】~能量。");
        line_run(v,176,L"该效果与@【烈日投影】~的精准回能共用，");
        line_run(v,201,L"同一次命中不会重复触发。");
    }else if(k==6){
        line_run(v,105,L"选择@【焚】~或@【禁】~时，受到的伤害降低^10%~，");
        line_run(v,130,L"持续^2~秒。");
        line_run(v,176,L"与@【禁·影】~同时生效时，仅保留较高的减伤。");
    }else if(k==7){
        line_run(v,105,L"选择@【焚】~或@【禁】~时，获得^1~层*【宗师之威】~，");
        line_run(v,130,L"持续^10~秒，最多叠加^10~层。再次触发刷新持续时间。");
        line_run(v,176,L"每层*【宗师之威】~使枪械精准伤害提高^2%~。");
    }
}
static void upgraded(Paper v,int k){
    WCHAR str[96];int start=k==0?0:k==1?3:7;
    int n=k==0?3:4;
    wsprintfW(str,L"@%s",skillTitle[k]);
    typeset(v,10,20,330,22,FALSE,str);
    for(int i=0;i<n;i++){
        int j=i+start;
        int y=60+40*i;
        rect_ink(v,4,y-20,610,y-19,RGB(60,55,51));
        typeset(v,11,y,305,20,FALSE,statName[j]);
        if(live.old>0){
            wsprintfW(str,L"@%d",growth[live.old][j]);
            typeset(v,401,y,69,20,TRUE,str);
            typeset(v,476,y,36,20,TRUE,L"»");
        }
        wsprintfW(str,L"^%d !↑",growth[live.level][j]);
        typeset(v,516,y,88,20,TRUE,str);
    }
}
static void relic_draw(HDC dc,int w,int h,int index,unsigned char *bits){
    Paper v={dc,w,h,452,364};WCHAR a[100];
    SetBkMode(dc,TRANSPARENT);
    if(index<SHEET_BASE){
        SlotTile t=tags[index-TAG_BASE];v.rw=t.r-t.l;v.rh=t.b-t.t;
        if(index==TAG_BASE){
            copper(v,bits,3);
            typeset(v,3,22,116,29,FALSE,L"@奥西里斯");
        }else if(index==TAG_BASE+1){
            copper(v,bits,4);
            typeset(v,3,18,172,35,FALSE,L"@亡者之书");
            tag_badge(v,4,45,50,L"@追踪");tag_badge(v,59,45,50,L"@治疗");tag_badge(v,114,45,50,L"@弱点");
        }else{
            copper(v,bits,5);typeset(v,0,21,v.rw,17,FALSE,L"/ 奥西里斯");
        }
        return;
    }
    if(index>=SHEET_END && index!=SHEET_END+3){
        v.rw=615;v.rh=205;
        copper(v,bits,2);
        upgraded(v,index-SHEET_END);return;
    }
    int left=index==SHEET_END+3;
    int k=left?node_index:index-SHEET_BASE;
    copper(v,bits,left||live.compare?1:0);
    wsprintfW(a,L"@%s",skillTitle[k]);typeset(v,7,45,269,23,FALSE,a);
    if(!left&&k<3){
        typeset(v,7,19,156,18,FALSE,k==0?L"[特技1] | 投影 40":k==1?L"[特技2] | 投影 40":L"[超能] | 75.0秒");
    }
    if(k<3)skill_lines(v,k,left?live.target:live.level,live.compact,left);else passive_lines(v,k);
}
static void part(VkBufferImageCopy orig,int l,int t,int r,int b,VkBufferImageCopy *dest){
    int x=MulDiv(l,orig.imageExtent.width,452),y=MulDiv(t,orig.imageExtent.height,364);
    *dest=orig;
    dest->bufferOffset+=4ULL*(orig.imageExtent.width*y+x);
    dest->bufferRowLength=orig.imageExtent.width;
    dest->imageOffset.x+=x;dest->imageOffset.y+=y;
    dest->imageExtent.width=MulDiv(r,orig.imageExtent.width,452)-x;
    dest->imageExtent.height=MulDiv(b,orig.imageExtent.height,364)-y;
}
static unsigned relic_spans(int mode,VkBufferImageCopy *out){
    unsigned n=0;
    if(mode>=50){
        VkBufferImageCopy q=ui.text[SHEET_END+3];
        part(q,4,30,285,63,&out[n++]);
        part(q,2,99,451,364,&out[n++]);
        mode-=20;
    }
    if(mode>=40){out[0]=ui.text[SHEET_END+mode-40];return 1;}
    if(mode>=30){
        out[n++]=ui.text[TAG_BASE+2];
        VkBufferImageCopy q=ui.text[SHEET_BASE+mode-30];
        if(mode<33)part(q,3,4,mode==31?162:165,30,&out[n++]);
        part(q,4,30,270,63,&out[n++]);
        part(q,3,68,451,364,&out[n++]);
        return n;
    }
    int slot=mode%9;
    VkBufferImageCopy tile=ui.text[slot];
    tile.imageOffset.y=MulDiv(faces[slot].t+shift_y,ui.h,720);
    if(face_visible)n=portrait_spans(slot,tile,out,ui.prime_badge,ui.h);
    if(mode>=18)out[n++]=ui.text[TAG_BASE+1];
    else if(mode>=9)out[n++]=ui.text[TAG_BASE];
    return n;
}
#undef GILT
#undef GAIN
#undef WHT
#undef SOFT
#undef IVORY
#undef BRONZE
