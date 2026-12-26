"""Fit the supplied FBX, ease the split hem and remap skinning to 68 slots."""
from pathlib import Path
import math
import struct
import sys
from hashlib import sha256

from read_mesh import D, read, deform, write, np, json

def hierarchy(x):
    if x[16:28] != b"CHAR::ANIM\x04\0":
        raise ValueError("Unexpected animation format")
    n, = struct.unpack_from("<H", x, 48)
    if n != 335:
        raise ValueError("Expected the 335-bone Sjur face clip")
    q = 50
    bones = []
    for i in range(n):
        size = x[q]
        label = x[q+1:q+1+size].decode("ascii")
        parent, = struct.unpack_from("<h", x, q+size+1)
        if (i == 0 and parent != -1) or (i > 0 and not 0 <= parent < i):
            raise ValueError("Unexpected hierarchy")
        bones.append((label, parent))
        q += size + 3
    return (q + 15) & ~15, bones


def static_tracks(x, offset, count):
    # ACL transform clip. Only handle the constant-track variant in this file.
    length, _, tag, variant, n, frames, hz, flags = struct.unpack_from("<6IfI", x, offset)
    if tag != 0xAC11AC11 or variant != 0x0c000007 or n != count or flags != 62 or offset+length > len(x):
        raise ValueError("Unexpected ACL header or size")
    tr = offset + 32
    _, anim, _, _, _, rc, tc, sc, _, _, states, values, end = struct.unpack_from("<13I", x, tr)
    word_count = (n + 15) // 16
    if anim or sc or (rc+tc)*12 != end-values or values-states != 8*word_count:
        raise ValueError("Dynamic or scaled tracks are unsupported")

    def state(base, expected):
        words = struct.unpack_from(f"<{word_count}I", x, base)
        bits = [(words[i//16] >> (30-2*(i%16))) & 3 for i in range(n)]
        if set(bits) - {0, 1} or sum(bits) != expected:
            raise ValueError("Unexpected track state")
        return bits

    has_q = state(tr+states, rc)
    has_t = state(tr+states+4*word_count, tc)
    # Rotation triples grouped x0..3, y0..3, z0..3. Last group may be short.
    qbuf = struct.unpack_from(f"<{rc*3}f", x, tr+values)
    r = iter(tuple(qbuf[3*g+k*min(4, rc-g)+j] for k in range(3))
             for g in range(0, rc, 4) for j in range(min(4, rc-g)))
    t = iter(struct.unpack_from("<3f", x, tr+values+12*(rc+i)) for i in range(tc))
    for i in range(n):
        xyz = next(r) if has_q[i] else (0., 0., 0.)
        norm = sum(a*a for a in xyz)
        if not norm <= 1.00001:
            raise ValueError("Impossible quaternion")
        quat = (*xyz, math.sqrt(max(0., 1.-norm)))
        yield quat, next(t) if has_t[i] else (0., 0., 0.)


def affine(q, t):
    x, y, z, w = q
    return [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), t[0]],
            [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), t[1]],
            [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y), t[2]],
            [0, 0, 0, 1]]


def mul(a, b):
    return [[sum(x*y for x,y in zip(row, col)) for col in zip(*b)] for row in a]


def inverse(m):
    return [[m[j][i] for j in range(3)]+[-sum(m[j][3]*m[j][i] for j in range(3))]
            for i in range(3)]+[[0, 0, 0, 1]]


def rest_pose(path):
    x = path.read_bytes()
    offset, bones = hierarchy(x)
    world = []
    all_bones = {}
    for (name, parent), (quat, pos) in zip(bones, static_tracks(x, offset, len(bones)), strict=True):
        local = affine(quat, pos)
        m = local if parent < 0 else mul(world[parent], local)
        world.append(m)
        all_bones[name] = dict(parent=bones[parent][0] if parent >= 0 else None, quat=quat,
                               translation=pos, world=m, inverse=inverse(m))
    shared = json.loads((D.parent/"tps_parents.json").read_text("utf-8"))
    if len(shared) != 104 or any(all_bones[n]["parent"] != p for n,p in shared.items()):
        raise ValueError("Shared parents disagree")
    out = {k:all_bones[k] for k in shared}
    identity_error = max(abs(value - (row == col)) for b in out.values()
                         for row,vals in enumerate(mul(b["world"],b["inverse"]))
                         for col,value in enumerate(vals))
    symmetry = max(abs(out[f"b_l_{n}"]["world"][axis][3] - sign*out[f"b_r_{n}"]["world"][axis][3])
                   for n in ("hand","forearm","foot","calf","thigh","upperarm","clav","toe")
                   for axis,sign in enumerate((-1, 1, 1)))
    feet = max(abs(out[f"b_{side}_heel_contact_null"]["world"][1][3]) for side in ("l","r"))
    height = out["b_head_null"]["world"][1][3]
    if identity_error > 1e-4 or symmetry > .001 or feet > .001 or not 1.80 < height < 1.85:
        raise ValueError((identity_error, symmetry, feet, height))
    print(f"{len(bones)} static transforms, {len(out)} shared joints. Height {height:.6f} m. "
          f"Max inverse error {identity_error:.6g}, symmetry error {symmetry:.6g} m, foot error {feet:.6g} m")
    return out




def build(ref=None):
    def generated_pose():
        """Analytic two-sided stance for previewing a package without any client clip."""
        parents=json.loads((D.parent/'tps_parents.json').read_text('utf8'))
        custom={'b_head':(np.eye(3),np.array([0.,-.026,0.]))}
        def rigid(base,R,p):
            return R, p-R@src[base]
        for side,sign in [('l',1), ('r',-1)]:
            tag='b_'+side+'_'
            upper,fore,hand,hip,knee,foot=[tag+n for n in ('upperarm','forearm','hand','thigh','calf','foot')]
            # Align the forearm toward the front and roll the palm inwards.
            shoulder_dir=norm(np.array([sign*.51,-.38,-.78]))
            elbow_dir=norm(np.array([sign*.27,-.85,-.47]))
            def frame(x,y):
                z=norm(np.cross(x,y))
                return np.column_stack([x,np.cross(z,x),z])
            old=frame(norm(src[hand]-src[fore]),np.array([0.,1.,0.]))
            new=frame(elbow_dir,np.array([sign*.34,.64,-.76]))
            palm=new@old.T
            arm=swing(palm@(src[fore]-src[upper]),shoulder_dir)@palm
            elbow=src[upper]+arm@(src[fore]-src[upper])
            custom[upper]=rigid(upper,arm,src[upper])
            custom[fore]=rigid(fore,palm,elbow)
            # Keep feet flat, separate legs and let knee flexion set the calf axis.
            h=np.array([sign*.112,-.03,src[hip][2]])
            k=np.array([sign*.147,-.032,src[knee][2]+.002])
            f=np.array([sign*.173,.041,src[foot][2]+.0016])
            custom[hip]=rigid(hip,swing(src[knee]-src[hip],k-h),h)
            custom[knee]=rigid(knee,swing(src[foot]-src[knee],f-k),k)
            custom[foot]=rigid(foot,np.eye(3),f)
        pose={}
        inherit={}
        for n,p in parents.items():
            rot,shift=custom.get(n,inherit.get(p,(np.eye(3),np.zeros(3))))
            inherit[n]=(rot,shift)
            m=np.eye(4)
            m[:3,:3]=rot
            m[:3,3]=rot@src[n]+shift
            pose[n]=m
        return pose


    # Fit the palm as a rigid transformation and solve each limb recursively.
    info,v,indices,bind,_=read('osiris')
    bones=info['bones']
    # Transform reference joint frames to our model space: (x,y,z) -> (x,-z,y).
    C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]],float)

    N={b['name']:b['id'] for b in bones}
    src={n:bind[i,:3,3].astype(float) for n,i in N.items()}

    I=np.eye(3)
    def norm(x):
        assert np.linalg.norm(x)>1.e-7
        return x/np.linalg.norm(x)
    def swing(a,b):
        u=norm(a); v=norm(b)
        x,y,z=np.cross(u,v)
        k=np.array([[0,-z,y],[z,0,-x],[-y,x,0]],float)
        assert 1+u@v>1.e-6
        return I+k+k@k/(1+u@v)
    def fit(o,keys):
        a=np.array([src[k]-src[o] for k in keys])
        b=np.array([dst[k]-dst[o] for k in keys])
        u,_,vt=np.linalg.svd(b.T@a)
        r=u@vt
        assert np.linalg.det(r)>.9999
        return r,max(np.linalg.norm(b-a@r.T,axis=1))
    def toward(n,child,R=I):
        return swing(R@(src[child]-src[n]),dst[child]-dst[n])@R
    def motion(o,R=I,p=None):
        if p is None:p=dst[o]
        a=np.eye(4)
        a[:3,:3]=R
        a[:3,3]=p-R@src[o]
        return a
    # Preserve local face, torso and cloth dimensions. These rigs do not share spine pivots.
    if ref is not None:
        tps=rest_pose(ref)
        T={k:C@np.asarray(b['world']) for k,b in tps.items()}
        method="Shared TPS reference pose"
    else:
        T=generated_pose()
        method="Standalone FBX alignment"
    dst={n:w[:3,3] for n,w in T.items()}
    skin={'b_head':motion('b_head')}
    quality={}
    digits=('thumb','index','middle','ring','pinky')
    for side in ('l','r'):
        pre='b_'+side+'_'
        clav,up,fore,hand=[pre+k for k in ('clav','upperarm','forearm','hand')]
        palm,err=fit(hand,[fore]+[pre+k+'_1' for k in digits])
        assert err<.0005
        quality[side+'_palm_fit_m']=float(err)
        r=T[up][:3,:3]@T[fore][:3,:3].T@palm
        skin[clav]=motion(clav,toward(clav,up))
        skin[up]=motion(up,toward(up,fore,r))
        skin[fore]=motion(fore,palm)
        skin[hand]=motion(hand,palm)
        for digit in digits:
            R=palm
            for i in range(1,4):
                name=pre+digit+'_'+str(i)
                nxt=pre+digit+'_'+(str(i+1) if i<3 else 'null')
                R=toward(name,nxt,R)
                skin[name]=motion(name,R)
        thigh,calf,foot=[pre+k for k in ('thigh','calf','foot')]
        skin[thigh]=motion(thigh,toward(thigh,calf))
        skin[calf]=motion(calf,toward(calf,foot))
        skin[foot]=motion(foot)
    # Parent fallback for secondary chains. Unmatched face and cloth bones keep local rest offsets.
    P=np.repeat(np.eye(4)[None,...],len(bones),axis=0)
    newbind=np.zeros_like(P)
    for i,b in enumerate(bones):
        k=b['name']
        p=b['parent']
        if k in skin:P[i]=skin[k]
        elif p>=0:P[i]=P[p]
        newbind[i]=T[k] if k in T else P[i]@bind[i]
        if k not in T:
            # The original FBX carries up to 3.2e-5 of shear on helper transforms.
            U,_,Vt=np.linalg.svd(newbind[i,:3,:3])
            newbind[i,:3,:3]=U@Vt
        b['head']=newbind[i,:3,3].tolist()
        b['tail']=(newbind[i,:3,3]+P[i,:3,:3]@(np.array(b['tail'])-src[k])).tolist()
        b['tps_driver']=k if k in T else bones[p]['tps_driver']
        b['tps_index']=list(T).index(b['tps_driver'])
    out=deform(v,P)
    assert np.allclose(newbind[:,:3,:3].transpose(0,2,1)@newbind[:,:3,:3],I,atol=1.e-5)
    assert (out['position'][:,2].min()>-.05 and 1.90<out['position'][:,2].max()<2.05)
    # Compare the estimated arm reach with the measured joints as well as local triangle stretching.
    for side in ('l','r'):
        pre='b_'+side+'_'
        for bone,child in (('upperarm','forearm'),('forearm','hand')):
            pred=P[N[pre+bone]]@np.r_[src[pre+child],1.]
            quality[side+'_'+bone+'_end_m']=float(np.linalg.norm(pred[:3]-dst[pre+child]))
            assert quality[side+'_'+bone+'_end_m']<.0005
    def edge_lengths(x):
        pos=x['position'][indices].reshape(-1,3,3)
        return np.linalg.norm(pos-np.roll(pos,1,axis=1),axis=2)
    a=edge_lengths(v);b=edge_lengths(out)
    quality['edge_abs_delta_p95_m']=float(np.percentile(abs(a-b),95))
    quality['edge_abs_delta_p99_m']=float(np.percentile(abs(a-b),99))
    quality['edge_abs_delta_max_m']=float(abs(a-b).max())
    if ref is not None:
        quality['tps_source_sha256']=sha256(ref.read_bytes()).hexdigest()
    info.update(pose=method,
        quality=quality,tps_to_model=C.tolist(),tps_bones=list(T))
    write('tps',info,out,indices,newbind)
    print('Fit',quality,'bbox',info['minimum'],info['maximum'])

    np.save(D/'tps_pose.npy',P,allow_pickle=False)

    # Switch from Blender +Z up to the actor palette's +Y up frame.
    info,v,idx,B,inv=read('tps')
    basis=np.array([[-1.,0.,0.],[0.,0.,1.],[0.,1.,0.]])
    change=np.eye(4);change[:3,:3]=basis
    B=change@B
    v['position']=v['position']@basis.T
    v['normal']=v['normal']@basis.T
    for b in info['bones']:
        for k in ('head','tail'):
            b[k]=(basis@b[k]).tolist()
    info['tps_to_model']=(change@np.array(info['tps_to_model'])).tolist()
    info['pose']='Estimated character bind'
    info['frame']='Meters, +Y up, -Z forward, -X character left, normal-consistent winding, UV top left, row-major matrices acting on column vectors'
    bones=info['bones']
    def fade(t):
        t=np.clip(t,0.,1.)
        return t*t*(3.-2.*t)
    p=v['position']
    x,y,z=p.copy().T
    cloth=(((v['joints']>=126)&(v['joints']<=137))*v['weights']).sum(axis=1)/255.
    # Keep the front split open; lift the hem clear of the boots, taper below the belt.
    amount=cloth*fade((1.02-y)/.52)
    p[:,0]*=1.-amount*.038
    p[:,2]*=1.-amount*.05
    p[:,1]+=.066*amount*fade((.66-y)/.65)
    # Measured foot and toe centers imply outward yaw near seven degrees.
    foot=(((v['joints']==5)|(v['joints']==13))*v['weights']).sum(axis=1)/255.
    assert bones[5]['name']=='b_l_foot' and bones[13]['name']=='b_r_foot'
    angle=-np.sign(x)*foot*np.deg2rad(7.)
    c=np.cos(angle);sn=np.sin(angle)
    dx=x-.1727*np.sign(x);dz=z-.0409
    p[:,0]+=(c-1)*dx+sn*dz
    p[:,2]+=(c-1)*dz-sn*dx
    p[:,1]+=.0076*foot
    nx,ny,nz=v['normal'].copy().T
    v['normal'][:,0]=nx*c+nz*sn
    v['normal'][:,2]=nz*c-nx*sn
    v['normal']/=np.linalg.norm(v['normal'],axis=1,keepdims=True)
    for b in bones:
        j=b['id']
        if not (5<=j<=10 or 13<=j<=18):continue
        o=np.sign(b['head'][0])
        pivot=np.array([.1727*o,0,.0409])
        theta=np.deg2rad(-7.*o)
        c0=np.cos(theta);s0=np.sin(theta)
        rot=np.array([[c0,0,s0],[0,1,0],[-s0,0,c0]])
        T=np.eye(4)
        T[:3,:3]=rot
        T[:3,3]=pivot-rot@pivot+np.array([0,.0076,0])
        B[j]=T@B[j]
        for k in ('head','tail'):
            b[k]=(rot@np.array(b[k])+T[:3,3]).tolist()
    info['method']=method
    info['approximation']='Body, boot and finger alignment. Skirt follows leg motion.'
    write('game',info,v,idx,B)

    def smooth(t):
        k=max(0.,min(1.,t))
        return k*k*(3.-2.*k)
    def redrape(v):
        out=v.copy()
        source_weight=(((v['joints']>=126)&(v['joints']<=137))*v['weights']).sum(axis=1)/255.
        selection=np.flatnonzero(source_weight>0.)
        for k in selection:
            w=source_weight[k]
            x,y,z=map(float,v['position'][k])
            # A moving leg drives its own open front panel. The continuous back should
            # stay close to the hip at the center seam while clearing the calf.
            center=smooth((z-.06)/.12)*(1-smooth((abs(x)-.045)/.15))
            hinge=smooth((1.01-y)/.24)
            follow=hinge*(.99-.72*center)
            calf=smooth((.66-y)/.23)
            thigh=11 if x>0 else 3
            bins={2:w*(1.-follow),thigh:w*follow*(1.-calf),thigh+1:w*follow*calf}
            for j,q in zip(v['joints'][k],v['weights'][k]):
                if q and not (126<=j<=137):
                    bins[int(j)]=bins.get(int(j),0.)+int(q)/255.
            pairs=sorted([(q,j) for j,q in bins.items() if q>1.e-8],reverse=True)
            assert 0<len(pairs)<=8
            raw=np.array([q*255. for q,j in pairs])
            scaled=np.floor(raw).astype(int)
            scaled[np.argsort(scaled-raw)[:255-sum(scaled)]]+=1
            assert sum(scaled)==255
            out['joints'][k,:]=0
            out['weights'][k,:]=0
            out['joints'][k,:len(pairs)]=[j for q,j in pairs]
            out['weights'][k,:len(pairs)]=scaled
        assert not (((out['joints']>=126)&(out['joints']<=137))*out['weights']).sum()
        return out

    def ease(v,width=.032,depth=.043):
        out=redrape(v)
        source_weight=(((v['joints']>=126)&(v['joints']<=137))*v['weights']).sum(axis=1)/255.
        selection=np.flatnonzero(source_weight>0.)
        for k in selection:
            x,y,z=map(float,v['position'][k])
            amount=source_weight[k]*smooth((1.015-y)/.14)*smooth((y-.50)/.20)*smooth((.01-z)/.12)
            out['position'][k,0]+=amount*width*x/.22
            out['position'][k,2]+=amount*depth*z/.18
            if amount:
                def move(x,y,z):
                    a=source_weight[k]*smooth((1.015-y)/.14)*smooth((y-.50)/.20)*smooth((.01-z)/.12)
                    return np.array([x*(1.+a*width/.22),y,z*(1.+a*depth/.18)])
                pt=np.array([x,y,z],dtype=float)
                jac=np.stack([(move(*(pt+delta))-move(*(pt-delta)))/.0002 for delta in np.eye(3)*.0001],axis=1)
                normal=np.linalg.solve(jac.T,v['normal'][k])
                out['normal'][k]=normal/np.linalg.norm(normal)
        return out

    meta,v,idx,bind,inv=read('game')
    assert meta['bones'][11]['name']=='b_r_thigh'
    assert meta['bones'][3]['name']=='b_l_thigh'
    out=redrape(v)
    meta['approximation']='Skirt uses smoothed pelvis/thigh/calf weight distribution; no cloth simulation.'
    meta['garment_vertices']=int((v!=out).sum())
    write('game_legs',meta,out,idx,bind)
    out=ease(v)
    meta['approximation']='Leg-driven split panels, eased around upper thighs. No simulated cloth.'
    write('game_tailor',meta,out,idx,bind)
    print('Affected skirt vertices:',meta['garment_vertices'])

    def mark_hem(vertices,indices):
        """Run immediately after read('game_tailor') before writing the render-side actor.dat."""
        ids=indices.reshape(-1,3)
        flag=(ids>=5109)&(ids<5285)
        assert np.array_equal(flag.any(axis=1),flag.all(axis=1))
        assert np.array_equal(np.flatnonzero(flag.all(axis=1)),np.arange(8685,8965))
        assert np.array_equal(np.unique(ids[flag]),np.arange(5109,5285))
        vertices['color'][5109:5285,3]=2.0


    # Collapse the expanded helper hierarchy into the renderer's joint slots.
    info,v,idx,*_=read('game_tailor')
    assert info['frame'].startswith('Meters, +Y up, -Z forward, -X')
    mark_hem(v,idx)
    table={'b_pelvis':48,'b_spine_1':4,'b_spine_2':28,'b_spine_3':42,'b_neck_1':66,'b_head':12,'b_l_eye':12,'b_r_eye':12,'RootNode':48}
    mc=[-1]*68
    for a,b in [(48,103),(4,0),(28,1),(42,2),(66,3),(12,4)]:mc[a]=b
    for side,arm,leg,fingers in [('l',[63,49,52,27],[65,39,20,60],[16,0,10,24,3,26,14,46,36,40,62,58,17,18,64]),('r',[59,22,21,25],[5,11,33,41],[55,2,23,7,51,47,19,50,31,9,43,1,15,34,54])]:
        sn='b_'+side+'_'
        for name,bone in zip(['clav','upperarm','forearm','hand','thigh','calf','foot','toe'],arm+leg):table[sn+name]=bone
        table[sn+'shoulder_twist_fixup']=arm[1]
        for name,bone in zip([name+'_'+str(i+1) for name in ['index','middle','pinky','ring','thumb']for i in range(3)],fingers):table[sn+name]=bone
        for j,k in enumerate(arm+fingers[:6]+fingers[9:12]+fingers[6:9]+fingers[12:]):mc[k]=(5 if side=='r' else 25)+j
        for j,k in enumerate(leg):mc[k]=100+([0,7,11,6] if side=='r' else [10,2,1,9])[j]
    lookup=np.zeros(info['nb'],np.uint8)
    slots={**table,'b_neck_2':13,'b_r_wrist_twist_fixup':57,'b_l_wrist_twist_fixup':61}
    (D/'slots.json').write_text(json.dumps({'39021':slots},indent=2),encoding='utf8')
    for k in np.unique(v['joints']):lookup[k]=table[info['bones'][k]['tps_driver']]
    v['joints']=lookup[v['joints']]
    assert all(mc[k]>=0 for k in np.unique(v['joints']))
    (D/'actor.dat').write_bytes(struct.pack('<4I',0x38534f4d,len(v),len(idx),68)+v.tobytes()+idx.tobytes())
    (D.parent/'headers/menu_bind.h').write_text('static const signed char menu_bind[68]={'+','.join(map(str,mc))+'};\n')
    print(len(v),len(idx)//3,len(np.unique(v['joints'])))


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
