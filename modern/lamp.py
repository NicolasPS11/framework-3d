"""Add a small ivory task lamp to the rear left corner of the Modern desk."""
from math import cos, sin, radians, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent


class Part:
    """Build a surface from circular sections in millimetres."""

    def __init__(self):
        self.points, self.faces, self.shading = [], [], []

    def ring(self, center, radius, count, tilt=0):
        # Tilt the section normal from +Z toward +X through the elbow.
        start = len(self.points)
        for i in range(count):
            t = i*tau/count
            offset = Vector((cos(tilt)*cos(t), sin(t), -sin(tilt)*cos(t)))
            self.points.append(tuple((Vector(center)+radius*offset)*.001))
        return tuple(range(start, start+count))

    def face(self, indices, smooth=False, material=0):
        self.faces.append(tuple(indices))
        self.shading.append((smooth, material))

    def join(self, a, b, smooth=True):
        for i in range(len(a)):
            self.face((a[i-1], a[i], b[i], b[i-1]), smooth)

    def object(self, name, collection, parent, materials):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        for material in materials:
            mesh.materials.append(material)
        for polygon, (smooth, index) in zip(mesh.polygons, self.shading):
            polygon.use_smooth = smooth
            polygon.material_index = index
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        obj.parent = parent
        return obj


def stand():
    part = Part()
    # Low circular foot with a rolled edge. Its underside sits on the desk.
    bottom = part.ring((0,0,0), 74, 20)
    rim = part.ring((0,0,8), 74, 20)
    top = part.ring((0,0,10), 72, 20)
    part.join(bottom, rim)
    part.join(rim, top)
    part.face(top)

    stem = part.ring((0,0,10), 5.6, 8)
    for degrees in (0, 22.5, 45, 67.5, 90):
        a = radians(degrees)
        center = (17-17*cos(a), 0, 466+17*sin(a))
        section = part.ring(center, 5.6, 8, a)
        part.join(stem, section)
        stem = section
    part.join(stem, part.ring((41,0,483), 5.6, 8, radians(90)))
    return part


def shade():
    part = Part()
    # The local axis points from the hinge to the recessed diffuser.
    back = part.ring((0,0,0), 16, 16)
    neck = part.ring((0,0,3), 19, 16)
    lip = part.ring((0,0,150), 33, 16)
    inside = part.ring((0,0,150), 31, 16)
    glass = part.ring((0,0,146), 30.6, 16)
    part.face(reversed(back))
    part.join(back, neck)
    part.join(neck, lip)
    part.join(lip, inside, False)
    part.join(inside, glass)
    part.face(glass, material=1)

    # Small raised push button on the upper face of the shade.
    button = part.ring((-28.6,0,119), 4.3, 8, radians(-90))
    cap = part.ring((-31.5,0,119), 3.8, 8, radians(-90))
    part.join(button, cap)
    part.face(cap)
    return part


def build(scene):
    if 'Desk_Lamp' in scene.objects:
        raise ValueError('Desk lamp already present')
    desk = scene.objects['Desk']
    group = bpy.data.collections.new('17 Desk lamp')
    scene.collection.children.link(group)
    solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
    rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
    ivory = solid('Lamp | Satin ivory', rgb('EFE9E0'))
    diffuser = solid('Lamp | Warm diffuser', rgb('FFE8C7'))
    for material, roughness in ((ivory,.41), (diffuser,.72)):
        shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Roughness'].default_value = material.roughness = roughness
    # Give the lens a warm appearance without adding a scene light.
    shader = next(n for n in diffuser.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Emission Color'].default_value = rgb('FFDA9E')
    shader.inputs['Emission Strength'].default_value = .85

    lamp = stand().object('Desk_Lamp', group, desk, [ivory])
    lamp.location = (-.675, .2825, desk['surface_z'])
    lamp.rotation_euler.z = radians(-39)
    head = shade().object('Lamp_Shade', group, lamp, [ivory, diffuser])
    head.location = (.033, 0, .486)
    head.rotation_euler.y = radians(131)
    bpy.context.view_layer.update()
    return lamp


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Modern roughness scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Lamp.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Desk lamp'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the lamp scene')
