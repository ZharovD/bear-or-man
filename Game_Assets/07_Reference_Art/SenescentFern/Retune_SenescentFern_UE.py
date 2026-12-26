"""One-shot isolated BA dry fern tint pass. Real control revealed paper-like bright leaves under torch. Preserve mesh and original shared materials; no global exposure change."""
import unreal as u
from pathlib import Path
import hashlib
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary
C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def sha(asset):return hashlib.sha256((C/(asset[6:]+'.uasset')).read_bytes()).hexdigest()
def require(ok,detail):
 if not ok: raise RuntimeError('RAVENWOOD_SENESCENT_TINT_ABORT '+str(detail))
D='/Game/Ravenwood/ReferenceArt/SenescentFern/'
A=D+'M_Raven_SenescentFern'; M=D+'SM_Raven_SenescentFern_01'
source='/Game/Ravenwood/ScanProps/Materials/M_Scan_Fern'; tx='/Game/Ravenwood/ScanProps/Textures/'
protected={p:sha(p) for p in (M,source,'/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fern_02',*(tx+x for x in ('T_Fern_Alpha','T_Fern_Color','T_Fern_Normal','T_Fern_RoughMask')))}
require(sha(A)=='a3216915a36330d371fd170d62ae7d07a9b72bcbd23e49b4c3b4ad5c410598fd','exact original dry material required')
require(protected[M]=='36cc173536fbd375709efaba68b3ab4109bca1ed4e73a5ccbC4fceddf145e641'.lower(),'exact BA mesh expected')
require(protected[source]=='5c68eb3799e641d1760c2bf79ece5243da90a936ddfa9bf8023b38c443d7fe96','exact living material required')
m=L.load_asset(A);mesh=L.load_asset(M);require(isinstance(m,u.Material) and isinstance(mesh,u.StaticMesh) and mesh.get_material(0)==m,'wrong target')
P=u.MaterialProperty
props=(P.MP_BASE_COLOR,P.MP_SUBSURFACE_COLOR,P.MP_NORMAL,P.MP_ROUGHNESS,P.MP_SPECULAR,P.MP_OPACITY_MASK,P.MP_WORLD_POSITION_OFFSET)
roots={p:(E.get_material_property_input_node(m,p),E.get_material_property_input_node_output_name(m,p)) for p in props}
base=roots[P.MP_BASE_COLOR][0];sub=roots[P.MP_SUBSURFACE_COLOR][0]
require(isinstance(base,u.MaterialExpressionMultiply) and isinstance(sub,u.MaterialExpressionMultiply),'expected isolated graph')
a=list(E.get_inputs_for_material_expression(m,base));tints=[n for n in a if isinstance(n,u.MaterialExpressionConstant3Vector)]
require(len(tints)==1 and len(a)==2 and any(isinstance(n,u.MaterialExpressionDesaturation) for n in a),'expected desaturated tint node')
b=tints[0];old=b.get_editor_property('constant');v=(old.r,old.g,old.b);require(max(abs(x-y) for x,y in zip(v,(.80,.51,.28)))<.00001,('unexpected original tint',v))
tex={t.get_path_name() for t in E.get_material_used_textures(m)}
require(len(tex)==4,'unexpected texture count')
require(base in list(E.get_inputs_for_material_expression(m,sub)),'subsurface must be derived from new color')
b.set_editor_property('constant',u.LinearColor(.42,.27,.15,1.))
E.recompile_material(m)
new=b.get_editor_property('constant');require(max(abs(x-y) for x,y in zip((new.r,new.g,new.b),(.42,.27,.15)))<.00001,'tint write check')
require({p:(E.get_material_property_input_node(m,p),E.get_material_property_input_node_output_name(m,p)) for p in props}==roots,'material connections changed')
require({t.get_path_name() for t in E.get_material_used_textures(m)}==tex,'textures changed')
require({p:sha(p) for p in protected}==protected,'protected assets changed before save')
require(L.save_loaded_asset(m,False),'material save failed')
require({p:sha(p) for p in protected}==protected and mesh.get_material(0)==m,'protected assets changed')
u.log(f'RAVENWOOD_SENESCENT_TINT_READY old={v} new={(new.r,new.g,new.b)} protected={len(protected)} newSHA={sha(A)}')