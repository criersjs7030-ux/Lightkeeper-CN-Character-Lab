#pragma once
/* Keep one palm direction relative to the camera while taking aim. Preserve
   current arm translation and skin weights. Nothing from the camera matrix
   or from any prior frame's bones is written back into the live palette. */
typedef struct { unsigned origin; c16v f,s; bool valid; } H19Basis;
static c16v h19_view(c16v a,c16v x,c16v y,c16v z){
    return (c16v){c16dot(a,x),c16dot(a,y),c16dot(a,z)};
}
static c16v h19_local(c16v a,c16v x,c16v y,c16v z){
    return c16add(c16mul(x,a.x),c16add(c16mul(y,a.y),c16mul(z,a.z)));
}
static void h19_settle(H19Basis *ref,float *p,unsigned origin,unsigned elapsed,float visual){
    if(elapsed<402 || visual<290.95f || visual>=446.f)return;
    const unsigned char hand[]={27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64};
    c16v x=c16norm(c16dir(p,0)),y=c16norm(c16dir(p,4)),z=c16norm(c16dir(p,12));
    if(fabsf(c16dot(x,y))>.005f || fabsf(c16dot(x,z))>.005f || fabsf(c16dot(y,z))>.005f)return;
    const c16v wrist=c16joint(p,27,(c16v){-.39177196f,1.15587144f,-.29186952f});
    c16v a=c16joint(p,27,p17_bind[0][0]),b=c16joint(p,27,p17_bind[3][0]);
    c16v f=c16norm(c16sub(c16mul(c16add(a,b),.5f),wrist));
    c16v n=c16norm(c16cross(f,c16sub(a,b))),s=c16cross(n,f);
    if(!(c16dot(s,s)>.995f))return;
    if(!ref->valid || ref->origin!=origin){
        ref->valid=true;ref->origin=origin;
        ref->f=h19_view(f,x,y,z); ref->s=h19_view(s,x,y,z);
        return;
    }
    c16v goal=c16norm(h19_local(ref->f,x,y,z));
    c16v right=c16norm(h19_local(ref->s,x,y,z));
    float w=c16smooth(((float)elapsed-402.f)/125.f)*(1.f-c16smooth((visual-291.f)/155.f));
    c16v axis=c16cross(f,goal);
    float angle=atan2f(sqrtf(c16dot(axis,axis)),c16dot(f,goal));
    c16turn(p,hand,16,wrist,axis,w*inside20(angle,-.32f,.32f,.11f));
    a=c16joint(p,27,p17_bind[0][0]);b=c16joint(p,27,p17_bind[3][0]);
    f=c16norm(c16sub(c16mul(c16add(a,b),.5f),wrist));
    s=c16cross(c16norm(c16cross(f,c16sub(a,b))),f);
    float twist=atan2f(c16dot(f,c16cross(s,right)),c16dot(s,right));
    c16turn(p,hand,16,wrist,f,w*inside20(twist,-.32f,.32f,.11f));
}
