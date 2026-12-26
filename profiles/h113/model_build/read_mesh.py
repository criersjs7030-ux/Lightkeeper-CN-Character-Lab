"""Read the export as NumPy arrays and evaluate a palette in model space."""
import json
from pathlib import Path
import struct
import hashlib
import numpy as np

import os
D=Path(os.environ.get('OSIRIS_BUILD_ROOT','.')).resolve()/'rig'
dtype=np.dtype([('position','<f4',3), ('normal','<f4',3), ('uv','<f4',2),
                ('joints','u1',8), ('weights','u1',8), ('color','<f4',4)])
assert dtype.itemsize==64

def read(tag='osiris'):
    binary=(D/(tag+'.bin')).read_bytes()
    info=json.loads((D/(tag+'.json')).read_text('utf8'))
    assert hashlib.sha256(binary).hexdigest()==info['sha256']
    magic,nv,ni,nb=struct.unpack_from('<4I',binary)
    assert (magic,nv,ni,nb)==(0x38534F4D,info['nv'],info['ni'],info['nb'])
    assert len(binary)==16+nv*64+ni*4+nb*128
    v=np.frombuffer(binary,dtype=dtype,count=nv,offset=16).copy()
    indices=np.frombuffer(binary,dtype='<u4',count=ni,offset=16+nv*64)
    bind,inverse=np.frombuffer(binary,dtype='<f4',offset=16+nv*64+ni*4).reshape(2,nb,4,4)
    assert np.max(np.abs(bind@inverse-np.eye(4)))<.0001
    assert indices.max()<nv and np.max(v['joints'])<nb and np.all(v['weights'].sum(axis=1)==255)
    assert max(abs(np.linalg.norm(v['normal'],axis=1)-1))<.0001
    return info,v,indices,bind,inverse

def deform(v,palette):
    """palette[j] = current_model[j] @ inverse_bind[j], row-major matrices on column vectors."""
    acc=np.einsum('nkij,nk->nij',palette[v['joints']],v['weights']/255.,optimize=True)
    out=v.copy()
    out['position']=np.einsum('nij,nj->ni',acc[:,:3,:3],v['position'])+acc[:,:3,3]
    normal=np.einsum('nij,nj->ni',acc[:,:3,:3],v['normal'])
    out['normal']=normal/np.linalg.norm(normal,axis=1,keepdims=True)
    return out

def write(tag,info,v,indices,bind):
    assert len(v)==info['nv'] and len(indices)==info['ni'] and len(bind)==info['nb']
    assert np.all(np.isfinite(v['position'])) and np.all(np.isfinite(v['normal']))
    data=b''.join([struct.pack('<4I',0x38534F4D,len(v),len(indices),len(bind)),v.astype(dtype).tobytes(),
                   indices.astype('<u4').tobytes(),bind.astype('<f4').tobytes(),np.linalg.inv(bind).astype('<f4').tobytes()])
    (D/(tag+'.bin')).write_bytes(data)
    info.update(label=tag,minimum=v['position'].min(axis=0).tolist(),maximum=v['position'].max(axis=0).tolist(),
                sha256=hashlib.sha256(data).hexdigest())
    (D/(tag+'.json')).write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
    read(tag)

if __name__=='__main__':
    info,v,idx,bind,inverse=read()
    _,relaxed,idxrel,pose,_=read('relaxed')
    assert np.array_equal(idx,idxrel)
    check=deform(v,pose@inverse)
    print('Maximum error (m)',np.linalg.norm(check['position']-relaxed['position'],axis=1).max())
