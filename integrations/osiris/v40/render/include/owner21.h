#pragma once
#include <stdint.h>
#include "body16.h"
#include "transition17.h"

/* The test server writes a 12-byte BS16 record atomically when a card is
   previewed or deployed. Its revision is the timestamp of that particular
   publication, read from the same file handle as the record. Never
   substitute an old preview merely because the next one has the same ID. */
typedef struct {
    uint64_t pendingTime, pendingRev, expiredRev;
    Body16Snapshot pending, expired;
    int waiting, inWorld;
    /* A double HUD sample flanked by the same confirmed roster tab
       may be a delayed UI dissolve. Never reuse a selection across a blank,
       three HUD samples, a new revision or an actual deployment change. */
    Body16Snapshot page23;
    uint64_t pageRev23, pageTime23, hudEnd23;
    int pageKind23, ready23, pulses23;
} B21Selection;

static int b21_same(Body16Snapshot a, Body16Snapshot b) {
    return a.active==b.active && a.selected==b.selected && a.magic==b.magic;
}

static Body16Snapshot b21_effective(const B21Selection *s, Body16Snapshot x, uint64_t rev) {
    if(rev && s->expiredRev==rev && b21_same(x,s->expired))x.selected=x.active;
    return x;
}

static Body16Snapshot b21_present(B21Selection *s,Body16Snapshot x,uint64_t rev,
                                  uint64_t now,int mode,int menuProof) {
    if(!body16_valid(x)){
        *s=(B21Selection){0};
        return x;
    }
    if(s->expiredRev && rev && (rev!=s->expiredRev || !b21_same(x,s->expired)))
        s->expiredRev=0;
    int proof23 = menuProof && ((mode>=4 && mode<=8) || mode==13 || mode==22);
    int same23 = rev && rev==s->pageRev23 && b21_same(s->page23,x) &&
                 now>=s->pageTime23 && now-s->pageTime23<=120;
    if(mode==90 && !menuProof && same23 && s->ready23 &&
       s->pulses23<2 && !s->expiredRev && !s->inWorld){
        ++s->pulses23;
        s->hudEnd23=now;
    }else if(proof23 && rev){
        int sameTab23 = same23 && s->pageKind23==mode;
        if(sameTab23 && s->ready23 && s->pulses23==2 &&
           s->expiredRev==rev && b21_same(s->expired,x) && s->inWorld &&
           now>=s->hudEnd23 && now-s->hudEnd23<=48)
            s->expiredRev=0;
        s->ready23=sameTab23 && !s->pulses23 && !s->expiredRev;
        s->pageKind23=mode;
        s->page23=x;
        s->pageRev23=rev;
        s->pageTime23=now;
        s->pulses23=0;
    }else{
        s->pageRev23=0;
        s->ready23=s->pulses23=0;
    }
    if(menuProof || (mode>=4 && mode<=26)){
        s->waiting=0;
        s->inWorld=0;
    }else if(mode==90 && !s->inWorld){
        if(!s->waiting || now<s->pendingTime){
            s->waiting=1;
            s->pendingTime=now;
            s->pending=x;
            s->pendingRev=rev;
        }else if(now-s->pendingTime>=24){
            /* Do not clear a card selected just as the HUD is fading out.
               A single 15 ms HUD pulse was observed on menu transitions. */
            s->inWorld=1;
            s->waiting=0;
            if(rev && rev==s->pendingRev && x.active!=x.selected && b21_same(x,s->pending)){
                s->expired=x;
                s->expiredRev=rev;
            }
        }
    }else if(mode!=90){
        s->waiting=0;
    }
    return b21_effective(s,x,rev);
}

/* Draw cues are local to this frame and this pair of owners. They do not
   change either avatar. A field and a preview may be present together. */
enum { B21_FIELD=1, B21_MENU=2, B21_ARM=4, B21_LOWER=8, B21_COAT=16 };
typedef struct {
    long seq;
    int slots, observed, side;
} B21Frame;

static int b21_owner(const B21Frame *s,long seq,int slots,int prior) {
    if(!slots || seq<=0 || s->seq!=seq || s->slots!=slots || !s->side) return prior;
    if(s->side==B21_MENU)return (slots&TR17_MENU) ? (113<<8)|13 : 0;
    return (slots&TR17_FIELD) ? (113<<8)|90 : 0;
}

/* A verified hand is sufficient. A coat or a pair of legs alone cannot
   own a preview. Together they also identify a local studio body when the
   first hand batch comes late or is absent. FP legs are excluded. */
static int b21_choose(B21Frame *s,long seq,int prior,unsigned n,int slots,int fp,
                      int studioProof,int skin,int centered,int relic) {
    if(s->seq!=seq || s->slots!=slots)
        *s=(B21Frame){.seq=seq,.slots=slots};
    if(seq<=0 || !slots)return prior;
    if(fp && (n==12024 || n==17229 || n==17814)){
        s->observed=B21_ARM;
        s->side=B21_FIELD;
    }
    if(skin && !fp){
        if(n==17814)s->observed|=B21_LOWER;
        if(n==16899)s->observed|=B21_COAT;
        if(n==15762 || (s->observed&(B21_LOWER|B21_COAT))==(B21_LOWER|B21_COAT)){
            s->side=B21_MENU;
            s->observed|=B21_MENU;
        }
    }
    if(n==39021 && skin){
        /* A full body in an otherwise blank world must not be claimed by
           a previous relic page. Require current-frame studio evidence. */
        /* Normal roster tabs: the selected snapshot, the same worker's
           verified hand or coat+legs, and this frame's published studio proof
           must all agree. A lone shared body or a world-first batch stays
           with the field. Never use the previous frame's mesh evidence. */
        int preview23=(slots&TR17_MENU)? prior==((113<<8)|13) :
                      slots==TR17_FIELD && (prior==(104<<8) || prior==0);
        int local23=preview23 && !fp && studioProof && s->side==B21_MENU &&
                    (s->observed&B21_MENU) && !(s->observed&(B21_FIELD|B21_ARM));
        int inMenu=local23 || (centered && !fp) ||
                   (relic && !fp && (studioProof || (s->observed&B21_MENU)));
        s->side=inMenu?B21_MENU:B21_FIELD;
        s->observed=inMenu?B21_MENU:B21_FIELD;
        return b21_owner(s,seq,slots,prior);
    }
    if(n==4656 || n==17982 || n==28440 || n==24264 || n==3342 || n==312 || n==5976)
        return b21_owner(s,seq,slots,prior);
    return tr17_for_draw(prior,n,slots,fp,centered);
}
