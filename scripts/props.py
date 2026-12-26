"""Turned vessels, swept handles and individual low-poly seasoning grains."""
from math import cos,sin,tau
from random import Random
from spec import ORIGINS,PROPS
from fabrication import arc_path

def vessels(s):
    for i,make in enumerate((mug,carafe,jar)):
        k=PROPS[i]
        s.at(ORIGINS[k],k)
        s.part(31+i)
        make(s)

def mug(s):
    cup=s.turn('Thrown mug',(0,0,0),[(31,0),(35,0.6),(37,2),(39,6),(39.8,11),
        (41,27),(42,87),(42,94),(41.4,95.4),(40,96),(38.5,95.5),(38,94),
        (38,86),(37,25),(35,11),(33,8),(29,7)],'ceramic',112)
    cup.data.materials.append(s.mat['glaze'])
    for poly in cup.data.polygons:
        if 7*112<=poly.index<16*112 or poly.index==len(cup.data.polygons)-1:
            poly.material_index=1
    path=[(40,0,76),(58,0,78),(75,0,70),(75,0,45),(67,0,31),(50,0,21),(39,0,22)]
    s.pipe('Loop grip',arc_path(path,16),6.3,'ceramic',28)
    s.collider((0,0,48),(82,82,96),'cylinder')
    for z in (22,76):
        s.collider((54,0,z),(27,12,11))
    s.collider((72,0,54),(11,12,44))

def carafe(s):
    s.turn('Vacuum body',(0,0,0),[(50,3),(54,4),(56,8),(56,16),(47,146),
          (46,153),(42,160),(34,167),(33,172),(33,181),(32.6,182),(32.2,181),
          (32.2,172),(33.2,166.6),(41.3,159.5),(45.2,152.8),(46.2,146),
          (55.2,16),(55.2,8.2),(53.4,4.8),(50,4.1)],'steel',112)
    s.rod('Heel',(0,0,1.5),53,3,'ink',e=.9,n=88)
    s.turn('Thermal break',(0,0,177),[(33,0),(36,1),(36,5),(33,5)],'ink',88,loop=True)
    s.turn('Seal',(0,0,182),[(31,0),(35,0),(35,3),(31,3)],'ink',88,loop=True)
    s.turn('Stopper',(0,0,185),[(35,0),(36,2),(35,5),(29,8),(14,10)],'ink',96)
    s.rod('Press pivot',(19,0,197),8,5,'steel',e=.7)
    s.box('Thumb latch',(43,0,202.25),(59,19,5.5),'ink',2.5)
    s.box('Pivot bracket',(47,0,179),(23,18,7),'ink',2.3)
    s.pipe('Bakelite grip',arc_path([(54,0,180),(84,0,180),(94,0,157),
             (93,0,84),(86,0,52),(51,0,42)],23),9,'ink',30)
    s.pipe('Gooseneck',arc_path([(-52,0,39),(-79,0,41),(-96,0,67),(-108,0,140),
             (-124,0,169),(-148,0,177)],25,14),7,'steel',32,bore=5.75)
    s.collider((0,0,24),(110,110,48),'cylinder')
    s.collider((0,0,104),(98,98,112),'cylinder')
    s.collider((0,0,177),(70,70,34),'cylinder')
    s.collider((43,0,202),(56,18,6))
    s.collider((92,0,112),(17,18,120))
    for z in (47,180):
        s.collider((68,0,z),(35,17,15))
    for x,z in [(-68,41),(-90,57),(-98,81),(-102,106),(-107,131),(-116,154),(-136,172)]:
        s.collider((x,0,z),(24 if z in (41,172) else 14,14,14 if z in (41,172) else 24))

def jar(s):
    s.turn('Glass pot',(0,0,0),[(28,0),(31,1),(33,3),(34,6),(34,80),(33,86),
        (29,90),(29,97),(26,97),(26,89),(30.5,84),(31,79),(31,9),(29,7),(25,6)],'lens',96)
    s.turn('Walnut screw cap',(0,0,97),[(31,0),(33,1.5),(33,16),(31,18.5),(27,19)],'wood',96)
    s.turn('Cap reveal',(0,0,98),[(33,0),(33.3,0),(33.3,1),(33,1)],'ink',80,loop=True)
    s.turn('Seasoning core',(0,0,6.3),[(24,0),(28,1),(29,4),(29,57),(27,60)],'spice')
    rng=Random(27)
    verts,faces=[],[]
    for j in range(1750):
        a=rng.random()*tau
        r=29.6 if j<1390 else 28*rng.random()**.5
        x,y,z=r*cos(a),r*sin(a),rng.uniform(11,65) if j<1390 else rng.uniform(66.4,69)
        d=rng.uniform(.38,1.23)
        n=len(verts)
        verts.extend([(x+d,y,z),(x,y+d,z),(x-d,y,z),(x,y-d,z),(x,y,z+d),(x,y,z-d)])
        for i in range(4):
            k=n+(i+1)%4
            faces.extend([(n+i,k,n+4),(k,n+i,n+5)])
    o=s.mesh('Paprika and seeds',(0,0,0),verts,faces,'spice')
    o.data.materials.append(s.mat['flake'])
    for j in range(1750):
        if rng.random()<.31:
            for i in range(8):
                o.data.polygons[j*8+i].material_index=1
    s.collider((0,0,43),(68,68,86),'cylinder')
    s.collider((0,0,101),(64,64,30),'cylinder')
