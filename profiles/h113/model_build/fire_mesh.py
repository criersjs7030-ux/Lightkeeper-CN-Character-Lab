"""Build the separate, four-influence Osiris mesh for the native fire layer."""
import struct
import numpy as np

from read_mesh import D as ROOT
N = 2048
B0 = np.dtype([("xyz","<f4",3),("color","u1",4),("uv","<f4",2)])
SRC = np.dtype([("p","<f4",3),("n","<f4",3),("uv","<f4",2),
                ("j","u1",8),("w","u1",8),("tint","<f4",4)])


def alpha_at(alpha, v):
    u = np.clip(v[...,6:8]*N-.5, 0, N-1.001)
    x,y = np.moveaxis(u.astype(np.int32),-1,0)
    dx,dy = np.moveaxis(u,-1,0)
    dx,dy = dx-x,dy-y
    return ((1-dy)*((1-dx)*alpha[y,x]+dx*alpha[y,x+1])
            +dy*((1-dx)*alpha[y+1,x]+dx*alpha[y+1,x+1]))


def edge_nodes(v, edges, alpha=None, threshold=None):
    # Unique per source edge, preserving hard normals and UV seams.
    pair, ids = np.unique(np.sort(edges.reshape(-1,2),axis=1),axis=0,return_inverse=True)
    a,b = v[pair[:,0]],v[pair[:,1]]
    if alpha is None:
        nodes = (a+b)*.5
    else:
        side = alpha_at(alpha,a)>=threshold
        lo,hi = a[:,:8],b[:,:8]
        t0,t1 = np.zeros(len(a)),np.ones(len(a))
        for _ in range(6):
            t = (t0+t1)*.5
            same = (alpha_at(alpha,lo+(hi-lo)*t[:,None])>=threshold)==side
            t0,t1 = np.where(same,t,t0),np.where(same,t1,t)
        nodes = a+(b-a)*((t0+t1)*.5).astype(np.float32)[:,None]
    return np.concatenate([v,nodes]),len(v)+ids.reshape(edges.shape[:-1])


def trim(v,tri,alpha,threshold,step):
    # Whole opaque/transparent UV boxes need no further tests. The one
    # texel halo includes all four texels of the shader's bilinear filter.
    sat = np.pad((alpha>=threshold).cumsum(0,dtype=np.int32).cumsum(1,dtype=np.int32),((1,0),(1,0)))
    done=[]
    while len(tri):
        uv = np.clip(v[tri,6:8]*N-.5,0,N-1.001)
        x0,y0 = uv.min(1).astype(np.int32).T
        x1,y1 = (uv.max(1).astype(np.int32)+2).T
        covered = sat[y1,x1]-sat[y1,x0]-sat[y0,x1]+sat[y0,x0]
        solid = covered==(x1-x0)*(y1-y0)
        done.append(tri[solid])
        uncertain = (~solid)&(covered>0)
        split = uncertain & (np.maximum(x1-x0,y1-y0)>step+2)
        leaf = tri[uncertain & ~split]
        if len(leaf):
            inside = alpha_at(alpha,v[leaf])>=threshold
            count = inside.sum(1)
            done.append(leaf[count==3])
            # Clip a triangle to a triangle or a quad. Cyclic rotation
            # preserves winding for both the unique positive and negative.
            for keep in (1,2):
                mask = count==keep
                if not np.any(mask):
                    continue
                i = (inside[mask] if keep==1 else ~inside[mask]).argmax(1)
                a,b,c = np.take_along_axis(leaf[mask],(i[:,None]+np.arange(3))%3,axis=1).T
                v,mid = edge_nodes(v,np.stack([a,b,a,c],1).reshape(-1,2,2),alpha,threshold)
                ab,ac = mid.T
                if keep==1:
                    done.append(np.stack([a,ab,ac],1))
                else:
                    done.extend([np.stack([ab,b,c],1),np.stack([ab,c,ac],1)])
        if not split.any():
            break
        a,b,c = tri[split].T
        v,mid = edge_nodes(v,np.stack([a,b,b,c,c,a],1).reshape(-1,3,2))
        ab,bc,ca = mid.T
        tri = np.concatenate([np.stack(t,1) for t in
                              ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca))])
    return v,np.concatenate(done)


def unit(a):
    return a/np.maximum(1e-12,np.linalg.norm(a,axis=1,keepdims=True))


def tangents(v,tri):
    # Build an orthonormal normal/tangent frame for locations 3 and 4.
    n = unit(v[:,3:6])
    a,b,c = v[tri,:8].transpose(1,0,2)
    q,r = b-a,c-a
    det = q[:,6]*r[:,7]-q[:,7]*r[:,6]
    sign = np.sign(det[:,None])
    s = unit(q[:,:3]*r[:,7:8]-r[:,:3]*q[:,7:8])*sign
    t = unit(r[:,:3]*q[:,6:7]-q[:,:3]*r[:,6:7])*sign
    tx,ty = np.zeros_like(n),np.zeros_like(n)
    for ids in tri.T:
        np.add.at(tx,ids,s)
        np.add.at(ty,ids,t)
    tx -= n*np.sum(tx*n,axis=1,keepdims=True)
    bad = np.linalg.norm(tx,axis=1)<1e-5
    tx[bad] = np.cross(n[bad],np.eye(3)[np.abs(n[bad]).argmin(1)])
    tx = unit(tx)
    hand = np.where(np.sum(np.cross(n,tx)*ty,axis=1)<0,-1,1)
    return np.rint(np.clip(np.column_stack([n,np.ones(len(v)),tx,hand]),-1,1)*32767).astype("<i2")


def build():
    raw=(ROOT/"actor.dat").read_bytes()
    magic,nv,ni,nb=struct.unpack_from("<4I",raw)
    assert (magic,nb)==(0x38534f4d,68) and len(raw)==16+nv*64+ni*4
    src=np.frombuffer(raw,SRC,nv,16)
    ix=np.frombuffer(raw,"<u4",ni,16+nv*64).reshape(-1,3)
    assert ix.max()<nv and (src["w"].sum(1)==255).all() and src["j"].max()<nb
    typ=src["tint"][ix,3]
    assert np.all(typ==typ[:,:1]) and np.isin(typ,[0,1,2]).all()
    alpha=np.fromfile(ROOT/"atlas.rgba",np.uint8).reshape(N,N,4)[:,:,3]
    weights=np.zeros((nv,nb),np.float32)
    np.add.at(weights,(np.arange(nv)[:,None],src["j"]),src["w"])
    data=np.column_stack([src["p"],src["n"],src["uv"],weights])
    assert np.isfinite(data).all()
    for step in (4,5,6,8,10,12):
        v=data
        groups=[ix[typ[:,0]==0]]
        for material,cut in ((1,.39),(2,.50)):
            v,g=trim(v,ix[typ[:,0]==material],alpha,cut*255,step)
            groups.append(g)
        used,remap=np.unique(np.concatenate(groups),return_inverse=True)
        if len(used)<=120000 and remap.size<600000:
            break
    v=v[used]
    tri=remap.reshape(-1,3).astype("<u4")
    assert len(v)<=120000 and tri.size<600000 and len(used)>nv*.8
    assert (used[tri[:len(groups[0])]]==groups[0]).all()
    b0=np.empty(len(v),B0)
    b0["xyz"],b0["color"],b0["uv"]=v[:,:3],255,v[:,6:8]
    b1=tangents(v,tri)
    j=np.argsort(-v[:,8:],axis=1,kind="stable")[:,:4]
    w=np.take_along_axis(v[:,8:],j,axis=1)
    w*=255./w.sum(1,keepdims=True)
    quant=np.floor(w).astype(np.int32)
    order=np.argsort(quant-w,axis=1)
    for i in range(4):
        rows=quant.sum(1)<255
        quant[rows,order[rows,i]]+=1
    j[quant==0]=0
    b2=np.column_stack([quant,j]).astype(np.uint8)
    # Keep the exact packed weights/joints for original vertices, including ties.
    old=used[used<nv]
    assert not src["w"][:,4:].any()
    b2[:len(old),:4]=src["w"][old,:4]
    b2[:len(old),4:]=src["j"][old,:4]
    out=struct.pack("<4I",0x3852464d,len(v),tri.size,0)+b0.tobytes()+b1.tobytes()+b2.tobytes()+tri.tobytes()
    assert len(out)==16+len(v)*48+tri.size*4 and tri.max()<len(v)
    assert (b2[:,:4].sum(1)==255).all() and b2[:,4:].max()<nb
    assert np.all(np.abs(np.linalg.norm(b1[:,:3].astype(float),axis=1)-32767)<2)
    path=ROOT/"fire_mesh.dat"
    path.write_bytes(out)
    assert path.read_bytes()==out
    print("step",step,"vertices",len(v),"indices",tri.size,"triangles by material",
          [len(i) for i in groups],"bytes",len(out))


if __name__=="__main__":
    build()
