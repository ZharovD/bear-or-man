"""Upgrade existing rooted grass wind to react to player body. Run via UE editor Python/commandlet."""
import unreal as u

ROOT = '/Game/Ravenwood/ForestFloor/Materials'
OLD = 'RAVENWOOD_WIND_UV_V1'
TAG = 'RAVENWOOD_WIND_BODY_V2'
PARAM = 'RavenPlayerPosition'
EDIT = u.MaterialEditingLibrary
PROPERTY = u.MaterialProperty.MP_WORLD_POSITION_OFFSET
CODE = """
float H = saturate(BladeUV.y);
float Weight = H * H;
float2 X = World.xy;
float Gust = 0.62 + 0.38 * sin(dot(X, float2(0.00155, 0.00072)) - Seconds * 0.68);
float Bend = Gust * (4.8 + 4.0 * sin(dot(X, float2(0.0032, 0.0017)) - Seconds * 1.65));
float Flutter = 1.9 * sin(dot(X, float2(-0.0065, 0.0092)) - Seconds * 3.1 + H * 1.4);
float3 Wind = float3(Bend * 0.89 - Flutter * 0.45, Bend * 0.45 + Flutter * 0.89, -0.07 * Bend);
float2 Away = X - Player.xyz.xy;
float DistanceSquared = dot(Away, Away);
float Radial = 1.0 - smoothstep(484.0, 10000.0, DistanceSquared);
float Vertical = 1.0 - smoothstep(120.0, 210.0, abs(World.z - Player.z));
float Contact = Radial * Vertical;
float2 Direction = Away * rsqrt(max(DistanceSquared, 16.0));
float3 Push = float3(Direction * 32.0, -11.0) * Contact;
return Weight * (Wind * (1.0 - 0.65 * Contact) + Push);
""".replace('Player.xyz.xy', 'Player.xy')

materials = []
for name in ('M_Raven_GrassFresh', 'M_Raven_GrassDry'):
    mat = u.EditorAssetLibrary.load_asset(f'{ROOT}/{name}')
    if not isinstance(mat, u.Material):
        raise RuntimeError(f'Expected existing Material: {name}')
    custom = EDIT.get_material_property_input_node(mat, PROPERTY)
    if not isinstance(custom, u.MaterialExpressionCustom):
        raise RuntimeError(f'Unexpected WPO on {name}; refusing overwrite')
    tag = custom.get_editor_property('description')
    if tag not in (OLD, TAG):
        raise RuntimeError(f'Unknown WPO on {name}: {tag}')
    if tag == TAG:
        u.log(f'RAVENWOOD_GRASS_CONTACT {name}: already installed')
        continue
    materials.append((mat, custom))

for mat, custom in materials:
    inputs = list(custom.get_editor_property('inputs'))
    names = [str(pin.get_editor_property('input_name')) for pin in inputs]
    if names != ['BladeUV', 'World', 'Seconds']:
        raise RuntimeError(f'Unexpected wind pins: {names}')
    pin = u.CustomInput()
    pin.set_editor_property('input_name', 'Player')
    inputs.append(pin)
    custom.set_editor_property('inputs', inputs)
    custom.set_editor_property('code', CODE)
    param = EDIT.create_material_expression(mat, u.MaterialExpressionVectorParameter, -760, 760)
    param.set_editor_property('parameter_name', PARAM)
    param.set_editor_property('default_value', u.LinearColor(10000000.0, 10000000.0, 0.0, 1.0))
    if not EDIT.connect_material_expressions(param, '', custom, 'Player'):
        raise RuntimeError(f'Failed to wire {PARAM} on {mat.get_name()}')
    custom.set_editor_property('description', TAG)
    EDIT.recompile_material(mat)

for mat, _ in materials:
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(f'Failed to save {mat.get_name()}')
    u.log(f'RAVENWOOD_GRASS_CONTACT {mat.get_name()}: player position, rooted radial bending')