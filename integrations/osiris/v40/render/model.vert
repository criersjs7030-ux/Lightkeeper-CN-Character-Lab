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
layout(location=7)flat out int studioPart;
layout(location=8)out vec2 visibility20;

int island20(int idx,int mode){
    if(mode!=1||idx<24277)return idx;
    if(idx<41949)return 0;
    if(idx<42375)return 11933;
    if(idx<52532)return 12125;
    if(idx<52549)return 18380;
    if(idx<53375)return 18390;
    if(idx<55569)return 19160;
    if(idx<55594)return 20650;
    if(idx<59165)return 20721;
    if(idx<59565)return 23332;
    if(idx<60334)return 23686;
    return 0;
}
layout(set=0,binding=0,std430)readonly buffer Poses { vec4 rows[]; };
// model_v8 / rig / actor.dat. Only the 114 collar feather cards; the
// head plumes, brows, hood, scarf and neck share no moving vertices.
void featherMotion(inout vec4 p, inout vec3 bindNormal, float seconds, int mode) {
    int id = island20(gl_VertexIndex,mode);
    if (round(tint.a) != 1.0 || !((id >= 18380 && id < 18390) ||
                          (id >= 19160 && id < 20650))) return;

    // An ellipsoid holds every root (max radius 0.202861 m). Evaluate in
    // rest space so both sides of every duplicated seam deform identically.
    vec3 d = pos - vec3(0., 1.55, .005);
    float radius = length(d * vec3(1., .65, 1.));
    float span = radius - .204;
    if (span <= 0.) return;
    vec3 u = normalize(d);
    vec3 tangent = normalize(vec3(-u.z, 0., u.x));
    vec3 lift = cross(tangent, u);
    float m = min(span * 8., 1.);
    float gate = m * m * (3. - 2. * m);
    float soft = 1. / (1. + 1.65 * span);
    float strength = mode == 1 ? 1.0 : .74;
    float reach = span * soft * gate * strength;

    // Keep the three waves periodic in the current clip and 60 s clock.
    vec3 cycles=mode==1 ? vec3(5.,8.,13.) : vec3(3.,5.,8.);
    float a=seconds*(mode==1 ? .314159265358979 : .523598775598299);
    vec3 lag = vec3(4., 4.65, 6.1);
    vec3 phase = cycles * a - lag * span +
                 vec3(dot(u, vec3(1.82, -.43, -1.2)),
                      dot(u, vec3(-2.4, 1.75, 2.2)),
                      dot(u, vec3(4.2, 3.1, -3.8)));
// Low frequency air current across the collar rather than three
    // separate metronomes. Only direction and the clock enter the offset:
    // the existing radial derivative and the pinned root remain exact.
    float wind21=seconds*.314159265358979;
    float across21=dot(u,vec3(.98,.08,-.32));
    float gust21=sin(2.*wind21-1.3*across21)+.49*sin(3.*wind21+u.z);
    phase+=vec3(.25,.41,.54)*gust21
         +vec3(.11,.34,.52)*sin(vec3(4.,6.,8.)*wind21+across21*4.7+u.y*3.);
    // Slightly different air pressure around the back and the open sides.
    // Keep the bend amplitude continuous across each duplicated UV seam.
    vec3 s = sin(phase);
    vec3 c = cos(phase);
    vec3 heave = vec3(.113, .043, .018);
    vec2 drift = vec2(.029, .020);
    // Keep the static lift and wave clocks intact. Full gain on long tips,
    // fading at the bases, short front collar and more tightly packed back.
    float f = min(span * 12., 1.);
    float extra = .04 + .115 * smoothstep(-.75, -.38, u.z);
    extra *= smoothstep(.18, .60, abs(u.x)) * (1. - .5 * smoothstep(.30, .57, u.z));
    float gain = 1. + extra * f * f * (3. - 2. * f);
    vec3 wave = lift * dot(heave, s) + tangent * dot(drift, c.xy);
    vec3 bend = .024 * lift + gain * wave;
    p.xyz += reach * bend;

    // Inverse transpose of the longitudinal bend, before bone skinning.
    float slope = strength * soft * (gate * soft + span * 48. * m * (1. - m));
    vec3 db = tangent * dot(drift, s.xy * lag.xy) - lift * dot(heave, c * lag);
    float dGain = extra * 72. * f * (1. - f);
    vec3 delta = bend * slope + reach * (gain * db + dGain * wave);
    vec3 grad = d * vec3(1., .4225, 1.) / radius;
    bindNormal -= grad * (dot(bindNormal, delta) / (1. + dot(grad, delta)));
}

// Two weak waves travel down the split skirt. At y=.57 both displacement
// and slope vanish. This is a shear, retaining the width of every horizontal
// section, not a radial expansion. Corrections are in garment coordinates so
// the exposed gold tips, two-sided cuts and neighbouring seams move together.
void drape21(inout vec4 p,inout vec3 n,float seconds,int mode) {
    float t=clamp((.57-pos.y)/.46,0.,1.);
    float env=t*t*(3.-2.*t);
    float a=seconds*.314159265358979;
    vec3 wave=vec3(4.,7.,11.)*a-vec3(.9,1.42,1.75)*t+vec3(.1,1.3,-.7);
    vec3 s=sin(wave),c=cos(wave);
    vec2 d=vec2(.00395*s.x+.00137*s.y+.00052*s.z,
                 .0023*c.x-.00145*c.y+.0005*c.z);
    vec2 dd=vec2(-.003555*c.x-.0019454*c.y-.00091*c.z,
                  .00207*s.x-.002059*s.y+.000875*s.z);
    float pressure=mode==1?1.:(mode<0?1.12:.79);
    p.xz+=pressure*env*d;
    // Exact inverse transpose of the shear. No coat vertices below .11 m.
    n.y+=dot(n.xz,pressure/.46*(6.*t*(1.-t)*d+env*dd));
}
layout(location=6) flat out vec4 lampEye;
vec3 pointToWorld(int b,vec3 p){
    vec4 v=vec4(p,1.);
    return vec3(dot(rows[b+4],v),dot(rows[b+5],v),dot(rows[b+6],v));
}
vec4 gemProject(int b,vec3 p){
    vec4 w=vec4(p,1.);
    return vec4(dot(rows[b],w),-dot(rows[b+1],w),dot(rows[b+2],w),dot(rows[b+3],w));
}
mat3 turnY(float r){
    float c=cos(r),s=sin(r);
    return mat3(c,0.,-s,0.,1.,0.,s,0.,c);
}
float seedValue(float x){
    vec3 p=fract(x*vec3(.1031,.11369,.13787));
    p+=dot(p,p.yzx+19.19);
    return fract((p.x+p.y)*p.z);
}
// Construct a shared, irregular triangular lattice. Keep all external
// boundaries fixed so no light leaks between faces before separation.
vec3 lattice(int r,int col,int f){
    vec3 p=vec3(6-r,r-col,col);
    if(min(p.x,min(p.y,p.z))>0.){
        float k=float(f*49+r*7+col);
        vec2 shift=.43*(vec2(seedValue(k),seedValue(k+242.))-.5);
        p+=vec3(shift,-shift.x-shift.y);
    }
    return p/6.;
}
vec3 tumble(vec3 p,vec3 axis,float angle){
    return p*cos(angle)+cross(axis,p)*sin(angle)+axis*dot(axis,p)*(1.-cos(angle));
}
void drawGem(int b,vec4 lamp,float t){
    int id=gl_VertexIndex;
    float size=lamp.w;
    float phase=t-5.65;
    // A triangular, flat-bottomed crystal, with a different silhouette from each direction.
    const vec3 pt[4]=vec3[4](vec3(0.,.112,0.),vec3(-.092,-.052,.0531),
                              vec3(.092,-.052,.0531),vec3(0.,-.052,-.1062));
    const ivec3 idx[4]=ivec3[4](ivec3(0,1,2),ivec3(0,2,3),ivec3(0,3,1),ivec3(3,2,1));
    vec3 local,n;
    int corner=id%3;
    vec3 bary=vec3(corner==0,corner==1,corner==2);
    float face;
    vec3 whole=bary;
    vUV=vec2(-1.,0.);
    if(id>=60){
        int piece=(id-60)/3;
        bool split=rows[b+253].x>.5;
        bool dust=piece>=144;
        int k=piece%144;
        int f=split?k/36:k%4;
        ivec3 j=idx[f];
        float tilt=.056*sin(phase*2.1);
        mat3 spin=turnY(.30+phase*.31)*mat3(1.,0.,0.,0.,cos(tilt),sin(tilt),0.,-sin(tilt),cos(tilt));
        local=spin*pt[j[corner]]*size;
        n=spin*normalize(cross(pt[j.y]-pt[j.x],pt[j.z]-pt[j.x]));
        face=float(f);
        if(split){
            int cell=k%36;
            int row=int(floor(sqrt(float(cell))+.0001));
            int j0=cell-row*row;
            int i=j0/2;
            vec3 A=lattice(row,i,f);
            vec3 B=lattice(row+1,i+(j0%2),f);
            vec3 C=lattice(row+1-(j0%2),i+1,f);
            vec3 center=(A+B+C)/3.;
            whole=mat3(A,B,C)*bary;
            mat3 surface=spin*mat3(pt[j.x],pt[j.y],pt[j.z]);
            vec3 mid=surface*center;
            float key=float(k+3);
            float h=seedValue(key),g=seedValue(key+163.),d=seedValue(key+357.);
            // Corners part first. Every fragment moves as a rigid piece.
            float edge=max(center.x,max(center.y,center.z));
            float start=6.91+.64*(.95-edge)+.145*h;
            float age=(t-start)/(.53+.26*g);
            float u=max(0.,age);
            vec3 vel=normalize(mid+.031*vec3(g-.5,h-.5,d-.5));
            vec3 dir=vec3(vel.x,.3*vel.y,vel.z)*(.044+.096*d);
            vec3 drift=dir*u*(.67+.33*u)+vec3(.014*u*u,(.057+.136*g)*u*u,0.);
            vec3 axis=normalize(vec3(g-.47,h-.61,d-.38));
            float angle=(d>.5?1.:-1.)*(1.9+h*4.)*u;
            local=mid+drift+tumble(surface*(whole-center),axis,angle);
            n=tumble(n,axis,angle);
            vUV=vec2(age,h);
            if(dust){
                float life=(age-.16)/1.04;
                float w=(.0014+.0022*g)*sin(3.1415926*clamp(life,0.,1.));
                vec3 spark=vec3((bary.y-bary.z)*w,(bary.x-.45)*w*3.5,0.);
                local=mid+drift*.85+axis*(.042*u)+spark;
                face=7.+d;
                vUV.x=life;
            }
        }
    }else{
        // Brief, independently phased flecks that ascend from below the crystal.
        int k=id/3;
        float s=float(k);
        float life=fract(s*.618034+t*(.45+.286*fract(s*.724)));
        float a=s*2.39996+life*.72+phase*.14;
        float spread=.051+.079*fract(1.27*s+.34)+.028*life;
        float flicker=sin(3.1415926*life)*(.65+.35*sin(11.*t+1.13*s));
        vec3 offset=vec3(spread*cos(a),-.094+life*(.17+.105*fract(s*.377)),spread*sin(a));
        float w=(.0014+.0029*fract(s*.339+.179))*flicker*(1.-smoothstep(7.1,7.86,t));
        local=(offset + vec3((bary.y-bary.z)*w,(bary.x-.45)*w*3.2,0.))*size;
        n=vec3(0.,0.,1.);
        face=5.+flicker;
    }
    vec3 world=pointToWorld(b,lamp.xyz+local);
    gl_Position=gemProject(b,world);
    vNormal=normalize(pointToWorld(b,n)-pointToWorld(b,vec3(0.)));
    vView=rows[b+7].xyz-world;
    vTint=vec4(whole,face);
    vLocal=vec4(bary,t);vMode=3;
}


vec3 joint20(int b,int joint,vec3 pos){
    int i=b+8+joint*3;
    vec4 q=vec4(pos,1.);
    return vec3(dot(rows[i],q),dot(rows[i+1],q),dot(rows[i+2],q));
}
float blocker20(vec3 pt,vec3 a,vec3 b,float size,vec3 N){
    vec3 span=b-a;
    float s=clamp(dot(pt-a,span)/max(.00001,dot(span,span)),0.,1.);
    vec3 toward=a+span*s-pt;
    float r=length(toward);
    float facing=smoothstep(-.07,.7,dot(toward,N)/max(.0001,r));
    float contact=1.-smoothstep(.85*size,2.76*size,r);
    return contact*(.47+.53*facing);
}
float sleeve20(int b,bool left,vec3 p,vec3 N){
    float k=left?-1.:1.;
    vec3 a=joint20(b,left?52:21,vec3(.32422*k,1.2738,-.07679));
    vec3 z=joint20(b,left?27:25,vec3(.39177*k,1.15587,-.29187));
    vec3 tip=joint20(b,left?24:7,vec3(.41911*k,1.10551,-.38084));
    return max(blocker20(p,a,z,.083,N),blocker20(p,z,tip,.056,N));
}
// One fully procedural 3D bird. All vertices are a function of the current
// center, tangent and phase. There is no previous position or history buffer.

const float pi20=3.141592654;
vec2 corner20(int i){
    return vec2(i==1||i==2||i==4?1.:0.,i==2||i==4||i==5?1.:0.);
}
vec3 fan20(float u,float w,float f,float chirality,float beat,float layer){
    float c=layer;
    float up=sin(beat-.45*f);
    float tip=sin(beat-1.10-.54*f);
    float shoulder=.032+(.47-.12*c)*f;
    float span=.22+(.91-.24*c)*pow(max(.0001,f),.78);
    float side=mix(shoulder,span,u);
    float quill=(1.-u*u*u)*(.089-.009*c)*(.78+.35*sin(u*pi20));
    side+=quill*w*(1.0-.17*f);
    float fore=mix(.188+.125*c-.13*f,-.52+.53*f+.278*c,u);
    fore+=.086*sin(u*pi20)*(1.-.4*f)-.105*f*f*u*u;
    fore-=quill*w*(.28+.60*f);
    // Bent leading edge, overlapping tapered coverts and independent vanes.
    float lift=.022+side*(.25+.60*up)+side*side*(.255*tip-.21)
              +.115*sin(side*pi20);
    float trailing=u*(.14+.17*(1.-f))*(1.+.19*tip);
    lift-=trailing;
    lift+=.058*c+.045*(1.-w*w)*sin(pi20*u);
    lift-=quill*w*(.20+.64*u);
    lift+=.021*sin(3.5*beat+5.*u+f*22.)*u*u;
    return vec3(side*chirality,lift,fore);
}
void drawWing20(int b,int group){
    int j=b+216+3*group;
    vec4 center=rows[j], vector=rows[j+1], meta=rows[j+2];
    vec3 along=normalize(vector.xyz);
    vec3 ref=abs(along.y)<.98?vec3(0.,1.,0.):vec3(0.,0.,1.);
    vec3 axis=normalize(cross(ref,along));
    vec3 up=normalize(cross(along,axis));
    float elapsed=meta.x, phase=vector.w;
    float beat=.44+elapsed*15.4+.31*sin(phase*pi20);
    float bank=.20*sin(phase*2.*pi20)+.048*cos(beat*.5);
    vec3 right=axis*cos(bank)+up*sin(bank);
    up=up*cos(bank)-axis*sin(bank);
    int face=gl_VertexIndex/6;
    vec2 st=corner20(gl_VertexIndex%6);
    vec3 pt;
    float part=0.,vane=.5;
    if(meta.w<-.5){
        float time22=meta.x;
        if(face<280){
            // 20 x 14 undulating sphere. The texture field is sampled in
            // 3-D so its longitude never reveals a visible UV seam.
            float u=(float(face%20)+st.x)*(.1*pi20);
            float v=((float(face/20)+st.y)/14.-.5)*pi20;
            vec3 d=vec3(cos(u)*cos(v),sin(v),sin(u)*cos(v));
            float convection=sin(5.*d.y+time22*12.+sin(3.*d.z))*
                             cos(6.*d.x+time22*8.+d.z*4.);
            pt=d*(.592+.028*convection);
            part=7.;
        }else if(face<904){
            // Three moving solar loops and two low spurs, with an elliptical
            // four-sided cross-section. No particles are emitted at old poses.
            bool spur=face>=760;
            int q=face-(spur?760:280);
            int segments=spur?18:40;
            int loop=q/(segments*4);
            float k=float(loop);
            float u=(float((q/4)%segments)+st.x)/float(segments);
            float v=(float(q%4)+st.y)*(.5*pi20);
            float spin=(loop==1?-1.:1.)*(6.1+1.33*k)*time22;
            float h=sin(pi20*u);
            float twist=k*2.094395+spin*.67+sin(u*3.7+k)*.32;
            vec3 ax=vec3(cos(twist),sin(twist),0.);
            vec3 ay=vec3(-ax.y,ax.x,0.);
            float tilt=(.55+.28*k)+.24*sin(spin*.9);
            vec3 az=vec3(0.,0.,1.);
            vec3 by=cos(tilt)*ay+sin(tilt)*az;
            vec3 bz=cross(ax,by);
            float a=spin+k*.74+u*(spur?1.41:4.95-.23*k);
            vec3 n=cos(a)*ax+sin(a)*by;
            float rise=spur?.262:.397;
            float r=.484+rise*h+.060*sin(a*3.-spin*2.1)*h;
            float tube=(spur?.062:.084)*(.12+.88*h)*(.76+.24*cos(a*5.-spin));
            pt=n*(r+cos(v)*tube)+bz*(.14*h*sin(u*8.+k)+sin(v)*tube*.74);
            st=vec2(u,cos(v)); part=8.; vane=k;
        }else{
            pt=vec3(0.);part=7.;
        }
    }else if(face<256){
        // A tapered breast, raised head, hooked beak and short nape.
        int n=face<144?12:face<224?10:8;
        int row=face<144?face:(face<224?face-144:face-224);
        float u=(float(row/n)+st.x)/(n==12?12.:n==10?8.:4.);
        float s=(float(row%n)+st.y)/float(n);
        float a=s*2.*pi20;
        float w=sqrt(max(.0,1.-(2.*u-1.)*(2.*u-1.)));
        if(n==12){
            float r=.126*w*(.60+.57*u);
            pt=vec3(cos(a)*r,sin(a)*r+.047*u+.100*u*u,-.37+.734*u);
        }else if(n==10){
            part=1.;
            pt=vec3(.099*w*cos(a),.142+.091*w*sin(a)+.029*u,.191+.282*u);
        }else{
            part=2.;
            float r=.066*pow(1.-u,.71);
            pt=vec3(r*cos(a),.180+r*sin(a)-.081*u*u,.398+.163*u);
        }
        st=vec2(u,s);
    }else if(face<828){
        bool top=face>=648;
        int k=top?face-648:face-256;
        int rowsN=top?5:7;
        int id=k/(rowsN*2);
        float side=(id%2)==0?-1.:1.;
        vane=float(id/2)/(top?8.:13.);
        float a=(float((k/2)%rowsN)+st.x)/float(rowsN);
        float w=float(k%2)+st.y-1.;
        pt=fan20(a,w,vane,side,beat,top?1.:0.);
        st=vec2(a,w);part=top?4.:3.;
    }else{
        int k=face-828;
        int id=k/10;
        bool crest=id>=5;
        vane=crest?float(id-6)*.5:float(id-2)*.5;
        float a=(float((k/2)%5)+st.x)/5.;
        float w=float(k%2)+st.y-1.;
        if(crest){
            part=5.;
            pt=vec3(vane*(.064+.10*a)+.039*w*(1.-a*a),
                    .199+.132*a+.032*sin(pi20*a),.35-.26*a-.168*a*a);
        }else{
            part=6.;
            float ext=.48-.17*abs(vane);
            pt=vec3(vane*(.043+.242*a)+.082*w*(1.-a*a),
                    -.037-.16*a+.087*sin(pi20*a)+.05*a*sin(beat-.85)+.04*a*abs(vane),
                    -.185-ext*a);
        }
        st=vec2(a,w);
    }
    vec3 position=center.xyz+center.w*(pt.x*right+pt.y*up+pt.z*along);
    vec4 z=vec4(position,1.);
    gl_Position=vec4(dot(rows[b+212],z),-dot(rows[b+213],z),
                     dot(rows[b+214],z),dot(rows[b+215],z));
    vView=rows[b+7].xyz-position;
    vNormal=part==7. ? (pt.x*right+pt.y*up+pt.z*along) : up;
    vUV=st;vTint=vec4(vane,meta.y,phase,part);
    vLocal=vec4(pt,beat);
    vMode=4;studioPart=-1;lampEye=vec4(0.);visibility20=vec2(1.);
}

// Bind-space millimetres relative to the supplied corneal centre plane.
vec3 orbitSculpt22(vec3 q){
    float x=abs(q.x),y=q.y;
    float gate=smoothstep(-10.,-5.,y)*(1.-smoothstep(26.,52.,y))
              *(1.-smoothstep(53.,67.,x))*(1.-smoothstep(-124.,-85.,q.z));
    float side=sign(q.x);
    float rim=smoothstep(6.,17.,x)*(1.-smoothstep(42.,59.,x));
    float strip=smoothstep(1.,8.,y)*(1.-smoothstep(15.,28.,y));
    float medial=1.-smoothstep(8.,39.,x);
    float arch=smoothstep(7.,27.,x)*(1.-smoothstep(32.,55.,x));
    float core=smoothstep(8.,22.,x)*(1.-smoothstep(43.,51.,x));
    float angle=clamp((x-32.)/17.,-1.,1.);
    float upper=smoothstep(-2.6,2.8,y)*(1.-smoothstep(3.,8.,y));
    float lower=1.-smoothstep(0.,4.5,abs(y+5.6));
    float nose=1.-smoothstep(2.,13.,x);
    float bridge=1.-smoothstep(0.,6.,abs(y-2.8));
    float gather=1.-smoothstep(0.,7.,abs(x-10.-.16*y));
    float root=1.-smoothstep(0.,4.,abs(x-3.6-.08*y));
    float outer=1.-smoothstep(0.,12.,abs(x-47.));
    // Hooded upper lid, lifted lower pad and mild asymmetric squint.
    float dy=rim*(.52*angle-.18*side)*(.94-.43*strip)
        -core*(1.03+.13*side)*upper+.37*core*lower
        -strip*(2.08*medial+.40*arch+1.29*outer);
    // Contract the corrugators toward the centre and deepen the socket
    // between the ledge of the brow and the upper lid.
    float dx=-side*strip*(.77*gather+.27*arch)*smoothstep(0.,7.,x);
    float dz=strip*(.52*root-1.77*gather-1.33*arch)
        +.59*rim*(1.-smoothstep(0.,2.7,abs(y-4.4)))
        -core*(.76*lower+.17*upper)
        +nose*(.57*bridge-.65*(1.-smoothstep(0.,4.,abs(y+.5))));
    return vec3(dx,dy,dz)*gate;
}

// 40 wave segments, 12 travelling sparks, 20 impact shards, 32 specks and 40 quads
// for the currently credited attack. No simulation or second actor.
vec3 joint40(int b,int joint,vec3 q){
    int i=b+8+joint*3;
    vec4 p=vec4(q,1.);
    return pointToWorld(b,vec3(dot(rows[i],p),dot(rows[i+1],p),dot(rows[i+2],p)));
}
vec3 unit40(vec3 p){return p*inversesqrt(max(1.e-8,dot(p,p)));}
void reflection40(int b){
    int id=gl_VertexIndex/6, k=gl_VertexIndex%6;
    float u=(k==1||k==2||k==4)?1.:0.;
    float v=(k==2||k==4||k==5)?1.:-1.;
    vec4 fx=rows[b+254];
    float t=fx.x, dt=fx.y;
    bool sword=fx.z>.5;
    float hit=1.-smoothstep(.012,sword?.31:.165,dt);
    float fade=smoothstep(.015,.205,t)*(1.-smoothstep(3.7,4.,t));
    // Linear HDR colours. The two display attachments are shaded together.
    vec3 amber=vec3(1.33,.32,.016), gold=vec3(2.56,.97,.070), pearl=vec3(3.7,2.16,.64);
    int material=0;
    vec4 profile=vec4(0.);
    vec3 a=joint40(b,22,vec3(.185738,1.48472,.026679));
    vec3 c=joint40(b,49,vec3(-.185738,1.48472,.026679));
    vec3 center=mix(a,c,.5);
    vec3 eye=rows[b+7].xyz;
    vec3 r=unit40(rows[b].xyz), up=unit40(rows[b+1].xyz);
    vec3 normal=unit40(eye-center);
    vec3 world=center;
    float unitSize=clamp(length(rows[b+4].xyz),.045,1.);
    float opacity=fade, j=float(id);
    vec3 rgb=gold;
    const float tau=6.283185307;
    if(id<72){
        // One swept surface. All the thin ridges belong to the same
        // wave, so the depth test never drops one of two coplanar strips.
        vec4 launch=rows[b+238], end=rows[b+239];
        if(sword && id<52 && end.w>.5){
            float travel=launch.w;
            vec3 ray=end.xyz-launch.xyz, forward=unit40(ray);
            vec3 mid=mix(launch.xyz,end.xyz,travel);
            mid.y+=.44*travel*(1.-travel);
            vec3 look=unit40(eye-mid);
            vec3 arc=unit40(cross(look,forward));
            if(dot(arc,arc)<.2)arc=up;
            vec3 across=unit40(cross(arc,look));
            float bank=end.w==2.?-.22:(end.w==3.?.32:.12);
            vec3 tangent=unit40(arc+bank*across);
            vec3 along=unit40(across-bank*arc);
            // Keep perspective travel but give the wave some breadth when
            // the line of fire points straight away from the viewer.
            vec3 sweep=unit40(mix(forward,along,.69));
            float size=(.26+.65*smoothstep(.0,.35,travel))*(1.-.13*smoothstep(.79,1.,travel));
            float seed=fract((j+end.w*3.)*.618034);
            float h=id<40?((j+u)*.05-1.):(2.*seed-1.)*.88;
            float tip=abs(h), taper=max(0.,1.-h*h);
            float curl=.44*h*h+.19*pow(tip,4.);
            float twist=.044*h*sin(5.4*travel+end.w)+.024*h;
            vec3 spine=mid+size*(tangent*h-sweep*(curl+twist));
            if(id<40){
                // A long leading point and two narrow, swept-back tips.
                float width=(.026+.196*taper)*size;
                world=spine+sweep*((v-.29)*width);
                profile=vec4(h,v,travel,end.w);
                material=1;
            }else{
                // Little gold splinters peel from the concave edge. They
                // travel with this blade and leave no persistent trails.
                float life=fract(1.4*travel+fract(j*.3819+.21*end.w));
                float flicker=sin(3.14159265*life);
                float scale=size*(.45+.55*flicker);
                float len=.045+.105*fract(j*.8151);
                world=spine+size*(tangent*h*.11*life-sweep*(.135+.29*life)*taper)
                     +scale*(sweep*(u-.5)*len+tangent*.011*v);
                material=2;
                opacity=flicker*sqrt(taper);
                rgb=mix(gold,pearl,seed);
            }
            opacity*=1.-smoothstep(.972,1.,travel);
        }else if(id>=52 && hit>0.){
            // Hit confirmation is the only source of the radial burst.
            float q=j-52., seed=fract(q*.618034+.173*fx.w);
            float time=clamp(dt/(sword?.224:.119),0.,1.);
            float angle=2.399963*q+.61*fx.w+seed*.21;
            vec3 tip=rows[b+253].xyz;
            vec3 radial=r*cos(angle)+up*sin(angle);
            vec3 width=up*cos(angle)-r*sin(angle);
            float dist=.068+.59*time*(2.-time)*(.46+.68*seed);
            float len=(.2+.72*fract(q*.211+.3))*(1.-time*time);
            float size=sword?1.:.34;
            world=tip+unit40(eye-tip)*(sword?.39:.19)+size*
                  (radial*(dist+u*len)+width*(v*.037*(1.-.84*u)+.088*u*u*(seed-.5))-up*.19*time*time);
            rgb=mix(gold,pearl,seed);
            opacity=1.-smoothstep(.34,1.,time);
            material=2;
        }else opacity=0.;
    }else if(id<104){
        float q=j-72.;
        float seed=fract(q*.618034);
        float phase=fract(t*(.63+.36*seed)+q*.39103);
        float flash=sin(phase*3.14159265);
        float size=flash*(.012+.038*fract(q*.2387))*(1.+.95*hit);
        float angle=seed*tau+t*(.51+.5*phase);
        float width=.27+.32*seed+.23*(1.-fade);
        world=center+unitSize*vec3(width*cos(angle),phase*2.05-1.29,width*sin(angle));
        world+=unitSize*(r*(v*.21*size)+up*(u-.5)*size*2.);
        rgb=(id%3==1?pearl:gold)*(.72+.49*hit);
        opacity=flash*min(1.,2.*fade);
    }else{
        vec3 grip=joint40(b,25,vec3(.381661,1.070322,-.368245));
        vec3 axis=unit40(joint40(b,25,vec3(.347942,1.128175,-.412019))-grip);
        vec3 edge=unit40(cross(axis,normal));
        if(sword){
            if(id<136){
                // One curved, tapered stroke per confirmed sword hit.
                float phase=(j-104.+u)/32.;
                float sweep=(1.-hit)*.94;
                float angle=(phase-1.)*1.48+sweep;
                vec3 side=(mod(fx.w,2.)<.5?edge:-edge);
                vec3 dir=axis*cos(angle)+side*sin(angle);
                float width=.023*hit*sin(3.14159265*phase);
                world=grip+dir*(.99+v*width-.16*(1.-phase));
                rgb=mix(amber,pearl,phase*phase)*(.82+.52*hit);
                opacity*=hit*.56;
            }else if(id<139){
                float s=float(id-136);
                float w=s==0.?.049:s==1.?.021:.013;
                float l=s==2.?.35:1.09;
                if(s==2.)world=grip+axis*(.122+v*w)+edge*(u-.5)*l;
                else world=grip+axis*(u*l-.057)+edge*(v*w*(1.-u*.91))+.002*s*normal;
                rgb=s==0.?gold:(s==1.?pearl:amber);
                material=s==0.?4:0;
            }else{
                float f=j-139.;
                vec3 dir=unit40(axis*(.46+fract(f*.63))+edge*(f-2.)*.35);
                world=grip+dir*(.2+u*(.05+.03*f)+.49*(1.-hit))+edge*v*.008;
                rgb=gold;opacity*=hit;
            }
        }else{
            vec3 goal=rows[b+253].xyz;
            vec3 ray=goal-grip;
            float distance40=length(ray);
            vec3 dir=unit40(ray);
            vec3 side=unit40(cross(unit40(eye-grip),dir));
            if(dot(side,side)<.2)side=r;
            vec3 muzzle=grip+dir*min(.72*unitSize,distance40*.33);
            float life=clamp(dt/.165,0.,1.);
            opacity*=hit*float(distance40>.28 && distance40<130.);
            if(id==104){
                // A filament, a hot core and a travelling highlight all use
                // one primitive. Scale at the gun, taper at the target.
                float w=mix(.033*unitSize,.011,u);
                world=mix(muzzle,goal,.96*u)+side*v*w;
                material=3;
                profile=vec4(life,fx.w,0.,0.);
            }else if(id<=113){
                float q=j-105.;
                float angle=q*tau/9.+fx.w+.24*sin(2.4*q);
                vec3 d=r*cos(angle)+up*sin(angle);
                float len=(.085+.147*fract(q*.618+.76))*(.53+.47*hit);
                world=muzzle+unitSize*(d*u*len+(r*sin(angle)-up*cos(angle))*v*.024*(1.-u));
                rgb=mix(gold,pearl,.35+.56*hit);
                material=2;
            }else{
                // Discontinuous fan of embers instead of a solid muzzle ring.
                float q=j-114., seed=fract(q*.618034+.12*fx.w);
                float angle=q*2.399963+.83*fx.w;
                vec3 rayDir=r*cos(angle)+up*sin(angle);
                float width=.004+.006*seed;
                world=muzzle+unitSize*(rayDir*(.035+(.087+.16*seed)*life+.085*u*seed)
                     +(r*sin(angle)-up*cos(angle))*width*v+dir*(.10+.16*seed)*life);
                rgb=mix(amber,pearl,seed);
                material=2;
                opacity*=.54+.46*seed;
            }
        }
    }
    gl_Position=opacity>.015?gemProject(b,world):vec4(2.,2.,2.,1.);
    vNormal=normal;vView=normal;vUV=vec2(u,v);
    vMode=40;studioPart=material;vTint=vec4(rgb,opacity);
    lampEye=vec4(0.);vLocal=profile;visibility20=vec2(1.);
}

void main(){
    if(gl_InstanceIndex>=4096){reflection40((gl_InstanceIndex-4096)*256);return;}
    if(gl_InstanceIndex>=256){
        drawWing20(((gl_InstanceIndex-256)/16)*256,gl_InstanceIndex&15);
        return;
    }
    int b=(gl_InstanceIndex & 127)*256;
    float seconds=rows[b+255].x;
    int activeMode=int(rows[b+7].w);
    vec4 lamp=activeMode==1?rows[b+252]:vec4(0.);
    float lightGain=1.-smoothstep(7.05,8.21,rows[b+255].y);
    lampEye=vec4(rows[b+7].xyz-pointToWorld(b,lamp.xyz),lamp.w*lightGain);
    if(activeMode==-40)lampEye=rows[b+254];
    int idx=island20(gl_VertexIndex,activeMode);
    visibility20=vec2(1.);
    studioPart=idx<11933?0:(idx<12125?1:(idx<18380?2:(idx<20721?3:((idx>=23332&&idx<23686)?5:4))));
    if(activeMode==2 && idx>=24277)studioPart=0;
    if(gl_InstanceIndex>=128){studioPart=-1;drawGem(b,lamp,rows[b+255].y);return;}

    if(activeMode==1 && gl_VertexIndex>=60334){
        int belt21=b+8+144;
        vec4 p21=vec4(pos,1.);
        vec3 center21=vec3(dot(rows[belt21],p21),dot(rows[belt21+1],p21),dot(rows[belt21+2],p21));
        vec3 normal21=vec3(dot(rows[belt21].xyz,norm),dot(rows[belt21+1].xyz,norm),dot(rows[belt21+2].xyz,norm));
// Optional in-studio reading cycle. The moving sheet block and the
        // stationary belt clips share vertices with the folded display model.
        vec4 folioInk21=vec4(pos,seconds);
        if (dot(rows[b+236].xyz,rows[b+236].xyz)>.75) {
            const vec3 mount21=vec3(-.172585964,.882,-.204137417);
            const mat3 rest21=mat3(-.734061195,-.086783126,.673515295,
                                   -.000984807,.991935665,.126738575,
                                   -.679082611,.092370587,-.728226944);
            vec4 fold21=rows[b+239];
            int id21=gl_VertexIndex-60334;
            if(id21<4787) {
                vec3 folio21Local=transpose(rest21)*(pos-mount21);
                vec3 folio21N=transpose(rest21)*norm;
                if(id21<240)folioInk21=vec4(folio21Local.xy,fold21.x,float(id21/48));
                float a21=0.;
                vec2 hinge21=vec2(-.051272,0.);
                if(id21<48 || (id21>=240 && id21<288) || (id21>=432 && id21<480))a21=fold21.x;
                else if(id21<96)a21=fold21.z;
                else if(id21<144)a21=fold21.y;
                else if(id21>=4593 && id21<4633) {
                    hinge21=vec2(.0551,.0158);
                    a21=-1.67*smoothstep(.0,.75,fold21.x);
                }
                float c21=cos(a21),s21=sin(a21);
                mat2 turn21=mat2(c21,-s21,s21,c21);
                folio21Local.xz=hinge21+turn21*(folio21Local.xz-hinge21);
                folio21N.xz=turn21*folio21N.xz;
                mat3 readRot21=transpose(mat3(rows[b+236].xyz,rows[b+237].xyz,rows[b+238].xyz));
                vec3 pt21=readRot21*folio21Local+vec3(rows[b+236].w,rows[b+237].w,rows[b+238].w);
                vec3 n21=readRot21*folio21N;
                mat3 bodyRot21=transpose(mat3(rows[belt21].xyz,rows[belt21+1].xyz,rows[belt21+2].xyz));
                center21=bodyRot21*pt21+vec3(rows[belt21].w,rows[belt21+1].w,rows[belt21+2].w);
                normal21=bodyRot21*n21;
            }else if(fold21.w>0.){
                vec3 clip21=transpose(rest21)*(pos-mount21);
                float k21=fold21.w*(1.-smoothstep(.074,.193,clip21.y));
                vec3 move21=rest21*vec3(0.,.057,-.036)*k21;
                center21+=vec3(dot(rows[belt21].xyz,move21),dot(rows[belt21+1].xyz,move21),dot(rows[belt21+2].xyz,move21));
            }
        }

        vec4 world21=vec4(pointToWorld(b,center21),1.);
        gl_Position=vec4(dot(rows[b],world21),-dot(rows[b+1],world21),dot(rows[b+2],world21),dot(rows[b+3],world21));
        vNormal=normalize(vec3(dot(rows[b+4].xyz,normal21),dot(rows[b+5].xyz,normal21),dot(rows[b+6].xyz,normal21)));
        vView=rows[b+7].xyz-world21.xyz;
        vTint=tint;vUV=uv;vMode=5;vLocal=folioInk21;studioPart=6;
        return;
    }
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
    // Display-only. garment.ease() provided the stride allowance of a moving
    // thigh before skinning. Remove that allowance only in the planted pose.
    if(tint.a>1.5 && activeMode==1){
        if(pos.y>.50 && pos.y<1.015 && pos.z<.01){
            const vec2 easeGain=vec2(.032/.22,.043/.18);
            vec2 gate=clamp(vec2((1.015-pos.y)/.14,(pos.y-.50)/.20),0.,1.);
            vec2 envelope=gate*gate*(3.-2.*gate);
            vec2 slope=6.*gate*(1.-gate)*vec2(-1./.14,1./.20);
            float ay=envelope.x*envelope.y;
            float day=dot(envelope.yx,slope);
            // z'=z*(1+gain.y*ay*smoothstep(...z...)) is monotone.
            // Solve in rest space. The x stretch uses the same weight.
            float restZ=pos.z/(1.+easeGain.y*ay);
            for(int j=0;j<3;j++){
                float s=clamp((.01-restZ)/.12,0.,1.);
                float w=s*s*(3.-2.*s);
                float dw=-50.*s*(1.-s);
                restZ-=(restZ*(1.+easeGain.y*ay*w)-pos.z)/
                       (1.+easeGain.y*ay*(w+restZ*dw));
            }
            float k=clamp((.01-restZ)/.12,0.,1.);
            float fz=k*k*(3.-2.*k);
            float dfz=-50.*k*(1.-k);
            vec2 stretch=1.+easeGain*ay*fz;
            p.xz=vec2(pos.x/stretch.x,restZ);
            // Undo the normal change as well, or an embossed highlight
            // remains on the stripe even after straightening the silhouette.
            float q=dot(easeGain*p.xz,bindNormal.xz);
            bindNormal.xz*=stretch;
            bindNormal.yz+=q*vec2(day*fz,ay*dfz);
            // Keep 32% for the mesh of the seated thigh panels. A full
            // rollback produces 86 intersecting triangle pairs in this pose.
            vec2 limited=easeGain*.32;
            vec2 guardStretch=1.+limited*ay*fz;
            bindNormal.x/=guardStretch.x;
            bindNormal.z=(bindNormal.z-bindNormal.x*limited.x*p.x*ay*dfz)/
                         (guardStretch.y+limited.y*p.z*ay*dfz);
            bindNormal.y-=dot(limited*p.xz,bindNormal.xz)*day*fz;
            p.xz*=guardStretch;
        }
        // V19 keeps the V18 thigh exactly, including the first row below it.
        if(pos.y>=.57){
            float t=clamp((.92-pos.y)/.68,0.,1.);
            float drape=t*t*(3.-2.*t);
            float dy=-6.*t*(1.-t)/.68;
            float pinch=.097;
            float sx=1.-pinch*drape;
            float sz=1.-.040*drape;
            bindNormal.x/=sx;
            bindNormal.z/=sz;
            bindNormal.y+=dy*(p.x*pinch*bindNormal.x+p.z*.04*bindNormal.z);
            p.x*=sx;
            p.z*=sz;
        }else{
            // 1 = pre-V17 showcase. 0 = original mesh, without the added flare.
            const float hem19Spread=0.;
            float drop=clamp((.94-pos.y)/.81,0.,1.);
            float flare=drop*drop*(2.-drop);
            float slope=-drop*(4.-3.*drop)/.81;
            vec2 taper=vec2(1.),dTaper=vec2(0.);
            if(pos.y>.25){
                // C1 bridge. Match the lower edge and its slope exactly,
                // then blend into V18 before the next row of thigh vertices.
                float t=(.57-pos.y)/.32;
                float q=t*t*(3.-2.*t);
                float dq=-6.*t*(1.-t)/.32;
                float d=(.92-pos.y)/.68;
                float a=d*d*(3.-2.*d);
                float da=-6.*d*(1.-d)/.68;
                taper-=vec2(.097,.040)*a*(1.-q);
                dTaper=vec2(.097,.040)*(a*dq-da*(1.-q));
                const float r=(.94-.25)/.81;
                const float endF=r*r*(2.-r);
                const float endDy=-r*(4.-3.*r)/.81;
                flare=q*endF-.32*t*t*(t-1.)*endDy;
                slope=dq*endF+t*(3.*t-2.)*endDy;
            }
            float width=sqrt(pos.x*pos.x+.0049);
            vec2 offset=hem19Spread*vec2(.108*pos.x/width,.15*pos.z);
            vec2 grad=hem19Spread*vec2(.108*.0049/(width*width*width),.15);
            bindNormal.xz/=taper+flare*grad;
            bindNormal.y-=dot(dTaper*pos.xz+slope*offset,bindNormal.xz);
            p.xz=pos.xz*taper+flare*offset;
        }
    }

    if(activeMode!=2 && tint.a>1.5 && pos.y<.57)
        drape21(p,bindNormal,seconds,activeMode);
    // The upper face only. No helmet, scarf, hood, hands or eyeball deformation.
    if(activeMode<=1 && pos.y>1.725 && pos.y<1.791 && abs(pos.x)<.069 && pos.z<-.085 &&
        (studioPart==4 || (studioPart==3 && uv.x>.50))){
        vec3 m22=(pos-vec3(0.,1.735722,0.))*1000.;
        vec3 delta22=orbitSculpt22(m22);
        // Local inverse transpose of the same displacement field.
        vec3 gradX22=orbitSculpt22(m22+vec3(.33,0.,0.))-delta22;
        vec3 gradY22=orbitSculpt22(m22+vec3(0.,.33,0.))-delta22;
        vec3 gradZ22=orbitSculpt22(m22+vec3(0.,0.,.33))-delta22;
        mat3 J22=mat3(1.)+mat3(gradX22,gradY22,gradZ22)/.33;
        bindNormal=normalize(transpose(inverse(J22))*bindNormal);
        p.xyz+=delta22*.001;
    }
    vec4 obj=vec4(dot(x,p),dot(y,p),dot(z,p),1);
    vec3 n=normalize(vec3(dot(x.xyz,bindNormal),dot(y.xyz,bindNormal),dot(z.xyz,bindNormal)));
    vec4 world=vec4(dot(rows[b+4],obj),dot(rows[b+5],obj),dot(rows[b+6],obj),1);
    gl_Position=vec4(dot(rows[b],world),-dot(rows[b+1],world),dot(rows[b+2],world),dot(rows[b+3],world));
    vNormal=normalize(vec3(dot(rows[b+4].xyz,n),dot(rows[b+5].xyz,n),dot(rows[b+6].xyz,n)));
    vView=rows[b+7].xyz-world.xyz;
    vTint=vec4(tint.rgb,round(tint.a));vUV=uv;vMode=int(rows[b+7].w);
    vLocal=vec4(pos,rows[b+255].x);
    if(activeMode<=0)visibility20.y=((idx>=18380&&idx<18390)||(idx>=19160&&idx<20650))?1.:0.;
    if(activeMode==1){
        visibility20.x=1.-clamp((tint.a-round(tint.a))*4.,0.,1.);
        // Palms and vambraces cast a local soft shadow on the robe. Re-evaluate
        // from this frame's palette after the player rotates the model.
        if(pos.y>.84 && pos.y<1.59 && abs(pos.x)<.25){
            float outer=smoothstep(.166,.25,abs(pos.x));
            float arm=max(sleeve20(b,false,obj.xyz,n),sleeve20(b,true,obj.xyz,n));
            visibility20.y=1.-.57*(1.-outer)*arm;
        }
    }
}
