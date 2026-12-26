"""Read saved deliverables back independently. Fail on topology, motion or data errors."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse,json,re,struct,zlib
from itertools import combinations
import xml.etree.ElementTree as ET
import bpy,bmesh,numpy as np
from mathutils import Vector
from pxr import Usd,UsdPhysics as P
from spec import ROOT,EXP,VARIANTS,STATES,PROPS,JOINTS,ORIGINS,CLASSES,BASE,linear,pose,si
from fabrication import clean,actuate
from export_synthetic_dataset import check_rays

def topology():
    s=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    mods=bevel=count=faces=0
    bad=[]
    limits={k:[[],[]] for k in (*PROPS,'slab','oven','cabinet')}
    for o in s.objects:
        if o.type!='MESH':
            continue
        count+=1
        mods+=len(o.modifiers)
        bevel+=sum(m.type=='BEVEL' for m in o.modifiers)
        ev=o.evaluated_get(graph)
        for stage,mesh in [('native',o.data),('evaluated',ev.data)]:
            bm=bmesh.new()
            bm.from_mesh(mesh)
            edges=sum(not e.is_manifold or not e.is_contiguous for e in bm.edges)
            zero=sum(f.calc_area()<1e-14 for f in bm.faces)
            if edges or zero:
                bad.append([o.name,stage,edges,zero])
            bm.free()
        faces+=len(ev.data.polygons)
        assert o.pass_index in CLASSES
        k=o.parent.name if o.parent.name in PROPS else ('oven' if o.pass_index>=10 else 'cabinet')
        for group in ([k,'slab'] if o.pass_index==2 else [k]):
            xyz=np.array([ev.matrix_world@Vector(v) for v in ev.bound_box])
            limits[group][0].append(xyz.min(axis=0))
            limits[group][1].append(xyz.max(axis=0))
    bounds={k:np.stack([np.min(a,0),np.max(b,0)]) for k,(a,b) in limits.items()}
    slab=bounds['slab']
    gaps={k:float(1000*(bounds[k][0,2]-slab[1,2])) for k in (*PROPS,'oven')}
    assert np.allclose(slab[1],(.54,.31,.82),atol=.00001)
    assert abs(bounds['cabinet'][0,2])<1e-5 and max(map(abs,gaps.values()))<1.5
    for a,b in combinations((*PROPS,'oven'),2):
        assert (np.minimum(bounds[a][1],bounds[b][1])<np.maximum(bounds[a][0],bounds[b][0])).any()
    assert mods and bevel
    assert not bad,bad[:20]
    paths=list(bpy.utils.blend_paths())
    missing=[p for p in paths if not Path(bpy.path.abspath(p)).exists()]
    absolute=[p for p in paths+[s.render.filepath] if not p.startswith('//') and Path(p).is_absolute()]
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type=='FILE_BROWSER' and space.params:
                    assert space.params.directory in (b'',b'//')
    assert not (missing or absolute or bpy.data.libraries)
    assert all(bpy.data.objects[k].constraints.get(k+'_joint') for k in JOINTS)
    for state in (*STATES,'hero'):
        q=actuate(state)
        for k,x in q.items():
            obj=bpy.data.objects[k]
            M=obj.matrix_world
            axis=Vector(JOINTS[k][1])
            target=Vector(si(ORIGINS[k]))
            if linear(k):
                target+=axis*x
            else:
                from mathutils import Matrix
                assert np.allclose(M.to_3x3(),Matrix.Rotation(x,3,axis),atol=1e-6)
            assert (M.translation-target).length<1e-6
    actuate('closed')
    return dict(meshes=count,evaluated_faces=faces,modifiers=mods,bevels=bevel,
                nonmanifold_edges=0,zero_area=0,missing_resources=len(missing),
                absolute_paths=len(absolute),bottom_gap_mm=gaps,
                bounds_m={k:v.tolist() for k,v in bounds.items()})

def robotics(v):
    path=EXP/'urdf'/('workstation_'+v+'.urdf')
    urdf=ET.parse(path)
    xml=ET.parse(EXP/'mujoco'/('workstation_'+v+'.xml'))
    assert len(urdf.findall('link'))==len(ORIGINS)
    assert len(xml.findall('.//freejoint'))==3 and len(xml.findall('./actuator/position'))==7
    for k,(_,axis,limit,*_) in JOINTS.items():
        j=urdf.find("joint[@name='"+k+"_joint']")
        assert j.get('type')==('prismatic' if linear(k) else 'revolute')
        assert np.allclose(np.fromstring(j.find('axis').get('xyz'),sep=' '),axis)
        assert float(j.find('limit').get('upper'))==limit
    for m in urdf.findall('.//mesh'):
        name=m.get('filename')
        p=(path.parent/name).resolve()
        assert not Path(name).is_absolute() and p.is_relative_to(EXP) and p.stat().st_size>80
    # Cross-body SAT. All moving links translate or rotate about X. Circular dials
    # use invariant radial envelopes. Test both frame axes in the YZ plane.
    bodies={k:[] for k in ORIGINS}
    def parse(node,k):
        for g in node.findall('geom'):
            if g.get('group')!='3':
                continue
            p=np.fromstring(g.get('pos'),sep=' ')
            d=np.fromstring(g.get('size'),sep=' ')
            if len(d)==2:
                d=d[[0,1,0]] if g.get('quat') else d[[0,0,1]]
            bodies[k].append((p,d))
    world=xml.find('worldbody')
    parse(world,BASE)
    for node in world.findall('body'):
        parse(node,node.get('name'))
    assert all(len(bodies[k])>5 for k in (BASE,'oven_door','oven_rack','upper_drawer','lower_drawer'))
    assert sum(map(len,bodies.values()))==len(urdf.findall('.//collision'))
    samples=[pose(x) for x in (*STATES,'hero')]
    for u in np.linspace(0,1,29):
        samples.append(dict(oven_door=u*1.43,upper_drawer=u*.26,lower_drawer=u*.26))
        samples.append(dict(oven_door=1.43,oven_rack=u*.16))
    links=list(bodies)
    dims=[np.array(a) for a in bodies.values()]
    pairs=list(combinations(range(len(links)),2))
    for q in samples:
        models=[]
        for k,data in zip(links,dims):
            a=q.get(k,0) if k=='oven_door' else 0
            c,h=np.cos(a),np.sin(a)
            R=np.array([[1,0,0],[0,c,-h],[0,h,c]])
            p=np.array(si(ORIGINS[k]))+[0,-q.get(k,0) if linear(k) else 0,0]
            models.append((data[:,0]@R.T+p,data[:,1],R))
        for i,j in pairs:
            a,b,A=models[i]
            c,d,B=models[j]
            axes=np.hstack((A,B[:,1:]))
            gap=np.abs((a@axes)[:,None,:]-(c@axes)[None,:,:])
            overlap=(b@abs(A.T@axes))[:,None,:]+(d@abs(B.T@axes))[None,:,:]-gap
            penetration=np.min(overlap,axis=2)
            if penetration.max()>1e-5:
                raise ValueError((links[i],links[j],q,np.unravel_index(penetration.argmax(),penetration.shape),
                                  penetration.max()*1000))
    return dict(visual_obj=len(urdf.findall('.//visual')),collision_obj=sum(map(len,bodies.values())),
                poses=len(samples),inter_body_overlaps_over_10um=0)

def interchange(base,count):
    usd=base.with_suffix('.usd')
    stage=Usd.Stage.Open(str(usd))
    prims=list(stage.Traverse())
    rigid=sum(p.HasAPI(P.RigidBodyAPI) for p in prims)
    joints=sum(p.IsA(P.Joint) for p in prims)
    assert rigid==10 and joints==7
    clean()
    bpy.ops.wm.usd_import(filepath=str(usd),import_guide=False,import_visible_only=True)
    u=sum(o.type=='MESH' for o in bpy.context.scene.objects)
    clean()
    bpy.ops.import_scene.gltf(filepath=str(base.with_suffix('.glb')))
    g=sum(o.type=='MESH' for o in bpy.context.scene.objects)
    assert u==count==g,(u,count,g)
    return dict(usd_meshes=u,glb_meshes=g,usd_rigid_bodies=rigid,usd_joints=joints)

def png(file):
    data=file.read_bytes()
    w,h,bits,mode=struct.unpack('>IIBB',data[16:26])
    assert (w,h)==(640,480) and (bits,mode) in [(16,0),(8,2)]
    stride=2 if mode==0 else 3
    assert data[37:41]==b'IDAT'
    raw=zlib.decompress(data[41:])
    rows=np.frombuffer(raw,np.uint8).reshape(h,w*stride+1)
    assert not rows[:,0].any()
    a=rows[:,1:].copy()
    return a.view('>u2') if mode==0 else a.reshape(h,w,3)

def ground_truth(s,v):
    checks=[]
    for state in STATES:
        q=actuate(state)
        for folder in sorted((EXP/'dataset'/v/state).glob('cam_*')):
            meta=json.loads((folder/'meta.json').read_text())
            assert meta['qpos']=={k+'_joint':x for k,x in q.items()}
            assert (meta['variant'],meta['state'],meta['camera'])==(v,state,folder.name)
            assert meta['resolution']==[640,480] and 32<=meta['samples']<=48
            K,T,W=[np.array(meta[key]) for key in ('K','T_c2w','T_w2c')]
            assert np.allclose(W@T,np.eye(4))
            dep=np.load(folder/'depth_m.npy',allow_pickle=False)
            assert dep.dtype==np.float16 and dep.shape==(480,640)
            depth=png(folder/'depth_mm.png')*.001
            seg=png(folder/'seg_mask.png')
            normal=png(folder/'normal.png')/127.5-1.
            valid=seg>0
            assert np.array_equal(valid,depth>0) and np.array_equal(valid,dep>0)
            assert np.max(np.abs(dep-depth))<.002 and np.isfinite(dep).all()
            assert np.allclose(np.linalg.norm(normal[valid],axis=1),1,atol=.008)
            img=bpy.data.images.load(str(folder/'rgb.png'),check_existing=False)
            assert tuple(img.size)==(640,480)
            rgb=np.empty(640*480*4,np.float32)
            img.pixels.foreach_get(rgb)
            bpy.data.images.remove(img)
            assert rgb.reshape(-1,4)[:,:3].std()>.02
            assert set(np.unique(seg[valid]))=={o['class_id'] for o in meta['instances']}
            for o in meta['instances']:
                y,x=np.nonzero(seg==o['class_id'])
                assert o['semantic']==CLASSES[o['class_id']] and len(x)==o['area']
                assert [x.min(),y.min(),x.max(),y.max()]==o['bbox']
            result=check_rays(s,K,T,depth,seg,normal)
            assert result['center']['relative_error']<.015 and result['max_relative_error']<.015
            assert result['center']['ray_id']==result['center']['mask_id']
            assert abs(result['center']['analytic_m']-meta['ray_check']['center']['analytic_m'])<.0001
            assert result['id_mismatches']==0 and result['median_normal_dot']>.98
            checks.append(result)
    return dict(frames=len(checks),rays=sum(c['sample_count'] for c in checks),
                max_center_error=max((c['center']['relative_error'] for c in checks),default=None),
                max_grid_error=max((c['max_relative_error'] for c in checks),default=None),
                id_mismatches=sum(c['id_mismatches'] for c in checks),
                min_median_normal_dot=min((c['median_normal_dot'] for c in checks),default=None))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--full',action='store_true')
    p.add_argument('--geometry-only',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    report={}
    for v in VARIANTS:
        base=EXP/('sim_workstation_'+v)
        bpy.ops.wm.open_mainfile(filepath=str(base.with_suffix('.blend')),load_ui=True,use_scripts=False)
        actuate('closed')
        result=topology()
        result.update(robotics(v))
        if not args.geometry_only:
            result['truth']=ground_truth(bpy.context.scene,v)
            if args.full:
                assert result['truth']['frames']==24
        result.update(interchange(base,result['meshes']))
        report[v]=result
        print('QA',v,result,flush=True)
    if args.full:
        plates=sorted((ROOT/'renders').glob('0*.png'))
        assert len(plates)==7
        for file in plates:
            assert struct.unpack('>II',file.read_bytes()[16:24])==(1920,1080)
    for root in (ROOT/'scripts',EXP,ROOT/'renders'):
        for file in root.rglob('*'):
            if file.suffix in {'.xml','.urdf','.usd','.glb','.py','.ps1','.json','.png','.obj','.blend'}:
                contents=file.read_bytes()
                assert not re.search(rb'[A-Za-z]:[\\/]Users[\\/]',contents,re.I),file.name
                if file.suffix=='.blend':
                    assert contents.startswith(b'BLENDER')
                    assert not re.search(rb'[A-Za-z]:[\\/][ -~]{3,}',contents),file.name
                assert str(ROOT).encode() not in contents and ROOT.as_posix().encode() not in contents
    if not args.geometry_only:
        assert sum(r['truth']['frames'] for r in report.values())>0
    (EXP/'workstation_verification.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    main()
