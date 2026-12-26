#version 450
layout(location=0)in vec2 vUV;
layout(location=1)in vec3 vNormal;
layout(location=2)in vec3 vView;
layout(location=3)in vec4 vTint;
layout(location=4)flat in int vMode;
layout(location=5)in vec4 vLocal;
layout(location=0)out vec4 co0;
layout(location=1)out vec4 co1;
layout(location=2)out vec4 co2;
layout(location=3)out vec4 co3;
layout(location=4)out vec4 co4;
layout(set=0,binding=1,std430)readonly buffer Texture{uint rgba[];};
vec4 tex(int k){return unpackUnorm4x8(rgba[k]);}
vec4 sampleRGBA(int base){
    vec2 coord=clamp(vUV*2048.0-0.5,0.0,2046.999);
    ivec2 ij=ivec2(floor(coord));vec2 a=fract(coord);
    int k=base+ij.y*2048+ij.x;
    return mix(mix(tex(k),tex(k+1),a.x),mix(tex(k+2048),tex(k+2049),a.x),a.y);
}
#include "../presentation/crystal.frag.glsl"

void main(){
    if(vMode==3){shadeGem();return;}
    vec4 albedo=sampleRGBA(0);
    // Derivatives must be taken before the alpha cutout. vView is eye - world.
    vec3 dx=-dFdx(vView),dy=-dFdy(vView);
    vec2 u=dFdx(vUV),v=dFdy(vUV);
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
    vec3 glow=sampleRGBA(4194304).rgb;
    // Only the two bracers and their fine wires use this monochrome island.
    // The original material samples AO. Its red channel here is identical
    // to the atlas red channel, which is intensity rather than red light.
    bool wrist=all(greaterThanEqual(vUV,vec2(.505,.382)))&&all(lessThanEqual(vUV,vec2(.567,.444)));
    vec3 tint=vTint.rgb;
    if(wrist){
        float level=albedo.r;
        tint=vec3(1.);
        albedo.rgb=vec3(level);
        // A dim ivory core, only enough to retain the pattern in shadow.
        glow=vec3(.89,.98,.91)*(.18+.86*sqrt(level));
    }
    vec3 N=normalize(vNormal),V=normalize(vView);
    if(dot(V,N)<0)N=-N;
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
    // Preserve burgundy inserts, gold trim and the emissive arm panels.
    float grey=dot(albedo.rgb,vec3(.22,.66,.12));
    bool feather=vTint.a>.5 && vTint.a<1.5;
    float cloth=feather?1.:(1.-smoothstep(.018,.076,albedo.r-albedo.b))*
                           (1.-smoothstep(.34,.52,grey))*(vTint.a>1.5?1.:.78);
    if(!wrist && cloth>.001){
        vec3 t0=cross(dy,N),t1=cross(N,dx);
        vec3 T=t0*u.x+t1*v.x;
        vec3 H=-(t0*u.y+t1*v.y); // the atlas has a top-left origin
        float invLen=inversesqrt(max(1.e-24,max(dot(T,T),dot(H,H))));
        vec2 bump=sampleRGBA(8388608).rg*2.-1.;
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
    if(studio){
        // Positions relative to the model centre, in the overview camera.
        // The idle pose fixes the eye at (.2,1.5,8.3) and the pivot at x=.1152.
        float x=.0848-vView.x, y=1.5-vView.y;
        float right=smoothstep(-.28,.31,x);
        float upper=smoothstep(.55,1.42,y);
        float head=smoothstep(1.43,1.68,y);
        vec3 K=normalize(vec3(.91,.84,.48));
        vec3 F=normalize(vec3(-1.,.48,-.26));
        vec3 U=normalize(vec3(-.10,.82,.64));
        float key=pow(max(0.,.16+.84*dot(N,K)),1.45)*(.37+.87*right);
        float kick=pow(max(0.,.12+.88*dot(N,F)),1.45)*(1.-right);
        float fill=max(0.,dot(N,U));
        float nv=clamp(dot(N,V),0.,1.);
        float fres=pow(1.-nv,2.45);
        float ks=max(dot(N,normalize(V+K)),0.);
        float fs=max(dot(N,normalize(V+F)),0.);
        vec3 cold=vec3(.805,1.04,.995);
        vec3 warm=vec3(.98,.39,.35);
        vec3 sky=vec3(.47,.52,1.15);
        vec3 incident=vec3(.45,.42,.63)+sky*(.43+.83*fill)+cold*key*2.1+warm*kick*2.4;
        vec3 portrait=base*incident*mix(.76,.50,gold);
        vec3 catchlight=cold*pow(ks,35.)*(.42+right)+warm*pow(fs,26.)*(1.-right);
        portrait+=gold*(cold*key*.52+warm*kick*.64+vec3(1.,.9,.6)*fres*.65);
        portrait+=(.16+.42*upper)*fres*(cold*key+warm*kick+sky*.08);
        // Keep the gold in shadow between the two specular lobes.
        portrait*=mix(vec3(.79,.85,.94),vec3(.36,.46,.383)*(.73+.56*right),gold);
        portrait+=catchlight*mix(.086,1.78,gold);
        // Neutral black in shadow, a violet bounce in front and two
        // coloured reflections on the overlapping feather vanes.
        float fiber=smoothstep(.06,.39,grey);
        vec3 fabric=light*.68+base*(sky*(.39+.35*fill)+cold*key*.95+warm*kick*1.36);
        fabric+=((.006+.021*upper)*sky+(.046+.125*upper)*catchlight)*(.42+fiber);
        if(feather){
            vec3 silk=cold*(key*(.20+.28*right)+pow(ks,17.)*.32)
                     +warm*(kick*.41+pow(fs,18.)*.23*(1.-right))
                     +sky*(.012+.052*fill*fill);
            silk+=(fres+.44*cutEdge)*(cold*(.035+.33*right)+warm*(.24*(1.-right)));
            // The projecting collar shades the lower fringe. Only the
            // outside shoulder and crown receive the unoccluded key.
            float shoulder=smoothstep(1.34,1.56,y);
            float exposed=shoulder*(.62*right+.38*head);
            vec3 dye=mix(vec3(.79,.87,1.29),vec3(.90,1.03,1.0),right*shoulder);
            fabric+=silk*(.19+1.27*fiber)*(.87+.54*head);
            fabric*=dye*(.253+.109*shoulder+.19*exposed);
            fabric+=catchlight*.043*fiber;
        }else{
            fabric+=fres*(cold*key+warm*kick)*.25;
            fabric*=vec3(.74,.81,1.13);
        }
        light=mix(portrait,fabric,cloth);
        if(wrist){
            // Keep some room below the white point for the metal highlights.
            light=vec3(.85,.93,.81)*(.04+.34*sqrt(albedo.r))*(.54+.98*key+.14*fill);
            A=vec3(.82,.9,.83)*sqrt(albedo.r);
        }
    }
    if(studio && lampEye.w>.001)light+=crystalReflection(N,V);
    // The portrait studio and the range have different exposure curves.
    vec3 litBase=pow(max(vec3(0),light),vec3(.405));
    co0=vec4((studio?2.5:2.4)*light+(wrist?(studio?1.69:1.65):1.1)*glow,1);
    if(vMode<0){
        // Object space is +Z towards the back. Keep the collar and tail
        // lit independently of the facing direction of a two-sided vane.
        float back=smoothstep(-.03,.145,vLocal.z);
        float cape=smoothstep(.72,1.24,vLocal.y)*(1.-smoothstep(1.68,1.94,vLocal.y));
        float phase=vLocal.w*6.283185;
        float curl=.5+.5*sin(vLocal.y*28.-phase*1.35+2.*sin(vLocal.x*19.+phase*.8)+vLocal.z*12.);
        float flare=.5+.5*cos(phase*2.3-52.*vLocal.y+vLocal.x*15.+curl*2.);
        float hot=(feather?.60:.37)*(.05+.78*rim+.12*sun+cutEdge*.47);
        float edgeHeat=clamp(1.45*rim+cutEdge*.93+grey*.38,0.,1.);
        float mantle=back*cape*(feather?1.:.50)*(.20+.32*curl+.19*flare+edgeHeat*(.75+1.1*curl));
        co0.rgb+=vec3(3.3,.57,.05)*hot + vec3(5.2,.94,.065)*mantle;
        co0.rgb+=vec3(3.5,1.44,.22)*mantle*edgeHeat*flare;
        // The split tail uses material 2. Light follows its actual cutouts,
        // never the legs or the empty space between the gold tips.
        if(vTint.a>1.5){
            float low=1.-smoothstep(.62,1.04,vLocal.y);
            float wave=.5+.5*sin(24.*vLocal.y-phase*1.2+3.*sin(vLocal.x*20.+vLocal.z*23.+phase*.3));
            float ember=low*(.15+.19*curl+.24*wave+.12*flare);
            float border=clamp(.93*cutEdge+.62*rim+.72*gold,0.,1.);
            co0.rgb+=vec3(5.7,.95,.045)*ember+vec3(7.5,2.56,.25)*border*low*(.56+wave);
        }
    }
    co1=vec4(N*.5+.5,.5);
    co2=vec4(mix(A*.73,litBase*(studio?1.10:1.0),studio?.83:.44),.5);
    co3=vec4(.05,.52,.5,.05);
    co4=vec4(gl_FragCoord.z);
    if(vMode==2)co4=vec4(min(gl_FragCoord.z,.020));
}
