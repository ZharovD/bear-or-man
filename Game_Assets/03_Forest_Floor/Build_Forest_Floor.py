import bpy, math, random, json, os, sys
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi,sqrt
ROOT=Path(r'G:\Bear_or_man_UE59\Game_Assets')
OUT=ROOT/'03_Forest_Floor'
SOURCE=ROOT/'01_Ravenwood_Trees'/'Ravenwood_Trees.blend'
OUT.mkdir(exist_ok=True)
EXP=OUT/'FBX';EXP.mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.name='Ravenwood | Forest Floor'
s.unit_settings.system='METRIC';s.unit_settings.scale_length=1
def collection(name,parent=s.collection):
    c=bpy.data.collections.new(name);parent.children.link(c);return c
LIB=collection('01 | Forest-floor assets')
STAGE=collection('02 | Preview only - not exported')
with bpy.data.libraries.load(str(SOURCE),link=False) as (src,dst):
    dst.materials=[x for x in src.materials if x in ('M_Bark_Pine','M_Bark_Spruce','M_Bark_Deadwood','M_Needles_Spruce')]
bark=bpy.data.materials['M_Bark_Spruce']
dead=bpy.data.materials['M_Bark_Deadwood']
pine=bpy.data.materials['M_Bark_Pine']
def mat(name, a,b, grain=12,rough=.85,bump=.017,detail=4,wood=False,sss=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*b,1)
    n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF')
    p.inputs['Roughness'].default_value=rough
    p.inputs['Subsurface Weight'].default_value=sss
    tex=n.new('ShaderNodeTexCoord');noise=n.new('ShaderNodeTexNoise')
    l.new(tex.outputs['Object'],noise.inputs['Vector']);noise.inputs['Scale'].default_value=grain;noise.inputs['Detail'].default_value=detail;noise.inputs['Roughness'].default_value=.73
    signal=noise.outputs['Fac']
    if wood:
        w=n.new('ShaderNodeTexWave');w.wave_type='RINGS';w.rings_direction='Z';w.inputs['Scale'].default_value=15
        w.inputs['Distortion'].default_value=7;w.inputs['Detail'].default_value=6
        l.new(tex.outputs['Object'],w.inputs['Vector'])
        q=n.new('ShaderNodeMixRGB');q.blend_type='MULTIPLY';q.inputs[0].default_value=.65;l.new(w.outputs['Color'],q.inputs[1]);l.new(signal,q.inputs[2]);signal=q.outputs[0]
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.15;ramp.color_ramp.elements[0].color=(*a,1);ramp.color_ramp.elements[1].position=.83;ramp.color_ramp.elements[1].color=(*b,1)
    l.new(signal,ramp.inputs[0]);l.new(ramp.outputs['Color'],p.inputs['Base Color'])
    fine=n.new('ShaderNodeTexNoise');fine.inputs['Scale'].default_value=grain*5;fine.inputs['Detail'].default_value=2;l.new(tex.outputs['Object'],fine.inputs['Vector'])
    bu=n.new('ShaderNodeBump');bu.inputs['Strength'].default_value=.34;bu.inputs['Distance'].default_value=bump;l.new(fine.outputs['Fac'],bu.inputs['Height']);l.new(bu.outputs['Normal'],p.inputs['Normal'])
    return m
wood=mat('M_Wood | Torn fibrous heartwood',(.065,.027,.013),(.40,.213,.077),16,.9,.025,wood=True)
moss=mat('M_Moss | Mixed emerald and olive',(.012,.024,.004),(.115,.161,.032),33,.94,.015)
earth=mat('M_Soil | Damp exposed loam',(.028,.017,.010),(.128,.073,.035),9,.93,.039)
clay=mat('M_Soil | Ochre roots and gravel',(.053,.028,.012),(.20,.113,.048),20,.9,.046)
humus=mat('M_Ground | Forest humus and moss',(.015,.020,.008),(.111,.103,.040),7.5,.96,.048)
litter=mat('M_Litter | Copper dead leaves',(.036,.012,.005),(.24,.102,.018),75,.89,.006)
stone=mat('M_Stone | Damp grey shale',(.035,.040,.032),(.156,.148,.113),20,.87,.024)
leafm=[mat('M_Leaf | '+name,a,b,85,.54,.002,sss=.055) for name,a,b in [
   ('Lime tips',(.022,.047,.005),(.124,.226,.041)),('Forest green',(.012,.038,.007),(.077,.151,.023)),
   ('Shade green',(.009,.025,.007),(.044,.094,.016)),('Autumn bronze',(.040,.019,.005),(.205,.102,.026))]]
vein=mat('M_Leaf | Soft veins',(.060,.081,.020),(.145,.147,.044),90,.68,.001)
class Geo:
    def __init__(self):self.v=[];self.f=[];self.mi=[];self.uv=[]
    def add(self,v):self.v.append(tuple(v));return len(self.v)-1
    def face(self,ids,m,uv=None):
        self.f.append(tuple(ids));self.mi.append(m);self.uv.append(uv)
    def tube(self,pts,rs,n,rng,mm,tip=None,root=None,rough=.09):
        rows=[]; pts=list(map(Vector,pts)); last=None
        seams=[rng.uniform(-1,1) for _ in range(n)]
        distances=[0]
        for j in range(1,len(pts)):distances.append(distances[-1]+(pts[j]-pts[j-1]).length)
        vv=rng.random()
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if last:
                a=(last-t*last.dot(t)).normalized()
            else:
                ref=Vector((0,0,1)) if abs(t.z)<.86 else Vector((1,0,0))
                a=t.cross(ref).normalized()
            b=t.cross(a);last=a
            row=[]
            for j in range(n):
                ph=j*2*pi/n
                rad=rs[i]*(1+rough*(seams[j]*.66+sin(7*ph+i*.41)*.44+rng.uniform(-.2,.2)))
                row.append(self.add(p+rad*(a*cos(ph)+b*sin(ph))))
            rows.append(row)
        for i in range(len(rows)-1):
            for j in range(n):
                k=(j+1)%n;u0=j/n;u1=(j+1)/n;z0=vv+distances[i]/1.8;z1=vv+distances[i+1]/1.8
                self.face([rows[i][j],rows[i][k],rows[i+1][k],rows[i+1][j]],mm,[(u0,z0),(u1,z0),(u1,z1),(u0,z1)])
        if root is not None:self.face(rows[0][::-1],root)
        if tip is not None:
            v=(pts[-1]-pts[-2]).normalized();c=self.add(pts[-1]-v*min(.16,rs[-1]*.6))
            for j in range(n):self.face([rows[-1][j],rows[-1][(j+1)%n],c],tip)
    def leaf(self,pt,di,width,leng,rng,mm,lobes=5,midrib=True):
        p=Vector(pt);d=Vector(di).normalized()
        a=d.cross(Vector((0,0,1))).normalized()
        if a.length<.05:a=Vector((0,1,0))
        n=a.cross(d).normalized()
        if n.z<0:n=-n
        a=(a*cos(.30)+n*sin(.30*rng.uniform(-1,1))).normalized()
        bend=rng.uniform(-.16,.22)
        pts=[self.add(p),self.add(p+d*leng+n*leng*bend)]
        rows=[];steps=2*lobes
        for i in range(1,steps):
            t=i/steps; factor=sin(pi*t)**.86*(1.08 if i%2 else .91)
            spine=p+d*(leng*t)+n*(leng*bend*t*t)
            rows.append([self.add(spine+a*width*factor-n*width*.24*factor),self.add(spine),self.add(spine-a*width*factor-n*width*.20*factor)])
        self.face([pts[0],rows[0][1],rows[0][0]],mm);self.face([pts[0],rows[0][2],rows[0][1]],mm)
        for a,b in zip(rows,rows[1:]):
            self.face([a[0],a[1],b[1],b[0]],mm);self.face([a[1],a[2],b[2],b[1]],mm)
        self.face([rows[-1][0],rows[-1][1],pts[1]],mm);self.face([rows[-1][1],rows[-1][2],pts[1]],mm)
        if midrib and leng>.10:
            x=self.add(p+n*.0008);y=self.add(p+d*leng+n*(leng*bend+.0008))
            z=self.add(p+d*(leng*.46)+n*(leng*bend*.46*.46+.001)+Vector((0,.0013,0)))
            self.face([x,y,z],vein)
    def pebble(self,p,r,sz,rng,mat):
        p=Vector(p); a=r*rng.uniform(.65,1.3);b=r*rng.uniform(.61,1.2)
        top=self.add(p+Vector((rng.uniform(-a*.2,a*.2),rng.uniform(-b*.2,b*.2),sz)))
        lo=self.add(p-Vector((0,0,sz*.55)))
        v=[self.add(p+Vector((a*cos(j*2*pi/7),b*sin(j*2*pi/7),rng.uniform(-.15,.22)*sz))) for j in range(7)]
        for j in range(7): self.face([v[j],v[(j+1)%7],top],mat);self.face([v[(j+1)%7],v[j],lo],mat)
    def object(self,n,c):
        assert self.f
        m=bpy.data.meshes.new(n);m.from_pydata(self.v,[],self.f);m.update()
        assert not m.validate(verbose=False),n
        order=list(dict.fromkeys(self.mi))
        for mat in order:m.materials.append(mat)
        uv=m.uv_layers.new(name='UVMap')
        for p,mat,coords in zip(m.polygons,self.mi,self.uv):
            p.material_index=order.index(mat);p.use_smooth=True
            if coords:
                for i,j in enumerate(p.loop_indices):uv.data[j].uv=coords[i]
            else:
                for j in p.loop_indices:
                    v=m.vertices[m.loops[j].vertex_index].co;uv.data[j].uv=(v.x*.46+v.z*.19,v.y*.46+v.z*.39)
        o=bpy.data.objects.new(n,m);c.objects.link(o);return o
objects=[]
def register(n,g,pos,tag):
    c=collection(tag+' | '+n,LIB)
    o=g.object(n,c);o.location=pos;o['asset_role']=tag;o['metres']=True
    objects.append(o);return o
def log(idx,L,R,pos,rootplate=False,small=False):
    rng=random.Random(384+idx*121);g=Geo()
    n=48 if not small else 28
    pts=[];rs=[]
    for i in range(16):
        t=i/15
        x=(t-.5)*L if i<15 else (t-.5)*L-.04
        pts.append(Vector((x,.16*sin(pi*t*1.6)+.08*sin(t*6),R*(.91-.33*t)+.06+.10*sin(pi*t)**2)))
        rs.append(R*(1-.59*t)*rng.uniform(.88,1.1))
    # Circumferential bark over a tapered, crooked trunk and fibrous shattered tip.
    g.tube(pts,rs,n,rng,dead if small else bark,wood,None,.19)
    for k in range(17 if not small else 13):
        t=rng.uniform(.12,.95);x=(t-.5)*L
        direction=rng.uniform(.22,2.95);sg=rng.choice([-1,1])
        rr=R*(1-.59*t)
        p=Vector((x,sg*rr*.48,.13+rr*.90))
        rise=rr*rng.uniform(1,2.4); span=rr*rng.uniform(1.0,4)
        q=p+Vector((span*.28,sg*span*.50,rise*.55))
        e=q+Vector((span*.48,sg*span*.44,rise*.45))
        sr=rr*rng.uniform(.11,.35)
        g.tube([p,q,e],[sr,sr*.65,sr*.19],rng.randint(9,14),rng,dead if small else bark,wood,None,.32)
        if rng.random()<.54:
            z=q+Vector((span*.28,-sg*span*.21,rise*.56))
            g.tube([q,q.lerp(z,.52),z],[sr*.53,sr*.30,sr*.07],8,rng,dead,wood,None,.28)
    for j in range(27 if idx!=1 else 46):
        t=rng.uniform(.30,.64) if idx==2 else rng.uniform(.72,1.0)
        x=(t-.5)*L;rr=R*(1-.59*t);p=Vector((x,rng.uniform(-rr*.75,rr*.75),.19+rr*1.32+rng.uniform(-.045,.04)))
        sr=rng.uniform(.013,.035)*(R/.27)
        if idx==2 and j<10:
            g.tube([p,p+Vector((.37,.02,.02)),p+Vector((rng.uniform(.45,.82),.02,.04))],[sr,sr*.67,.004],6,rng,wood,wood)
        else:g.pebble(p,rng.uniform(.03,.095),rng.uniform(.015,.049),rng,moss)
    for j in range(15):
        p=pts[-1]+Vector((-.20,rng.uniform(-rs[-1]*.80,rs[-1]*.8),rng.uniform(-.08,.12)));length=rng.uniform(.08,.47)
        q=p+Vector((length,.015,rng.uniform(-.03,.12)));rr=rng.uniform(.008,.04)
        g.tube([p,p.lerp(q,.55),q],[rr,rr*.71,.0016],6,rng,wood,wood)
    if rootplate:
        p=pts[0];g.pebble(p+Vector((-.08,0,R*.9)),R*1.48,R*1.38,rng,earth)
        for j in range(18):
            ang=j*2*pi/18+rng.uniform(-.14,.14);length=rng.uniform(.46,1.06)
            root=p+Vector((-.05,cos(ang)*R*.77,sin(ang)*R*.86+R*.55))
            end=root+Vector((-.30,cos(ang)*length,sin(ang)*length))
            end.z=max(end.z,.035)
            mid=root.lerp(end,.53)+Vector((-.10,.03,rng.uniform(.05,.24)))
            g.tube([root,mid,end],[rng.uniform(.07,.14),.053,.009],12,rng,dead,wood,None,.28)
            if j%2==0:
                e=end+Vector((-.22,.17,.08));g.tube([mid,end,e],[.032,.021,.005],8,rng,dead,wood)
    return register(('SM_Fallen_Spruce_Rootplate','SM_Fallen_Pine_Splintered','SM_Fallen_Deadwood_Forks')[idx],g,pos,'Burrow and deadfall')
def bush(idx, H, R, pos):
    rng=random.Random(2101+idx*991);g=Geo();n=(15,22,10)[idx]
    for j in range(n):
        angle=j*2*pi/n+rng.uniform(-.24,.24);d=Vector((cos(angle),sin(angle),0))
        p=Vector((rng.uniform(-.12,.12),rng.uniform(-.12,.12),.018))
        height=H*rng.uniform(.50,.99);lean=R*rng.uniform(.35,.91)
        path=[p,p+d*lean*.26+Vector((0,0,height*.35)),p+d*lean*.65+Vector((0,0,height*.69)),p+d*lean+Vector((0,0,height))]
        g.tube(path,[.021*H,.012*H,.007*H,.002*H],9,rng,pine,None,None,.19)
        for a in range(4 if idx!=1 else 5):
            t=.23+a*.142+rng.uniform(-.04,.04)
            seg=min(int(t*3),2);p1=path[seg].lerp(path[seg+1],t*3-seg)
            side=-1 if a%2 else 1;an=angle+side*rng.uniform(.52,1.83)
            spread=R*rng.uniform(.19,.57)*(1-.45*t)
            dx=Vector((cos(an),sin(an),rng.uniform(.27,.75))).normalized()
            p2=p1+dx*spread+Vector((0,0,rng.uniform(.015,.095)))
            g.tube([p1,p1.lerp(p2,.62),p2],[.0085*H,.005*H,.0018*H],7,rng,pine)
            c=6 if idx==1 else 5
            for b in range(c):
                y=b/max(1,c-1)
                lp=p1.lerp(p2,.2+y*.79)
                for k in (-1,1):
                    ar=an+k*rng.uniform(.56,1.44)
                    le=H*rng.uniform(.075,.142)*(1-.42*y)*(1.12 if idx==0 else .87 if idx==1 else 1.21)
                    wi=le*(.31 if idx==0 else .21 if idx==1 else .27)
                    sty=leafm[rng.choices(range(4),weights=(25,48,25,2+idx*3))[0]]
                    g.leaf(lp,(cos(ar),sin(ar),rng.uniform(-.32,.68)),wi,le,rng,sty,6 if idx==2 else 5)
    return register(('SM_Understory_Hazel','SM_Understory_Bramble','SM_Understory_Broadleaf')[idx],g,pos,'Understory')
def land(idx,pos,ditch=False):
    rng=random.Random(6300+idx*239)
    g=Geo()
    S=(6.6,6.6,8.2,8.2)[idx];Half=S*.5;N=93
    def evalz(x,y):
        edge=max(abs(x),abs(y))/Half
        e=max(0,min(1,(1-edge)*5)); e=e*e*(3-2*e)
        und=.090*sin(x*2.7+y*.8)+.047*cos(x*8.6-y*3.1)+.035*sin(x*13.8)*sin(y*11.7)
        if ditch:
            dy=x-(.68*sin(y*.81+idx)+.28*sin(y*1.42-.9*idx))
            w=.78+.24*sin(y*1.47+.4*idx)
            ry=abs(dy)/w
            h=-((1.05 if idx==2 else 1.31)*math.exp(-ry**2.75))+.21*math.exp(-((ry-1.42)/.43)**2)
            rho=ry
        else:
            rx=x/(1.38 if idx==0 else 1.61);ry=y/(1.80 if idx==0 else 1.20)
            t=math.atan2(ry,rx)
            rho=sqrt(rx*rx+ry*ry)/(1+.14*sin(t*3+idx)+.095*cos(t*5))
            h=-((1.15 if idx==0 else .86)*math.exp(-rho**3.45))+.17*math.exp(-((rho-1.19)/.33)**2)
        gfill=h+und*(.60 if h<-.35 else 1.00)
        return gfill*e,rho
    ar=[]
    for i in range(N):
        y=-Half+S*i/(N-1)
        ar.append([])
        for j in range(N):
            x=-Half+S*j/(N-1);z,rho=evalz(x,y)
            ar[-1].append(g.add((x,y,z)))
    for i in range(N-1):
        for j in range(N-1):
            x=-Half+S*(j+.5)/(N-1);y=-Half+S*(i+.5)/(N-1);z,rho=evalz(x,y)
            a=sin(x*4.2+y*2.8)*sin(y*6.4-x*1.8)*.16
            mm=clay if (.77<rho+a<1.07 and z<-.17) else earth if z<-.14 else moss if .92<rho+a<1.36 and cos(x*4.7+y*3.1)>.27 else humus
            g.face([ar[i][j],ar[i][j+1],ar[i+1][j+1],ar[i+1][j]],mm)
    for j in range(300):
        x=rng.uniform(-Half*.93,Half*.93);y=rng.uniform(-Half*.93,Half*.93);z,rho=evalz(x,y)
        p=Vector((x,y,z+.006));d=rng.uniform(0,2*pi)
        if rng.random()<.23:
            g.pebble(p,rng.uniform(.025,.105),rng.uniform(.015,.058),rng,stone if rng.random()<.67 else earth)
        elif z>-.5:
            le=rng.uniform(.07,.15)
            g.leaf(p,(cos(d),sin(d),.10),le*.27,le,rng,litter,3,False)
    for j in range(18):
        t=rng.uniform(-pi,pi); length=rng.uniform(.45,1.02)
        if ditch:
            y=rng.uniform(-Half*.82,Half*.82);sg=rng.choice([-1,1])
            x=.68*sin(y*.81+idx)+.28*sin(y*1.42-.9*idx)
            a=Vector((x+sg*1.25,y,0));b=Vector((x+sg*.40,y+.28*length,0))
        else:
            a=Vector((cos(t)*1.95,sin(t)*1.63,0));b=Vector((cos(t+.13)*(1.95-length),sin(t+.13)*(1.63-length),0))
        mid=a.lerp(b,.55)+Vector((.025,.045,0))
        for p in (a,mid,b):p.z=evalz(p.x,p.y)[0]+rng.uniform(.022,.055)
        g.tube([a,mid,b],[rng.uniform(.033,.073),.033,.009],9,rng,dead,wood,None,.22)
    n=('SM_Terrain_Pit_RootHollow','SM_Terrain_Pit_SlumpedBank','SM_Terrain_Ditch_Washout','SM_Terrain_Ditch_ErodedCurve')[idx]
    o=register(n,g,pos,'Terrain sample')
    o['tile_width_m']=S;o['terrain_note']='Edge is level. This is a sculpt sample, not a cut-out decal.'
    return o
log(0,6.7,.49,(-9,-7,.01),True)
log(1,5.9,.37,(-1,-7,.01))
log(2,5.1,.29,(7,-7,.01),False,True)
bush(0,1.34,.83,(-9,-3.85,.004))
bush(1,1.17,.92,(-1,-3.85,.004))
bush(2,1.55,1.02,(7,-3.85,.004))
for i,pos in enumerate(((-13,2,0),(-5,2,0),(3.3,2,0),(12.3,2,0))):land(i,pos,i>=2)
# Studio is kept separate. It does not go into the Blender or UE asset exports.
floor=mat('M_Stage | Neutral charcoal',(.017,.020,.023),(.028,.034,.039),2,.98,.01)
g=Geo()
# Show each recessed terrain tile over an unobtrusive gap, so its bowl is not occluded by a floor plane.
g.face([g.add((-48,-43,-1.47)),g.add((48,-43,-1.47)),g.add((48,43,-1.47)),g.add((-48,43,-1.47))],floor)
g.object('Preview floor - not an asset',STAGE)
g=Geo()
g.face([g.add((-17,-10,-.018)),g.add((17,-10,-.018)),g.add((17,-1.7,-.018)),g.add((-17,-1.7,-.018))],floor)
g.object('Preview prop plinth - not an asset',STAGE)
s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.51,.59,.65,1)
s.world.node_tree.nodes.get('Background').inputs[1].default_value=.30
def lgt(name,shape,point,power,color,size,at):
    d=bpy.data.lights.new(name,shape);o=bpy.data.objects.new(name,d);STAGE.objects.link(o);o.location=point;o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
    d.energy=power;d.color=color
    if shape=='AREA':d.size=size
    else:d.angle=size
lgt('Soft late-afternoon key','SUN',(-8,-15,18),2.15,(1,.89,.74),.16,(0,0,0))
lgt('North sky bounce','AREA',(2,1,14),4100,(.72,.83,1),20,(0,-1,0))
d=bpy.data.cameras.new('Forest Floor | overview');cam=bpy.data.objects.new(d.name,d);STAGE.objects.link(cam)
cam.location=(3,-32,23);cam.rotation_euler=(Vector((0,-1,0))-cam.location).to_track_quat('-Z','Y').to_euler();d.type='ORTHO';d.ortho_scale=35.0;s.camera=cam
for o in bpy.context.selected_objects:o.select_set(False)
report=[]
for o in objects:
    p=o.location.copy()
    o.location=(0,0,0);bpy.context.view_layer.update()
    o.select_set(True);bpy.context.view_layer.objects.active=o
    bpy.ops.export_scene.fbx(filepath=str(EXP/(o.name+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
    o.select_set(False);o.location=p
    o.data.calc_loop_triangles()
    report.append(dict(name=o.name,dimensions_m=[round(v,3) for v in o.dimensions],triangles=len(o.data.loop_triangles),asset_role=o['asset_role']))
bpy.context.view_layer.update()
for m in (bark,dead,pine):
    assert any(n.type=='TEX_IMAGE' and n.image for n in m.node_tree.nodes),m.name
bpy.ops.file.pack_all()
s.render.engine='CYCLES'
s.cycles.samples=24;s.cycles.use_denoising=True
s.cycles.max_bounces=5;s.cycles.diffuse_bounces=3;s.cycles.glossy_bounces=2
s.render.resolution_x=1700;s.render.resolution_y=1000;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.filepath='//Ravenwood_Forest_Floor_Preview.png'
s.render.threads_mode='FIXED';s.render.threads=4
s.view_settings.view_transform='AgX'
for sc in bpy.data.screens:
    for area in sc.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False;area.spaces.active.shading.color_type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Ravenwood_Forest_Floor.blend'),compress=True)
(OUT/'Asset_Manifest.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
(OUT/'README.txt').write_text('''Ravenwood: forest floor
10 separate meshes: 3 fallen trunks (root plate, splintered, forked deadwood), 3 shrubs, 2 pits, 2 ditches.
Open Ravenwood_Forest_Floor.blend. Collections separate per asset. Texture images are packed. 1 Blender unit = 1 metre.
FBX files are exported at local origin, only meshes, no cameras or lights. Bark has UVs. Materials authored procedurally in Blender do not transfer as full Unreal shaders via FBX; bake or recreate them in UE5. Ditch and pit meshes are terrain samples, not decals that cut an existing terrain. For actual holes, remove the underlying flat tile or generate a matching depression in the game terrain. Exported FBX do not define Unreal collision or LODs.
''',encoding='utf-8')
print('FLOOR_ASSETS_READY',len(objects),sum(a['triangles'] for a in report),flush=True)
if bpy.app.background and os.environ.get('FLOOR_RENDER')=='1':
    bpy.ops.render.render(write_still=True)

