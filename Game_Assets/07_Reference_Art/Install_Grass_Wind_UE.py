"""Add deterministic rooted wind to existing procedural grass materials (UE editor Python)."""
import unreal as u

ROOT = '/Game/Ravenwood/ForestFloor/Materials'
TAG = 'RAVENWOOD_WIND_UV_V1'
PROPERTY = u.MaterialProperty.MP_WORLD_POSITION_OFFSET
EDIT = u.MaterialEditingLibrary

CODE = """
// Unreal world units are centimetres. The grass blade builder sets V=0 at both roots.
float H = saturate(BladeUV.y);
float Weight = H * H;
float2 X = World.xyz.xy; // world-coherent breeze across tiles, not per blade random jitter
float Gust = 0.62 + 0.38 * sin(dot(X, float2(0.00155, 0.00072)) - Seconds * 0.68);
float Bend = Gust * (4.8 + 4.0 * sin(dot(X, float2(0.0032, 0.0017)) - Seconds * 1.65));
float Flutter = 1.9 * sin(dot(X, float2(-0.0065, 0.0092)) - Seconds * 3.1 + H * 1.4);
return Weight * float3(Bend * 0.89 - Flutter * 0.45, Bend * 0.45 + Flutter * 0.89, -0.07 * Bend);
""".replace("World.xyz.xy", "World.xy")

def wire(src, dst, name):
    if not EDIT.connect_material_expressions(src, '', dst, name):
        raise RuntimeError(f'Cannot connect {src.get_name()} to {name}')

materials = []
for name in ('M_Raven_GrassFresh', 'M_Raven_GrassDry'):
    mat = u.EditorAssetLibrary.load_asset(f'{ROOT}/{name}')
    if not isinstance(mat, u.Material):
        raise RuntimeError(f'Expected an existing Material: {name}')
    old = EDIT.get_material_property_input_node(mat, PROPERTY)
    if old:
        if isinstance(old, u.MaterialExpressionCustom) and old.get_editor_property('description') == TAG:
            u.log(f'RAVENWOOD_WIND_READY {name}: already installed')
            continue
        raise RuntimeError(f'{name} already has a different WPO input; no overwrite')
    materials.append(mat)

for mat in materials:
    def node(cls, x, y):
        return EDIT.create_material_expression(mat, cls, x, y)
    custom = node(u.MaterialExpressionCustom, -225, 490)
    custom.set_editor_property('description', TAG)
    custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for pin_name in ('BladeUV', 'World', 'Seconds'):
        pin = u.CustomInput()
        pin.set_editor_property('input_name', pin_name)
        inputs.append(pin)
    custom.set_editor_property('inputs', inputs)
    custom.set_editor_property('code', CODE)
    uv = node(u.MaterialExpressionTextureCoordinate, -760, 450)
    world = node(u.MaterialExpressionWorldPosition, -760, 550)
    # This enum excludes this very shader's displacement from the gust coordinates.
    world.set_editor_property('world_position_shader_offset', u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    time = node(u.MaterialExpressionTime, -760, 650)
    for pin, expr in [('BladeUV',uv), ('World',world), ('Seconds',time)]:
        wire(expr, custom, pin)
    if not EDIT.connect_material_property(custom, '', PROPERTY):
        raise RuntimeError(f'Failed to connect WPO for {mat.get_name()}')
    EDIT.recompile_material(mat)

for mat in materials:
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(f'Failed to save {mat.get_name()}')
    u.log(f'RAVENWOOD_WIND_READY {mat.get_name()}: UV0.V squared root weight, world gusts')
