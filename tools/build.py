"""Build editable Blender scene and matching web/USD exports in one pass."""

import sys
import xml.etree.ElementTree as ET
from math import pi
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from robowire.layout import BANKS, DOCK, PROPS, RACKS, START, YAW
from tools.racks import cabinet, service_parts

ASSETS = ROOT / "assets"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.film_transparent = True
scene.cycles.samples = 12
scene.render.resolution_x = scene.render.resolution_y = 480
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.world = bpy.data.worlds.new("Studio")
scene.world.color = (.62, .68, .81)


def material(name, color):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = m.diffuse_color
    bsdf.inputs["Roughness"].default_value = .54
    return m


def empty(name, pos=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.location = pos
    return obj


def box(name, pos, dims, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name, obj.parent, obj.location, obj.scale = name, parent, pos, dims
    obj.data.materials.append(mat)
    return obj


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def robot():
    root = empty("R1")
    tree = ET.parse(ASSETS / "urdf/r1_v2_1_0.urdf")
    links = {}
    for link in tree.findall("link"):
        name = link.get("name")
        file = Path(link.find("visual/geometry/mesh").get("filename")).name
        bpy.ops.wm.stl_import(filepath=str(ASSETS / "meshes" / file))
        obj = links[name] = bpy.context.object
        obj.name = name
        if len(obj.data.polygons) > 3500:
            mod = obj.modifiers.new("LOD", "DECIMATE")
            mod.ratio = max(.065, 3000 / len(obj.data.polygons))
            bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.data.materials.append(dark if any(t in name for t in
            ("motor", "finger", "realsense", "torso_link1", "torso_link2", "torso_link3",
             "arm_link2", "arm_link4", "arm_link6", "zed")) else white)
    links["base_link"].parent = root
    for joint in tree.findall("joint"):
        obj = links[joint.find("child").get("link")]
        obj.parent = links[joint.find("parent").get("link")]
        origin = joint.find("origin")
        obj.location = list(map(float, origin.get("xyz").split()))
        obj.rotation_euler = list(map(float, origin.get("rpy").split()))
        name = joint.get("name")
        if "arm_joint1" in name or "arm_joint5" in name:
            angle = -1.16 if "joint1" in name else 1.14
            obj.rotation_euler.y = angle
    bpy.context.view_layer.update()
    zmin = min((o.matrix_world @ Vector(v)).z for o in links.values() for v in o.bound_box)
    links["base_link"].location.z -= zmin
    # Front status strip and service beacon, in the base coordinate frame.
    box("Beacon", (.281, 0, .216), (.02, .31, .026), purple, root)
    bpy.ops.object.camera_add(location=(3.1, -2.25, 2.1))
    camera = scene.camera = bpy.context.object
    aim(camera, (0, 0, 1.26))
    camera.data.type, camera.data.ortho_scale = "ORTHO", 1.04
    bpy.ops.object.light_add(type="AREA", location=(2, -2, 4))
    light = bpy.context.object
    aim(light, (0, 0, 1))
    light.data.energy, light.data.size = 280, 3
    scene.render.filepath = str(ROOT / "web/r1.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera, do_unlink=True)
    bpy.data.objects.remove(light, do_unlink=True)
    bpy.ops.export_scene.gltf(filepath=str(ASSETS / "r1.glb"))
    return root


def template(number, dims):
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / f"{number}.glb"))
    parts = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
    for obj in parts:
        mat = obj.data.materials[0].name.split(".")[0]
        obj.data.materials[0] = palette[mat] if mat in palette else obj.data.materials[0]
    points = [obj.matrix_world @ Vector(p) for obj in parts for p in obj.bound_box]
    low, high = [Vector([fn(p[i] for p in points) for i in range(3)]) for fn in (min, max)]
    center = (low + high) / 2
    center.z = low.z
    scale = Matrix.Diagonal([d / v for d, v in zip(dims, high - low)] + [1])
    meshes = []
    for obj in parts:
        obj.data.transform(scale @ Matrix.Translation(-center) @ obj.matrix_world)
        meshes.append(obj.data)
    for obj in list(bpy.context.selected_objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    return meshes


def place(name, meshes, x, y):
    root = empty(name, (x, y, 0))
    for mesh in meshes:
        obj = bpy.data.objects.new(name + "_part", mesh)
        scene.collection.objects.link(obj)
        obj.parent = root
    return root


def lettering(text, pos, size, mat, angle=0):
    bpy.ops.object.text_add(location=pos, rotation=(angle, 0, 0))
    data = bpy.context.object.data
    data.body, data.size, data.align_x, data.align_y = text, size, "CENTER", "CENTER"
    data.materials.append(mat)
    bpy.ops.object.convert(target="MESH")


dark = material("Graphite", (.016, .024, .045))
white = material("Ceramic", (.84, .865, .93))
steel = material("Steel", (.16, .21, .29))
purple = material("Indigo", (.19, .12, .95))
cyan = material("LED", (.012, .94, .78))
palette = dict(dark=material("Cabinet", (.043, .063, .099)), steel=steel,
               rubber=dark, cyan=cyan, white=white)
r1 = robot()
r1.location, r1.rotation_euler.z = (*START, 0), YAW
floor = material("Tile", (.59, .64, .73))
seam = material("Seam", (.36, .41, .51))
yellow = material("Safety", (1, .52, .026))
box("Raised_floor", (0, 0, -.145), (14.4, 9.6, .29), floor)
box("Foundation", (0, 0, -.33), (14.22, 9.42, .12), steel)
for i in range(-11, 12):
    box("Grid", (i*.6, 0, .001), (.009, 9.6, .002), seam)
for i in range(-7, 8):
    box("Grid", (0, i*.6, .001), (14.4, .009, .002), seam)
for sign in (-1, 1):
    box("Edge", (sign*7.12, 0, .012), (.16, 9.6, .024), steel)
    box("Edge", (0, sign*4.72, .012), (14.4, .16, .024), steel)
    for i in range(-11, 12):
        box("Mark", (i*.6, sign*4.72, .026), (.26, .05, .005), white)
for row, (x, y) in BANKS.items():
    for sign in (-1, 1):
        box("Zone", (x, y+sign*.76, .008), (5.14, .045, .008), yellow)
        box("Zone", (x+sign*2.55, y, .008), (.045, 1.5, .008), yellow)
    lettering(row, (x-2.11, y-1.24, .01), .68, steel)
    box("Cold_aisle", (x+.33, y-1.05, .006), (4.02, .22, .008), steel)
    for i in range(49):
        box("Vent", (x-1.61+i*.081, y-1.05, .012), (.028, .19, .006), seam)
hardware = dict(case=palette["dark"], metal=steel, rubber=dark, led=cyan,
                silver=material("Aluminium", (.42,.49,.59)),
                teal=material("Fibre", (.015,.49,.42)),
                blue=material("Ethernet", (.012,.16,.77)),
                orange=material("Latch", (1,.23,.015)))
models = [cabinet(hardware,i) for i in range(4)]
for index, (key, (x, y)) in enumerate(RACKS.items()):
    rack = place(key, [models[3 if key=="B04" else index%3]], x, y)
    if key == "B04":
        service_parts(rack, hardware)
    box("Header", (x, y-.58, 2.05), (.74, .024, .118), dark)
    lettering(key, (x, y-.596, 2.05), .092, white, pi/2)
    box("State", (x+.294, y-.599, 2.05), (.042, .01, .021), cyan)
for n, x, y, w, d, h in PROPS:
    place("Equipment", template(n, (w, d, h)), x, y)
place("Fan_B04", template(29247, (.4, .25, .18)), 4, 2.08)
bpy.data.objects["Fan_B04"].location.z = .71
box("Dock", (*DOCK, .018), (1.4, 1.25, .035), purple)
for sign in (-1, 1):
    box("Rail", (DOCK[0]+sign*.61, DOCK[1], .066), (.056, 1.15, .07), white)
lettering("DOCK", (*DOCK, .04), .31, white)
all_static = set(scene.objects) - {r1, *r1.children_recursive}
bpy.ops.object.select_all(action="DESELECT")
for obj in all_static:
    obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(ASSETS / "hall.glb"), use_selection=True)
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.wm.usd_export(filepath=str(ASSETS / "geometry.usdc"), root_prim_path="/World",
                      use_instancing=True, export_lights=False)
bpy.ops.wm.save_as_mainfile(filepath=str(ASSETS / "RoboWire.blend"), compress=True)
