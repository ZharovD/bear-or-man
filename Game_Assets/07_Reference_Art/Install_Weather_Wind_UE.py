"""Install episodic, coherent forest wind; retain all surface and grass-contact graphs.

Run in UE5.9 editor Python. For a graph-only commandlet use
RAVENWOOD_WIND_GRAPH_ONLY=1 (requires later rendering/shader QA).
RAVENWOOD_WIND_MPC_ONLY=1 creates only the collection, after material preflight.
Idempotent: accept exact known old/new WPOs; refuse unknown graphs/referencers.
"""
import os
import unreal as u

L = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
P = u.MaterialProperty
ROOT = '/Game/Ravenwood'
FLOOR = ROOT + '/ForestFloor'
MPC_PATH = ROOT + '/Materials/MPC_RavenWind'
MPC_PARAM = 'RavenWind'
GRASS_TAG = 'RAVENWOOD_WIND_BODY_V2'
MARK = 'RAVENWOOD_WEATHER_WIND_V1'
DEFAULT = (0.89442719, 0.44721360, 0.06, 1.0)
GRAPH_ONLY = os.environ.get('RAVENWOOD_WIND_GRAPH_ONLY') == '1'
MPC_ONLY = os.environ.get('RAVENWOOD_WIND_MPC_ONLY') == '1'
WPO = P.MP_WORLD_POSITION_OFFSET
SURFACE = (P.MP_BASE_COLOR, P.MP_NORMAL, P.MP_ROUGHNESS, P.MP_SPECULAR,
           P.MP_SUBSURFACE_COLOR, P.MP_OPACITY_MASK, P.MP_OPACITY,
           P.MP_METALLIC, P.MP_AMBIENT_OCCLUSION, P.MP_EMISSIVE_COLOR)

OLD_GRASS = """
float H = saturate(BladeUV.y);
float Weight = H * H;
float2 X = World.xy;
float Gust = 0.62 + 0.38 * sin(dot(X, float2(0.00155, 0.00072)) - Seconds * 0.68);
float Bend = Gust * (4.8 + 4.0 * sin(dot(X, float2(0.0032, 0.0017)) - Seconds * 1.65));
float Flutter = 1.9 * sin(dot(X, float2(-0.0065, 0.0092)) - Seconds * 3.1 + H * 1.4);
float3 Wind = float3(Bend * 0.89 - Flutter * 0.45, Bend * 0.45 + Flutter * 0.89, -0.07 * Bend);
float2 Away = X - Player.xy;
float DistanceSquared = dot(Away, Away);
float Radial = 1.0 - smoothstep(484.0, 10000.0, DistanceSquared);
float Vertical = 1.0 - smoothstep(120.0, 210.0, abs(World.z - Player.z));
float Contact = Radial * Vertical;
float2 Direction = Away * rsqrt(max(DistanceSquared, 16.0));
float3 Push = float3(Direction * 32.0, -11.0) * Contact;
return Weight * (Wind * (1.0 - 0.65 * Contact) + Push);
"""

# Preserve the old computation itself, including all contact/weight code, for
# -RavenLegacyWeatherWind (Weather.w=0). Only Wind is replaced when enabled.
NEW_GRASS = OLD_GRASS.replace(
    'float2 Away = X - Player.xy;',
    """// RAVENWOOD_WEATHER_WIND_V1
if (Weather.w >= 0.5)
{
    float2 Dir = Weather.xy;
    float2 Cross = float2(-Dir.y, Dir.x);
    float Strength = saturate(Weather.z);
    Wind = Strength * float3(Dir * Bend + Cross * Flutter, -0.07 * Bend);
}
float2 Away = X - Player.xy;""")

# Same world-space phase, direction and strength as grass. Shrub membrane and
# twig materials deliberately share identical math at identical positions,
# avoiding leaves pulling away from their stems. Instance-local Z anchors base.
def foliage_code(height, amplitude, drop):
    return """
// RAVENWOOD_WEATHER_WIND_V1
if (Weather.w < 0.5) return float3(0,0,0);
float H = saturate((Local.z - 2.0) / HEIGHT);
float Weight = H * H;
float2 X = World.xy;
float Gust = 0.62 + 0.38 * sin(dot(X, float2(0.00155, 0.00072)) - Seconds * 0.68);
float Bend = Gust * (0.54545 + 0.45455 * sin(dot(X, float2(0.0032, 0.0017)) - Seconds * 1.65));
float Flutter = 0.21591 * sin(dot(X, float2(-0.0065, 0.0092)) - Seconds * 3.1 + H * 1.4);
float2 Dir = Weather.xy;
float2 Cross = float2(-Dir.y, Dir.x);
float Scale = AMP * saturate(Weather.z) * Weight;
return Scale * float3(Dir * Bend + Cross * Flutter, -DROP * Bend);
""".replace('HEIGHT', str(height)).replace('AMP', str(amplitude)).replace('DROP', str(drop))

SHRUB_CODE = foliage_code(120.0, 7.0, 0.05)
FERN_CODE = foliage_code(60.0, 5.0, 0.05)
NEEDLE_CODE = foliage_code(600.0, 2.6, 0.02)

def check(ok, msg):
    if not ok:
        raise RuntimeError('RAVENWOOD_WEATHER_WIND_PREFLIGHT: ' + str(msg))

def norm(code):
    return '\n'.join(line.strip() for line in str(code).splitlines() if line.strip())

def tag(node):
    return str(node.get_editor_property('description')) if isinstance(node, u.MaterialExpressionCustom) else ''

def pins(node):
    return [str(pin.get_editor_property('input_name')) for pin in node.get_editor_property('inputs')]

def node(mat, cls, x, y):
    result = E.create_material_expression(mat, cls, x, y)
    check(result is not None, (mat.get_name(), cls))
    return result

def wire(src, dst, name):
    check(E.connect_material_expressions(src, '', dst, name), (src.get_name(), dst.get_name(), name))

def custom_inputs(names):
    result = []
    for name in names:
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        result.append(pin)
    return result

def surface(mat):
    result = {}
    for prop in SURFACE:
        src = E.get_material_property_input_node(mat, prop)
        result[prop] = (src, E.get_material_property_input_node_output_name(mat, prop) if src is not None else None)
    return result

def load_material(path, require_instancing=True):
    material = L.load_asset(path)
    check(isinstance(material, u.Material), path)
    if require_instancing:
        check(material.get_editor_property('used_with_instanced_static_meshes'), (path, 'instancing usage disabled'))
    return material

def refs_for(path, allowed, require=True, root_bounds=False):
    refs = {str(x) for x in L.find_package_referencers_for_asset(path, True)}
    check((bool(refs) or not require) and refs <= allowed, (path, 'unexpected material referencers', sorted(refs), sorted(refs - allowed)))
    for ref in sorted(refs):
        mesh = L.load_asset(ref)
        check(isinstance(mesh, u.StaticMesh), (path, ref, 'not a StaticMesh'))
        matches = [slot for slot in mesh.get_editor_property('static_materials')
                   if slot.get_editor_property('material_interface') is not None
                   and slot.get_editor_property('material_interface').get_path_name().split('.')[0] == path]
        check(matches, (path, ref, 'not assigned to a mesh slot'))
        if root_bounds:
            bounds = mesh.get_bounds()
            z0 = bounds.origin.z - bounds.box_extent.z
            check(-20.0 <= z0 <= 20.0, (ref, 'unexpected root Z', z0))
    u.log('RAVENWOOD_WEATHER_WIND_REFS '+path+' '+str(sorted(refs)))
    return refs

SHRUB_REFS = {FLOOR + '/Meshes/' + x for x in
              ('SM_Understory_Hazel', 'SM_Understory_Bramble', 'SM_Understory_Broadleaf')}
FERN_REFS = {ROOT + '/ScanProps/Meshes/SM_Scan_Fern_%02d' % i for i in range(1,5)}
TREES = ('SM_Raven_Pine_01','SM_Raven_Pine_02','SM_Shade_Spruce_01','SM_Shade_Spruce_02','SM_Shade_Fir_01')
NEEDLE_REFS = {ROOT+'/Meshes/'+x for x in TREES}
NEEDLE_REFS |= {ROOT+'/ReferenceArt/'+folder+'/'+tree+'_Canopy'
                for folder in ('Canopies','CanopiesLOD') for tree in TREES}
NEEDLE_REFS |= {ROOT+'/ReferenceArt/'+folder+'/'+tree+'_Canopy_BranchStudy'
                for folder in ('CanopyAsymmetricSources','CanopyBranchSources')
                for tree in ('SM_Raven_Pine_01','SM_Shade_Spruce_01')}
NEEDLE_REFS.add(ROOT+'/ReferenceArt/CanopyAsymmetricSources/SM_Shade_Spruce_02_Canopy_Drooping')
# Existing old spruce deadfall can carry actual foliage; this allowlist is for
# needle materials only, never the deadfall's bark/wood or shared tree bark.
NEEDLE_REFS.add(FLOOR+'/Meshes/SM_Fallen_Spruce_Rootplate')

def inspect_collection():
    if not L.does_asset_exist(MPC_PATH):
        return None
    collection = L.load_asset(MPC_PATH)
    check(isinstance(collection,u.MaterialParameterCollection), MPC_PATH)
    check(not list(collection.get_editor_property('scalar_parameters')), (MPC_PATH, 'unexpected scalars'))
    vectors = list(collection.get_editor_property('vector_parameters'))
    check(len(vectors)==1 and str(vectors[0].get_editor_property('parameter_name'))==MPC_PARAM,
          (MPC_PATH, 'unexpected vectors'))
    value = vectors[0].get_editor_property('default_value')
    check(all(abs(a-b)<0.0001 for a,b in zip((value.r,value.g,value.b,value.a), DEFAULT)),
          (MPC_PATH,'unexpected default',value))
    return collection

def make_collection():
    collection = u.AssetToolsHelpers.get_asset_tools().create_asset(
        'MPC_RavenWind', ROOT+'/Materials', u.MaterialParameterCollection,
        u.MaterialParameterCollectionFactoryNew())
    check(isinstance(collection,u.MaterialParameterCollection), MPC_PATH)
    parameter = u.CollectionVectorParameter()
    parameter.set_editor_property('parameter_name', MPC_PARAM)
    parameter.set_editor_property('default_value', u.LinearColor(*DEFAULT))
    collection.set_editor_property('vector_parameters', [parameter])
    check(inspect_collection() == collection, 'collection schema validation failed')
    u.log('RAVENWOOD_WEATHER_WIND_MPC_CREATED '+MPC_PATH)
    return collection

def inspect_collection_link(mat, custom, collection):
    inputs = list(E.get_inputs_for_material_expression(mat, custom))
    check(len(inputs)==len(pins(custom)) and all(inputs), (mat.get_name(), 'unconnected WPO input'))
    linked = inputs[-1]
    check(collection is not None and isinstance(linked,u.MaterialExpressionCollectionParameter)
          and linked.get_editor_property('collection') == collection
          and str(linked.get_editor_property('parameter_name')) == MPC_PARAM,
          (mat.get_name(), 'bad weather collection link'))
    return inputs

def preflight(collection):
    plans = []
    for suffix in ('Fresh','Dry'):
        path = FLOOR+'/Materials/M_Raven_Grass'+suffix
        mat = load_material(path, require_instancing=False)
        root = E.get_material_property_input_node(mat,WPO)
        props = surface(mat)
        check(tag(root)==GRASS_TAG, (path,'unexpected WPO tag',tag(root)))
        check(tag(props[P.MP_BASE_COLOR][0])=='RAVENWOOD_GRASS_LEAF_DETAIL_V1',
              (path,'unexpected base'))
        check(tag(props[P.MP_NORMAL][0])=='RAVENWOOD_GRASS_FOLDED_NORMAL_V1',
              (path,'unexpected normal'))
        old = norm(root.get_editor_property('code'))
        if old == norm(NEW_GRASS):
            check(pins(root)==['BladeUV','World','Seconds','Player','Weather'], path)
            inspect_collection_link(mat,root,collection)
            state = 'ready'
        else:
            check(old == norm(OLD_GRASS), (path,'unknown grass WPO code'))
            check(pins(root)==['BladeUV','World','Seconds','Player'], (path,'unexpected WPO pins'))
            state = 'edit'
        original = list(E.get_inputs_for_material_expression(mat,root))
        check(len(original)==len(pins(root)) and all(original), (path,'missing grass WPO sources'))
        check(isinstance(original[0],u.MaterialExpressionTextureCoordinate) and
              isinstance(original[1],u.MaterialExpressionWorldPosition) and
              isinstance(original[2],u.MaterialExpressionTime) and
              isinstance(original[3],u.MaterialExpressionVectorParameter) and
              str(original[3].get_editor_property('parameter_name'))=='RavenPlayerPosition', (path,'unexpected grass sources'))
        check(original[1].get_editor_property('world_position_shader_offset')==
              u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS, (path,'recursive WPO world input'))
        plans.append((mat,root,props,'grass',NEW_GRASS,state,original[:4]))

    foliage = [(FLOOR+'/Materials/M_Floor_Leaf_'+suffix, SHRUB_REFS, SHRUB_CODE,'shrub_leaf',True)
               for suffix in ('autumn','forest','lime','shade')]
    foliage.append((FLOOR+'/Materials/M_Floor_ShrubTwigs',SHRUB_REFS,SHRUB_CODE,'shrub_twigs',True))
    foliage.append((ROOT+'/ScanProps/Materials/M_Scan_Fern',FERN_REFS,FERN_CODE,'fern',True))
    foliage += [(ROOT+'/Materials/M_Needles_'+suffix, NEEDLE_REFS, NEEDLE_CODE,'needles',False)
                for suffix in ('Pine','Spruce','Fir')]
    for path,allowed,code,kind,root_bounds in foliage:
        mat = load_material(path)
        refs_for(path,allowed,root_bounds=root_bounds)
        props = surface(mat)
        check(props[P.MP_BASE_COLOR][0] is not None, (path,'missing base'))
        if kind == 'shrub_leaf':
            check(tag(props[P.MP_BASE_COLOR][0])=='RAVENWOOD_SHRUB_LEAF_DETAIL_V1' and
                  tag(props[P.MP_NORMAL][0])=='RAVENWOOD_SHRUB_VEIN_NORMAL_V1', (path,'unexpected shrub surface'))
        if kind == 'fern':
            check(mat.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE
                  and props[P.MP_OPACITY_MASK][0] is not None, (path,'unexpected fern graph'))
        root = E.get_material_property_input_node(mat,WPO)
        if root is None:
            state = 'edit'
        else:
            check(tag(root)==MARK and norm(root.get_editor_property('code'))==norm(code)
                  and pins(root)==['World','Local','Seconds','Weather'], (path,'unknown existing WPO'))
            inspect_collection_link(mat,root,collection)
            state = 'ready'
        plans.append((mat,root,props,kind,code,state,[]))
    for mat,_,_,kind,_,state,_ in plans:
        u.log('RAVENWOOD_WEATHER_WIND_PRE '+mat.get_name()+' '+kind+' '+state)
    return plans

def collection_node(mat, collection):
    expr = node(mat,u.MaterialExpressionCollectionParameter,-1040,825)
    expr.set_editor_property('collection',collection)
    expr.set_editor_property('parameter_name',MPC_PARAM)
    return expr

def apply_plan(plan,collection):
    mat,root,props,kind,code,state,original = plan
    if state=='ready':
        return root
    weather = collection_node(mat,collection)
    if kind=='grass':
        inputs = list(root.get_editor_property('inputs'))
        pin = u.CustomInput()
        pin.set_editor_property('input_name','Weather')
        inputs.append(pin)
        root.set_editor_property('inputs',inputs)
        root.set_editor_property('code',code)
        wire(weather,root,'Weather')
        check(tag(root)==GRASS_TAG, (mat.get_name(),'grass tag changed'))
    else:
        root = node(mat,u.MaterialExpressionCustom,-330,530)
        root.set_editor_property('description',MARK)
        root.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
        root.set_editor_property('inputs',custom_inputs(['World','Local','Seconds','Weather']))
        root.set_editor_property('code',code)
        world = node(mat,u.MaterialExpressionWorldPosition,-1040,490)
        world.set_editor_property('world_position_shader_offset',
                                  u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        # UE5.9 MaterialExpressionLocalPosition.h: Instance is relative to each
        # individual ISM/HISM instance, not the component's shared origin.
        local = node(mat,u.MaterialExpressionLocalPosition,-1040,600)
        local.set_editor_property('local_origin',u.LocalPositionOrigin.INSTANCE)
        local.set_editor_property('included_offsets',u.PositionIncludedOffsets.EXCLUDE_OFFSETS)
        seconds = node(mat,u.MaterialExpressionTime,-1040,710)
        for src,pin in ((world,'World'),(local,'Local'),(seconds,'Seconds'),(weather,'Weather')):
            wire(src,root,pin)
        check(E.connect_material_property(root,'',WPO),(mat.get_name(),'WPO connect'))
    return root

def validate_plan(plan,root,collection):
    mat,_,props,kind,code,state,original = plan
    check(E.get_material_property_input_node(mat,WPO)==root,(mat.get_name(),'WPO root changed'))
    check(surface(mat)==props,(mat.get_name(),'surface links changed'))
    check(norm(root.get_editor_property('code'))==norm(code),(mat.get_name(),'WPO code mismatch'))
    inputs = inspect_collection_link(mat,root,collection)
    if kind=='grass':
        check(inputs[:4]==original and tag(root)==GRASS_TAG,(mat.get_name(),'grass contact sources changed'))
    else:
        check(isinstance(inputs[1],u.MaterialExpressionLocalPosition) and
              inputs[1].get_editor_property('local_origin')==u.LocalPositionOrigin.INSTANCE and
              inputs[1].get_editor_property('included_offsets')==u.PositionIncludedOffsets.EXCLUDE_OFFSETS,
              (mat.get_name(),'wrong local anchor'))

def main():
    # Resolve exposed UE reflection names before asset creation or mutation.
    for attr in ('MaterialExpressionCollectionParameter','MaterialParameterCollectionFactoryNew',
                 'CollectionVectorParameter','MaterialExpressionLocalPosition','LocalPositionOrigin',
                 'PositionIncludedOffsets'):
        check(hasattr(u,attr),'missing UE Python class/enum: '+attr)
    check(hasattr(u.LocalPositionOrigin,'INSTANCE') and
          hasattr(u.PositionIncludedOffsets,'EXCLUDE_OFFSETS'),'missing instance anchor enum')
    collection = inspect_collection()
    plans = preflight(collection)
    if collection is None:
        collection = make_collection()
    if MPC_ONLY:
        check(L.save_loaded_asset(collection,False),MPC_PATH)
        u.log('RAVENWOOD_WEATHER_WIND_MPC_READY')
        return
    # Mutate only after all assets/known source graphs passed preflight. Delay all
    # disk saves until graph validation (and, with a renderer, compile success).
    applied = [(plan,apply_plan(plan,collection)) for plan in plans]
    for plan,root in applied:
        validate_plan(plan,root,collection)
    if not GRAPH_ONLY:
        for plan,_ in applied:
            mat = plan[0]
            errors = E.recompile_material(mat)
            check(not errors,(mat.get_name(),'shader compile errors',str(errors)))
            u.log('RAVENWOOD_WEATHER_WIND_COMPILED '+mat.get_name())
    else:
        u.log_warning('RAVENWOOD_WEATHER_WIND_GRAPH_ONLY: shader compile deferred to rendering QA')
    for plan,root in applied:
        validate_plan(plan,root,collection)
    check(L.save_loaded_asset(collection,False),MPC_PATH)
    for plan,_ in applied:
        mat,_,_,kind,_,state,_ = plan
        if state=='edit':
            check(L.save_loaded_asset(mat,False),mat.get_name())
        u.log('RAVENWOOD_WEATHER_WIND_POST '+mat.get_name()+' '+kind+' '+state)
    u.log('RAVENWOOD_WEATHER_WIND_READY materials=%d graph_only=%d' % (len(plans),GRAPH_ONLY))

if __name__ == '__main__':
    main()

