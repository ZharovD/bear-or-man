import unreal as u
lib=u.EditorAssetLibrary
asset=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
root='/Game/Ravenwood/ForestFloor/Materials'
name='M_Forest_Ground_Blend'
m=lib.load_asset(root+'/'+name) if lib.does_asset_exist(root+'/'+name) else asset.create_asset(name,root,u.Material,u.MaterialFactoryNew())
assert m
ed.delete_all_material_expressions(m)
def n(cls,x,y): return ed.create_material_expression(m,cls,x,y)
def wire(src,p,dst,i): assert ed.connect_material_expressions(src,p,dst,i),(src,p,dst,i)
def tex(name,y,normal=False):
    a=n(u.MaterialExpressionTextureSample,-900,y)
    t=lib.load_asset('/Game/StarterContent/Textures/'+name)
    assert t,name
    a.set_editor_property('texture',t)
    a.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    return a
def tint(color,t,y):
    lit=n(u.MaterialExpressionConstant3Vector,-890,y+140);lit.set_editor_property('constant',u.LinearColor(*color,1))
    v=n(u.MaterialExpressionMultiply,-595,y)
    wire(t,'RGB',v,'A');wire(lit,'',v,'B')
    return v
v=n(u.MaterialExpressionVertexColor,-530,200)
a=tint((.67,.66,.43),tex('T_ground_Moss_D',-550),-550)
b=tint((.27,.155,.072),tex('T_Ground_Gravel_D',-190),-190)
mix=n(u.MaterialExpressionLinearInterpolate,-190,-340)
wire(a,'',mix,'A');wire(b,'',mix,'B');wire(v,'R',mix,'Alpha')
assert ed.connect_material_property(mix,'',u.MaterialProperty.MP_BASE_COLOR)
a=tex('T_Ground_Moss_N',350,True);b=tex('T_Ground_Gravel_N',580,True)
mix=n(u.MaterialExpressionLinearInterpolate,-170,400)
wire(a,'RGB',mix,'A');wire(b,'RGB',mix,'B');wire(v,'R',mix,'Alpha')
assert ed.connect_material_property(mix,'',u.MaterialProperty.MP_NORMAL)
r=n(u.MaterialExpressionConstant,-155,40);r.set_editor_property('r',.88)
assert ed.connect_material_property(r,'',u.MaterialProperty.MP_ROUGHNESS)
assert lib.save_loaded_asset(m,False)
u.log('RAVENWOOD_GROUND_BLEND_COMPLETE')

