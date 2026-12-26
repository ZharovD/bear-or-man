"""BU isolated original hand-skin microdetail. Default read-only graph/source preflight.
RAVENWOOD_BU_DETAIL_APPLY=1 authorizes exact two new textures + existing isolated skin material only.
No geometry, existing shared texture, nail/cloth, item/gameplay, source or global lighting change.
"""
import json,os,shutil,hashlib
from pathlib import Path
import unreal as u
P=Path(__file__).resolve().parent
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent
assert P==project/'Saved'/'BU_HandsDetail_Audit'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();MP=u.MaterialProperty
D='/Game/Ravenwood/ReferenceArt/HandsBS/'; T='/Game/Ravenwood/Enemies/SharedTextures/'
SKIN=D+'M_BS_HandSkin'; NAIL=D+'M_BS_HandNail'; NEW=D+'Detail/'
MESHES={D+'SM_BS_Hands_'+p for p in ('Flashlight','Pistol','Long','Heavy')}
NEWPATHS={NEW+'T_BU_HandSkin_Surface',NEW+'T_BU_HandSkin_NormalDX'}
PIN={
D+'M_BS_HandCloth':'0242c9f079a3d3207d2c2f38f391a2f9bc536c744b2a826f83b7a926099f145f',
NAIL:'e55ae86e168f0959ae2f52d473edef334932db8657c2fe170410b3fabc1c6c7a',
SKIN:'4bb83be7691ba905e0e0fdb92c1c510b1a9d0bfdeff20e0426bc29da778112a4',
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
    assert c==expected and not m,(label,c,m,expected);u.log(f'RAVENWOOD_BU_DIRTY phase={label} content={sorted(c)} maps={sorted(m)}')
guard_hashes(PIN);guard_dirty(set(),'preflight')
assert all(not L.does_asset_exist(p) and not file(p).exists() for p in NEWPATHS)
old_dir=project/'Saved'/'BS_Hands_Audit'/'SurfacePolish'
assert sha(old_dir/'AppliedReceipt.json')=='ad3176b5b737754262e4525f2ef2ec22e5f580de2986e4ada22b634ef152bea2'
assert sha(old_dir/'GraphPreflightDiagnosticV2.json')=='026f93324a67a423334e984bceb01b8cf282cb3e991917d52e554c844ad9d6c8'
old_receipt=json.loads((old_dir/'AppliedReceipt.json').read_text(encoding='utf-8'));assert old_receipt['old_hashes']|old_receipt['new_hashes']==PIN
old_diag=json.loads((old_dir/'GraphPreflightDiagnosticV2.json').read_text(encoding='utf-8'))
src=P/'Candidate';meta=json.loads((src/'BU_HandSkin_Manifest.json').read_text(encoding='utf-8'))
assert meta['version']=='RAVENWOOD_BU_HAND_SKIN_V1' and meta['size']==512 and meta['builder_sha256']==sha(P/'Build_BU_HandSkin_Detail.py')=='9cdcffb5ad39664ded6aca8253f0daf5b162fb39fde19933902b8b8a45037f5a'
EXPECTED_FILES={'T_BU_HandSkin_Surface.png':'ebed802f00ea5fe35eff91b21813e8252096e6888eabe9f08aa96949ca3122e7','T_BU_HandSkin_NormalDX.png':'488f99e3737ae1d2f2c8ec2441b4f27455e746efd47c12feb67b112974815850'}
assert meta['files']==EXPECTED_FILES and all(sha(src/f)==h for f,h in EXPECTED_FILES.items())
audit=meta['audit'];assert abs(audit['surface']['R']['mean']-131.15)<1 and abs(audit['surface']['G']['mean']-165.49)<1
assert min(audit['normal_mip_sd']['4'])>3 and all(r['ratio']<1.50 for r in audit['seams'].values())
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET,MP.MP_AMBIENT_OCCLUSION,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY)
name=lambda a:a.get_path_name() if a else None
pkg=lambda a:name(a).partition('.')[0] if a else None
rgba=lambda c:(c.r,c.g,c.b,c.a)
close=lambda a,b:len(a)==len(b) and all(abs(x-y)<1e-5 for x,y in zip(a,b))
def inputs(m,n):return list(E.get_inputs_for_material_expression(m,n))
def outs(n):return list(E.get_input_node_output_names_for_material_expression(n))
def pinrows(m,n):
    labels=list(E.get_material_expression_input_names(n));sources=inputs(m,n);outputs=outs(n);types=list(E.get_material_expression_input_types(n))
    assert len(labels)==len(sources)==len(outputs)==len(types)
    return [dict(index=i,pin=str(label),source=name(source),source_type=source.get_class().get_name() if source else None,upstream_output=str(output),pin_type=int(kind)) for i,(label,source,output,kind) in enumerate(zip(labels,sources,outputs,types))]
def graph_diag(m):
    return dict(material=name(m),roots=[dict(property=str(p),source=name(E.get_material_property_input_node(m,p)),output=str(E.get_material_property_input_node_output_name(m,p))) for p in props],
        nodes=[dict(name=name(n),type=n.get_class().get_name(),pins=pinrows(m,n)) for n in E.get_material_expressions(m)])
skin=L.load_asset(SKIN);assert isinstance(skin,u.Material) and skin.get_path_name()==SKIN+'.M_BS_HandSkin'
assert skin.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and skin.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_DEFAULT_LIT
assert not skin.get_editor_property('two_sided') and skin.get_editor_property('tangent_space_normal')
assert E.get_num_material_expressions(skin)==9 and len(E.get_material_expressions(skin))==9
assert {str(p) for p in L.find_package_referencers_for_asset(SKIN,False)}==MESHES
actual_graph=graph_diag(skin); expected_graph=[r for r in old_diag if r['material']==name(skin)]
# Emit the actual exact root and pin rows BEFORE the semantic comparison.
# Node enumeration order is not a material connection; compare full rows by
# unique node identity and root property, preserving and comparing every pin
# index/label/type/source/output (including disconnected optional pins).
(P/'GraphPreflightV2.json').write_text(json.dumps(actual_graph,indent=2))
u.log('RAVENWOOD_BU_GRAPH_V2 '+json.dumps(actual_graph))
def canonical_graph(g):
    ns=g['nodes'];rs=g['roots']
    assert len({n['name'] for n in ns})==len(ns) and len({r['property'] for r in rs})==len(rs)
    assert all([p['index'] for p in n['pins']]==list(range(len(n['pins']))) for n in ns)
    return dict(material=g['material'],nodes=sorted(ns,key=lambda n:n['name']),roots=sorted(rs,key=lambda r:r['property']))
assert len(expected_graph)==1 and canonical_graph(actual_graph)==canonical_graph(expected_graph[0]),('unexpected graph wiring vs proved BS graph',actual_graph,expected_graph)
u.log('RAVENWOOD_BU_GRAPH_V2_MATCH exactRootPinSemantics=1 priorGraphSHA='+sha(old_dir/'GraphPreflightDiagnosticV2.json'))
rs={p:E.get_material_property_input_node(skin,p) for p in props}
base,norm,rough,spec,metal=(rs[p] for p in (MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC))
assert all(rs[p] is None for p in props[5:])
def constant(n,value):assert isinstance(n,u.MaterialExpressionConstant) and abs(n.get_editor_property('r')-value)<1e-5
def custom(n,desc,code,ins,output):
    assert isinstance(n,u.MaterialExpressionCustom) and n.get_editor_property('description')==desc and n.get_editor_property('code')==code
    assert tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs'))==ins and n.get_editor_property('output_type')==output
F3=u.CustomMaterialOutputType.CMOT_FLOAT3;F1=u.CustomMaterialOutputType.CMOT_FLOAT1
custom(base,'BS subtle pigment','return Pigment * (0.68 + 0.56 * saturate(Tone));',('Pigment','Tone'),F3)
custom(rough,'BS matte range','return lerp(0.70,0.87,saturate(RoughTex));',('RoughTex',),F1)
custom(norm,'BS moderated detail normal','return normalize(float3(DetailNormal.xy * 0.62, DetailNormal.z));',('DetailNormal',),F3)
constant(spec,.12);constant(metal,0.)
pig,surf=inputs(skin,base); normaltex=inputs(skin,norm)[0]
assert isinstance(pig,u.MaterialExpressionConstant3Vector) and close(rgba(pig.get_editor_property('constant')),(.16,.088,.070,1.))
assert outs(base)==['RGB','R'] and inputs(skin,rough)==[surf] and outs(rough)==['G'] and outs(norm)==['RGB']
assert isinstance(surf,u.MaterialExpressionTextureSample) and pkg(surf.get_editor_property('texture'))==T+'T_RavenHumanV1_Skin_Surface' and surf.get_editor_property('sampler_type')==u.MaterialSamplerType.SAMPLERTYPE_MASKS
assert isinstance(normaltex,u.MaterialExpressionTextureSample) and pkg(normaltex.get_editor_property('texture'))==T+'T_RavenHumanV1_Skin_NormalDX' and normaltex.get_editor_property('sampler_type')==u.MaterialSamplerType.SAMPLERTYPE_NORMAL
def uvcheck(sample):
    rows=pinrows(skin,sample);actual=inputs(skin,sample)
    assert rows[0]['pin'].lower() in {'uvs','coordinates'} and isinstance(actual[0],u.MaterialExpressionTextureCoordinate) and all(x is None for x in actual[1:])
    assert sample.get_editor_property('mip_value_mode')==u.TextureMipValueMode.TMVM_NONE
    return actual[0]
uv=uvcheck(surf);assert uv==uvcheck(normaltex) and uv.get_editor_property('coordinate_index')==0 and close((uv.get_editor_property('u_tiling'),uv.get_editor_property('v_tiling')),(2.4,2.4))
assert not uv.get_editor_property('un_mirror_u') and not uv.get_editor_property('un_mirror_v')
assert {pkg(t) for t in E.get_material_used_textures(skin)}=={T+'T_RavenHumanV1_Skin_Surface',T+'T_RavenHumanV1_Skin_NormalDX'}
# Normalize precisely the allowed changes (two texture pointers, one custom
# existing code and that same sample's Base input output R -> RGB).
def snapshot():
    rows={}
    for n in E.get_material_expressions(skin):
        cls=n.get_class().get_name(); param=None; pins=pinrows(skin,n)
        if isinstance(n,u.MaterialExpressionConstant3Vector):param=rgba(n.get_editor_property('constant'))
        elif isinstance(n,u.MaterialExpressionConstant):param=n.get_editor_property('r')
        elif isinstance(n,u.MaterialExpressionCustom):
            param=('EDIT' if n==base else n.get_editor_property('code'),n.get_editor_property('description'),str(n.get_editor_property('output_type')),tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')))
            if n==base:
                assert len(pins)==2 and pins[1]['pin']=='Tone' and pins[1]['source']==name(surf)
                pins[1]['pin_type']='EDIT';pins[1]['upstream_output']='EDIT'
        elif isinstance(n,u.MaterialExpressionTextureSample):
            assert n in (surf,normaltex)
            param=('EDIT',str(n.get_editor_property('sampler_type')),str(n.get_editor_property('mip_value_mode')),str(n.get_editor_property('sampler_source')),n.get_editor_property('automatic_view_mip_bias'))
        elif isinstance(n,u.MaterialExpressionTextureCoordinate):param=(n.get_editor_property('u_tiling'),n.get_editor_property('v_tiling'),n.get_editor_property('coordinate_index'),n.get_editor_property('un_mirror_u'),n.get_editor_property('un_mirror_v'))
        else:raise AssertionError(cls)
        rows[name(n)]=(cls,param,pins)
    return rows,graph_diag(skin)['roots']
before=snapshot()
guard_dirty(set(),'exact_graph')
u.log('RAVENWOOD_BU_PREFLIGHT exactGraph=1 sharedUV0=1 refs=4 geometryProtected=4 oldAssets=12 newTextures=2 sourceToneMeanUnchanged=1')
if os.environ.get('RAVENWOOD_BU_DETAIL_APPLY')=='1':
    # V2 failed before any save in headless platform-size getters. Preserve
    # the exact old backup; never overwrite/delete it. Retry is permitted only
    # from a clean fresh process, identical original package hashes, two absent
    # targets and no successful application receipt.
    assert not (P/'AppliedReceipt.json').exists(),'already applied'
    guard_hashes(PIN);guard_dirty(set(),'retry_preflight')
    assert all(not L.does_asset_exist(p) and not file(p).exists() for p in NEWPATHS)
    backup=P/'OriginalPackage';dest=backup/file(SKIN).name
    if backup.exists():
        assert backup.is_dir() and sorted(x.name for x in backup.iterdir())==[dest.name] and dest.is_file() and sha(dest)==PIN[SKIN],('unexpected existing backup',backup)
        assert sha(file(SKIN))==sha(dest)==PIN[SKIN]
        u.log('RAVENWOOD_BU_BACKUP_RETRY exactOriginal=1 preserved=1 newTargetsAbsent=1')
    else:
        backup.mkdir();shutil.copy2(file(SKIN),dest);assert sha(dest)==PIN[SKIN]
    made={};dirty_expected=set();texture_actual={}
    for key in ('Surface','NormalDX'):
        n='T_BU_HandSkin_'+key;path=NEW+n
        task=u.AssetImportTask()
        for prop,val in dict(automated=True,save=False,replace_existing=False,filename=str(src/(n+'.png')),destination_path=NEW.rstrip('/'),destination_name=n,factory=u.TextureFactory()).items():task.set_editor_property(prop,val)
        A.import_asset_tasks([task]);assert {str(x).split('.')[0] for x in task.get_editor_property('imported_object_paths')}=={path}
        dirty_expected.add(path);guard_dirty(dirty_expected,'texture_imported_'+key)
        t=L.load_asset(path);assert isinstance(t,u.Texture2D) and t.get_path_name()==path+'.'+n
        expected_compression=u.TextureCompressionSettings.TC_NORMALMAP if key=='NormalDX' else u.TextureCompressionSettings.TC_MASKS
        # Texture compression can reset sRGB; set it first, then verify every
        # independent property from the actual fresh texture object.
        t.set_editor_property('compression_settings',expected_compression);t.set_editor_property('srgb',False)
        if key=='NormalDX':t.set_editor_property('flip_green_channel',False)
        # Proven actual BT UE5.9 commandlet path. UTexture2D asset-registry
        # Dimensions uses GetImportedSize() (Texture.Source logical size);
        # platform/GPU getters may be async or 32x32 placeholders in headless.
        fresh=u.AssetRegistryHelpers.create_asset_data(t)
        source_value=fresh.get_tag_value('Dimensions')
        if isinstance(source_value,tuple):source_value=source_value[1] if len(source_value)==2 and source_value[0] else None
        source_dimensions=str(source_value).strip().lower()
        platform={}
        for axis in ('x','y'):
            for method in ('get_size_'+axis,'blueprint_get_size_'+axis):
                getter=getattr(t,method,None)
                if callable(getter):
                    try:platform[method]=getter()
                    except Exception as exc:platform[method]=repr(exc)
                else:platform[method]='unavailable'
        srgb=t.get_editor_property('srgb');compression=t.get_editor_property('compression_settings')
        flip=t.get_editor_property('flip_green_channel') if key=='NormalDX' else None
        source_ok=source_dimensions=='512x512';srgb_ok=not srgb;compression_ok=compression==expected_compression;flip_ok=flip is False if key=='NormalDX' else True
        texture_actual[key]=dict(path=path,sourceDimensions=source_dimensions,sourceAPI='fresh_asset_data',sourceOK=source_ok,srgb=srgb,srgbOK=srgb_ok,compression=str(compression),compressionOK=compression_ok,flipGreen=flip,flipOK=flip_ok,platformDiagnostics=platform)
        u.log('RAVENWOOD_BU_TEXTURE_ACTUAL '+json.dumps(texture_actual[key]))
        assert source_ok and srgb_ok and compression_ok and flip_ok,texture_actual[key]
        made[key]=t;guard_dirty(dirty_expected,'texture_verified_'+key)
    surf.set_editor_property('texture',made['Surface']);normaltex.set_editor_property('texture',made['NormalDX'])
    assert E.connect_material_expressions(surf,'RGB',base,'Tone')
    code='float Warm = clamp((Tone.b - 0.5) * 2.0, -1.0, 1.0); float3 Hue = float3(1.0 + 0.055*Warm, 1.0 - 0.018*Warm, 1.0 - 0.040*Warm); return Pigment * (0.68 + 0.56 * saturate(Tone.r)) * Hue;'
    base.set_editor_property('code',code)
    assert outs(base)==['RGB','RGB'] and inputs(skin,base)==[pig,surf] and base.get_editor_property('code')==code
    assert surf.get_editor_property('texture')==made['Surface'] and normaltex.get_editor_property('texture')==made['NormalDX']
    assert snapshot()==before
    E.recompile_material(skin)
    assert snapshot()==before and {pkg(t) for t in E.get_material_used_textures(skin)}==NEWPATHS
    guard_hashes(PIN);dirty_expected.add(SKIN);guard_dirty(dirty_expected,'presave')
    assert all(not file(p).exists() for p in NEWPATHS)
    for t in (made['Surface'],made['NormalDX'],skin):assert L.save_loaded_asset(t,False),pkg(t)
    guard_dirty(set(),'postsave');guard_hashes(set(PIN)-{SKIN})
    new={p:sha(file(p)) for p in NEWPATHS|{SKIN}};assert new[SKIN]!=PIN[SKIN]
    receipt=dict(version=meta['version'],source_manifest_sha256=sha(src/'BU_HandSkin_Manifest.json'),old_hashes=PIN,new_hashes=new,protected_unmodified=sorted(set(PIN)-{SKIN}),source_stats=audit,actual_texture_validation=texture_actual,exact_graph_except_uv_compatible_texture_detail=True)
    (P/'AppliedReceipt.json').write_text(json.dumps(receipt,indent=2));u.log('RAVENWOOD_BU_DETAIL_APPLIED exactTargets=3 protectedOld=11 sameGeometry=1 sameTextureSampleCount=2 sharedOldMapsUnchanged=1')
else:u.log('RAVENWOOD_BU_READ_ONLY_READY')
