"""Build ONE isolated, opaque rootplate-soil material, reusing existing photo scans.
Do not modify/reimport an existing mesh, collision, shared material or texture.
Full editor renderer required (-ExecutePythonScript, no -NullRHI).
The runtime component override is a separate opt-in C++ stage.
"""
import unreal as u
from pathlib import Path
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
root='/Game/Ravenwood'
mesh_path=root+'/ForestFloor/Meshes/SM_Fallen_Spruce_Rootplate'
dest=root+'/ReferenceArt/DeadSnags'
name='M_Raven_Windthrow_RootSoil'
target=dest+'/'+name
assert not lib.does_asset_exist(target),'Candidate exists; inspect before retry.'
# Verify actual existing rootplate collider & slots, but never edit/save it.
mesh=lib.load_asset(mesh_path)
assert isinstance(mesh,u.StaticMesh)
assert mesh.get_num_triangles(0)==5245,'Unexpected production rootplate geometry; stop.'
body=mesh.get_editor_property('body_setup')
assert body and body.get_editor_property('collision_trace_flag')==u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
assert mesh.get_editor_property('lod_for_collision')==0
b=mesh.get_bounds()
extent=[b.box_extent.x,b.box_extent.y,b.box_extent.z]
assert all(abs(x-y)<2.5 for x,y in zip(sorted(extent[:2]),sorted([375.6,139.8]))) and abs(extent[2]-106.3)<2.5,(extent,b)
slots=[(i,x.get_editor_property('material_interface').get_name(),str(x.get_editor_property('imported_material_slot_name')))
       for i,x in enumerate(mesh.get_editor_property('static_materials'))]
soils=[i for i,n,tag in slots if n=='M_Floor_DampSoil' and 'loam' in tag.lower()]
assert len(soils)==1 and len(slots)==5,(slots,soils)
# Read source textures, don't change import settings.
base=root+'/PhotoscanTextures/T_Scan_forest_leaves_02'
tx={k:lib.load_asset(base+v) for k,v in [('Color','_diffuse'),('Normal','_nor_dx'),('Rough','_rough')]}
assert all(isinstance(t,u.Texture2D) for t in tx.values())
assert tx['Color'].get_editor_property('srgb')
assert not tx['Normal'].get_editor_property('srgb') and not tx['Rough'].get_editor_property('srgb')
assert tx['Normal'].get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_NORMALMAP
# This specific photo already has real fine roots, leaf litter, patches of moss
# and irregular cracks. Use it rather than drawing an artificial crack pattern.
funcdir='/Engine/Functions/Engine_MaterialFunctions01/Texturing/'
wf=lib.load_asset(funcdir+'WorldAlignedTexture')
wn=lib.load_asset(funcdir+'WorldAlignedNormal')
assert wf and wn
for api in ('create_material_function_call','get_material_function_inputs','get_material_function_outputs','get_material_expression_input_names','get_material_expression_output_names'):
    assert callable(getattr(ed,api,None)),api
def key(s):return ''.join(c for c in str(s).lower() if c.isalnum())
def inspect(func,normal=False):
    ins={key(p.get_editor_property('name')):str(p.get_editor_property('name')) for p in ed.get_material_function_inputs(func)}
    outs={key(p.get_editor_property('name')):(str(p.get_editor_property('name')),str(p.get_editor_property('description'))) for p in ed.get_material_function_outputs(func)}
    assert 'textureobject' in ins and 'texturesize' in ins,(func,ins,outs)
    # 2026-12-26 actual read-only graph inspection of this shipped UE5.9 asset:
    # XYZ Texture -> StaticSwitch_0, WorldSpace (false -> World-to-Tangent
    # Transform_1, true -> StaticSwitch_10). High-quality true -> function output
    # named World Space Normals XYZ. Both booleans are explicitly wired below.
    assert 'xyztexture' in outs,(func,outs)
    if normal:
        assert 'worldspace' in ins and 'usehighqualitynormals' in ins,(func,ins,outs)
    out=outs['xyztexture'][0]
    u.log(f'RAVENWOOD_WINDTHROW_FUNCTION {func.get_name()} inputs={ins} outputs={outs} selected={out}')
    return ins,out
wf_pins,wf_out=inspect(wf)
# Explicit world-space output; do not silently wire ambiguous tangent output.
wn_pins,wn_out=inspect(wn,True)
m=tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew());assert isinstance(m,u.Material)
m.set_editor_property('used_with_instanced_static_meshes',True)
m.set_editor_property('two_sided',False)
m.set_editor_property('tangent_space_normal',False)
m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
def node(t,x,y):
    n=ed.create_material_expression(m,t,x,y);assert n,t
    return n
def wire(a,o,b,i):assert ed.connect_material_expressions(a,o,b,i),(a,o,b,i)
def prop(n,p,o=''):assert ed.connect_material_property(n,o,p),p
def vector(c,x,y):
    n=node(u.MaterialExpressionConstant3Vector,x,y);n.set_editor_property('constant',u.LinearColor(*c,1));return n
def scalar(c,x,y):
    n=node(u.MaterialExpressionConstant,x,y);n.set_editor_property('r',c);return n
# Static existing logs never move. World triplanar projection at 135 cm avoids the
# original rootball's planar UV stretch (15.26% of soil area), no mesh modification.
size=vector((135.0,135.0,135.0),-1750,-1000)
def tri(kind,y):
    texture=node(u.MaterialExpressionTextureObject,-1550,y)
    texture.set_editor_property('texture',tx[kind])
    texture.set_editor_property('sampler_type',{'Color':u.MaterialSamplerType.SAMPLERTYPE_COLOR,'Normal':u.MaterialSamplerType.SAMPLERTYPE_NORMAL,'Rough':u.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind])
    func,pins,out=(wn,wn_pins,wn_out) if kind=='Normal' else (wf,wf_pins,wf_out)
    call=ed.create_material_function_call(m,func,-1150,y)
    assert call
    wire(texture,'',call,pins['textureobject'])
    wire(size,'',call,pins['texturesize'])
    if kind=='Normal':
        space=node(u.MaterialExpressionStaticBool,-1550,y+150)
        space.set_editor_property('value',True)
        assert space.get_editor_property('value')
        wire(space,'',call,pins['worldspace'])
        wire(space,'',call,pins['usehighqualitynormals'])
    return call,out
color,co=tri('Color',-650)
normal,no=tri('Normal',-80)
rough,ro=tri('Rough',620)
color_tint=node(u.MaterialExpressionMultiply,-650,-660)
wire(color,co,color_tint,'A');wire(vector((.68,.64,.56),-1000,-1000),'',color_tint,'B')
prop(color_tint,u.MaterialProperty.MP_BASE_COLOR)
# WorldAlignedNormal correctly projects and reorients normal map across 3 axes.
# Keep world-space normal (material tangent_space_normal=False).
prop(normal,u.MaterialProperty.MP_NORMAL,no)
red=node(u.MaterialExpressionComponentMask,-650,620)
for k in ('r','g','b','a'):red.set_editor_property(k,k=='r')
wire(rough,ro,red,'Input')
scale=node(u.MaterialExpressionMultiply,-400,620);wire(red,'',scale,'A');wire(scalar(.32,-650,760),'',scale,'B')
offset=node(u.MaterialExpressionAdd,-170,620);wire(scale,'',offset,'A');wire(scalar(.60,-400,790),'',offset,'B')
prop(offset,u.MaterialProperty.MP_ROUGHNESS)
prop(scalar(.18,-170,820),u.MaterialProperty.MP_SPECULAR)
# No WPO, opacity mask, pixel depth offset, parallax or new geometry.
for mp in (u.MaterialProperty.MP_WORLD_POSITION_OFFSET,u.MaterialProperty.MP_OPACITY_MASK,u.MaterialProperty.MP_PIXEL_DEPTH_OFFSET):
    assert ed.get_material_property_input_node(m,mp) is None,(mp,'unexpected position/mask change')
ed.recompile_material(m)
# Graph validation before isolated save. Check the actual shader compile logs at launch.
assert ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)==color_tint
assert ed.get_material_property_input_node(m,u.MaterialProperty.MP_NORMAL)==normal
assert ed.get_material_property_input_node(m,u.MaterialProperty.MP_ROUGHNESS)==offset
assert lib.save_loaded_asset(m,False),target
assert [(i,x.get_editor_property('material_interface').get_name(),str(x.get_editor_property('imported_material_slot_name')))
        for i,x in enumerate(mesh.get_editor_property('static_materials'))]==slots
assert mesh.get_num_triangles(0)==5245 and body.get_editor_property('collision_trace_flag')==u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
u.log(f'RAVENWOOD_WINDTHROW_MATERIAL_READY mesh=original triangles=5245 extent={extent} soilSlot={soils[0]} source={slots[soils[0]][1]} material={target} worldProjectionCm=135 normal=explicitWorldHQ collisionLOD=0')
