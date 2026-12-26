"""Guarded artistic pigment retune of ONLY four newly created BT art materials.
No global light, mesh, texture, pose, gameplay or existing material changes.
Requires exact completed long import receipt before shared material changes.
"""
import unreal as u
from pathlib import Path
import hashlib,json,shutil,math
P=Path(__file__).resolve().parent;A=P.parent;content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BT_WeaponArt_Audit'/'PigmentRetune'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt';TEX=D+'/T_BT_PropWear_RGBA';NAMES=('M_BT_Graphite','M_BT_DarkComposite','M_BT_SatinEdge','M_BT_DullBadge');TARGETS={D+'/'+n for n in NAMES}
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def dirty():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expect,phase):c,m=dirty(),dirty_maps();assert c==expect and not m,(phase,c,m,expect);u.log(f'RAVENWOOD_BT_PIGMENT_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
m=json.loads((P/'BT_PigmentManifest.json').read_text(encoding='utf-8'));compact_file=A/'UE_BT_Prop_Receipt.json';compact=json.loads(compact_file.read_text());assert sha(compact_file)==m['compact_receipt_sha256'] and compact['new_hashes']==m['compact_old_package_hashes']
long_file=A.parent/'BT_LongArt_Audit'/'UE_BT_Long_Receipt.json';assert long_file.is_file(),'Finish actual long import before shared material retune';long=json.loads(long_file.read_text());assert long['compact_receipt_sha256']==sha(compact_file) and long['protected_compact_hashes']==compact['new_hashes'] and long['saved_new_only']
assert set(long['new_hashes'])=={D+'/SM_BT_LongOliveProp_Solid',D+'/SM_BT_LongColdProp_Solid'}
assert long['assets']['SM_BT_LongOliveProp_Solid']['collision']==0 and long['assets']['SM_BT_LongColdProp_Solid']['collision']==0
protected={k:v for k,v in compact['new_hashes'].items()if k not in TARGETS};protected.update(long['new_hashes']);protected['/Game/Models/Shotgun/SM_Bearclaw_Prop']=compact['old_heavy_prop_sha256']
def guard_old(include_materials):
 for p,h in protected.items():assert sha(file(p))==h,(p,'protected asset changed')
 if include_materials:
  for p in TARGETS:assert sha(file(p))==compact['new_hashes'][p],(p,'material not old verified package')
guard_old(True);guard_dirty(set(),'preflight');assert S is not None
tex=L.load_asset(TEX);assert isinstance(tex,u.Texture2D) and pkg(tex)==TEX and not tex.get_editor_property('srgb') and tex.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS
# Actual old graph topology/constant guard before any edit. Exact asset SHA is
# already pinned, and these checks give actionable proof of the connected graph.
old_metal=(.64,0.,.28,.05);old_rough=(.42,.76,.62,.73)
# Dark fixed tint floor + attenuated existing authored color and wear, preserving
# palette differences even with varying packed vertex-color brightness.
new_settings={
 'M_BT_Graphite':dict(gain=.048,floor=(.0040,.0045,.0040),metal=.14,rough=.76,spec=.14),
 'M_BT_DarkComposite':dict(gain=.040,floor=(.0030,.0032,.0030),metal=0.,rough=.86,spec=.10),
 'M_BT_SatinEdge':dict(gain=.052,floor=(.0050,.0058,.0054),metal=.20,rough=.68,spec=.16),
 'M_BT_DullBadge':dict(gain=.042,floor=(.0058,.0042,.0028),metal=.04,rough=.80,spec=.12),
}
WEAR=.012

def inputs(mat,node):return list(E.get_inputs_for_material_expression(mat,node))
def close(node,value):return isinstance(node,u.MaterialExpressionConstant) and abs(float(node.get_editor_property('r'))-value)<1e-4
def no_special(mat):
 for prop in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(mat,prop) is None
 assert mat.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and mat.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_DEFAULT_LIT
 assert {pkg(a) for a in E.get_material_used_textures(mat)}=={TEX}

def graph(mat,metal,rough):
 base=E.get_material_property_input_node(mat,MP.MP_BASE_COLOR);roughnode=E.get_material_property_input_node(mat,MP.MP_ROUGHNESS);metalnode=E.get_material_property_input_node(mat,MP.MP_METALLIC);specnode=E.get_material_property_input_node(mat,MP.MP_SPECULAR)
 assert isinstance(base,u.MaterialExpressionMultiply) and isinstance(roughnode,u.MaterialExpressionAdd) and close(metalnode,metal) and close(specnode,.28)
 vc,val=inputs(mat,base);assert isinstance(vc,u.MaterialExpressionVertexColor) and isinstance(val,u.MaterialExpressionAdd)
 sample,value_constant=inputs(mat,val);assert isinstance(sample,u.MaterialExpressionTextureSample) and sample.get_editor_property('texture')==tex and sample.get_editor_property('sampler_type')==u.MaterialSamplerType.SAMPLERTYPE_MASKS and close(value_constant,.20)
 rm,rough_constant=inputs(mat,roughnode);assert isinstance(rm,u.MaterialExpressionMultiply) and close(rough_constant,rough-.12)
 sample2,rough_scale=inputs(mat,rm);assert sample2==sample and close(rough_scale,.20)
 no_special(mat)
 return dict(base=base,texture=sample,rough=rough_constant,metal=metalnode,spec=specnode)

materials={}
for n,metal,rough in zip(NAMES,old_metal,old_rough):
 mat=L.load_asset(D+'/'+n);assert isinstance(mat,u.Material) and pkg(mat)==D+'/'+n;nodes=graph(mat,metal,rough);materials[n]=(mat,nodes);u.log(f'RAVENWOOD_BT_PIGMENT_OLD name={n} vertexColorBase=1 wearTexture=1 rough={rough} metal={metal} spec=.28')
guard_dirty(set(),'verified_old_graphs')
# Back up only the four exact old artifact packages, then change all four in memory.
B=P/'Backups';B.mkdir(exist_ok=True)
for path in sorted(TARGETS):
 src=file(path);dst=B/src.name
 if not dst.exists():shutil.copy2(src,dst)
 assert sha(dst)==compact['new_hashes'][path]
changed=set();report={}
for n,(mat,g) in materials.items():
 settings=new_settings[n]
 def node(cls,x,y):obj=E.create_material_expression(mat,cls,x,y);assert obj;return obj
 def scalar(v,x,y):obj=node(u.MaterialExpressionConstant,x,y);obj.set_editor_property('r',v);return obj
 def wire(a,o,b,i):assert E.connect_material_expressions(a,o,b,i),(n,a,o,b,i)
 scaled=node(u.MaterialExpressionMultiply,-130,-360);wire(g['base'],'',scaled,'A');gain=scalar(settings['gain'],-340,-160);wire(gain,'',scaled,'B')
 floor=node(u.MaterialExpressionConstant3Vector,-130,-110);floor.set_editor_property('constant',u.LinearColor(*settings['floor'],1.))
 pigment=node(u.MaterialExpressionAdd,70,-360);wire(scaled,'',pigment,'A');wire(floor,'',pigment,'B')
 wear=node(u.MaterialExpressionMultiply,70,-100);wire(g['texture'],'B',wear,'A');wear_scale=scalar(WEAR,-130,80);wire(wear_scale,'',wear,'B')
 finish=node(u.MaterialExpressionAdd,320,-360);wire(pigment,'',finish,'A');wire(wear,'',finish,'B');assert E.connect_material_property(finish,'',MP.MP_BASE_COLOR)
 g['metal'].set_editor_property('r',settings['metal']);g['rough'].set_editor_property('r',settings['rough']-.12);g['spec'].set_editor_property('r',settings['spec'])
 E.recompile_material(mat);assert E.get_material_property_input_node(mat,MP.MP_BASE_COLOR)==finish and inputs(mat,finish)==[pigment,wear] and inputs(mat,pigment)==[scaled,floor] and inputs(mat,scaled)==[g['base'],gain] and inputs(mat,wear)==[g['texture'],wear_scale]
 assert close(g['metal'],settings['metal']) and close(g['rough'],settings['rough']-.12) and close(g['spec'],settings['spec']) and close(gain,settings['gain']) and close(wear_scale,WEAR)
 no_special(mat);changed.add(D+'/'+n);guard_dirty(changed,'retuned_'+n);report[n]=dict(settings,wear=WEAR)
 u.log(f'RAVENWOOD_BT_PIGMENT_NEW name={n} gain={settings["gain"]} darkFloor={settings["floor"]} rough={settings["rough"]} metal={settings["metal"]} spec={settings["spec"]} wearB={WEAR}')
guard_old(True);guard_dirty(TARGETS,'presave');assert changed==TARGETS
for n,(mat,g) in materials.items():assert pkg(mat) in TARGETS and L.save_loaded_asset(mat,False),n
guard_dirty(set(),'postsave');guard_old(False)
new_hashes={p:sha(file(p))for p in sorted(TARGETS)};assert all(h!=compact['new_hashes'][p]for p,h in new_hashes.items())
receipt=dict(version=m['version'],source_manifest_sha256=sha(P/'BT_PigmentManifest.json'),old_compact_receipt_sha256=sha(compact_file),old_long_receipt_sha256=sha(long_file),old_material_hashes={p:compact['new_hashes'][p]for p in sorted(TARGETS)},new_material_hashes=new_hashes,protected_package_hashes=protected,settings=report,old_backups_verified=True,only_four_materials_saved=True)
(P/'UE_BT_Pigment_Receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log('RAVENWOOD_BT_PIGMENT_APPLIED materials=4 meshChanged=0 textureChanged=0 globalLightChanged=0 backupsVerified=1 savedOnly=4')