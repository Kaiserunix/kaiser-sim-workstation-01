"""Aurora 44. X is along the spindle of the drop door, front is -Y."""
import bpy
from math import pi,tau,sin,cos
from spec import DIALS
from fabrication import arc_path

ORIGIN=(-237,0,820)
def oven(s):
    s.at(ORIGIN)
    b=s.box
    foot=(16,24,17)[s.i]
    s.part(26)
    for f in (-1,1):
        for g in (-1,1):
            p=(f*184,g*128)
            s.rod('Foot bumper',(*p,2),15,4,'ink',e=.9)
            s.turn('Flared ferrule',(*p,4),[(15,0),(16,2),(19,foot-5),(18,foot-4)],'trim')
            s.collider((*p,foot/2),(30,30,foot))
    s.part(10,'base')
    b('Bottom pan',(0,-7,foot+5),(440,324,10),'case',3,True)
    b('Lower return',(0,-175,(28+foot)/2),(431,12,28-foot),'case',1.6,True)
    b('Plinth reveal',(0,-182,26),(416,2,2),'trim',.6)
    s.part(10,'lid')
    b('Canopy',(0,-7,284),(440,324,12),'case',5 if s.i==1 else 3,True)
    b('Header',(0,-174,287.4),(432,10,5.2),'trim',1.4)
    s.part(10,'back')
    b('Back cover',(0,151,(288+foot)/2),(440,8,268-foot),'satin',2,True)
    for f in (-1,1):
        s.part(10,'side_L' if f<0 else 'side_R')
        x=217*f
        # Separate lands leave open air passages through the outer skin.
        b('Front cheek',(x,-115,(288+foot)/2),(6,108,268-foot),'case',1.6,True)
        b('Rear cheek',(x,139,(288+foot)/2),(6,16,268-foot),'case',1.2,True)
        b('Side skirt',(x,35,(foot+122)/2),(6,192,102-foot),'case',1,True)
        b('Side brow',(x,35,249),(6,192,58),'case',1,True)
        for j in range(10):
            b('Vent land',(x,35,115.5+11*j),(6,192,7),'case',1.05,True)
        b('Air baffle',(f*210,35,165),(3,204,125),'ink',1,True)
        if s.i==2:
            for j in range(10):
                b('Copper heat sink',(223*f,35,115.5+11*j),(6,183,4),'trim',.9)
        for y in (-140,139):
            for z in (53,259):
                s.rod('Torx cap',(f*220.65,y,z),3,1.3,'satin','X',.4,12)
                s.rod('Socket',(f*221.4,y,z),1.5,.2,'ink','X',.04,6)
    s.part(11,'liner')
    for z in (43,269):
        b('Chamber deck',(-40,-11,z),(324,316,4),'satin',1.1,True)
    for f in (-1,1):
        b('Chamber side',(-40+160*f,-11,156),(4,316,222),'satin',.8,True)
    b('Reflector',(-40,145,156),(316,4,222),'steel',.8,True)
    s.bezel('Oven gasket',(-40,-170,156),337,240,2,10,9,'ink',.4)
    for f in (-1,1):
        for z in ([54,136,180,209] if s.i==2 else [54,136,195]):
            b('Shelf support',(-40+152*f,-14,z-2),(12,290,4),'steel',1.25,True)
    s.part(19)
    b('Enamel catcher',(-40,-13,55),(310,286,2),'black',.85,True)
    for f in (-1,1):
        b('Drip flange',(-40+154*f,-13,60),(2,286,8),'black',.8,True)
        b('Drip rim',(-40,-13+142*f,60),(306,2,8),'black',.8,True)
    b('Tray lip',(-40,-158,60),(130,4,6),'steel',1,True)
    s.part(13)
    s.rod('Impeller well',(-40,142,159),68,2,'ink','Y',.7,80)
    for j in range(8):
        a=tau*j/8
        o=b('Vane',(-40+34*cos(a),139,159+34*sin(a)),(45,3,18),'satin',1)
        o.rotation_euler.y=-a-.31
    for j in range(6):
        s.turn('Concentric grille',(-40,135,159),
               [(r+19+j*9,z) for r,z in [(0,-1.5),(2,-1.5),(2,1.5),(0,1.5)]],
               'steel',80,'Y',loop=True)
    for j in range(3):
        o=b('Fan brace',(-40,132.5,159),(136,2,3),'steel',.65)
        o.rotation_euler.y=j*pi/3
    s.rod('Hub',(-40,130,159),15,8,'satin','Y',1.4)
    s.collider((-40,134.5,159),(135,17,137))
    for z in (78,244):
        s.part(12,'heater_low' if z<100 else 'heater_high')
        path=[(-177,123),(-177,-133),(-112,-133),(-112,98),(-40,98),(-40,-133),
              (32,-133),(32,98),(96,98),(96,123)]
        s.pipe('Serpentine',arc_path([(x,y,z) for x,y in path],26,12),3.45,'heat')
        for x in (-177,96):
            s.rod('Porcelain terminal',(x,133,z),7,20,'glaze','Y',1.4)
        for (x,y),(X,Y) in zip(path,path[1:]):
            s.collider(((x+X)/2,(y+Y)/2,z),(max(7,abs(X-x)-1),max(7,abs(Y-y)-1),7))
    s.part(25)
    s.rod('Lamp shroud',(-72,-48,264),23,6,'satin')
    s.turn('Quartz diffuser',(-72,-48,261),[(9,-6),(16,-4),(19,0)],'lamp')
    light=bpy.data.lights.new('Firelight','POINT')
    light.energy=2.8
    light.color=(1,.415,.127)
    light.shadow_soft_size=.018
    light.transmission_factor=0
    light.specular_factor=.08
    o=bpy.data.objects.new('Firelight',light)
    s.cols[25].objects.link(o)
    o.location=(-.309,-.048,1.069)
    o.visible_transmission=False
    o.visible_glossy=False
    rack(s)
    door(s)
    console(s)

def rack(s):
    s.at(ORIGIN,'oven_rack')
    s.part(18)
    for z in ([138,182] if s.i==2 else [138]):
        for f in (-1,1):
            s.rod('Rack shoe',(-40+152*f,-18,z),2,280,'steel','Y')
            s.collider((-40+152*f,-18,z),(4,280,4))
            s.rod('Cross member',(-40,-18+138*f,z),2,300,'steel','X')
            s.collider((-40,-18+138*f,z),(300,4,4))
        for j in range(-10,11):
            s.rod('Rack wire',(-40+14*j,-18,z+3.3),1.3,280,'steel','Y',.25,16)
            s.collider((-40+14*j,-18,z+3.3),(2.6,280,2.6))
    if s.i==2:
        for f in (-1,1):
            for h in (-1,1):
                s.rod('Rack tie',(-40+143*f,-18+138*h,160),2,40,'steel')
                s.collider((-40+143*f,-18+138*h,160),(4,4,40))

def door(s):
    s.at(ORIGIN,'oven_door')
    b=s.box
    s.part(14,'door')
    r=28 if s.i==1 else 12
    s.bezel('Door surround',(-40,-183,160.5),348,247,22,r,31,'case',1.6)
    s.bezel('Perimeter spline',(-40,-194.6,160.5),338,237,1.2,r-4,1.8,'trim',.24)
    s.bezel('Sightline',(-40,-195,160.5),298,195,2,12,5,'trim',.45)
    for f in (-1,1):
        s.collider((-40+158.5*f,-183,160.5),(31,22,247))
        s.collider((-40,-183,160.5+108*f),(286,22,31))
    for j,y in enumerate((-176,-191)):
        s.part(15,'glass_in' if not j else 'glass_out')
        s.bezel('Tempered pane',(-40,y,160.5),288,185,4,1,0,'lens',.32)
        s.collider((-40,y,160.5),(288,4,185))
    if s.i==1:
        s.part(14,'door')
        for h in (-1,1):
            s.bezel('Split port',(-40+h*71.8,-195,160.5),143.6,185,3,19,5,'case',.7)
        s.collider((-40,-195,160.5),(10,3,185))
    s.part(17,'hinge')
    for f in (-1,1):
        x=-40+f*163
        b('Link arm',(x,-197,57),(10,6,36),'satin',1.5)
        s.rod('Axle',(x,-183,40),5,14,'trim','X',.8)
        s.rod('Hinge pin',(x,-201,50),3,2,'trim','Y',.3)
        s.at(ORIGIN)
        b('Hinge clevis',(x,-170,34),(12,2,12),'steel',.45)
        s.at(ORIGIN,'oven_door')
    s.part(16)
    if s.i==1:
        s.pipe('Bowed tube',arc_path([(x,y,267) for x,y in
            [(-171,-194),(-171,-224),(91,-224),(91,-194)]],28),7.4,'trim',36)
        width=268
    else:
        for f in (-1,1):
            b('Insulator',(-40+129*f,-205,267),(16,22,15),'ink',2.5)
        width=294
        if s.i==2:
            s.rod('Grip shaft',(-40,-225,267),9,width,'steel','X',1.3)
            for j in range(-12,13):
                s.rod('Grip band',(-40+9*j,-225,267),9.75,3,'satin','X',.5)
        else:
            b('Champagne bar',(-40,-223,267),(width,14,17),'trim',3)
            b('Grip reveal',(-40,-230.5,267),(width-12,1,1.8),'satin',.28)
    s.collider((-40,-224,267),(width,16,17))
    for f in (-1,1):
        s.collider((-40+129*f,-205,267),(15,22,15))

def console(s):
    s.at(ORIGIN)
    s.part(20)
    s.bezel('Instrument stack',(175,-181,160.5),80,247,24,11,0,'case',2)
    s.collider((175,-181,160.5),(80,24,247))
    s.bezel('Ceramic control strip',(175,-194,160.5),75,239,2,9,0,'panel',.8)
    s.bezel('Dial piping',(175,-195.5,160.5),73,237,1,8,1,'trim',.2)
    s.part(24)
    for chars,z in [('180*C',265),('15:00',244)]:
        for j,char in enumerate(chars):
            x=175+(j-2)*11.2
            if char==':':
                for d in (-3,3):
                    s.rod('Colon',(x,-195.5,z+d),.8,1,'led','Y')
                continue
            segments={'1':'bc','8':'abcdefg','0':'abcdef','5':'afgcd',
                      '*':'afbg','C':'afed'}[char]
            for key,dx,dz in zip('abcdefg',[0,4,4,0,-4,-4,0],[8,4,-4,-8,-4,4,0]):
                if key in segments:
                    s.box('Segment',(x+dx,-195.45,z+dz),
                          (1.1,.9,6.8) if dx else (6.8,.9,1.1),'led',.28)
    for j,(name,z) in enumerate(zip(DIALS,(196,131,66))):
        s.at(ORIGIN)
        s.part(20)
        for k in range(23):
            a=pi*(-.78+1.56*k/22)
            tick=s.box('Division',(175+28*sin(a),-195.4,z+28*cos(a)),
                       (.85,.8,3.6 if k%5==0 else 1.7),'trim',.16)
            tick.rotation_euler.y=a
        s.rod('Switch boss',(175,-197,z),22,4,'satin','Y',.8,60)
        s.at(ORIGIN,'knob_'+name)
        s.part(21+j,'dial_'+name)
        r=22 if s.i==2 else 19
        s.turn('Diamond grip',(175,-199,z),[(r-1,0),(r,1),(r,16),(r-1,17)],
               'trim',168 if s.i!=2 else 108,'Y',1.4 if s.i==2 else .73)
        s.rod('Dial face',(175,-217,z),r-2,2,'steel' if s.i else 'black','Y',.85,64)
        s.box('Indicator',(175,-218.5,z+11),(1.55,1,8),'led',.35)
        s.collider((175,-209,z),(r*2,r*2,19),'dial')
