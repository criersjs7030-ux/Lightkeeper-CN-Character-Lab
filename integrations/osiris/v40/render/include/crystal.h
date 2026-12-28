// Rows 252 and 255 lie after the 68 animated 3x4 matrices.
static float c12_smooth(float a,float b,float t){
    float u=fminf(1.f,fmaxf(0.f,(t-a)/(b-a)));
    return u*u*(3.f-2.f*u);
}
static void c12_place(float *pose,float seconds){
    float t=fmodf(seconds,12.f);
    float formed=c12_smooth(3.19f,4.17f,t);
    // Latest possible spark is gone by 6.91 + .64*(.95-1/3) + .145 + .79*1.2.
    if(formed<.001f||t>=8.42f)return;
    const float *w=pose+32+12*27;
    const float anchor[3]={-.409f,1.121f,-.351f};
    float *p=pose+1008;
    for(int i=0;i<3;++i){
        const float *r=w+4*i;
        p[i]=r[0]*anchor[0]+r[1]*anchor[1]+r[2]*anchor[2]+r[3];
    }
    p[0]+=.020f*formed;
    p[1]+=.118f+formed*(.064f+.009f*sinf(4.1f*t));
    p[2]+=.025f;
    // Detach the cloud at the last stable point of the hand path. Dissipation
    // affects each shard independently. The master mesh never scales down.
    float release=c12_smooth(7.14f,7.58f,t);
    p[0]+=(.372f-p[0])*release;
    p[1]+=(1.627f-p[1])*release;
    p[2]+=(.475f-p[2])*release;
    p[3]=formed;
    p[4]=t>=6.68f?1.f:0.f;
}
