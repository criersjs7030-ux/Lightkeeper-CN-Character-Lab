#pragma once
// Only the studio consumes this pose. A field action still uses the live rig.
// All camera and actor matrices are authored locally in idle_pose/idle_motion.
typedef struct { long frame; int seen; } body18_frame;
enum { B18_PASS=0, B18_PART=1, B18_DRAW=2 };
static int body18_menu(body18_frame *state,long seq,int who,int mode,unsigned n,
                       int slots,int fp,int knownMenu){
    if(who!=113 || mode!=13 || !(slots&TR17_MENU))return B18_PASS;
    if(n==17814 && fp)return B18_PASS;
    // The hand batch identifies a menu by itself. Legs have a second life
    // in first person, and the 16899 batch alone is not an ownership signal.
    if(n!=15762 && n!=39021 && !(knownMenu && (n==17814||n==16899)))
        return B18_PART;
    if(state->seen && state->frame==seq)return B18_PART;
    state->frame=seq;
    state->seen=1;
    return B18_DRAW;
}
static void body18_local_pose(float *pose,float t){
    // Initialize the whole slot including optional crystal fields. No prior
    // character or first-person palette can bleed through on a reused slot.
    memset(pose,0,1024*sizeof(*pose));
    pose[1020]=t;
    idle_motion(pose,t);
}
