"""Build the relaxed stance and retarget two CC0 UAL clips onto the 68-joint rig."""
import argparse
import json
import hashlib
from math import pi, sin, cos, atan2, radians
import os
from pathlib import Path
import struct
import sys
from zipfile import ZipFile
import numpy as np

if __name__ != "__main__":
    raise ImportError("Run motion.py as a build step")
if not __debug__:
    raise SystemExit("Run without -O so geometry checks stay enabled.")
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("out",type=Path,help="Root produced by model_build/build.py")
parser.add_argument("archive",type=Path,help="KinemIQ_Free_Animations_CC0_GLB.zip from v1.0")
args=parser.parse_args()
out=args.out.resolve()
archive=args.archive.resolve()
if archive.stat().st_size != 2224141 or hashlib.sha256(archive.read_bytes()).hexdigest()!='64ca5ab4a92c9da079c5e88ca509391b0a58a24ccf2a1307b16e2f0fc6b23ffc':
    raise SystemExit("Unexpected motion pack. Use the original v1.0 GLB ZIP from KinemIQ.")
os.environ["OSIRIS_BUILD_ROOT"]=str(out)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'model_build'))
from read_mesh import D,read
tps_pose=np.load(out/'rig/tps_pose.npy',allow_pickle=False)
assert D.resolve()==out/'rig'
(out/'headers').mkdir(exist_ok=True)
def rotation(q):
    x,y,z,w=q/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def motion(label):
    filename='GLB/'+label+'.glb'
    with ZipFile(archive) as z:
        assert z.getinfo(filename).file_size<2000000
        d=z.read(filename)
    version,size,n,tag=struct.unpack_from('<III4s',d,4)
    assert d[:4]==b'glTF' and version==2 and size==len(d) and tag==b'JSON'
    g=json.loads(d[20:20+n])
    raw=d[n+28:]
    def accessor(i):
        a=g['accessors'][i]
        b=g['bufferViews'][a['bufferView']]
        assert a['componentType']==5126 and b['buffer']==0 and not b.get('byteStride')
        off=b.get('byteOffset',0)+a.get('byteOffset',0)
        count=a['count']
        return np.frombuffer(raw,dtype='<f4',count=count*{'SCALAR':1,'VEC4':4,'VEC3':3}[a['type']],offset=off).reshape(count,-1)
    nodes=g['nodes']
    anim=g['animations'][0]
    times=accessor(anim['samplers'][0]['input'])[:,0].astype(float)
    keys={}
    for c in anim['channels']:
        s=anim['samplers'][c['sampler']]
        assert s['interpolation']=='LINEAR'
        assert np.array_equal(times,accessor(s['input'])[:,0])
        t=c['target']
        keys[t['node'],t['path']]=accessor(s['output']).astype(float)
    frames={}
    def visit(i,parent):
        node=nodes[i]
        def get(key,default):
            if (i,key) in keys:return keys[i,key]
            return [np.array(node.get(key,default),float)]*len(times)
        value=np.tile(np.eye(4),(len(times),1,1))
        value[:,:3,:3]=np.array([rotation(q) for q in get('rotation',[0,0,0,1])])*np.array(get('scale',[1,1,1]))[:,None,:]
        value[:,:3,3]=get('translation',[0,0,0])
        frames[node['name']]=world=parent@value
        for j in node.get('children',[]):visit(j,world)
    for i in g['scenes'][g['scene']]['nodes']:visit(i,np.eye(4))
    return frames,times

info,v,indices,bind,inverse=read('game_tailor')
orig,_,_,_,inv_orig=read('osiris')
_,_,_,rest,_=read('relaxed')
arm_to_rest=rest.astype(float)@inv_orig
B=np.array([[-1.,0,0,0],[0,0,1,0],[0,1,0,0],[0,0,0,1]])
P=arm_to_rest@np.linalg.inv(tps_pose)
bone=info['bones']
lookup={b['name']:b['id'] for b in bone}
def xyz(name):
    return np.r_[bone[lookup[name]]['head'],1.]
def shift(x=0,y=0,z=0):
    a=np.eye(4)
    a[:3,3]=[x,y,z]
    return a
def pivot(axis,degrees,p=np.zeros(3)):
    m=np.eye(4)
    i=(axis+1)%3;j=(axis+2)%3
    s=sin(radians(degrees));c=cos(radians(degrees))
    m[i,i]=m[j,j]=c;m[i,j]=-s;m[j,i]=s
    m[:3,3]=p[:3]-m[:3,:3]@p[:3]
    return m
table=json.loads((D/'slots.json').read_text('utf8'))['39021']
table.update(b_l_eye=12,b_r_eye=12,RootNode=48,b_l_shoulder_twist_fixup=49,b_r_shoulder_twist_fixup=22)
mapping=np.array([table.get(b['tps_driver'],48) for b in bone])
# Right-handed reverse Z. Choose a centered camera without sourcing any client matrices.
camera=np.array([.12,1.10,8.45])
vp=np.array([[4.1,0.,0.,-.12*4.1],
             [0.,7.35,0.,-1.10*7.35],
             [0.,0.,0.,.10],
             [0.,0.,-1.,8.45]])
world=np.eye(4)[:3]
# The taller helmet, outward boot angles and large wings need space at either end.
root=shift(.12,.054,-.015)@pivot(1,162.)
trans=np.repeat(root[None,...],68,axis=0)
amount=np.zeros((68,2))
for k in (4,28,42,66,12,13,59,63):
    amount[k]=[.001 if k==4 else .002 if k==28 else .0035,.0009]
head=xyz('b_head')
trans[12]=root@pivot(1,12.,head)@pivot(0,-3.,head)
trans[13]=root@pivot(1,5.,head)
for side in ('r','l'):
    tag='b_'+side+'_'
    is_right=side=='r'
    upper=lookup[tag+'upperarm']
    fore=lookup[tag+'forearm']
    elbow=arm_to_rest[fore]@np.r_[orig['bones'][fore]['head'],1.]
    bend=pivot(0,14. if is_right else -4.,B@elbow)
    adduct=pivot(2,-4 if is_right else 5,xyz(tag+'upperarm'))
    for label in ('upperarm','forearm','hand',*[k+'_'+str(j) for k in ('index','middle','ring','pinky','thumb') for j in (1,2,3)]):
        n=tag+label
        idx=table[n]
        local=B@P[lookup[n]]@B.T
        if label!='upperarm':local=bend@local
        trans[idx]=root@adduct@local
        amount[idx]=[.0032,.0007]
pose=np.r_[vp.ravel(),world.ravel(),camera,1.,trans[:,:3,:].ravel()].astype('<f4')
assert len(pose)==848 and np.allclose(np.linalg.det(trans[:,:3,:3]),1.,atol=.0001)
def floats(row):
    return ','.join('0.f' if abs(x)<.00000001 else f'{x:.9e}f' for x in row)
def rows(a,n):
    return ',\n'.join('        '+floats(r) for r in a.reshape(-1,n))
header='''/* Local model stance: generated by preview/motion.py. No client animation data. */
#ifndef LK_V8_IDLE_POSE_H
#define LK_V8_IDLE_POSE_H
#include <math.h>
#include <string.h>
static inline void idle_pose(float *pose, float seconds){
    static const float neutral[848]={
'''+rows(pose,8)+'''
    };
    static const float breath[136]={
'''+rows(amount,8)+'''
    };
    memcpy(pose,neutral,sizeof neutral);
    const float phase=seconds*1.57079632679f;
    const float lift=sinf(phase), rise=sinf(phase+0.36f);
    for(unsigned j=0;j<68;++j){
        float *p=pose+32u+12u*j;
        p[7]+=breath[2*j]*lift;
        p[11]+=breath[2*j+1]*rise;
    }
}
#endif
'''
used=np.frombuffer((D/'actor.dat').read_bytes(),dtype=v.dtype,count=len(v),offset=16)
assert np.allclose(v['position'],used['position'])
assert np.array_equal(mapping[v['joints']],used['joints'])
assert np.isfinite(pose).all()

(out/'headers/idle_pose.h').write_text(header,encoding='ascii',newline='\n')
neutral=pose.astype(float)
basis=neutral[32:].reshape(68,3,4)
basis=np.concatenate([basis,np.broadcast_to([0,0,0,1],(68,1,4))],axis=1)
stage=basis[48]
inv=np.linalg.inv(stage)
bind=inv@basis
lookup=table
skel=info['bones']
bones={b['name']:(bind[lookup[b['name']]] @ np.r_[b['head'],1])[:3] for b in skel if b['name'] in lookup}
relax,t1=motion('Idle_relaxed')
spell,t2=motion('Idle_talking')
def unit(a):
    return a/np.linalg.norm(a)
def axis(a,angle):
    w=angle*.5
    return rotation(np.r_[unit(a)*sin(w),cos(w)])
def pivot(R,c,move=np.zeros(3)):
    b=np.eye(4);b[:3,:3]=R;b[:3,3]=c+move-R@c
    return b
def swing(a,b):
    u,v=unit(a),unit(b)
    assert 1+u@v>1e-6
    return rotation(np.r_[np.cross(u,v),1+u@v])
def point(frame,key,f):
    # GLB faces +Z, target in the actor's local space faces -Z.
    seq=frame[key][:,:3,3]
    x=(f%1)*(len(seq)-1)
    i=int(x);a=x-i
    return (seq[i]*(1-a)+seq[i+1]*a)*[-1.,1.,-1.]
def ease(x):
    x=np.clip(x,0.,1.)
    return x*x*x*(10+x*(-15+x*6))
def window(x,a,b,c,d):
    return ease((x-a)/(b-a))*ease((d-x)/(d-c))
def direction(a,b,x):
    return unit(a*(1-x)+b*x)
def quaternion(r):
    # Rotations are relative to the existing pose. No motion crosses 180 deg.
    q=np.array([r[2,1]-r[1,2],r[0,2]-r[2,0],r[1,0]-r[0,1],1+np.trace(r)])
    q=unit(q)
    assert np.max(abs(rotation(q)-r))<1e-6
    return q
xaxis,yaxis,zaxis=np.eye(3)
chest=bones['b_spine_1']
def group(k):
    if k in (4,28,42,59,63,66,13,12):
        return {4:0,28:1,42:2,59:2,63:2,66:3,13:4,12:5}[k]
    for i,side in enumerate(('l','r')):
        tag='b_'+side+'_'
        if k==lookup[tag+'upperarm']:return i*3+6
        if k==lookup[tag+'forearm']:return i*3+7
        if any(v==k for n,v in lookup.items() if n.startswith(tag) and n[len(tag):].split('_')[0] in ('hand','pinky','thumb','middle','index','ring')):return i*3+8
    return 12
groups=np.array([group(i) for i in range(68)])
def retarget(t):
    f=t/4.
    q=t*pi/6.
    # Inhale is carried by chest/shoulder translation from Idle_relaxed.
    # Slow the clip and keep hips/feet locked to the preview's turntable.
    breath=point(relax,'neck_01',f)-np.mean(relax['neck_01'][:-1,:3,3],axis=0)*[-1,1,-1]
    sway=sin(q-.8)
    lift=window(t,2.35,4.18,7.3,9.42)
    glance=window(t,2.92,4.84,6.9,8.62)
    move=breath*[.5,.85,.42]+np.array([-.019*sway,.002*sin(2*q),-.008*lift])
    def spine(w):
        return pivot(axis(yaxis,np.deg2rad((2.5*sway+4*lift)*w))@axis(xaxis,np.deg2rad((-1.5*lift+.8*sin(3*q))*w)),chest,move*w)
    a,b,c=spine(.24),spine(.65),spine(1.)
    def look(w):
        yaw=(22*glance-10*window(t,9.1,10.2,10.55,11.96)+2*sin(q))*w
        tilt=(-21*glance+.9*cos(2*q)+2.0*window(t,9.2,10.2,10.9,11.9))*w
        return c@pivot(axis(yaxis,np.deg2rad(yaw))@axis(xaxis,np.deg2rad(tilt))@axis(zaxis,np.deg2rad(-2.7*w*glance)),bones['b_neck_1'])
    poses=[a,b,c,look(.17),look(.51),look(1.)]
    # Preserve individual arm lengths. Drive swings by animated bone vectors
    # so the target's bulkier bracers have room at the waist and shoulder.
    for side in ('l','r'):
        name='b_'+side+'_'
        S,E,H,M,I,P=[bones[name+k] for k in ('upperarm','forearm','hand','middle_1','index_1','pinky_1')]
        u,fore,hand=E-S,H-E,M-H
        def vec(src,phase,child,parent):
            return point(src,child+'_'+side,phase)-point(src,parent+'_'+side,phase)
        shoulder=vec(relax,f,'lowerarm','upperarm')
        wrist=vec(relax,f,'hand','lowerarm')
        upper=unit(u+.78*(shoulder-vec(relax,0.,'lowerarm','upperarm')))
        lower=unit(fore+.84*(wrist-vec(relax,0.,'hand','lowerarm')))
        weight=lift if side=='l' else 0.
        # Ease into an inspection gesture, drawing on the left-hand tracks
        # of Idle_talking while letting the other hand hang at the belt.
        s=(t-2.35)/(9.42-2.35)
        reach=vec(spell,s,'lowerarm','upperarm')
        showing=vec(spell,s,'hand','lowerarm')
        fingers=vec(spell,s,'middle_01','hand')
        upper=direction(upper,unit(reach+np.array([-.005,.01,-.175])),weight)
        lower=direction(lower,unit(showing+np.array([.024,.102,-.018])),weight)
        # Keep the hard bracer shells away from the belt and shoulder feathers.
        # A separate abduction offset compensates for the shoulder pads when
        # the lifted hand is turning in front of the actor.
        out=axis(zaxis,np.deg2rad(-4.-5.*weight if side=='l' else 6.))
        upper=out@upper
        lower=out@lower
        rup=swing(u,upper)
        rlo=swing(rup@fore,lower)@rup
        hdir=direction(unit(rlo@hand),unit(fingers+[.003,-.032,-.003]),weight)
        rh=swing(rlo@hand,hdir)@rlo
        if side=='l' and weight>0.:
            palm=rh@unit(np.cross(hand,I-P))
            angle=atan2(hdir@np.cross(palm,yaxis),palm@yaxis)*weight*.89
            rh=axis(hdir,angle)@rh
            rlo=axis(lower,angle*.48)@rlo
        elbow=S+rup@u
        palmpos=elbow+rlo@fore
        poses.extend([c@pivot(rup,S),c@pivot(rlo,E,elbow-E),c@pivot(rh,H,palmpos-H)])
    return np.asarray([stage@r@inv for r in poses]+[np.eye(4)])
def quantize(poses):
    q=np.array([[np.r_[quaternion(b[:3,:3]),b[:3,3]] for b in row[:12]] for row in poses])
    assert np.min((q[1:,:,:4]*q[:-1,:,:4]).sum(axis=-1))>.97
    # 1/32767 quaternion precision. Large pivots are stored at 1/10 mm.
    q*=np.array([32767]*4+[10000]*3)
    assert abs(q).max()<32767.5
    return np.rint(q).astype(np.int16)
fps=15
def generate():
    seq=np.asarray([retarget(i/fps) for i in range(12*fps+1)])
    assert np.max(np.abs(seq[-1]-seq[0]))<.000001
    keys=quantize(seq)
    rows=[', '.join('{'+','.join(map(str,block))+'}' for block in frame) for frame in keys[:-1]]
    header='''/* Generated with preview/motion.py from CC0 Quaternius UAL motion,
 * retargeted and exported by KinemIQ. See preview/README.md. */
#ifndef LK_V8_IDLE_MOTION_H
#define LK_V8_IDLE_MOTION_H
#include <stdint.h>
#include "idle_pose.h"
static inline void idle_motion(float *pose, float seconds){
    static const unsigned char groups[68]={'''+','.join(map(str,groups))+'''};
    static const int16_t keys[180][12][7]={
        {'''+('},\n        {'.join(rows))+'''}
    };
    if(!isfinite(seconds)) seconds=0.f;
    float t=fmodf(seconds,12.f);
    if(t<0.f)t+=12.f;
    float exact=t*15.f;
    unsigned i=(unsigned)exact%180u, j=(i+1)%180u;
    float w=exact-floorf(exact), mat[12][12];
    idle_pose(pose,0.f);
    for(unsigned k=0;k<12;++k){
        float q[7];
        for(unsigned a=0;a<7;++a)q[a]=keys[i][k][a]+w*(keys[j][k][a]-keys[i][k][a]);
        float x=q[0],y=q[1],z=q[2],s=q[3],f=2.f/(x*x+y*y+z*z+s*s);
        float *r=mat[k];
        r[0]=1.f-f*(y*y+z*z);r[1]=f*(x*y-z*s);r[2]=f*(x*z+y*s);
        r[4]=f*(x*y+z*s);r[5]=1.f-f*(x*x+z*z);r[6]=f*(y*z-x*s);
        r[8]=f*(x*z-y*s);r[9]=f*(y*z+x*s);r[10]=1.f-f*(x*x+y*y);
        for(unsigned a=0;a<3;++a)r[4*a+3]=q[4+a]*.0001f;
    }
    for(unsigned n=0;n<68;++n){
        if(groups[n]>=12)continue; /* Keep root, legs and feet rigidly planted. */
        const float *r=mat[groups[n]];
        float *m=pose+32+12*n;
        for(unsigned a=0;a<4;++a){
            float x=m[a],y=m[a+4],z=m[a+8];
            m[a]=r[0]*x+r[1]*y+r[2]*z+(a==3?r[3]:0.f);
            m[a+4]=r[4]*x+r[5]*y+r[6]*z+(a==3?r[7]:0.f);
            m[a+8]=r[8]*x+r[9]*y+r[10]*z+(a==3?r[11]:0.f);
        }
    }
}
#endif
'''
    file=out/'headers/idle_motion.h'
    file.write_text(header,encoding='ascii',newline='\n')
    print(file,len(header))

generate()
