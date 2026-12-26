"""Read-only graph inspection of shipped UE5.9 WorldAlignedNormal.
No create_asset, save, graph edits, or editor UI required. Log output only.
"""
import unreal as u
import json
from collections import deque
ed=u.MaterialEditingLibrary
func=u.EditorAssetLibrary.load_asset('/Engine/Functions/Engine_MaterialFunctions01/Texturing/WorldAlignedNormal')
assert isinstance(func,u.MaterialFunction),func
for api in ('get_material_function_expressions','get_inputs_for_material_function_expression','get_input_node_output_names_for_material_expression','get_material_expression_input_names','get_material_expression_output_names'):
    assert callable(getattr(ed,api,None)),api

def prop(obj,name):
    try:return obj.get_editor_property(name)
    except Exception:return None

def path(obj):return obj.get_path_name() if obj else None
seen=set(); pending=deque([func]); rows=[]
while pending:
    f=pending.popleft(); fp=path(f)
    if fp in seen:continue
    seen.add(fp)
    if not isinstance(f,u.MaterialFunction):
        u.log_warning('RAVEN_WAN_NESTED_UNINSPECTED '+str(fp));continue
    nodes=list(ed.get_material_function_expressions(f))
    u.log(f'RAVEN_WAN_FUNCTION path={fp} nodes={len(nodes)}')
    for n in nodes:
        if not n:continue
        cls=n.get_class().get_name()
        pins=list(ed.get_material_expression_input_names(n))
        srcs=list(ed.get_inputs_for_material_function_expression(f,n))
        outs=list(ed.get_input_node_output_names_for_material_expression(n))
        edges=[dict(pin=str(pins[i]) if i<len(pins) else str(i),src=path(s),output=str(outs[i]) if i<len(outs) else '?') for i,s in enumerate(srcs) if s]
        if len(pins)!=len(srcs) or len(outs)!=len(srcs):
            u.log_warning(f'RAVEN_WAN_PIN_COUNT {path(n)} pins={len(pins)} src={len(srcs)} outs={len(outs)}')
        extra={}
        for k in ('desc','description','output_name','input_name','transform_source_type','transform_type','code','name','function_name','r','g','b','a','const_a','const_b','default_value','constant','const_coordinate'):
            v=prop(n,k)
            if v is not None and str(v):extra[k]=str(v)
        called=prop(n,'material_function')
        if called:
            extra['material_function']=path(called);pending.append(called)
        declaration=prop(n,'declaration')
        if declaration:extra['declaration']=path(declaration)
        rec=dict(function=fp,node=path(n),cls=cls,properties=extra,inputs=edges,outputs=[str(x) for x in ed.get_material_expression_output_names(n)])
        rows.append(rec)
        u.log('RAVEN_WAN_NODE '+json.dumps(rec,ensure_ascii=True))
        if isinstance(n,u.MaterialExpressionFunctionOutput) and str(prop(n,'output_name'))=='XYZ Texture':
            u.log('RAVEN_WAN_XYZ_OUTPUT '+json.dumps(rec,ensure_ascii=True))
assert rows,'No function graph nodes read'
u.log(f'RAVEN_WAN_GRAPH_COMPLETE functions={len(seen)} nodes={len(rows)}; no assets saved')
