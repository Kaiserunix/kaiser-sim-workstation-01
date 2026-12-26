"""Build an editable workstation. Run in an isolated Blender background process."""
import argparse
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from spec import ROOT,EXP,VARIANTS,STATES
from fabrication import Shop,actuate
from cabinet import cabinet
from oven import oven
from props import vessels
from exchange import export_all

def build(variant,state='closed'):
    s=Shop(variant)
    cabinet(s)
    oven(s)
    vessels(s)
    actuate(state)
    s.scene['pose']=state
    return s

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--variant',choices=VARIANTS,default=VARIANTS[0])
    parser.add_argument('--state',choices=STATES,default=STATES[0])
    parser.add_argument('--out-blend',type=Path)
    parser.add_argument('--export-all',action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    dest=(args.out_blend or EXP/('sim_workstation_'+args.variant+'.blend')).resolve()
    if not dest.is_relative_to(ROOT) or dest.suffix!='.blend':
        raise ValueError('Choose a project-local .blend file')
    dest.parent.mkdir(exist_ok=True,parents=True)
    s=build(args.variant,args.state)
    if args.export_all:
        export_all(s,args.variant)
    from studio import lighting,camera
    camera(lighting(s.scene),32,21,2.85,(0,-.04,.54),37)
    s.scene.render.engine='CYCLES'
    s.scene.cycles.samples=64
    s.scene.cycles.use_denoising=True
    s.scene.view_settings.look='AgX - Medium High Contrast'
    for screen in bpy.data.screens:
        for area in screen.areas:
            for browser in area.spaces:
                if browser.type=='FILE_BROWSER' and browser.params:
                    # Factory Shading workspace stores a user-specific home directory.
                    browser.params.directory=b'/'*128
                    browser.params.directory=b'//'
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_location=(0,0,.55)
                space.region_3d.view_distance=2.2
                space.region_3d.view_rotation=s.scene.camera.rotation_euler.to_quaternion()
                space.overlay.show_extras=False
                space.shading.color_type='MATERIAL'
                space.shading.show_cavity=True
    # Keep the native file directly auditable, including workspace UI data.
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=False,relative_remap=False)
    import re
    if re.search(rb'[A-Za-z]:[\\/][ -~]{3,}',dest.read_bytes()):
        raise ValueError('Unexpected drive path in native file')
    print('BUILT',dest.name,args.state,len(s.scene.objects))

if __name__=='__main__':
    main()
