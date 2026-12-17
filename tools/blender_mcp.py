import runpy
from pathlib import Path

import bpy

addon = Path(__file__).resolve().parents[1] / ".tools/blender-mcp/addon.py"
runpy.run_path(str(addon), run_name="__main__")
bpy.ops.blendermcp.start_server()
assert bpy.types.blendermcp_server.is_serving()
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_distance = 19
        area.spaces.active.shading.color_type = "MATERIAL"
