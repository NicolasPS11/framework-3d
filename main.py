"""Framework assembly. Open this file in Blender's Text Editor and press Alt+P.

Keep all part modules, Logo_FrameWork_1.svg and Mug_logo.png beside this script.
"""

from importlib.util import module_from_spec, spec_from_file_location
from math import radians
from pathlib import Path

import bpy
from mathutils import Euler


def load_part(name):
    # Read the sibling modules afresh on every Text Editor run, even after edits.
    text = getattr(bpy.context.space_data, "text", None)
    source = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
    path = Path(source).resolve().with_name(name + ".py")
    spec = spec_from_file_location("framework_" + name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


desk = load_part("desk")
monitor = load_part("monitor")
keyboard = load_part("keyboard")
mouse = load_part("mouse")
succulents = load_part("succulents")
coaster = load_part("coaster")
lamp = load_part("lamp")

WALL_WIDTH, WALL_HEIGHT, WALL_GAP = 6.0, 4.0, 0.10
MONITOR_Y = 0.145
KEYBOARD_X, KEYBOARD_Y = -0.100, -0.135
MOUSE_X, MOUSE_Y = 0.155, -0.135
COASTER_X, COASTER_Y = -0.365, -0.205

# Centre X, centre Y and pot diameter in metres, then rotation in degrees.
PLANTS = {
    "Stacked jade":   (-.590,  .135, .135, -18),
    "Sedum":          (-.695,  .045, .093,  38),
    "Blue rosette":   (-.473,  .050, .116, -25),
    "Barrel cactus":  (-.551, -.067, .076,  11),
    "Spear":          ( .588,  .150, .134,  32),
    "Cluster cactus": ( .701,  .060, .097, -20),
    "Column cactus":  ( .458,  .154, .093,  18),
    "Moonstones":     ( .523, -.040, .087, -12),
}


def collection(scene, name):
    group = bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group


def build_wall(group):
    x, z = WALL_WIDTH / 2, WALL_HEIGHT / 2
    mesh = bpy.data.meshes.new("Wall")
    mesh.from_pydata([(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)],
                     [], [(0, 1, 2, 3)])
    mesh.update()
    wall = bpy.data.objects.new("Wall", mesh)
    wall.location = (0, desk.DEPTH / 2 + WALL_GAP, desk.HEIGHT)
    group.objects.link(wall)


def arrange_plants(group):
    shared = succulents.planter()
    for name, (x, y, diameter, angle) in PLANTS.items():
        pot = succulents.build_succulent(group, name, shared)
        pot.location = (x, y, desk.HEIGHT)
        pot.rotation_euler.z = radians(angle)
        pot.scale = (diameter / .09,) * 3


def main():
    context = bpy.context
    if context.mode != 'OBJECT':
        raise RuntimeError("Switch to Object Mode before running main.py.")
    scene = context.scene
    if scene.objects or scene.collection.children or bpy.data.filepath:
        scene = bpy.data.scenes.new("Framework")
        context.window.scene = scene
    scene.name = "Framework"
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    desk.build_desk(collection(scene, "01 Desk"))
    build_wall(collection(scene, "02 Background"))
    display = monitor.build_monitor(collection(scene, "03 Monitor"))
    display.location = (0, MONITOR_Y, desk.HEIGHT)
    board = keyboard.build_keyboard(collection(scene, "04 Keyboard"))
    board.location = (KEYBOARD_X, KEYBOARD_Y, desk.HEIGHT)
    pointer = mouse.build_mouse(collection(scene, "05 Mouse"))
    pointer.location = (MOUSE_X, MOUSE_Y, desk.HEIGHT)
    arrange_plants(collection(scene, "06 Succulents"))
    holder = coaster.build_set(collection(scene, "07 Coaster and cup"))
    holder.location = (COASTER_X, COASTER_Y, desk.HEIGHT)
    lamp.place_lamp(scene, desk.HEIGHT)
    context.view_layer.update()

    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = True
            space.overlay.show_floor = False
            space.overlay.show_extras = False
            space.overlay.show_relationship_lines = False
            space.overlay.show_cursor = False
            space.overlay.show_axis_x = False
            space.overlay.show_axis_y = False
            space.shading.type = 'SOLID'
            space.shading.color_type = 'TEXTURE'
            view = space.region_3d
            view.view_perspective = 'PERSP'
            view.view_rotation = Euler((radians(80), 0, radians(13))).to_quaternion()
            view.view_location = (0, 0, 0.65)
            view.view_distance = 2.38


if __name__ == "__main__":
    main()
