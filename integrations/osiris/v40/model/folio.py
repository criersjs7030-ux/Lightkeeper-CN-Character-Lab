"""An original eclipse-dial folio. All lengths in millimetres; origin = book centre.
No texture or model imports. The GLB and character accessory share this geometry.
"""
import math,struct,collections
from math import sqrt,cos,sin,pi,tau
# sRGB diffuse, metallic, roughness, linear emission
PALETTE={
 'hide':('231e28',.07,.59,(0,0,0)),
 'steel':('292d38',.68,.4,(0,0,0)),
 'blue':('152638',.28,.38,(0,0,0)),
 'edge':('434456',.59,.35,(0,0,0)),
 'wine':('713340',.11,.57,(0,0,0)),
 'red':('ac4f3f',.12,.48,(0,0,0)),
 'paper':('ba9d73',.21,.57,(0,0,0)),
 'leaf':('e7cf95',.26,.5,(0,0,0)),
 'oxide':('785031',.72,.48,(0,0,0)),
 'gold':('d09849',.82,.31,(0,0,0)),
 'rim':('f3ce83',.84,.23,(0,0,0)),
 'bronze':('997046',.86,.37,(0,0,0)),
 'black':('0a101b',.48,.33,(0,0,0)),
 'iris':('e99439',.41,.22,(.85,.235,.024)),
 'sun':('fff2c5',.08,.19,(1.,.8,.41)),
 'turquoise':('276473',.47,.27,(.028,.12,.135))}
def rgb(k):return tuple(c/255 for c in bytes.fromhex(PALETTE[k][0]))
def linear(c):return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def scale(a,t):return tuple(x*t for x in a)
def unit(v):
    d=sqrt(sum(x*x for x in v));assert d>1.e-8,v
    return scale(v,1/d)
def cross(a,b):return a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def mix(a,b,t):return add(scale(a,1-t),scale(b,t))
def pt(x,y,r,a):return (x+r*cos(a),y+r*sin(a))
def tile(x,y,w,h,c=0):
    a,b,l,r=x-w*.5,x+w*.5,y-h*.5,y+h*.5
    if c<=0:return [(a,l),(b,l),(b,r),(a,r)]
    assert c*2<min(w,h)
    return [(a+c,l),(b-c,l),(b,l+c),(b,r-c),(b-c,r),(a+c,r),(a,r-c),(a,l+c)]
def prism(c,axis,length,ra,rb,n):
    b=unit(axis);vec=(0,1,0) if abs(b[1])<.9 else (1,0,0)
    u=unit(cross(vec,b));v=cross(b,u)
    def section(t,r):
        return [add(add(c,scale(b,t)),add(scale(u,r*cos(i*tau/n)),scale(v,r*sin(i*tau/n))))for i in range(n)]
    return section(-length*.5,ra),section(length*.5,rb)
class Mesh:
    def __init__(self,small=False):
        self.small=small;self.lookup={};self.vertices=[];self.faces=[];self.names=[]
        self.part='folio';self.cull=False
    def face(self,poly,material):
        norm=unit(cross(sub(poly[1],poly[0]),sub(poly[2],poly[0])))
        self.addface([(v,norm) for v in poly],material)
    def addface(self,pairs,mat):
        ids=[]
        for point,n in pairs:
            key=(self.part,mat,*[round(t,6)for t in point],*[round(t,7)for t in n])
            idx=self.lookup.get(key)
            if idx is None:
                idx=len(self.vertices);self.lookup[key]=idx
                self.vertices.append((point,n,mat,self.part))
            ids.append(idx)
        for i in range(1,len(ids)-1):self.faces.append((ids[0],ids[i],ids[i+1]))
    def band(self,p,q,mat):
        assert len(p)==len(q)
        for i in range(len(p)):self.face([p[i-1],p[i],q[i],q[i-1]],mat)
    def column(self,p,q,mat,side=None,cap=True):
        self.band(p,q,side or mat)
        if cap:self.face(p[::-1],side or mat);self.face(q,mat)
    def plaque(self,poly,z0,z1,mat,edge=None,bevel=0.):
        # XY polygon assumed convex except segments deliberately triangulated separately.
        assert z0<z1
        if sum(x*b-y*a for (x,y),(a,b) in zip(poly,poly[1:]+poly[:1]))<0:poly=poly[::-1]
        n=len(poly);ctr=(sum(x for x,y in poly)/n,sum(y for x,y in poly)/n)
        start=[(x,y,z0)for x,y in poly]
        rim=[(x,y,z1-bevel)for x,y in poly]
        self.face(start[::-1],edge or mat)
        self.band(start,rim,edge or mat)
        if bevel>0:
            rad=max(1.,min(math.dist(ctr,v) for v in poly))
            q=[(*mix(v,ctr,min(.25,bevel/rad)),z1) for v in poly]
            self.band(rim,q,edge or mat);rim=q
        self.face(rim,mat)
    def flat(self,p,z,mat):
        q=[(*v,z)for v in p]
        if cross(sub(q[1],q[0]),sub(q[2],q[0]))[2]<0:q.reverse()
        self.face(q,mat)
    def line(self,p,q,width,z,mat):
        dx,dy=unit(sub(q,p))
        a=(-dy*width*.5,dx*width*.5)
        self.flat([sub(p,a),sub(q,a),add(q,a),add(p,a)],z,mat)
    def wire(self,path,r,mat,n=8):
        # Tubular cord fitted to a segmented route.
        prev=None
        for i,p in enumerate(path):
            tangent=unit(sub(path[min(i+1,len(path)-1)],path[max(0,i-1)]))
            side=unit(cross(tangent,(1.,0,0)))
            wid=cross(tangent,side)
            ring=[add(p,add(scale(side,r*cos(k*tau/n)),scale(wid,r*sin(k*tau/n))))for k in range(n)]
            if prev is None:self.face(ring[::-1],mat)
            else:self.band(prev,ring,mat)
            prev=ring
        self.face(prev,mat)
    def cyl(self,c,axis,h,r,m,n=16,top=None,rad2=None):
        a,b=prism(c,axis,h,r,r if rad2 is None else rad2,n);self.column(a,b,top or m,m)
    def disk(self,x,y,r,z0,z1,m,n=24,top=None,rad2=None):
        self.cyl((x,y,(z0+z1)*.5),(0,0,1),z1-z0,r,m,n,top,rad2)
    def ring(self,x,y,r1,r2,z0,z1,m,n=32,edge=None,lo=0,hi=tau):
        # Square or chamfered annular cross section.
        span=hi-lo;assert r2>r1 and z1>z0
        h=min((r2-r1)*.26,(z1-z0)*.6)
        meridian=[(r1,z0),(r2,z0),(r2,z1-h),(r2-h,z1),(r1,z1)]
        if self.small:meridian=[(r1,z0),(r2,z0),(r2,z1),(r1,z1)]
        prev=None
        for i in range(n+1):
            a=lo+span*i/n
            curr=[(*pt(x,y,r,a),z)for r,z in meridian]
            if prev is not None:
                for j in range(1,len(curr)):
                    col=m if j==len(curr)-1 else (edge or m)
                    self.face([prev[j-1],curr[j-1],curr[j],prev[j]],col)
                self.face([prev[-1],curr[-1],curr[0],prev[0]],edge or m)
            elif abs(span-tau)>1.e-6:self.face(curr,edge or m)
            prev=curr
        if abs(span-tau)>1.e-6:self.face(curr[::-1],edge or m)
    def gem(self,x,y,r,z,h):
        n=8 if self.small else 16
        rings=[]
        for rad,z1,twist in [(r,z,0),(.76*r,z+.66*h,pi/n),(.40*r,z+h,0)]:
            rings.append([(*pt(x,y,rad,i*tau/n+twist),z1)for i in range(n)])
        for k in range(2):
            p,q=rings[k:k+2]
            for i in range(n):
                self.face([p[i-1],p[i],q[i]],'iris')
                self.face([q[i],q[i-1],p[i-1]],'iris' if (i%2 or k==0) else 'sun')
        self.face(rings[-1],'sun')
        self.face(rings[0][::-1],'iris')
    def bar(self,a,b,wide,z0,z1,m,n=None):
        dx,dy=unit(sub(b,a));s=(-dy*wide*.5,dx*wide*.5)
        p=[sub(a,s),sub(b,s),add(b,s),add(a,s)]
        if self.small:self.flat(p,z1,m)
        else:self.plaque(p,z0,z1,m,n,min(.27,(z1-z0)*.36))
    def verify(self):
        tri=set();part=collections.Counter()
        for f in self.faces:
            assert len(set(f))==3 and tuple(sorted(f))not in tri
            tri.add(tuple(sorted(f)))
            a,b,c=(self.vertices[i]for i in f)
            area=cross(sub(b[0],a[0]),sub(c[0],a[0]))
            assert dot(area,a[1])>1.e-6,(f,a[3],area,a[1])
            assert a[2:]==b[2:]==c[2:]
            part[a[3]]+=1
        for xyz,n,mat,_ in self.vertices:
            assert abs(dot(n,n)-1)<.0001 and all(math.isfinite(v)for v in xyz)
            assert mat in PALETTE
        return dict(part)

def folio(small=False):
    """Black leather, lacquer ribs, gilt leaves, copper tabs and one sunstone."""
    M=Mesh(small)
    bevel=lambda x:x if not small else 0.
    n=10 if small else 28
    M.part='Leaves'
    # Four individually cut gatherings. The alternate page offsets are geometry.
    bundles=5 if small else 13
    for i in range(bundles):
        z=-14.+28.*i/bundles
        jitter=.38*sin(i*3.34)
        M.plaque(tile(.7+jitter*.5,.21*cos(1.6*i),137.+jitter,189.5,1.5),z,z+28./bundles-.095,'paper' if i%3 else 'leaf','leaf' if i%3 else 'paper',bevel(.125))
    M.part='Cover'
    M.plaque(tile(0,0,148,202,5.5),-19.,-13.95,'hide','oxide',bevel(.85))
    M.plaque(tile(0,0,148,202,5.5),13.95,19.,'hide','oxide',bevel(.9))
    M.plaque(tile(0,0,145,199,6.),18.88,20.05,'steel','bronze',bevel(.48))
    M.plaque(tile(0,0,139,192,8.),19.9,20.92,'blue','edge',bevel(.55))
    M.plaque(tile(0,0,139,192,8.),-20.55,-18.55,'hide','steel')
    M.part='Spine'
    M.cyl((-68.,0.,0.),(0,1,0),198,18.7,'hide',n,'bronze')
    for i in (-1,1):
        M.cyl((-68.,i*96.,0.),(0,1,0),9.,19.65,'gold',n,'rim')
        M.cyl((-68.,i*89.,0.),(0,1,0),3.,19.35,'bronze',n,'oxide')
    for y in (-58,0,58):
        M.cyl((-68.,y,0.),(0,1,0),8.,19.45,'bronze',n,'gold')
        if not small:
            for s in (-1,1):M.cyl((-68.,y+s*3.3,0.),(0,1,0),1.3,19.79,'rim',n)
    M.plaque(tile(-63,0,9.,181.,1.3),19.15,21.65,'wine','bronze',bevel(.75))
    for x in (-68.3,-57.8):
        M.bar((x,-90.),(x,90.),1.25,20.8,21.5,'gold')
    if not small:
        for y in range(-80,81,7):
            M.flat([(-65.,y),(-63.,y+2.75),(-61.,y),(-63.,y-2.25)],21.71,'gold' if y%2 else 'bronze')
    M.part='Guard'
    for s in (-1,1):
        for k in (-1,1):
            X=69.5 if s>0 else -56.4
            Y=k*96.
            def at(u,v):return (X-s*u,Y-k*v)
            M.plaque([at(0,6),at(6,0),at(29,0),at(0,29)],20.45,22.35,'gold','bronze',bevel(.6))
            M.flat([at(4,8),at(8,4),at(21,4),at(4,21)],22.43,'steel')
            M.flat([at(6.2,9.5),at(9.5,6.2),at(15.5,6.2),at(6.2,15.5)],22.5,'rim')
            if not small:
                M.disk(*at(8,8),1.6,22.37,23.15,'oxide',12,'rim',1.2)
            M.bar(at(.0,28),at(0,91),2.03 if small else 1.22,20.86,21.38,'gold')
            M.bar(at(28,0),at(61.8,0),2.03 if small else 1.45,20.86,21.38,'gold')
            M.line(at(5,26),at(5,88),.55,21.06,'bronze')
            M.line(at(26,5),at(61,5),.55,21.06,'bronze')
    cx=6.;cy=10.
    M.part='Feather engraving'
    def plane(x,y):return cx+x,cy+y
    # Swept, staggered pinions protect the lower hemisphere.
    for s in (-1,1):
        for i in range(4):
            x=6.+13.8*i
            top=-29.+2.35*i*i
            end=-89.+7.3*i*i*.65+2.7*i
            a,b,c,d,e=[plane(s*u,y) for u,y in [(x,top),(x+6.9,top+4.),(x+8.,(top+end)*.56),(x-2.2,end),(x-2.3,top-13)]]
            M.plaque([a,b,c,d,e],20.92,22.03,'edge','steel',bevel(.38))
            M.flat([a,c,d],22.10,'bronze' if i%2 else 'gold')
            M.line(a,d,1.58 if small else .84,22.18,'rim')
        # Crest above a spherical instrument.
        a,b,c,d=[plane(s*u,v) for u,v in [(3.,32.),(34.,34.),(47.,64.),(8.,53.)]]
        M.plaque([a,b,c,d],20.94,21.85,'edge','bronze',bevel(.35))
        M.flat([a,c,d],21.94,'bronze')
        M.line(c,a,1.,22.06,'gold')
        M.line(plane(s*4.,65.),plane(s*37.,72.),.94,21.08,'rim')
        M.line(plane(s*5.,61.),plane(s*28.,65.),.56,21.11,'bronze')
        M.flat([plane(s*7.,-79.),plane(s*19.,-70.),plane(s*9.,-83.)],21.08,'gold')
        if not small:
            for i in range(5):
                x=s*(11.+6*i)
                M.disk(cx+x,cy+71.+i*.98,.59,20.91,21.31,'rim',7)
    M.part='Meridian'
    M.plaque([plane(0.,77.),plane(8.,46.),plane(0.,33.),plane(-8.,46.)],20.93,22.55,'rim','bronze',bevel(.59))
    M.flat([plane(0.,68.),plane(4.,46.),plane(-4.,46.)],22.62,'black')
    M.flat([plane(0.,64.),plane(1.85,48.),plane(-1.85,48.)],22.69,'turquoise')
    M.plaque([plane(0.,-98.),plane(-5.5,-84.),plane(0.,-70.),plane(5.5,-84.)],20.92,22.44,'bronze','gold',bevel(.48))
    M.flat([plane(0.,-95.),plane(-2.,-85.),plane(2.,-85.)],22.52,'rim')
    seg=32 if small else 80
    M.disk(cx,cy,45.,21.1,23.3,'black',seg,'steel',44.7)
    M.ring(cx,cy,41.,44.6,23.13,24.25,'gold',seg,'bronze')
    M.ring(cx,cy,37.3,39.4,23.14,24.38,'bronze',seg,'oxide')
    M.disk(cx,cy,35.,23.15,24.12,'black',seg,'blue',34.65)
    for i in range(24 if small else 48):
        a=tau*i/(24 if small else 48)
        major=i%(3 if small else 6)==0
        M.line(pt(cx,cy,33.6 if major else 35.,a),pt(cx,cy,39.75,a),(2.15 if major else 1.14) if small else (1.62 if major else .63),24.47,'rim' if major else 'gold')
        if i%(6 if small else 12)==0:
            p=pt(cx,cy,42.5,a)
            M.disk(*p,1.54,24.16,24.99,'bronze',6 if small else 12,'rim',1.05)
    if not small:
        for rad in (26.7,31.8):
            M.ring(cx,cy,rad,rad+.47,24.08,24.35,'bronze',72,'bronze')
    M.part='Eclipse'
    # The eye has a high arched brow, short lower rim and a luminous mechanical iris.
    for s in (1,-1):
        points=[]
        steps=8 if small else 18
        for i in range(steps+1):
            u=i/steps;h=math.sin(pi*u)**.88
            x=56.*(2*u-1)
            a=(29.2 if s>0 else 22.75);thick=.85+7.8*math.sin(pi*u)**.75
            points.append((plane(x,s*(a*h)),plane(x,s*(a*h-thick))))
        for i in range(steps):
            a,b=points[i];d,c=points[i+1]
            M.flat([a,b,c,d],24.71,'gold' if s>0 else 'bronze')
            M.line(a,d,1.9 if small else 1.18,24.85,'rim')
            if not small:M.line(b,c,.63,24.82,'oxide' if s>0 else 'gold')
    M.disk(cx,cy,19.22,24.52,26.43,'black',seg,'black',18.5)
    M.ring(cx,cy,15.51,18.5,26.31,27.79,'gold',seg,'bronze')
    M.ring(cx,cy,12.,14.44,26.32,27.16,'turquoise',seg,'steel')
    M.ring(cx,cy,8.9,11.8,26.35,28.1,'rim',seg,'bronze')
    M.gem(cx,cy,9.,27.41,5.42)
    M.part='Hinge'
    M.plaque(tile(73.1,9.,4.9,28.,1.9),-18.1,21.05,'bronze','bronze',bevel(.54))
    M.plaque([(59.,9.),(66.,-3.),(74.,-3.),(74.,21.),(66.,21.)],20.88,24.58,'gold','oxide',bevel(.72))
    M.disk(68.5,9.,4.,24.43,25.8,'black',n,'turquoise',3.3)
    M.part='Bookmark'
    for side in (-1,1):
        x=34.+side*5.6
        M.plaque([(x-5.5,-89.),(x-5.55,-116.+4.*side),(x+5.55,-116.-4.*side),(x+5.6,-89.)],.28,1.42,'wine','red')
        M.line((x,-97.),(x,-110.),1.,1.46,'gold')
    if not small:
        M.part='Reverse'
        for side in (-1,1):
            for sy in (-1,1):
                x=side*65;y=sy*88
                M.plaque([(x,y),(x-side*24,y),(x,y-sy*24)],-21.63,-20.47,'bronze','bronze')
        M.ring(0.,0.,31.,32.45,-21.4,-20.31,'gold',72,'gold')
        M.ring(0.,0.,27.,27.8,-21.22,-20.34,'bronze',72)
        # A closed sun on the reverse, calibrated against twelve notches.
        M.disk(0.,0.,9.1,-21.52,-20.38,'oxide',36)
        M.disk(0.,0.,6.7,-21.83,-21.43,'gold',32)
        for i in range(12):
            a=i*tau/12.+pi/2.;long=i%3==0
            M.plaque([pt(0.,0.,11.,a-.145),pt(0.,0.,25.1 if long else 19.7,a),pt(0.,0.,11.,a+.145)],-21.37,-20.45,'gold' if long else 'bronze')
            M.disk(*pt(0.,0.,29.64,a),.93,-21.29,-20.41,'gold',8)
        for dx in (-1,1):
            xx=dx*59.
            M.plaque(tile(xx,0.,.84,134.),-21.13,-20.48,'bronze')
            for dy in (-1,1):
                M.plaque(tile(dx*25.,81.*dy,47.,.89),-21.13,-20.42,'gold')
                M.disk(dx*58.,dy*81.,2.4,-22.05,-21.12,'gold',12)
                M.plaque([(xx,dy*57.),(dx*58.,dy*78.),(dx*37.,dy*79.)],-21.29,-20.41,'bronze')
                M.plaque([(0.,dy*76.),(dx*11.,dy*53.),(0.,dy*34.)],-21.24,-20.48,'bronze')
                M.plaque([(dx*8.,dy*74.),(dx*27.,dy*71.),(dx*14.,dy*58.)],-21.22,-20.52,'gold')
    return M

BASE=(60334,313245)
MATERIALS=list(PALETTE)
def geometry():
    model=folio(True)
    model.part='Belt loops'
    # These two straps pass above the covers before folding around the belt.
    # The lower end lies under the bronze stud. The upper end tucks into the sash.
    for s in (-1,1):
        x=6+s*35
        def rib(u,y,z):return [(u-6.,y,z-1.15),(u-6.,y,z+1.15),(u+6.,y,z+1.15),(u+6.,y,z-1.15)]
        route=[(x,77.,22.25),(x,105.,22.25),(x,114.,19.),(x-s*1.,122.,6.),(x-s*4.,154.,-21.),(x-s*6.,182.,-23.),(x-s*6.,216.,-26.),(x-s*6.,283.,-27.),(x-s*6.,299.,-92.)]
        for i,(p,q) in enumerate(zip(route,route[1:])):
            model.band(rib(*p),rib(*q),'bronze' if i==3 else 'wine')
        model.disk(x,83.,5.1,22.35,24.88,'oxide',9,'rim',4.34)
        model.disk(x,83.,2.93,24.76,25.4,'bronze',9,'gold')
        model.plaque(tile(x,101,15.,6.,1.),20.42,24.02,'gold','bronze')
        model.plaque(tile(x-s*6.,265.,17.,9.,1.),-29.,-24.,'gold','bronze')
    model.verify()
    return model
def axes(angle=43.,cant=-5.,lean=5.3):
    # Y up and -Z forward. x<0 is the character's left hip.
    a=math.radians(angle);tilt=math.radians(lean);c=math.radians(cant)
    h=(-math.cos(a),0.,math.sin(a));top=(0.,1.,0.);out=(-math.sin(a),0.,-math.cos(a))
    up=add(scale(top,math.cos(tilt)),scale(out,-math.sin(tilt)))
    normal=cross(h,up)
    side=add(scale(h,math.cos(c)),scale(up,math.sin(c)))
    vertical=cross(normal,side)
    assert max(abs(dot(x,x)-1.)for x in (side,vertical,normal))<1.e-7
    return side,vertical,normal
def layout(angle=43.,cant=-5.,lean=5.3,x=-.013,y=.882,z=.267,ratio=.754):
    a=math.radians(angle)
    anchor=(-x*math.cos(a)-z*math.sin(a),y,x*math.sin(a)-z*math.cos(a))
    return anchor,axes(angle,cant,lean),ratio*.001

def bake(model,params):
    anchor,basis,unit_scale=layout(**params)
    def rot(xyz):return tuple(sum(l*v for l,v in zip(xyz,col)) for col in zip(*basis))
    return [(add(anchor,scale(rot(p),unit_scale)),rot(n),material,part) for p,n,material,part in model.vertices]
def combine(raw20_bytes,model,options=None):
    tag,nv,ni,j=struct.unpack_from('<4I',raw20_bytes)
    assert tag==0x30443253 and (nv,ni)==BASE and j==68 and len(raw20_bytes)==16+nv*64+ni*4
    vcount=nv+len(model.vertices)
    icount=ni+3*len(model.faces)
    out=bytearray(struct.pack('<4I',tag,vcount,icount,68))
    out.extend(raw20_bytes[16:16+nv*64])
    for p,n,mat,part in bake(model,options or {}):
        _,metal,rough,emit=PALETTE[mat]
        record=struct.pack('<8f16B4f',*p,*n,rough,metal,48,0,0,0,0,0,0,0,255,0,0,0,0,0,0,0,*rgb(mat),float(MATERIALS.index(mat)))
        assert len(record)==64
        out.extend(record)
    out.extend(raw20_bytes[16+nv*64:])
    for a,b,c in model.faces:
        out.extend(struct.pack('<3I',nv+a,nv+b,nv+c))
    assert len(out)==16+vcount*64+icount*4
    return bytes(out)
def build(raw20_bytes):
    return combine(raw20_bytes,geometry())
