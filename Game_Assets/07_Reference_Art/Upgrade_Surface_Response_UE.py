"""Ravenwood: nondestructive surface-response pass; UE 5.9 Python commandlet."""
import unreal as u
import os

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
root = '/Game/Ravenwood'
P = u.MaterialProperty
stamp = 'RW_SurfaceResponse_01'

# Macro wavelength is in UU (cm); tint endpoints are multipliers in linear space.
ground = (420, (.77,.83,.76), (1.07,1.05,.96), .65,.93)
bank = (290, (.77,.80,.77), (1.04,.99,.88), .59,.92)
pine = (235, (.72,.79,.78), (1.12,1.09,.99), .71,.96)
spruce = (205, (.74,.79,.74), (1.10,1.07,1.00), .68,.95)
dead = (140, (.78,.79,.72), (1.14,1.08,.94), .72, .97)
needle = (270, (.71,.80,.70), (1.04,1.02,.92), .76,.97)
shrub = (150, (.67,.77,.66), (1.02,1.02,.89), .72,.96)
targets = {
    '/ReferenceArt/Ground/M_Raven_WetForestSoil':ground,
    '/ForestFloor/Materials/M_Forest_Ground_Blend':ground,
    '/ForestFloor/Materials/M_Raven_WeatheredBank':bank,
    '/Materials/M_Bark_Pine':pine,
    '/Materials/M_Bark_Spruce':spruce,
    '/Materials/M_Bark_Deadwood':dead,
    '/ForestFloor/Materials/M_Raven_DampRoots':dead,
    '/ForestFloor/Materials/M_Floor_SplitWood':dead,
    '/ScanProps/Materials/M_Scan_Fallen':dead,
    '/ScanProps/Materials/M_Scan_Fern':shrub,
}
targets.update({f'/Materials/M_Needles_{k}':needle for k in ('Pine','Spruce','Fir')})
targets.update({f'/ForestFloor/Materials/M_Floor_Leaf_{k}':shrub for k in ('autumn','forest','lime','shade','veins')})
dry_run = os.environ.get('RAVENWOOD_SURFACE_DRY_RUN') == '1'
ready=[]
for sub, cfg in targets.items():
    path=root+sub
    m=lib.load_asset(path)
    if not isinstance(m,u.Material):
        u.log_warning('RAVENWOOD_SURF_SKIP not a Material '+path)
        continue
    base=ed.get_material_property_input_node(m,P.MP_BASE_COLOR)
    if not base:
        u.log_warning('RAVENWOOD_SURF_SKIP no BaseColor expression '+path)
        continue
    if base.get_editor_property('desc') == stamp:
        u.log('RAVENWOOD_SURF_ALREADY '+path)
        continue
    base_out=ed.get_material_property_input_node_output_name(m,P.MP_BASE_COLOR)
    rough=ed.get_material_property_input_node(m,P.MP_ROUGHNESS)
    rough_out=ed.get_material_property_input_node_output_name(m,P.MP_ROUGHNESS) if rough else ''
    ready.append((path,m,base,base_out,rough,rough_out,cfg))

def patch(entry):
    path,m,base,base_out,rough,rough_out,cfg=entry
    scale,tint_a,tint_b,rough_min,rough_max=cfg
    if dry_run:
        u.log('RAVENWOOD_SURF_DRY '+path)
        return
    new=[]
    def node(t,x,y):
        a=ed.create_material_expression(m,t,x,y)
        assert a,(path,t)
        new.append(a)
        return a
    def connect(a,out,b,inp):
        assert ed.connect_material_expressions(a,out,b,inp),(path,a,out,b,inp)
    def prop(a,out,p):
        assert ed.connect_material_property(a,out,p),(path,p)
    def scalar(value,x,y):
        a=node(u.MaterialExpressionConstant,x,y);a.set_editor_property('r',value);return a
    def vector(v,x,y):
        a=node(u.MaterialExpressionConstant3Vector,x,y)
        a.set_editor_property('constant',u.LinearColor(*v,1.0));return a
    try:
        # Keep the original albedos, normal maps, scan masks and UV definitions.
        # Low-frequency world-space grain adds substrate/lichen variation without
        # resampling each original scan, distorting UVs or crossing terrain tile seams.
        world=node(u.MaterialExpressionWorldPosition,400,-470)
        size=scalar(scale,400,-290)
        macro=node(u.MaterialExpressionCustom,680,-470)
        macro.set_editor_property('description','Broad broken substrate variation')
        macro.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
        ins=[]
        for name in ('Place','Span'):
            a=u.CustomInput();a.set_editor_property('input_name',name);ins.append(a)
        macro.set_editor_property('inputs',ins)
        macro.set_editor_property('code',
          'float3 p=Place/max(Span,1); float u=sin(p.x*1.71+p.y*.63+p.z*.92); '
          'float v=sin(p.y*2.13-p.x*.69+p.z*1.54+u*.44); '
          'float w=sin(dot(p,float3(3.21,-1.34,.83))+(u-v)*.73); '
          'return smoothstep(.16,.84,saturate(.51+.24*u+.17*v+.09*w));')
        connect(world,'',macro,'Place');connect(size,'',macro,'Span')
        tint=node(u.MaterialExpressionLinearInterpolate,960,-310)
        connect(vector(tint_a,680,-150),'',tint,'A')
        connect(vector(tint_b,680,35),'',tint,'B')
        connect(macro,'',tint,'Alpha')
        shaded=node(u.MaterialExpressionMultiply,1230,-320)
        connect(base,base_out,shaded,'A');connect(tint,'',shaded,'B')
        shaded.set_editor_property('desc',stamp)
        combined=None
        if rough:
            clamp=node(u.MaterialExpressionClamp,1220,170)
            connect(rough,rough_out,clamp,'Input')
            connect(scalar(rough_min,900,170),'',clamp,'Min')
            connect(scalar(rough_max,900,290),'',clamp,'Max')
            combined=clamp
        prop(shaded,'',P.MP_BASE_COLOR)
        if combined:
            prop(combined,'',P.MP_ROUGHNESS)
        if os.environ.get('RAVENWOOD_DEFER_SHADER_COMPILE') != '1':
            ed.recompile_material(m)
        assert lib.save_loaded_asset(m,False),path
        u.log('RAVENWOOD_SURF_SAVED '+path)
    except Exception:
        for a in reversed(new):
            ed.delete_material_expression(m,a)
        prop(base,base_out,P.MP_BASE_COLOR)
        if rough:
            prop(rough,rough_out,P.MP_ROUGHNESS)
        raise

assert ready or not dry_run, 'No graph candidates found'
for entry in ready:
    patch(entry)
u.log('RAVENWOOD_SURF_DONE count=%d dry=%d' % (len(ready), dry_run))
