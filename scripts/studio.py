"""Shared light rig, perspective camera and Cycles configuration."""
import bpy
from mathutils import Vector
from math import radians,cos,sin
import numpy as np
from spec import ROOT

def aim(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()

def lighting(scene,target=(0,0,.71),scale=1.):
    world=bpy.data.worlds.new('Paper sky')
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes['Background']
    bg.inputs[0].default_value=(.54,.63,.78,1)
    bg.inputs[1].default_value=.46
    def softbox(name,xyz,w,h,power,col):
        data=bpy.data.lights.new(name,'AREA')
        data.shape='RECTANGLE'
        data.size=w*scale
        data.size_y=h*scale
        data.energy=power*scale**2
        data.color=col
        o=bpy.data.objects.new(name,data)
        scene.collection.objects.link(o)
        o.location=Vector(target)+Vector(xyz)*scale
        aim(o,target)
    softbox('Large silk',(-1.7,-1.6,2.1),1.55,1.45,145,(1,.89,.77))
    softbox('Sky strip',(1.5,-.5,1.35),.56,1.8,83,(.73,.85,1))
    softbox('Rim',(.35,1.35,1.6),1.6,.48,145,(1,.83,.68))
    softbox('Face card',(-.4,-2.2,.1),.38,1.45,28,(.95,.96,1))
    data=bpy.data.cameras.new('Calibrated lens')
    cam=bpy.data.objects.new('Studio',data)
    scene.collection.objects.link(cam)
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    data.clip_start=.01
    data.clip_end=100
    scene.camera=cam
    return cam

def configure(s,w,h,samples):
    p=bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type='OPTIX'
    p.refresh_devices()
    for device in p.devices:
        device.use=device.type=='OPTIX'
    if not any(d.use for d in p.devices):
        raise RuntimeError('OptiX unavailable')
    s.render.engine='CYCLES'
    c=s.cycles
    c.device='GPU'
    c.samples=samples
    c.use_adaptive_sampling=False
    c.use_denoising=True
    c.denoiser='OPTIX'
    c.max_bounces=10
    c.transmission_bounces=8
    c.glossy_bounces=4
    c.diffuse_bounces=3
    c.sample_clamp_indirect=5
    c.use_light_tree=True
    c.seed=127
    r=s.render
    r.resolution_x=w
    r.resolution_y=h
    r.resolution_percentage=100
    r.image_settings.file_format='PNG'
    r.image_settings.color_mode='RGBA'
    r.image_settings.color_depth='8'
    r.film_transparent=True
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.22
    r.use_persistent_data=False
    r.dither_intensity=0

def camera(cam,az,el,dist,target,lens):
    a,t=radians(az),radians(el)
    cam.location=Vector(target)+Vector((sin(a)*cos(t),-cos(a)*cos(t),sin(t)))*dist
    aim(cam,target)
    cam.data.lens=lens
    bpy.context.view_layer.update()

def calibration(s):
    cam=s.camera
    w,h=s.render.resolution_x,s.render.resolution_y
    f=w*cam.data.lens/cam.data.sensor_width
    K=np.array([[f,0,w*.5],[0,f,h*.5],[0,0,1]])
    T=np.asarray(cam.matrix_world)@np.diag([1,-1,-1,1])
    return K,T,np.linalg.inv(T)

def output(s,path):
    path.parent.mkdir(exist_ok=True,parents=True)
    s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)

def postprocess(*args):
    import subprocess
    python=ROOT/'.venv'/'Scripts'/'python.exe'
    subprocess.run([str(python),str(ROOT/'scripts'/'sheets.py'),*map(str,args)],cwd=ROOT,check=True)
