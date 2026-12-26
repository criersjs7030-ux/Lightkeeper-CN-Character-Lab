/* A synthetic palette tests the clock, release, and slot reuse without a mesh. */
#include <assert.h>
#include <string.h>
#include "idle.h"

static void neutral(float *p) {
    memset(p,0,1024*sizeof(float));
    for(int joint=0;joint<68;++joint){
        float *m=p+32+12*joint;
        m[0]=m[5]=m[10]=1.f;
    }
}

int main(void) {
    float p[1024],q[1024];
    neutral(p);
    assert(h113_idle(p,3.f,1)==0);
    for(int k=0;k<=720;++k){
        float t=k/60.f;
        neutral(p);
        neutral(q);
        unsigned count=h113_idle(p,t,1);
        assert(count==h113_idle(q,t+12.f,1));
        for(int j=0;j<1013;++j)
            assert(isfinite(p[j]) && fabsf(p[j]-q[j])<.0001f);
        if(t>=4.2f && t<8.42f){
            assert(p[1011]==1.f);
            assert(count==(t<6.68f?72u:924u));
        }
        if(t>=7.6f && t<8.42f){
            assert(fabsf(p[1008]-.372f)<.00001f);
            assert(fabsf(p[1009]-1.627f)<.00001f);
            assert(fabsf(p[1010]-.475f)<.00001f);
        }
        if(t>=8.42f || t<=3.19f) assert(count==0);
    }
    neutral(p);
    assert(h113_idle(p,5.f,1)==72);
    memcpy(q,p,sizeof p);
    assert(h113_idle(p,5.f,0)==0);
    assert(memcmp(q,p,848*sizeof(float))==0);
    for(int j=1008;j<=1012;++j) assert(p[j]==0.f);
    return 0;
}
