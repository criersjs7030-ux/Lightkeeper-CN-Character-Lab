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
