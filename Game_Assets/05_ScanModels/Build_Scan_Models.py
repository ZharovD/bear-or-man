import bpy,json,math
from pathlib import Path
from mathutils import Vector, Matrix
root=Path(r'G:\Bear_or_man_UE59\Game_Assets\05_ScanModels')
dst=root/'UE_FBX';dst.mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.name='Ravenwood | photogrammetry props'
s.unit_settings.system='METRIC';s.unit_settings.scale_length=1
manifest=[]
for asset in ('dead_tree_trunk_02','fern_02','rock_moss_set_01'):
    c=bpy.data.collections.new(asset);s.collection.children.link(c)
    a=root/asset
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(a/f'{asset}_1k.gltf'))
    objs=sorted((o for o in bpy.data.objects if o not in before and o.type=='MESH'),key=lambda o:o.name)
    assert len(objs)=={'dead_tree_trunk_02':1,'fern_02':4,'rock_moss_set_01':6}[asset]
    for i,o in enumerate(objs):
        if asset=='fern_02':
            nm=f'SM_Scan_Fern_{i+1:02d}';target=(.62,.76,.87,.69)[i]
        elif asset=='rock_moss_set_01':
            nm=f'SM_Scan_MossRock_{i+1:02d}';target=(.81,.95,1.11,1.0,1.1,.76)[i]
        else:
            nm='SM_Scan_Fallen_01';target=4.75
        for group in list(o.users_collection): group.objects.unlink(o)
        c.objects.link(o)
        o.data.transform(o.matrix_world);o.matrix_world=Matrix.Identity(4)
        srcmin=Vector(tuple(min(v.co[j] for v in o.data.vertices) for j in range(3)))
        srcmax=Vector(tuple(max(v.co[j] for v in o.data.vertices) for j in range(3)))
        o.data.transform(Matrix.Translation(Vector((-(srcmin.x+srcmax.x)/2,-(srcmin.y+srcmax.y)/2,-srcmin.z))))
        if asset=='dead_tree_trunk_02':
            sxx=sum(v.co.x*v.co.x for v in o.data.vertices);syy=sum(v.co.y*v.co.y for v in o.data.vertices);sxy=sum(v.co.x*v.co.y for v in o.data.vertices)
            o.data.transform(Matrix.Rotation(-.5*math.atan2(2*sxy,sxx-syy),4,'Z'))
        bpy.context.view_layer.update()
        size=o.dimensions.z if asset=='fern_02' else max(o.dimensions.x,o.dimensions.y)
        o.data.transform(Matrix.Scale(target/size,4));o.data.update()
        o.name=nm;o.data.name=nm
        bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
        o.data.calc_loop_triangles()
        limit=16000 if asset=='dead_tree_trunk_02' else 5400 if asset=='rock_moss_set_01' else 5000
        if len(o.data.loop_triangles)>limit:
            mod=o.modifiers.new('Game mesh reduction',type='DECIMATE');mod.ratio=limit/len(o.data.loop_triangles)
            bpy.ops.object.modifier_apply(modifier=mod.name)
        if asset=='fern_02':
            mat=o.data.materials[0]
            ns=mat.node_tree.nodes; links=mat.node_tree.links
            if 'Ravenwood_foliage_cutout' not in ns:
                mask=ns.new('ShaderNodeTexImage');mask.name='Ravenwood_foliage_cutout';mask.image=bpy.data.images.load(str(next((a/'textures').glob('fern_mask.*'))),check_existing=True)
                mask.image.colorspace_settings.name='Non-Color'
                links.new(mask.outputs['Color'],ns.get('Principled BSDF').inputs['Alpha'])
                mat.surface_render_method='DITHERED'
        o.data.calc_loop_triangles();bpy.context.view_layer.update()
        manifest.append({'asset':asset,'name':nm,'dims_m':[round(v,3) for v in o.dimensions],'tris':len(o.data.loop_triangles)})
        bpy.ops.export_scene.fbx(filepath=str(dst/(nm+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
        o.location=Vector((i*1.72, {'dead_tree_trunk_02':-3,'fern_02':0,'rock_moss_set_01':3}[asset],0))
        o.select_set(False)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Ravenwood_Scan_Props.blend'),compress=True)
(root/'Scan_Props_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('RAVENWOOD_PROP_MODELS_READY',len(manifest),sum(x['tris'] for x in manifest),flush=True)

