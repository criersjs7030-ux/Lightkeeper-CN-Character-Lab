"""Build the local, editable h113 fit study from the supplied FBX. No game writes."""
import bpy, json, hashlib, math
from pathlib import Path
from mathutils import Vector, Matrix
import os
if bpy.app.version[:2] != (4, 5):
    raise RuntimeError('Use Blender 4.5 LTS. The skin map requires the FBX importer from that series.')
D=Path(os.environ["OSIRIS_BUILD_ROOT"])
S=D/'source'
manifest=json.loads((S/'manifest.json').read_text('utf8'))
meta=json.loads((S/'materials.json').read_text('utf8'))
parents=json.loads((D/'tps_parents.json').read_text('utf8'))
for name, f in manifest['files'].items():
    if name in {'atlas.png','emission.png','ao.png','normal.png','osiris.fbx'}:
        assert hashlib.sha256((S/name).read_bytes()).hexdigest()==f['sha256']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.import_scene.fbx(filepath=str(S/'osiris.fbx'),use_anim=False,use_image_search=False)
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
body=bpy.data.objects['Body']
assert len(rig.data.bones)==92 and len(body.vertex_groups)==92
assert body.find_armature()==rig
assert [k.name for k in body.data.shape_keys.key_blocks]==['Basis','Blink']
rig.name='H113 • TPS fit'
body.name='Osiris'
rig.data.name='TPS reference + original secondary chains'
rig['status']='Name and hierarchy fit only. Rest matrices follow the FBX.'
rig['source']=manifest['sha256']
rig['scaleRate_reference']=.96
mapping={'Hips':'b_pelvis','Spine':'b_spine_1','Chest':'b_spine_3','Head':'b_head','Neck':'b_neck_1'}
for side,pre in [('Left','l'),('Right','r')]:
    prefix='b_'+pre+'_'
    for k,v in zip(['leg','knee','ankle','shoulder','arm','elbow','wrist'],
                   ['thigh','calf','foot','clav','upperarm','forearm','hand']):
        mapping[side+' '+k]=prefix+v
    mapping['Eye_'+pre.upper()]=prefix+'eye'
    mapping['Shoulder_Twist_Fixup_'+pre.upper()]=prefix+'shoulder_twist_fixup'
    for finger in ('Thumb','Index','Middle','Ring','Pinky'):
        for i in '123':
            mapping[f'{finger}_{i}_{pre.upper()}']=prefix+finger.lower()+'_'+i
assert len(set(mapping.values()))==len(mapping)==53 and set(mapping.values())<=parents.keys()
source_bones=list(rig.data.bones.keys())
groups=[g.name for g in body.vertex_groups]
orig_weights=[[(g.group,g.weight) for g in v.groups] for v in body.data.vertices]
for old,new in mapping.items():
    rig.data.bones[old].name=new
    if old in body.vertex_groups:
        body.vertex_groups[old].name=new
assert [mapping.get(n,n) for n in groups]==[g.name for g in body.vertex_groups]
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
bones=rig.data.edit_bones
def point(name):
    return bones[name].head.copy()
def aux(n,head,tail=None):
    b=bones.new(n)
    b.use_deform=False
    b.head=Vector(head)
    b.tail=Vector(tail) if tail is not None else b.head+Vector((0,0,.023))
    if b.length<.001:b.tail=b.head+Vector((0,0,.023))
    return b
aux('RootNode',(0,0,0),(0,0,.13))
aux('b_pedestal',(0,0,0),(0,0,.08))
aux('b_spine_2',point('b_spine_1').lerp(point('b_spine_3'),.52),point('b_spine_3'))
aux('b_neck_2',point('b_neck_1').lerp(point('b_head'),.56),point('b_head'))
aux('b_cog_null',point('b_pelvis'))
aux('b_utility',point('b_spine_3'))
aux('motion_node',(0,0,0))
for n in ('b_aim_pitch','b_aim_yaw'):aux(n,point('b_spine_3')+Vector((0,0,.12)))
aux('b_jaw',point('b_head')+Vector((0,-.025,.006)),point('b_head')+Vector((0,-.10,-.02)))
aux('b_mouth_null',point('b_head')+Vector((0,-.109,.016)))
for side in ('l','r'):
    pre='b_'+side+'_'
    hand=point(pre+'hand')
    finger=point(pre+'middle_1')
    aux(pre+'grip',hand.lerp(finger,.68)+Vector((0,0,-.028)),hand.lerp(finger,.68)+Vector((0,-.08,-.028)))
    aux(pre+'wrist_twist_fixup',point(pre+'forearm').lerp(hand,.76),hand)
    foot=point(pre+'foot')
    for name,delta in [('toe',(0,-.146,-.095)),('ball_contact_null',(0,-.152,-.124)),
                       ('toe_contact_null',(0,-.220,-.124)),('heel_contact_null',(0,.036,-.124))]:
        aux(pre+name,foot+Vector(delta))
    aux(pre+'upper_eyelid',point(pre+'eye')+Vector((0,-.012,.009)))
    sign=1 if side=='l' else -1
    aux(pre+'brow_1',point(pre+'eye')+Vector((0,-.014,.026)))
    aux(pre+'lower_lip_corner',point('b_head')+Vector((sign*.023,-.11,.005)))
    aux(pre+'upper_lip_corner',point('b_head')+Vector((sign*.023,-.11,.018)))
for n,p in parents.items():
    if n not in bones:
        assert n.endswith('_null'),n
        aux(n,bones[p].tail.copy())
    b=bones[n]
    if p and (not b.parent or b.parent.name != p):
        b.use_connect=False
        b.parent=bones[p]
bpy.ops.object.mode_set(mode='OBJECT')
for n,p in parents.items():
    b=rig.data.bones[n]
    assert (b.parent.name if b.parent else None)==p,n
    if n not in mapping.values():b['approximate']=True
for name,names in [('01   Mapped • original skin',mapping.values()),('02   Source • cloth and secondary',[n for n in source_bones if n not in mapping]),('03   TPS • estimated helpers',[n for n in parents if n not in mapping.values()])]:
    c=rig.data.collections.new(name)
    for n in names:c.assign(rig.data.bones[n])
rig.data.display_type='STICK'
rig.show_in_front=False
rig.hide_set(True)
bpy.context.view_layer.update()
def rest_test():
    deps=bpy.context.evaluated_depsgraph_get()
    obj=body.evaluated_get(deps)
    return max((a.co-b.co).length for a,b in zip(obj.data.vertices,body.data.vertices))
delta=rest_test()
assert delta < .0001,delta
assert orig_weights==[[(g.group,g.weight) for g in v.groups] for v in body.data.vertices]
def rgb(d):return tuple(float(d[k]) for k in 'rgb')+(1.,)
images={}
for f in ('atlas.png','normal.png','ao.png','emission.png'):
    img=bpy.data.images.load(str(S/f))
    if f in ('normal.png','ao.png','emission.png'):img.colorspace_settings.name='Non-Color'
    img.pack()
    img.filepath='//source/'+f
    images[f]=img
for slot in body.material_slots:
    key=slot.name.replace('/','_')
    props=meta['slots'][key]
    mat=slot.material
    mat.use_nodes=True
    mat.use_backface_culling=False
    tree=mat.node_tree
    tree.nodes.clear()
    nodes,wire=tree.nodes,tree.links.new
    def node(t,x,y):
        a=nodes.new(t);a.location=x,y;return a
    def texture(name,x,y):
        t=node('ShaderNodeTexImage',x,y)
        t.image=images[props['textures'][name]]
        t.label=name
        return t
    def tint(tex,c,x,y):
        mix=node('ShaderNodeMixRGB',x,y)
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        wire(tex.outputs[0],mix.inputs[1])
        mix.inputs[2].default_value=c
        return mix.outputs[0]
    p=props['unity_values']
    shader=node('ShaderNodeBsdfPrincipled',0,80)
    wire(shader.outputs[0],node('ShaderNodeOutputMaterial',354,80).inputs['Surface'])
    albedo=texture('_MainTex',-790,426)
    wire(tint(albedo,rgb(p['_Color']),-398,428),shader.inputs['Base Color'])
    shader.inputs['Metallic'].default_value=p['_Metallic']
    shader.inputs['Roughness'].default_value=.34 if key in ('Braces','Metal') else .59
    if key in ("Feathers_Hair", "Clothes"):
        wire(albedo.outputs['Alpha'],shader.inputs['Alpha'])
    normal=texture('_BumpMap',-790,55)
    norm=node('ShaderNodeNormalMap',-388,62)
    norm.inputs['Strength'].default_value=.48
    wire(normal.outputs[0],norm.inputs['Color'])
    wire(norm.outputs['Normal'],shader.inputs['Normal'])
    if p.get('_EnableEmission'):
        tex=texture('_EmissionMap',-790,-302)
        power=.025 if key=='Braces' else .18
        wire(tint(tex,rgb(p['_EmissionColor']),-392,-287),shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=power
    for n in nodes:n.select=False
    nodes.active=albedo
    albedo.select=True
    mat['source_slot']=key
    mat['note']='PBR approximation.'
    mat.name={'Clothes':'01   Fabric','Braces':'02   Bracers','Metal':'03   Metal','Feathers_Hair':'04   Feathers','facve':'05   Mask'}[key]
body.select_set(True)
bpy.context.view_layer.objects.active=body
for area in (a for scr in bpy.data.screens for a in scr.areas if a.type=='VIEW_3D'):
    space=area.spaces.active
    space.region_3d.view_location=(0,0,1.01)
    space.region_3d.view_distance=3.1
    space.region_3d.view_rotation=Vector((-.22,1,-.04)).to_track_quat('-Z','Y')
    space.overlay.show_overlays=False
    space.shading.type='SOLID'
    space.shading.color_type='TEXTURE'
    space.shading.show_object_outline=False
    space.shading.show_cavity=True
    space.shading.cavity_type='WORLD'
report=dict(source_mapping=mapping,unmapped_preserved=[n for n in source_bones if n not in mapping],
    helpers_without_weights=[n for n in parents if n not in mapping.values()],
    checked_tps_parents=len(parents),original_bone_count=len(source_bones),editor_bones=len(rig.data.bones),
    max_rest_error_m=delta,vertex_count=len(body.data.vertices),triangles=sum(len(p.vertices)-2 for p in body.data.polygons),
    max_vertex_weights=max(sum(w>0 for _,w in x) for x in orig_weights),vertices_without_weights=sum(not x for x in orig_weights),
    morphs=list(body.data.shape_keys.key_blocks.keys()),stage="Blender editing model only",native_bind_pose=False)
(D/'fit_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(D/'Osiris_H113.blend'),compress=False)
print('Rig saved',report['editor_bones'],delta)

# Export the evaluated model after reopening the packed file.
import struct
import numpy as np

M=D
D=M/'rig'
info=json.loads((M/'fit_report.json').read_text(encoding='utf8'))
manifest=json.loads((M/'source'/'manifest.json').read_text(encoding='utf8'))
material_data=json.loads((M/'source'/'materials.json').read_text(encoding='utf8'))['slots']
blend=M/'Osiris_H113.blend'
bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False,use_scripts=False)
body=bpy.data.objects['Osiris']
rig=body.find_armature()
assert rig['source']==manifest['sha256']
rig.hide_set(False)
bpy.context.view_layer.update()
assert len(rig.data.bones)==143
assert len(body.data.vertices)==21269 and len(body.material_slots)==5
assert body.data.shape_keys.key_blocks['Blink'].value==0
assert rig.data.pose_position=='POSE'
for b in rig.pose.bones:
    assert np.allclose(b.matrix_basis,np.eye(4),atol=1e-5)
for im in bpy.data.images:
    if im.name in manifest['files']:
        assert im.packed_file and hashlib.sha256(im.packed_file.data).hexdigest()==manifest['files'][im.name]['sha256']
assert body.matrix_world.to_3x3().determinant()>0
names=list(rig.data.bones.keys())
indices={n:i for i,n in enumerate(names)}
mapped=set(info['source_mapping'].values())
def nearest(n):
    bone=rig.data.bones[n]
    while bone is not None and bone.name not in mapped:
        bone=bone.parent
    return indices[bone.name] if bone else -1
def style(slot):
    key=slot.material['source_slot']
    raw=material_data[key]['unity_values']
    tint=[float(raw['_Color'][k]) for k in 'rgb']+[float(key=='Feathers_Hair')]
    emission=[float(raw['_EmissionColor'][k]) if raw.get('_EnableEmission') else 0. for k in 'rgb']
    return dict(name=key,color=tint,metallic=raw['_Metallic'],emission=emission)
mats=[style(s) for s in body.material_slots]
def mix(v):
    influences=sorted([(item.weight,indices[body.vertex_groups[item.group].name]) for item in v.groups if item.weight>0], reverse=True)
    assert 0<len(influences)<=8
    scale=255./sum(w for w,_ in influences)
    raw=[w*scale for w,_ in influences]
    q=list(map(int,raw))
    for k in sorted(range(len(q)),key=lambda i:raw[i]-q[i],reverse=True)[:255-sum(q)]:
        q[k]+=1
    ids=[i for w,i in influences]
    pad=[0]*(8-len(q))
    assert sum(q)==255
    return tuple(ids+pad+q+pad)
weight_table=[mix(v) for v in body.data.vertices]
def dump(label,posed=False):
    deps=bpy.context.evaluated_depsgraph_get()
    evaluated=body.evaluated_get(deps)
    mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=deps) if posed else body.data
    world=evaluated.matrix_world.copy() if posed else body.matrix_world.copy()
    assert len(mesh.vertices)==len(weight_table)
    mat_n=world.to_3x3().inverted().transposed()
    mesh.calc_loop_triangles()
    corners=mesh.corner_normals
    uvs=mesh.uv_layers.active.data
    xyz=[tuple(world@v.co) for v in mesh.vertices]
    uniq={}
    nvtx=[]
    source_ids=[]
    order=[]
    submeshes=[]
    for m,mat in enumerate(mats):
        start=len(order)
        for tri in mesh.loop_triangles:
            if tri.material_index!=m:
                continue
            for c in tri.loops:
                i=mesh.loops[c].vertex_index
                u,v=uvs[c].uv
                normal=tuple((mat_n@corners[c].vector).normalized())
                key=(i,m,u,v,*normal)
                ix=uniq.get(key)
                if ix is None:
                    ix=uniq[key]=len(nvtx)
                    nvtx.append(struct.pack('<8f8B8B4f',*xyz[i],*normal,u,1.-v,*weight_table[i],*mat['color']))
                    source_ids.append(i)
                order.append(ix)
        submeshes.append(dict(**mat,first=start,count=len(order)-start))
    unreferenced=set(range(len(mesh.vertices)))-set(source_ids)
    print(label,len(order),len(mesh.vertices),len(unreferenced))
    assert len(order)==3*info['triangles']
    assert not any(unreferenced.intersection(p.vertices) for p in mesh.polygons)
    bind=[]
    skeleton=[]
    for i,n in enumerate(names):
        b=rig.data.bones[n]
        pb=rig.pose.bones[n]
        mat=rig.matrix_world @ (pb.matrix if posed else b.matrix_local)
        bind.append(np.asarray(mat))
        parent=indices[b.parent.name] if b.parent else -1
        assert parent<i
        skeleton.append(dict(name=n,id=i,parent=parent,nearest=nearest(n),mapped=n in mapped,head=list(mat.translation),tail=list(rig.matrix_world @ (pb.tail if posed else b.tail_local))))
    bind=np.asarray(bind,dtype=np.float64)
    inverse=np.linalg.inv(bind)
    header=struct.pack('<4I',0x38534F4D,len(nvtx),len(order),len(names))
    data=b''.join([header,*nvtx,np.array(order,dtype='<u4').tobytes(),bind.astype('<f4').tobytes(),inverse.astype('<f4').tobytes()])
    (D/(label+'.bin')).write_bytes(data)
    doc=dict(source=manifest['sha256'],label=label,pose='relaxed' if posed else 'T',sha256=hashlib.sha256(data).hexdigest(),
        frame='Right handed, meters, +Z up, -Y forward, +X character left. CCW exterior. Two-sided fabric. UV v=0 top. Matrices row-major acting on column vectors.',
        struct='little-endian 4I header [0x38534F4D,nv,ni,nb] then nv*64B [3f pos,3f normal,2f uv,8B joints,8B weights/255,4f (linear tint.rgb, alpha_test)] then ni*uint32 indices then nb*16f model bind then nb*16f model inverse bind',
        nv=len(nvtx),ni=len(order),nb=len(names),triangles=len(order)//3,source_vertices=len(xyz),unused_vertices=len(unreferenced),
        minimum=np.min(xyz,axis=0).tolist(),maximum=np.max(xyz,axis=0).tolist(),
        materials=submeshes,bones=skeleton)
    (D/(label+'.json')).write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf8')
    print('Wrote',label,len(data),'B',doc['nv'],doc['ni'],doc['minimum'],doc['maximum'])
    if posed:
        evaluated.to_mesh_clear()
    return xyz,source_ids
def spin(n,angle,axis):
    b=rig.pose.bones[n]
    h=b.head.copy()
    b.matrix=Matrix.Translation(h)@Matrix.Rotation(math.radians(angle),4,axis)@Matrix.Translation(-h)@b.matrix
    bpy.context.view_layer.update()
orig,ids=dump('osiris')
for side,sign in [('l',1),('r',-1)]:
    prefix='b_'+side+'_'
    spin(prefix+'thigh',-sign*5,'Y')
    spin(prefix+'foot',sign*5,'Y')
    spin(prefix+'foot',sign*10,'Z')
    spin(prefix+'upperarm',sign*67,'Y')
    spin(prefix+'forearm',-17 if side=='l' else -10,'X')
    spin(prefix+'forearm',sign*6,'Y')
    spin(prefix+'hand',-sign*6,'Y')
    for finger in ('index','middle','ring','pinky'):
        for j,angle in enumerate([12,15,7],1):
            spin(prefix+finger+'_'+str(j),sign*angle,'Y')
relax,_=dump('relaxed',True)
# Compare quantized linear blend skinning with Blender's evaluated mesh.
def readback(tag):
    data=(D/(tag+'.bin')).read_bytes()
    magic,nv,ni,nb=struct.unpack_from('<4I',data)
    assert magic==0x38534F4D and nb==143 and ni==3*37773 and len(data)==16+64*nv+4*ni+128*nb
    v=np.frombuffer(data,dtype='3f4,3f4,2f4,8u1,8u1,4f4',count=nv,offset=16)
    idx=np.frombuffer(data,dtype='<u4',count=ni,offset=16+64*nv)
    mats=np.frombuffer(data,dtype='<f4',offset=16+64*nv+4*ni).reshape(2,nb,4,4)
    assert np.isfinite(mats).all() and np.max(np.abs(mats[0]@mats[1]-np.eye(4)))<1.e-5
    assert np.max(idx)<nv and np.all(v['f4'].sum(axis=-1)==255) and np.max(v['f3'])<nb
    assert np.max(np.abs(np.linalg.norm(v['f1'],axis=-1)-1))<1.e-4
    return v,mats
v,(bind,inv)=readback('osiris')
_,(pose,pinv)=readback('relaxed')
pos=np.c_[v['f0'],np.ones(len(v))]
out=np.einsum('nkij,nj,nk->ni',(pose@inv)[v['f3']],pos,v['f4']/255.)
error=np.linalg.norm(out[:,:3]-np.asarray(relax)[ids],axis=-1)
test={'max_skin_delta_m':float(np.max(error)), 'rms_skin_delta_m':float(np.sqrt(np.mean(error**2))),'p95_skin_delta_m':float(np.percentile(error,95))}
print('Blend skin accuracy vs Blender in relaxed pose',test)
assert test['max_skin_delta_m']<.005 and test['rms_skin_delta_m']<.0005
(D/'validation.json').write_text(json.dumps(test,indent=2),encoding='utf8')

# Derive unassociated alpha and texture mip levels.
import OpenImageIO as oiio


manifest=json.loads((S/'manifest.json').read_text('utf8'))
outputs={}
for stem in ('atlas','emission','normal','ao'):
    path=S/(stem+'.png')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['files'][path.name]['sha256']
    config=oiio.ImageSpec()
    config.attribute('oiio:UnassociatedAlpha',1)
    file=oiio.ImageInput.open(str(path),config)
    assert file,file
    img=file.read_image(format=oiio.UINT8)
    file.close()
    assert img.shape==(8192,8192,4)
    # Box-filter an RGBA mip from the actual texture; keep top-left origin and straight alpha.
    for level in range(2,4 if stem=='atlas' else 3):
        factor=1<<level
        size=8192//factor
        packing=img.reshape(size,factor,size,factor,4)
        mip=((packing.sum(axis=(1,3),dtype=np.uint16)+factor*factor//2)//(factor*factor)).astype(np.uint8)
        name=stem+('' if level==2 else str(size))+'.rgba'
        data=mip.tobytes()
        (D/name).write_bytes(data)
        outputs[name]=dict(size=size,source=path.name,rgba='RGBA8 top left',sha256=hashlib.sha256(data).hexdigest(),min=mip.min(axis=(0,1)).tolist(),max=mip.max(axis=(0,1)).tolist(),mean=mip.mean(axis=(0,1)).tolist())
        print(name,outputs[name],flush=True)
    del img,packing
(D/'textures.json').write_text(json.dumps(outputs,indent=2),encoding='utf8')
