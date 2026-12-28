#pragma once
/* V20. One timing signal per accepted cast. All hand corrections are calculated
   on the current palette only. The gun arm, root and camera are read-only.
   Times use monotonic seconds. No keyboard state or world input is involved. */
#include <stdint.h>
#include <string.h>
typedef struct {uint32_t magic,actor,skill,kind;double start,stop,posted;} G20Notice;
_Static_assert(sizeof(G20Notice)==40,"motion format");
typedef struct {
    H19Basis palm;
    float ax,ay,depth;
    bool fixed,digits;
    c16v aim[5][3];
} G20Anchor;
typedef struct {G20Notice m;G20Anchor basis;double cutoff;float carry[2];} G20Phase;
typedef struct {G20Phase stage[4];int count;double last;} G20Context;
typedef struct {float age,w;bool sustained;} G20Value;
static const unsigned char g20arm[]={49,52,61,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64};
static const c16v g20shoulder={-.18573789f,1.48472033f,.02667868f};
static const c16v g20wrist={-.39177196f,1.15587144f,-.29186952f};
static float g20length(unsigned s){
    switch(s){case 1841:return .48f;case 1848:return .51f;case 1842:return .69f;
        case 1845:return .65f;case 1849:return .76f;case 1851:return .72f;default:return 0.f;}
}
static bool g20valid(const G20Notice *m,double now){
    if(!m||m->magic!=0x3243474fu||m->actor!=113||m->kind>4||
       !(m->start>0. && m->start<=m->posted && m->posted<=now+.012 && now-m->posted<46.))return false;
    if(m->kind==4)return m->skill==0;
    if(!g20length(m->skill))return false;
    if(m->kind==0)return m->stop==0. && (m->skill==1841 || m->skill==1848);
    if(m->skill==1841 || m->skill==1848)return false;
    if(m->kind==1)return m->stop==0.;
    return m->stop>=m->start && m->stop<=m->posted;
}
// For the wider third-person arc use a smooth ramp with a flatter peak
// velocity. At the first-person camera retain the softer parabolic ease.
static float m21ramp(float t){
    if(t<=0.f)return 0.f;
    if(t>=1.f)return 1.f;
    const float h=.25f;
    float v=fminf(t,1.f-t);
    float r=v<h?v*v/(2.f*h*(1.f-h)):(v-.5f*h)/(1.f-h);
    return t>.5f?1.f-r:r;
}
static float m21strength(unsigned sk,float t,float carry,bool fp){
    bool opener=sk==1841 || sk==1848;
    float rise=fp?c16smooth(t/(opener?.495f:.42198f)):m21ramp(t/(opener?.560f:.42198f));
    float land=fp?c16smooth((t-.498f)/.502f):opener?m21ramp((t-.56f)/.44f):m21ramp((t-.48f)/.52f);
    return (rise+carry*(1.f-rise))*(1.f-land);
}
static G20Value g20sample(const G20Notice *m,double now);
static void g20submit(G20Context *c,const G20Notice *m,double now){
    if(!g20valid(m,now))return;
    if(m->kind==4){*c=(G20Context){0};return;}
    G20Phase *end=c->count ? c->stage+c->count-1 : NULL;
    float carry[2]={0.f,0.f};
    if(end){
        if(m->posted<end->m.posted)return;
        if(end->m.start==m->start && end->m.skill==m->skill){
            if(end->m.kind==1 && m->kind>=2)end->m=*m;
            return;
        }
        if(m->start<end->m.start)return;
        /* No repeat, even if a late update arrives during a transition. */
        if(!end->cutoff)end->cutoff=m->start;
        // Preserve the actual height through nested taps. Measuring only
        // the last gesture from rest made a third tap briefly drop the arm.
        G20Value v=g20sample(&end->m,m->start);
        for(int j=0;j<2;j++)
            carry[j]=v.w*m21strength(end->m.skill,v.age/g20length(end->m.skill),end->carry[j],j!=0);
    }
    if(c->count==4){memmove(c->stage,c->stage+1,3*sizeof(G20Phase));c->count--;}
    c->stage[c->count++]=(G20Phase){.m=*m,.carry={carry[0],carry[1]}};
}
/* Decelerate into a stable aiming pose, then accelerate smoothly on release.
   Short taps keep the original length and never pause partway through. */
static G20Value g20sample(const G20Notice *m,double now){
    float d=g20length(m->skill);
    float real=(float)(now-m->start);
    if(!d || real<0.f || real>46.f)return (G20Value){0};
    if(!m->kind)return (G20Value){real,real<d?1.f:0.f,false};
    float end=m->stop?(float)(m->stop-m->start):45.f;
    float hold=fminf(real,end),start=.26f*d,stop=.584f*d;
    float s=fmaxf(0.f,fminf(1.f,(hold-start)/(stop-start)));
    float t=fminf(start,hold)+(stop-start)*s*(1.f-.5f*s);
    float after=fmaxf(0.f,real-end),ease=.083f,r=fminf(after,ease);
    bool abort=m->kind==3 || end>=45.f;
    float fade=1.f;
    if(abort){
        // Stop the outward movement with a short coast before returning to
        // the grip. A mid-lift cancel must not reverse in a single frame.
        float brake=fminf(after,.086f);
        t+=(1.f-s)*brake*(1.f-brake/.172f);
        fade=1.f-c16smooth(after/.263f);
    }else t+=after-s*r*(1.f-.5f*r/ease);
    return (G20Value){t,t<d?fade:0.f,hold>=stop};
}
static c16v g20lerp(c16v a,c16v b,float t){return c16add(a,c16mul(c16sub(b,a),t));}
static c16v g20xyz(const float *m){return(c16v){m[0],m[1],m[2]};}
static void g20store(float *m,c16v v){m[0]=v.x;m[1]=v.y;m[2]=v.z;}
static c16v g20mul(const float *m,c16v v){
    return (c16v){c16dot(g20xyz(m),v)+m[3],c16dot(g20xyz(m+4),v)+m[7],c16dot(g20xyz(m+8),v)+m[11]};
}
#include "rotation20.h"
/* Mix rotations, not vertex positions. Align each bone's bind-space pivot with
   the already blended parent, preserving the original joint offsets and scale. */
static void g20blend(float *a,const float *b,float t){
    if(t<=0)return;
    if(t>=1.f){
        for(int i=0;i<19;i++)memcpy(a+32+12*g20arm[i],b+32+12*g20arm[i],48);
        return;
    }
    R20Skin keys[19];
    if(!r20skeleton(keys,a,b,t))return;
    float from[19][12];
    for(int i=0;i<19;i++)memcpy(from[i],a+32+12*g20arm[i],48);
    for(int i=0;i<19;i++){
        float *o=a+32+12*g20arm[i],*u=from[i];
        const float *v=b+32+12*g20arm[i];
        int par=r20parent(i);
        c16v pivot=i==0?g20shoulder:i==1?(c16v){-.3242183f,1.2738018f,-.0767949f}:
                    i<4?g20wrist:p17_bind[(i-4)/3][(i-4)%3];
        c16v joint=g20lerp(g20mul(u,pivot),g20mul(v,pivot),t);
        if(i){
            int off=32+12*g20arm[par];
            c16v parent=g20lerp(g20mul(from[par],pivot),g20mul(b+off,pivot),t);
            joint=c16add(joint,c16sub(g20mul(a+off,pivot),parent));
        }
        c16v row[3];
        r20axes(keys+i,row);
        float target[3]={joint.x,joint.y,joint.z};
        for(int j=0;j<3;j++){
            c16v r=row[j];
            g20store(o+j*4,r);o[j*4+3]=target[j]-c16dot(r,pivot);
        }
    }
}
/* Retain a quiet aim point in camera space while the underlying held clip
   cycles. Its breathing arc is just a few pixels, not a perfectly frozen arm. */
static void g20steady(G20Anchor *a,float *p,float elapsed,float t){
    if(t<.4219f || t>.697f)return;
    c16v x=c16dir(p,0),y=c16dir(p,4),z=c16norm(c16dir(p,12));
    c16v eye=c16local(p,(c16v){p[28]-p[19],p[29]-p[23],p[30]-p[27]});
    c16v sh=c16joint(p,49,g20shoulder),wr=c16joint(p,27,g20wrist),v=c16sub(wr,eye);
    float d=c16dot(v,z),xx=c16dot(x,x),yy=c16dot(y,y);
    if(!(d>.055f && xx>.02f && yy>.02f && fabsf(c16dot(c16norm(x),z))<.04f))return;
    if(!a->fixed){a->ax=c16dot(v,x)/d;a->ay=c16dot(v,y)/d;a->depth=d;a->fixed=true;}
    float w=c16smooth(elapsed/.128f)*(1.f-c16smooth((t-.422f)/.275f));
    float ax=a->ax+.0017f*sinf(1.75f*elapsed);
    float ay=a->ay+.0051f*sinf(2.14f*elapsed);
    c16v ray=c16norm(c16add(z,c16add(c16mul(x,ax/xx),c16mul(y,ay/yy))));
    c16v dist=c16sub(eye,sh);
    // A wrist on a fixed ray can still move along the ray. At 0.5 m the
    // old 9 mm depth excursion showed up as a pronounced fingertip wobble.
    // Flex the existing elbow, keeping both lengths and the original bend
    // plane. Neither the camera, the weapon nor the shoulder is translated.
    c16v elbow=c16joint(p,52,(c16v){-.32421832f,1.27380176f,-.07679490f});
    c16v upper=c16sub(elbow,sh),fore=c16sub(wr,elbow);
    float uu=c16dot(upper,upper),vv=c16dot(fore,fore);
    float along=c16dot(ray,z);
    if(uu>.01f && uu<.36f && vv>.01f && vv<.36f && along>.25f){
        float reach=a->depth/along;
        c16v target=c16add(dist,c16mul(ray,reach));
        float uv=sqrtf(uu*vv),cs=c16dot(upper,fore)/uv;
        float goal=(c16dot(target,target)-uu-vv)/(2.f*uv);
        if(fabsf(cs)<.997f){
            float turn=acosf(fminf(.997f,fmaxf(-.997f,goal)))-acosf(cs);
            float weight=.92f*w*c16smooth((.997f-fabsf(cs))/.08f);
            c16turn(p,g20arm+1,18,elbow,c16cross(upper,fore),
                    weight*inside20(turn,-.122f,.122f,.061f));
            wr=c16joint(p,27,g20wrist);
        }
    }
    c16v ini=c16sub(wr,sh);
    float l=c16dot(ray,dist);
    float disc=l*l+c16dot(ini,ini)-c16dot(dist,dist);
    if(disc>.00001f){
        c16v goal=c16add(dist,c16mul(ray,fmaxf(.08f,sqrtf(disc)-l)));
        c16v axis=c16cross(ini,goal);
        float turn=atan2f(sqrtf(c16dot(axis,axis)),c16dot(ini,goal));
        c16turn(p,g20arm,19,sh,axis,w*inside20(turn,-.15f,.15f,.082f));
    }
    h19_settle(&a->palm,p,1,402+(unsigned)(1000.f*fmaxf(0.f,elapsed)),291.f+fmaxf(0.f,(t-.422f))*(155.f/.275f));
    /* Keep the chosen shape through native grip changes. A quiet asynchronous
       flex follows the breathing rhythm without copying a hand from an old
       palette. Joints remain anchored to their current parent. */
    x=c16norm(x);y=c16norm(y);
    if(fabsf(c16dot(x,y))>.005f || fabsf(c16dot(x,z))>.005f || fabsf(c16dot(y,z))>.005f)return;
    for(int i=0;i<5;i++){
        const unsigned char *links=p17_digit[i];
        const c16v *bind=p17_bind[i];
        for(int j=0;j<3;j++){
            c16v anchor=c16joint(p,links[j],bind[j]);
            c16v dir=c16norm(c16sub(c16joint(p,links[j],bind[j+1]),anchor));
            if(!a->digits)a->aim[i][j]=h19_view(dir,x,y,z);
            c16v goal=h19_local(a->aim[i][j],x,y,z);
            float flex=sinf(2.6f*elapsed-.38f*i-.24f*j)*(.0054f+.0019f*i);
            goal=c16norm(c16add(goal,c16mul(y,flex)));
            c16v axis=c16cross(dir,goal);
            float turn=atan2f(sqrtf(c16dot(axis,axis)),c16dot(dir,goal));
            c16turn(p,links+j,3-j,anchor,axis,w*inside20(turn,-.64f,.64f,.11f));
        }
    }
    a->digits=true;
}
/* Magnification can carry an open fingertip over the top of the frame even
   if the wrist stayed in the right place. Gently tip the palm away from the
   eye, sharing a little of that arc with the whole arm. Use the current
   sight for the test so zooming in after the second press is also covered. */
static void g20frame(float *p,float w){
    c16v y=c16dir(p,4);
    float k=sqrtf(c16dot(y,y));
    if(!(k>2.265f&&k<8.f&&w>.0001f))return;
    y=c16mul(y,1.f/k);
    c16v z=c16norm(c16dir(p,12)),axis=c16cross(y,z);
    if(!(c16dot(axis,axis)>.995f))return;
    c16v eye=c16local(p,(c16v){p[28]-p[19],p[29]-p[23],p[30]-p[27]});
    c16v sh=c16joint(p,49,g20shoulder),wr=c16joint(p,27,g20wrist);
    float angle=0.f,q=.785f/k;
    for(int i=0;i<5;i++){
        c16v tip=c16joint(p,p17_digit[i][2],p17_bind[i][3]);
        c16v v=c16sub(tip,eye),arm=c16sub(wr,sh),finger=c16sub(tip,wr);
        float d=c16dot(v,z);
        if(!(d>.04f))continue;
        float e=c16dot(v,y)-q*d;
        if(e<=-.025f)continue;
        // Estimate the angle from the signed distance to the upper frustum
        // plane. Include the second derivative when the fingers point up.
        float a=c16dot(arm,y),b=c16dot(arm,z);
        float f=c16dot(finger,y),g=c16dot(finger,z);
        float slope=g+q*f+.385f*(b+q*a);
        float curve=f-q*g+.385f*.385f*(a-q*b);
        float v0=fmaxf(.023f,slope),v1=fmaxf(.01f,curve)*.44f;
        float lift=boundary20(e,.025f);
        float needed=2.f*lift/(v0+sqrtf(v0*v0+4.f*v1*lift));
        angle=fmaxf(angle,needed);
    }
    if(angle<=0.f)return;
    float r=w*c16smooth((k-2.265f)/.866f)*inside20(angle,-.93f,.93f,.13f);
    c16turn(p,g20arm,19,sh,axis,.385f*r);
    wr=c16joint(p,27,g20wrist);
    c16turn(p,g20arm+3,16,wr,axis,.615f*r);
}
// Move the wrist with a rotating two-link arm. Recover the original palm
// angle in full for framing and travel and fractionally on release.
static void reach21(float *p,c16v shift,float recover){
    c16v sh=c16joint(p,49,g20shoulder),wr=c16joint(p,27,g20wrist);
    c16v el=c16joint(p,52,(c16v){-.32421832f,1.27380176f,-.07679490f});
    c16v goal=c16add(c16sub(wr,sh),shift);
    c16v upper=c16sub(el,sh),fore=c16sub(wr,el);
    float uu=c16dot(upper,upper),vv=c16dot(fore,fore);
    if(!(uu>.01f && uu<.36f && vv>.01f && vv<.36f))return;
    float uv=sqrtf(uu*vv),cs=c16dot(upper,fore)/uv;
    float target=(c16dot(goal,goal)-uu-vv)/(2.f*uv);
    float flex=acosf(inside20(target,-.975f,.975f,.024f))-acosf(fminf(1.f,fmaxf(-1.f,cs)));
    flex=inside20(flex,-.68f,.68f,.13f)*c16smooth((.999f-fabsf(cs))/.02f);
    c16v bend=c16cross(upper,fore);
    c16turn(p,g20arm+1,18,el,bend,flex);
    c16v after=c16sub(c16joint(p,27,g20wrist),sh);
    c16v axis=c16cross(after,goal);
    float turn=atan2f(sqrtf(c16dot(axis,axis)),c16dot(after,goal));
    turn=inside20(turn,-.61f,.61f,.11f);
    c16turn(p,g20arm,19,sh,axis,turn);
    wr=c16joint(p,27,g20wrist);
    c16turn(p,g20arm+3,16,wr,axis,-turn*recover);
    c16turn(p,g20arm+3,16,wr,bend,-flex*recover);
}
// Keep the open hand clear of the sight, including bends in the individual
// fingers. A narrow lens can need extra depth as well as a lateral move.
// Bend the elbow and turn the shoulder to reach that point, then restore
// the palm's gesture at its new wrist. No stretch or camera displacement.
static void g20sight(float *p,float weight){
    if(weight<=.001f)return;
    c16v eye=c16local(p,(c16v){p[28]-p[19],p[29]-p[23],p[30]-p[27]});
    c16v x=c16dir(p,0),z=c16norm(c16dir(p,12));
    float k=sqrtf(c16dot(x,x));
    if(!(k>.42f && k<5.f))return;
    x=c16mul(x,1.f/k);
    if(!(fabsf(c16dot(x,z))<.04f))return;
    float lo=-.953f/k,hi=-.136f/k;
    float left=-10.f,right=-10.f;
    for(int i=0;i<5;i++)for(int j=0;j<4;j++){
        c16v pt=c16sub(c16joint(p,j?p17_digit[i][j-1]:27,p17_bind[i][j]),eye);
        float u=c16dot(pt,x),d=c16dot(pt,z);
        if(!(d>.065f))return;
        float l=lo*d-u,r=u-hi*d+(j==3?.006f:.011f);
        left+=boundary20(l-left,.006f);
        right+=boundary20(r-right,.006f);
    }
    float dz=boundary20((left+right)/(hi-lo),.036f);
    float dx=-boundary20(right-hi*dz,.018f);
    if(dx!=0.f || dz!=0.f)
        reach21(p,c16mul(c16add(c16mul(x,dx),c16mul(z,dz)),weight*weight),1.f);
    // At narrow fields of view the projecting side of the glove can come
    // closer to the reticle than the phalanges. Use only the actual spare
    // width to the left. Wider silhouettes keep their existing placement.
    if(k>1.75f){
        float edge=1.f;
        for(int i=0;i<5;i++){
            c16v tip=c16sub(c16joint(p,p17_digit[i][2],p17_bind[i][3]),eye);
            float d=c16dot(tip,z);
            if(!(d>.065f))return;
            edge=fminf(edge,k*c16dot(tip,x)/d+1.f);
        }
        float room=c16smooth((edge-.075f)/.142f)*c16smooth((k-1.75f)/.85f);
        if(room>.0001f){
            float depth=c16dot(c16sub(c16joint(p,27,g20wrist),eye),z);
            reach21(p,c16mul(x,-.069f*depth*room*weight/k),1.f);
        }
    }
}
/* V21. Relative rotations on the current grip, plus an anatomical two-link
   shoulder / elbow route. At rest no part of the incoming palette is changed.
   All vectors below are metres in the same local frame as the model. */
static const c16v m21elbow={-.32421832f,1.27380176f,-.07679490f};
typedef struct {
    unsigned skill;
    float side, height, reach;   // wrist target in the third-person aim frame
    float push, lift, roll;      // follow-through in the player's view
} M21Action;
static const M21Action m21moves[]={
    {1841,-.131f,.092f,.374f,.011f,.007f,-.037f},
    {1848,-.103f,.104f,.368f,.011f,.006f,.039f},
    {1842,-.126f,.076f,.384f,.057f,.020f,-.124f}, // open, lift, cast
    {1845,-.066f,.081f,.405f,.073f,-.010f,.105f}, // point, push
    {1849,-.109f,.032f,.367f,-.024f,.009f,.080f}, // draw inward
    {1851,-.145f,.054f,.375f,.045f,.013f,-.081f} // brace
};
static const M21Action *m21move(unsigned s){
    for(int i=0;i<6;i++)if(m21moves[i].skill==s)return m21moves+i;
    return NULL;
}
static c16v m21axes(c16v x,c16v y,c16v z,float a,float b,float c){
    return c16add(c16mul(x,a),c16add(c16mul(y,b),c16mul(z,c)));
}
static void m21positive(float *p,const unsigned char *chain,int count,c16v pivot,c16v before,c16v goal,float cap){
    c16v axis=c16cross(before,goal);
    float len=sqrtf(c16dot(axis,axis));
    if(!(len>1.e-5f))return;
    float theta=atan2f(len,c16dot(before,goal));
    c16turn(p,chain,count,pivot,axis,fminf(theta,cap));
}
static void m21join(float *p,int start,c16v bind){
    c16v par=c16joint(p,g20arm[start==1?0:1],bind),kid=c16joint(p,g20arm[start==1?1:3],bind);
    c16v d=c16sub(par,kid);
    float dd=c16dot(d,d);
    if(!(dd>.00000025f&&dd<.0016f))return;
    for(int i=start;i<19;i++){
        float *o=p+32+12*g20arm[i];
        o[3]+=d.x;o[7]+=d.y;o[11]+=d.z;
    }
}
/* Palm roll and fingertip direction are independent of the grip. The
   third-person hand uses the same digit names and bind points as the glove,
   without inheriting its camera framing or ADS compensation. */
static void m21hand(float *p,int sk,c16v finger,c16v normal,float extension){
    const p17_shape *shape=NULL;
    for(int i=0;i<6;i++)if(p17_shapes[i].skill==sk)shape=p17_shapes+i;
    if(!shape)return;
    c16v wr=c16joint(p,27,g20wrist),el=c16joint(p,52,m21elbow);
    c16v a=c16joint(p,27,p17_bind[0][0]),b=c16joint(p,27,p17_bind[3][0]);
    c16v palm=c16norm(c16sub(c16mul(c16add(a,b),.5f),wr));
    c16v fore=c16norm(c16sub(wr,el));
    finger=c16norm(finger);
    float blend=boundary20(.49f-c16dot(finger,fore),.115f);
    finger=c16norm(c16add(finger,c16mul(fore,blend)));
    m21positive(p,g20arm+3,16,wr,palm,finger,1.78f);
    a=c16joint(p,27,p17_bind[0][0]); b=c16joint(p,27,p17_bind[3][0]);
    palm=c16norm(c16sub(c16mul(c16add(a,b),.5f),wr));
    c16v n=c16norm(c16cross(palm,c16sub(a,b)));
    normal=c16norm(c16sub(normal,c16mul(palm,c16dot(palm,normal))));
    // When the grip starts upside down, a signed angle wraps from +pi
    // to -pi as the hand turns. Ease toward the desired normal using a
    // periodic torque instead. There is no sudden roll on either side.
    float twist=c16dot(palm,c16cross(n,normal))*(1.18f-.24f*c16dot(n,normal));
    c16turn(p,g20arm+3,16,wr,palm,twist);
    c16turn(p,g20arm+2,1,wr,fore,.5f*twist);
    a=c16joint(p,27,p17_bind[0][0]);b=c16joint(p,27,p17_bind[3][0]);
    palm=c16norm(c16sub(c16mul(c16add(a,b),.5f),wr));
    n=c16norm(c16cross(palm,c16sub(a,b)));
    c16v s=c16cross(n,palm);
    if(!(c16dot(s,s)>.995f))return;
    static const float lateral[4]={.22f,.065f,-.096f,-.26f};
    static const float limit[3]={1.12f,1.24f,.8f};
    for(int i=0;i<5;i++){
        const unsigned char *chain=p17_digit[i];
        const c16v *bind=p17_bind[i];
        float fan=shape->fan*(.89f+.17f*extension);
        for(int j=0;j<3;j++){
            c16v head=c16joint(p,chain[j],bind[j]);
            c16v gap=c16sub(c16joint(p,j?chain[j-1]:27,bind[j]),head);
            if(!(c16dot(gap,gap)<.000009f))break;
            c16v v=c16norm(c16sub(c16joint(p,chain[j],bind[j+1]),head));
            float curl=shape->bend*(.57f+.45f*j)+.11f*j+.028f*i+.09f*(1.f-extension);
            c16v goal=i==4 ?
                m21axes(palm,s,n,.51f+.085f*j,.82f+.18f*fan-.065f*j,.105f+.086f*j) :
                m21axes(palm,s,n,1.f,lateral[i]*fan,curl);
            c16v axis=c16cross(v,goal);
            float angle=atan2f(sqrtf(c16dot(axis,axis)),c16dot(v,goal));
            c16turn(p,chain+j,3-j,head,axis,fminf(i==4?.5f:limit[j],angle)*shape->open[i]);
        }
    }
}
static bool m21castbody(float *p,const M21Action *g,float t){
    m21join(p,1,m21elbow);m21join(p,2,g20wrist);
    c16v sh=c16joint(p,49,g20shoulder),el=c16joint(p,52,m21elbow),wr=c16joint(p,27,g20wrist);
    c16v up=c16sub(el,sh),lo=c16sub(wr,el);
    float l1=sqrtf(c16dot(up,up)),l2=sqrtf(c16dot(lo,lo));
    if(!(l1>.18f&&l1<.36f&&l2>.18f&&l2<.36f))return false;
    c16v z=c16norm(c16dir(p,12));
    // Free camera and airborne samples may look away from the body. Restrict
    // the reach to the forward hemisphere instead of twisting the torso.
    z=c16norm((c16v){inside20(z.x,-.7f,.7f,.18f),inside20(z.y,-.54f,.54f,.15f),fmaxf(.65f,z.z)});
    c16v x=c16norm(c16cross(z,(c16v){0.f,1.f,0.f})),y=c16cross(x,z);
    bool heal=g->skill==1849,fan=g->skill==1842,point=g->skill==1845;
    bool ward=g->skill==1851||g->skill==1848;
    float drive=p17_pulse(t,.423f,.585f,.60f,.86f);
    float follow=p17_pulse(t,.55f,.68f,.70f,.95f);
    float side=g->side+(heal?.097f:ward?-.042f:.024f)*drive;
    float height=g->height+g->lift*drive+(fan?.064f:heal?.056f:ward?.029f:-.026f)*follow;
    float depth=g->reach+g->push*drive+(heal?-.017f:.014f)*follow;
    c16v dest=m21axes(x,y,z,side,height,depth);
    float r=fminf(sqrtf(c16dot(dest,dest)),l1+l2-.023f);
    c16v dir=c16norm(dest);dest=c16add(sh,c16mul(dir,r));
    c16v pole=c16sub(c16mul(x,-.78f),y);
    pole=c16norm(c16sub(pole,c16mul(dir,c16dot(pole,dir))));
    float k=(l1*l1-l2*l2+r*r)/(2.f*r);
    c16v aim=c16add(c16mul(dir,k),c16mul(pole,sqrtf(fmaxf(0.f,l1*l1-k*k))));
    m21positive(p,g20arm,19,sh,up,aim,2.55f);
    el=c16joint(p,52,m21elbow);wr=c16joint(p,27,g20wrist);
    m21positive(p,g20arm+1,18,el,c16sub(wr,el),c16sub(dest,el),2.42f);
    c16v tip=ward?m21axes(x,y,z,-.1f,1.f,.44f):
        point?m21axes(x,y,z,.10f,.21f-.19f*drive,1.f):
        m21axes(x,y,z,heal?.28f:-.05f,.54f-(fan?.40f:.07f)*drive,.81f);
    c16v normal=ward?m21axes(x,y,z,.18f,-.18f,1.f):
        point?m21axes(x,y,z,.72f,-.72f,.13f):
        m21axes(x,y,z,.24f,1.f,-.21f);
    m21hand(p,g->skill,tip,normal,drive);
    return true;
}
static void m21travel(float *p,float w){
    if(w<=.0001f||w>=1.f)return;
    c16v sh=c16joint(p,49,g20shoulder);
    c16v x=c16norm(c16dir(p,0)),y=c16norm(c16dir(p,4)),z=c16norm(c16dir(p,12));
    c16v eye=c16local(p,(c16v){p[28]-p[19],p[29]-p[23],p[30]-p[27]});
    float k=c16smooth((c16dot(c16sub(sh,eye),z)-.115f)/.11f);
    float zoom=sqrtf(c16dot(c16dir(p,4),c16dir(p,4)))/2.25f;
    float arc=4.f*w*(1.f-w);
    float amp=arc*(.71f+.29f*arc)/(1.f+.055f*fmaxf(0.f,zoom-1.f));
    c16v move=m21axes(x,y,z,-.074f-.017f*k,-.065f+.017f*k,.014f);
    reach21(p,c16mul(move,amp),1.f);
}
static void m21release(float *p,const M21Action *g,float t){
    if(t<=.4221f||t>=.93f)return;
    c16v x=c16norm(c16dir(p,0)),y=c16norm(c16dir(p,4)),z=c16norm(c16dir(p,12));
    float drive=p17_pulse(t,.423f,.592f,.608f,.848f);
    float lag=p17_pulse(t,.498f,.657f,.686f,.91f);
    float side=(g->skill==1851?-.026f:g->skill==1849?.018f:-.008f)*lag;
    c16v shift=m21axes(x,y,z,side,g->lift*drive,g->push*drive);
    reach21(p,shift,.91f);
    c16v wr=c16joint(p,27,g20wrist),el=c16joint(p,52,m21elbow);
    c16turn(p,g20arm+2,17,wr,c16sub(wr,el),g->roll*lag);
}

static float g20pose(G20Context *c,float *p,bool fp,double now,unsigned *chosen){
    if(!c->count)return 0;
    float base[1024],next[1024];float active=0.f;
    memcpy(base,p,4096);
    c->last=now;
    for(int i=0;i<c->count;i++){
        G20Phase *part=c->stage+i;
        G20Notice *m=&part->m;
        if(part->cutoff && now-part->cutoff>.23)continue;
        double ct=now;
        if(part->cutoff){
            double dt=fmin(.072,fmax(0.,now-part->cutoff));
            ct=part->cutoff+dt*(1.-dt/.144);
        }
        float age=(float)(ct-m->start);
        G20Value sample=g20sample(m,ct);
        // Pick the transition once, from the previous gesture's height when
        // the button went down. Its weight reaching zero a few frames later
        // must never snap the hand from a partial blend into the new pose.
        float weight=0.f,trans=1.f,carry=part->carry[fp?1:0];
        if(i && part[-1].cutoff>0.){
            float span=.110f+sqrtf(carry)*(fp?.109f:.113f);
            // The source can coast after interruption, the actual blend
            // clock cannot freeze. Retire it before pruning that phase.
            trans=c16smooth((float)(now-m->start)/span);
        }
        memcpy(next,base,4096);
        const M21Action *g=m21move(m->skill);
        if(sample.w>0.f && g){
            float duration=g20length(m->skill),t=sample.age/duration;
            weight=m21strength(m->skill,t,carry,fp)*sample.w;
            if(fp){
                float prepared=.26f*duration+(.584f*duration-.26f*duration)*.5f;
                if(c16pose(next,true,(int)m->skill,prepared)>.05f){
                    if(sample.sustained)g20steady(&part->basis,next,age-.584f*duration,t);
                    g20frame(next,1.f);g20sight(next,1.f);
                    m21release(next,g,t);
                }else weight=0.f;
            }else if(!m21castbody(next,g,t))weight=0.f;
            if(weight<1.f)g20blend(next,base,1.f-weight);
        }
        if(i==0||trans>=1.f){
            memcpy(p,next,4096);
            active=weight;
        }else{
            g20blend(p,next,trans);
            active=active*(1.f-trans)+weight*trans;
        }
        if(trans>.42f||!i)*chosen=m->skill;
    }
    if(fp)m21travel(p,active);
    if(now-c->stage[c->count-1].m.posted>46.)*c=(G20Context){0};
    return active;
}
#ifndef C16_TEST
static _Thread_local int c16_selected;
static float cast16_motion(float *pose,bool fp,long seq){
    static _Thread_local G20Context fpctx,bodyctx;
    static _Thread_local double poll;
    static _Thread_local G20Notice latest;
    LARGE_INTEGER tick,freq;
    if(!QueryPerformanceCounter(&tick)||!QueryPerformanceFrequency(&freq)||freq.QuadPart<=0)return 0;
    double now=(double)tick.QuadPart/(double)freq.QuadPart;
    G20Context *c=fp?&fpctx:&bodyctx;
    if(now>=poll){
        poll=now+.007;
        HANDLE f=CreateFileW(L"runtime\\gesture23.bin",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
                              NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
        if(f!=INVALID_HANDLE_VALUE){
            G20Notice n;DWORD got=0;
            BOOL ok=ReadFile(f,&n,sizeof n,&got,NULL);CloseHandle(f);
            if(ok && got==sizeof n && g20valid(&n,now))latest=n;
        }
    }
    if(c->last && (now-c->last>.45 || now<c->last))*c=(G20Context){0};
    g20submit(c,&latest,now);
    unsigned skill=0;
    float weight=g20pose(c,pose,fp,now,&skill);
    c16_selected=(int)skill;
    (void)seq;
    return weight;
}
#endif
