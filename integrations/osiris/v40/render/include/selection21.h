#pragma once
#include <stdint.h>
#include "body16.h"

/* The deployment card may differ from the previewed one. A menu disappearance,
   re-read, HUD pulse, camera drag or display-mode transition is never a switch.
   Borrow no state from the global montage or camera. */
typedef struct {
    unsigned active;
    int known, entered;
} E21Card;

enum { E21_KEEP=0, E21_ARM=1, E21_START=2 };

static inline int e21_select(E21Card *g, Body16Snapshot s, int menu, int kind,
                             int roster, int detail) {
    if(!body16_valid(s))return E21_KEEP;
    const int activeChanged=g->known && g->active!=s.active;
    const int proof=menu && roster && kind!=90;
    const int overview=proof && kind>=13 && kind<=17 && !detail;
    const int selected=s.selected==B16_OSIRIS;
    const int otherCard=proof && !selected;
    const int otherBody=activeChanged && s.active!=B16_OSIRIS && !(menu && selected);
    g->known=1;
    g->active=s.active;
    if(g->entered && (otherCard || otherBody)){
        g->entered=0;
        return E21_ARM;
    }
    if(overview && selected && !g->entered){
        g->entered=1;
        return E21_START;
    }
    return E21_KEEP;
}

/* The presentation thread publishes just one nonzero timestamp for this
   card. Rendering workers reconstruct its phase from their monotonic clocks.
   Recreating a worker cannot play another entrance. */
typedef struct {
    double begin, previous;
    uint32_t ticket;
    int valid;
} E21Timer;

static inline uint32_t e21_stamp(uint64_t tick) {
    uint32_t x=(uint32_t)tick;
    return x?x:UINT32_MAX;
}

static inline double e21_elapsed(E21Timer *s,double now,uint32_t ticket) {
    if(!s->valid || ticket!=s->ticket || now<s->previous){
        double age=0.;
        if(ticket){
            /* Unsigned age handles the regular 32-bit millisecond wrap.
               Adjacent high-resolution clocks can disagree by a few ms. */
            uint32_t delta=(uint32_t)(uint64_t)(now*1000.+.5)-ticket;
            age=delta>UINT32_MAX-64u?0.:.001*(double)delta;
        }
        s->valid=1;
        s->begin=now-age;
        s->ticket=ticket;
    }
    s->previous=now;
    return now-s->begin;
}
