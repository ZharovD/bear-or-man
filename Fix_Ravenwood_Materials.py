import unreal as u
lib=u.EditorAssetLibrary
for k in ('M_Bark_Pine','M_Bark_Spruce','M_Bark_Deadwood','M_Needles_Pine','M_Needles_Spruce','M_Needles_Fir'):
    obj=lib.load_asset('/Game/Ravenwood/Materials/'+k)
    assert obj,k
    obj.set_editor_property('used_with_instanced_static_meshes',True)
    assert obj.get_editor_property('used_with_instanced_static_meshes')
    assert lib.save_loaded_asset(obj,False),k
    u.log('RAVENWOOD INSTANCE MATERIAL '+k)
u.log('RAVENWOOD INSTANCE MATERIALS COMPLETE')

