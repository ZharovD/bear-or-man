r"""Original woodland mushroom cluster props for Unreal HISM foliage.

Blender background, no external assets:
    blender -b --python Build_Woodland_Mushrooms.py
Optional after --: --out <output-folder>
All dimensions are meters (FBX converts to UE centimeters). Ground clusters
originate at soil Z=0, stems penetrate 2-3 mm. Wood shelf has mounting plane
X=0 and projects in local +X; do not scatter it as a ground cluster.
Output is separate source candidates only, no game asset changes.
"""
import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
import bpy
from mathutils import Vector

TAU=math.tau
PI=math.pi
VERSION="RAVENWOOD_WOODLAND_FUNGI_V1"
PALETTES={
    # RGB source is artist-selected sRGB; Blender material values are linear.
    "M_Mushroom_BoleteCap": ((128,88,52),.85),
    "M_Mushroom_BoletePore": ((169,151,108),.91),
    "M_Mushroom_BoleteStem": ((171,153,119),.91),
    "M_Mushroom_HoneyCap": ((151,112,64),.85),
    "M_Mushroom_HoneyGills": ((180,158,121),.91),
    "M_Mushroom_HoneyStem": ((167,144,104),.91),
    "M_Mushroom_FunnelCap": ((161,115,56),.88),
    "M_Mushroom_FunnelGills": ((180,141,82),.92),
    "M_Mushroom_FunnelStem": ((173,139,84),.92),
    "M_Mushroom_BracketCap": ((133,113,88),.88),
    "M_Mushroom_BracketRim": ((188,169,137),.91),
    "M_Mushroom_BracketPore": ((181,170,145),.92),
}

def require(ok,msg):
    if not ok: raise RuntimeError("RAVENWOOD_MUSHROOM_CHECK "+str(msg))
def clamp(x,a=0.0,b=1.0): return max(a,min(b,x))
def mix(a,b,t): return a+(b-a)*t
def srgb_linear(i):
    x=i/255.0
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def gray(v,warm=0.0):
    return (clamp(v*(1+warm)),clamp(v),clamp(v*(1-warm*.5)),1.0)

def args():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"Candidate")
    return ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])

def make_materials():
    mats={}
    for name,(srgb,rough) in PALETTES.items():
        rgba=tuple(srgb_linear(i) for i in srgb)+(1.0,)
        m=bpy.data.materials.new(name)
        m.diffuse_color=rgba
        m.use_nodes=True
        nd=m.node_tree.nodes
        links=m.node_tree.links
        p=nd.get("Principled BSDF")
        p.inputs["Base Color"].default_value=rgba
        p.inputs["Roughness"].default_value=rough
        if p.inputs.get("Specular IOR Level"):
            p.inputs["Specular IOR Level"].default_value=.24
        c=nd.new("ShaderNodeVertexColor");c.layer_name="RavenwoodTint"
        c.label="Baked natural pigment modulation"
        c.location=(-520,120)
        blend=nd.new("ShaderNodeMixRGB")
        blend.blend_type="MULTIPLY";blend.inputs[0].default_value=1
        blend.inputs[1].default_value=rgba;blend.location=(-270,120)
        links.new(c.outputs["Color"],blend.inputs[2])
        links.new(blend.outputs["Color"],p.inputs["Base Color"])
        mats[name]=m
    return mats

class Mesh:
    def __init__(self,name,rng):
        self.name=name
        self.rng=rng
        self.verts=[];self.uvs=[];self.tint=[]
        self.faces=[];self.face_mat=[]
    def vert(self,p,uv,color):
        idx=len(self.verts)
        self.verts.append(tuple(p));self.uvs.append(tuple(uv));self.tint.append(tuple(color))
        return idx
    def face(self,ids,mat):
        require(len(set(ids))==len(ids),(self.name,"degenerate polygon",ids))
        self.faces.append(tuple(ids));self.face_mat.append(mat)
    def ring(self,n,make):
        return [self.vert(*make(j,TAU*j/n)) for j in range(n)]
    def connect(self,inner,outer,mat,flip=False):
        require(len(inner)==len(outer) and len(inner)>2,self.name)
        for j in range(len(inner)):
            k=(j+1)%len(inner)
            face=(inner[j],outer[j],outer[k],inner[k])
            self.face(face[::-1] if flip else face,mat)
    def fan(self,center,ring,mat,flip=False):
        for j in range(len(ring)):
            k=(j+1)%len(ring)
            f=(center,ring[j],ring[k])
            self.face(f[::-1] if flip else f,mat)
    def finish(self,mats):
        # Every closed shell edge must have precisely two opposite uses.
        edge_uses={}
        for face in self.faces:
            for i,a in enumerate(face):
                b=face[(i+1)%len(face)]
                key=(min(a,b),max(a,b))
                edge_uses.setdefault(key,[]).append(a<b)
        bad=[edge for edge,uses in edge_uses.items() if len(uses)!=2 or uses[0]==uses[1]]
        require(not bad,(self.name,"nonmanifold or reversed edge",len(bad),bad[:8]))
        data=bpy.data.meshes.new(self.name+"_Geometry")
        data.from_pydata(self.verts,[],self.faces);data.update()
        require(not data.validate(verbose=False),("mesh validation unexpectedly corrected data",self.name))
        names=list(dict.fromkeys(self.face_mat))
        for name in names: data.materials.append(mats[name])
        indices={name:i for i,name in enumerate(names)}
        uv=data.uv_layers.new(name="UVMap")
        for p in data.polygons:
            p.material_index=indices[self.face_mat[p.index]]
            # Cap/tube rings have smooth normals. Gills retained as separate
            # folded geometry; smooth shading still reads their ridges.
            p.use_smooth=True
            for li in p.loop_indices:
                uv.data[li].uv=self.uvs[data.loops[li].vertex_index]
        tint=data.color_attributes.new(name="RavenwoodTint",type="FLOAT_COLOR",domain="POINT")
        for i,col in enumerate(self.tint): tint.data[i].color=col
        require(len(data.color_attributes)==1,("unexpected extra color layers",self.name))
        obj=bpy.data.objects.new(self.name,data)
        bpy.context.scene.collection.objects.link(obj)
        data.calc_loop_triangles()
        require(50<len(data.loop_triangles)<5500,("unexpected triangle count",self.name,len(data.loop_triangles)))
        bounds=[[min(v[i] for v in self.verts) for i in range(3)],
                [max(v[i] for v in self.verts) for i in range(3)]]
        return obj,{"name":self.name,"vertices":len(data.vertices),"triangles":len(data.loop_triangles),
                    "bounds_m":bounds,"materials":names,"vertex_color":"RavenwoodTint / monochrome modulation + warm grain",
                    "uv":"UVMap; cap radial, stem longitudinal",
                    "collision":False}

# Profiles are cap-radius-relative Z; each pair is (radius fraction,height).
PROFILES={
    "Bolete":{
        "top":((.16,.48),(.33,.45),(.54,.36),(.75,.25),(.91,.12),(1,.020)),
        "center":.49,"under":((.16,-.015),(.36,-.045),(.61,-.055),(.83,-.036),(1,-.015)),
        "segments":20,"wave":.025,"gills":0,"stem_taper":.73
    },
    "Honey":{
        "top":((.16,.32),(.34,.30),(.55,.23),(.75,.16),(.92,.075),(1,.025)),
        "center":.34,"under":((.18,.035),(.39,.025),(.63,.010),(.83,-.003),(1,-.012)),
        "segments":16,"wave":.035,"gills":18,"stem_taper":.74
    },
    "Funnel":{
        "top":((.16,.025),(.34,.055),(.55,.125),(.75,.215),(.91,.26),(1,.22)),
        "center":.025,"under":((.20,-.12),(.39,-.07),(.61,.025),(.82,.105),(1,.165)),
        "segments":18,"wave":.10,"gills":20,"stem_taper":1.20
    },
}
STEM_PREFIX={k:"M_Mushroom_"+k+"Stem" for k in PROFILES}
CAP_PREFIX={k:"M_Mushroom_"+k+"Cap" for k in PROFILES}
UNDER_PREFIX={"Bolete":"M_Mushroom_BoletePore","Honey":"M_Mushroom_HoneyGills","Funnel":"M_Mushroom_FunnelGills"}

def profile_at(rows,r):
    if r<=rows[0][0]:return rows[0][1]
    if r>=rows[-1][0]:return rows[-1][1]
    for (a,za),(b,zb) in zip(rows,rows[1:]):
        if a<=r<=b:return mix(za,zb,(r-a)/(b-a))
    raise AssertionError(r)

def add_mushroom(mesh,kind,x,y,radius,height,stem_r,lean):
    rng=mesh.rng;profile=PROFILES[kind]
    phase=rng.uniform(0,TAU);phase2=rng.uniform(0,TAU);phase3=rng.uniform(0,TAU)
    dx,dy=lean
    cap_x,cap_y=x+dx,y+dy
    cap_z=height
    tilt_x=rng.uniform(-.13,.13);tilt_y=rng.uniform(-.13,.13)
    # Curved stem center and tapered profile. Base set just below ground.
    stemmat=STEM_PREFIX[kind];capmat=CAP_PREFIX[kind];undermat=UNDER_PREFIX[kind]
    sides=10 if kind=="Bolete" else 8
    rings=[]
    # Bolete base bulb, slender honey stem, descending funnel ridges.
    for ri,t in enumerate((0,.19,.40,.65,.84,1)):
        z=mix(-.003,cap_z+.005*radius,t)
        cx=x+dx*t*t;cy=y+dy*t*t
        if kind=="Bolete":
            taper=mix(1.11,profile["stem_taper"],t)+.19*math.sin(PI*t)
        elif kind=="Honey":
            taper=mix(1.10,profile["stem_taper"],t)+.035*math.sin(PI*t)
        else:
            taper=mix(.82,profile["stem_taper"],t)+.06*math.sin(PI*t)
        def mk(j,a):
            irregular=1+.07*math.sin(3*a+phase)+.02*math.sin(5*a+phase2)
            rr=stem_r*taper*irregular
            tone=clamp(.78+.18*t+.06*math.sin(4*a+phase2)+rng.uniform(-.035,.035),.57,1)
            return ((cx+rr*math.cos(a),cy+rr*math.sin(a),z),(j/sides,t),gray(tone,.025))
        rings.append(mesh.ring(sides,mk))
    # For longitudinal cylindrical faces, lower->upper via ordering reverse of
    # radial cap normals (angular tangent cross vertical = outward).
    for lo,hi in zip(rings,rings[1:]):
        for j in range(sides):
            k=(j+1)%sides
            mesh.face((lo[j],lo[k],hi[k],hi[j]),stemmat)
    bot=mesh.vert((x,y,-.003),(.5,0),gray(.70))
    mesh.fan(bot,rings[0],stemmat,flip=True)
    top=mesh.vert((cap_x,cap_y,cap_z+.005*radius),(.5,1),gray(.96))
    mesh.fan(top,rings[-1],stemmat)

    # Same correlated contour for all cap rings: no random serrations at every
    # ring; edges are asymmetric, wavy, with slight lean. Tiny angular warp
    # avoids uniform manufactured circles while staying manifold.
    def radial(r,a,under=False):
        wav=profile["wave"]
        irregular=1+.045*math.sin(3*a+phase)+wav*math.sin(5*a+phase2)+.018*math.cos(7*a+phase3)
        return radius*r*irregular
    def pos(r,z_rel,a):
        rr=radial(r,a)
        px=rr*math.cos(a);py=rr*math.sin(a)
        edge_wave=profile["wave"]*.45*r*r*radius*math.sin(6*a+phase2)
        return (cap_x+px,cap_y+py,cap_z+radius*z_rel+edge_wave+tilt_x*px+tilt_y*py)
    def pigment(r,a,under=False):
        if under:
            # Fine pore/gill mottling; off-white surface catches torch, not
            # emissive. Warmer near center, clean dull edge.
            return gray(clamp(.84+.08*math.sin(5*a+phase)*r+rng.uniform(-.045,.045),.68,1),.01)
        grains=.05*math.sin(9*a+phase3)+.035*math.cos(13*a-phase2)
        # Browner center, lighter lip; mottling tracks rings but not rigid bands.
        if kind=="Honey": tone=.68+.23*r+grains+.05*math.sin(9*r+phase)
        elif kind=="Funnel": tone=.84+.08*r+grains+.035*math.cos(7*r+phase)
        else: tone=.78+.15*r+grains+.05*math.cos(5*r+phase)
        return gray(clamp(tone+rng.uniform(-.045,.045),.55,1),.045)
    n=profile["segments"]
    caprings=[]
    c=mesh.vert((cap_x,cap_y,cap_z+radius*profile["center"]),(.5,.5),pigment(0,0))
    for r,z_rel in profile["top"]:
        caprings.append(mesh.ring(n,lambda j,a,r=r,z_rel=z_rel:
            (pos(r,z_rel,a),(.5+.48*r*math.cos(a),.5+.48*r*math.sin(a)),pigment(r,a))))
    mesh.fan(c,caprings[0],capmat)
    for a,b in zip(caprings,caprings[1:]):mesh.connect(a,b,capmat)
    under=[]
    uc=mesh.vert((cap_x,cap_y,cap_z+radius*profile["under"][0][1]),(.5,.5),gray(.86))
    for r,z_rel in profile["under"]:
        under.append(mesh.ring(n,lambda j,a,r=r,z_rel=z_rel:
            (pos(r,z_rel,a),(.5+.48*r*math.cos(a),.5+.48*r*math.sin(a)),pigment(r,a,True))))
    mesh.fan(uc,under[0],undermat,flip=True)
    for a,b in zip(under,under[1:]):mesh.connect(a,b,undermat,flip=True)
    for j in range(n):
        k=(j+1)%n
        mesh.face((under[-1][j],under[-1][k],caprings[-1][k],caprings[-1][j]),capmat)

    # Thin triangular cross-section gills. Each ridge follows underside
    # curvature and descends slightly; avoids flat painted-only undersides.
    # Bolete intentionally has no gills (porous underside).
    for k in range(profile["gills"]):
        a=TAU*(k+rng.uniform(-.15,.15))/profile["gills"]+phase*.07
        start=.20 if kind=="Funnel" else .23
        end=rng.uniform(.85,.96)
        rs=(start,mix(start,end,.48),end)
        corners=[]
        for i,r in enumerate(rs):
            z_rel=profile_at(profile["under"],r)
            width=.020 if kind=="Funnel" else .013
            lip=(.066 if kind=="Funnel" else .047)*radius
            p1=pos(r,z_rel+.006,a-width);p2=pos(r,z_rel+.006,a+width)
            p3=list(pos(r,z_rel,a));p3[2]-=lip*(.55+.45*math.sin(PI*i/2))
            color=gray(clamp(.78+rng.uniform(-.045,.06),.67,.96))
            corners.append((mesh.vert(p1,(r,.25),gray(.91)),
                            mesh.vert(p2,(r,.75),gray(.91)),
                            mesh.vert(p3,(r,.50),color)))
        for j in range(2):
            A,B=corners[j],corners[j+1]
            mesh.face((A[0],B[0],B[2],A[2]),undermat)
            mesh.face((A[2],B[2],B[1],A[1]),undermat)
            mesh.face((A[1],B[1],B[0],A[0]),undermat)
        mesh.face(corners[0][::-1],undermat)
        mesh.face(corners[-1],undermat)

    if kind=="Honey":
        # Small irregular veil frill just below cap. Same material as stem.
        # Avoid a cartoon white skirt: on small props only a few mm protrude.
        z=height*.77;cx=x+dx*.77*.77;cy=y+dy*.77*.77
        it=[];ot=[];ib=[];ob=[]
        for j in range(10):
            a=TAU*j/10
            rr=stem_r*.86
            px,py=cx+rr*math.cos(a),cy+rr*math.sin(a)
            it.append(mesh.vert((px,py,z+.001),(.5,.2),gray(.92)))
            ib.append(mesh.vert((px,py,z+.0002),(.5,.2),gray(.85)))
            rr=stem_r*(1.55+.15*math.sin(4*a+phase))
            px,py=cx+rr*math.cos(a),cy+rr*math.sin(a)
            lip=z-.0025+.0015*math.sin(3*a+phase)
            ot.append(mesh.vert((px,py,lip),(.5,.7),gray(.83)))
            ob.append(mesh.vert((px,py,lip-.0008),(.5,.7),gray(.76)))
        mesh.connect(it,ot,stemmat)
        mesh.connect(ib,ob,stemmat,flip=True)
        for j in range(10):
            k=(j+1)%10
            mesh.face((ob[j],ob[k],ot[k],ot[j]),stemmat)
            mesh.face((it[j],it[k],ib[k],ib[j]),stemmat)

def cluster(name,kind,placements,seed,mats):
    m=Mesh(name,random.Random(seed))
    for x,y,r,h,stem,dx,dy in placements:
        add_mushroom(m,kind,x,y,r,h,stem,(dx,dy))
    obj,rec=m.finish(mats)
    rec.update({"placement_mode":"Ground","cluster_count":len(placements),
                "seed":seed,"local_origin":"Soil Z=0; base locally -0.003 m"})
    return obj,rec

def wood_shelf(mesh,y0,z0,radius,wide,phase):
    # Wall-mounted half-fan lies in XY, projects +X from wood plane. Slight
    # uneven curled lip; concentric brown/cream pigment zones.
    capmat="M_Mushroom_BracketCap";rimmat="M_Mushroom_BracketRim";poremat="M_Mushroom_BracketPore"
    n=16
    angles=[-PI/2+PI*j/n for j in range(n+1)]
    rvals=(.20,.40,.62,.80,.93,1.0)
    tops=[];bottoms=[]
    topc=mesh.vert((-.006,y0,z0+.010),(.0,.5),gray(.8))
    botc=mesh.vert((-.006,y0,z0-.010),(.0,.5),gray(.88))
    for i,r in enumerate(rvals):
        top=[];bot=[]
        for a in angles:
            wav=1+.045*math.sin(5*a+phase)+.025*math.cos(9*a-phase)
            px=radius*r*math.cos(a)*wav-.006
            py=radius*wide*r*math.sin(a)*wav+y0
            lift=radius*(.12*(1-r)+.035*math.sin(PI*r)+.035*r*r*math.sin(5*a+phase))
            thickness=radius*(.12-.065*r)
            band=clamp(.83+.10*math.sin(19*r+phase)+.05*math.cos(5*a+phase),.62,1)
            uv=(r*math.cos(a),.5+.5*r*math.sin(a))
            top.append(mesh.vert((px,py,z0+lift),uv,gray(band,.045)))
            bot.append(mesh.vert((px,py,z0+lift-thickness),uv,gray(.84+.06*math.sin(7*a+phase))))
        tops.append(top);bottoms.append(bot)
    for j in range(n):
        mesh.face((topc,tops[0][j],tops[0][j+1]),capmat)
        mesh.face((botc,bottoms[0][j+1],bottoms[0][j]),poremat)
    for i in range(len(rvals)-1):
        for j in range(n):
            mt=rimmat if i>=3 else capmat
            mesh.face((tops[i][j],tops[i+1][j],tops[i+1][j+1],tops[i][j+1]),mt)
            mesh.face((bottoms[i][j+1],bottoms[i+1][j+1],bottoms[i+1][j],bottoms[i][j]),poremat)
    for j in range(n):
        mesh.face((bottoms[-1][j],bottoms[-1][j+1],tops[-1][j+1],tops[-1][j]),rimmat)
    # Attachment sides close shell along rear mounting plane.
    for j in (0,n):
        mesh.face((botc,bottoms[0][j],tops[0][j],topc) if j==0 else
                  (topc,tops[0][j],bottoms[0][j],botc),capmat)
        for i in range(len(rvals)-1):
            f=(tops[i][j],tops[i+1][j],bottoms[i+1][j],bottoms[i][j])
            mesh.face(f[::-1] if j==0 else f,capmat)

def make_bracket(mats):
    m=Mesh("SM_Mushroom_BracketShelf",random.Random(27128))
    for y,z,r,w in ((-.017,.015,.11,1.21),(.015,.070,.075,1.30),(.063,-.020,.046,1.18)):
        wood_shelf(m,y,z,r,w,m.rng.uniform(0,TAU))
    obj,rec=m.finish(mats)
    rec.update({"placement_mode":"WoodShelf","cluster_count":3,"seed":27128,
                "local_origin":"mounting plane X=0; projects +X, no automatic ground placement"})
    return obj,rec

def export(obj,out):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    target=out/(obj.name+".fbx")
    require(not target.exists(),("refusing overwrite",target))
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,
         object_types={"MESH"},apply_unit_scale=True,apply_scale_options="FBX_SCALE_UNITS",
         axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",
         add_leaf_bones=False,use_triangles=True,bake_anim=False,path_mode="AUTO")
    require(target.is_file() and target.stat().st_size>5000,target)
    return {"fbx":target.name,"sha256":hashlib.sha256(target.read_bytes()).hexdigest(),"bytes":target.stat().st_size}

def main():
    out=args().out.resolve()
    require(not (out/"Ravenwood_Woodland_Mushrooms.blend").exists(),("refusing overwrite",out))
    out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.unit_settings.system="METRIC";sc.unit_settings.scale_length=1.0
    mats=make_materials()
    # Actual real-world small cluster sizes; no regular rows or exact copies.
    bolete=cluster("SM_Mushroom_BoleteCluster","Bolete",[
        (-.052,.008,.069,.112,.019,.012,.003),
        (.046,-.034,.047,.085,.012,-.009,.008),
        (.035,.072,.036,.061,.009,.006,-.007),
    ],81116,mats)
    honey=cluster("SM_Mushroom_HoneyCluster","Honey",[
        (-.046,-.022,.032,.087,.0065,.012,-.008),
        (.007,-.040,.041,.117,.0085,-.009,.006),
        (.050,.000,.023,.067,.0055,.009,.008),
        (-.020,.042,.043,.139,.0095,.009,-.010),
        (.031,.058,.032,.104,.0070,-.010,.005),
        (-.066,.046,.021,.057,.0049,-.006,.002),
    ],91875,mats)
    funnel=cluster("SM_Mushroom_FunnelCluster","Funnel",[
        (-.056,-.030,.051,.041,.013,.008,.006),
        (.048,-.019,.063,.050,.014,-.009,.004),
        (.016,.072,.047,.062,.010,.008,-.006),
        (-.073,.068,.035,.032,.009,.005,-.007),
    ],10881,mats)
    bracket=make_bracket(mats)
    results=[bolete,honey,funnel,bracket]
    records=[]
    for obj,rec in results:
        rec.update(export(obj,out))
        rec["recommended_habitats"]={
            "SM_Mushroom_BoleteCluster":["PineRidge","SpruceThicket"],
            "SM_Mushroom_HoneyCluster":["WetHollow","SpruceThicket","Deadfall vicinity"],
            "SM_Mushroom_FunnelCluster":["SpruceThicket","WetHollow edge"],
            "SM_Mushroom_BracketShelf":["Existing deadwood surface only"]}[obj.name]
        records.append(rec)
        print("RAVENWOOD_MUSHROOM_VARIANT",obj.name,"verts",rec["vertices"],"tris",rec["triangles"],
              "bounds",rec["bounds_m"],"slots",len(rec["materials"]),flush=True)
    # Lineup only after independent origin-zero FBX exports.
    for k,(obj,rec) in enumerate(results):
        obj.location.x=(k-1.5)*.49
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"Ravenwood_Woodland_Mushrooms.blend"))
    manifest={"version":VERSION,"geometry_units":"meters (FBX units converted by UE importer)",
              "asset_types":"Original hand-authored procedural shapes; generic in-game props, not mushroom identification",
              "material_palette":{name:{"sRGB":srgb,"linear_rgba":[*[srgb_linear(i) for i in srgb],1],
                                "roughness":rough,
                                "UE_recommendation":"Multiply constant linear palette by VertexColor.RGB, roughness scalar; preserve imported vertex colors, no collision"}
                                  for name,(srgb,rough) in PALETTES.items()},
              "variants":records}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("RAVENWOOD_MUSHROOM_MESHES_READY",len(records),out,flush=True)

if __name__=="__main__":
    main()
