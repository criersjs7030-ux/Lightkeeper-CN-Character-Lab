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
