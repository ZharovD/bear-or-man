"""BS surface polish: two exact local artistic hand materials only.
Read-only by default. Apply once with RAVENWOOD_BS_SURFACE_APPLY=1.
No geometry, item/gameplay, shared textures, global light or other package change.
"""
import json, os, shutil, hashlib
from pathlib import Path
import unreal as u
P=Path(__file__).resolve().parent
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
project=content.parent;assert P==project/'Saved'/'BS_Hands_Audit'/'SurfacePolish'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;MP=u.MaterialProperty
D='/Game/Ravenwood/ReferenceArt/HandsBS/'; T='/Game/Ravenwood/Enemies/SharedTextures/'
SKIN=D+'M_BS_HandSkin'; NAIL=D+'M_BS_HandNail'; TARGETS={SKIN,NAIL}
MESHES={D+'SM_BS_Hands_'+p for p in ('Flashlight','Pistol','Long','Heavy')}
PIN={
D+'M_BS_HandCloth':'0242c9f079a3d3207d2c2f38f391a2f9bc536c744b2a826f83b7a926099f145f',
NAIL:'19fe66ca752a22a79e57d1930ce34c6408e3e5c91b452a8d4f65c3841dc1d20d',
SKIN:'36e18a304ee9eb6678edf61b822b50b1518a9c38a4e0bd5e387e18281f25d28f',
D+'SM_BS_Hands_Flashlight':'5efadda9b926d293d1873f40d4bec44c1c9bc9bbc7b23172495879f2502d8d4f',
D+'SM_BS_Hands_Heavy':'2a4306b094e5ae6b5c534374dc8170dec3bf0f660d60a62ec8d334b9b787f3ee',
D+'SM_BS_Hands_Long':'91b23e65878a3605fac1a9699e124f99dd423c699706fd310e87f4446898f846',
D+'SM_BS_Hands_Pistol':'dd2aef4a4c3b7f04d3219a212cc0230ee4c51541d40974c4c76a0995e8492009',
T+'T_RavenHumanV1_Canvas_NormalDX':'f18783fbec7ff8b7cc0c3ee9d8895ff0fef161d246dffff5165acda109582ed6',
T+'T_RavenHumanV1_Canvas_Surface':'8562d27c0d892309f980764162e475835d64ed0c6374c7a8ff85d4383ae012e8',
T+'T_RavenHumanV1_Skin_NormalDX':'a3f0aa0e132ef4ef3ee383701af850339d556a093b148b1be222a65499ae2a74',
T+'T_RavenHumanV1_Skin_Surface':'a4d574b0ae33c223aeb1ab6408e1cd74d8e43715cc2bf520e9d868044c80b6b8',
'/Game/Ravenwood/Props/SM_R18_Flashlight':'be538043b19eb624dec8a65737416c4ec5df43b3887d777ff5f0510160301b34'}
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def guard_hashes(paths):assert all(file(p).is_file() and sha(file(p))==PIN[p] for p in paths),('protected package mismatch',paths)
def guard_dirty(expected,label):
    c={str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};m={str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
    assert c==expected and not m,(label,c,m,expected);u.log(f'RAVENWOOD_BS_SURFACE_DIRTY phase={label} content={sorted(c)} maps={sorted(m)}')
guard_hashes(PIN);guard_dirty(set(),'preflight')
receipt=json.loads((P.parent/'UE_BS_Hands_Receipt.json').read_text(encoding='utf-8'))
assert set(receipt['poses'])=={'Flashlight','Pistol','Long','Heavy'}
assert receipt['new_hashes']|receipt['protected_hashes']==PIN
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET,MP.MP_AMBIENT_OCCLUSION,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY)
name=lambda a:a.get_path_name() if a else None
pkg=lambda a:name(a).partition('.')[0] if a else None
rgba=lambda c:(c.r,c.g,c.b,c.a)
close=lambda a,b:len(a)==len(b) and all(abs(x-y)<1e-5 for x,y in zip(a,b))
def inputs(m,n):return list(E.get_inputs_for_material_expression(m,n))
def outs(n):return list(E.get_input_node_output_names_for_material_expression(n))
# UE5.9 MaterialEditingLibrary.cpp: GetMaterialExpressionInputNames,
# GetInputsForMaterialExpression and GetInputNodeOutputNamesForMaterialExpression
# use the same FExpressionInputIterator index walk. Inputs includes empty pins.
def pinrows(m,n):
    labels=list(E.get_material_expression_input_names(n))
    sources=inputs(m,n);outputs=outs(n)
    types=list(E.get_material_expression_input_types(n))
    assert len(labels)==len(sources)==len(outputs)==len(types),(name(n),labels,sources,outputs,types)
    return [dict(index=i,pin=str(label),source=name(source),source_type=source.get_class().get_name() if source else None,upstream_output=str(output),pin_type=int(kind)) for i,(label,source,output,kind) in enumerate(zip(labels,sources,outputs,types))]
def graph_diag(m):
    return dict(material=name(m),roots=[dict(property=str(p),source=name(E.get_material_property_input_node(m,p)),output=str(E.get_material_property_input_node_output_name(m,p))) for p in props],
        nodes=[dict(name=name(n),type=n.get_class().get_name(),pins=pinrows(m,n)) for n in E.get_material_expressions(m)])
def constant(n,value):
    assert isinstance(n,u.MaterialExpressionConstant) and abs(n.get_editor_property('r')-value)<1e-5,(name(n),value)
def custom(n,desc,code,ins,output):
    assert isinstance(n,u.MaterialExpressionCustom) and n.get_editor_property('description')==desc and n.get_editor_property('code')==code
    assert tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs'))==ins
    assert n.get_editor_property('output_type')==output
def roots(m):return {p:E.get_material_property_input_node(m,p) for p in props}
def validate_common(path,m,count):
    assert isinstance(m,u.Material) and m.get_path_name()==path+'.'+path.rsplit('/',1)[1]
    assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and m.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_DEFAULT_LIT
    assert not m.get_editor_property('two_sided') and m.get_editor_property('tangent_space_normal')
    assert E.get_num_material_expressions(m)==count and len(E.get_material_expressions(m))==count
    refs={str(p) for p in L.find_package_referencers_for_asset(path,False)}
    assert refs==MESHES,(path,'unexpected referencers',refs)
    r=roots(m);assert all(r[p] is None for p in props[5:]),(path,r)
    return r
skin=L.load_asset(SKIN); nails=L.load_asset(NAIL)
rs=validate_common(SKIN,skin,9); rn=validate_common(NAIL,nails,4)
diag=[graph_diag(skin),graph_diag(nails)]
# Read-only diagnostic in Saved, produced BEFORE the exact semantic graph gate.
(P/'GraphPreflightDiagnosticV2.json').write_text(json.dumps(diag,indent=2))
for rec in diag:u.log('RAVENWOOD_BS_SURFACE_GRAPH_V2 '+json.dumps(rec))
base,rough,normal,spec,metal=(rs[p] for p in (MP.MP_BASE_COLOR,MP.MP_ROUGHNESS,MP.MP_NORMAL,MP.MP_SPECULAR,MP.MP_METALLIC))
F3=u.CustomMaterialOutputType.CMOT_FLOAT3;F1=u.CustomMaterialOutputType.CMOT_FLOAT1
custom(base,'BS subtle pigment','return Pigment * (0.82 + 0.30 * saturate(Tone));',('Pigment','Tone'),F3)
custom(rough,'BS matte range','return lerp(0.66,0.83,saturate(RoughTex));',('RoughTex',),F1)
custom(normal,'BS moderated detail normal','return normalize(float3(DetailNormal.xy * 0.36, DetailNormal.z));',('DetailNormal',),F3)
constant(spec,.17);constant(metal,0.)
bi=inputs(skin,base);assert len(bi)==2
pig,surf=bi;assert isinstance(pig,u.MaterialExpressionConstant3Vector) and close(rgba(pig.get_editor_property('constant')),(.30,.155,.112,1.))
assert isinstance(surf,u.MaterialExpressionTextureSample) and pkg(surf.get_editor_property('texture'))==T+'T_RavenHumanV1_Skin_Surface' and surf.get_editor_property('sampler_type')==u.MaterialSamplerType.SAMPLERTYPE_MASKS
assert outs(base)==['RGB','R'],outs(base)
assert inputs(skin,rough)==[surf] and outs(rough)==['G']
ni=inputs(skin,normal);assert len(ni)==1; normtex=ni[0]
assert isinstance(normtex,u.MaterialExpressionTextureSample) and pkg(normtex.get_editor_property('texture'))==T+'T_RavenHumanV1_Skin_NormalDX' and normtex.get_editor_property('sampler_type')==u.MaterialSamplerType.SAMPLERTYPE_NORMAL
assert outs(normal)==['RGB']
# Installed UE5.9 MaterialExpressions.cpp GetInput() unconditionally includes
# Coordinates slot 0, then optional TextureObject, then optional derivative/
# mip pins, and ALWAYS AutomaticViewMipBiasValue; empty pins are not edges.
# Source importer connected only a shared UV node to named "Coordinates".
def verify_uv_input(sample):
    rows=pinrows(skin,sample);actual=inputs(skin,sample)
    assert rows and rows[0]['pin'].lower() in {'uvs','coordinates'},(name(sample),rows)
    assert sum(x is not None for x in actual)==1 and actual[0] is not None and all(x is None for x in actual[1:]),(name(sample),rows)
    assert isinstance(actual[0],u.MaterialExpressionTextureCoordinate)
    assert sample.get_editor_property('mip_value_mode')==u.TextureMipValueMode.TMVM_NONE,(name(sample),sample.get_editor_property('mip_value_mode'),rows)
    source_outputs=list(E.get_material_expression_output_names(actual[0]))
    assert len(source_outputs)==1 and str(source_outputs[0])==rows[0]['upstream_output'],(name(sample),source_outputs,rows)
    u.log('RAVENWOOD_BS_SURFACE_UV_V2 '+json.dumps(dict(texture=pkg(sample.get_editor_property('texture')),pins=rows,coord_node=name(actual[0]),single_connected_coordinates=1)))
    return actual[0]
uv=verify_uv_input(surf); normal_uv=verify_uv_input(normtex)
assert name(uv)==name(normal_uv),(name(uv),name(normal_uv))
assert isinstance(uv,u.MaterialExpressionTextureCoordinate) and close((uv.get_editor_property('u_tiling'),uv.get_editor_property('v_tiling')),(2.4,2.4))
assert uv.get_editor_property('coordinate_index')==0 and not uv.get_editor_property('un_mirror_u') and not uv.get_editor_property('un_mirror_v')
assert {name(n) for n in E.get_material_expressions(skin)}=={name(n) for n in (base,rough,normal,spec,metal,pig,surf,normtex,uv)}
assert {pkg(t) for t in E.get_material_used_textures(skin)}=={T+'T_RavenHumanV1_Skin_Surface',T+'T_RavenHumanV1_Skin_NormalDX'}
npig,nrough,nspec,nmetal=(rn[p] for p in (MP.MP_BASE_COLOR,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC))
assert rn[MP.MP_NORMAL] is None and isinstance(npig,u.MaterialExpressionConstant3Vector) and close(rgba(npig.get_editor_property('constant')),(.34,.181,.151,1.))
constant(nrough,.59);constant(nspec,.18);constant(nmetal,0.)
assert {name(n) for n in E.get_material_expressions(nails)}=={name(n) for n in (npig,nrough,nspec,nmetal)} and not E.get_material_used_textures(nails)
# Only existing specific properties can differ. No shader graph additions or rewire.
edits=((skin,((pig,'constant',(.16,.088,.070,1.)),(base,'code','return Pigment * (0.68 + 0.56 * saturate(Tone));'),(rough,'code','return lerp(0.70,0.87,saturate(RoughTex));'),(normal,'code','return normalize(float3(DetailNormal.xy * 0.62, DetailNormal.z));'),(spec,'r',.12))),
       (nails,((npig,'constant',(.18,.103,.086,1.)),(nrough,'r',.63),(nspec,'r',.13))))
allowed_by_material={name(m):{name(n):field for n,field,v in changes} for m,changes in edits}
def snap(m):
    rows={}
    for n in E.get_material_expressions(m):
        cls=n.get_class().get_name(); allowed=allowed_by_material[name(m)].get(name(n)); param=None
        if isinstance(n,u.MaterialExpressionConstant3Vector):param=rgba(n.get_editor_property('constant')) if allowed!='constant' else 'EDIT'
        elif isinstance(n,u.MaterialExpressionConstant):param=n.get_editor_property('r') if allowed!='r' else 'EDIT'
        elif isinstance(n,u.MaterialExpressionCustom):param=('EDIT' if allowed=='code' else n.get_editor_property('code'),n.get_editor_property('description'),str(n.get_editor_property('output_type')),tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')))
        elif isinstance(n,u.MaterialExpressionTextureSample):param=(pkg(n.get_editor_property('texture')),str(n.get_editor_property('sampler_type')))
        elif isinstance(n,u.MaterialExpressionTextureCoordinate):param=(n.get_editor_property('u_tiling'),n.get_editor_property('v_tiling'),n.get_editor_property('coordinate_index'),n.get_editor_property('un_mirror_u'),n.get_editor_property('un_mirror_v'))
        else:raise AssertionError(cls)
        rows[name(n)]=(cls,param,tuple((r['index'],r['pin'],r['source'],r['source_type'],r['upstream_output'],r['pin_type']) for r in pinrows(m,n)))
    return (rows,{str(p):(name(E.get_material_property_input_node(m,p)),E.get_material_property_input_node_output_name(m,p)) for p in props})
before={name(m):snap(m) for m,changes in edits}
guard_hashes(PIN);guard_dirty(set(),'graph_preflight')
u.log('RAVENWOOD_BS_SURFACE_PREFLIGHT skinNodes=9 nailNodes=4 refs=4 each exactGraph=1 oldAssets=12 oldSkin=.30/.155/.112 oldNail=.34/.181/.151')
if os.environ.get('RAVENWOOD_BS_SURFACE_APPLY')=='1':
    backup=P/'OriginalPackages';assert not backup.exists(),'one-shot backup already exists'
    backup.mkdir()
    for path in TARGETS:
        dst=backup/file(path).name;shutil.copy2(file(path),dst);assert sha(dst)==PIN[path]
    for m,changes in edits:
        for n,field,v in changes:
            n.set_editor_property(field,u.LinearColor(*v) if field=='constant' else v)
        assert snap(m)==before[name(m)]
        for n,field,v in changes:
            a=n.get_editor_property(field)
            assert close(rgba(a),v) if field=='constant' else abs(a-v)<1e-5 if field=='r' else a==v
        E.recompile_material(m);assert snap(m)==before[name(m)]
    guard_hashes(PIN);guard_dirty(TARGETS,'presave')
    for m,changes in edits:assert pkg(m) in TARGETS and L.save_loaded_asset(m,False)
    guard_dirty(set(),'postsave');guard_hashes(set(PIN)-TARGETS)
    new={p:sha(file(p)) for p in TARGETS};assert all(new[p]!=PIN[p] for p in TARGETS)
    result=dict(version='RAVENWOOD_BS_SURFACE_POLISH_V2',old_hashes=PIN,new_hashes=new,protected_unmodified=sorted(set(PIN)-TARGETS),skin_tint_old=[.30,.155,.112],skin_tint_new=[.16,.088,.070],nail_tint_old=[.34,.181,.151],nail_tint_new=[.18,.103,.086],skin_normal=.62)
    (P/'AppliedReceipt.json').write_text(json.dumps(result,indent=2));u.log('RAVENWOOD_BS_SURFACE_POLISH applied=1 saved=2 exactGraph=1 protected=10 noGeometry=1')
else:u.log('RAVENWOOD_BS_SURFACE_READ_ONLY_READY')
