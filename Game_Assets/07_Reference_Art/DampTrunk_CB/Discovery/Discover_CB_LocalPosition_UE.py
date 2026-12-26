"""Read-only reflected UE5.9 material-node discovery. No UObjects created, no packages modified."""
import unreal as u
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent
C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
assert P==C.parent/'Saved/CB_DampTrunk_Audit/Discovery'
def clean():assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
original=P.parent/'UE_CB_ReadOnlyReceipt.json'
assert sha(original)=='4ffc1690ae096c6fa55f1c8eaa9abb42a65c8bf60b35a702a177698a3cd85587'
clean()
names=sorted(n for n in dir(u) if (n.startswith('MaterialExpression') and any(w in n for w in ('Position','Interpol','Transform','Custom'))) or 'LocalPositionOrigin' in n or 'PositionIncludedOffsets' in n or 'MaterialPositionTransformSource' in n)
rows={}
for name in names:
 cls=getattr(u,name)
 fields=[x for x in dir(cls) if not x.startswith('_') and any(w in x.lower()for w in ('offset','origin','position','instance','input','value','type','source','transform','xyz','static_class'))]
 data=dict(doc=(cls.__doc__ or '')[:5000],fields=fields)
 if name in ('LocalPositionOrigin','PositionIncludedOffsets','MaterialPositionTransformSource'):
  data['members']={x:str(getattr(cls,x))for x in dir(cls)if x.isupper()and not x.startswith('_')}
 if name=='MaterialExpressionLocalPosition':
  try:
   obj=u.get_default_object(cls)
   data['defaults']={k:str(obj.get_editor_property(k)) for k in ('local_origin','included_offsets')}
  except Exception as exc:data['defaults_error']=repr(exc)
 rows[name]=data
 u.log(f'RAVENWOOD_CB_POSITION_DISCOVERY {name} fields={fields} default={data.get("defaults")} enum={data.get("members")}')
methods={n:getattr(u.MaterialEditingLibrary,n).__doc__ for n in ('create_material_expression','connect_material_expressions','connect_material_property','get_inputs_for_material_expression') if hasattr(u.MaterialEditingLibrary,n)}
local=rows.get('MaterialExpressionLocalPosition',{})
origin=rows.get('LocalPositionOrigin',{}).get('members',{})
offset=rows.get('PositionIncludedOffsets',{}).get('members',{})
ready=bool(local.get('defaults') and 'INSTANCE' in origin and 'EXCLUDE_OFFSETS' in offset)
clean()
report=dict(version='CB_LOCAL_POSITION_DISCOVERY_V1',prior_receipt_sha256=sha(original),types=rows,methods=methods,explicit_instance_local_position_ready=ready,read_only=True,no_packages_dirty_or_saved=True)
(P/'UE_CB_PositionDiscovery.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
u.log(f'RAVENWOOD_CB_POSITION_DISCOVERY_PASS rows={len(rows)} explicitInstanceLocalReady={int(ready)} dirty=0 saved=0')
