from spec import BASE
from fabrication import arc_path

def cabinet(s):
    b=s.box
    s.at()
    s.part(1)
    b('Recessed plinth',(0,10,47),(986,514,86),'ink',5,True)
    for sign in (-1,1):
        for j in (-1,1):
            s.rod('Level pad',(sign*450,j*224,2),21,4,'ink')
            s.collider((sign*450,j*224,2),(40,40,4))
        b('Gable',(518*sign,14,439),(20,572,698),'body',2,True)
    b('Base deck',(0,14,100),(1016,572,20),'body',1.3,True)
    b('Back panel',(0,291,449),(1016,18,678),'body',1,True)
    b('Cross shelf',(0,5,439),(1016,554,16),'body',1,True)
    b('Shadow trim',(0,-273,439),(1014,2,15),'ink',.5)
    b('Recessed crown',(0,5,779),(1016,554,18),'body',1,True)
    s.part(2)
    b('Counter slab',(0,0,804),(1080,620,32),'stone',4,True)
    s.part(3)
    b('Splash guard',(0,297,950),(1080,26,260),'stone',3,True)
    b('Return channel',(0,283,831),(1074,2,20),'trim',.7)
    for j,k in enumerate(('upper_drawer','lower_drawer')):
        z=610-350*j
        s.at()
        s.part(4)
        for f in (-1,1):
            b('Fixed slide',(503*f,1,z-35),(10,526,46),'satin',1,True)
            for h in (-1,1):
                b('Track race',(495*f,1,z-35+h*20),(6,526,5),'steel',.65,True)
        s.at((0,0,0),k)
        for f in (-1,1):
            b('Runner',(491*f,-5,z-35),(12,526,31),'steel',.95,True)
            b('Black insert',(496*f,-5,z-35),(2.2,520,5),'ink',.4)
        s.part(5+j)
        b('Drawer floor',(0,-9,z-127),(970,532,16),'body',1,True)
        for f in (-1,1):
            b('Box side',(477*f,-9,z-5),(16,532,228),'body',2,True)
            b('Edge cap',(477*f,-9,z+110),(15,530,2),'steel',.6)
        for y in (-267,249):
            b('Box end',(0,y,z-5),(938,16,228),'body',1.6,True)
        b('Felt liner',(0,-9,z-118),(935,497,2),'ink',.8)
        depth=15 if s.i==1 else 23
        b('Drawer face',(0,-275-depth/2,z),(1048,depth,340),'front',3,True)
        if s.i==1:
            for a in range(-28,29):
                b('Fluted stave',(a*18,-294,z),(13,8,334),'front',2.6)
            s.collider((0,-294,z),(1020,8,334))
        if s.i==2:
            for h in (-1,1):
                b('Stiffener',(h*478,-300,z),(24,4,312),'satin',1,True)
                for u in (-1,1):
                    s.rod('Flush bolt',(478*h,-303,z+u*141),4,2,'steel','Y',.6,6)
            for n in range(8):
                b('Louver',(349+12*n,-299,z-105),(6,2,59),'satin',.8)
        s.part(7+j)
        if s.i==1:
            s.pipe('Arch pull',arc_path([(x,y,z+104) for x,y in
                [(-131,-298),(-131,-332),(131,-332),(131,-298)]],24),7,'trim',28)
        else:
            for h in (-1,1):
                b('Stand off',(h*147,-311,z+105),(18,26,15),'ink',2)
            b('Pull rail',(0,-330,z+105),(330,12,17),'trim',2.5)
            b('Pull inlay',(0,-336.5,z+105),(298,1,3),'satin',.35)
        s.collider((0,-331,z+105),(330 if s.i!=1 else 268,13,16))
        for f in (-1,1):
            s.collider((f*(131 if s.i==1 else 147),-311.25,z+105),(14,26.5,14))
