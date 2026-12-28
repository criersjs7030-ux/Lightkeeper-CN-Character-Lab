#version 450
layout(location=0)in vec2 vUV;
layout(location=1)in vec3 vNormal;
layout(location=2)in vec3 vView;
layout(location=3)in vec4 vTint;
layout(location=4)flat in int vMode;
layout(location=5)in vec4 vLocal;
layout(location=7)flat in int studioPart;
layout(location=8)in vec2 visibility20;
layout(location=0)out vec4 co0;
layout(location=1)out vec4 co1;
layout(location=2)out vec4 co2;
layout(location=3)out vec4 co3;
layout(location=4)out vec4 co4;
// All three views sample the same 8192 source. The extra column and row
// per tile keep all four bilinear taps in a single bound region.
layout(set=0,binding=1,std430)readonly buffer TexA{uint a8[];};
layout(set=0,binding=2,std430)readonly buffer TexB{uint b8[];};
layout(set=0,binding=3,std430)readonly buffer TexC{uint c8[];};
const int nKey=87376, splitB=3*nKey+29000*1089,splitC=splitB+29000*1089;
vec4 bilerp8(vec2 uv,int layer,int lod){
    int n=8192>>lod, tiles=n>>5;
    // Sum of the (256>>i)^2 pages preceding this mip.
    int head=(4*(65536-tiles*tiles))/3;
    vec2 xy=clamp(uv*float(n)-.5,vec2(0.),vec2(float(n)-1.));
    ivec2 coord=ivec2(xy);
    int cell=layer*nKey+head+(coord.y>>5)*tiles+(coord.x>>5);
    int j=int(a8[cell])+(coord.y&31)*33+(coord.x&31);
    uvec4 taps;
    if(j<splitB)taps=uvec4(a8[j],a8[j+1],a8[j+33],a8[j+34]);
    else if(j<splitC){j-=splitB;taps=uvec4(b8[j],b8[j+1],b8[j+33],b8[j+34]);}
    else{j-=splitC;taps=uvec4(c8[j],c8[j+1],c8[j+33],c8[j+34]);}
    vec2 f=fract(xy);
    return mix(mix(unpackUnorm4x8(taps.x),unpackUnorm4x8(taps.y),f.x),
               mix(unpackUnorm4x8(taps.z),unpackUnorm4x8(taps.w),f.x),f.y);
}
vec4 map8(int layer,float lod,vec2 axis){
    int i=int(lod);
    vec4 x=bilerp8(vUV-axis,layer,i);
    if(dot(axis,axis)>0.)x=.5*(x+bilerp8(vUV+axis,layer,i));
    if(lod-float(i)<.02 || i>=6)return x;
    return mix(x,bilerp8(vUV,layer,i+1),fract(lod));
}

layout(location=6) flat in vec4 lampEye;
// Render into the same HDR and auxiliary targets as the character.
void shadeGem(){
    vec3 v=normalize(vView);
    vec3 n=normalize(vNormal);
    if(dot(v,n)<0.)n=-n;
    float t=vLocal.w;
    float facet=vTint.w;
    vec3 bc=vTint.xyz;
    float s=max(.01,lampEye.w);
    vec3 rgb;
    if(facet>6.5){
        float life=vUV.x;
        if(life<=0.||life>=1.)discard;
        rgb=mix(vec3(.16,1.35,3.45),vec3(4.4,6.,7.4),facet-7.)*sin(3.14159265*life);
    }else if(facet>4.){
        rgb=mix(vec3(.23,1.7,3.6),vec3(3.,5.,7.),facet-5.)*s;
    }else{
        // Internal triangular reflection, prism veins and a white-hot inner caustic.
        vec3 pix=bc/max(fwidth(bc),vec3(.00001));
        float bevel=1.-smoothstep(.12,1.42,min(pix.x,min(pix.y,pix.z)));
        float e=min(bc.x,min(bc.y,bc.z));
        float inner=1.-smoothstep(.002,.018,abs(e-.072));
        float glint=pow(clamp(1.-abs(dot(n,v)),0.,1.),2.);
        float grad=smoothstep(.0,.83,bc.x);
        float offset=.12*sin(2.06*t+facet);
        float wave=bc.x+.19*bc.y-.07*bc.z+offset;
        float core=exp(-18.*pow(abs(wave-.46),2.));
        float flare=exp(-24.*abs(wave-.58));
        float sweep=exp(-120.*abs(wave-.426+.33*sin(2.36*t)));
        vec3 cyan=mix(vec3(.11,1.45,2.54),vec3(1.31,2.79,4.18),grad);
        float signFace=dot(n,normalize(vec3(-.63,.44,.62)));
        cyan*=.60+.59*max(0.,signFace);
        rgb=cyan+vec3(1.78,1.89,1.78)*core*(.68+e)+vec3(2.2,2.4,2.8)*flare;
        rgb+=vec3(.66,1.7,2.)*(.45*inner+glint);
        rgb+=vec3(3.84,4.7,4.9)*(bevel+.64*sweep);
        rgb*=.88+.12*cos(t*4.9);
        rgb*=.48+.52*s;
        // The full-size facets become loose, briefly catch the light, then
        // erode into dust. Their colour and coverage are independent of scale.
        float age=vUV.x;
        vec3 fine=vLocal.xyz;
        vec3 px=fine/max(fwidth(fine),vec3(.0001));
        float crack=1.-smoothstep(.1,.94,min(px.x,min(px.y,px.z)));
        float flash=smoothstep(-.24,-.04,age)*(1.-smoothstep(.0,.28,age));
        float peel=smoothstep(-.10,.14,age);
        rgb=mix(rgb,vec3(.06,.77,1.72)*(.50+vUV.y)+vec3(.29,.54,.75)*glint,peel);
        rgb+=crack*(vec3(2.2,4.2,5.6)*flash+vec3(.5,1.4,2.5)*peel);
        if(age>.17){
            float noise=fract(52.982*fract(dot(floor(gl_FragCoord.xy),vec2(.06711,.00583))));
            float dissolve=smoothstep(.17,1.,age);
            if(dissolve>.38*noise+.62*dot(fine,vec3(.09,.91,.37)))discard;
            rgb*=1.-.66*dissolve;
        }
    }
    co0=vec4(rgb,1.);
    co1=vec4(n*.5+.5,.5);
    co2=vec4(clamp(pow(max(vec3(0.),rgb*.73),vec3(.45)),0.,1.),.5);
    co3=vec4(.05,.52,.5,.05);co4=vec4(gl_FragCoord.z);
}
vec3 crystalReflection(vec3 n,vec3 v){
    // vView and lampEye are both camera-relative. Their difference is the light vector.
    vec3 toLamp=vView-lampEye.xyz;
    float d2=max(.0001,dot(toLamp,toLamp));
    vec3 l=toLamp*inversesqrt(d2);
    float pp=lampEye.w*lampEye.w*(1.-smoothstep(.075,.37,d2))/(1.+65.*d2);
    float facing=max(dot(n,l),0.);
    float gloss=pow(max(0.,dot(n,normalize(l+v))),22.);
    return pp*(vec3(.104,.616,1.32)*(.15+1.69*facing)+vec3(.46,1.23,1.89)*gloss);
}

void shadeWing20(){
    float x=vUV.x,y=vUV.y;
    float kind=vTint.w;
    vec3 view=normalize(vView);
    vec3 n=cross(dFdx(vView),dFdy(vView));
    n=length(n)>.000000001?normalize(n):normalize(vNormal);
    if(dot(n,view)<0.)n=-n;
    float align=max(0.,dot(n,view));
    float beat=vLocal.w;
    float wave=sin(beat*3.4-x*9.+vTint.x*5.);
    vec3 flame=vec3(2.6,.078,.011);
    vec3 ember=vec3(.71,.009,.005);
    vec3 sun=vec3(4.8,1.46,.134);
    vec3 core=vec3(6.5,3.77,1.32);
    vec3 rgb;
    if(kind>6.5){
        // QV. A white solar core with a moving amber photosphere. Both the
        // core and arcs are shaded in the volume's own coordinates.
        vec3 p=vLocal.xyz;
        float a=beat*.44;
        if(kind<7.5){
            n=normalize(vNormal);
            align=max(0.,dot(n,view));
            float ca=cos(a),sa=sin(a);
            p.xz=mat2(ca,-sa,sa,ca)*p.xz;
            float vein=sin(p.x*11.+p.y*7.+1.8*sin(7.*p.z+a))+
                       .54*sin(p.z*18.-p.y*10.-a*2.+sin(5.*p.x));
            float ridge=1.-smoothstep(.05,.40+min(.28,fwidth(vein)),abs(vein));
            float hot=.21+.64*align+.13*vein;
            rgb=mix(vec3(1.47,.044,.006),vec3(5.81,1.57,.16),smoothstep(.21,.84,hot));
            rgb+=vec3(2.69,3.31,1.94)*smoothstep(.65,1.00,hot);
            rgb+=vec3(1.55,1.54,.61)*ridge;
            rgb+=vec3(1.5,.22,.029)*pow(1.-align,2.);
        }else{
            float flow=.5+.5*cos(x*17.+beat*1.64+vTint.x*2.);
            float plasma=.51+.44*y+.10*flow;
            rgb=mix(vec3(2.6,.093,.006),vec3(5.5,1.91,.13),smoothstep(.06,.93,plasma));
            rgb+=vec3(1.68,1.97,1.11)*pow(max(0.,flow*y),3.);
        }
    }else if(kind>2.5){
        float a=abs(y);
        float rim=1.-smoothstep(.0,.15,1.-a);
        float shaft=1.-smoothstep(.016,.071+min(.1,fwidth(y)),a);
        float barb=.5+.5*sin(51.*x-8.*a+1.9*wave+8.*vTint.x);
        float inner=pow(1.-clamp(a,0.,1.),1.42);
        float glow=(.33+.42*inner-.31*x+.087*wave+.11*barb);
        float hot=kind==4.?.33:kind==5.?.46:kind==6.?-.17:.0;
        glow+=hot+.21*vTint.x;
        rgb=mix(ember,flame,smoothstep(-.24,.52,glow));
        rgb=mix(rgb,sun,smoothstep(.39,1.14,glow));
        rgb+=mix(sun,core,.45)*(.33*rim+.73*shaft*(1.-.71*x)+.10*barb*inner);
        // Each filament is on this vane only. No detached spark or tail sample.
        rgb*=.62+.29*align+.14*wave;
    }else{
        float head=smoothstep(-.10,.33,vLocal.z);
        float eye=1.-smoothstep(.004,.024,length((abs(vLocal.xyz)-vec3(.081,.201,.364))*vec3(1.,1.,.88)));
        float crest=pow(1.-abs(cos(y*2.*3.14159)),4.);
        float plumes=smoothstep(.24,.81,.5+.49*sin(x*29.+cos(44.*y)));
        float heat=clamp(.16+.46*head+.23*crest+.16*plumes-.24*(1.-align),0.,1.);
        rgb=mix(ember,sun,heat)+vec3(.85,.17,.018)*head;
        rgb+=vec3(1.6,1.2,.42)*pow(crest,3.)*pow(align,2.);
        rgb+=vec3(.96,.44,.07)*(.75+.25*wave)*(1.-align);
        if(kind>1.5)rgb=mix(sun,core,.11);
        if(kind>.5&&kind<1.5)rgb=mix(rgb,vec3(.98,1.86,4.8),eye);
    }
    if(kind<6.5){
        // Existing phoenix fragments only. Move a little sunlight from the
        // shoulder along each feather. No alpha dilation or emissive shell.
        float band=1.-smoothstep(.016,.196,abs(x-.14-.67*vTint.z));
        float central=kind>2.5?1.-smoothstep(.07,.92,abs(y)):1.;
        float shoulder=kind>2.5?1.-.67*x:1.;
        float energy=(.12+.19*central+.15*band)*shoulder;
        rgb+=vec3(.72,.81,.32)*energy*(.91+.09*wave);
    }
    rgb*=.93+.048*min(3.,vTint.y-1.);
    co0=vec4(rgb,1.);
    co1=vec4(n*.5+.5,.5);
    co2=vec4(clamp(pow(max(vec3(.0001),rgb*.53),vec3(.48)),0.,1.),.5);
    co3=vec4(.05,.48,.51,.06);
    co4=vec4(gl_FragCoord.z);
}

float bell22(float x,float width){
    float r=x/width;
    return exp(-r*r);
}
float line22(float x,float width,float pixel){
    float w=sqrt(width*width+.23*pixel*pixel);
    return bell22(x,w)*(width/w);
}
float fade22(float x,float a,float b,float c,float d){
    return smoothstep(a,b,x)*(1.-smoothstep(c,d,x));
}

// Only the delayed pose receives this material. Use real cutouts and normals
// with sparse screen-door transparency, so solid geometry still occludes it.
void glass40(vec3 albedo){
    float t=lampEye.x, strike=1.-smoothstep(.02,.27,lampEye.y);
    vec3 n=normalize(vNormal), eye=normalize(vView);
    float rim=pow(1.-abs(dot(n,eye)),2.);
    float y=vLocal.y, sweep=dot(vLocal.xyz,vec3(.17,1.,-.14));
    float cell=fract(52.982*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
    vec3 blocks=floor(vLocal.xyz*vec3(45.,28.,45.));
    float fleck=fract(sin(dot(blocks,vec3(4.899,78.233,19.637)))*4378.54);
    float ts=clamp(t/.28,0.,1.);
    float front=mix(-.24,2.32,ts), tail=mix(-.29,2.32,smoothstep(3.66,4.,t));
    float d=min(front-sweep,sweep-tail)+.17*(fleck-.5);
    if(d<0. || cell>.91+.08*rim+.05*strike)discard;
    float edge=1.-smoothstep(.01,.095,d);
    float clock=fract(sweep*.71-t*.68);
    float flash=1.-smoothstep(.004,.024,abs(clock-.57));
    float veil=smoothstep(.32,.59,clock)*(1.-smoothstep(.59,.65,clock));
    float face=clamp(.43+.56*dot(n,normalize(vec3(.3,1.,-.21))),0.,1.);
    float luma=clamp(dot(albedo,vec3(.37,.52,.11)),0.,1.);
    float thread=smoothstep(.034,.115,albedo.r-albedo.b)*smoothstep(.29,.57,luma);
    vec3 base=mix(vec3(.045,.032,.054),vec3(.67,.37,.13),.52*face+.48*luma);
    vec3 halo=vec3(2.18,1.52,.51);
    vec3 gold=vec3(2.72,1.51,.52);
    vec3 rgb=base*(.77+.34*veil+strike*.66)+halo*(.89*rim+.09*veil+.042*strike);
    rgb+=gold*(thread*(.4+.38*rim)+.78*edge+.14*flash);
    rgb+=vec3(1.18,1.32,1.47)*rim*rim*(.56+.74*strike);
    co0=vec4(rgb,1.);
    co1=vec4(n*.5+.5,.5);
    co2=vec4(clamp(pow(rgb*.61,vec3(.5)),0.,1.),.5);
    co3=vec4(.05,.36,.5,.04);
    co4=vec4(gl_FragCoord.z);
}
// Coverage for a curved filament with an analytic pixel footprint.
float filament40(float d,float radius,float aa){
    return 1.-smoothstep(max(0.,radius-.48*aa),radius+.55*aa,abs(d));
}
void glyph40(){
    float cell=fract(52.982*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
    float coverage=vTint.a;
    vec3 rgb=vTint.rgb;
    const vec3 bronze=vec3(.55,.079,.004);
    const vec3 honey=vec3(1.94,.546,.026);
    const vec3 sun=vec3(3.1,1.17,.093);
    const vec3 core=vec3(4.1,2.57,.7);
    float u=vUV.x, v=vUV.y;
    if(studioPart==1){
        float h=vLocal.x,travel=vLocal.z;
        float p=abs(h), a=1.-p*p;
        float tip=1.-smoothstep(.92,1.,p);
        float aa=clamp(fwidth(v),.006,.27);
        // A bevel, a white-gold cutting edge and a fine amber spine.
        float pulse=.5+.5*sin(11.*p-8.*travel+.65*vLocal.w);
        float front=.49-.32*p*p;
        float crest=front-.116-.015*sin(h*16.+travel*4.);
        float feather=.11*sin(7.*p+travel*3.)+.039*sin(19.*p-travel*5.);
        float back=front-(.42+.083*pulse+.055*feather)*(1.-.66*p*p*p);
        float band=smoothstep(back-aa*.47,back+aa*.47,v)*
                   (1.-smoothstep(front-aa*.46,front+aa*.46,v));
        float inner=clamp((v-back)/max(.01,front-back),0.,1.);
        float edge=filament40(v-crest,.055+.018*pulse,aa);
        float spine=filament40(v-front,.029,aa);
        float chase=exp(-65.*pow(abs(p-.88*travel),2.));
        rgb=mix(bronze,honey,smoothstep(.0,.43,inner));
        rgb=mix(rgb,sun,smoothstep(.35,.86,inner));
        rgb=mix(rgb,core,edge*(.78+.22*chase))+sun*(.49*spine+.24*chase);
        float mask=max(band,spine);
        // Gold filaments bend towards the tips like the barbs of a feather.
        // Vary the spacing and length without adding adjacent flat blades.
        float f=p+.006*sin(h*19.4+travel*6.)+.014*travel;
        float trail=back-(.27+.055*feather)*a;
        float glint=filament40(v-trail,.027+.016*a,aa);
        float trail2=back-(.53+.15*feather)*a;
        float split=filament40(v-trail2,.017+.012*pulse,aa)*smoothstep(.10,.34,p);
        float aft=max(0.,back-v);
        float quill=f- .18*aft-.08*aft*aft;
        float tooth=abs(fract(quill*11.+.5)-.5);
        float barb=(1.-smoothstep(.04,.23,tooth))*
              (1.-smoothstep(.035,.52*a*(.8+.15*sin(quill*21.))+.045,aft));
        barb*=smoothstep(.12,.36,p)*(1.-smoothstep(.76,.94,p));
        if(v<back){
            float strands=max(glint,max(.94*split,.84*barb));
            rgb=mix(honey,core,.49*glint+.27*barb+.19*chase);
            rgb*=.73+.24*pulse+.24*glint;
            mask=max(mask,strands);
        }
        // A very thin detached glint at the convex edge; keep the tips sharp.
        float lip=filament40(v-front-.11*a,.016,aa)*smoothstep(.25,.76,pulse);
        if(v>front+aa*.35)rgb=mix(honey,sun,lip);
        coverage*=max(mask,lip)*tip;
    }else if(studioPart==2){
        float line=1.-smoothstep(.06,1.,abs(v));
        rgb=mix(honey,rgb,.39+.61*line)*(1.-.52*u);
        coverage*=1.-smoothstep(.49,1.01,abs(v)+.2*u);
    }else if(studioPart==3){
        // The tracer has no opaque disc or ring, just a golden moving pulse.
        float x=abs(v);
        float pulse=exp(-48.*pow(abs(u-1.18*vLocal.x),2.));
        float ridge=1.-smoothstep(.06,.45,x);
        rgb=mix(honey,sun,1.-smoothstep(.28,.89,x));
        rgb=mix(rgb,core,ridge*(.59+.34*pulse))*(1.+.25*pulse);
        coverage*=1.-smoothstep(.61,.995,x);
    }else if(studioPart==4){
        rgb=mix(bronze,sun,1.-smoothstep(.56,1.,abs(v)));
    }else rgb*=1.-.28*abs(v);
    if(coverage<=cell)discard;
    co0=vec4(rgb,1.);
    co1=vec4(normalize(vView)*.5+.5,.5);
    co2=vec4(clamp(pow(max(rgb*.69,vec3(.0001)),vec3(.5)),0.,1.),.5);
    co3=vec4(.05,.38,.5,.04);
    co4=vec4(gl_FragCoord.z);
}

void main(){
    if(vMode==40){glyph40();return;}
    if(vMode==4){shadeWing20();return;}
    if(vMode==5){
        vec3 N=normalize(vNormal),V=normalize(vView);
        if(dot(N,V)<0.)N=-N;
        vec3 L=normalize(vec3(-.53,.57,.68));
        vec3 Fill=normalize(vec3(.58,.08,.52));
        int k=int(vTint.a+.5);
        vec3 base=pow(max(vTint.rgb,vec3(0.)),vec3(2.12));
        // Aged brass has a softer red channel than bright, unoxidised gold.
        if(k==0)base=vec3(.078,.061,.071);
        if(k==1)base=vec3(.072,.075,.089);
        if(k==2)base=vec3(.048,.058,.078);
        if(k==3)base=vec3(.092,.098,.119);
        if(k==4)base=vec3(.130,.061,.057);
        if(k==5)base=vec3(.195,.086,.077);
        if(k==6)base=vec3(.355,.302,.219);
        if(k==7)base=vec3(.518,.451,.342);
        if(k==8)base=vec3(.123,.093,.069);
        if(k==9)base=vec3(.350,.279,.168);
        if(k==10)base=vec3(.524,.420,.277);
        if(k==11)base=vec3(.174,.140,.103);
        if(k==12)base=vec3(.022,.026,.031);
        if(k==13)base=vec3(.50,.295,.105);
        float rough=clamp(vUV.x,.17,1.),metal=clamp(vUV.y,0.,1.);
        float gloss=pow(max(dot(normalize(L+V),N),0.),mix(80.,16.,rough));
        float spark=pow(max(dot(normalize(Fill+V),N),0.),mix(56.,10.,rough));
        float rim=pow(1.-clamp(dot(N,V),0.,1.),3.);
        vec3 lit=base*(.51+.40*max(dot(N,L),0.)+.10*max(dot(N,Fill),0.));
        lit+=mix(vec3(.037),base,metal)*(.26*gloss+.19*spark+rim*.15);
        lit+=vec3(.13,.15,.19)*rim*(.22+.21*metal);
        if(k==13)lit+=vec3(.31,.11,.026);
        if(k==14)lit+=vec3(.48,.36,.18);
// Subtle wheat-gold illumination with a celestial dial. This is
        // original ornament, not recovered text or an imported icon.
        if ((k==6 || k==7) && vLocal.z>0.) {
            vec2 uv21=vLocal.xy*vec2(1./.052,1./.071);
            vec2 dial21=vec2(uv21.x,(uv21.y-.145)*1.36);
            float r21=length(dial21);
            float aa21=clamp(fwidth(r21),.012,.115);
            float phi21=atan(dial21.y,dial21.x+.00001);
            float rings21=min(abs(r21-.52),abs(r21-.46));
            float arc21=1.-smoothstep(.012,.012+aa21,rings21);
            float ray21=smoothstep(.74,.98,cos(phi21*12.+vLocal.w));
            ray21*=smoothstep(.175,.24,r21)*(1.-smoothstep(.315,.40,r21));
            float dot21=1.-smoothstep(.12,.12+aa21,r21);
            float edge21=abs(max(abs(uv21.x)-.76,abs(uv21.y)-.82));
            float ink21=max(max(arc21,ray21),1.-smoothstep(.010,.010+aa21,edge21));
            float active21=smoothstep(.13,1.24,vLocal.z);
            float text21=(1.-smoothstep(.20,.70,abs(uv21.x)))*step(uv21.y,-.41)*step(-.68,uv21.y);
            text21*=smoothstep(.39,.98,sin(uv21.y*70.+vLocal.w));
            vec3 parchment21=vec3(.50,.384,.229)*(.62+.35*max(0.,dot(N,L)));
            vec3 paper21=mix(parchment21,vec3(.135,.075,.030),max(ink21,.47*text21));
            paper21+=vec3(.46,.252,.058)*dot21;
            lit=mix(lit,paper21,active21);
        }

        co0=vec4(2.12*lit,1.);
        co1=vec4(N*.5+.5,.5);
        co2=vec4(clamp(pow(max(vec3(0.),lit),vec3(.48)),0.,1.),.5);
        co3=vec4(.05,rough,.5,.05);co4=vec4(gl_FragCoord.z);
        return;
    }

    if(vMode==3){shadeGem();return;}
    vec3 dx=-dFdx(vView),dy=-dFdy(vView);
    vec2 u=dFdx(vUV),v=dFdy(vUV);
    float major=max(length(u),length(v)),minor=min(length(u),length(v));
    float footprint=2048.*major;
    bool stretch8=major>minor*1.6 && major*8192.>1.3;
    vec2 axis8=stretch8?.23*(dot(u,u)>dot(v,v)?u:v):vec2(0.);
    float texels=8192.*(stretch8?max(major*.58,minor):major);
    float lod8=clamp(log2(max(1.,texels))-(vMode==2?.67:.32),0.,6.);
    // Each feather is only about 104 texels across. Most of its regular
    // filaments are 1 to 4 texels wide and alias in both colour and normal.
    // Use the existing mips to remove the highest spatial frequencies.
    const float plumeWeightD=0.74;
    float plumeD=0.;
    if(vMode==1 && studioPart==3 && vUV.x<.495) {
        float headD=smoothstep(1.51,1.77,vLocal.y);
        plumeD=(.36+.64*headD)*plumeWeightD;
        float minimumD=mix(1.08,1.90,headD)*plumeWeightD;
        float biasD=.27*plumeD*(1.-smoothstep(2.47,4.2,lod8));
        lod8=max(minimumD,lod8+biasD);
    }
    // Strand cards occupy a few hundred atlas texels. Filter at least
    // one mip to control temporal shimmer of solitary white hairs.
    if(vMode<=1 && studioPart==3 && vUV.x>.5 && vLocal.z<-.105 &&
            vLocal.y>1.725 && vLocal.y<1.791 && abs(vLocal.x)<.069)
        lod8=max(lod8,vUV.x>.58?1.31:.86);
    vec4 albedo=map8(0,lod8,axis8);
    float cutEdge=min(1.,fwidth(albedo.a));
    // Backing against a wall can put the third-person camera inside the
    // collar during the cast. Fade only this actor's near field, retaining
    // the first-person arms and the studio full-body and closeup cameras.
    if(vMode<=0 && gl_FragCoord.w>1.48){
        float depth=1./gl_FragCoord.w;
        float visible=smoothstep(.37,.67,depth);
        float cell=fract(52.9827*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
        if(visible<=cell)discard;
    }
    // Separate alpha cutouts for the feathers (1) and the split coat tails (2).
    if(vTint.a>0.5&&albedo.a<(vTint.a>1.5?0.50:0.39))discard;
    if(vMode<=1 && studioPart==3 && vTint.a>.5 && vTint.a<1.5){
        float u0=vUV.x<.407?.372651:(vUV.x<.456?.435305:.46711);
        float width=vUV.x<.407?.01279:(vUV.x<.456?.012866:.01249);
        float start=vUV.x<.407?.18529:(vUV.x<.456?.20842:.09605);
        float end=vUV.x<.407?.250413:(vUV.x<.456?.25049:.25071);
        float across=(vUV.x-u0)/width;
        float along=(vUV.y-start)/(end-start);
        if(across>-.025 && across<1.025 && along>.45 && along<1.02){
            // Round the blunt quad ends. Small oblique breaks follow the barbs.
            float wing=clamp(abs(2.*across-1.),0.,1.);
            float barb=fract(along*14.-wing*.69);
            float split=.054*pow(max(0.,1.-abs(barb-.49)*4.),3.);
            float drop=(.137*wing*wing+.023*wing+split*wing);
            if(along>1.-drop || wing>1.-smoothstep(.61,.97,along)*.107)discard;
        }
    }
    if(vMode==-40){glass40(albedo.rgb);return;}
// Do not use the former wrist glow mask. The monochrome islands
    // encode a pattern, which now modulates a passive dark enamel inlay.
    vec4 emissionAO=map8(2,lod8,vec2(0.));
    vec4 detailMap=map8(1,lod8,axis8);
    vec3 glow=emissionAO.rgb;
    bool wrist=studioPart==1;
    vec3 tint=vTint.rgb;
    if(wrist){
        float engraving=smoothstep(.035,.96,albedo.r);
        albedo.rgb=mix(vec3(.103,.122,.146),vec3(.40,.436,.45),engraving);
        tint=vec3(1.);
        glow=vec3(0.);
    }
    vec3 N=normalize(vNormal),V=normalize(vView);
    if(dot(V,N)<0)N=-N;
    if(vMode==2 || (wrist && vMode!=1)){
        vec3 t0=cross(dy,N),t1=cross(N,dx);
        vec3 T=t0*u.x+t1*v.x, Y=-(t0*u.y+t1*v.y);
        float norm=inversesqrt(max(1.e-22,max(dot(T,T),dot(Y,Y))));
        vec2 rg=(detailMap.rg*2.-1.)*detailMap.a;
        float amt=wrist?.28:(studioPart==2?.54:.71);
        amt*=(1.-smoothstep(.99,1.31,dot(rg,rg)))/(1.+.10*footprint);
        N=normalize(N+norm*amt*(T*rg.x+Y*rg.y));
    }

    vec3 forward=normalize(vec3(V.x,0.,V.z));
    vec3 R=vec3(forward.z,0.,-forward.x);
    vec3 L=normalize(forward*.52+R*.86+vec3(0.,.87,0.));
    vec3 B=normalize(-forward*.36-R*.75+vec3(0.,.47,0.));
    vec3 base=pow(albedo.rgb,vec3(2.12))*tint;
    float sun=max(dot(N,L),0.);
    float rim=pow(1.-clamp(dot(N,V),0.,1.),3.);
    float gold=smoothstep(.045,.22,base.r-base.b)*smoothstep(.085,.40,base.g);
    float halfDot=max(dot(N,normalize(L+V)),0.);
    vec3 shine=mix(vec3(.029)*pow(halfDot,20.),vec3(1.55,1.43,1.02)*pow(halfDot,38.),gold);
    vec3 edge=(.26+base)*vec3(.19,.25,.335)*max(dot(B,N),0.)*(.42+rim*1.78);
    shine+=vec3(.64,.58,.37)*gold*pow(rim,1.6)*(.28+.72*sun);
    vec3 light=base*(vec3(.305,.335,.395)+sun*vec3(.87,.84,.77))*mix(1.,.295,gold)+shine+edge+vec3(.026,.029,.036)*rim;
    vec3 A=albedo.rgb*sqrt(tint);
    bool studio=vMode==1;
    // Give black fibres a dark diffuse response and separate directional sheen.
    // Preserve burgundy inserts, gold trim and the passive enamel panels.
    float grey=dot(albedo.rgb,vec3(.22,.66,.12));
    bool feather=vTint.a>.5 && vTint.a<1.5;
    float cloth=feather?1.:(1.-smoothstep(.018,.076,albedo.r-albedo.b))*
                           (1.-smoothstep(.34,.52,grey))*(vTint.a>1.5?1.:.78);
    if(vMode<=0 && !wrist && cloth>.001){
        vec3 t0=cross(dy,N),t1=cross(N,dx);
        vec3 T=t0*u.x+t1*v.x;
        vec3 H=-(t0*u.y+t1*v.y); // the atlas has a top-left origin
        float invLen=inversesqrt(max(1.e-24,max(dot(T,T),dot(H,H))));
        vec2 bump=detailMap.rg*2.-1.;
        float detail=(feather?.38:.30)/(1.+.105*2048.*max(length(u),length(v)));
        vec3 Ns=normalize(N+detail*(T*bump.x+H*bump.y)*invLen);
        float nv=clamp(dot(Ns,V),0.,1.);
        float sheen=pow(1.-nv,3.);
        float grain=smoothstep(.075,.42,grey);
        vec3 black=vec3(.64,.79,1.)*pow(grey,2.5)*(.087+.155*sun);
        vec3 refl=reflect(-V,Ns);
        // A high, narrow softbox picks up overlapping feathers. A second,
        // vertical source runs down the curved cloth without whitening it.
        float top=pow(max(0.,dot(Ns,normalize(V+L))),feather?49.:70.);
        float side=pow(max(0.,dot(normalize(vec3(refl.x,.38*refl.y,refl.z)),normalize(-R+.06*forward))),19.);
        float fringe=pow(max(0.,dot(Ns,B)),3.)*(.07+1.6*sheen);
        vec3 sheenColor=mix(vec3(.49,.64,.89),vec3(.79,.89,1.),nv);
        vec3 glint=sheenColor*(top*.265+side*(feather?.097:.075)+fringe*.31+.041*sheen);
        if(feather){
            // Cool overhead rim on the top-facing barbs and the thin vanes.
            float crown=pow(max(0.,dot(Ns,normalize(-.22*forward+.34*R+vec3(0.,1.,0.)))),3.);
            float grazing=pow(1.-nv,2.)*max(0.,.35+.65*Ns.y);
            glint+=vec3(.49,.71,1.)*(.052*crown+.064*grazing+.022*cutEdge);
        }else if(vTint.a>1.5){
            vec3 soft=normalize(vec3(refl.x,.5*refl.y,refl.z));
            float fold=pow(max(0.,dot(soft,normalize(.86*R+.50*forward))),30.);
            glint+=vec3(.50,.67,.94)*.029*fold;
        }
        vec3 raven=black+glint*(.34+1.08*grain);
        light=mix(light,raven,cloth);
        A=mix(A,vec3(.65,.81,1.)*grey*.39,cloth);
        N=normalize(mix(N,Ns,cloth));
    }
// Keep the dark cloth readable independently of a bright ground plane.
    // The hero's wrist inlays are handled below; FP aim and hands are exempt.
    if(vMode<=0 && !wrist){
        vec3 cool21=vec3(.39,.60,.91);
        vec3 warm21=vec3(1.,.53,.20);
        float upper21=smoothstep(1.22,1.72,vLocal.y);
        float face21=smoothstep(1.53,1.77,vLocal.y);
        float rear21=smoothstep(-.07,.18,vLocal.z);
        float fringe21=pow(max(0.,dot(N,B)),2.)*(.15+.85*rim);
        vec3 high21=normalize(forward*.15+R*.15+vec3(0.,1.,0.));
        float top21=max(0.,dot(N,high21));
        if(feather){
            float plume21=smoothstep(.077,.345,grey);
            float tip21=smoothstep(.15,.38,length((vLocal.xyz-vec3(0.,1.55,.005))*vec3(1.,.65,1.)));
            float satin21=pow(max(0.,dot(N,normalize(V+high21))),13.);
            vec3 vane21=cool21*(.014+.034*top21+.105*satin21+.10*fringe21+.038*cutEdge);
            light+=vane21*(.46+.57*plume21+.53*face21)*(.58+.39*tip21);
            A+=cool21*(.041+.092*satin21+.04*tip21+.035*cutEdge)*(.55+.53*plume21);
        }else if(studioPart==0){
            float shadow21=smoothstep(1.21,1.32,vLocal.y)*(1.-smoothstep(1.50,1.61,vLocal.y));
            shadow21*=smoothstep(.08,.35,grey)*(1.-smoothstep(.075,.23,albedo.r-albedo.b));
            light*=mix(vec3(1.),vec3(.29,.41,.61),shadow21);
            A*=1.-.29*shadow21;
            float seat21=smoothstep(1.14,1.35,vLocal.y)*(1.-smoothstep(1.43,1.61,vLocal.y));
            light+=cloth*cool21*(.007+.015*top21*top21+.046*fringe21);
            light+=warm21*(.013*seat21+.008*upper21)*(1.-rear21)*sun;
            float seal21=smoothstep(.035,.091,albedo.g-albedo.b)
                        *smoothstep(1.60,1.65,vLocal.y)*(1.-smoothstep(1.70,1.735,vLocal.y))
                        *(1.-smoothstep(.07,.108,abs(vLocal.x)))*(1.-smoothstep(-.15,-.09,vLocal.z));
            light+=vec3(.16,.105,.039)*seal21*(.43+.47*sun);
            if(vTint.a>1.5){
                float ridge21=smoothstep(.012,.071,albedo.r-albedo.b)*smoothstep(.216,.43,grey);
                vec3 reflected21=reflect(-V,N);
                float line21=pow(max(0.,dot(normalize(vec3(reflected21.x,.31*reflected21.y,reflected21.z)),normalize(-.81*R+.37*forward))),28.);
                light+=cool21*(.011+.037*line21)+vec3(1.,.72,.38)*ridge21*(.075+.198*line21);
                A+=cool21*(.024+.066*line21);
            }
        }else if(studioPart==2 && vLocal.y>1.38){
            // Trim stays reflective in open shade.
            vec3 gleam21=reflect(-V,N);
            float streak21=pow(max(0.,dot(normalize(vec3(gleam21.x,.37*gleam21.y,gleam21.z)),normalize(-R+.41*forward))),17.);
            float sky21=pow(top21,6.);
            light+=vec3(.91,.69,.33)*(.028+.19*sky21+.14*fringe21)+vec3(.73,.80,.94)*.40*streak21;
        }else if(studioPart==5){
            float spot21=length(vec2(abs(vLocal.x)-.031,vLocal.y-1.736));
            light+=vec3(.071,.123,.203)*(1.-smoothstep(.0004,.0045,spot21));
        }
    }
// Native preview camera. Background and UI remain the client's own.
if(studio) {
    vec3 keyDir=normalize(vec3(.77,.92,.58));
    vec3 fillDir=normalize(vec3(-.86,.22,.34));
    vec3 kicker=normalize(vec3(.78,.56,-.66));
    vec3 warmEdge=normalize(vec3(-.92,.18,-.42));
    float y=vLocal.y, x=.0848-vView.x;
    float right=smoothstep(-.32,.29,x);
    float top=smoothstep(1.17,1.69,y);
    float under=1.-smoothstep(.05,.86,y);
    float shoulder=smoothstep(1.24,1.54,y);
    float metal=studioPart==2?1.0:gold;
    float eye=studioPart==5?1.:0.;
    bool skin=studioPart==4;
    // At the menu's scale the original triangular islands are large
    // enough to resolve the normal map. Rebuild a handed derivative frame.
    vec3 s0=cross(dy,N),s1=cross(N,dx);
    vec3 tu=s0*u.x+s1*v.x, tv=-(s0*u.y+s1*v.y);
    float invLength=inversesqrt(max(1.e-20,max(dot(tu,tu),dot(tv,tv))));

    vec2 b=(detailMap.rg*2.-1.)*detailMap.a;
    b*=1.-.36*plumeD;
    float valid=1.-smoothstep(1.,1.45,dot(b,b));
    float normalAmt=mix(.43,.68,metal);
    if(feather)normalAmt=.38;
    if(skin)normalAmt=.33;
    if(eye>.5)normalAmt=.04;
    N=normalize(N+invLength*normalAmt*valid*(tu*b.x+tv*b.y)/(1.+.15*footprint));
    float nv=clamp(dot(N,V),0.,1.);
    float fr=pow(1.-nv,3.);
    float nl=max(.0,dot(N,keyDir));
    float nf=max(.0,dot(N,fillDir));
    float nr=max(.0,dot(N,kicker));
    float nl2=max(.0,dot(N,warmEdge));
    float nk=max(0.,dot(N,normalize(V+keyDir)));
    float nb=max(0.,dot(N,normalize(V+fillDir)));
    vec3 refl=reflect(-V,N);
    vec3 sky=vec3(.74,.84,1.);
    vec3 key=vec3(1.06,.99,.88);
    vec3 cold=vec3(.67,.83,1.13);
    vec3 amber=vec3(1.,.56,.31);
    vec3 fill=vec3(.82,.75,.88);
    float bounce=(.14+.76*under)*(.34+.66*max(-N.y,0.));
    float ceiling=max(0.,N.y);
    float floorEdge=smoothstep(.005,.085,y);
    float contact=clamp(visibility20.x,.12,1.);
    float rawAO=smoothstep(.09,.965,contact);
    float passive=mix(skin?.72:(feather?.56:.53),1.,rawAO);
    float direct=clamp(visibility20.y,.43,1.);
    float heights=.73+.27*smoothstep(1.02,1.73,y);
    float hero=smoothstep(1.46,1.78,y);
    float frame=clamp((vView.y+.12)*.8,-1.,1.);
    vec3 hemi=mix(vec3(.33,.234,.18),sky*.64,.5+.5*N.y);
    vec3 irr=hemi*.75+key*(.10+1.46*nl)+fill*(.057+.46*nf)+cold*(nr*.83)+amber*(.79*nl2+.72*bounce);
    irr*=vec3(.996,.99,1.056)*heights;
    irr+=cold*(.21+.75*nl)*hero;
    vec3 softRim=cold*nr*(.59+.79*right)+amber*nl2*(1.03-.5*right);
    float seam=clamp(nl2+nr,0.,1.);
    vec3 clothLight=base*irr*mix(.61,.92,top);
    float dyelight=.35+.65*smoothstep(.055,.38,grey);
    vec3 sheen=(cold*pow(nk,41.)*.112+fill*pow(nb,34.)*.052)*dyelight;
    float edgeSheen=.012+.088*fr+.043*seam*seam;
    clothLight+=sheen+softRim*edgeSheen+sky*.009*fr;
    clothLight+=mix(amber,vec3(1.,.70,.41),.55)*under*(.018*fr+.011*seam+.0026);
    clothLight+=vec3(.003,.004,.007)*(.5+ceiling);
    if(feather) {
        // Dark, layered vanes. A cool softbox and warm rear strip separate
        // their overlaps without raising the diffuse black of the entire cape.
        float barb=.36+.64*smoothstep(.05,.29,grey);
        float face=pow(max(0.,dot(N,normalize(vec3(-.16,.84,.49)))),5.);
        vec3 vane=base*vec3(.73,.88,1.05)*(.56+.62*nl+.32*nf);
        vane+=barb*(cold*(.105*pow(nk,23.)+.036*face+.045*nr*nr)
             +vec3(.97,.639,.50)*(.069*pow(nb,26.)+.039*nl2*nl2));
        vane+=softRim*(.016+.114*fr+.034*cutEdge)*(.51+.70*shoulder);
        vane+=sky*(.006*ceiling+.006*fr);
        // Let grazing highlights trace the feather tips even on near-black backgrounds.
        float span=smoothstep(.17,.34,length((vLocal.xyz-vec3(0.,1.55,.005))*vec3(1.,.65,1.)));
        float sheen16=pow(max(dot(N,normalize(vec3(.37,.82,.54))),0.),6.);
        vane+=barb*(.42+.58*span)*(cold*(.037*sheen16+.019*ceiling+.038*nr)
                 +vec3(.94,.63,.43)*(.031*nl2+.035*pow(nb,12.)));
        vane+=vec3(.40,.64,.94)*span*(.013+.047*fr);
        float crest=smoothstep(1.47,1.78,y);
        vec3 az=normalize(vec3(.25,.82,.6));
        // Cool satin at the overlapping tips, a more saturated base in shadow.
        vane*=vec3(.74,.81,.96)*(.89+.25*crest);
        vane+=vec3(.51,.73,1.)*pow(max(0.,dot(N,az)),8.)*(.057+.136*crest);
        vane+=vec3(1.,.52,.26)*pow(nl2,2.2)*(.058+.043*span);
        vane+=vec3(.43,.72,.96)*pow(nr,4.)*(.077+.043*fr);
        clothLight=mix(clothLight,vane,.94);
    }
    // Polished gold has dark reflections between two differently shaped lights.
    float strip=pow(max(0.,dot(normalize(vec3(refl.x,refl.y*.50,refl.z)),
                     normalize(vec3(.87,.19,.51)))),34.);
    float band=exp(-36.*abs(refl.y-.46))*(.22+.78*right);
    vec3 spec=key*(pow(nk,69.)*2.28+pow(nk,14.)*.28)
             +fill*(pow(nb,45.)*.46)+cold*strip*.96+key*band*.60;
    vec3 alloy=mix(vec3(.85,.86,.92),vec3(1.,.742,.356),
                smoothstep(.008,.19,albedo.r-albedo.b));
    vec3 polished=base*irr*.23+alloy*(.023+.087*ceiling+.035*nl+.041*nf);
    polished+=spec*mix(alloy,vec3(1.),.46);
    polished+=(.064+.52*fr)*alloy*(softRim+key*.096);
    polished+=alloy*amber*bounce*.055;
    // Let the gold read as brushed metal; avoid a white clipped forearm.
    float glint20=pow(max(0.,dot(refl,normalize(vec3(.72,.56,.50)))),22.);
    polished=polished*(.88+.18*hero)+alloy*(glint20*.31+hero*(.042+.09*nr));
    polished/=1.+max(vec3(0.),polished-.36)*.40;
    if(skin){
        // Preserve the original eye highlights and the fine wrinkles in the brow.
        float front=.22+.78*nv;
        clothLight=base*(irr+vec3(.96,.62,.39)*front)*1.21
                 +vec3(.074,.048,.038)*(pow(nk,24.)+.28*pow(nb,18.))
                 +softRim*(.028+.12*fr);
        clothLight*=mix(.61,.91,smoothstep(1.67,1.73,y))+.12*nf;
        metal=0.;
    }
    light=mix(clothLight,polished,metal);
    // Warm bounce from the floor and cold grazes on the darkest folds.
    if(studioPart==0){
        float almostBlack=1.-smoothstep(.17,.46,grey);
        float visor=1.-smoothstep(.09,.17,abs(vLocal.x));
        visor*=smoothstep(1.52,1.63,y)*(1.-smoothstep(1.73,1.77,y))*(1.-smoothstep(-.10,-.035,vLocal.z));
        light+=vec3(.031,.019,.015)*visor*(.22+.78*nl)*almostBlack;
        light+=under*almostBlack*(vec3(.012,.008,.005)*(.35+nf+nl2)+cold*(.011*nl+.033*fr));
    }
// Broad blue skylight, a narrow warm side, and a dark studio flag.
    // Filter fine highlights as the camera retreats. Existing UV gradients
    // are available before alpha cutout, so no new texture fetch is needed.
    float footprint21=clamp(footprint*.29,0.,1.);
    float fine21=1.-footprint21;
    float back21=smoothstep(-.12,.15,vLocal.z);
    float side21=smoothstep(.075,.29,abs(vLocal.x));
    float head21=smoothstep(1.57,1.77,y);
    float crest21=1.-smoothstep(1.78,1.94,y);
    float staticShade21=(1.-smoothstep(.10,.165,abs(vLocal.x)))*smoothstep(1.51,1.68,y)
                        *(1.-smoothstep(-.095,-.022,vLocal.z));
    float arch21=1.704+.022*smoothstep(.006,.043,abs(vLocal.x));
    float beakShade21=staticShade21*smoothstep(arch21-.035,arch21+.042,y);
    float upper21=smoothstep(1.14,1.48,y);
    float chamfer21=clamp(length(b)*valid*.94,0.,1.);
    if(eye<.5 && !skin && !wrist){
        // Thin raised barbs catch the cold light along each individual shaft.
        // Direction comes from the user mesh, not the screen or world up.
        if(feather){
            vec3 T21=tv*inversesqrt(max(1.e-19,dot(tv,tv)));
            vec3 ask21=normalize(vec3(.65,.92,.06)+V);
            vec3 askL21=normalize(vec3(-1.,.32,.02)+V);
            float tangent21=dot(T21,ask21);
            float broad21=exp(-9.*tangent21*tangent21)*pow(max(0.,dot(N,ask21)),4.);
            float silk21=exp(-34.*tangent21*tangent21)*pow(max(0.,dot(N,ask21)),10.);
            float wane21=dot(T21,askL21);
            float burnish21=exp(-13.*wane21*wane21)*pow(max(0.,dot(N,askL21)),6.);
            float vane21=smoothstep(.096,.345,grey);
            float collar21=1.-smoothstep(1.63,1.79,y);
            float span21=smoothstep(.155,.42,length((vLocal.xyz-vec3(0.,1.55,.005))*vec3(1.,.65,1.)));
            vec3 blue21=mix(vec3(.39,.62,.94),vec3(.64,.79,1.),vane21);
            vec3 copper21=vec3(1.,.415,.21);
            vec3 gloss21=blue21*(.13*broad21+.22*silk21*(.6+.4*fine21))
                       +copper21*(.072*burnish21);
            float ruffle21=.50+.47*vane21+.28*chamfer21;
            // Taper the broad wash near the roots. Isolate the hood's high
            // silvery highlights from the deep indigo feather bases.
            vec3 tone21=vec3(.58,.68,.82)*(.85+.40*vane21+.18*span21);
            light*=mix(tone21,vec3(.83,.96,1.12),head21);
            light+=gloss21*ruffle21*(.66+.48*head21);
            light+=blue21*(.041+.118*head21)*pow(.68*ceiling+.32*nr,2.6)*ruffle21;
            light+=.12*copper21*collar21*pow(nl2,3.)*span21*(.32+.68*fr);
            light+=softRim*(.047*cutEdge+.052*fr)*(.34+span21);
            A*=mix(vec3(.69,.80,.92),vec3(.98,1.03,1.10),head21);
        }else if(studioPart==0){
            // The woven shoulder underlay is occluded by the fixed collar.
            // Retain the original red lining, maroon scarf and metallic trim.
            float shoulder21=smoothstep(1.21,1.32,y)*(1.-smoothstep(1.50,1.61,y));
            float shadow21=shoulder21*(.43+.57*side21)*smoothstep(.08,.31,grey)
                           *(1.-smoothstep(.075,.23,albedo.r-albedo.b));
            light*=mix(vec3(1.),vec3(.129,.185,.324),shadow21);
            A*=mix(vec3(1.),vec3(.35,.41,.54),shadow21);
            // Silk ties and leather receive a narrow vertical light across
            // raised folds only. Deepest folds retain their warm dark colour.
            float dye21=smoothstep(.004,.082,albedo.r-albedo.b);
            float black21=1.-smoothstep(.195,.42,grey);
            float leather21=(1.-dye21)*black21;
            float scarf21=dye21*black21*(1.-smoothstep(1.64,1.77,y))*upper21;
            float mask21=dye21*staticShade21*crest21;
            float along21=pow(max(0.,dot(normalize(vec3(refl.x,.37*refl.y,refl.z)),normalize(vec3(.76,.15,.65)))),18.);
            float soft21=pow(max(dot(N,normalize(V+vec3(.23,1.12,.07))),0.),17.);
            vec3 fibre21=cold*(.044*along21+.038*fr+.056*soft21)
                        +amber*pow(max(dot(N,normalize(V+vec3(-1.21,.24,.08))),0.),21.)*.046;
            light*=mix(vec3(1.),vec3(.59,.67,.83),leather21*.71);
            light+=leather21*fibre21*(.56+.61*chamfer21);
            light*=mix(vec3(1.),vec3(.95,.79,.91),scarf21);
            light+=scarf21*(vec3(.065,.018,.022)*soft21+.037*softRim*fr);
            light*=1.-.52*mask21;
            light+=mask21*(vec3(.054,.021,.016)*pow(nk,9.)+.024*sky*fr);
            float sigil21=mask21*smoothstep(.034,.090,albedo.g-albedo.b);
            light+=sigil21*vec3(.145,.108,.047)*(.54+.49*nl);
            if(vTint.a>1.5){
                // Side panels have their own vertical satin reflection and
                // gold chevrons. Use their authored dye as the material mask.
                float welt21=smoothstep(.017,.092,albedo.r-albedo.b)*smoothstep(.22,.46,grey);
                float band21=pow(max(dot(N,normalize(V+vec3(-.88,.64,.03))),0.),24.);
                float fabric21=.68+.56*smoothstep(.17,.34,grey);
                light+=vec3(.44,.64,.97)*(.048*band21+.014*nr*nr)*fabric21;
                light+=vec3(1.,.705,.31)*welt21*(.038+.20*along21+.18*band21+.092*nl);
                A*=mix(vec3(1.),vec3(.78,.85,.98),leather21);
            }
        }
        if(metal>.004){
            // A satin conductor: two elongated softboxes, cool sky, low gold
            // horizon and negative reflection form independent highlights.
            // Scratches and engraving in the source normal soften the lobes.
            float face21=smoothstep(1.58,1.76,y)*(1.-smoothstep(1.91,1.97,y));
            float collar21=upper21*(1.-smoothstep(1.58,1.73,y));
            float brass21=.12+.88*smoothstep(.012,.15,albedo.r-albedo.b);
            float bevel21=clamp(.62*chamfer21+.38*(1.-rawAO),0.,1.);
            float rough21=clamp(.345+.173*bevel21+.108*footprint21-.052*face21,.28,.63);
            float hot21=(.93-.2*rough21)*(.52+.45*face21+.095*collar21);
            // Tilted softbox facing the left temple.
            vec3 qa21=normalize(vec3(-.81,.63,.49));
            vec3 qb21=normalize(vec3(.81,.49,.48));
            vec3 ra21=normalize(vec3(.49,0.,.81));
            vec3 rb21=normalize(vec3(-.48,0.,.81));
            float ax21=dot(refl,ra21),ay21=dot(refl,cross(qa21,ra21));
            float bx21=dot(refl,rb21),by21=dot(refl,cross(qb21,rb21));
            float blur21=1./(rough21*rough21);
            float a21=exp(-blur21*(ax21*ax21*2.85+ay21*ay21*.39))*smoothstep(.09,.58,dot(refl,qa21));
            float b21=exp(-blur21*(bx21*bx21*8.2+by21*by21*.23))*smoothstep(.18,.71,dot(refl,qb21));
            float bend21=refl.y-.18;
            float horizon21=exp(-blur21*bend21*bend21*2.4);
            float crown21=smoothstep(.04,.90,refl.y);
            float deep21=smoothstep(-.69,-.29,refl.y);
            vec3 ore21=mix(vec3(.71,.75,.84),vec3(1.,.707,.302),brass21);
            vec3 diffuse21=base*(.045+.092*nl+.05*nf+.061*ceiling);
            vec3 env21=ore21*(.038+.065*deep21+.17*crown21);
            env21+=ore21*vec3(.82,.49,.35)*(.079*(1.-deep21));
            env21+=mix(ore21,vec3(1.),.26)*horizon21*(.088+.119*face21);
            vec3 gleam21=a21*mix(ore21,vec3(1.,.78,.56),.36)*1.58
                        +b21*mix(ore21,vec3(.9,.98,1.),.67)*2.63;
            gleam21+=pow(nk,32.*blur21*.44)*mix(ore21,vec3(1.),.54)*2.11;
            gleam21+=ore21*(.39*pow(nb,32.)+.17*fr);
            vec3 conductor21=diffuse21+env21*(.62+.53*face21+.27*collar21)
                      +gleam21*hot21+softRim*(.16+.61*fr)*mix(ore21,vec3(1.),.35);
            float engraved21=mix(.54,1.,smoothstep(.18,.68,grey));
            conductor21*=engraved21*(.82+.18*rawAO);
            conductor21*=vec3(.88,.925,1.)*(1.-.21*collar21+.12*face21);
            // A reflected vertical flag runs over the broad beak as the
            // player rotates, retaining the engraved surfaces below it.
            float flag21=dot(refl,normalize(vec3(-.31,-.31,.924)));
            conductor21*=1.-.47*face21*smoothstep(.74,.995,flag21);
            // Do not bleach the gloves or give the wrist a new light source.
            light=mix(light,conductor21,metal*min(.91,.74+.19*face21+.105*collar21));
            A=mix(A,A*(.56+.27*crown21)+ore21*(.20*a21+.26*b21+.13*fr),metal*.90);
        }
    }else if(skin){
        // Recessed face below the beak and cloth cowl. The eyes retain soft sky
        // glints while the forehead no longer competes with the helmet.
        light*=mix(vec3(.86,.87,.91),vec3(.28,.36,.465),beakShade21);
        light+=vec3(.004,.010,.022)*staticShade21*nl;
        A*=1.-.24*beakShade21;
    }
    if(eye<.5){
        light*=passive*direct*mix(.75,1.07,heights);
        light+=hero*softRim*vec3(.051,.075,.115)*(.20+.8*fr);
        light+=under*vec3(.018,.026,.036)*pow(nr,3.);
    }
    // studio-finish-21d
    if (eye>.5) {
        glow=vec3(0.);
    }else if (skin) {
        // A neutral bounce below the brow. Fade the cyan on grey eyebrow
        // hairs without bleaching the skin texture or flattening the lids.
        float browD=smoothstep(1.741,1.747,y)*(1.-smoothstep(1.753,1.770,y));
        float centerD=1.-smoothstep(.046,.067,abs(vLocal.x));
        float orbitD=centerD*(1.-smoothstep(-.119,-.087,vLocal.z));
        float hairD=browD*orbitD*(1.-smoothstep(.014,.072,albedo.r-albedo.b));
        vec3 neutralD=vec3(1.03,.97,.95)*dot(light,vec3(.27,.61,.12));
        light=mix(light,neutralD,hairD*.79);
        float cheekD=smoothstep(1.717,1.729,y)*(1.-smoothstep(1.734,1.743,y));
        light+=orbitD*cheekD*vec3(.019,.012,.008)*(.42+.58*nv);
        light+=base*orbitD*(1.-hairD)*vec3(.169,.149,.136)*(.27+.73*nf);
    }else if (studioPart==0 && y>1.51 && y<1.761) {
        // The emblem and cloth share the same atlas tile. The dye difference
        // follows the actual woven mark, including its perspective and folds.
        float wrapD=staticShade21*(1.-smoothstep(1.708,1.736,y));
        float patchD=wrapD*smoothstep(.016,.076,albedo.g-albedo.b)
                       *smoothstep(.048,.132,albedo.r-albedo.b);
        float scarfD=wrapD*smoothstep(.02,.075,albedo.r-albedo.b);
        float yarnD=clamp(valid*(.73*b.y-.42*b.x),-.53,.53);
        float grazingD=pow(max(dot(N,normalize(V+vec3(-.87,.45,.43))),0.),17.);
        float scatterD=.24+.46*nl+.25*nf+.44*fr;
        vec3 roseD=vec3(.028,.014,.016)*scatterD+sky*(.018*grazingD+.007*nr);
        light+=scarfD*roseD*(.7+.3*rawAO);
        light*=1.+scarfD*(.11+.23*fine21)*yarnD;
        vec3 embroideryD=vec3(.193,.136,.063)*(.366+.88*nl+.33*nf)
                         +vec3(.23,.185,.13)*(.57*grazingD+.55*pow(nk,31.)+.119*pow(nf,3.));
        light=mix(light,embroideryD*(.93+.12*yarnD),.67*patchD);
    }
if(studioPart==0 && y<1.255 && !feather) {
        float panelD=vTint.a>1.5?1.:0.;
        // Include the belt and ties only where they share the coat's dye.
        float tiesD=smoothstep(.89,1.026,y)*(1.-smoothstep(1.136,1.255,y));
        float leatherD=max(panelD,tiesD)*(1.-smoothstep(.015,.075,albedo.r-albedo.b))
                       *(1.-smoothstep(.292,.421,grey));
        // Use only the already-filtered authored normal and grain. No
        // procedural noise or extra atlas taps when the model is distant.
        float poresD=clamp((grey-.224)*2.8+.33*valid*(b.x-.83*b.y),-.42,.42);
        float fibresD=.36+.64*fine21;
        float facetD=.64+.36*rawAO;
        float grainD=poresD*fibresD;
        light*=1.+leatherD*(grainD*.94-.087);
        A*=1.+leatherD*(.39*grainD-.035);
        // Vertical window to camera left, broad skylight on the fold tops.
        vec3 reflD=normalize(vec3(refl.x,refl.y*.32,refl.z));
        float stripD=pow(max(0.,dot(reflD,normalize(vec3(-.61,.069,.77)))),29.);
        float foldD=pow(max(dot(N,normalize(V+vec3(.31,.79,.41))),0.),15.);
        float wrapD=.37+.63*(1.-smoothstep(.68,1.151,y));
        float seamD=clamp(.39+1.27*grey+.41*grainD,.1,1.35);
        vec3 waxD=vec3(.59,.72,.89)*(.025*stripD+.016*foldD+.017*fr);
        waxD+=vec3(.67,.74,.84)*(.0023+.0046*nr+.0027*ceiling);
        light+=waxD*leatherD*facetD*seamD*wrapD;
        // Preserve the narrow authored seams, let just their raised threads
        // catch the cool studio source rather than shifting their hue.
        float trimD=panelD*smoothstep(.022,.092,albedo.r-albedo.b)*smoothstep(.24,.48,grey);
        light+=vec3(.088,.084,.079)*trimD*facetD*(.18*nl+.83*stripD+.42*foldD);
    }
// Occlude the actual underside of the shoes. No quad, ground decal,
    // screen-space oval or modification of the existing ground plane.
    if(studioPart==0 && y<.357 && vTint.a<.5) {
        float baseD=1.-smoothstep(.205,.357,y);
        float soleD=1.-smoothstep(.004,.038,y);
        float archD=smoothstep(.012,.056,y)*(1.-smoothstep(.062,.171,y));
        float broadD=pow(max(0.,dot(N,normalize(V+vec3(.31,.79,.47)))),17.);
        float creaseD=clamp(.56+1.61*grey+.28*b.x*valid,.17,1.05);
        vec3 leatherD=vec3(.98,.915,.875)*(.016*broadD+.0063*ceiling)
                     +vec3(.58,.75,.96)*(.012*fr+.0085*nr);
        light+=baseD*archD*leatherD*creaseD;
        light*=1.-baseD*soleD*(.46+.24*max(0.,-N.y));
        A*=1.-.32*baseD*soleD;
    }
    if(studioPart==3 && feather) {
        if(plumeD>.0) {
            // Restore broad relief along the shaft with a quiet top light.
            // Avoid painting parallel dark bands across the crown.
            float lowD=1.-smoothstep(.14,.305,grey);
            float highD=smoothstep(.27,.44,grey);
            float contrastD=1.+plumeD*(.21*lowD-.245*highD);
            light*=contrastD;
            A*=1.+.44*(contrastD-1.);
            float facingD=pow(max(0.,dot(N,normalize(vec3(-.39,.86,.44)))),4.);
            float polishedD=smoothstep(1.62,1.83,y)*(.46+.54*rawAO);
            light+=vec3(.54,.68,.86)*polishedD*(.009*ceiling+.025*facingD)*plumeWeightD;
        }else if(vUV.x>.498) {
            // Eyebrows and sideburns were flagged as silver feathers. This
            // is a separate, monochrome hair island on the same UV sheet.
            // Retain its alpha coverage, change its reflectance only.
            float fibreD=clamp(grey*2.89,.42,1.05);
            float hairD=.50+.41*nl+.38*nf+.35*nr;
            vec3 naturalD=vec3(.050,.044,.043)*fibreD*hairD;
            naturalD+=vec3(.61,.66,.73)*(.019*pow(nk,12.)+.013*nr+.014*fr);
            light=mix(light,naturalD,.86);
            A=mix(A,vec3(.216,.196,.19)*fibreD,.81);
        }
    }
    light*=mix(.62,1.,floorEdge);
    A*=mix(.83,1.,rawAO)*mix(.8,1.,direct);

}

if(wrist) {
        // Dark metal reflection. No constant light source and no white core.
        vec3 env=mix(vec3(.56,.56,.62),vec3(.85,.92,1.),clamp(.5+.5*N.y,0.,1.));
        float facing=max(0.,dot(N,L));
        float spec=pow(max(0.,dot(N,normalize(L+V))),36.);
        float border=pow(1.-clamp(dot(N,V),0.,1.),3.);
        light=base*env*(.33+.66*facing)+env*(.044*spec+.028*border);
        A=albedo.rgb;
        glow=vec3(0.);
    }else if(vMode==2) {
        float peak=pow(max(.0,dot(N,normalize(L+V))),34.);
        float side=pow(max(.0,dot(N,normalize(B+V))),21.);
        if(studioPart==2){
            vec3 alloy=mix(vec3(.65,.65,.71),vec3(.98,.702,.315),
                     smoothstep(.035,.23,albedo.r-albedo.b));
            vec3 metal=base*(.145+.32*sun)+alloy*(.046+.057*sun+.18*rim);
            metal+=mix(alloy,vec3(1.),.38)*(.56*peak+.12*side);
            light=mix(light,metal,.81);
        }else{
            // Soft highlights on the actual folds in the glove's normal map.
            float leather=1.-smoothstep(.22,.48,grey);
            float occl=mix(.74,1.,emissionAO.a);
            vec3 grain=base*vec3(.79,.89,1.04)*(.41+.8*sun);
            grain+=vec3(.69,.78,.93)*(.006+.036*peak+.026*side+.018*rim);
            float crossKey=clamp(dot(N,normalize(forward*.58-R*.62+vec3(0.,.66,0.))),0.,1.);
            vec3 softBox=normalize(V+normalize(forward*.12-R*.61+vec3(0.,.78,0.)));
            float strip=pow(clamp(dot(N,softBox),.0,1.),11.);
            float fiber=clamp(.78+1.75*grey,.78,1.30);
            grain+=vec3(.69,.79,.94)*fiber*(.007+.009*sun+.019*crossKey+.039*strip+.025*rim);
            grain+=vec3(1.,.9,.71)*(.026*peak+.022*sun*sun)*fiber;
            light=mix(light,grain*occl,leather*.89);
            vec3 reflected=mix(albedo.rgb*vec3(.78,.83,.89),pow(max(vec3(0.),grain),vec3(.465)),.4);
            A=mix(A,reflected,leather*.76);
        }
    }

    // The neutral face of the round medallion is in a separate metal
    // island from the enamel cuff. Neither may act as a light source.
    if(vMode!=2 && studioPart==2 && vLocal.y<1.355 && abs(vLocal.x)>.264){
        glow=vec3(0.);
        float dial21=1.-smoothstep(.005,.125,albedo.r-albedo.b);
        light*=mix(vec3(.96,.98,1.),vec3(.43,.52,.69),dial21);
        A*=1.-.32*dial21;
    }
    if(vMode<=1 && vLocal.y>1.725 && vLocal.y<1.791 && abs(vLocal.x)<.069 && vLocal.z<-.085 &&
       (studioPart==4 || studioPart==5 || (studioPart==3 && vUV.x>.5))){
        float x22=abs(vLocal.x)*1000.;
        float y22=(vLocal.y-1.735722)*1000.;
        float side22=sign(vLocal.x);
        float px22=clamp(min(length(dx),length(dy))*1000.,.035,7.);
        float close22=1.-smoothstep(.19,.94,px22);
        float mid22=1.-smoothstep(.42,2.11,px22);
        float aa22=.073+.41*px22;
        // The brow rises gradually, then falls away towards the temple.
        float arch22=10.21+3.8*smoothstep(14.,42.,x22)-4.62*smoothstep(42.,59.,x22)
                    +.29*sin(x22*.24+side22)+.22*side22;
        float height22=y22-arch22;
        float wide22=fade22(x22,7.2,16.,41.,58.);
        float facing22=max(dot(V,N),0.);
        if(studioPart==5){
            // Olive-brown pigment. Upper eyelid shades the globe. Colour is
            // carried by the cornea mesh, not a screen-space ornament.
            vec2 cornea22=vec2(x22-31.95,y22+.82);
            float d22=length(cornea22);
            float iris22=1.-smoothstep(5.97-aa22,5.97+aa22,d22);
            float limbus22=smoothstep(4.53-aa22,5.85+aa22,d22);
            float pupil22=1.-smoothstep(2.48-aa22,2.48+aa22,d22);
            float ring22=atan(cornea22.y,cornea22.x+.00001);
            float fibre22=sin(ring22*29.+.83*d22)*sin(ring22*48.-.54*d22);
            vec3 pigment22=mix(vec3(.109,.097,.073),vec3(.130,.101,.064),bell22(d22-3.22,1.42));
            pigment22*=.87+.28*close22*fibre22+.18*clamp(emissionAO.r,0.,1.);
            pigment22*=1.-.56*limbus22;
            pigment22=mix(pigment22,vec3(.0026,.0022,.0020),pupil22);
            float margin22=smoothstep(5.,12.6,d22);
            vec3 sclera22=mix(vec3(.167,.154,.144),vec3(.083,.051,.044),margin22);
            float shade22=.97-.67*smoothstep(-2.46,3.46,cornea22.y)-.077*margin22;
            vec3 colour22=mix(sclera22,pigment22,iris22)*shade22;
            float nasal22=1.-smoothstep(22.,27.5,x22);
            float outside22=smoothstep(38.,46.,x22);
            vec3 duct22=vec3(.091,.051,.043)*(.81+.14*sun);
            light=colour22*vec3(.86,.93,.98)*(.66+.38*facing22+.12*sun);
            light=mix(light,duct22,.76*nasal22);
            light*=1.-.26*outside22;
            vec2 catch22=vec2(side22*cornea22.x-1.58,cornea22.y-.82);
            float size22=.414+.36*px22;
            float spot22=exp(-dot(catch22,catch22)/(size22*size22))*.142/(size22*size22);
            float window22=pow(max(0.,dot(N,normalize(V+L))),124.);
            light+=vec3(.87,.97,1.)*(spot22*.92+.031*window22)*smoothstep(.11,.55,facing22);
            A=sqrt(colour22);
            glow=vec3(0.);
        }else if(studioPart==3 && vUV.x>.58 && vLocal.z<-.105 && y22>0.){
            // Break up hard card ends. Salt-and-pepper hair, silver along
            // individual strands and darker at the roots under the helmet.
            float s22=x22*.82+side22*.93;
            float noise22=sin(s22)*sin(s22*1.71+.23*y22);
            float tip22=1.-smoothstep(39.,58.,x22);
            float profile22=.95+1.62*wide22+noise22*.47;
            float ends22=fade22(x22,7.5,13.5,41.,56.);
            float range22=profile22-abs(height22);
            if(range22+albedo.a*1.91<.03 || x22<8. || x22>56.6)discard;
            // The grow direction turns gradually from upright at the nose
            // to a long, slightly sagging sweep across the outer third.
            float shaft22=height22+.11*sin(x22*.61+side22)
                         -.89*sin((x22-11.)*.20)*tip22-.047*x22;
            float hairs22=sin(shaft22*5.16+x22*.43+side22)*cos(shaft22*2.2-x22*.46);
            float layer22=sin(shaft22*2.92+.17*x22+sin(.46*x22+side22));
            float value22=clamp(1.22*(albedo.a-.24)+.43*grey,0.,1.);
            float greys22=clamp((.23+.37*value22+.044*noise22+.018*height22)*
                      (1.+.70*close22*hairs22+.26*mid22*layer22),0.,1.);
            float edge22=.19+.81*smoothstep(-1.2,1.32,range22);
            vec3 grey22=mix(vec3(.039,.028,.024),vec3(.391,.379,.357),greys22);
            vec3 strand22=grey22*(.18+.81*ends22)*(.34+.68*edge22)*(.76+.25*sun+.04*tip22);
            float alpha22=.48+.52*smoothstep(.39,.76,albedo.a);
            vec3 browBase22=vec3(.108,.081,.067)*(.87+.13*sun);
            strand22=mix(browBase22,strand22,alpha22);
            light=strand22;
            A=sqrt(strand22);
            glow=vec3(0.);
        }else if(studioPart==3 && vUV.x<.58 && vLocal.z<-.115 && y22<5.){
            // The short eyelash cards cast soft contact shade on the tear line.
            vec3 lash22=vec3(.043,.026,.021)*(.77+.77*(1.-albedo.a));
            float lashEnd22=1.-smoothstep(-7.5,-4.8,y22);
            float lashRoot22=1.-smoothstep(.47,.90,albedo.a);
            lash22=mix(lash22,vec3(.102,.061,.046),lashEnd22*.61+lashRoot22*.22);
            light=mix(light,lash22,.95);
            A=sqrt(light);
            glow=vec3(0.);
        }else if(studioPart==4){
            float gate22=fade22(y22,-10.,-5.4,31.,51.)*(1.-smoothstep(55.,68.,x22))
                        *(1.-smoothstep(-121.,-85.,vLocal.z*1000.));
            float f22=fade22(x22,12.,23.,41.,54.);
            float e22=x22-32.;
            float arc22=clamp(e22/15.,-1.,1.);
            float bow22=1.-arc22*arc22;
            float tilt22=1.33*arc22-.21*side22;
            float upper22=y22-1.79-3.88*bow22-tilt22;
            float bag22=y22+3.67+4.22*bow22-tilt22;
            float trough22=bag22+.75+1.47*bow22+.21*sin(x22*.34);
            // Fat pad below the orbital rim and paired lid creases.
            float crease22=f22*(.51*line22(upper22,.58,px22)+.41*line22(bag22,.53,px22)
                       +.29*line22(trough22,.46,px22));
            float pad22=f22*(.15*bell22(upper22+.88,.98)+.17*bell22(bag22-.97,1.06)
                       +.14*bell22(trough22+.98,1.19));
            float temple22=x22-44.2;
            vec4 fan22=y22-1.04+temple22*vec4(.009,.188,.379,.659)+.51*sin(vec4(.42,.31,.21,.34)*temple22+vec4(0.,1.,.2,2.)+side22*.32);
            float wrinkle22=0.;
            for(int j22=0;j22<4;j22++){
                float span22=fade22(temple22,.45,3.4,11.+.75*float(j22),19.-.89*float(j22));
                wrinkle22+=span22*(.71+.25*sin(.61*temple22+.73*float(j22)+side22))*(line22(fan22[j22],.44,px22)*.35-line22(fan22[j22]-.65,.63,px22)*.21);
            }
            // Paired corrugator folds and offset root crease.
            float a22=x22-3.24-.15*y22+.64*sin(.31*y22+side22*.77);
            float gather22=fade22(y22,4.,9.,20.,32.)*
                (.29*line22(a22,.71,px22)+.16*line22(a22-2.92,.54,px22)-.12*bell22(a22-1.54,1.07));
            float bridge22=1.-smoothstep(4.,13.,x22);
            float nasion22=y22-2.94-.030*x22*x22-.39*side22;
            float nose22=bridge22*(.28*line22(nasion22,.73,px22)+.20*line22(nasion22-2.63,.49,px22)
                       -.19*bell22(nasion22+1.06,1.01));
            float bone22=bell22(height22-3.85,5.94)*(.48+.52*wide22);
            float recess22=f22*bell22(upper22-1.22,3.35);
            float angle22=bell22(x22-10.2,4.24)*bell22(y22-8.,7.);
            float shadow22=1.-.31*recess22+.26*bone22+.28*angle22;
            float age22=clamp(1.-crease22+pad22-wrinkle22-gather22-nose22,.38,1.35);
            vec3 sepia22=mix(light,dot(light,vec3(.29,.56,.15))*vec3(1.36,1.01,.81),.57);
            sepia22+=vec3(.016,.010,.006)*(.44+bone22+.79*angle22);
            sepia22+=vec3(.013,.008,.006)*f22*bell22(bag22-.71,3.04);
            float hollow22=bell22(x22-16.,4.8)*bell22(y22+.4,5.2);
            float bridgeSide22=bell22(x22-7.,3.85)*bell22(y22+3.,6.2);
            float root22=bell22(x22-2.4,3.72)*bell22(y22-9.1,6.31);
            float lower22=f22*bell22(bag22-1.63,1.14);
            float orbitalLight22=1.-hollow22*.31+.16*angle22-.19*bridgeSide22+.15*root22;
            sepia22*=shadow22*mix(1.,age22,mid22)*orbitalLight22;
            // Fine trough below the tear line, separated by a warm lower pad.
            sepia22+=vec3(.015,.010,.009)*lower22;
            sepia22*=1.-.35*f22*line22(bag22-.66,.42,px22);
            sepia22+=vec3(.008,.005,.003)*bridge22*bell22(y22+.6,2.28);
            // Mottled undercoat between cards, dark enough for individual
            // silver hairs to remain readable at normal camera distances.
            float undercoat22=bell22(height22,3.62)*wide22;
            sepia22=mix(sepia22,vec3(.082,.069,.058)*(.84+.32*sun),undercoat22*.73);
            if(vUV.y>.12 && vUV.y<.153 && vUV.x<.03 && x22<25.){
                float tear22=bell22(y22+2.66,.54)*bell22(x22-23.22,1.26);
                sepia22=vec3(.091,.051,.043)*(.84+.14*sun)+.025*tear22;
            }
            light=mix(light,sepia22,gate22);
            A*=1.+gate22*(age22-1.)*.5;
        }
    }
    if(studio && lampEye.w>.001 && !wrist)light+=crystalReflection(N,V);
    // The portrait studio and the range have different exposure curves.
    vec3 litBase=pow(max(vec3(0),light),vec3(.405));
    co0=vec4((studio?2.5:2.4)*light+1.1*glow,1);
float mantleHeat21=0.;
    if(vMode<0 && !wrist){
        // An emissive gradient follows existing cut edges and metal. No
        // overdraw, extra geometry, light on the arms, or detached particles.
        float t21=vLocal.w*6.28318530718;
        float rear21=smoothstep(-.115,.175,vLocal.z);
        float shoulder21=smoothstep(.95,1.34,vLocal.y)*(1.-smoothstep(1.68,1.91,vLocal.y));
        float hot21=0.,base21=0.,gold21=0.;
        if(feather){
            float span21=smoothstep(.15,.37,length((vLocal.xyz-vec3(0.,1.55,.005))*vec3(1.,.65,1.)));
            // Use the exact atlas islands of the collar plumes, leaving the
            // head and brow free of stray stripe projections.
            float u021=vUV.x<.407?.372651:(vUV.x<.456?.435305:.46711);
            float w21=vUV.x<.407?.01279:(vUV.x<.456?.012866:.01249);
            float begin21=vUV.x<.407?.18529:(vUV.x<.456?.20842:.09605);
            float end21=vUV.x<.407?.250413:(vUV.x<.456?.25049:.25071);
            float x21=abs(2.*(vUV.x-u021)/w21-1.);
            float y21=clamp((vUV.y-begin21)/(end21-begin21),0.,1.);
            float island21=(1.-smoothstep(1.,1.07,x21))*shoulder21*visibility20.y;
            float shaft21=(1.-smoothstep(.014,.090+.13*min(1.,footprint),x21))*island21;
            float barb21=.5+.5*sin(31.*y21-3.4*abs(x21)+.45*sin(8.*y21+t21));
            float vane21=smoothstep(.58,.95,x21)*island21*(.52+.48*barb21);
            float wave21=.5+.5*sin(22.*vLocal.x+vLocal.z*11.+y21*6.-t21*1.25);
            float ember21=.5+.5*sin(vLocal.y*44.-t21*1.5+wave21*2.8);
            float collar21=rear21*shoulder21*visibility20.y;
            float edge21=clamp(.69*rim+.82*cutEdge+vane21*.46,0.,1.);
            base21=(.09+.24*span21+.12*wave21)*(.25+.23*visibility20.y+collar21*.62);
            hot21=(edge21*(.27+.54*span21)+shaft21*(.49+.65*wave21))
                   *(.51+.58*ember21)*(.39+.75*collar21);
            hot21+=island21*span21*smoothstep(.84,.98,y21)*(.10+.72*wave21);
            hot21+=island21*span21*barb21*.062;
            gold21=clamp(.50*hot21+.53*shaft21*wave21,0.,1.);
        }else if(vTint.a>1.5){
            float low21=1.-smoothstep(.62,.998,vLocal.y);
            float bottom21=1.-smoothstep(.148,.429,vLocal.y);
            float wave21=.5+.5*sin(vLocal.y*29.-t21*1.35+3.*sin(vLocal.x*31.+vLocal.z*22.+t21*.4));
            float flame21=.5+.5*sin(vLocal.y*51.-t21*1.70+2.*wave21+43.*vLocal.x);
            float strip21=smoothstep(.012,.062,albedo.r-albedo.b)*smoothstep(.216,.398,grey);
            float tip21=smoothstep(.32,.57,grey)*bottom21;
            float border21=max(max(cutEdge,strip21),tip21);
            float panels21=clamp(rim*.61+border21+.43*gold,0.,1.);
            float tongues21=smoothstep(.52,.92,wave21)*(.3+.7*flame21);
            base21=low21*(.063+.10*wave21+.15*bottom21);
            hot21=low21*(.15+.56*bottom21)*tongues21
                  +panels21*(.21+.77*low21)*(.51+.59*wave21);
            gold21=clamp(tip21+.7*panels21*low21+.48*hot21*flame21,0.,1.);
        }else{
            float cloak21=rear21*shoulder21*(1.-smoothstep(.14,.27,abs(vLocal.x)));
            base21=.016+.036*rim+.093*cloak21;
            hot21=.28*rim*(.34+.66*cloak21);
        }
        vec3 accent21=vec3(1.,.047,.006)*base21*2.76
                    +vec3(1.,.201,.024)*hot21*5.25
                    +vec3(1.,.58,.101)*gold21*2.96;
        co0.rgb+=accent21;
        mantleHeat21=clamp(.47*base21+.73*hot21+.59*gold21,0.,1.);
        litBase+=min(vec3(.67,.50,.23),vec3(.542,.26,.042)*mantleHeat21);
    }
    co1=vec4(N*.5+.5,.5);
    co2=vec4(mix(A*.73,litBase*(studio?1.10:1.0),studio?.83:.44),.5);
    if(vMode<0){
        co2.rgb=mix(co2.rgb,vec3(1.,.51,.11),mantleHeat21*.50);
        // Smooth roll-off only in the display target. Keep the HDR attachment
        // intact and preserve details in the brightest embroidered tips.
        vec3 knee21=max(vec3(.0),co2.rgb-vec3(.655,.735,.83));
        co2.rgb-=knee21*knee21/(vec3(.26,.235,.16)+knee21);
    }
    co3=vec4(.05,.52,.5,.05);
    co4=vec4(gl_FragCoord.z);
    if(vMode==2)co4=vec4(min(gl_FragCoord.z,.020));
    // Shade17: keep the near third-person actor in the same auxiliary
    // depth range as the arms. Raster depth and the colour targets are unchanged.
    if(vMode==0 && gl_FragCoord.w>.5)co4=vec4(min(gl_FragCoord.z,.020));
}

