#version 450
layout(location=0)in vec3 pos;
layout(location=1)in vec3 norm;
layout(location=2)in vec2 uv;
layout(location=3)in uvec4 joints;
layout(location=4)in uvec4 joints2;
layout(location=5)in vec4 weights;
layout(location=6)in vec4 weights2;
layout(location=7)in vec4 tint;
layout(location=0)out vec2 vUV;
layout(location=1)out vec3 vNormal;
layout(location=2)out vec3 vView;
layout(location=3)out vec4 vTint;
layout(location=4)flat out int vMode;
layout(location=5)out vec4 vLocal;
layout(set=0,binding=0,std430)readonly buffer Poses { vec4 rows[]; };
#include "../presentation/feather.glsl"

#include "../presentation/crystal.vert.glsl"

void main(){
    int b=(gl_InstanceIndex & 127)*256;
    float seconds=rows[b+255].x;
    int activeMode=int(rows[b+7].w);
    vec4 lamp=activeMode==1?rows[b+252]:vec4(0.);
    float lightGain=1.-smoothstep(7.05,8.21,mod(seconds,12.));
    lampEye=vec4(rows[b+7].xyz-pointToWorld(b,lamp.xyz),lamp.w*lightGain);
    if(gl_InstanceIndex>=128){drawGem(b,lamp,mod(seconds,12.));return;}
    vec4 x=vec4(0),y=x,z=x;
    for(int i=0;i<8;i++){
        float w=i<4?weights[i]:weights2[i-4];
        if(w<0.001)continue;
        int id=int(i<4?joints[i]:joints2[i-4])*3+b+8;
        x+=rows[id]*w;y+=rows[id+1]*w;z+=rows[id+2]*w;
    }
    vec4 p=vec4(pos,1);
    vec3 bindNormal=norm;
    if(activeMode!=2)featherMotion(p,bindNormal,seconds,activeMode);
    // Ease only the free part of the coat in the relaxed overview pose.
    // Smooth at the back seam, open the front edges and leave the belt fixed.
    if(tint.a>1.5 && rows[b+7].w==1.){
        float drop=clamp((.94-pos.y)/.81,0.,1.);
        float flare=drop*drop*(2.-drop);
        float slope=-drop*(4.-3.*drop)/.81;
        float width=sqrt(pos.x*pos.x+.0049);
        float spread=.108*pos.x/width;
        p.x+=flare*spread;
        p.z+=flare*.15*pos.z;
        bindNormal.x/=1.+flare*.108*.0049/(width*width*width);
        bindNormal.z/=1.+flare*.15;
        bindNormal.y-=slope*(spread*bindNormal.x+.15*pos.z*bindNormal.z);
    }
    vec4 obj=vec4(dot(x,p),dot(y,p),dot(z,p),1);
    vec3 n=normalize(vec3(dot(x.xyz,bindNormal),dot(y.xyz,bindNormal),dot(z.xyz,bindNormal)));
    vec4 world=vec4(dot(rows[b+4],obj),dot(rows[b+5],obj),dot(rows[b+6],obj),1);
    gl_Position=vec4(dot(rows[b],world),-dot(rows[b+1],world),dot(rows[b+2],world),dot(rows[b+3],world));
    vNormal=normalize(vec3(dot(rows[b+4].xyz,n),dot(rows[b+5].xyz,n),dot(rows[b+6].xyz,n)));
    vView=rows[b+7].xyz-world.xyz;
    vTint=tint;vUV=uv;vMode=int(rows[b+7].w);
    vLocal=vec4(pos,rows[b+255].x);
}
