"""DG: two exact cabin LOD0 transplants, isolated original endgrain material, no shared changes."""
from pathlib import Path
import math, json, runpy, hashlib, struct
import unreal as u
ROOT=Path(r"G:\Bear_or_man_UE59")
OUT=ROOT/"Saved"/"DG_CabinWood_Audit"
MAPS=OUT/"Maps_V2"
BASE=runpy.run_path(str(ROOT/"Game_Assets"/"08_Rare_Landmarks"/"Import_Rare_Landmarks_UE.py"),run_name="dg_import_helper")
STATIC,LIB,DEST=BASE["STATIC"],BASE["LIB"],BASE["DEST"]
CHECK,IMPORT,SET,TOOLS,EDIT=BASE["require"],BASE["import_one"],BASE["set_props"],BASE["TOOLS"],BASE["EDIT"]
ART=DEST+"/DG_EndGrain"
NAMES=[("SM_Raven_AbandonedCabin",6096,"/Game/Ravenwood/ForestFloor/Materials/M_Floor_SplitWood"),("SM_Raven_AbandonedCabin_Open",6552,DEST+"/Materials/M_OpenCabin_EndGrain_Weathered")]
def pkg(asset):return str(asset.get_path_name()).partition(".")[0] if asset else None
def geometry_crc(mesh):
    # Compare canonical triangle positions rather than vertex ordering/UV splits.
    tris=[]
    for section in range(mesh.get_num_sections(0)):
        v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,section)
        CHECK(v and ind and len(ind)%3==0,f"CPU section {section} absent")
        for i in range(0,len(ind),3):
            pts=sorted(tuple(int(round(c*100)) for c in (v[j].x,v[j].y,v[j].z)) for j in ind[i:i+3])
            tris.append(tuple(c for pt in pts for c in pt))
    digest=hashlib.sha256()
    for tri in sorted(tris):digest.update(struct.pack("<9i",*tri))
    return dict(triangles=len(tris),position_crc_001cm=digest.hexdigest())
def snapshot(mesh):
    keys=[];mats=[]
    for i,slot in enumerate(mesh.get_editor_property("static_materials")):
        keys.append(str(slot.get_editor_property("imported_material_slot_name")).casefold())
        mats.append(mesh.get_material(i))
    b=mesh.get_bounds()
    bounds=[b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z]
    lods=mesh.get_num_lods();body=mesh.get_editor_property("body_setup")
    CHECK(body is not None,"Missing collision body metadata")
    trace=str(body.get_editor_property("collision_trace_flag"))
    sections=[]
    for lod in range(lods):
        semantics=[]
        for i in range(mesh.get_num_sections(lod)):
            slot=STATIC.get_lod_material_slot(mesh,lod,i)
            CHECK(0<=slot<len(keys),"Invalid section slot")
            semantics.append(keys[slot])
        sections.append(semantics)
    return dict(keys=keys,materials=[pkg(m) for m in mats],material_objects=mats,bounds=bounds,lods=lods,
        triangles=[mesh.get_num_triangles(lod) for lod in range(lods)],
        uv_channels=[STATIC.get_num_uv_channels(mesh,lod) for lod in range(lods)],
        collision=[STATIC.get_simple_collision_count(mesh),trace],sections=sections,geometry=geometry_crc(mesh))
def printable(s):return {k:v for k,v in s.items() if k!="material_objects"}
def same_bounds(a,b):return all(math.isfinite(x) and math.isfinite(y) and abs(x-y)<=.25 for x,y in zip(a,b))
def texture_set():
    specs=[
        ("color","T_DG_EndGrain_Color",u.TextureCompressionSettings.TC_DEFAULT,True,False),
        ("normal","T_DG_EndGrain_NormalGL",u.TextureCompressionSettings.TC_NORMALMAP,False,True),
        ("rough","T_DG_EndGrain_Roughness",u.TextureCompressionSettings.TC_MASKS,False,False)]
    manifest=json.loads((MAPS/"DG_MapV2_Manifest.json").read_text(encoding="utf-8"))
    tex={};created=[]
    for key,name,compression,srgb,flip in specs:
        path=MAPS/(name+".png");CHECK(path.is_file(),"Missing map")
        CHECK(hashlib.sha256(path.read_bytes()).hexdigest()==manifest["textures"][path.name]["sha256"],"Map hash mismatch")
        CHECK(not LIB.does_asset_exist(ART+"/"+name),"Refuse stale DG texture")
        asset,fresh=IMPORT(path,ART,name,u.Texture2D,u.TextureFactory())
        CHECK(fresh,"Texture not fresh")
        SET(asset,compression_settings=compression,srgb=srgb)
        if key=="normal":SET(asset,flip_green_channel=flip)
        CHECK(asset.get_editor_property("compression_settings")==compression and asset.get_editor_property("srgb")==srgb,"Texture settings mismatch")
        if key=="normal":CHECK(asset.get_editor_property("flip_green_channel")==flip,"GL normal conversion mismatch")
        tex[key]=asset;created.append(asset)
    return tex,created
def material(tex):
    name="M_DG_Cabin_EndGrain_Weathered"
    CHECK(not LIB.does_asset_exist(ART+"/"+name),"Refuse stale DG material")
    m=TOOLS.create_asset(name,ART,u.Material,u.MaterialFactoryNew())
    CHECK(isinstance(m,u.Material),"Create material failed")
    def node(cls,x,y):return EDIT.create_material_expression(m,cls,x,y)
    def prop(expr,out,p):CHECK(EDIT.connect_material_property(expr,out,p),"Material output failed")
    def sample(key,typ,y):
        e=node(u.MaterialExpressionTextureSample,-500,y);SET(e,texture=tex[key],sampler_type=typ);return e
    P=u.MaterialProperty
    diffuse=sample("color",u.MaterialSamplerType.SAMPLERTYPE_COLOR,-320)
    normal=sample("normal",u.MaterialSamplerType.SAMPLERTYPE_NORMAL,-20)
    rough=sample("rough",u.MaterialSamplerType.SAMPLERTYPE_MASKS,250)
    prop(diffuse,"RGB",P.MP_BASE_COLOR);prop(normal,"RGB",P.MP_NORMAL);prop(rough,"R",P.MP_ROUGHNESS)
    for r,p,y in ((0.0,P.MP_METALLIC,450),(.20,P.MP_SPECULAR,550)):
        e=node(u.MaterialExpressionConstant,-180,y);SET(e,r=r);prop(e,"",p)
    for e,key,p in ((diffuse,"color",P.MP_BASE_COLOR),(normal,"normal",P.MP_NORMAL),(rough,"rough",P.MP_ROUGHNESS)):
        CHECK(pkg(e.get_editor_property("texture"))==pkg(tex[key]) and EDIT.get_material_property_input_node(m,p)==e,"Material texture graph mismatch")
    return m
def main():
    CHECK(STATIC is not None,"Full editor Python required")
    manifest=json.loads((OUT/"DG_Source_Manifest.json").read_text(encoding="utf-8"))
    manifests={x["name"]:x for x in manifest["geometry"]}
    prepared=[]
    for name,n,old_end in NAMES:
        p=OUT/(name+".fbx")
        CHECK(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==manifests[name]["fbx_sha256"],"Wrong source FBX")
        dst=LIB.load_asset(DEST+"/"+name)
        CHECK(isinstance(dst,u.StaticMesh),"Missing live cabin")
        old=snapshot(dst)
        CHECK(old["triangles"][0]==n and old["geometry"]["triangles"]==n and old["collision"][0]==0 and "USE_COMPLEX_AS_SIMPLE" not in old["collision"][1],"Unexpected old LOD/collision")
        CHECK(len(old["keys"])==6 and len(set(old["keys"]))==6 and all(old["materials"]),"Wrong live slots")
        CHECK(old["materials"][old["keys"].index("lm_endgrain")]==old_end,"Unexpected prior endgrain material")
        folder=DEST+"/DG_TempSource_"+("Open" if name.endswith("_Open") else "Closed")
        CHECK(not LIB.does_asset_exist(folder+"/"+name),"Refuse stale source")
        src,fresh=IMPORT(p,folder,name,u.StaticMesh,u.FbxFactory(),BASE["options"]())
        CHECK(fresh,"Source isn't fresh")
        if STATIC.get_simple_collision_count(src):
            CHECK(STATIC.remove_collisions(src),"Could not remove temporary source collision")
        ss=snapshot(src)
        CHECK(set(ss["keys"])==set(old["keys"]),"Source slot semantics differ")
        CHECK(ss["triangles"][0]==old["triangles"][0] and same_bounds(ss["bounds"],old["bounds"]),"Candidate geometry bounds or triangle count drift")
        CHECK(ss["geometry"]==old["geometry"],f"Actual triangle position mismatch {name}: {ss['geometry']} vs {old['geometry']}")
        CHECK(ss["uv_channels"][0]==old["uv_channels"][0] and ss["collision"][0]==0,"UV/collision mismatch")
        original=dict(zip(old["keys"],old["material_objects"]))
        for i,k in enumerate(ss["keys"]):src.set_material(i,original[k])
        CHECK(all(pkg(src.get_material(i))==pkg(original[k]) for i,k in enumerate(ss["keys"])),"Binding error")
        ss=snapshot(src)
        CHECK(ss["sections"][0]==old["sections"][0],"Source section sequence mismatch")
        prepared.append((name,dst,src,old,ss))
    # No live mesh writes before both exact original/candidate geometry checks complete.
    tex,created=texture_set();mat=material(tex);created.append(mat)
    report=[]
    for name,dst,src,old,ss in prepared:
        CHECK(STATIC.set_lod_from_static_mesh(dst,0,src,0,True)==0,"LOD transplant failed")
        new=snapshot(dst)
        CHECK(same_bounds(new["bounds"],old["bounds"]),"Destination bounds changed")
        for k in ("lods","keys","materials","triangles","uv_channels","collision","sections","geometry"):
            CHECK(new[k]==old[k],f"Unexpected destination {name} {k}: {old[k]}->{new[k]}")
        idx=old["keys"].index("lm_endgrain")
        dst.set_material(idx,mat)
        new=snapshot(dst);want=old["materials"][:];want[idx]=pkg(mat)
        CHECK(new["materials"]==want,"Unexpected material binding mutation")
        for k in ("lods","keys","triangles","uv_channels","collision","sections","geometry"):
            CHECK(new[k]==old[k],f"Unexpected new {name} {k}")
        report.append(dict(name=name,old=printable(old),candidate=printable(ss),new=printable(new)))
    for obj in created:
        CHECK(LIB.save_loaded_asset(obj,False),"DG asset save failed")
    for name,dst,_,_,_ in prepared:
        CHECK(LIB.save_loaded_asset(dst,False),"Cabin save failed")
        u.log(f"RAVENWOOD_DG_CABIN_READY {name} triangle_position_crc=1 bounds=1 collision=1 only_endgrain_binding_changed=1")
    proof=dict(status="PASS",saved_live_packages=[pkg(x) for x in created]+[DEST+"/"+n for n,_,_ in NAMES],temporary_source_saved=False,records=report,normal_GL_flip_green=True)
    (OUT/"DG_UE_Receipt.json").write_text(json.dumps(proof,indent=2),encoding="utf-8")
    u.log("RAVENWOOD_DG_READY live_cabins=2 new_assets=4 temporary_source_saved=0")
try:main()
except Exception as e:
    u.log_error("RAVENWOOD_DG_FAILED "+str(e))
    raise
