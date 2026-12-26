"""Cycles multi-pass ground truth. No resampling, display transform or AA on IDs."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse,json,struct,zlib
import bpy
import numpy as np
from mathutils import Vector
from spec import ROOT,EXP,VARIANTS,STATES,CLASSES,PROPS,ORIGINS,si
from build_workstation import build
from fabrication import actuate
from studio import camera,lighting,configure,calibration,output,postprocess

# Degrees, metres, millimetre focal length. Shared across all mechanisms and finishes.
VIEWS=[
    (29,19,2.52,(0,-.04,.57),45),
    (-34,24,2.55,(0,-.04,.57),45),
    (0,7,2.28,(0,-.05,.56),48),
    (54,37,2.52,(0,-.06,.60),44),
    (-18,58,2.37,(0,-.04,.69),44),
    (16,18,1.25,(-.237,-.14,.96),54),
    (-12,29,1.2,(.251,-.035,.905),50),
    (-27,21,1.95,(0,-.22,.45),42)]
TMP=ROOT/'work'/'passes'

def png(file,a):
    h,w=a.shape[:2]
    depth,kind=(16,0) if a.ndim==2 else (8,2)
    def chunk(code,data):
        return struct.pack('>I',len(data))+code+data+struct.pack('>I',zlib.crc32(code+data))
    header=struct.pack('>IIBBBBB',w,h,depth,kind,0,0,0)
    raw=b''.join(b'\x00'+row.tobytes() for row in a.astype('>u2' if depth==16 else 'u1'))
    file.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))

def passes(s):
    s.use_nodes=True
    view=s.view_layers[0]
    view.use_pass_z=view.use_pass_normal=view.use_pass_object_index=True
    view.pass_alpha_threshold=0.
    tree=s.node_tree
    tree.nodes.clear()
    layer=tree.nodes.new('CompositorNodeRLayers')
    color=tree.nodes.new('CompositorNodeComposite')
    tree.links.new(layer.outputs['Image'],color.inputs[0])
    dest=tree.nodes.new('CompositorNodeOutputFile')
    dest.base_path=str(TMP)
    dest.format.file_format='OPEN_EXR'
    dest.format.color_mode='RGB'
    dest.format.color_depth='32'
    dest.file_slots[0].path='Depth'
    tree.links.new(layer.outputs['Depth'],dest.inputs[0])
    for key in ('Normal','IndexOB'):
        tree.links.new(layer.outputs[key],dest.file_slots.new(key))
    s.frame_set(1)

def read_pass(key,w,h):
    path=TMP/(key+'0001.exr')
    img=bpy.data.images.load(str(path),check_existing=False)
    img.colorspace_settings.name='Non-Color'
    a=np.empty(w*h*4,np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h,w,4)[::-1,:,:3].copy()

def check_rays(s,K,T,depth,seg,normal):
    """Trace the pixel centre and a grid of interior samples against the evaluated mesh."""
    graph=bpy.context.evaluated_depsgraph_get()
    origin=Vector(T[:3,3])
    h,w=depth.shape
    x,y=w//2,h//2
    inv=T[:3,:3]@np.linalg.inv(K)
    def sample(x,y):
        ray=Vector(inv@np.array([x+.5,y+.5,1])).normalized()
        hit,loc,n,_,o,_=s.ray_cast(graph,origin,ray)
        if not hit:
            return None
        d=(loc-origin).length
        return dict(pixel=[int(x),int(y)],measured_m=float(depth[y,x]),analytic_m=d,
                    relative_error=abs(float(depth[y,x])-d)/d,ray_id=o.pass_index,
                    mask_id=int(seg[y,x]),normal_dot=float(np.dot(normal[y,x],np.asarray(n))))
    center=sample(x,y)
    values=[]
    for y in range(10,h-4,21):
        for x in range(10,w-4,21):
            r=seg[y-2:y+3,x-2:x+3]
            if not r[2,2] or r.max()!=r.min() or np.ptp(depth[y-2:y+3,x-2:x+3])>.032:
                continue
            point=sample(x,y)
            if point:
                values.append(point)
    if center is None or center['mask_id']==0 or len(values)<10:
        raise ValueError(('No centre surface',center,len(values)))
    return dict(center=center,sample_count=len(values),max_relative_error=max(v['relative_error'] for v in values),
                id_mismatches=sum(v['mask_id']!=v['ray_id'] for v in values),
                median_normal_dot=float(np.median([v['normal_dot'] for v in values])))

def frame(s,v,state,index,q,samples):
    cam='cam_%02d'%index
    folder=EXP/'dataset'/v/state/cam
    camera(s.camera,*VIEWS[index])
    K,T,W=calibration(s)
    output(s,folder/'rgb.png')
    w,h=s.render.resolution_x,s.render.resolution_y
    z,n,idx=[read_pass(k,w,h) for k in ('Depth','Normal','IndexOB')]
    z=z[:,:,0]
    idx=idx[:,:,0]
    assert np.all(idx==np.rint(idx)) and set(np.unique(idx))<=set(CLASSES)|{0}
    mask=idx.astype(np.uint16)
    valid=mask!=0
    assert np.array_equal(valid,(z>0)&(z<65)) and valid.any(),(z.min(),z.max(),idx.max(),np.sum(valid))
    # Cycles perspective Z is axial depth. Store radial range in both depth files.
    y,x=np.indices((h,w))
    scale=np.sqrt(1+((x+.5-K[0,2])/K[0,0])**2+((y+.5-K[1,2])/K[1,1])**2)
    z=np.where(valid,z*scale,0.)
    assert np.isfinite(n).all()
    norm=np.linalg.norm(n,axis=2,keepdims=True)
    n=np.where(valid[:,:,None],n/np.maximum(norm,1e-8),0.)
    normal=np.rint((np.clip(n,-1,1)+1)*127.5).astype('uint8')
    normal[~valid]=0
    check=check_rays(s,K,T,z,mask,n)
    print('RAY',cam,check,flush=True)
    assert check['center']['relative_error']<.015 and check['max_relative_error']<.015
    assert not check['id_mismatches'] and check['median_normal_dot']>.98
    png(folder/'seg_mask.png',mask)
    png(folder/'normal.png',normal)
    png(folder/'depth_mm.png',np.rint(z*1000).astype('uint16'))
    np.save(folder/'depth_m.npy',z.astype('float16'))
    instances=[]
    for key,name in CLASSES.items():
        yy,xx=np.nonzero(mask==key)
        if xx.size:
            instances.append(dict(class_id=key,semantic=name,area=int(xx.size),
                bbox=list(map(int,[xx.min(),yy.min(),xx.max(),yy.max()]))))
    meta=dict(variant=v,state=state,camera=cam,resolution=[w,h],samples=samples,
        K=K.tolist(),T_c2w=T.tolist(),T_w2c=W.tolist(),qpos={k+'_joint':x for k,x in q.items()},
        free_poses_wxyz={k:[*si(ORIGINS[k]),1,0,0,0] for k in PROPS},
        axes='camera right/down/forward, world Z up, pixel centres at (i+.5,j+.5)',
        depth='Euclidean lens-to-surface range, background zero',normal='world XYZ, (v+1)*127.5',
        segmentation='Cycles IndexOB, semantic part instance, inclusive xyxy',
        instances=instances,ray_check=check)
    (folder/'meta.json').write_text(json.dumps(meta,indent=2),encoding='utf8')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--variant',choices=VARIANTS,nargs='+',default=VARIANTS)
    p.add_argument('--state',choices=STATES,nargs='+',default=STATES)
    p.add_argument('--cams',nargs='+',type=int,choices=range(8),default=range(8))
    p.add_argument('--samples',choices=range(32,49),default=32,type=int)
    p.add_argument('--no-sheet',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    TMP.mkdir(exist_ok=True,parents=True)
    for v in args.variant:
        s=build(v).scene
        lighting(s)
        configure(s,640,480,args.samples)
        s.render.image_settings.color_mode='RGB'
        s.render.film_transparent=False
        passes(s)
        for state in args.state:
            q=actuate(state)
            for idx in args.cams:
                frame(s,v,state,idx,q,args.samples)
    if not args.no_sheet:
        postprocess('dataset')
if __name__=='__main__':
    main()
