"""Remap only leaf membrane UVs on the three existing shrub assets.

Run with Blender in background, using the existing C++ forest source asset
Ravenwood_Forest_Floor.blend. Existing geometry, transforms, slots, bark UV and
face winding stay unchanged. Integer UV-V identifies each individual leaf;
fractional V is its longitudinal 0.012..0.988 axis. Re-export only shrubs.
"""
import bpy
import hashlib
import json
import os
from pathlib import Path
from collections import defaultdict

ROOT = Path(os.environ.get("RAVENWOOD_PROJECT", r"G:\Bear_or_man_UE59"))
SOURCE = ROOT / "Game_Assets" / "03_Forest_Floor"
OUT = ROOT / "Saved" / "ShrubLeafUV_20261224"
OUT.mkdir(parents=True, exist_ok=True)
BLEND = SOURCE / "Ravenwood_Forest_Floor.blend"
NAMES = ("SM_Understory_Hazel", "SM_Understory_Bramble", "SM_Understory_Broadleaf")
assert Path(bpy.data.filepath).resolve() == BLEND.resolve(), bpy.data.filepath

def geometry_signature(mesh):
    h = hashlib.sha256()
    for v in mesh.vertices:
        h.update(repr(tuple(v.co)).encode("ascii"))
    for p in mesh.polygons:
        h.update(repr((tuple(p.vertices),p.material_index)).encode("ascii"))
    return h.hexdigest()

report = []
for name in NAMES:
    obj = bpy.data.objects[name]
    mesh = obj.data
    original = geometry_signature(mesh)
    mesh.calc_loop_triangles()
    triangles = len(mesh.loop_triangles)
    uv = mesh.uv_layers.get("UVMap")
    assert uv is not None, name
    # Leaf membranes are individual components of the original procedural mesh.
    leaf_slots = {i for i,m in enumerate(mesh.materials) if m and m.name.startswith("M_Leaf | ") and "Soft veins" not in m.name}
    assert len(leaf_slots) >= 3, (name,leaf_slots)
    adjacent = defaultdict(set)
    membranes = []
    for poly in mesh.polygons:
        if poly.material_index not in leaf_slots:
            continue
        membranes.append(poly)
        v = tuple(poly.vertices)
        for a,b in zip(v,v[1:]+v[:1]):
            adjacent[a].add(b); adjacent[b].add(a)
    pending = set(adjacent)
    coords = {}
    count = 0
    while pending:
        start = min(pending)
        stack = [start]
        pending.remove(start)
        group = [start]
        while stack:
            a = stack.pop()
            for b in adjacent[a]:
                if b in pending:
                    pending.remove(b)
                    group.append(b)
                    stack.append(b)
        group.sort()
        # Geo.leaf() appends base,tip and ordered (left,spine,right) rows.
        assert len(group) in (29,35), (name,len(group),group[:5])
        assert group == list(range(group[0],group[0]+len(group))), (name,group[:5])
        rows = (len(group)-2)//3
        base,tip = group[:2]
        offset = (count * 7 + 3) % 13
        coords[base] = (0.5,offset+0.012)
        coords[tip] = (0.5,offset+0.988)
        for j in range(rows):
            t = (j+1)/(rows+1)
            for k,u in enumerate((0.0,0.5,1.0)):
                coords[group[2+3*j+k]] = (u,offset+0.012+0.976*t)
        count += 1
    assert count > 100, (name,count)
    for poly in membranes:
        for loop_index in poly.loop_indices:
            uv.data[loop_index].uv = coords[mesh.loops[loop_index].vertex_index]
    assert geometry_signature(mesh) == original, name
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==triangles, name
    mesh.update()
    original_loc = obj.location.copy()
    bpy.ops.object.select_all(action="DESELECT")
    obj.location=(0,0,0)
    bpy.context.view_layer.update()
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+".fbx")),use_selection=True,
        object_types={"MESH"},apply_unit_scale=True,axis_forward="-Y",axis_up="Z",
        mesh_smooth_type="FACE",add_leaf_bones=False,bake_anim=False,path_mode="AUTO")
    obj.select_set(False)
    obj.location=original_loc
    report.append(dict(name=name,leaves=count,triangles=triangles,leaf_polygons=len(membranes),geometry_sha256=original))
    print("RAVENWOOD_LEAF_UV",json.dumps(report[-1]),flush=True)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/BLEND.name),compress=True)
(OUT/"LeafUV_Manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("RAVENWOOD_LEAF_UV_READY",len(report),flush=True)
