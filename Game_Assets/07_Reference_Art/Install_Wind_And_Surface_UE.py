from pathlib import Path
import runpy
import unreal as u
root = Path(r"G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art")
errors = []
for name in ("Install_Grass_Wind_UE.py", "Upgrade_Surface_Response_UE.py", "Canopy_Branch_Study/Install_Branch_LOD0_UE.py"):
    try:
        runpy.run_path(str(root / name), run_name="__main__")
    except Exception as exc:
        u.log_error("RAVENWOOD_MATERIAL_ERROR " + name + " " + str(exc))
        errors.append(name)
if errors:
    raise RuntimeError("Incomplete material pass: " + ", ".join(errors))
u.log("RAVENWOOD_MATERIAL_COMBINED_READY")