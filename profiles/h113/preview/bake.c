/* Bake a single visual loop for the standalone viewer. No game process or data. */
#include <stdio.h>
#include <stdint.h>
#include "../render/actor.h"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(void) {
    float pose[1024], start[1024];
    const int locked[] = {5,11,33,41,48,65,39,20,60};
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) == -1) return 1;
#endif
    _Static_assert(sizeof(float)==4, "32-bit floats required");
    for (int i=0; i<=720; ++i) {
        uint32_t count = h113_preview(pose,(float)i/60.f);
        if (!i) memcpy(start,pose,sizeof start);
        if (count != 0 && count != 72 && count != 924) return 3;
        if ((i==300 && count!=72) || (i==435 && count!=924) ||
            (i>=510 && count!=0)) return 4;
        for (unsigned j=0; j<sizeof locked/sizeof locked[0]; ++j) {
            int offset=32 + 12*locked[j];
            if (memcmp(pose+offset,start+offset,12*sizeof(float))) return 5;
        }
        for (int j=0; j<1024; ++j) if (!isfinite(pose[j])) return 6;
        if (i==720) {
            if (memcmp(pose,start,848*sizeof(float))) return 7;
            break;
        }
        if (fwrite(&count,sizeof count,1,stdout)!=1 ||
            fwrite(pose,sizeof pose,1,stdout)!=1) return 8;
    }
    return fflush(stdout) == 0 ? 0 : 9;
}
