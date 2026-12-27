"""CM: subdued wet woodland photogrammetry log, base-color only.
Preserve unique scanned mesh, three existing PBR textures, roughness/normal/spec and all geometry/collision.
Read-only by default; CM_APPLY=1 only after current asset backup and render-enabled preflight.
"""
import os, unreal as u
from pathlib import Path
import hashlib
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;P=u.MaterialProperty
MAT='/Game/Ravenwood/ScanProps/Materials/M_Scan_Fallen'
MESH='/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fallen_01'
CONTENT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
def pkg(o):return o.get_path_name().partition('.')[0] if o else None
def file(p):return CONTENT/(p[6:]+'.uasset')
def sha(p):return hashlib.sha256(file(p).read_bytes()).hexdigest()
assert sha(MAT)=='0aed540929c4197516a9ff9e877f133a109293c817f0cf3739dca6a220b7ada6'
assert sha(MESH)=='2605047e75f4a15ea03845fbe1e1d3173057874f0a23877427579485a0a0a306'
m=L.load_asset(MAT); mesh=L.load_asset(MESH); assert isinstance(m,u.Material) and isinstance(mesh,u.StaticMesh)
assert len(mesh.get_editor_property('static_materials'))==1 and pkg(mesh.get_material(0))==MAT
refs=set(str(x) for x in L.find_package_referencers_for_asset(MAT,False))
assert refs=={MESH},refs
tex=set(pkg(x) for x in E.get_material_used_textures(m))
assert tex=={'/Game/Ravenwood/ScanProps/Textures/T_Fallen_Normal','/Game/Ravenwood/ScanProps/Textures/T_Fallen_Color','/Game/Ravenwood/ScanProps/Textures/T_Fallen_RoughMask'},tex
base=E.get_material_property_input_node(m,P.MP_BASE_COLOR); normal=E.get_material_property_input_node(m,P.MP_NORMAL);rough=E.get_material_property_input_node(m,P.MP_ROUGHNESS);spec=E.get_material_property_input_node(m,P.MP_SPECULAR)
assert isinstance(base,u.MaterialExpressionMultiply) and isinstance(normal,u.MaterialExpressionTextureSample) and isinstance(rough,u.MaterialExpressionClamp) and isinstance(spec,u.MaterialExpressionConstant)
assert E.get_material_property_input_node(m,P.MP_WORLD_POSITION_OFFSET) is None and E.get_material_property_input_node(m,P.MP_EMISSIVE_COLOR) is None
protected={p:sha(p) for p in tex|{MESH}}
u.log(f'RAVENWOOD_CM_PREFLIGHT refs=1 mesh={MESH} slots=1 textures=3 base=Multiply normal=TextureSample rough=Clamp spec=Constant lod0tris={mesh.get_num_triangles(0)}')
if os.environ.get('CM_APPLY')!='1':
    u.log('RAVENWOOD_CM_READ_ONLY no changes')
else:
    node=E.create_material_expression(m,u.MaterialExpressionCustom,240,240)
    node.set_editor_property('description','RAVENWOOD_CM_DAMP_SCANNED_LOG_V1')
    node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    pin=u.CustomInput();pin.set_editor_property('input_name','OldColor');node.set_editor_property('inputs',[pin])
    node.set_editor_property('code',"""
    // Wet aged bark: keep the measured texture relief and pale lichen variation,
    // reduce the conspicuous golden appearance under the night flashlight.
    float3 C=max(OldColor,0.0);
    float L=dot(C,float3(0.2126,0.7152,0.0722));
    float Pale=smoothstep(0.12,0.52,L);
    float3 Subdued=lerp(L.xxx,C,0.70);
    return Subdued*lerp(0.54,0.70,Pale)*float3(0.98,1.00,0.97);
    """)
    assert E.connect_material_expressions(base,'',node,'OldColor')
    assert E.connect_material_property(node,'',P.MP_BASE_COLOR)
    E.recompile_material(m)
    assert E.get_material_property_input_node(m,P.MP_BASE_COLOR)==node
    assert E.get_material_property_input_node(m,P.MP_NORMAL)==normal and E.get_material_property_input_node(m,P.MP_ROUGHNESS)==rough and E.get_material_property_input_node(m,P.MP_SPECULAR)==spec
    assert set(pkg(x) for x in E.get_material_used_textures(m))==tex
    assert L.save_loaded_asset(m,False)
    assert all(sha(p)==h for p,h in protected.items())
    u.log('RAVENWOOD_CM_APPLIED existing scanned texture, subdued base color only; mesh and three texture hashes unchanged')
