#pragma once
// H113 FP-only. Pivots are successive joint heads (and a terminal point),
// in metres, in the supplied glove's game_tailor bind space. Zero is a bone.
static const unsigned char p17_digit[5][3]={{16,0,10},{24,3,26},{40,62,58},{14,46,36},{17,18,64}};
static const c16v p17_bind[5][4]={
 {{-.40423435f,1.12078127f,-.39279469f},{-.40746849f,1.10351597f,-.43315137f},{-.39919496f,1.08548733f,-.45242083f},{-.38481977f,1.06510358f,-.46436439f}},
 {{-.41911139f,1.10551138f,-.38083561f},{-.42216558f,1.07685726f,-.42047498f},{-.40816005f,1.05507357f,-.43518866f},{-.38787367f,1.03449747f,-.44241813f}},
 {{-.42385444f,1.09084149f,-.36611352f},{-.42221754f,1.05707782f,-.39808699f},{-.40260643f,1.03779752f,-.40703155f},{-.37703133f,1.02430077f,-.40738049f}},
 {{-.42707449f,1.07739162f,-.34960543f},{-.41981355f,1.04675702f,-.37030953f},{-.40314360f,1.03326219f,-.37622871f},{-.38272816f,1.02466750f,-.37831894f}},
 {{-.36617550f,1.15508177f,-.32339186f},{-.34844678f,1.13605381f,-.36740535f},{-.33929382f,1.12031125f,-.39325009f},{-.33360932f,1.09864957f,-.41556651f}}
};
typedef struct {
    int skill;
    float open[5],fan,bend,lift,delay;
} p17_shape;
// Parameters are local art direction, with no changes to combat durations.
static const p17_shape p17_shapes[]={
    {1841,{.91f,.79f,.63f,.54f,.61f}, .72f,.14f,.12f,.014f}, // Q: kindle
    {1848,{.94f,.94f,.34f,.21f,.52f}, .55f,.08f,.07f,.010f}, // V: two-finger seal
    {1842,{1.f,.89f,.78f,.69f,.72f},1.06f,.09f,.14f,.022f}, // QQ: fan out
    {1845,{1.f,.37f,.21f,.16f,.63f},.36f,.02f,.17f,.016f},   // QV: point
    {1849,{.90f,.86f,.77f,.69f,.71f},.82f,.36f,.12f,-.022f}, // VQ: cup, pinky first
    {1851,{1.f,.97f,.19f,.11f,.68f},.94f,.02f,.17f,.003f}    // VV: sight
};
typedef struct {c16v axis;float angle;} p17_swing;
static c16v p17_undo(c16v v,p17_swing q){
    float c=cosf(q.angle);
    return c16add(c16mul(v,c),c16add(c16mul(c16cross(v,q.axis),sinf(q.angle)),
                                     c16mul(q.axis,(1.f-c)*c16dot(v,q.axis))));
}
static float p17_pulse(float t,float start,float peak,float relax,float end){
    return c16smooth((t-start)/(peak-start))*(1.f-c16smooth((t-relax)/(end-relax)));
}
// In tight ADS the original hand can leave the frame even when its wrist
// remains visible. Aim the finger centroid inside the frame with one rigid
// shoulder rotation. No camera, scale, grip or projection overrides.
// A C1 soft limit over an angular band. This avoids a visible halt as a
// raised fingertip approaches the top or side of the screen in a narrow FOV.
static float boundary20(float z,float r){
    if(z<=-r)return 0.f;
    if(z>=r)return z;
    return (z+r)*(z+r)*(.25f/r);
}
static float inside20(float x,float lo,float hi,float r){
    return x+boundary20(lo-x,r)-boundary20(x-hi,r);
}
static void p17_frame(float *p,float amount){
    c16v focus={0};
    for(int i=0;i<5;i++)focus=c16add(focus,c16mul(c16joint(p,p17_digit[i][2],p17_bind[i][3]),.2f));
    c16v shoulder=c16joint(p,49,(c16v){-.18573789f,1.48472033f,.02667868f});
    c16v eye=c16local(p,(c16v){p[28]-p[19],p[29]-p[23],p[30]-p[27]});
    c16v x=c16dir(p,0),y=c16dir(p,4),z=c16norm(c16dir(p,12)),v=c16sub(focus,eye);
    float depth=c16dot(z,v);
    if(!(depth>.045f))return;
    float ax=c16dot(x,v)/depth,ay=c16dot(y,v)/depth;
    float dx=inside20(ax,-.60f,-.065f,.113f),dy=inside20(ay,-.20f,.36f,.149f);
    // A raised thumb can cross the top edge even if the centroid is fine.
    // Constrain that edge first, rather than adding a second rotation.
    float top=0.f,left=0.f;
    for(int i=0;i<5;i++){
        c16v tip=c16sub(c16joint(p,p17_digit[i][2],p17_bind[i][3]),eye);
        float zt=c16dot(z,tip);
        if(zt>.045f){
            top=fmaxf(top,(c16dot(y,tip)-.90f*zt)/depth);
            left=fmaxf(left,(-c16dot(x,tip)-.92f*zt)/depth);
        }
    }
    if(top>0.f)dy-=boundary20(dy-ay+top,.068f)*c16smooth(top/.088f);
    if(left>0.f)dx+=boundary20(ax+left-dx,.068f)*c16smooth(left/.088f);
    if(dx==ax && dy==ay)return;
    c16v ray=c16norm(c16add(z,c16add(c16mul(x,dx/fmaxf(.01f,c16dot(x,x))),c16mul(y,dy/fmaxf(.01f,c16dot(y,y))))));
    c16v d=c16sub(eye,shoulder),a=c16sub(focus,shoulder);
    float along=c16dot(d,ray);
    float dist=-along+sqrtf(fmaxf(0.f,c16dot(a,a)-c16dot(d,d)+along*along));
    c16v b=c16add(d,c16mul(ray,fmaxf(.14f,dist)));
    c16v axis=c16cross(a,b);
    float angle=atan2f(sqrtf(c16dot(axis,axis)),c16dot(a,b));
    static const unsigned char arm[]={49,52,61,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64};
    c16turn(p,arm,19,shoulder,axis,amount*inside20(angle,-.36f,.36f,.001f+.139f*c16smooth((sqrtf(c16dot(y,y))-2.265f)/.86f)));
}
static void p17_cast(float *p,int skill,float t,float arm){
    if(!(arm>0.f && t>0.f && t<1.f))return;
    const p17_shape *g=NULL;
    for(int i=0;i<6;i++)if(p17_shapes[i].skill==skill)g=p17_shapes+i;
    if(!g)return;
    const c16v wrist=c16joint(p,27,(c16v){-.39177196f,1.15587144f,-.29186952f});
    c16v a=c16joint(p,27,p17_bind[0][0]),b=c16joint(p,27,p17_bind[3][0]);
    c16v f=c16norm(c16sub(c16mul(c16add(a,b),.5f),wrist));
    c16v n=c16norm(c16cross(f,c16sub(a,b))),s=c16cross(n,f);
    if(!(c16dot(s,s)>.995f))return;
    // Check every seam before moving anything. If a different FP rig appears,
    // retain the original arm and grip. No previous frame data gets reused.
    for(int i=0;i<5;i++)for(int j=0;j<3;j++){
        c16v x=p17_bind[i][j];
        c16v d=c16sub(c16joint(p,p17_digit[i][j],x),c16joint(p,j?p17_digit[i][j-1]:27,x));
        if(!(c16dot(d,d)<.000009f))return;
    }
    static const float lateral[4]={.205f,.063f,-.097f,-.285f};
    static const float cap[3]={1.24f,1.41f,.93f};
    float release=p17_pulse(t,.12f,.435f,.45f,.79f);
    for(int i=0;i<5;i++){
        const unsigned char *id=p17_digit[i];
        const c16v *h=p17_bind[i];
        p17_swing swing[3];
        c16v center[3];
        // Solve whole chain first. Remove the full parent swing from each
        // child target, so phased easing doesn't stretch the distal joint.
        for(int j=0;j<3;j++){
            center[j]=c16joint(p,id[j],h[j]);
            c16v v=c16norm(c16sub(c16joint(p,id[j],h[j+1]),center[j]));
            float fan=g->fan*(.74f+.26f*release);
            float curl=g->bend*(.57f+.45f*j)+.07f*j+.024f*i+.13f*(1.f-release);
            c16v goal=i==4 ?
                c16add(c16mul(f,.53f+.09f*j),c16add(c16mul(s,.81f+.26f*fan-.07f*j),c16mul(n,.10f+.08f*j))) :
                c16add(f,c16add(c16mul(s,lateral[i]*fan),c16mul(n,curl)));
            goal=c16norm(goal);
            for(int k=0;k<j;k++)goal=p17_undo(goal,swing[k]);
            c16v axis=c16cross(v,goal);
            float len=sqrtf(c16dot(axis,axis));
            float angle=atan2f(len,c16dot(v,goal));
            swing[j]=(p17_swing){c16norm(axis),len>1.e-5f?fminf(angle,i==4?.56f:cap[j]):0.f};
        }
        // Distal to proximal: all children travel with their parent about
        // its own pivot. The little finger curls back first, the index last.
        float lag=i==4?.025f:g->delay*(g->delay<0?i-3:i);
        for(int j=2;j>=0;j--){
            float start=.054f+lag+.025f*j;
            float end=.941f-.018f*i+.014f*j;
            float amount=g->open[i]*p17_pulse(t,start,start+.248f,end-.319f,end);
            if(amount>0.f)c16turn(p,id+j,3-j,center[j],swing[j].axis,swing[j].angle*amount);
        }
    }
    // Small wind-up, flick and follow-through around the posed wrist.
    // Right hand, camera and weapon stay on the base animation.
    static const unsigned char palm[]={27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64};
    float pitch=arm*(.076f*p17_pulse(t,0,.115f,.13f,.32f)-g->lift*release+
                     .054f*p17_pulse(t,.59f,.75f,.77f,.97f));
    c16v up=c16dir(p,4);
    float ads=c16smooth((sqrtf(c16dot(up,up))-2.48f)/1.55f);
    c16turn(p,palm,16,wrist,s,pitch*(1.f-ads));
    if(ads>0.f){
        c16v dir=c16norm(c16dir(p,12));
        c16turn(p,palm,16,wrist,c16cross(f,dir),ads*arm*release*.37f);
    }
    float settle=arm*p17_pulse(t,.08f,.30f,.62f,.91f);
    float stabilize=p17_pulse(t,.055f,.215f,.69f,.93f);
    p17_frame(p,settle+ads*(stabilize-settle));
}
