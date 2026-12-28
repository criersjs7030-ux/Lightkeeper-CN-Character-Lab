#pragma once
#include <stdint.h>
/* 39021 joint -> 27153 joint, verified on the 3384/3408 palette pair.
   Unused helper joints default to the pelvis. All weighted influences in
   actor.dat and fire_mesh.dat have direct matches. */
static const uint8_t b23_joint[68]={
    39, 8,15,50,30,21,22, 6,22,52, 2,49,41,48,19,62,
     9,65,42,26,13,59,57,27,43, 1,29, 3,55,22,22, 7,
    22,56,28,22,60,22,22,46,47,61,58,53,22,22,18,10,
    22,20,51,17,31,22,23,33,22,40, 5,35,36,64, 4, 0,
    67,14,34,22
};
static void b23_skin(uint8_t *dst,const uint8_t *src){
    for(unsigned j=0;j<4;j++){
        dst[j]=src[j];
        dst[j+4]=b23_joint[src[j+4]];
    }
}
