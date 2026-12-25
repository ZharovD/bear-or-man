"""Restore authored material bindings on all three original NPC meshes.
Preflight exact slot names before any write, preserve mesh/skeleton/animations.
Set RAVENWOOD_MALE_BINDINGS_PREFLIGHT_ONLY=1 for inspection only.
"""
import json,re,os
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
PROJECT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
BASE=PROJECT/'Game_Assets'/'09_Male_Enemies'
L=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
ROOT='/Game/Ravenwood/Enemies'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
norm=lambda s:re.sub(r'[^a-z0-9]','',str(s).lower())
mat_name=lambda s:'M_'+re.sub(r'[^A-Za-z0-9_]+','_',s)
def require(cond,reason):
    if not cond: raise RuntimeError('RAVENWOOD_MALE_BINDING_PRECHECK '+str(reason))
plans=[]
for ident in IDS:
    folder=ROOT+'/'+ident
    mesh=L.load_asset(folder+'/'+ident)
    require(isinstance(mesh,u.SkeletalMesh),ident)
    palette=json.loads((BASE/ident/'Materials.json').read_text(encoding='utf-8'))
    slots=list(mesh.get_editor_property('materials'))
    expected={norm(label):label for label in palette}
    require(len(slots)==len(expected)==12, (ident,len(slots),len(expected)))
    planned=[]
    seen=set()
    for i,slot in enumerate(slots):
        label=str(slot.get_editor_property('material_slot_name'))
        imported=str(slot.get_editor_property('imported_material_slot_name'))
        old=slot.get_editor_property('material_interface')
        old_path=old.get_path_name() if old else ''
        u.log(f'RAVENWOOD_MALE_BINDING_SLOT {ident} idx={i} slot={label} imported={imported} old={old_path}')
        options={expected[norm(x)] for x in (label,imported) if norm(x) in expected}
        require(len(options)==1,(ident,i,label,imported,options))
        key=options.pop()
        require(key not in seen,(ident,'duplicate palette label',key))
        seen.add(key)
        path=folder+'/Materials/'+mat_name(key)
        mat=L.load_asset(path)
        require(isinstance(mat,u.Material),path)
        require(old is None or old_path.startswith('/Engine/EngineMaterials/WorldGridMaterial') or old_path.split('.')[0]==path,
                (ident,'unrecognized existing material',old_path,path))
        color=E.get_material_property_input_node(mat,P.MP_BASE_COLOR)
        require(isinstance(color,u.MaterialExpressionConstant3Vector),(path,'not original palette material'))
        c=color.get_editor_property('constant')
        require(max(abs(a-b) for a,b in zip((c.r,c.g,c.b),palette[key][:3]))<.003,(path,'palette mismatch',c))
        require(mat.get_editor_property('used_with_skeletal_mesh'),(path,'not skeletal material'))
        planned.append(mat)
    require(seen==set(palette),(ident,'material mapping incomplete',seen))
    plans.append((mesh,slots,planned))
u.log('RAVENWOOD_MALE_BINDING_PREFLIGHT_READY meshes=3 slots=36')
if os.environ.get('RAVENWOOD_MALE_BINDINGS_PREFLIGHT_ONLY')!='1':
    for mesh,slots,planned in plans:
        for i,mat in enumerate(planned):
            slots[i].set_editor_property('material_interface',mat)
        mesh.set_editor_property('materials',slots)
        after=list(mesh.get_editor_property('materials'))
        require(len(after)==len(planned),(mesh.get_name(),'slot count changed'))
        for i,mat in enumerate(planned):
            actual=after[i].get_editor_property('material_interface')
            require(actual==mat,(mesh.get_name(),i,actual,mat))
        require(L.save_loaded_asset(mesh,False),mesh.get_name())
        u.log('RAVENWOOD_MALE_BINDING_MESH '+mesh.get_path_name()+' slots=12')
    u.log('RAVENWOOD_MALE_BINDING_READY meshes=3 slots=36')
