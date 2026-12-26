"""URDF, MJCF, glTF and OpenUSD exporters for evaluated machining geometry."""
from collections import defaultdict
from math import cos,sin,tau,pi,degrees
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import SubElement as sub
import json
import bpy
import numpy as np
from spec import BASE,EXP,JOINTS,ORIGINS,PROPS,si,linear
from fabrication import loft

def fmt(v):
    return ' '.join('%.10g'%x for x in v)

def save_xml(root,path):
    path.parent.mkdir(exist_ok=True,parents=True)
    ET.indent(root)
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)

def obj_file(path,v,f):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='ascii') as h:
        h.writelines('v %.9g %.9g %.9g\n'%tuple(x) for x in v)
        h.writelines('f %d %d %d\n'%tuple(i+1 for i in x) for x in f)

def integrate(tris,rho):
    # Signed tetrahedra against link origin. Integrate 1, x_i and x_i^2.
    dv=np.linalg.det(tris)*rho/6
    sums=tris.sum(axis=1)
    return np.r_[dv.sum(),dv@sums/4,dv@(sums**2+(tris**2).sum(axis=1))/20]

def visual_meshes(s,variant):
    graph=bpy.context.evaluated_depsgraph_get()
    groups=defaultdict(list)
    moments={k:np.zeros(7) for k in PROPS}
    for obj in s.scene.objects:
        if obj.type!='MESH':
            continue
        k=obj.parent.name
        eo=obj.evaluated_get(graph)
        m=eo.data
        m.calc_loop_triangles()
        v=np.empty(3*len(m.vertices),np.float32)
        m.vertices.foreach_get('co',v)
        mat=np.asarray(eo.matrix_local)
        v=v.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
        faces=np.empty(3*len(m.loop_triangles),np.int32)
        m.loop_triangles.foreach_get('vertices',faces)
        faces=faces.reshape(-1,3)
        idx=np.empty(len(faces),np.int32)
        m.loop_triangles.foreach_get('material_index',idx)
        if k in moments:
            moments[k]+=integrate(v[faces],m.materials[0]['rho'])
        for i in np.unique(idx):
            name=m.materials[i].name
            u,inv=np.unique(faces[idx==i],return_inverse=True)
            groups[k,name].append((v[u],inv.reshape(-1,3)))
    inertias={}
    for k,M in moments.items():
        mass=M[0]
        com=M[1:4]/mass
        d=M[4:]-mass*com**2
        assert mass>0 and min(d)>0
        inertias[k]=(float(mass),tuple(d.sum()-d),tuple(com))
    for k,(_,_,_,m,I,c,*_) in JOINTS.items():
        inertias[k]=(m,I,c)
    visuals=defaultdict(list)
    for (k,name),parts in groups.items():
        mat=bpy.data.materials[name]
        rgba=tuple(x**(1/2.2) for x in mat.diffuse_color[:3])+(.23 if name=='Low iron glass' else 1.,)
        vs,fs,offset=[],[],0
        for v,f in parts:
            vs.append(v)
            fs.append(f+offset)
            offset+=len(v)
        stem=variant+'_'+k+'_'+name.replace(' ','_')
        file='meshes/visual/'+stem+'.obj'
        obj_file(EXP/'urdf'/file,np.concatenate(vs),np.concatenate(fs))
        visuals[k].append((stem,file,fmt(rgba)))
    return inertias,visuals

def collision_obj(path,d,kind):
    x,y,z=(a/2 for a in d)
    section=[(-x,-y),(x,-y),(x,y),(-x,y)] if kind=='box' else [
        (x*cos(i*tau/24),y*sin(i*tau/24)) for i in range(24)]
    v,polys=loft([[(a,b,h) for a,b in section] for h in (-z,z)])
    f=[(p[0],p[i-1],p[i]) for p in polys for i in range(2,len(p))]
    obj_file(path,v,f)

def robotics(s,variant):
    inertias,visuals=visual_meshes(s,variant)
    robot=ET.Element('robot',name='Kaiser_01')
    sim=ET.Element('mujoco',model=variant)
    sub(sim,'compiler',angle='radian',inertiafromgeom='false',autolimits='true')
    sub(sim,'option',timestep='0.002',integrator='implicitfast',gravity='0 0 -9.81',
        cone='elliptic',iterations='70',tolerance='1e-10')
    view=sub(sim,'visual')
    sub(view,'global',offwidth='960',offheight='720')
    sub(view,'headlight',ambient='.42 .43 .46',diffuse='.64 .62 .59')
    assets=sub(sim,'asset')
    world=sub(sim,'worldbody')
    sub(world,'light',pos='-1 -1 2.4',dir='.5 .5 -1',castshadow='false')
    ctrl=sub(sim,'actuator')
    for k,pos in ORIGINS.items():
        link=sub(robot,'link',name=k)
        body=world
        if k!=BASE:
            origin=fmt(si(pos))
            body=sub(world,'body',name=k,pos=origin)
            m,I,c=inertias[k]
            inert=sub(link,'inertial')
            sub(inert,'origin',xyz=fmt(c))
            sub(inert,'mass',value=str(m))
            sub(inert,'inertia',ixx=str(I[0]),iyy=str(I[1]),izz=str(I[2]),ixy='0',ixz='0',iyz='0')
            sub(body,'inertial',mass=str(m),pos=fmt(c),diaginertia=fmt(I))
            joint=k+'_joint'
            uj=sub(robot,'joint',name=joint,type=('prismatic' if linear(k) else 'revolute') if k in JOINTS else 'floating')
            sub(uj,'parent',link=BASE)
            sub(uj,'child',link=k)
            sub(uj,'origin',xyz=origin)
            if k in PROPS:
                sub(body,'freejoint',name=joint)
            else:
                _,axis,limit,_,_,_,gain,damping=JOINTS[k]
                sub(uj,'axis',xyz=fmt(axis))
                sub(uj,'limit',lower='0',upper=str(limit),effort='400' if linear(k) else '30',velocity='1.5' if linear(k) else '4')
                sub(uj,'dynamics',damping=str(damping))
                bounds='0 '+str(limit)
                sub(body,'joint',name=joint,type='slide' if linear(k) else 'hinge',
                    axis=fmt(axis),range=bounds,damping=str(damping),solreflimit='.005 1')
                sub(ctrl,'position',name=k,joint=joint,kp=str(gain),ctrlrange=bounds)
        for stem,file,rgba in visuals[k]:
            vis=sub(link,'visual',name=stem)
            sub(sub(vis,'geometry'),'mesh',filename=file)
            sub(sub(vis,'material',name=stem),'color',rgba=rgba)
            sub(assets,'mesh',name=stem,file='../urdf/'+file)
            sub(body,'geom',type='mesh',mesh=stem,rgba=rgba,group='2',contype='0',conaffinity='0')
        for i,(typ,p,d) in enumerate(s.collisions[k]):
            name=k+'_%03d'%i
            file='meshes/collision/'+variant+'_'+name+'.obj'
            collision_obj(EXP/'urdf'/file,d,typ)
            col=sub(link,'collision',name=name)
            sub(col,'origin',xyz=fmt(p),rpy='1.570796327 0 0' if typ=='dial' else '0 0 0')
            sub(sub(col,'geometry'),'mesh',filename=file)
            args={'quat':'.707106781 .707106781 0 0'} if typ=='dial' else {}
            if typ!='box':
                d=(d[0],d[2])
            sub(body,'geom',type='box' if typ=='box' else 'cylinder',name=name,pos=fmt(p),
                size=fmt(si_half(d)),group='3',rgba='0 0 0 0',friction='.68 .005 .001',
                solref='.006 1',solimp='.95 .99 .001',**args)
    save_xml(robot,EXP/'urdf'/('workstation_'+variant+'.urdf'))
    save_xml(sim,EXP/'mujoco'/('workstation_'+variant+'.xml'))
    (EXP/'mujoco'/('inertia_'+variant+'.json')).write_text(json.dumps(
        {k:dict(mass_kg=m,diagonal_kg_m2=I,com_m=c) for k,(m,I,c) in inertias.items()},indent=2))
    return inertias

def si_half(d):
    return tuple(x/2 for x in d)

def usd_physics(file,s,inertias):
    from pxr import Usd,UsdPhysics as P,UsdGeom as G,Gf,Sdf
    stage=Usd.Stage.Open(str(file))
    G.SetStageMetersPerUnit(stage,1.)
    links={p.GetName():p for p in stage.Traverse() if p.GetName() in ORIGINS}
    assert set(links)==set(ORIGINS),links.keys()
    physics=P.Scene.Define(stage,'/Physics')
    physics.CreateGravityDirectionAttr((0,0,-1))
    physics.CreateGravityMagnitudeAttr(9.81)
    for k,prim in links.items():
        if k!=BASE:
            P.RigidBodyAPI.Apply(prim)
            m,I,c=inertias[k]
            mass=P.MassAPI.Apply(prim)
            mass.CreateMassAttr(float(m))
            mass.CreateCenterOfMassAttr(Gf.Vec3f(*map(float,c)))
            mass.CreateDiagonalInertiaAttr(Gf.Vec3f(*map(float,I)))
            mass.CreatePrincipalAxesAttr(Gf.Quatf(1))
        for i,(kind,p,d) in enumerate(s.collisions[k]):
            path=prim.GetPath().AppendChild('col_%03d'%i)
            if kind=='box':
                a=G.Cube.Define(stage,path)
                a.CreateSizeAttr(1.)
            else:
                a=G.Cylinder.Define(stage,path)
                a.CreateRadiusAttr(d[0]/2)
                a.CreateHeightAttr(d[2])
                a.CreateAxisAttr('Y' if kind=='dial' else 'Z')
            a.AddTranslateOp().Set(Gf.Vec3d(*p))
            if kind=='box':
                a.AddScaleOp().Set(Gf.Vec3f(*d))
            a.CreateVisibilityAttr('invisible')
            a.CreatePurposeAttr('guide')
            P.CollisionAPI.Apply(a.GetPrim())
        if k in JOINTS:
            pos,axis,limit,*_=JOINTS[k]
            cls=P.PrismaticJoint if linear(k) else P.RevoluteJoint
            j=cls.Define(stage,'/Physics/'+k+'_joint')
            j.CreateBody1Rel().SetTargets([prim.GetPath()])
            j.CreateLocalPos0Attr(Gf.Vec3f(*si(pos)))
            j.CreateLocalPos1Attr(Gf.Vec3f(0))
            j.CreateAxisAttr('X' if axis[0] else 'Y')
            rot=Gf.Quatf(1) if axis[0] else Gf.Quatf(0,1,0,0)
            j.CreateLocalRot0Attr(rot)
            j.CreateLocalRot1Attr(rot)
            j.CreateLowerLimitAttr(0.)
            j.CreateUpperLimitAttr(limit if linear(k) else degrees(limit))
    stage.GetRootLayer().Save()

def export_all(s,variant):
    base=EXP/('sim_workstation_'+variant)
    inertia=robotics(s,variant)
    usd=base.with_suffix('.usd')
    assert 'FINISHED' in bpy.ops.wm.usd_export(filepath=str(usd),export_textures=False,
        export_cameras=False,export_lights=False,export_custom_properties=True,relative_paths=True,
        generate_materialx_network=False,convert_world_material=False)
    usd_physics(usd,s,inertia)
    assert 'FINISHED' in bpy.ops.export_scene.gltf(filepath=str(base.with_suffix('.glb')),
        export_format='GLB',export_animations=False,export_apply=True,export_extras=True)
