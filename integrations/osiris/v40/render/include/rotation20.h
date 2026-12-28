#pragma once
// Rotation keys for the grip and wrist. Interpolate each joint in its
// parent's frame. A distal finger can rotate almost 180 degrees in world
// space as a result of much smaller rotations at four different pivots.
// Interpolating the accumulated rows would collapse the intermediate basis.
typedef struct R20Quat {float w,x,y,z;} R20Quat;
typedef struct R20Skin {
    R20Quat a,b,blend;
    c16v lengths;
    float parity;
} R20Skin;
static R20Quat r20norm(R20Quat a){
    float n=1.f/sqrtf(fmaxf(a.w*a.w+a.x*a.x+a.y*a.y+a.z*a.z,1.e-16f));
    return (R20Quat){a.w*n,a.x*n,a.y*n,a.z*n};
}
static R20Quat r20inv(R20Quat a){return (R20Quat){a.w,-a.x,-a.y,-a.z};}
static R20Quat r20mul(R20Quat a,R20Quat b){
    return (R20Quat){
        a.w*b.w-a.x*b.x-a.y*b.y-a.z*b.z,
        a.w*b.x+a.x*b.w+a.y*b.z-a.z*b.y,
        a.w*b.y-a.x*b.z+a.y*b.w+a.z*b.x,
        a.w*b.z+a.x*b.y-a.y*b.x+a.z*b.w};
}
static R20Quat r20rotation(c16v x,c16v y,c16v z){
    R20Quat q;
    float diag=x.x+y.y+z.z;
    if(diag>0.f)q=(R20Quat){1.f+diag,z.y-y.z,x.z-z.x,y.x-x.y};
    else if(x.x>=y.y && x.x>=z.z)
        q=(R20Quat){z.y-y.z,1.f+x.x-y.y-z.z,x.y+y.x,z.x+x.z};
    else if(y.y>=z.z)q=(R20Quat){x.z-z.x,x.y+y.x,1.f+y.y-z.z-x.x,y.z+z.y};
    else q=(R20Quat){y.x-x.y,x.z+z.x,y.z+z.y,1.f+z.z-x.x-y.y};
    return r20norm(q);
}
static R20Quat r20mix(R20Quat a,R20Quat b,float t){
    float d=a.w*b.w+a.x*b.x+a.y*b.y+a.z*b.z;
    float sign=d<0.f?-1.f:1.f;
    d=fabsf(d);
    float u=1.f-t,v=t;
    if(d<.9985f){
        float theta=acosf(d),den=1.f/sqrtf(1.f-d*d);
        u=sinf((1.f-t)*theta)*den;
        v=sinf(t*theta)*den;
    }
    v*=sign;
    return r20norm((R20Quat){u*a.w+v*b.w,u*a.x+v*b.x,u*a.y+v*b.y,u*a.z+v*b.z});
}
static bool r20basis(const float *m,R20Quat *q,c16v *scale,float *parity){
    c16v x=g20xyz(m),y=g20xyz(m+4),z=g20xyz(m+8);
    float a=c16dot(x,x),b=c16dot(y,y),c=c16dot(z,z);
    if(!(a>1.e-12f && b>1.e-12f && c>1.e-12f))return false;
    *scale=(c16v){sqrtf(a),sqrtf(b),sqrtf(c)};
    x=c16mul(x,1.f/scale->x);y=c16mul(y,1.f/scale->y);z=c16mul(z,1.f/scale->z);
    float handed=c16dot(c16cross(x,y),z);
    if(!(fabsf(handed)>.996f))return false;
    *parity=handed<0.f?-1.f:1.f;
    x.z*=*parity;y.z*=*parity;z.z*=*parity;
    *q=r20rotation(x,y,z);
    return true;
}
static void r20axes(const R20Skin *s,c16v *out){
    R20Quat q=s->blend;float x=q.x,y=q.y,z=q.z,w=q.w;
    out[0]=c16mul((c16v){1-2*(y*y+z*z),2*(x*y-z*w),s->parity*2*(x*z+y*w)},s->lengths.x);
    out[1]=c16mul((c16v){2*(x*y+z*w),1-2*(x*x+z*z),s->parity*2*(y*z-x*w)},s->lengths.y);
    out[2]=c16mul((c16v){2*(x*z-y*w),2*(y*z+x*w),s->parity*(1-2*(x*x+y*y))},s->lengths.z);
}
static int r20parent(int i){return i==1?0:i<4?1:((i-4)%3==0?3:i-1);}
static bool r20skeleton(R20Skin *keys,const float *a,const float *b,float t){
    for(int i=0;i<19;i++){
        int offset=32+12*g20arm[i];R20Skin *s=keys+i;
        c16v la,lb;float reflect;
        if(!r20basis(a+offset,&s->a,&la,&s->parity) ||
           !r20basis(b+offset,&s->b,&lb,&reflect) || s->parity!=reflect)return false;
        s->lengths=g20lerp(la,lb,t);
        if(i==0)s->blend=r20mix(s->a,s->b,t);
        else{
            R20Skin *p=keys+r20parent(i);
            R20Quat ca=r20mul(r20inv(p->a),s->a),cb=r20mul(r20inv(p->b),s->b);
            s->blend=r20norm(r20mul(p->blend,r20mix(ca,cb,t)));
        }
    }
    return true;
}
