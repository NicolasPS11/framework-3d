"""Framework | Blender 5.3 | Run in the Text Editor with Alt+P.

Build geometry only. A populated scene is preserved and a new one is opened.
All measurements are in metres. The front of the desk faces -Y.
"""

import math

import bpy
from mathutils import Euler


# Overall dimensions (including the top).
WIDTH, DEPTH, HEIGHT = 1.60, 0.75, 0.75
TOP_THICKNESS = 0.040
TOP_BEVEL = 0.004

# Leg centres measured in from the tabletop edges at the upper joint.
INSET_X, INSET_Y = 0.135, 0.112
SPLAY_X, SPLAY_Y = 0.090, 0.065
LEG_TOP, LEG_FOOT = 0.068, 0.038
LEG_BEVEL = 0.003

# Recessed apron, behind the centre line.
BEAM_DEPTH, BEAM_HEIGHT = 0.045, 0.080
BEAM_BEVEL = 0.002
WALL_WIDTH, WALL_HEIGHT = 6.0, 4.0
WALL_GAP = 0.10
BEVEL_SEGMENTS = 2


def collection(scene, name):
    group = bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group


def rectangle(width, depth, z, x=0.0, y=0.0):
    return [(x + sx * width / 2, y + sy * depth / 2, z)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def make_mesh(group, name, points, faces, location, parent=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


def solid(group, root, name, bottom, top, location, radius):
    # Flat end caps let the splayed legs sit flush against the tabletop.
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    for i in range(4):
        j = (i + 1) % 4
        faces.append((i, j, j + 4, i + 4))
    obj = make_mesh(group, name, bottom + top, faces, location, root)
    for face in obj.data.polygons:
        face.use_smooth = True
    bevel = obj.modifiers.new("Edge radius", 'BEVEL')
    bevel.width = radius
    bevel.segments = BEVEL_SEGMENTS
    bevel.limit_method = 'ANGLE'
    bevel.harden_normals = True
    normals = obj.modifiers.new("Flat panels", 'WEIGHTED_NORMAL')
    normals.keep_sharp = True
    return obj


def build_desk(group):
    root = bpy.data.objects.new("Desk", None)
    root.empty_display_size = 0.06
    group.objects.link(root)
    joint = HEIGHT - TOP_THICKNESS
    half = TOP_THICKNESS / 2
    solid(group, root, "Desk_Top",
          rectangle(WIDTH, DEPTH, -half), rectangle(WIDTH, DEPTH, half),
          (0, 0, HEIGHT - half), TOP_BEVEL)

    x_joint = WIDTH / 2 - INSET_X
    y_joint = DEPTH / 2 - INSET_Y
    for sx, side in ((-1, "L"), (1, "R")):
        for sy, row in ((-1, "Front"), (1, "Rear")):
            # Each leg pivots about its upper joint.
            solid(group, root, f"Desk_Leg_{row}_{side}",
                  rectangle(LEG_FOOT, LEG_FOOT, -joint, sx*SPLAY_X, sy*SPLAY_Y),
                  rectangle(LEG_TOP, LEG_TOP, 0),
                  (sx*x_joint, sy*y_joint, joint), LEG_BEVEL)

    span = 2 * x_joint - LEG_TOP
    half = BEAM_HEIGHT / 2
    solid(group, root, "Desk_Beam",
          rectangle(span, BEAM_DEPTH, -half), rectangle(span, BEAM_DEPTH, half),
          (0, y_joint, joint - half), BEAM_BEVEL)


def build_wall(group):
    # One vertical quad, normal facing the desk. Extend below the feet.
    x, z = WALL_WIDTH / 2, WALL_HEIGHT / 2
    make_mesh(group, "Wall", [(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)],
              [(0, 1, 2, 3)], (0, DEPTH / 2 + WALL_GAP, HEIGHT))


def main():
    context = bpy.context
    if context.mode != 'OBJECT':
        raise RuntimeError("Switch to Object Mode before running this script.")
    scene = context.scene
    if scene.objects or scene.collection.children or bpy.data.filepath:
        scene = bpy.data.scenes.new("Framework")
        context.window.scene = scene
    scene.name = "Framework"
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    build_desk(collection(scene, "01 Desk"))
    build_wall(collection(scene, "02 Background"))
    context.view_layer.update()

    # Frame the modeling viewport only. No camera, lights or floor.
    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            view = space.region_3d
            view.view_perspective = 'PERSP'
            view.view_rotation = Euler((math.radians(78), 0, math.radians(16))).to_quaternion()
            view.view_location = (0, 0, HEIGHT * 0.53)
            view.view_distance = 2.0
    print("Framework | Desk and wall ready")


if __name__ == "__main__":
    main()
