import bpy, json
from pathlib import Path
out=Path(r'G:\Bear_or_man_UE59')
asset=next(c for c in bpy.data.collections if c.name.startswith('01 | R18'))
mats={}
for obj in list(asset.objects):
    for slot in obj.material_slots:
        m=slot.material
        if not m or m.name in mats: continue
        p=m.node_tree.nodes.get('Principled BSDF')
        old=m.name
        key='M_R18_'+str(len(mats)).zfill(2)
        mats[old]={'name':key,'label':old,'color':list(p.inputs['Base Color'].default_value),
            'metal':float(p.inputs['Metallic'].default_value),'rough':float(p.inputs['Roughness'].default_value)}
for old,m in mats.items():
    bpy.data.materials[old].name=m['name']
dg=bpy.context.evaluated_depsgraph_get()
bpy.ops.object.select_all(action='DESELECT')
parts=[]
for obj in list(asset.objects):
    if obj.type not in ('MESH','CURVE','FONT'): continue
    e=obj.evaluated_get(dg)
    data=bpy.data.meshes.new_from_object(e)
    data.transform(obj.matrix_world)
    copy=bpy.data.objects.new(obj.name+'_Export',data)
    bpy.context.scene.collection.objects.link(copy)
    parts.append(copy)
    copy.select_set(True)
bpy.context.view_layer.objects.active=parts[0]
bpy.ops.object.join()
obj=bpy.context.object
obj.name='SM_R18_Flashlight'
bpy.ops.export_scene.fbx(filepath=str(out/'SM_R18_Flashlight.fbx'),use_selection=True,
    object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',
    mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
(out/'R18_Materials.json').write_text(json.dumps(list(mats.values())),encoding='utf-8')
print('R18_EXPORT',len(parts),len(obj.data.polygons),list(obj.dimensions),[m.name for m in obj.data.materials])

