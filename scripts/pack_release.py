"""Package an explicit, project-relative inventory. Never recurse into the workspace."""
import hashlib
import re
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile,ZIP_DEFLATED
from spec import ROOT,EXP,REND,VARIANTS,STATES

def inventory():
    yield ROOT/'README.md'
    yield ROOT/'BENCHMARK_REPORT.md'
    for name in ('build_workstation','cabinet','exchange','export_synthetic_dataset',
                 'fabrication','finishes','oven','pack_release','props','render_showcase',
                 'sheets','spec','studio','verify_mujoco','verify_workstation'):
        yield ROOT/'scripts'/(name+'.py')
    yield ROOT/'scripts'/'reproduce.ps1'
    for name in ('01_workstation_hero','02_oven_commercial_whitebg','03_oven_exploded_assembly',
                 '04_articulation_states_triptych','05_variants_comparison',
                 '06_ground_truth_passes_sheet','07_mujoco_physics_proof'):
        yield REND/(name+'.png')
    yield EXP/'workstation_verification.json'
    yield EXP/'mujoco_trace.csv'
    for v in VARIANTS:
        for ext in ('.blend','.glb','.usd'):
            yield EXP/('sim_workstation_'+v+ext)
        yield EXP/('mujoco_verification'+('' if v==VARIANTS[0] else '_'+v)+'.json')
        yield EXP/'mujoco'/('workstation_'+v+'.xml')
        yield EXP/'mujoco'/('inertia_'+v+'.json')
        urdf=EXP/'urdf'/('workstation_'+v+'.urdf')
        yield urdf
        for node in ElementTree.parse(urdf).findall('.//mesh'):
            rel=node.get('filename')
            assert re.fullmatch(r'meshes/(collision|visual)/'+v+r'_[a-zA-Z0-9_]+\.obj',rel)
            yield urdf.parent/rel
        for state in STATES:
            for i in range(8):
                for name in ('rgb.png','depth_mm.png','depth_m.npy','normal.png','seg_mask.png','meta.json'):
                    yield EXP/'dataset'/v/state/('cam_%02d'%i)/name

def package():
    paths=sorted(inventory())
    assert len(set(paths))==len(paths)
    dest=ROOT/'Kaiser-Sim-Workstation-01.zip'
    rows=[]
    with ZipFile(dest,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for path in paths:
            assert path.resolve()==path and path.is_relative_to(ROOT)
            rel=path.relative_to(ROOT).as_posix()
            data=path.read_bytes()
            assert not re.search(rb'[A-Za-z]:[\\/]Users[\\/]',data,re.I),rel
            assert str(ROOT).encode() not in data and ROOT.as_posix().encode() not in data
            digest=hashlib.sha256(data).hexdigest()
            rows.append(digest+'  '+rel)
            z.writestr(rel,data)
        z.writestr('SHA256SUMS.txt','\n'.join(rows)+'\n')
    with ZipFile(dest) as z:
        assert z.testzip() is None
        for row in z.read('SHA256SUMS.txt').decode().splitlines():
            digest,rel=row.split('  ',1)
            assert hashlib.sha256(z.read(rel)).hexdigest()==digest
        print('Verified',len(rows),'files plus inventory, bytes',dest.stat().st_size)

if __name__=='__main__':
    package()
