"""Framework slit lamp. Run on the saved oak desk or as a standalone prop.

All dimensions in the profile are millimetres. The origin is at the foot.
The desk copy is optimized for its front orbit. Use Lamp.blend for baking
or if the lamp will be viewed from the back.
"""
from importlib.util import module_from_spec, spec_from_file_location
from math import cos, radians, sin, tau
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector


HEIGHT = 495.0
SIDES = 20
POSITION = (.696, .270)
YAW = -28


def finishes():
    def material(name, color, roughness):
        mat = bpy.data.materials.new(name)
        if not mat.node_tree:
            mat.use_nodes = True
        mat.diffuse_color = (*color, 1)
        mat.roughness = roughness
        shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = mat.diffuse_color
        shader.inputs['Roughness'].default_value = roughness
        return mat, shader

    metal, bsdf = material('Lamp | Smoked bronze', (.090, .042, .019), .32)
    metal.metallic = .68
    bsdf.inputs['Metallic'].default_value = metal.metallic
    led, bsdf = material('Lamp | Warm diffuser', (1, .74, .46), .42)
    bsdf.inputs['Emission Color'].default_value = (1, .58, .245, 1)
    bsdf.inputs['Emission Strength'].default_value = 8
    return metal, led


def housing():
    # One continuous shell. Two arcs of the cylinder continue upward as
    # rails. The two curved cutouts join them at the foot and the crown.
    verts, faces, smooth, emit = [], [], [], []

    def vertex(x, y, z):
        verts.append((x * .001, y * .001, z * .001))
        return len(verts) - 1

    def ring(z, radius):
        return [vertex(radius * cos(tau*i/SIDES), radius * sin(tau*i/SIDES), z)
                for i in range(SIDES)]

    def panel(ids, curved=False, luminous=False):
        if curved:
            smooth.append(len(faces))
        if luminous:
            emit.append(len(faces))
        faces.append(ids)

    def band(low, high, curved=False):
        for i in range(len(low) - 1):
            panel((low[i], low[i+1], high[i+1], high[i]), curved)

    def wrap(low, high, curved=False):
        band(low + low[:1], high + high[:1], curved)

    foot = ring(0, 20.6)
    barrel = ring(1.4, 22)
    shoulder = ring(52.5, 22)
    sill = ring(54.5, 20)
    lintel = ring(HEIGHT-6, 20)
    crown = ring(HEIGHT-1.2, 20)
    lid = ring(HEIGHT, 18.8)
    panel(foot[::-1])
    wrap(foot, barrel)
    wrap(barrel, shoulder, True)
    wrap(shoulder, sill)
    wrap(lintel, crown, True)
    wrap(crown, lid)
    panel(lid)

    # The 54-degree sector endpoints leave a clear window on both sides.
    for indices in (range(7, 14), (17, 18, 19, 0, 1, 2, 3)):
        band([sill[i] for i in indices], [lintel[i] for i in indices], True)

    def throat(r, z):
        # Both paths run from the front to the back. The diffuser wraps
        # around the inner left rail. The open air gap remains 14.85 mm.
        left = [r[13], vertex(-10.9, -14.75, z), vertex(-10.9, -10.4, z),
                vertex(-4, -2.1, z), vertex(-4, 5.4, z),
                vertex(-10.9, 12.7, z), vertex(-10.9, 14.75, z), r[7]]
        right = [r[17], vertex(10.85, -14.75, z), vertex(10.85, 14.75, z), r[3]]
        opening = r[13:17] + right[:-1] + r[3:7] + left[:0:-1]
        return left, right, opening

    left, right, floor = throat(sill, 54.5)
    left_top, right_top, ceiling = throat(lintel, HEIGHT-6)
    panel(floor)
    panel(ceiling[::-1])
    for i in range(len(left)-1):
        panel((left[i], left[i+1], left_top[i+1], left_top[i]), luminous=2 <= i <= 4)
    band(right[::-1], right_top[::-1])

    mesh = bpy.data.meshes.new('Lamp | Hollow extrusion')
    mesh.from_pydata(verts, [], faces)
    for mat in finishes():
        mesh.materials.append(mat)
    for i in smooth:
        mesh.polygons[i].use_smooth = True
    for i in emit:
        mesh.polygons[i].material_index = 1
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    if not all(e.is_contiguous for e in bm.edges) or bm.calc_volume(signed=True) <= 0:
        raise ValueError('Lamp shell is open or inverted')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def build_lamp(group):
    obj = bpy.data.objects.new('Lamp', housing())
    group.objects.link(obj)
    obj.color = obj.data.materials[0].diffuse_color
    return obj


def trim_for_desk(obj):
    # Use the same visibility bounds as the other optimized accessories.
    text = getattr(bpy.context.space_data, 'text', None)
    source = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
    spec = spec_from_file_location('fw_visibility', Path(source).with_name('export_web.py'))
    web = module_from_spec(spec)
    spec.loader.exec_module(web)
    mesh = obj.data
    points = [obj.matrix_world @ v.co for v in mesh.vertices]
    keep = []
    for tri in mesh.loop_triangles:
        if all(mesh.vertices[i].co.z == 0 for i in tri.vertices):
            continue
        if tri.material_index or not web.always_facing_away(*(points[i] for i in tri.vertices)):
            keep.append(tri)
    obj.data = web.subset(obj.name, mesh, keep)
    if not mesh.users:
        bpy.data.meshes.remove(mesh)


def place_lamp(scene, height):
    if 'Lamp' in scene.objects:
        raise ValueError('This scene already has a lamp')
    group = bpy.data.collections.new('08 Lamp')
    scene.collection.children.link(group)
    obj = build_lamp(group)
    obj.location = (*POSITION, height)
    obj.rotation_euler.z = radians(YAW)
    bpy.context.view_layer.update()
    if scene.get('geometry_optimized'):
        trim_for_desk(obj)
    return obj


def setup_view(obj, standalone):
    ctx = bpy.context
    for other in ctx.selected_objects:
        other.select_set(False)
    ctx.view_layer.objects.active = obj
    for area in ctx.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        space = area.spaces.active
        space.shading.type = 'MATERIAL'
        space.overlay.show_floor = space.overlay.show_cursor = False
        space.overlay.show_axis_x = space.overlay.show_axis_y = False
        space.overlay.show_relationship_lines = False
        space.overlay.show_outline_selected = True
        view = space.region_3d
        view.view_perspective = 'ORTHO' if standalone else 'PERSP'
        view.view_rotation = Euler((radians(85 if standalone else 78), 0,
                                    radians(16 if standalone else 0))).to_quaternion()
        view.view_location = (0, 0, HEIGHT * .0005 if standalone else .92)
        view.view_distance = .98 if standalone else 1.65


def main():
    ctx = bpy.context
    scene = ctx.scene
    standalone = 'Desk_Top' not in scene.objects
    if ctx.mode != 'OBJECT':
        raise RuntimeError('Switch to Object Mode first')
    if standalone:
        if bpy.app.background and not bpy.data.filepath and scene.objects:
            # CLI startup only. Never clear an artist's open scene.
            bpy.ops.wm.read_factory_settings(use_empty=True)
            scene = bpy.context.scene
        if scene.objects or scene.collection.children:
            scene = bpy.data.scenes.new('Lamp')
            ctx.window.scene = scene
        scene.name = 'Lamp'
        scene.unit_settings.system = 'METRIC'
        obj = build_lamp(scene.collection)
    else:
        top = scene.objects['Desk_Top']
        obj = place_lamp(scene, max((top.matrix_world @ Vector(c)).z for c in top.bound_box))
    ctx.view_layer.update()
    setup_view(obj, standalone)
    print('Lamp triangles', len(obj.data.loop_triangles))
    if bpy.app.background:
        output = Path(__file__).with_name('Lamp.blend' if standalone else 'Framework_v12_lamp.blend')
        if output.exists():
            raise FileExistsError(output)
        if any(ob.type in {'LIGHT', 'CAMERA'} for ob in bpy.data.objects):
            raise RuntimeError('Use a camera-free and light-free file or empty startup scene')
        bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True)


if __name__ == '__main__':
    main()
