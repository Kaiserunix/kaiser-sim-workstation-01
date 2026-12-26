"""Local procedural finishes with a constant PBR fallback for interchange."""
import bpy

def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1,)

def finish(name, color, metal=0., rough=.36, pattern='', light=None, glass=0., density=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=rgb(color)
    m.metallic=metal
    m.roughness=rough
    m['rho']=density
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    def link(a,b):
        t.links.new(a,b)
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    for key,val in [('Base Color',rgb(color)),('Roughness',rough),('Metallic',metal),
                    ('Transmission Weight',glass),('IOR',1.47)]:
        p.inputs[key].default_value=val
    if light:
        p.inputs['Emission Color'].default_value=rgb(color)
        p.inputs['Emission Strength'].default_value=light
    if pattern:
        tex=node('TexCoord',-1100,0)
        vec=node('VectorMath',-900,0)
        vec.operation='MULTIPLY'
        scale,amplitude,shade={
            'steel':((21,21,1550),.000015,.77),
            'clay':((1700,)*3,.000065,.78),
            'walnut':((110,180,5),.00011,.31),
            'travertine':((18,85,320),.00015,.64),
            'basalt':((380,)*3,.00008,.53),
            'terrazzo':((112,)*3,.000045,.52),
        }[pattern]
        link(tex.outputs['Object'],vec.inputs[0])
        vec.inputs[1].default_value=scale
        n=node('TexNoise',-680,0)
        link(vec.outputs[0],n.inputs[0])
        n.inputs['Scale'].default_value=1
        n.inputs['Detail'].default_value=3
        n.inputs['Distortion'].default_value=.38 if pattern=='walnut' else .1
        ramp=node('ValToRGB',-400,60)
        r=ramp.color_ramp
        r.elements[0].position=.26
        r.elements[0].color=tuple(x*shade for x in rgb(color)[:3])+(1,)
        r.elements[1].position=.74
        r.elements[1].color=rgb(color)
        if pattern=='terrazzo':
            r.interpolation='CONSTANT'
            r.elements[0].color=rgb('777a7d')
            for a,c in [(.33,'be9d7f'),(.37,'b1aea4'),(.41,color),(.68,'f9f5f0'),(.735,'555358')]:
                r.elements.new(a).color=rgb(c)
        link(n.outputs[0],ramp.inputs[0])
        link(ramp.outputs[0],p.inputs['Base Color'])
        b=node('Bump',-230,-260)
        b.inputs['Strength'].default_value=.28
        b.inputs['Distance'].default_value=amplitude
        link(n.outputs[0],b.inputs['Height'])
        link(b.outputs[0],p.inputs['Normal'])
    return m

def palette(i):
    steel=finish('Satin nickel','c5c9cd',.91,.29,'steel',density=7900)
    ink=finish('Carbon elastomer','20232a',.06,.46,density=1070)
    brass=finish('Edge alloy',('dfbb86','d3d7d3','d58556')[i],.86,.25,'steel')
    return dict(steel=steel,ink=ink,trim=brass,
        case=finish('Shell',('20232a','f5e6cb','b8bec3')[i],(.48,.14,.84)[i],.27,'steel' if i==2 else ''),
        body=finish('Chassis',('353e48','58392c','9da5ac')[i],(.17,.06,.79)[i],.39,('','walnut','steel')[i]),
        front=finish('Apron',('39434d','ac7752','c2cbd0')[i],(.14,.04,.81)[i],.36,('','walnut','steel')[i]),
        stone=finish('Composite',('e3ded4','f0ddc1','53555b')[i],.04,.38,('terrazzo','travertine','basalt')[i]),
        black=finish('Vitreous enamel','151822',.28,.19),
        satin=finish('Flue steel','717982',.79,.39,'steel'),
        panel=finish('Panel lens','0c121b',.24,.16),
        lens=finish('Low iron glass','effafd',0,.045,glass=1,density=2490),
        heat=finish('Radiant element','ff6724',.48,.3,light=2.6),
        led=finish('Amber LED','ffbd70',light=3.8),
        lamp=finish('Quartz','ffdaa1',light=6),
        ceramic=finish('Stoneware',('cf6135','94ae93','2155c1')[i],0,.42,'clay',density=2260),
        glaze=finish('Ivory slip','fff2db',.0,.22,density=2260),
        wood=finish('Oiled walnut','b27349',.01,.34,'walnut',density=645),
        spice=finish('Smoked paprika','943a18',.0,.78,'clay',density=510),
        flake=finish('Seeds','ed9c44',0,.7,density=490))
