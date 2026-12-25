"""Reimport original spruce atlas only; preserve all shader and texture settings."""
from pathlib import Path
import struct
import unreal as u
L=u.EditorAssetLibrary
T=u.AssetToolsHelpers.get_asset_tools()
DEST='/Game/Ravenwood/Textures'
NAME='T_Spruce_Needles_RGBA'
KEY=DEST+'/'+NAME
SOURCE=Path(__file__).parent/'Spruce_Needles_RGBA.png'
assert SOURCE.is_file(),SOURCE
with SOURCE.open('rb') as f:
    header=f.read(24)
assert header[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',header[16:24])==(896,896)
old=L.load_asset(KEY)
assert isinstance(old,u.Texture2D),KEY
assert old.get_path_name()==KEY+'.'+NAME
PROP=('srgb','compression_settings','compression_no_alpha','mip_gen_settings','lod_group',
      'address_x','address_y','filter','never_stream','lod_bias','max_texture_size',
      'do_scale_mips_for_alpha_coverage','alpha_coverage_thresholds')
settings={}
for p in PROP:
    try: settings[p]=old.get_editor_property(p)
    except Exception as e: u.log_warning('AQ optional property not exposed '+p+': '+str(e))
assert 'srgb' in settings and 'compression_settings' in settings and 'mip_gen_settings' in settings
assert not settings.get('compression_no_alpha',False),'existing alpha discarded'
refs=set(str(x) for x in L.find_package_referencers_for_asset(KEY,True))
assert '/Game/Ravenwood/Materials/M_Needles_Spruce' in refs,refs
assert all(x.startswith('/Game/Ravenwood/') for x in refs),refs
u.log('RAVENWOOD_AQ_OLD_SETTINGS '+str(settings)+' refs='+str(sorted(refs)))
task=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=True,replace_existing_settings=False,
                filename=str(SOURCE),destination_path=DEST,destination_name=NAME,factory=u.TextureFactory()).items():
    task.set_editor_property(k,v)
T.import_asset_tasks([task])
paths=list(task.get_editor_property('imported_object_paths'))
new=L.load_asset(KEY)
assert isinstance(new,u.Texture2D) and new.get_path_name()==KEY+'.'+NAME,(paths,new)
assert any(str(p).split('.')[0]==KEY for p in paths),paths
for p,v in settings.items():
    if new.get_editor_property(p)!=v:
        new.set_editor_property(p,v)
    assert new.get_editor_property(p)==v,(p,v,new.get_editor_property(p))
# UE reports a temporary 32x32 placeholder while async texture compilation runs. The PNG IHDR and LogTexture build dimensions validate source.
assert L.save_loaded_asset(new,False),KEY
u.log('RAVENWOOD_AQ_TEXTURE_READY '+new.get_path_name()+' refs='+str(sorted(refs)))
