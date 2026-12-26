"""Drive all mechanisms with bounded position references. No writes to measured qpos."""
import argparse
import json
import sys
sys.dont_write_bytecode=True
from math import degrees,radians
import numpy as np
import mujoco as mj
from PIL import Image, ImageDraw, ImageFont
from spec import EXP,REND,PROPS,VARIANTS,JOINTS

def exercise(model):
    d=mj.MjData(model)
    assert model.opt.timestep==.002 and model.nu==7
    indices=[model.joint(k+'_joint').qposadr[0] for k in JOINTS]
    assert all(model.joint(k+'_joint').type[0]==mj.mjtJoint.mjJNT_FREE for k in PROPS)
    trace=[]
    stills=[]
    peak_depth=0.
    max_excursion=0.
    max_tilt=0.
    def step():
        nonlocal peak_depth,max_excursion,max_tilt
        mj.mj_step(model,d)
        assert np.isfinite(d.qpos).all() and np.isfinite(d.qvel).all() and not d.warning.number.any()
        peak_depth=max(peak_depth,-float(np.min(d.contact.dist,initial=0)))
        f=np.zeros(6)
        force=0.
        for i in range(d.ncon):
            mj.mj_contactForce(model,d,i,f)
            force+=float(f[0])
        for k in PROPS:
            j=d.joint(k+'_joint')
            max_tilt=max(max_tilt,degrees(2*np.arcsin(min(1.,np.linalg.norm(j.qpos[4:6])))))
            max_excursion=max(max_excursion,float(np.linalg.norm(j.qpos[:3]-model.body(k).pos)))
        trace.append([d.time,*d.qpos[indices],force])
    def save():
        stills.append(d.qpos.copy())
    def move(k,goal):
        a=d.actuator(k)
        start=float(a.ctrl[0])
        for t in np.linspace(0,1,350):
            a.ctrl[0]=start+(goal-start)*t*t*(3-2*t)
            step()
        for _ in range(220):
            step()
        return float(d.joint(k+'_joint').qpos[0])
    for _ in range(500):
        step()
    save()
    speeds={k:float(np.linalg.norm(d.joint(k+'_joint').qvel[:3])) for k in PROPS}
    result={'T1':dict(steps=500,dt_s=.002,max_penetration_mm=peak_depth*1000,max_tilt_deg=max_tilt,
                      max_displacement_mm=max_excursion*1000,terminal_speed_m_s=speeds,
                      passed=peak_depth<.002 and max_tilt<1 and max_excursion<.002 and max(speeds.values())<.001)}
    door='oven_door'
    angle=degrees(move(door,radians(80)))
    save()
    back=degrees(move(door,0))
    result['T2']=dict(open_deg=angle,return_deg=back,passed=77<=angle<=82 and abs(back)<=1.5)
    # Balance the gravitational moment while the rack passes over the open door.
    target=radians(80)
    body=model.body(door)
    y,z=body.ipos[1:]
    moment=body.mass[0]*9.81*(z*np.sin(target)-y*np.cos(target))
    held=degrees(move(door,target-moment/model.actuator(door).gainprm[0]))
    sliders={}
    for k,goal in [('oven_rack',.15),('upper_drawer',.24),('lower_drawer',.24)]:
        start=len(trace)
        value=move(k,goal)
        save()
        end=move(k,0)
        path=np.array(trace[start:])[:,list(JOINTS).index(k)+1]
        reversal=max(float(-np.min(np.diff(path[:570]))),float(np.max(np.diff(path[570:]))),0.)
        speed=float(np.max(np.abs(np.diff(path))))/.002
        sliders[k]=dict(out_m=value,return_m=end,max_reversal_per_step_m=reversal,
                        peak_speed_m_s=speed,passed=abs(goal-value)<=.005 and abs(end)<.001 and
                        reversal<.00005 and speed<.8)
        if k=='oven_rack':
            move(door,0)
    result['T3']=sliders.pop('oven_rack')
    result['T3']['door_deg']=held
    result['T3']['passed']=result['T3']['passed'] and abs(held-80)<.2
    result['T4']=dict(**sliders,passed=all(x['passed'] for x in sliders.values()))
    runs=[]
    for _ in range(3):
        mj.mj_resetData(model,d)
        states=[]
        for i in range(500):
            d.actuator(door).ctrl[0]=radians(80)*min(i/250,1)
            d.actuator('upper_drawer').ctrl[0]=.1*min(i/300,1)
            mj.mj_step(model,d)
            states.append(np.r_[d.qpos,d.qvel])
        runs.append(np.array(states))
    error=float(np.max(np.abs(np.array(runs)-runs[0])))
    result['T5']=dict(resets=3,steps_per_run=500,max_state_error=error,passed=error<1e-6)
    # Auxiliary tests are independent of the five requested traces.
    mj.mj_resetData(model,d)
    for k in list(JOINTS)[4:]:
        d.actuator(k).ctrl[0]=3.8
    mj.mj_step(model,d,500)
    knobs={k:float(d.joint(k+'_joint').qpos[0]) for k in list(JOINTS)[4:]}
    assert all(abs(angle-3.8)<.005 for angle in knobs.values())
    return result,np.array(trace),stills,peak_depth,knobs

def capture(m,stills):
    frames=[]
    try:
        with mj.Renderer(m,height=342,width=456,max_geom=1500) as r:
            d=mj.MjData(m)
            for i in (0,2,4):
                d.qpos[:]=stills[i]
                mj.mj_forward(m,d)
                cam=mj.MjvCamera()
                mj.mjv_defaultCamera(cam)
                cam.lookat[:]=(-.237,-.11,.956) if i==2 else (0,-.06,.54)
                cam.azimuth=115 if i==2 else 119
                cam.elevation=-23
                cam.distance=.87 if i==2 else 1.94
                r.update_scene(d,camera=cam)
                frame=r.render()
                if frame.std()<3:
                    raise RuntimeError('Blank framebuffer')
                frames.append(Image.fromarray(frame.copy()))
        return frames
    except Exception as err:
        print('Renderer unavailable:',type(err).__name__)
        return []

def proof(trace,frames,tests):
    im=Image.new('RGB',(1920,1080),'#111922')
    p=ImageDraw.Draw(im)
    def label(x,y,txt,size=22,color='#e0e8ed'):
        p.text((x,y),txt,font=ImageFont.load_default(size=size),fill=color)
    teal='#77e0c8'
    label(62,37,'KAISER  /  01     +     PHYSICS LAB',26,teal)
    label(62,84,'Articulation under gravity',52)
    label(1460,104,'MuJoCo    /    500 Hz    /    SI',26)
    if frames:
        for i,frame in enumerate(frames):
            im.paste(frame.resize((584,438),Image.Resampling.LANCZOS),(62+i*605,173))
            label(82+i*605,568,['01    /    Rest','02    /    Rack extended','03    /    Lower drawer'][i],22)
    top=637 if frames else 170
    step=(997-top)//5
    for i,(name,unit,scale,hi) in enumerate([('Door','deg',180/np.pi,85),('Rack','mm',1000,160),
                        ('Upper','mm',1000,260),('Lower','mm',1000,260),('Contact','N',1,trace[:,-1].max()*1.05)]):
        y=top+i*step
        data=trace[:,i+1 if i<4 else -1]*scale
        label(62,y+5,name,22)
        label(178,y+5,'peak %.1f %s'%(data.max(),unit),18,teal)
        p.line((340,y+step-12,1230,y+step-12),fill='#425260')
        p.line([(340+t/trace[-1,0]*890,y+step-12-z/hi*(step-18)) for t,z in zip(trace[:,0],data)],
               fill=teal if i%2==0 else '#f3b67e',width=3)
    for t in range(0,int(trace[-1,0])+1,2):
        label(340+t/trace[-1,0]*890,1000,str(t)+' s',18)
    notes=['Rest    %.4f mm'%tests['T1']['max_penetration_mm'],
           'Hinge    %.2f deg steady'%tests['T2']['open_deg'],
           'Rack    %.2f mm'%(tests['T3']['out_m']*1000),
           'Drawers    %.2f / %.2f mm'%tuple(tests['T4'][k+'_drawer']['out_m']*1000 for k in ('upper','lower')),
           'Repeatability    %.2g'%tests['T5']['max_state_error']]
    for i,(k,v) in enumerate(tests.items()):
        y=top+step*i
        label(1295,y+5,k+'    '+notes[i],22)
        label(1780,y+5,'PASS' if v['passed'] else 'FAIL',22,teal if v['passed'] else 'red')
    REND.mkdir(exist_ok=True)
    im.save(REND/'07_mujoco_physics_proof.png')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--variant',choices=VARIANTS,default=VARIANTS[0])
    v=parser.parse_args().variant
    m=mj.MjModel.from_xml_path(str(EXP/'mujoco'/('workstation_'+v+'.xml')))
    tests,trace,stills,depth,knobs=exercise(m)
    main=v==VARIANTS[0]
    frames=capture(m,stills) if main else []
    if main:
        proof(trace,frames,tests)
        np.savetxt(EXP/'mujoco_trace.csv',trace,delimiter=',',header=','.join(['seconds',*JOINTS,'normal_force_N']))
    report=dict(variant=v,version=mj.__version__,tests=tests,frames=len(frames),knob_angles_rad=knobs,
                full_motion_peak_penetration_mm=depth*1000)
    name='mujoco_verification'+('' if main else '_'+v)+'.json'
    (EXP/name).write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
    if not all(v['passed'] for v in tests.values()) or depth>=.002:
        raise SystemExit(1)

if __name__=='__main__':
    main()
