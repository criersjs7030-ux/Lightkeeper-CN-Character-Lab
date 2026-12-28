/* C17, CPU only. Pass -DV40_HOST and the generated header directory for a
   Windows/Vulkan translation-unit smoke test. Neither path starts a client. */
#ifdef NDEBUG
#error "Run tests with assertions enabled"
#endif
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#ifdef V40_HOST
#include "v40.h"
#else
#define C16_TEST
#define TR17_CHECK
#include "include/transition17.h"
#include "include/body16.h"
#include "include/idle_motion.h"
#include "include/offer.h"
#include "include/crystal.h"
#include "include/fit.h"
#include "include/body18.h"
#include "include/entry21.h"
#include "include/studio20.h"
#include "include/samples40.h"
#include "include/mirror_stance40.h"
#include "include/cast16.h"
#endif

static Samples40 cache;

static void finite_frame(const float *pose) {
    for (unsigned i=0;i<1024;i++) assert(isfinite(pose[i]));
}

static void studio(void) {
    float pose[1024];
    assert(entry21_motion(pose,0.f));
    assert(!entry21_motion(pose,1.71f));
    for (int i=0;i<2400;i++) {
        float t=i/60.f;
        body18_local_pose(pose,t);
        studio20_finish(pose,t);
        finite_frame(pose);
        if (i>=1200) assert(pose[1021]==0.f);
    }
}

static void history(void) {
    float a[816],b[816];
    for (int i=0;i<=1200;i++) {
        double t=i/144.;
        mirror40_stance(a,(float)t);
        a[3]=(float)t;
        samples40_record(&cache,t,a);
        if (t>=4.) {
            assert(samples40_get(&cache,t,b));
            assert(fabs(b[3]-(t-4.))<1.e-5);
            for (int j=0;j<816;j++) assert(isfinite(b[j]));
        }
    }
    assert(cache.count<=SAMPLES40_CAP);
    samples40_clear(&cache);
    samples40_record(&cache,1.,a);
    a[0]=NAN;
    samples40_record(&cache,1.05,a);
    a[0]=0;
    samples40_record(&cache,1.25,a);
    b[0]=-123.f;
    assert(!samples40_get(&cache,5.05,b) && b[0]==-123.f);
}

static void hands(void) {
    const unsigned skills[]={1841,1848,1842,1845,1849,1851};
    for (unsigned i=0;i<6;i++) {
        const unsigned id=skills[i];
        G20Notice note={0x3243474fu,113,id,i<2?0u:1u,1.,0.,1.};
        G20Context state={0};
        float pose[1024]={0},initial[1024]={0};
        idle_motion(initial,0.f);
        assert(g20valid(&note,1.));
        g20submit(&state,&note,1.);
        assert(state.count==1);
        for(int k=0;k<2;k++){
            double now=k?3.:1.22;
            unsigned selected=0;
            memcpy(pose,initial,sizeof(pose));
            float w=g20pose(&state,pose,true,now,&selected);
            assert(selected==id && isfinite(w));
            assert((w>0.f)==(!k || i>=2));
            finite_frame(pose);
            assert(!memcmp(pose,initial,32*sizeof(float)));
        }
        if(i>=2){
            note.kind=2;
            note.stop=note.posted=3.;
            g20submit(&state,&note,3.);
            assert(state.count==1);
            assert(g20sample(&state.stage[0].m,4.).w==0.f);
        }
    }
}

int main(void) {
    Body16Snapshot card={0x36315342u,B16_TAN,B16_OSIRIS};
    assert(body16_route(card,0,90,0,0)==(104<<8));
    assert(body16_route(card,1,13,0,0)==((113<<8)|13));
#ifdef V40_HOST
    v40_frame(&card,90,0,0,0,0,0,0,1);
    assert(model_target==(104<<8));
    card.active=B16_OSIRIS;
    v40_frame(&card,90,0,0,0,0,0,0,1);
    assert(model_target==((113<<8)|90));
    assert(sizeof(Echo40Frame)==64);
    assert(model_vert[0]==0x07230203 && model_frag[0]==0x07230203);
#endif
    history();
    studio();
    hands();
    puts("PASS h113 routing, four-second echo, 2400 studio samples, six first-person gestures");
    return 0;
}
