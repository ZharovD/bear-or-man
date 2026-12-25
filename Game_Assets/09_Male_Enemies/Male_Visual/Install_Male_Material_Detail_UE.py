"""Install original tileable clothing/skin/hair material detail on three male NPCs.

Requires generated Textures/ beside this script (run Build_Male_Visual_Textures.py
first). Unreal Editor Python commandlet; launch with -AllowCommandletRendering.

Only the 21 allowlisted materials and 12 new shared Texture2D assets are mutated.
No mesh/skeleton/animation/actor or config writes. Each original palette constant
remains connected to the marked custom modulation node. Eye/lips/soles/brass
materials untouched. Preflight mode: RAVENWOOD_MALE_VISUAL_PREFLIGHT_ONLY=1.
"""
import hashlib
import json
import os
from pathlib import Path
import unreal as u

ROOT="/Game/Ravenwood/Enemies"
TEXROOT=ROOT+"/SharedTextures"
SOURCE=Path(__file__).resolve().parent/"Textures"
PROJECT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
PALETTES=PROJECT/"Game_Assets"/"09_Male_Enemies"
TAG="RAVENWOOD_MALE_VISUAL_V1"
ED=u.MaterialEditingLibrary
LIB=u.EditorAssetLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
P=u.MaterialProperty
SEXES=("CH_Tall_Ranger","CH_Broad_Craftsman","CH_Average_Traveler")
# Material-specific UV scale on atlas UV0. The woven threads and macro dirt
# are already baked into seamless images; no per-frame material noise.
PLANS={
    "CH_Tall_Ranger":{"jacket":("Canvas",3.0),"pants":("Twill",3.0),"trim":("Canvas",3.0),"accent":("Wool",2.4)},
    "CH_Broad_Craftsman":{"jacket":("Wool",2.5),"pants":("Twill",3.2),"trim":("Wool",2.5),"accent":("Canvas",2.6)},
    "CH_Average_Traveler":{"jacket":("Twill",3.0),"pants":("Canvas",3.1),"trim":("Twill",3.0),"accent":("Canvas",2.7)},
}
COMMON={"skin":("Skin",2.0),"hair":("Hair",2.3),"Boot leather":("Leather",3.0)}
PREFLIGHT_ONLY=os.environ.get("RAVENWOOD_MALE_VISUAL_PREFLIGHT_ONLY")=="1"
TYPES={"Canvas","Wool","Twill","Leather","Skin","Hair"}

def require(ok, message):
    if not ok:
        raise RuntimeError("RAVENWOOD_MALE_VISUAL_PRECHECK "+str(message))

def mat_name(label):
    import re
    return "M_"+re.sub(r"[^A-Za-z0-9_]+","_",label)

def node(mat,cls,x,y):
    result=ED.create_material_expression(mat,cls,x,y)
    require(result is not None, (mat.get_name(),cls))
    return result

def wire(src,out,dst,inp):
    require(ED.connect_material_expressions(src,out,dst,inp),
            (src.get_name(),out,dst.get_name(),inp))

def prop(src,out,target):
    require(ED.connect_material_property(src,out,target),
            (src.get_name(),out,target))

def get(mat,p):
    return ED.get_material_property_input_node(mat,p)

def match_color(expr,expected):
    if not isinstance(expr,u.MaterialExpressionConstant3Vector):
        return False
    col=expr.get_editor_property("constant")
    return max(abs(actual-wanted) for actual,wanted in zip((col.r,col.g,col.b),expected[:3]))<0.003

def pathof(obj):
    return str(obj.get_path_name()).split(".")[0] if obj else ""

manifest=json.loads((SOURCE/"manifest.json").read_text(encoding="utf-8"))
require(manifest.get("version")==TAG and manifest.get("size")==512,"texture manifest version/dimensions")
defs={}
for kind in sorted(TYPES):
    for key in ("Surface","NormalDX"):
        name=f"T_RavenHumanV1_{kind}_{key}"
        fname=name+".png"
        p=SOURCE/fname
        require(p.is_file(),fname)
        rec=manifest["assets"].get(fname)
        require(rec and hashlib.sha256(p.read_bytes()).hexdigest()==rec["sha256"]
                and rec.get("kind")==kind and rec.get("map")==key, ("sha mismatch",fname))
        path=TEXROOT+"/"+name
        old=LIB.load_asset(path) if LIB.does_asset_exist(path) else None
        if old is not None:
            require(isinstance(old,u.Texture2D) and LIB.get_metadata_tag(old,TAG)==rec["sha256"],
                    ("unexpected pre-existing texture",path))
            require(not old.get_editor_property("srgb"),("unexpected sRGB",path))
            desired=u.TextureCompressionSettings.TC_NORMALMAP if key=="NormalDX" else u.TextureCompressionSettings.TC_MASKS
            require(old.get_editor_property("compression_settings")==desired,("unexpected compression",path))
        defs[kind,key]=(name,p,rec,old)

pending=[]
unchanged=[]
for ident in SEXES:
    palette=json.loads((PALETTES/ident/"Materials.json").read_text(encoding="utf-8"))
    folder=ROOT+"/"+ident
    mesh=LIB.load_asset(folder+"/"+ident)
    require(isinstance(mesh,u.SkeletalMesh),("expected male mesh",ident))
    slot_paths={pathof(slot.get_editor_property("material_interface"))
                for slot in mesh.get_editor_property("materials")}
    needed={folder+"/Materials/"+mat_name(label) for label in palette}
    require(slot_paths==needed,("unexpected mesh slots",ident,sorted(slot_paths-needed),sorted(needed-slot_paths)))
    plan=dict(PLANS[ident])
    plan.update(COMMON)
    for logical,(kind,scale) in plan.items():
        label=logical if logical=="Boot leather" else ident+" "+logical
        path=folder+"/Materials/"+mat_name(label)
        mat=LIB.load_asset(path)
        require(isinstance(mat,u.Material),path)
        require(mat.get_editor_property("used_with_skeletal_mesh"),("not skeletal material",path))
        require(mat.get_editor_property("tangent_space_normal"),("unexpected normal space",path))
        base=get(mat,P.MP_BASE_COLOR)
        rough=get(mat,P.MP_ROUGHNESS)
        normal=get(mat,P.MP_NORMAL)
        # Reject any unknown graph. Leave installed version alone on repeat;
        # verify exact connected nodes and metadata before calling it valid.
        labelkey=TAG+":"+kind+":"+str(scale)
        if isinstance(base,u.MaterialExpressionCustom) and base.get_editor_property("description")==labelkey:
            require(LIB.get_metadata_tag(mat,TAG)==labelkey,("untagged modified graph",path))
            base_inputs=list(ED.get_inputs_for_material_expression(mat,base))
            palette_nodes=[n for n in base_inputs if match_color(n,palette[label])]
            sample_nodes=[n for n in base_inputs if isinstance(n,u.MaterialExpressionTextureSample)]
            require(len(palette_nodes)==1 and len(sample_nodes)==1,("bad original palette or map",path))
            require(isinstance(rough,u.MaterialExpressionTextureSample) and isinstance(normal,u.MaterialExpressionTextureSample),
                    ("bad rough/normal",path))
            require(pathof(sample_nodes[0].get_editor_property("texture"))==TEXROOT+"/"+defs[kind,"Surface"][0]
                    and pathof(rough.get_editor_property("texture"))==TEXROOT+"/"+defs[kind,"Surface"][0]
                    and pathof(normal.get_editor_property("texture"))==TEXROOT+"/"+defs[kind,"NormalDX"][0],
                    ("bad texture connections",path))
            unchanged.append(mat)
            continue
        require(match_color(base,palette[label]),("unexpected original BaseColor",path))
        require(isinstance(rough,u.MaterialExpressionConstant) and abs(rough.get_editor_property("r")-.83)<.001,
                ("unexpected original roughness",path))
        require(ED.get_num_material_expressions(mat)==2,("unexpected extra graph nodes",path,ED.get_num_material_expressions(mat)))
        require(normal is None and all(get(mat,p) is None for p in (
            P.MP_METALLIC,P.MP_SPECULAR,P.MP_EMISSIVE_COLOR,P.MP_OPACITY,
            P.MP_OPACITY_MASK,P.MP_WORLD_POSITION_OFFSET,P.MP_AMBIENT_OCCLUSION,
            P.MP_SUBSURFACE_COLOR)),("unexpected connected output",path))
        pending.append((mat,base,rough,label,kind,scale,labelkey))
    u.log(f"RAVENWOOD_MALE_VISUAL_MESH_CHECK {ident} slots={len(slot_paths)}")

u.log(f"RAVENWOOD_MALE_VISUAL_PREFLIGHT pending={len(pending)} unchanged={len(unchanged)} textures={len(defs)}")
require(len(pending)+len(unchanged)==21,"wrong material count")
if PREFLIGHT_ONLY:
    u.log("RAVENWOOD_MALE_VISUAL_PREFLIGHT_ONLY_READY")
else:
    textures={}
    for (kind,key),(name,source,rec,old) in defs.items():
        texture=old
        if texture is None:
            task=u.AssetImportTask()
            for field,value in {
                "automated":True,"replace_existing":False,"save":False,
                "filename":source.as_posix(),"destination_path":TEXROOT,
                "destination_name":name,"factory":u.TextureFactory()
            }.items():
                task.set_editor_property(field,value)
            TOOLS.import_asset_tasks([task])
            texture=LIB.load_asset(TEXROOT+"/"+name)
            require(isinstance(texture,u.Texture2D),("texture import failed",name,task.get_editor_property("imported_object_paths")))
            texture.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_NORMALMAP
                                        if key=="NormalDX" else u.TextureCompressionSettings.TC_MASKS)
            texture.set_editor_property("srgb",False)
            if key=="NormalDX":
                texture.set_editor_property("flip_green_channel",False)
            # Default wrap, mip generation and filtering: preserve detail
            # up close, attenuate at distance without a high-frequency shader.
            LIB.set_metadata_tag(texture,TAG,rec["sha256"])
            require(LIB.save_loaded_asset(texture,False),("texture save failed",name))
            u.log(f"RAVENWOOD_MALE_VISUAL_TEXTURE {name} sha={rec['sha256'][:12]}")
        textures[kind,key]=texture

    for mat,base,old_rough,label,kind,scale,labelkey in pending:
        uv=node(mat,u.MaterialExpressionTextureCoordinate,-1000,220)
        uv.set_editor_property("u_tiling",scale)
        uv.set_editor_property("v_tiling",scale)
        surface=node(mat,u.MaterialExpressionTextureSample,-680,0)
        surface.set_editor_property("texture",textures[kind,"Surface"])
        surface.set_editor_property("sampler_type",u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        wire(uv,"",surface,"Coordinates")
        normal=node(mat,u.MaterialExpressionTextureSample,-680,370)
        normal.set_editor_property("texture",textures[kind,"NormalDX"])
        normal.set_editor_property("sampler_type",u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        wire(uv,"",normal,"Coordinates")
        shade=node(mat,u.MaterialExpressionCustom,-100,-150)
        shade.set_editor_property("description",labelkey)
        shade.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
        pins=[]
        for name in ("OriginalColor","Tone"):
            pin=u.CustomInput()
            pin.set_editor_property("input_name",name)
            pins.append(pin)
        shade.set_editor_property("inputs",pins)
        shade.set_editor_property("code","return OriginalColor * (0.72 + 0.56 * saturate(Tone));")
        wire(base,"RGB",shade,"OriginalColor")
        wire(surface,"R",shade,"Tone")
        prop(shade,"",P.MP_BASE_COLOR)
        prop(surface,"G",P.MP_ROUGHNESS)
        prop(normal,"RGB",P.MP_NORMAL)
        require(get(mat,P.MP_BASE_COLOR)==shade and get(mat,P.MP_ROUGHNESS)==surface
                and get(mat,P.MP_NORMAL)==normal,("connection failed",mat.get_name()))
        LIB.set_metadata_tag(mat,TAG,labelkey)
        ED.recompile_material(mat)
    # Save only after all graphs have been wired and validated.
    for mat,base,old_rough,label,kind,scale,labelkey in pending:
        require(LIB.save_loaded_asset(mat,False),("material save failed",mat.get_name()))
        u.log(f"RAVENWOOD_MALE_VISUAL_MATERIAL {mat.get_path_name()} profile={kind} uv={scale}")
    u.log(f"RAVENWOOD_MALE_VISUAL_READY materials={len(pending)} unchanged={len(unchanged)} textures={len(textures)}")
