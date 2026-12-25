"""Ravenwood male NPC model refinement from the existing rigged Blender scene.

Run Blender background, no Unreal:
  blender -b --python Refine_Male_Geometry.py
Optional after --: --project <root> --out <new candidate dir>

Loads ORIGINAL tracked rigged blend without modifying it. Adds fitted clothing,
small curved folds/pocket flaps/knit ribs, using the same materials, UV0 and exact
original bones/weights; original vertices are not edited. Exports three
same-name skeletal FBXs (rig+geometry; no animation), plus editable candidate
blend and manifest. Does not replace existing tracked FBX or .blend files.
"""
import argparse
import ast
import hashlib
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

IDS=("CH_Tall_Ranger","CH_Broad_Craftsman","CH_Average_Traveler")
FBX_ROOT_NAMES=dict(zip(IDS,("Armature","Armature.001","Armature.002")))
PI=math.pi
TAU=math.tau

def require(ok,msg):
    if not ok:
        raise RuntimeError("RAVENWOOD_MALE_GEOMETRY_CHECK "+str(msg))

def project_from_here():
    for parent in Path(__file__).resolve().parents:
        if (parent/"Bear_or_man.uproject").is_file():
            return parent
    raise RuntimeError("Cannot locate Bear_or_man.uproject; use --project")

def arguments():
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project",type=Path,default=None)
    ap.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"GeometryV2")
    return ap.parse_args(args)

def lerp(a,b,t): return a+(b-a)*t

def clamp(x,a=0.0,b=1.0): return max(a,min(b,x))

def interp(rows,z):
    # rows: (z, center_x, center_y, radius_x, radius_y)
    if z<=rows[0][0]: return rows[0][1:]
    if z>=rows[-1][0]: return rows[-1][1:]
    for row_a,row_b in zip(rows,rows[1:]):
        if row_a[0]<=z<=row_b[0]:
            f=(z-row_a[0])/(row_b[0]-row_a[0])
            return tuple(lerp(a,b,f) for a,b in zip(row_a[1:],row_b[1:]))
    raise AssertionError(z)

def ellipse(rows,z,angle,offset=0):
    cx,cy,rx,ry=interp(rows,z)
    s,c=math.sin(angle),math.cos(angle)
    n=Vector((s/rx,-c/ry,0)).normalized()
    return Vector((cx+rx*s,cy-ry*c,z))+n*offset

def bone_state(arm):
    return {b.name:{"parent":b.parent.name if b.parent else None,
                    "deform":bool(b.use_deform),
                    "matrix":tuple(float(v) for row in b.matrix_local for v in row)}
            for b in arm.data.bones}

def shape_bounds(mesh):
    vs=[v.co for v in mesh.data.vertices]
    return [[min(p[i] for p in vs) for i in range(3)],
            [max(p[i] for p in vs) for i in range(3)]]

def weight_state(mesh):
    names={g.index:g.name for g in mesh.vertex_groups}
    return [dict((names[g.group],float(g.weight)) for g in v.groups if g.weight>1e-7)
            for v in mesh.data.vertices]

def select(*objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects: obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]

def extract_specs(file):
    root=ast.parse(file.read_text(encoding="utf-8"))
    assignments=[item for item in root.body if isinstance(item,ast.Assign)
                 and any(isinstance(t,ast.Name) and t.id=="specs" for t in item.targets)]
    require(len(assignments)==1, "Original spec table absent or changed")
    table=ast.literal_eval(assignments[0].value)
    spec={row[0]:row for row in table if row[0] in IDS}
    require(set(spec)==set(IDS),("Wrong source specs",spec.keys()))
    return spec

class Refiner:
    def __init__(self,spec):
        self.ident,self.H,self.chest,self.belly,self.hip,self.depth,self.leg,self.hw,self.kind,self.palette=spec
        self.base=self.H*self.leg
        self.top=self.H-.28
        self.zhead=self.H-.133
        self.arm=bpy.data.objects.get(self.ident+"_Rig")
        self.mesh=bpy.data.objects.get(self.ident)
        require(self.arm and self.arm.type=="ARMATURE" and self.mesh and self.mesh.type=="MESH",self.ident)
        require(self.mesh.parent==self.arm,("wrong mesh parent",self.ident))
        require(any(m.type=="ARMATURE" and m.object==self.arm for m in self.mesh.modifiers),("wrong armature modifier",self.ident))
        self.uv=self.mesh.data.uv_layers.active.name
        self.materials={m.name:m for m in self.mesh.data.materials}
        require(len(self.materials)==12, ("wrong material list",self.ident,sorted(self.materials)))
        self.parts=[]
        self.names=[]
        self.rest=bone_state(self.arm)
        self.old_positions=[v.co.copy() for v in self.mesh.data.vertices]
        self.old_weights=weight_state(self.mesh)
        self.old_count=len(self.old_positions)
        self.old_bounds=shape_bounds(self.mesh)
        self.mesh.data.calc_loop_triangles()
        self.old_tris=len(self.mesh.data.loop_triangles)
        # Exact original jacket loft. (Original_Build_Cast.py: Fitted jacket.)
        self.rows=[
            (self.base-.034,0,0,self.hip*.97,self.depth*.91),
            (self.base+.050,0,0,self.belly,self.depth),
            (self.top-.10,0,.006,self.chest,self.depth*.86),
            (self.top-.037,0,.012,self.chest*.92,self.depth*.80),
            (self.top+.011,0,.014,.104,.085),
        ]
    def material(self,key):
        name=self.ident+" "+key if key not in ("Boot leather","Boot sole","Old brass") else key
        require(name in self.materials,("material missing",name))
        return self.materials[name]
    def make(self,name,verts,faces,vertex_uv,key,binding="torso"):
        require(len(verts)==len(vertex_uv),name)
        data=bpy.data.meshes.new(name+"_Geometry")
        data.from_pydata(verts,[],faces)
        data.update()
        # Explicit UV0 for new shell geometry, with repeatable fabric direction.
        uv=data.uv_layers.new(name=self.uv)
        for poly in data.polygons:
            poly.use_smooth=True
            for loop_index in poly.loop_indices:
                uv.data[loop_index].uv=vertex_uv[data.loops[loop_index].vertex_index]
        obj=bpy.data.objects.new(self.ident+"_"+name,data)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent=self.arm
        obj.matrix_parent_inverse=self.mesh.matrix_parent_inverse.copy()
        obj.matrix_basis=self.mesh.matrix_basis.copy()
        obj.data.materials.append(self.material(key))
        if binding=="head":
            g=obj.vertex_groups.new(name="Head")
            g.add(list(range(len(verts))),1.0,"REPLACE")
        else:
            require(binding=="torso",binding)
            pelvis=obj.vertex_groups.new(name="Pelvis")
            spine=obj.vertex_groups.new(name="Spine")
            # Identical weighting rule to Build_Rigged_Enemies.join_rig for
            # torso attachments; matching weights on overlapped cloth prevent
            # visible floating or detachment during bend/locomotion.
            cut=self.base+.07
            for i,v in enumerate(verts):
                w=clamp((v.z-cut+.11)/.22)
                if w>1e-6: spine.add([i],w,"REPLACE")
                if 1-w>1e-6: pelvis.add([i],1-w,"REPLACE")
        self.parts.append(obj)
        self.names.append(name)
        return obj
    def shell(self,name,rows,z0,z1,a0,a1,key,offset=.006,fold=.0,
              bulge=.0,flare=.0,nz=8,na=8,binding="torso",thickness=.004):
        """Curved double-sided panel; all faces have geometric thickness.
        a0/a1 are front-centered angle bounds in radians.
        flare changes width toward the lower end; bulge forms pouch volume.
        """
        require(z1>z0 and a1>a0,("bad shape",name))
        verts=[];uv=[];faces=[]
        side=(nz+1)*(na+1)
        for layer in (0,1):
            for iz in range(nz+1):
                t=iz/nz
                z=lerp(z0,z1,t)
                center=(a0+a1)*.5
                halfwidth=(a1-a0)*.5*(1+flare*(1-t))
                for ia in range(na+1):
                    s=ia/na
                    angle=center+halfwidth*(2*s-1)
                    envelope=math.sin(PI*t)*math.sin(PI*s)
                    # Curvature gives subtle broad creases, no spiked or
                    # detached decoration, and strictly fades at edges.
                    wrinkle=fold*envelope*(.62*math.sin(3*TAU*t+1.6*s)+.38*math.sin(2*TAU*s-1.1*t))
                    o=offset+bulge*envelope+wrinkle
                    if layer: o-=thickness
                    verts.append(ellipse(rows,z,angle,o))
                    uv.append((s*.48,t*.76))
        stride=na+1
        for iz in range(nz):
            for ia in range(na):
                j=iz*stride+ia
                f=(j,j+1,j+stride+1,j+stride)
                faces.append(f);faces.append(tuple(side+i for i in reversed(f)))
        # Connect boundary faces. Normals recalculated after mesh creation.
        border=([i for i in range(stride)]+[iz*stride+na for iz in range(1,nz+1)]
                +[nz*stride+ia for ia in range(na-1,-1,-1)]
                +[iz*stride for iz in range(nz-1,0,-1)])
        for i,j in zip(border,border[1:]+border[:1]):
            faces.append((j,i,i+side,j+side))
        obj=self.make(name,verts,faces,uv,key,binding)
        return obj
    def front_panel(self,*args,**kwargs):
        return self.shell(args[0],self.rows,*args[1:],**kwargs)
    def ranger(self):
        # Slim fitted field vest over the green parka. Avoid original central
        # scarf, lower right utility pouch and knees/arms.
        z0,z1=self.base+.166,self.top-.082
        for a,b,suffix in ((-.99,-.35,"Left"),(.35,1.04,"Right")):
            self.front_panel("Ranger_Vest_"+suffix,z0,z1,a,b,"trim",
                             offset=.010,fold=.0035,bulge=.005,flare=.07,nz=10,na=8)
            # Fine front opening seam, narrow curved seam on the vest.
            edge=b if suffix=="Left" else a
            self.front_panel("Vest_Seam_"+suffix,z0+.015,z1-.022,edge-.027,edge+.027,
                             "jacket",offset=.020,fold=.0011,nz=9,na=2,thickness=.003)
        # One raised flap pocket (other side has source field pouch).
        self.front_panel("Ranger_Chest_Pocket",self.top-.31,self.top-.19,-.94,-.49,
                         "jacket",offset=.022,bulge=.014,fold=.002,nz=5,na=6)
        self.front_panel("Ranger_Pocket_Flap",self.top-.225,self.top-.185,-1.00,-.45,
                         "trim",offset=.039,bulge=.004,nz=3,na=6,thickness=.004)
        # Compact rear field pack follows Torso. The bulge is ~5 cm,
        # maintaining narrow ranger silhouette and capsule height.
        self.front_panel("Ranger_Field_Pack",self.base+.20,self.top-.135,2.50,3.83,"trim",
                         offset=.015,bulge=.055,fold=.0025,flare=.04,nz=10,na=10,thickness=.006)
        self.front_panel("Ranger_Pack_Flap",self.top-.225,self.top-.155,2.48,3.85,
                         "jacket",offset=.048,bulge=.009,nz=4,na=10,thickness=.005)
        # Two understated narrow back vertical seams/straps.
        for center in (2.78,3.54):
            self.front_panel("Ranger_Pack_Strap_"+str(center),self.base+.25,self.top-.185,
                             center-.048,center+.048,"Boot leather",
                             offset=.058,fold=.0012,nz=8,na=2,thickness=.003)
    def craftsman(self):
        # Heavy broad work coat side panels avoid source central bib/pocket.
        z0,z1=self.base+.005,self.top-.092
        for a,b,suffix in ((-1.78,-.77,"Left"),(.77,1.78,"Right")):
            self.front_panel("Craftsman_Heavy_Coat_"+suffix,z0,z1,a,b,"jacket",
                             offset=.013,bulge=.013,fold=.0043,flare=.16,nz=10,na=10)
            middle=(a+b)*.5
            self.front_panel("Craftsman_Coat_Pocket_"+suffix,self.base+.10,self.base+.255,
                             middle-.27,middle+.27,"trim",offset=.027,bulge=.014,nz=5,na=6)
            self.front_panel("Craftsman_Pocket_Flap_"+suffix,self.base+.223,self.base+.266,
                             middle-.30,middle+.30,"jacket",offset=.047,bulge=.003,nz=3,na=6)
        # Collar side stitching remains on torso, not on the moving arms.
        for a,b,suffix in ((-1.42,-.75,"Left"),(.75,1.42,"Right")):
            self.front_panel("Craftsman_Shoulder_Pad_"+suffix,self.top-.16,self.top-.073,
                             a,b,"trim",offset=.026,bulge=.007,nz=4,na=6)
        # Exact original beanie loft; raised ribs remain on the existing hat
        # and stay below its highest vertex. Head-only weighting.
        z=self.zhead;hw=self.hw
        cap=[(z+.048,0,.011,hw*1.1,.105),(z+.078,0,.012,hw*1.10,.107),
             (z+.121,0,.018,hw*.87,.086),(z+.142,0,.021,hw*.55,.059)]
        for k in range(30):
            angle=TAU*k/30
            self.shell("Craftsman_Beanie_Rib_%02d"%k,cap,z+.081,z+.133,
                       angle-.015,angle+.015,"trim",offset=.0026,bulge=.0012,
                       nz=4,na=2,thickness=.002,binding="head")
        # Small raised stitch along upper cap brim, inside original bounds.
        self.shell("Craftsman_Beanie_Brim_Stitch",cap,z+.077,z+.083,0,TAU-.008,
                   "accent",offset=.0040,nz=2,na=30,thickness=.002,binding="head")
    def traveler(self):
        # Navy weather shell folded hood resting against upper back;
        # asymmetry of the folds distinguishes this silhouette. Front is open,
        # leaving the face and old collar untouched.
        t=self.top
        hood=[
            (t-.164,0,.024,.150,.108),
            (t-.104,0,.030,.143,.126),
            (t-.042,0,.031,.131,.109),
            (t+.010,0,.030,.107,.081),
            (t+.045,0,.034,.092,.073),
        ]
        self.shell("Traveler_Folded_Hood",hood,t-.160,t+.041,1.13,TAU-1.20,
                   "jacket",offset=.010,fold=.0046,bulge=.008,nz=10,na=18,thickness=.006)
        self.shell("Traveler_Hood_Fold_Edge",hood,t+.011,t+.041,1.13,TAU-1.20,
                   "trim",offset=.019,fold=.0025,bulge=.003,nz=3,na=18,thickness=.004)
        # Lower asymmetrical side storage; old paired chest pockets preserved.
        self.front_panel("Traveler_Side_Pocket",self.base+.125,self.base+.30,.91,1.48,
                         "trim",offset=.014,bulge=.018,fold=.003,nz=6,na=6)
        self.front_panel("Traveler_Side_Pocket_Flap",self.base+.27,self.base+.314,.87,1.52,
                         "jacket",offset=.037,bulge=.003,nz=3,na=6)
        # Small contrasting curved seam on opposite shoulder/torso.
        self.front_panel("Traveler_Upper_Seam",t-.215,t-.090,-1.34,-1.26,
                         "accent",offset=.007,fold=.001,nz=6,na=3,thickness=.003)
        self.front_panel("Traveler_Storm_Flap",self.base+.19,t-.23,-.19,-.08,
                         "trim",offset=.012,fold=.0017,nz=8,na=3,thickness=.003)
    def join(self):
        # No global retopology or subdivision: original vertices remain first
        # and must be byte/float-equivalent within a tiny coordinate tolerance.
        require(self.parts,self.ident)
        original_mats=list(self.mesh.data.materials)
        select(self.mesh,*self.parts)
        bpy.ops.object.join()
        require(self.mesh.parent==self.arm,self.ident)
        require(bone_state(self.arm)==self.rest,("rest skeleton changed",self.ident))
        require(list(self.mesh.data.materials)==original_mats,("slot order changed",self.ident))
        require(len(self.mesh.data.uv_layers)==1 and self.mesh.data.uv_layers.active.name==self.uv,
                ("UV layers changed",self.ident))
        require(len(self.mesh.data.vertices)>self.old_count,("no geometry added",self.ident))
        require(len(self.mesh.data.vertices)-self.old_count<4500,("excess geometry",self.ident))
        for i,p in enumerate(self.old_positions):
            require((self.mesh.data.vertices[i].co-p).length<2e-6,("old vertex moved",self.ident,i))
        after=weight_state(self.mesh)
        for i,old in enumerate(self.old_weights):
            require(set(old)==set(after[i]) and all(abs(old[k]-after[i][k])<1e-6 for k in old),
                    ("old skin weights changed",self.ident,i))
        for i,w in enumerate(after):
            require(w and abs(sum(w.values())-1)<.001 and set(w)<=set(self.rest),
                    ("invalid skin weights",self.ident,i,w))
        new_bounds=shape_bounds(self.mesh)
        require(abs(new_bounds[0][2]-self.old_bounds[0][2])<.001 and
                abs(new_bounds[1][2]-self.old_bounds[1][2])<.012,
                ("capsule-critical vertical height changed",self.ident,self.old_bounds,new_bounds))
        for i in (0,1):
            require(new_bounds[0][i]>self.old_bounds[0][i]-.09 and
                    new_bounds[1][i]<self.old_bounds[1][i]+.09,
                    ("horizontal silhouette exceeded bounds",self.ident,new_bounds))
        self.mesh.data.calc_loop_triangles()
        result={"id":self.ident,"original_vertices":self.old_count,
                "candidate_vertices":len(self.mesh.data.vertices),
                "original_triangles":self.old_tris,
                "candidate_triangles":len(self.mesh.data.loop_triangles),
                "original_bounds":self.old_bounds,"candidate_bounds":new_bounds,
                "bone_count":len(self.rest),"bone_rest":self.rest,
                "new_parts":self.names,"materials":[m.name for m in original_mats]}
        print("RAVENWOOD_MALE_GEOMETRY_VARIANT",self.ident,
              self.old_count,"->",result["candidate_vertices"],
              "triangles",self.old_tris,"->",result["candidate_triangles"],
              "bones",len(self.rest),flush=True)
        return result
    def export(self,folder):
        folder.mkdir(parents=True,exist_ok=True)
        target=folder/(self.ident+".fbx")
        require(not target.exists(),("refusing overwrite",target))
        old_name=self.arm.name
        old_loc=self.arm.location.copy()
        pose=self.arm.data.pose_position
        action=self.arm.animation_data.action if self.arm.animation_data else None
        # Original Blender builds kept prior arms loaded during export. The
        # first used Armature (stripped by UE), then .001/.002 (retained).
        # Preserve these exact FBX root object names for existing UE Skeletons.
        export_name=FBX_ROOT_NAMES[self.ident]
        require(bpy.data.objects.get(export_name) in (None,self.arm),("root object name occupied",export_name))
        self.arm.name=export_name
        require(self.arm.name==export_name,("wrong assigned FBX root",self.ident,self.arm.name))
        print("RAVENWOOD_MALE_GEOMETRY_EXPORT_ROOT",self.ident,export_name,flush=True)
        self.arm.location=(0,0,0)
        if self.arm.animation_data: self.arm.animation_data.action=None
        self.arm.data.pose_position="REST"
        bpy.context.view_layer.update()
        select(self.arm,self.mesh)
        try:
            bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,
                object_types={"ARMATURE","MESH"},
                apply_unit_scale=True,apply_scale_options="FBX_SCALE_UNITS",
                axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",
                add_leaf_bones=False,armature_nodetype="NULL",
                use_armature_deform_only=False,bake_anim=False,
                bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
                bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,
                bake_anim_simplify_factor=0)
        finally:
            self.arm.name=old_name
            self.arm.location=old_loc
            self.arm.data.pose_position=pose
            if self.arm.animation_data: self.arm.animation_data.action=action
            bpy.context.view_layer.update()
        require(target.is_file() and target.stat().st_size>10000,("FBX failed",target))
        require(bone_state(self.arm)==self.rest,("export altered rest skeleton",self.ident))
        print("RAVENWOOD_MALE_GEOMETRY_FBX",target,target.stat().st_size,flush=True)

def main():
    args=arguments()
    project=args.project.resolve() if args.project else project_from_here()
    source=project/"Game_Assets"/"09_Male_Enemies"
    orig=source/"Pinewatch_Male_Enemies_Rigged.blend"
    require(orig.is_file(),orig)
    out=args.out.resolve()
    require(out!=source and not (out/"Pinewatch_Male_Enemies_Refined.blend").exists(),("refusing overwrite",out))
    out.mkdir(parents=True,exist_ok=True)
    spec=extract_specs(source/"Original_Build_Cast.py")
    bpy.ops.wm.open_mainfile(filepath=str(orig))
    results=[];refs=[]
    for ident in IDS:
        ref=Refiner(spec[ident])
        if ref.kind=="tall": ref.ranger()
        elif ref.kind=="heavy": ref.craftsman()
        else: ref.traveler()
        results.append(ref.join())
        refs.append(ref)
    for ref, record in zip(refs,results):
        ref.export(out/ref.ident)
        fbx=out/ref.ident/(ref.ident+".fbx")
        record["fbx_sha256"] = hashlib.sha256(fbx.read_bytes()).hexdigest()
        record["fbx_armature_object"] = FBX_ROOT_NAMES[ref.ident]
    # Editable rigged lineup with new clothing geometry, original actions/states.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"Pinewatch_Male_Enemies_Refined.blend"))
    (out/"manifest.json").write_text(json.dumps({"version":"RAVENWOOD_MALE_GEOMETRY_V1",
                                                "source":orig.name,"variants":results},indent=2)+"\n",encoding="utf-8")
    print("RAVENWOOD_MALE_GEOMETRY_READY",out,flush=True)

if __name__=="__main__":
    main()
