from pathlib import Path
import runpy
here=Path(__file__).resolve().parent
runpy.run_path(str(here/'Import_OpenCabin_UE.py'),run_name='__main__')
runpy.run_path(str(here/'Audit_OpenCabin_UE_Orientation.py'),run_name='__main__')
