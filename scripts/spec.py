"""SI joint contract. Millimetres are used only for drafting and machining dimensions."""
from pathlib import Path
from math import radians

ROOT = Path(__file__).resolve().parents[1]
EXP, REND = ROOT / 'exports', ROOT / 'renders'
VARIANTS = ('v1_nordic_slate', 'v2_warm_walnut', 'v3_lab_brushed')
STATES = ('closed', 'door_rack_open', 'drawers_open')
PROPS = ('prop_ceramic_mug', 'prop_thermal_carafe', 'prop_spice_jar')
BASE = 'workstation'
DIALS = ('temperature', 'mode', 'timer')
# Origin in mm, unit axis, maximum, mass (kg), diagonal inertia,
# local centre of mass (m), position gain, viscous damping.
JOINTS = {
    'oven_door': ((-277,-183,860),(1,0,0),1.43,1.56,(.032,.048,.018),(0,-.005,.129),95,3.5),
    'oven_rack': ((-277,-18,958),(0,-1,0),.16,.46,(.003,.004,.007),(0,0,0),450,29),
    'upper_drawer': ((0,-275,610),(0,-1,0),.26,10,(.54,1.01,1.36),(0,.186,-.03),3200,350),
    'lower_drawer': ((0,-275,260),(0,-1,0),.26,10,(.54,1.01,1.36),(0,.186,-.03),3200,350),
}
for name, z in zip(DIALS,(196,131,66)):
    JOINTS['knob_'+name] = ((-62,-188,820+z),(0,-1,0),4.71239,.078,
                            (.000014,.000018,.000014),(0,-.009,0),.36,.006)
ORIGINS = {BASE:(0,0,0), **{k:j[0] for k,j in JOINTS.items()},
           **dict(zip(PROPS,((152,-136,820),(284,62,820),(411,-92,820))))}
CLASSES = {1:'cabinet',2:'worktop',3:'backsplash',4:'drawer_slides',5:'upper_drawer',
           6:'lower_drawer',7:'upper_pull',8:'lower_pull',10:'oven_case',11:'liner',
           12:'heater',13:'fan',14:'oven_door',15:'double_glazing',16:'oven_pull',
           17:'hinges',18:'oven_rack',19:'oven_tray',20:'control_panel',21:'temperature',
           22:'mode',23:'timer',24:'display',25:'lamp',26:'oven_feet',
           31:PROPS[0],32:PROPS[1],33:PROPS[2]}

def pose(state):
    q = dict.fromkeys(JOINTS,0.)
    if state == STATES[1]:
        q.update(oven_door=radians(80), oven_rack=.15)
    if state == STATES[2]:
        q.update(upper_drawer=.16, lower_drawer=.25)
    if state == 'hero':
        q.update(oven_door=radians(25), knob_temperature=1.15, knob_mode=.38, knob_timer=.8)
    return q

def linear(k):
    return k.endswith(('drawer','rack'))

def si(v):
    return tuple(x*.001 for x in v)
