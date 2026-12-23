import unreal as u
folder='/Game/Ravenwood/ForestFloor/Materials'
name='M_Raven_ShallowWater'
path=folder+'/'+name
lib=u.EditorAssetLibrary
asset=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
m=lib.load_asset(path) if lib.does_asset_exist(path) else asset.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
assert m,path
ed.delete_all_material_expressions(m)
m.set_editor_property('two_sided',True)
def node(kind,x,y):
    return ed.create_material_expression(m,kind,x,y)
def wire(a,o,b,n):
    assert ed.connect_material_expressions(a,o,b,n),n
def prop(a,p,o=''):
    assert ed.connect_material_property(a,o,p),p
def rgb(v,x,y):
    a=node(u.MaterialExpressionConstant3Vector,x,y)
    a.set_editor_property('constant',u.LinearColor(*v,1.0))
    return a
def f(v,x,y):
    a=node(u.MaterialExpressionConstant,x,y);a.set_editor_property('r',v);return a
uv=node(u.MaterialExpressionTextureCoordinate,-1500,-470)
uv.set_editor_property('u_tiling',2.4);uv.set_editor_property('v_tiling',4.6)
pan=node(u.MaterialExpressionPanner,-1290,-470)
pan.set_editor_property('speed_x',.018);pan.set_editor_property('speed_y',.009)
wire(uv,'',pan,'Coordinate')
normal=node(u.MaterialExpressionTextureSample,-1030,-470)
normal.set_editor_property('texture',lib.load_asset('/Game/StarterContent/Textures/T_Water_N'))
normal.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
wire(pan,'',normal,'Coordinates')
normalmix=node(u.MaterialExpressionLinearInterpolate,-740,-470)
wire(rgb((0,0,1),-1020,-230),'',normalmix,'A');wire(normal,'RGB',normalmix,'B')
wire(f(.31,-1020,-110),'',normalmix,'Alpha')
prop(normalmix,u.MaterialProperty.MP_NORMAL)
fresnel=node(u.MaterialExpressionFresnel,-1030,210)
wire(f(2.1,-1280,160),'',fresnel,'ExponentIn')
wire(f(.03,-1280,290),'',fresnel,'BaseReflectFractionIn')
tint=node(u.MaterialExpressionLinearInterpolate,-740,30)
wire(rgb((.010,.018,.020),-1020,-15),'',tint,'A')
wire(rgb((.049,.082,.091),-1020,80),'',tint,'B')
wire(fresnel,'',tint,'Alpha')
prop(tint,u.MaterialProperty.MP_BASE_COLOR)
prop(f(.29,-440,115),u.MaterialProperty.MP_ROUGHNESS)
prop(f(.50,-440,215),u.MaterialProperty.MP_SPECULAR)
prop(f(.05,-440,315),u.MaterialProperty.MP_METALLIC)
ed.recompile_material(m)
assert lib.save_loaded_asset(m,False)
u.log('RAVENWOOD_WATER_MATERIAL_SAVED')
