import unreal as u
from pathlib import Path
lib=u.EditorAssetLibrary
asset=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
root='/Game/Ravenwood/ForestFloor/Materials'
def node(m,t,x,y): return ed.create_material_expression(m,t,x,y)
def wire(a,o,b,i): assert ed.connect_material_expressions(a,o,b,i),(a,o,b,i)
def prop(n,p,o=''): assert ed.connect_material_property(n,o,p),p
def mat(key,instances,two=False):
    m=lib.load_asset(root+'/'+key) if lib.does_asset_exist(root+'/'+key) else asset.create_asset(key,root,u.Material,u.MaterialFactoryNew())
    assert m
    ed.delete_all_material_expressions(m)
    m.set_editor_property('used_with_instanced_static_meshes',instances)
    m.set_editor_property('two_sided',two)
    return m
def vec(m,c,x,y):
    n=node(m,u.MaterialExpressionConstant3Vector,x,y)
    n.set_editor_property('constant',u.LinearColor(*c,1));return n
def scalar(m,v,x,y):
    n=node(m,u.MaterialExpressionConstant,x,y);n.set_editor_property('r',v);return n
def tex(m,path,y,normal=False):
    n=node(m,u.MaterialExpressionTextureSample,-1300,y)
    t=lib.load_asset(path)
    assert t,path
    n.set_editor_property('texture',t)
    n.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    return n
def tint(m,t,c,y):
    n=node(m,u.MaterialExpressionMultiply,-825,y)
    wire(t,'RGB',n,'A');wire(vec(m,c,-1100,y+95),'',n,'B')
    return n
def save(m): assert lib.save_loaded_asset(m,False)
base='/Game/StarterContent/Textures/'
m=mat('M_Raven_WeatheredBank',True)
moss=tex(m,base+'T_ground_Moss_D',-720)
soil=tex(m,base+'T_Ground_Gravel_D',-360)
moss_rgb=tint(m,moss,(.63,.66,.42),-745)
soil_rgb=tint(m,soil,(.39,.245,.144),-370)
normal=tex(m,base+'T_Ground_Gravel_N',730,True)
n=node(m,u.MaterialExpressionPixelNormalWS,-1260,100)
dz=node(m,u.MaterialExpressionComponentMask,-1050,100)
dz.set_editor_property('r',False);dz.set_editor_property('g',False);dz.set_editor_property('b',True);dz.set_editor_property('a',False)
wire(n,'',dz,'Input')
d=node(m,u.MaterialExpressionSubtract,-830,90)
wire(scalar(m,.96,-1030,210),'',d,'A');wire(dz,'',d,'B')
slope=node(m,u.MaterialExpressionMultiply,-610,90)
wire(d,'',slope,'A');wire(scalar(m,3.55,-820,240),'',slope,'B')
grain=node(m,u.MaterialExpressionSubtract,-830,375)
wire(soil,'G',grain,'A');wire(scalar(m,.47,-1040,480),'',grain,'B')
mask=node(m,u.MaterialExpressionAdd,-410,150)
wire(slope,'',mask,'A');wire(grain,'',mask,'B')
sat=node(m,u.MaterialExpressionSaturate,-210,150);wire(mask,'',sat,'Input')
mix=node(m,u.MaterialExpressionLinearInterpolate,10,-440)
wire(moss_rgb,'',mix,'A');wire(soil_rgb,'',mix,'B');wire(sat,'',mix,'Alpha')
prop(mix,u.MaterialProperty.MP_BASE_COLOR)
prop(normal,u.MaterialProperty.MP_NORMAL,'RGB')
prop(scalar(m,.92,-170,370),u.MaterialProperty.MP_ROUGHNESS)
assert lib.save_loaded_asset(m,False)
bank=m
m=mat('M_Raven_DampRoots',True)
root_tex='/Game/Ravenwood/Textures/'
a=tex(m,root_tex+'T_Deadwood_Bark_BaseColor',-355)
b=tex(m,root_tex+'T_Deadwood_Bark_Normal',210,True)
prop(tint(m,a,(.47,.40,.35),-350),u.MaterialProperty.MP_BASE_COLOR)
prop(b,u.MaterialProperty.MP_NORMAL,'RGB')
prop(scalar(m,.94,-300,70),u.MaterialProperty.MP_ROUGHNESS)
save(m);root_material=m
for name,c in [('M_Raven_GrassFresh',(.105,.152,.036)),('M_Raven_GrassDry',(.156,.102,.033))]:
    m=mat(name,False,True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    v=node(m,u.MaterialExpressionVertexColor,-440,-85)
    col=node(m,u.MaterialExpressionMultiply,-220,-130)
    wire(v,'RGB',col,'A');wire(vec(m,c,-445,-240),'',col,'B')
    prop(col,u.MaterialProperty.MP_BASE_COLOR)
    subs=node(m,u.MaterialExpressionMultiply,-10,105)
    wire(col,'',subs,'A');wire(scalar(m,.41,-200,270),'',subs,'B')
    prop(subs,u.MaterialProperty.MP_SUBSURFACE_COLOR)
    prop(scalar(m,.73,-205,24),u.MaterialProperty.MP_ROUGHNESS)
    save(m)
for meshname in ('SM_Terrain_Pit_RootHollow','SM_Terrain_Pit_SlumpedBank','SM_Terrain_Ditch_Washout','SM_Terrain_Ditch_ErodedCurve'):
    mesh=lib.load_asset('/Game/Ravenwood/ForestFloor/Meshes/'+meshname)
    assert mesh,meshname
    swapped=0
    for i,slot in enumerate(mesh.get_editor_property('static_materials')):
        mi=mesh.get_material(i)
        if not mi: continue
        key=mi.get_name()
        if key in ['M_Floor_Moss','M_Floor_Humus','M_Floor_DampSoil','M_Floor_ClayBank','M_Raven_WeatheredBank']:
            mesh.set_material(i,bank);swapped+=1
        elif key in ('M_Bark_Deadwood','M_Floor_SplitWood','M_Raven_DampRoots'):
            mesh.set_material(i,root_material)
    assert swapped>=3,(meshname,swapped)
    assert lib.save_loaded_asset(mesh,False)
    u.log(f'RAVENWOOD_WEATHERED {meshname} blendSlots={swapped}')
u.log('RAVENWOOD_REFERENCE_MATERIALS_COMPLETE')

