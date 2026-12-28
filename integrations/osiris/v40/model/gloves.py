"""Create an FP-only PN edge subdivision for the two glove meshes.
No changes to the full-body mesh, hard-shell ornaments or third-person rig.
No import, change or export of the game's geometry."""
from pathlib import Path
from collections import Counter,defaultdict
import math,struct,json,hashlib
import sys
H=Path.cwd()
d=Path(sys.argv[1]).read_bytes()
assert struct.unpack_from('<4I',d)==(944983885,24277,113319,68)
vf=struct.Struct('<8f16B4f')
assert vf.size==64
vs=[vf.unpack_from(d,16+vf.size*i) for i in range(24277)]
ix=struct.unpack_from('<113319I',d,16+vf.size*len(vs))
# Derive the two index lists from the same joint groups as the V12 preview.
groups=({49,52,27,16,0,10,24,3,26,40,62,58,14,46,36,17,18,64,61,
         22,21,25,55,2,23,7,51,47,9,43,1,19,50,31,15,34,54,57},
        {5,20,39,48,4,41,11,28,60,65,33})
ids=[]
for group in groups:
    inside=[all(j in group or not w for j,w in zip(row[8:16],row[16:24])) for row in vs]
    for index in range(0,len(ix),3):
        tri=ix[index:index+3]
        if all(inside[j] for j in tri):ids.extend(tri)
assert len(ids)==40740+13068 and ids[:15684]==list(ix[8118:23802])
legs=ids[40740:]
glove=[tuple(ids[j:j+3]) for j in range(0,15684,3)]
assert set(ids[:15684])==set(range(1522,4674))
assert not set(ids[15684:]) & set(ids[:15684])
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def minus(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))
def unit(a):return mul(a,1/max(1.e-22,norm(a)))
def cross(a,b):return (a[1]*b[2]-b[1]*a[2],a[2]*b[0]-b[2]*a[0],a[0]*b[1]-a[1]*b[0])
def normal(face):
    a,b,c=(vs[i][:3] for i in face)
    return cross(minus(b,a),minus(c,a))
def key(i):return tuple(round(q*1e6) for q in vs[i][:3])
def pair(i,j):return tuple(sorted((i,j)))
def weight(i):
    v=vs[i]
    return {a:b for a,b in zip(v[8:16],v[16:24]) if b}
dup=defaultdict(list)
sides=defaultdict(list)
for i in range(1522,4674):dup[key(i)].append(i)
for face in glove:
    for a,b in zip(face,face[1:]+face[:1]):sides[pair(key(a),key(b))].append(unit(normal(face)))
for rows in dup.values():
    assert all(weight(i)==weight(rows[0]) for i in rows)
assert all(len(rows) in (1,2) for rows in sides.values())
def skin(i,j):
    t=Counter(weight(i));t.update(weight(j))
    assert len(t)<=8 and sum(t.values())==510
    # Keep a valid zero bone number (left index finger). Round the half units
    # with deterministic tie breaking so seams share identical skin weights.
    q=sorted(t.items(),key=lambda v:(-v[1],v[0]))
    wt=[v//2 for k,v in q]
    for a in [n for n,(_,v) in enumerate(q) if v%2][:255-sum(wt)]:wt[a]+=1
    assert sum(wt)==255
    return tuple([k for k,v in q]+[0]*(8-len(q))+wt+[0]*(8-len(q)))
geo={}
flags=Counter()
def calc(pairkey):
    i,j=[dup[k][0] for k in pairkey]
    a,b=vs[i][:3],vs[j][:3]
    na,nb=vs[i][3:6],vs[j][3:6]
    d=minus(b,a);length=norm(d)
    flip=sides[pairkey]
    # Cubic PN edge evaluated at the midpoint. At a seam use the same
    # geometry for both UV charts, but keep their original UV interpolation.
    dv=mul(minus(mul(nb,dot(d,nb)),mul(na,dot(d,na))),.125)
    limit=min(.00056,.083*length)
    if len(flip)==1 or dot(*flip)<.5 or length<1.e-7:
        dv=(0.,0.,0.);flags['locked']+=1
    elif norm(dv)>limit:dv=mul(dv,limit/norm(dv));flags['capped']+=1
    return add(mul(add(a,b),.5),dv),unit(add(na,nb)),skin(i,j),norm(dv)
for k in sides:geo[k]=calc(k)
cache={}
def vertex(a,b):
    k=pair(a,b)
    if k in cache:return cache[k]
    p,n,s,dist=geo[pair(key(a),key(b))]
    uv=mul(add(vs[a][6:8],vs[b][6:8]),.5)
    tint=mul(add(vs[a][24:28],vs[b][24:28]),.5)
    v=(*p,*n,*uv,*s,*tint)
    i=len(vs);vs.append(vf.unpack(vf.pack(*v)));cache[k]=i
    return i
def build():
    refined=[];bad=set()
    for a,b,c in glove:
        i,j,k=vertex(a,b),vertex(b,c),vertex(c,a)
        before=normal((a,b,c))
        for face in [(a,i,k),(b,j,i),(c,k,j),(i,j,k)]:
            if dot(normal(face),before)<=.035*dot(before,before):
                bad.update((pair(key(a),key(b)),pair(key(b),key(c)),pair(key(c),key(a))))
            refined.extend(face)
    return refined,bad
for _ in range(10):
    del vs[24277:];cache.clear()
    fine,bad=build()
    if not bad:break
    for k in bad:
        a,b=[dup[i][0] for i in k]
        geo[k]=(mul(add(vs[a][:3],vs[b][:3]),.5),*geo[k][1:3],0.)
else:raise ValueError('triangle inversion unresolved')
arms=fine+ids[15684:40740]
left=[i for j in range(0,len(arms),3) if vs[arms[j]][0]<0 for i in arms[j:j+3]]
for a,b in cache:
    v=vs[cache[a,b]]
    assert abs(norm(v[3:6])-1.)<1.e-5 and sum(v[16:24])==255
    assert all(0<=i<68 for i in v[8:16])
assert (len(vs),len(arms),len(legs),len(left))==(32631,87792,13068,45030)
assert len(geo)==7862
allix=arms+legs+left
assert max(allix)<len(vs) and min(allix)>=0
header=struct.pack('<4s4I',b'FP17',len(vs),len(arms),len(legs),len(left))
data=header+b''.join(vf.pack(*v) for v in vs)+struct.pack('<%dI'%len(allix),*allix)
assert data[20:20+24277*64]==d[16:16+24277*64]
def put(name,b):
    out=H/name
    assert out.resolve()==out and (not out.exists() or out.stat().st_nlink==1)
    out.write_bytes(b);assert out.read_bytes()==b
put('gloves.dat',data)
stats={'source':hashlib.sha256(d).hexdigest(),'fp':hashlib.sha256(data).hexdigest(),'original_vertices':24277,
       'additional_vertices':len(cache),'glove_triangles_before':len(glove),'glove_triangles_after':len(fine)//3,
       'seam_edges_paired':len(cache)-len(geo),'max_outward_mm':max(v[3] for v in geo.values())*1000,
       'wrist_open_edges':sum(len(v)==1 for v in sides.values()),'bad_normals':len(bad),'left_indices':len(left),
       'arm_indices':len(arms),'leg_indices':len(legs),'rules':dict(flags)}
put('geometry.json',json.dumps(stats,indent=2).encode())
print(stats)
