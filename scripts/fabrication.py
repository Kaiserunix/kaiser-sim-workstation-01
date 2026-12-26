"""Millimetre drafting tools. Meshes stay local to a named SI link."""
from math import pi,cos,sin,radians,tau
import bpy
from mathutils import Vector
from spec import BASE,ORIGINS,JOINTS,CLASSES,VARIANTS,linear,si,pose
from finishes import palette

def clean():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    bpy.data.orphans_purge(do_recursive=True)
    s=bpy.context.scene
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1
    s.render.filepath='//renders/'
    bpy.context.preferences.filepaths.save_version=0
    return s

def actuate(state):
    q=pose(state) if isinstance(state,str) else state
    for k,v in q.items():
        o=bpy.data.objects[k]
        if linear(k):
            o.location.y=ORIGINS[k][1]/1000-v
        elif k=='oven_door':
            o.rotation_euler.x=v
        else:
            o.rotation_euler.y=-v
    bpy.context.view_layer.update()
    return q

def loft(rings,loop=False):
    n=len(rings[0])
    f=[]
    for j in range(len(rings) if loop else len(rings)-1):
        a=j*n
        b=(j+1)%len(rings)*n
        for i in range(n):
            t=(i+1)%n
            f.append((a+i,a+t,b+t,b+i))
    if not loop:
        f.extend([tuple(reversed(range(n))),tuple(range(len(rings)*n-n,len(rings)*n))])
    return [v for r in rings for v in r],f

def rounded(w,h,r):
    return [(cx+r*cos(a),cy+r*sin(a)) for j,(cx,cy) in enumerate(
        ((w/2-r,h/2-r),(-w/2+r,h/2-r),(-w/2+r,-h/2+r),(w/2-r,-h/2+r)))
        for a in (j*pi/2+k*pi/16 for k in range(9))]

class Shop:
    def __init__(self,variant):
        self.scene=clean()
        self.scene['variant']=variant
        self.i=VARIANTS.index(variant)
        self.mat=palette(self.i)
        self.links={}
        self.cols={}
        self.collisions={k:[] for k in ORIGINS}
        for k,p in ORIGINS.items():
            o=bpy.data.objects.new(k,None)
            self.scene.collection.objects.link(o)
            o.location=si(p)
            o.empty_display_size=.025
            o.empty_display_type='PLAIN_AXES'
            self.links[k]=o
            if k not in JOINTS:
                continue
            _,axis,lim,*_=JOINTS[k]
            o['axis']=axis
            o['travel']=lim
            c=o.constraints.new('LIMIT_LOCATION' if linear(k) else 'LIMIT_ROTATION')
            c.name=k+'_joint'
            c.owner_space='LOCAL'
            c.use_transform_limit=True
            for a,x,d in zip('xyz',o.location,axis):
                if linear(k):
                    setattr(c,'use_min_'+a,True)
                    setattr(c,'use_max_'+a,True)
                    setattr(c,'min_'+a,x+min(0,d*lim))
                    setattr(c,'max_'+a,x+max(0,d*lim))
                else:
                    setattr(c,'use_limit_'+a,True)
                    setattr(c,'min_'+a,min(0,d*lim))
                    setattr(c,'max_'+a,max(0,d*lim))
            if linear(k):
                o.lock_rotation=(True,)*3
                o.lock_location=(True,False,True)
            else:
                o.lock_location=(True,)*3
                o.lock_rotation=tuple(d==0 for d in axis)
            o.lock_scale=(True,)*3
        self.at()

    def at(self,offset=(0,0,0),link=BASE):
        self.off=Vector(offset)-Vector(ORIGINS[link])
        self.link=link

    def part(self,index,group=''):
        self.index=index
        self.group=group or CLASSES[index]
        if index not in self.cols:
            c=bpy.data.collections.new('%02d | %s'%(index,CLASSES[index]))
            self.scene.collection.children.link(c)
            self.cols[index]=c

    def collider(self,p,size,kind='box'):
        self.collisions[self.link].append((kind,si(self.off+Vector(p)),si(size)))

    def mesh(self,name,p,v,f,mat,edge=0,smooth=False):
        data=bpy.data.meshes.new(name)
        data.from_pydata([si(x) for x in v],[],f)
        data.update()
        data.materials.append(self.mat[mat])
        o=bpy.data.objects.new(name,data)
        self.cols[self.index].objects.link(o)
        o.parent=self.links[self.link]
        o.location=si(self.off+Vector(p))
        o.pass_index=self.index
        o['assembly']=self.group
        o['semantic_id']=self.index
        if smooth:
            for poly in data.polygons:
                poly.use_smooth=len(poly.vertices)==4
        if edge:
            b=o.modifiers.new('Milled radius','BEVEL')
            b.width=edge*.001
            b.segments=4 if edge>1 else 2
            b.limit_method='ANGLE'
            b.harden_normals=True
            o.modifiers.new('Planar highlights','WEIGHTED_NORMAL')
        return o

    def box(self,name,p,d,mat,e=0,col=False):
        w,h,t=(x/2 for x in d)
        v,f=loft([[(x,y,z) for x,y in [(-w,-h),(w,-h),(w,h),(-w,h)]] for z in (-t,t)])
        if col:
            self.collider(p,d)
        return self.mesh(name,p,v,f,mat,e)

    def bezel(self,name,p,w,h,d,r,t,mat,e=.35):
        # Sections wind around -Y. Width t=0 gives a solid rounded rectangle.
        a=rounded(w,h,r)
        rings=[[(x,y,z) for x,z in a] for y in (d/2,-d/2)]
        if t:
            b=rounded(w-2*t,h-2*t,max(.6,r-t))
            rings.extend([[(x,y,z) for x,z in b] for y in (-d/2,d/2)])
        return self.mesh(name,p,*loft(rings,bool(t)),mat,e)

    def turn(self,name,p,profile,mat,n=80,axis='Z',flute=0,loop=False):
        rings=[]
        for r,z in profile:
            ring=[]
            for i in range(n):
                a=i*tau/n
                radius=r+flute*(i%2)
                x,y=radius*cos(a),radius*sin(a)
                ring.append({'Z':(x,y,z),'Y':(x,-z,y),'X':(z,x,y)}[axis])
            rings.append(ring)
        return self.mesh(name,p,*loft(rings,loop),mat,0,not flute)

    def rod(self,name,p,r,l,mat,axis='Z',e=.2,n=32):
        a=l/2
        e=min(e,r*.45,a*.65)
        return self.turn(name,p,[(r-e,-a),(r,-a+e),(r,a-e),(r-e,a)],mat,n,axis)

    def pipe(self,name,path,r,mat,n=16,bore=0):
        points=list(map(Vector,path))
        rings=[]
        u=None
        for i,pt in enumerate(points):
            tangent=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
            if u is None:
                u=tangent.orthogonal().normalized()
            v=tangent.cross(u).normalized()
            u=v.cross(tangent).normalized()
            rings.append([u*cos(tau*j/n)+v*sin(tau*j/n) for j in range(n)])
        sections=[[p+q*r for q in ring] for p,ring in zip(points,rings)]
        if bore:
            sections.extend(reversed([[p+q*bore for q in ring] for p,ring in zip(points,rings)]))
        return self.mesh(name,(0,0,0),*loft(sections,bool(bore)),mat,0,True)

def arc_path(points,r,steps=8):
    """Round internal corners of a polyline with tangent quadratic spans."""
    pts=list(map(Vector,points))
    result=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        d=min(r,(a-b).length*.49,(c-b).length*.49)
        p=b+(a-b).normalized()*d
        q=b+(c-b).normalized()*d
        result.extend(p*(1-s)**2+2*b*s*(1-s)+q*s*s for s in (j/steps for j in range(steps+1)))
    return result+[pts[-1]]
