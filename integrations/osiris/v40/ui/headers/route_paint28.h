#ifndef LK_ROUTE_PAINT28_H
#define LK_ROUTE_PAINT28_H
/* C17, Gdi32.lib. Pass the visible inner F rectangle, not a whole window.
   The first valid call builds two masks and digits 1..8 using a scratch DIB.
   All subsequent draws use only that immutable atlas and the supplied pixels.
   Inactive pages and expired selections are a no-op. No frame is retained. */
#include <windows.h>
#include <stdbool.h>
#include <stddef.h>
#include <math.h>
#include "sun_symbol.h"

enum { RH28_SIDE = 768 };
typedef struct { unsigned char ink[10][RH28_SIDE*RH28_SIDE]; } RH28Atlas;
typedef struct { float red, green, blue; } RH28Color;
static RH28Atlas rh28_atlas;
static INIT_ONCE rh28_once = INIT_ONCE_STATIC_INIT;

/* Fine cut-paper silhouettes. The two emblems are drawn as paths at
   startup. Holes go through all the way to the orange field. */
static void rh29_draw_art(HDC dc,int i,int side) {
    if (side < 96) { if(i<2) sun_symbol(dc,side,2+i); return; }
    HGDIOBJ pen=SelectObject(dc,GetStockObject(NULL_PEN));
    HGDIOBJ brush=SelectObject(dc,GetStockObject(WHITE_BRUSH));
    const float s=(float)side/64.f;
    int m=1;
#define X(x) ((int)((32.f+m*(float)(x))*s+.5f))
#define Y(y) ((int)((32.f+(float)(y))*s+.5f))
#define START(b,x,y) SelectObject(dc,GetStockObject(b));BeginPath(dc);MoveToEx(dc,X(x),Y(y),NULL)
#define W(x,y) START(WHITE_BRUSH,x,y)
#define K(x,y) START(BLACK_BRUSH,x,y)
#define L(x,y) LineTo(dc,X(x),Y(y))
#define C(a,b,c,d,e,f) do { POINT bez[3]={{X(a),Y(b)},{X(c),Y(d)},{X(e),Y(f)}};PolyBezierTo(dc,bez,3); } while (0)
#define END CloseFigure(dc);EndPath(dc);FillPath(dc)
#define CIRCLE(cx,cy,r,b) do { SelectObject(dc,GetStockObject(b));   Ellipse(dc,X((cx)-m*(r)),Y((cy)-(r)),X((cx)+m*(r)),Y((cy)+(r))); } while (0)
#define STAR(x,y,a,b) do { W(x,(y)-(b)); L((x)+(a)*.23,(y)-(b)*.23);L((x)+(a),y);     L((x)+(a)*.23,(y)+(b)*.23); L(x,(y)+(b)); L((x)-(a)*.23,(y)+(b)*.23);     L((x)-(a),y); L((x)-(a)*.23,(y)-(b)*.23); END; } while (0)
    /* A broken solar orbit passes behind the feathers and eyelids. */
    for(m=1;m>=-1;m-=2) {
        W(2.9,-22.1); C(10.3,-22.0,18.7,-16.7,21.25,-8.0);
        C(17.6,-14.5,11.9,-19.9,2.9,-22.1); END;
        W(7,-22.95); C(13.5,-21.1,17.0,-17.9,19.4,-14.0);
        C(16.2,-17.8,12.3,-20.8,7,-22.95); END;
        W(22.5,1.4); C(22.5,11.6,14.6,20.65,4.2,22.2);
        C(14.55,18.65,20.65,11.1,22.5,1.4); END;
        W(22.85,5.35); C(22.0,11.7,17.55,17.55,12.85,19.75);
        C(17.6,16.05,20.65,12.05,22.85,5.35); END;
    }
    m=1;
    if (i==0) {
        /* Long vanishing edges and two slits per wing leave broad, clear
           highlights at combat scale with no drawn outlines or bevel. */
        for(m=1;m>=-1;m-=2) {
            W(3.2,2.65); C(8.25,-7.35,21.1,-8.2,30.55,-17.7);
            C(27.2,-7.75,20.95,-6.85,12.3,-3.65);
            C(16.75,-3.75,23.15,-5.5,27.4,-8.0);
            C(24.9,-1.9,17.75,-.25,10.6,.2);
            C(15.25,1.25,20.25,.68,24.25,-.7);
            C(18.6,5.85,10.15,1.85,4.45,6.4); L(3.2,2.65); END;
            K(5.2,1.8); C(9.8,-4.95,18.3,-6.2,24.8,-12.05);
            C(19.9,-6.25,11.4,-4.3,5.2,1.8); END;
            W(4.75,7.1); C(10,3.0,14.7,5.45,19.0,4.6);
            C(15.45,8.5,9.7,6.15,6.3,10.45); L(7.4,7.9); END;
            W(4.65,9.25); C(10.15,10.45,14.9,17.35,23.3,18.4);
            C(15.5,18.75,11.6,14.6,6.9,13.4); L(8.55,17.0); END;
            W(4.2,-7.4); C(7.75,-13.35,11.45,-11.95,14.7,-15.3);
            C(13.05,-11.4,8.75,-11.55,4.2,-7.4); END;
            W(4.35,-11.5); L(6.4,-18.7); L(7.7,-15.75); END;
            STAR(12.2,-18.5,1.55,2.35);
            STAR(17.15,10.2,1.85,2.85);
        }
        m=1;
        W(0,-30.35); L(3.0,-16.1); L(1.55,-1.4); L(4.65,4.45);
        L(1.45,9.35); L(.95,17.5); L(2.25,20.15); L(0,26.2); L(-2.25,20.15);
        L(-.95,17.5); L(-1.45,9.35); L(-4.65,4.45); L(-1.55,-1.4); L(-3,-16.1); END;
        K(0,-24.85); L(1.17,-15.6); L(0,-3.2); L(-1.17,-15.6); END;
        K(0,-.75); L(3.05,4.45); L(0,9.3); L(-3.05,4.45); END;
        STAR(0,4.35,2.05,3.05);
        W(-.5,17.4); L(.5,17.4); L(0,21.3); END;
        STAR(0,28.2,1.25,2.3);
    } else {
        /* The arc of the eyebrow and the two ends of the lash narrow to
           a continuous knife edge. A separate cut curls below the eye. */
        W(-26.8,-7.1); C(-15.1,-8.45,-12.9,-15.5,-1.35,-15.1);
        C(9.0,-15.0,12.9,-7.8,27.75,-12.6);
        C(17.4,-5.55,11.05,-10.1,4.45,-11.95);
        C(-9.65,-15.95,-14.8,-6.9,-26.8,-7.1); END;
        W(-30.25,-6.4); C(-18.75,-2.1,-12.1,-10.55,.05,-10.2);
        C(12.8,-9.65,17.5,-.4,31.45,-9.0);
        C(26.1,.3,18.8,-.82,14.8,2.1);
        C(3.35,9.65,-5.2,8.35,-14.3,3.5);
        C(-21.7,-.35,-25.95,-.9,-30.25,-6.4); END;
        K(-19.7,-1.4); C(-6.15,-9.45,5.05,-10.3,19.6,-1.65);
        C(7.9,6.45,-6.6,8.5,-19.7,-1.4); END;
        CIRCLE(0,-1.7,6.95,WHITE_BRUSH);
        CIRCLE(0,-1.7,5.05,BLACK_BRUSH);
        STAR(0,-1.7,3.55,5.35);
        W(-13.45,2.6); L(-9.65,4.15); C(-10.65,10.75,-12.6,16.4,-17.7,19.3);
        C(-13.55,13.05,-14.45,8.85,-13.45,2.6); END;
        W(-9.3,5.05); C(-2.45,7.9,-3.65,18.0,6.85,17.3);
        C(14.65,16.75,14.85,7.5,8.0,9.0);
        C(4.35,9.95,5.65,14.2,8.35,12.1);
        C(6.6,14.95,2.65,12.4,4.55,9.32);
        C(8.5,4.6,17.75,8.95,13.2,15.65);
        C(10.15,20.15,1.4,20.1,-3.6,15.0);
        C(-6.6,11.95,-6.6,7.4,-9.3,5.05); END;
        CIRCLE(0,-20.3,4.05,WHITE_BRUSH);
        CIRCLE(0,-20.3,2.94,BLACK_BRUSH);
        STAR(0,-20.4,1.95,3.55);
        STAR(0,23.95,2.0,5.05);
        for(m=1;m>=-1;m-=2) {
            W(4.55,-16.9); L(6.65,-22.7); L(7.5,-19.7); END;
            W(7.75,-16.1); L(13.25,-18.5); L(10.8,-15.75); END;
            W(15.4,4.55); C(21.85,2.8,24.45,.8,27.65,-.3);
            C(24.55,3.35,21.05,4.45,15.4,4.55); END;
            W(16.25,6.3); L(24.75,4.4); L(20.2,7.0); END;
            STAR(17.75,10,1.35,2.05);
        }
    }
#undef X
#undef Y
#undef START
#undef W
#undef K
#undef L
#undef C
#undef END
#undef CIRCLE
#undef STAR
    SelectObject(dc,brush);
    SelectObject(dc,pen);
}
static BOOL CALLBACK rh28_prepare(PINIT_ONCE once, PVOID param, PVOID *context) {
    (void)once;
    (void)param;
    (void)context;
    HDC dc = CreateCompatibleDC(NULL);
    if (!dc) return FALSE;
    BITMAPINFO bi = {0};
    bi.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth=RH28_SIDE;
    bi.bmiHeader.biHeight=-RH28_SIDE;
    bi.bmiHeader.biPlanes=1;
    bi.bmiHeader.biBitCount=32;
    void *bits=NULL;
    HBITMAP bmp=CreateDIBSection(dc,&bi,DIB_RGB_COLORS,&bits,NULL,0);
    HFONT font=CreateFontW(-RH28_SIDE*29/32,0,0,0,FW_BOLD,FALSE,FALSE,FALSE,DEFAULT_CHARSET,
                          OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,ANTIALIASED_QUALITY,
                          DEFAULT_PITCH,L"Segoe UI");
    HGDIOBJ old_bmp=bmp ? SelectObject(dc,bmp) : NULL;
    HGDIOBJ old_font=font ? SelectObject(dc,font) : NULL;
    BOOL ok=(bits && old_bmp && old_font);
    SetTextColor(dc,RGB(255,255,255));
    SetBkMode(dc,TRANSPARENT);
    for (int i=0;i<10 && ok;i++) {
        if (!PatBlt(dc,0,0,RH28_SIDE,RH28_SIDE,BLACKNESS)) { ok=FALSE; break; }
        if (i<2) rh29_draw_art(dc,i,RH28_SIDE);
        else {
            WCHAR ch=(WCHAR)(L'0'+i-1);
            SIZE size={0};
            ok=GetTextExtentPoint32W(dc,&ch,1,&size) &&
               TextOutW(dc,(RH28_SIDE-size.cx)/2,(RH28_SIDE-size.cy)/2,&ch,1);
        }
        if (!GdiFlush()) { ok=FALSE; break; }
        /* 32-bit BI_RGB reserves the high byte. Use the monochrome coverage. */
        for (int k=0;k<RH28_SIDE*RH28_SIDE;k++)
            rh28_atlas.ink[i][k]=((const unsigned char*)bits)[4*k];
    }
    if (old_font) SelectObject(dc,old_font);
    if (old_bmp) SelectObject(dc,old_bmp);
    if (font) DeleteObject(font);
    if (bmp) DeleteObject(bmp);
    DeleteDC(dc);
    return ok;
}

static inline float rh28_ink(int image,float x,float y,float side,float pixel) {
    float u=(x/side+.5f)*RH28_SIDE, v=(y/side+.5f)*RH28_SIDE;
    if (u<0.f || v<0.f || u>=RH28_SIDE || v>=RH28_SIDE) return 0.f;
    float step=pixel*RH28_SIDE/(side*4.f);
    unsigned sum=0;
    for (int j=0;j<4;++j) {
        int iy=(int)(v+(j-1.5f)*step);
        if ((unsigned)iy>=RH28_SIDE) continue;
        for (int i=0;i<4;++i) {
            int ix=(int)(u+(i-1.5f)*step);
            if ((unsigned)ix<RH28_SIDE) sum+=rh28_atlas.ink[image][iy*RH28_SIDE+ix];
        }
    }
    return sum/(16.f*255.f);
}
static inline float rh28_sat(float x) { return x<0.f ? 0.f : x>1.f ? 1.f : x; }
static inline void rh28_mix(RH28Color *c,float f,float r,float g,float b) {
    c->red+=(r-c->red)*f;
    c->green+=(g-c->green)*f;
    c->blue+=(b-c->blue)*f;
}
static inline unsigned char rh28_over(unsigned char old,float next,float f) {
    return (unsigned char)((float)old+(next-(float)old)*f+.5f);
}

/* V29, an inscribed diamond inside panel_box(19,574,104,659). Origin and
   size use the 1280 x 720 HUD reference. The top-right energy badge starts
   beyond the exclusive right edge. No part of that bar is sampled or painted.
   1842 = blade, 1845 = eye. ms counts the selection, not the active Super. */
static inline float rh29_edge(float d,float radius,float pixel) {
    return rh28_sat(.5f+(radius-d)*.70710678f/pixel);
}
/* Arc length along the four straight edges, clockwise from the top point. */
static inline float rh29_turn(float x,float y,float ax,float ay,float d) {
    if (x>=0.f) return y<0.f ? .25f*ax/d : .25f+.25f*ay/d;
    return y>=0.f ? .5f+.25f*ax/d : .75f+.25f*ay/d;
}
/* The original white phoenix extends diagonally past the native square.
   Continue the local backdrop inward over ONLY those wing/circle remnants.
   Sample beyond the paint and timer bounds, so the result never depends on
   traversal order. On a uniform background the four corners stay uniform. */
static inline void rh29_clear_wings(unsigned char *dst,int pitch,int w,int h,
                                  unsigned char *p,float x,float y,float d) {
    float ax=fabsf(x), ay=fabsf(y);
    float opacity=rh28_sat((58.6f-d)/2.5f)*rh28_sat((35.7f-ax)/2.5f)*
                  rh28_sat((28.4f-ay)/2.5f);
    if (opacity<=0.f) return;
    float a=.5f*(ax-ay+62.f);
    if (a>40.f) a=40.f;
    if (a<22.f) a=22.f;
    float b=62.f-a;
    int sx=(int)((42.5f+(x<0.f ? -a : a))*w/85.f);
    int sy=(int)((42.5f+(y<0.f ? -b : b))*h/85.f);
    const unsigned char *sample=dst+(size_t)sy*(size_t)pitch+4*sx;
    for (int ch=0;ch<3;++ch) p[ch]=rh28_over(p[ch],sample[ch],opacity);
}
static bool route_paint28(unsigned char *dst,int pitch_in_bytes,int w,int h,
                          bool rgba,int route,int ms,bool active,bool muted) {
    if (!dst || (route!=1842 && route!=1845) || (!active && ms<=0)) return false;
    if (w<16 || h<16 || w>1024 || h>1024 || pitch_in_bytes<w*4 ||
        (size_t)pitch_in_bytes>((size_t)-1)/(size_t)h) return false;
    if (!InitOnceExecuteOnce(&rh28_once,rh28_prepare,NULL,NULL)) return false;
    const float dx=85.f/w,dy=85.f/h,pixel=(dx+dy)*.5f;
    const int red=rgba?0:2, blue=2-red;
    ms=active || ms>8000 ? 8000 : ms;
    const int seconds=(ms+999)/1000;
    const float fraction=ms/8000.f;
    const int symbol=route==1842 ? 0 : 1;
    const float size=active ? 65.f : 64.f;
    const bool dim=muted && !active;
    for (int j=0;j<h;++j) {
        unsigned char *out=dst+(size_t)j*(size_t)pitch_in_bytes;
        float y=(j+.5f)*dy-42.5f,ay=fabsf(y);
        for (int i=0;i<w;++i) {
            float x=(i+.5f)*dx-42.5f,ax=fabsf(x),d=ax+ay;
            unsigned char *p=out+4*i;
            float coverage=rh29_edge(d,40.6f,pixel);
            float u=x-24.25f,v=y-24.25f,q=fabsf(u)+fabsf(v);
            float seal=active ? 0.f : rh29_edge(q,11.35f,pixel);
            if (coverage<1.f && d<58.6f && w>=32 && h>=32)
                rh29_clear_wings(dst,pitch_in_bytes,w,h,p,x,y,d);

            /* Flat orange paper, with the same quiet diagonal folds as the
               small skill slots. The compass is one fine moving line. */
            float ink=(ax<32.6f && ay<32.6f) ? rh28_ink(symbol,x,y,size,pixel) : 0.f;
            if (coverage<=0.f && seal<=0.f && !ink) continue;
            float top=rh28_sat(.52f-y*.013f);
            float halo=rh28_sat((d-24.f)/16.f);
            RH28Color c={195.f+15.f*top,84.f+20.f*top,31.f+10.f*top};
            float shift=fabsf(fabsf(x+y)-14.f), other=fabsf(fabsf(x-y)-14.f);
            float fold=rh29_edge(shift,.46f,pixel)+rh29_edge(other,.46f,pixel);
            rh28_mix(&c,.074f*fold,255.f,226.f,177.f);
            rh28_mix(&c,halo*halo*.42f,255.f,160.f,66.f);
            if (active) rh28_mix(&c,.10f,255.f,149.f,39.f);
            rh28_mix(&c,rh29_edge(fabsf(d-34.7f),.8f,pixel),145.f,64.f,26.f);
            rh28_mix(&c,rh28_sat((d-35.35f)*1.3f),255.f,182.f+22.f*top,94.f+31.f*top);
            if (d>35.5f) {
                float turn=rh29_turn(x,y,ax,ay,d);
                float progress=ms==8000 ? 1.f : rh28_sat(.5f+(fraction-turn)*215.f/pixel);
                float edge=rh29_edge(fabsf(d-38.15f),1.0f,pixel);
                rh28_mix(&c,(1.f-progress)*.47f,144.f,70.f,32.f);
                rh28_mix(&c,progress*edge*.83f,255.f,248.f,206.f);
                rh28_mix(&c,rh28_sat((d-39.7f)*1.6f)*.68f,166.f,79.f,34.f);
            }
            if (ink>0.f) {
                /* A single paper layer. The tips are allowed past the edge.
                   No dark offsets, outline, inner gold gradient or bevel. */
                float over=ink+coverage*(1.f-ink);
                rh28_mix(&c,ink/over,255.f,255.f,255.f);
                coverage=over;
            }
            if (dim) {
                float lum=.25f*c.red+.60f*c.green+.15f*c.blue;
                rh28_mix(&c,.95f,12.f+.55f*lum,14.f+.55f*lum,19.f+.55f*lum);
            }
            /* A smaller diamond follows the right edge. The number remains
               legible at low power without brightening the selection icon. */
            if (seal>0.f) {
                RH28Color badge={255.f,232.f,189.f};
                rh28_mix(&badge,rh29_edge(q,10.3f,pixel),130.f,57.f,20.f);
                if (dim) {
                    float g=.25f*badge.red+.6f*badge.green+.15f*badge.blue;
                    rh28_mix(&badge,1.f,.91f*g,.92f*g,.96f*g);
                }
                rh28_mix(&badge,rh28_ink(1+seconds,u,v,16.4f,pixel),255.f,249.f,230.f);
                float over=seal+coverage*(1.f-seal);
                rh28_mix(&c,seal/over,badge.red,badge.green,badge.blue);
                coverage=over;
            }
            p[red]=rh28_over(p[red],c.red,coverage);
            p[1]=rh28_over(p[1],c.green,coverage);
            p[blue]=rh28_over(p[blue],c.blue,coverage);
        }
    }
    return true;
}
#endif
