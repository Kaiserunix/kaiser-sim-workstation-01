"""Cycles commercial photography. All product pixels are rendered from geometry."""
import argparse,sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Vector
from spec import ROOT,VARIANTS,STATES
from build_workstation import build
from studio import lighting,camera,configure,output,postprocess
from finishes import finish

WORK=ROOT/'work'/'studio'
# Deltas from the closed assembly, in metres.
EXPLODE={
    'lid':(0,0,.245),'back':(.196,.343,.088),'side_R':(.38,.15,.103),
    'side_L':(-.39,.12,.105),'base':(.045,.07,-.262),'oven_feet':(.045,.07,-.311),
    'door':(-.366,-.414,-.042),'glass_in':(-.26,-.312,-.007),
    'glass_out':(-.474,-.526,-.077),'oven_pull':(-.554,-.631,-.086),
    'hinge':(-.366,-.48,-.135),'oven_rack':(-.044,-.33,.024),
    'oven_tray':(-.133,-.261,-.173),'heater_low':(0,-.104,-.073),
    'heater_high':(0,0,.102),'lamp':(0,0,.113),'fan':(.16,.15,.023),
    'control_panel':(.41,-.15,-.003),'display':(.41,-.15,-.003),
    'dial_temperature':(.609,-.234,.087),'dial_mode':(.609,-.234,.067),
    'dial_timer':(.609,-.234,.047)}

def isolate(s,explode):
    for o in s.scene.objects:
        if o.type=='MESH':
            o.hide_render=not 10<=o.pass_index<30
            if explode and not o.hide_render:
                offset=EXPLODE.get(o['assembly'],(0,0,0))
                o.location+=Vector(offset)
        if o.type=='LIGHT' and explode:
            o.location.z+=.10
            o.data.energy=.48

def fit(cam,ratio,margin,ortho=False):
    # Fit evaluated vertex silhouettes, iterating for perspective re-centring.
    dg=bpy.context.evaluated_depsgraph_get()
    points=[]
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH' and not obj.hide_render:
            o=obj.evaluated_get(dg)
            mat=np.asarray(o.matrix_world)
            a=np.empty(len(o.data.vertices)*3,np.float32)
            o.data.vertices.foreach_get('co',a)
            points.append(a.reshape(-1,3)@mat[:3,:3].T+mat[:3,3])
    pts=np.concatenate(points)
    for j in range(5):
        M=np.asarray(cam.matrix_world)
        c=(pts-M[:3,3])@M[:3,:3]
        xy=c[:,:2].copy()
        if not ortho:
            xy/=-c[:,2:3]
        lo,hi=xy.min(axis=0),xy.max(axis=0)
        size=max((hi-lo)*[1,ratio])/margin
        if j<4:
            move=(lo+hi)*.5*(1 if ortho else -np.median(c[:,2]))
            cam.location+=Vector(M[:3,:2]@move)
            bpy.context.view_layer.update()
    if ortho:
        cam.data.type='ORTHO'
        cam.data.ortho_scale=size
    else:
        cam.data.lens=cam.data.sensor_width/size
    return ((hi-lo)*[1,ratio]/size).tolist()

def floor(s,height,shadow=False):
    s.at()
    s.part(1)
    s.mat['floor']=finish('Seamless','ffffff' if shadow else '777d83',0,.66)
    o=s.box('Cove',(0,0,height-10),(440000,440000,20),'floor')
    o.is_shadow_catcher=shadow
    return o

def shoot(name,v,state,samples,small):
    s=build(v,state)
    full=name in ('hero','white','exploded')
    w,h=(1920,1080) if full else (960,1216)
    if small:
        w,h=w//2,h//2
    scene=s.scene
    configure(scene,w,h,samples)
    isolated=name in ('white','exploded')
    if isolated:
        isolate(s,name=='exploded')
    target=(-.237,-.03,.965) if isolated else (0,-.04,.57)
    cam=lighting(scene,target,.49 if name=='white' else 1.)
    az,el,dist,scale={
        'hero':(32,21,2.77,.869),'white':(28,10,1.44,.854),
        'exploded':(34,21,3.2,.861)}.get(name,(27,19,3.25,.93))
    camera(cam,az,el,dist,target,52)
    occupancy=fit(cam,w/h,scale,name=='exploded')
    catcher=None
    if name!='exploded':
        catcher=floor(s,820 if isolated else 0,name!='hero')
    if name=='hero':
        scene.view_settings.exposure=-.38
        for light in bpy.data.lights:
            if light.name=='Rim':
                light.energy*=1.72
            if light.name=='Firelight':
                light.energy=4
            if light.name=='Large silk':
                light.energy*=1.3
        scene.world.node_tree.nodes['Background'].inputs[1].default_value=.27
    if name=='white':
        scene.view_settings.exposure=-.37
        scene.world.node_tree.nodes['Background'].inputs[1].default_value=.24
        for lamp in bpy.data.lights:
            if lamp.name=='Large silk':
                lamp.energy*=.72
                bpy.data.objects[lamp.name].location.z+=.32
    if name=='exploded':
        scene.view_settings.exposure=.31
    if not full:
        scene.view_settings.exposure=-.37
    if catcher and catcher.is_shadow_catcher:
        scene.cycles.samples=min(32,samples)
        output(scene,WORK/(name+'_catcher.png'))
        catcher.is_shadow_catcher=False
        catcher.visible_camera=False
        scene.cycles.samples=samples
    output(scene,WORK/(name+'.png'))
    scene.render.use_persistent_data=False
    (WORK/(name+'.json')).write_text(json.dumps(dict(variant=v,state=state,
        occupancy_xy=occupancy,samples=samples,resolution=[w,h])))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--preview',action='store_true')
    p.add_argument('--samples',type=int,default=128)
    p.add_argument('--only',choices=['hero','white','exploded','states','variants'],nargs='+',
                   default=['hero','white','exploded','states','variants'])
    p.add_argument('--no-sheet',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    v=VARIANTS[0]
    for name in args.only:
        if name=='states':
            frames=[('state_'+str(j),v,k) for j,k in enumerate(STATES)]
        elif name=='variants':
            frames=[('variant_'+str(j),k,'closed') for j,k in enumerate(VARIANTS)]
        else:
            frames=[(name,v,'hero' if name=='hero' else 'closed')]
        for key,variant,state in frames:
            shoot(key,variant,state,24 if args.preview else args.samples,args.preview)
        if not args.no_sheet:
            postprocess(name)

if __name__=='__main__':
    main()
