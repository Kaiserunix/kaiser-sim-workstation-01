"""Local contact sheets and measured diagrams from the finished pixel files."""
import colorsys,json,sys
sys.dont_write_bytecode=True
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from spec import ROOT,EXP,REND,VARIANTS,STATES
WORK=ROOT/'work'/'studio'
INK='#202932'
PAPER='#f1f0ea'
TEAL='#7cdecc'
BLUE='#101b25'
SILVER='#b6c6d1'
def text(im,p,s,size,fill=INK,anchor='lt'):
    ImageDraw.Draw(im).text(p,s,font=ImageFont.load_default(size=size),fill=fill,anchor=anchor)

def raw(key):
    return Image.open(WORK/(key+'.png')).convert('RGBA')

def backdrop(size,hi,lo,center=(.5,.5)):
    w,h=size
    y,x=np.ogrid[:h,:w]
    t=np.clip(1-1.15*((x/w-center[0])**2+(y/h-center[1])**2),0,1)**2
    return Image.fromarray(np.uint8(np.array(lo)+(np.subtract(hi,lo))*t[:,:,None]))

def grounded(key,product,base,strength):
    """Soften the shadow independently, keeping the true object matte intact."""
    w,h=product.size
    alpha=np.asarray(raw(key+'_catcher').getchannel('A'),float)/255.
    y,x=np.ogrid[:h,:w]
    nx,ny=x/w,y/h
    if key=='white':
        falloff=np.clip(1-((nx-.5)/.45)**2-((ny-.77)/.18)**2,0,1)**1.6
    else:
        falloff=np.clip(1-((nx-.5)/.49)**2-((ny-.8)/.22)**2,0,1)**1.4
    soft=Image.fromarray(np.uint8(255*strength*falloff*alpha**2)).filter(ImageFilter.GaussianBlur(w*.005))
    if key=='white':
        arr=np.array(soft)
        fade=np.clip((h-1-y)/24.,0,1)
        arr=np.uint8(arr*fade)
        arr[0,:]=0; arr[-1,:]=0; arr[:,0]=0; arr[:,-1]=0
        soft=Image.fromarray(arr)
    base.paste((8,13,18),(0,0,w,h),soft)
    return base

def plate(key):
    product=raw(key)
    w,h=product.size
    if key=='hero':
        bg=Image.new('RGB',(w,h),(34,41,49))
        name='01_workstation_hero'
    elif key=='white':
        bg=Image.new('RGB',(w,h),'white')
        alpha=np.array(product.getchannel('A'))
        y,x=np.where(alpha>225)
        coverage=max(np.ptp(x)/w,np.ptp(y)/h)
        assert .82<coverage<.88,coverage
        bg=grounded(key,product,bg,.31)
        name='02_oven_commercial_whitebg'
    else:
        bg=backdrop((w,h),(62,72,85),(17,21,28),(.49,.44))
        name='03_oven_exploded_assembly'
        text(bg,(int(.052*w),int(.09*h)),'KAISER    /    01',round(w*.015),TEAL)
        text(bg,(int(.052*w),int(.139*h)),'Convection oven',round(w*.025),'white')
        text(bg,(int(.052*w),int(.204*h)),'Exploded assembly',round(w*.013),SILVER)
    bg.paste(product,mask=product.getchannel('A'))
    if key=='white':
        arr=np.asarray(bg)
        assert (arr[0]==255).all() and (arr[-1]==255).all() and (arr[:,0]==255).all() and (arr[:,-1]==255).all()
        print('Product coverage',coverage)
    bg.save(REND/(name+'.png'))

def triptych(kind):
    variants=kind=='variants'
    result=Image.new('RGB',(1920,1080),PAPER)
    draw=ImageDraw.Draw(result)
    text(result,(66,53),'KAISER    /    01',26,'#90613d')
    text(result,(351,43),'Structural & material variants' if variants else 'Range of motion',44)
    text(result,(1854,54),'DESIGN SERIES     /     03' if variants else 'KINEMATICS     /     03',24,INK,'rt')
    draw.line((66,120,1854,120),'#90969b',2)
    for j in range(3):
        key=('variant_' if variants else 'state_')+str(j)
        im=raw(key)
        surface=grounded(key,im,Image.new('RGB',im.size,PAPER),.55)
        surface.paste(im,mask=im.getchannel('A'))
        x=61+j*607
        result.paste(surface.resize((584,740),Image.Resampling.LANCZOS),(x,153))
        desc=[('Nordic slate','Terrazzo    /    Champagne alloy'),
              ('Warm walnut','Travertine    /    Satin nickel'),
              ('Brushed lab','Basalt    /    Copper fins')][j] if variants else [
              ('Closed','All seven joints at rest'),('Oven access','80 deg    /    Rack travel 150 mm'),
              ('Drawer access','Upper 160 mm    /    Lower 250 mm')][j]
        draw.line((x+5,916,x+572,916),'#b1b6b6',2)
        text(result,(x+7,944),'0'+str(j+1),28,'#90613d')
        text(result,(x+72,939),desc[0],36)
        text(result,(x+72,997),desc[1],24,'#52636e')
    result.save(REND/('05_variants_comparison.png' if variants else '04_articulation_states_triptych.png'))

def dataset():
    base=EXP/'dataset'
    d=base/VARIANTS[0]/STATES[1]/'cam_00'
    if not (d/'meta.json').exists():
        d=next(base.glob('*/*/*/meta.json')).parent
    meta=json.loads((d/'meta.json').read_text())
    rgb=Image.open(d/'rgb.png').convert('RGB')
    depth=np.array(Image.open(d/'depth_mm.png'))*.001
    seg=np.array(Image.open(d/'seg_mask.png'))
    valid=seg!=0
    normal=np.array(Image.open(d/'normal.png'))
    bg=(27,42,54)
    normal[~valid]=bg
    low,high=depth[valid].min(),depth[valid].max()
    palette=np.array([[255,222,128],[239,116,83],[151,69,130],[68,73,152],[37,166,184],[149,236,210]])
    def false_color(z):
        steps=np.linspace(low,high,len(palette))
        return np.uint8(np.stack([np.interp(z,steps,c) for c in palette.T],axis=-1))
    fc=false_color(depth)
    fc[~valid]=bg
    lut=np.uint8([[255*v for v in colorsys.hsv_to_rgb(i*.617%1,.49+.18*(i%2),.92)] for i in range(256)])
    lut[0]=bg
    labels=Image.fromarray(lut[seg])
    draw=ImageDraw.Draw(labels,'RGBA')
    for item in meta['instances']:
        if item['area']>35:
            draw.rectangle(item['bbox'],outline=(255,255,255,170),width=1)
    board=Image.new('RGB',(1920,1080),BLUE)
    text(board,(48,28),'KAISER     /     01',26,TEAL)
    text(board,(331,23),'Registered sensor passes',36,'white')
    text(board,(1870,28),meta['variant'].replace('_',' ').upper()+'    /    '+d.name.upper(),24,SILVER,'rt')
    for i,image in enumerate([rgb,Image.fromarray(fc),Image.fromarray(normal),labels]):
        x,y=48+i%2*929,91+i//2*487
        board.paste(image.resize((612,459),Image.Resampling.NEAREST if i==3 else Image.Resampling.LANCZOS),(x,y))
        x+=636
        text(board,(x,y+19),'0%d    /    '%(i+1)+['sRGB','METRES','WORLD XYZ','OBJECT ID'][i],19,TEAL)
        text(board,(x,y+64),['Beauty','Range','Normals','Parts'][i],35,'white')
        if i==0:
            for j,line in enumerate(['640 x 480 px','Cycles OptiX','%d samples'%meta['samples'],
                                     '','fx   %.1f px'%meta['K'][0][0],'fy   %.1f px'%meta['K'][1][1],
                                     'cx   320 px','cy   240 px']):
                text(board,(x,y+137+33*j),line,22,SILVER)
        elif i==1:
            bar=false_color(np.linspace(low,high,210)[:,None].repeat(18,1))
            board.paste(Image.fromarray(bar),(x,y+140))
            for j,v in enumerate(np.linspace(low,high,5)):
                text(board,(x+39,y+132+j*52),'%.3f m'%v,20,SILVER)
            text(board,(x,y+387),'Centre    %.3f m'%depth[240,320],20,'white')
        elif i==2:
            for j,(c,axis) in enumerate(zip(['#fd7778','#7ef1b8','#75a3ff'],'XYZ')):
                ImageDraw.Draw(board).rectangle((x,y+143+j*49,x+20,y+163+j*49),fill=c)
                text(board,(x+36,y+141+j*49),axis+'    /    '+'RGB'[j],23,SILVER)
            text(board,(x,y+333),'8 bit per channel',20,SILVER)
            text(board,(x,y+372),'Unit vectors',20,SILVER)
        else:
            for j,item in enumerate(sorted(meta['instances'],key=lambda v:-v['area'])[:7]):
                k=item['class_id']
                yy=y+134+37*j
                ImageDraw.Draw(board).rectangle((x,yy,x+18,yy+18),fill=tuple(lut[k]))
                text(board,(x+30,yy),'%02d    '%k+item['semantic'].replace('_',' ').replace('prop ',''),18,SILVER)
            text(board,(x,y+409),'%d visible IDs'%len(meta['instances']),20,'white')
    board.save(REND/'06_ground_truth_passes_sheet.png')

if __name__=='__main__':
    REND.mkdir(exist_ok=True)
    for key in sys.argv[1:] or ['hero','white','exploded','states','variants','dataset']:
        if key=='dataset':
            dataset()
        elif key in ('states','variants'):
            triptych(key)
        else:
            plate(key)
