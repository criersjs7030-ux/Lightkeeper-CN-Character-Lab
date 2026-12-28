"""Build an optional studio mesh. Keep the base mesh and the FP glove stream intact.
A bounded cubic PN edge is evaluated once per shared position pair. Hard splits keep
the straight edge. A face with one or two chosen edges is split conformingly."""
from pathlib import Path
import sys,math,struct
import hashlib
import numpy as np
dtype=np.dtype([('position','<f4',3), ('normal','<f4',3), ('uv','<f4',2),
                ('joints','u1',8), ('weights','u1',8), ('color','<f4',4)])
assert dtype.itemsize==64
actor=Path(sys.argv[sys.argv.index('--')+1]).read_bytes()
assert struct.unpack_from('<4I',actor)==(0x38534F4D,24277,113319,68)
v=np.frombuffer(actor,dtype=dtype,count=24277,offset=16)
indices=np.frombuffer(actor,dtype='<u4',count=113319,offset=16+64*24277)
def units(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)
def dot(a,b):
    return (a*b).sum(-1)
def normals(p,t):
    tri=p[t]
    return np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
def fragment(t,mid,p):
    # Ordered edges AB, BC, CA. Preserve the original vertex order and normals.
    records=[];owner=[]
    for i,(tri,added) in enumerate(zip(t.tolist(),mid.tolist())):
        n=sum(j!=-1 for j in added)
        a,b,c=tri;d,e,f=added
        if n==0:records.append((a,b,c))
        elif n==3:records.extend(((a,d,f),(b,e,d),(c,f,e),(d,e,f)))
        else:
            if n==1:
                k=next(j for j,m in enumerate(added) if m!=-1)
                a,b,c=tri[k:]+tri[:k]
                d=added[k]
                records.extend(((a,d,c),(d,b,c)))
            else:
                k=(added.index(-1)+1)%3
                a,b,c=tri[k:]+tri[:k]
                d,e,f=added[k:]+added[:k]
                records.append((d,b,e))
                if dot(p[d]-p[c],p[d]-p[c])<dot(p[a]-p[e],p[a]-p[e]):
                    records.extend(((a,d,c),(d,e,c)))
                else:records.extend(((a,d,e),(a,e,c)))
        owner.extend([i]*(n+1))
    return np.array(records,dtype='<u4'),np.array(owner)
def bones(a,b):
    # Unique donor weights; deterministic tie breaking, with a sum of exactly 255.
    n=len(a)
    w=np.zeros((n,68),dtype='int16')
    for x in (a,b): np.add.at(w,(np.arange(n)[:,None],x['joints']),x['weights'])
    which=np.argsort(-w,axis=1,kind='stable')[:,:8]
    weights=np.take_along_axis(w,which,axis=1).astype('float64')
    weights*=255./weights.sum(1,keepdims=True)
    parts=weights.astype(int);extra=255-parts.sum(1)
    rest=np.argsort(-(weights-parts),axis=1,kind='stable')
    rows,cols=np.nonzero(np.arange(8)<extra[:,None])
    parts[rows,rest[rows,cols]]+=1
    which[parts==0]=0
    assert np.all(parts.sum(1)==255) and parts.min()>=0 and parts.max()<=255
    return which,parts
borders=np.array([0,11933,12125,18380,18390,19160,20650,20721,23332,23686,24277])
def make():
    t=indices.reshape(-1,3)
    p=v['position'].astype('float64'); norm=v['normal'].astype('float64')
    assert len(v)==24277 and len(indices)==113319
    tags=np.searchsorted(borders[1:],np.arange(len(v)),side='right')
    assert (tags[t]==tags[t[:,0],None]).all()
    edges,inverse=np.unique(np.sort(t[:,[[0,1],[1,2],[2,0]]].reshape((-1,2)),axis=1),return_inverse=True,axis=0)
    inverse=inverse.reshape(-1,3)
    _,weld=np.unique(np.rint(p*100000).astype('i4'),return_inverse=True,axis=0)
    _,pair,num=np.unique(np.sort(weld.ravel()[edges],axis=1),return_inverse=True,return_counts=True,axis=0)
    pair=pair.ravel();a,b=edges.T
    d=p[b]-p[a];span=np.linalg.norm(d,axis=1)
    n0=norm[a];n1=norm[b];nd=dot(n0,n1)
    material=tags[a]
    # Tails already preserve a tested clearance and their silhouette. Eyes,
    # the feather vanes, fingertips and hard metal need smaller samples.
    lim=np.choose(material,[.019,.019,.011,.028,.018,.028,.017,.010,.0037,.006])
    chosen=(span>lim)|((span>lim*.54)&(nd<.965)&(nd>.29))
    chosen &= (v['color'][a,3]!=2.)
    selected=np.zeros(len(num),bool)
    np.logical_or.at(selected,pair,chosen)
    chosen=selected[pair]
    assert np.all(v['color'][a,3]==v['color'][b,3])
    # Standalone and reference poses land on opposite sides of a few
    # floating-point thresholds. Keep the shader's material cuts identical.
    # Touch only unshared position pairs on connected two-triangle edges.
    counts=np.bincount(inverse.reshape(-1))
    quota=(16164,366,8539,7,388,839,22,3193,368,699)
    score=span/(lim*np.where((nd<.965)&(nd>.29),.54,1.))
    for group,desired in enumerate(quota):
        area=(material==group)&(counts==2)
        difference=desired-int(np.sum(chosen&area))
        if difference==0:continue
        eligible=area&(num[pair]==1)&(chosen==(difference<0))&(v['color'][a,3]!=2.)
        ids=np.flatnonzero(eligible)
        if len(ids)<abs(difference) or abs(difference)>24:
            raise ValueError('Incompatible preview topology')
        rank=np.argsort(abs(1.-score[ids]),kind='stable')
        selected[pair[ids[rank[:abs(difference)]]]]=difference>0
        chosen=selected[pair]
    if np.sum(chosen)!=36057 or np.sum(counts[chosen])!=66642:
        raise ValueError('Unexpected material boundaries')
    bend=(n1*dot(d,n1)[:,None]-n0*dot(d,n0)[:,None])*.125
    length=np.linalg.norm(bend,axis=1)
    # Sharp borders, duplicated UV seams and normals unrelated to the edge
    # are never inflated. Apply only a portion of the analytic displacement.
    soft=(num[pair]==1)&(nd>.42)&(nd<.9998)&(span<.124)
    soft&=(abs(dot(units(d),n0)+dot(units(d),n1))<.42)
    soft&=(abs(dot(units(d),n0))<.71)&(abs(dot(units(d),n1))<.71)
    soft&=(material!=8)
    cap=np.where(material==2,.00138,np.where(material>=7,.00061,.0022))
    strength=np.minimum(.83,np.minimum(cap,span*.052)/(length+1e-15))
    bend*=np.where(soft,strength,0.)[:,None]
    chosen_ids=np.flatnonzero(chosen)
    a=a[chosen];b=b[chosen];n0=n0[chosen];n1=n1[chosen];d=d[chosen];bend=bend[chosen]
    which=np.full(len(edges),-1,np.int32);which[chosen_ids]=len(v)+np.arange(len(a))
    mid=which[inverse]
    vs=np.zeros(len(v)+len(a),dtype=v.dtype)
    vs[:len(v)]=v
    tail=vs[len(v):]
    base=(p[a]+p[b])*.5
    tail['position']=base+bend
    tail['normal']=units(n0+n1)
    unstable=(np.linalg.norm(n0+n1,axis=1)<1e-5)
    tail['normal'][unstable]=n0[unstable]
    tail['uv']=(v['uv'][a]+v['uv'][b])*.5
    tail['color']=(v['color'][a]+v['color'][b])*.5
    tail['joints'],tail['weights']=bones(v[a],v[b])
    refined,owners=fragment(t,mid,vs['position'].astype('float64'))
    face=normals(p,t)
    ref=face[owners]
    ok=dot(ref,ref)>1.e-20
    for _ in range(10):
        tail['position']=base+bend
        new=normals(vs['position'].astype('float64'),refined)
        facing=dot(ref,new)/np.maximum(1e-20,dot(ref,ref))
        bad=ok & ((facing<.093)|(dot(units(ref),units(new))<.78))
        if not bad.any():break
        ids=np.unique(refined[bad]).astype(int)-len(v)
        bend[ids[ids>=0]]=0
    if bad.any():raise AssertionError(('inverted faces',bad.sum(),facing[bad].min()))
    endtags=np.r_[tags,tags[a]]
    assert (endtags[refined]==endtags[refined[:,0],None]).all()
    assert (np.linalg.norm(vs['normal'],axis=1)>.99).all() and np.all(vs['weights'].sum(1)==255)
    assert np.isfinite(vs['position']).all() and np.isfinite(vs['uv']).all()
    assert np.all(np.diff(tags[a])>=0)
    assert np.all((mid>=0)==selected[pair[inverse]])
    # Confirm that every triangle fan still closes on the same position split.
    bounds=(np.searchsorted(tags[a],np.arange(11))+len(v)).tolist()
    info=dict(baseVertices=len(v),baseTriangles=len(t),vertices=len(vs),triangles=len(refined),joints=68,
              curved=int((np.linalg.norm(bend,axis=1)>.00001).sum()),maxOffsetMm=round(1000*np.linalg.norm(bend,axis=1).max(),4),
              softEdgeLimits=bounds,donorIds=borders.tolist(),inversions=int(bad.sum()),
              source=hashlib.sha256(actor).hexdigest())
    print(info,flush=True)
    raw=struct.pack('<4I',0x30443253,len(vs),refined.size,68)+vs.tobytes()+refined.tobytes()
    print('Base studio',hashlib.sha256(raw).hexdigest(),flush=True)
    return raw
raw=make()
from mathutils.bvhtree import BVHTree
from mathutils import Vector
_,nv,ni,_=struct.unpack_from('<4I',raw)
verts=np.frombuffer(raw,dtype=v.dtype,count=nv,offset=16).copy()
faces=np.frombuffer(raw,dtype='<u4',count=ni,offset=16+64*nv).reshape(-1,3)
tags=verts['color'][:,3].copy()
# Ignore alpha cards and the perforated hems: a ray cannot know whether it is
# sampling one of their holes. Also exclude duplicate pupil and eye geometry.
occ=faces[(tags[faces[:,0]]==0)&(verts['position'][faces[:,0],1]>.025)]
tree=BVHTree.FromPolygons(verts['position'].tolist(),occ.tolist(),all_triangles=True)
N=64
pattern=[]
for j in range(N):
    z=math.sqrt((j+.42)/N)
    r=math.sqrt(1-z*z);theta=2.399963229728653*j
    pattern.append((r*math.cos(theta),r*math.sin(theta),z))
def occupied(pos,normal):
    n=Vector(normal).normalized();P=Vector(pos)+n*.0015
    T=n.cross(Vector((0.,1.,0.) if abs(n.y)<.88 else (0.,0.,1.))).normalized()
    B=n.cross(T);occl=0.
    for x,y,z in pattern:
        dst=tree.ray_cast(P,T*x+B*y+n*z,.078)[3]
        if dst is not None:
            occl+=(1.-dst/.078)**1.7
    return occl/N

ao=np.array([occupied(p,n) for p,n in zip(verts['position'].tolist(),verts['normal'].tolist())])
# One ring bilateral in normal space, conserving etched trim.
n=verts['normal']
a,b=faces.reshape(-1),np.roll(faces,-1,axis=1).reshape(-1)
a,b=np.r_[a,b],np.r_[b,a]
w=np.clip((np.sum(n[a]*n[b],axis=1)-.42)/.54,0.,1.)**2
ao=(np.bincount(a,weights=w*ao[b],minlength=nv)+ao*6.)/(6.+np.bincount(a,weights=w,minlength=nv))
ao=np.minimum(.88,ao)
verts['color'][:,3]=tags+ao*.25
assert np.all(np.round(verts['color'][:,3])==tags)
assert not np.isnan(ao).any() and ao.max()<=.88 and ao.max()>.2
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from folio import build
body=raw[:16]+verts.tobytes()+raw[16+64*nv:]
studio=build(body)
assert struct.unpack_from('<4I',studio)==(0x30443253,65761,323082,68)
print('AO',hashlib.sha256(body).hexdigest(),'Studio',hashlib.sha256(studio).hexdigest())
with open('studio20.dat','xb') as fp:fp.write(studio)
