"""Add the wireless mouse to the optimized desk in background Blender."""
from math import cos, sin, radians
from pathlib import Path
import runpy

import bpy


def mouse_mesh(pad):
    # Millimetres, nose toward the monitor. One solid-color mesh and material.
    vertices, faces, paint = [], [], []
    shell, keys, base = '242429', '39393e', '1d1d21'
    seam, tire, trim, silver = '0e0e11', '28282b', '58595d', '929397'

    def point(x, y, z):
        vertices.append((x*.001, y*.001, z*.001))
        return len(vertices)-1

    def face(indices, color, smooth=True):
        faces.append(indices)
        paint.append((color, smooth))

    # Cross-sections from the palm to the click tips, with a narrow break
    # between palm and keys. The underside rests directly on the mat.
    # y, half width, shoulder height, crown height
    sections = [
        (-58.5, 7, 10, 12), (-55, 17, 15, 22), (-46, 25.5, 19, 31),
        (-30, 30.5, 21, 37), (-13, 31, 21, 38), (2, 30.5, 20, 36.5),
        (3.2, 30.5, 20, 36.3), (20, 30.2, 17, 32), (39, 30, 13, 25),
        (53, 26, 10, 19), (58.5, 13, 9, 16),
    ]
    rows = []
    for y, w, side, top in sections:
        channel = 4.4 if y >= -13 else min(w*.22, 4.4)
        half = [(w*.86, y*.91, 0), (w*.99, y*.98, side*.52),
                (w, y, side-1), (w, y, side),
                (w*.78, y, side+.61*(top-side)), (channel, y, top)]
        left = [point(-x, yy, z) for x, yy, z in half]
        right = [point(x, yy, z) for x, yy, z in half]
        rows.append(left + right[::-1])
    for (y, *_), a, b in zip(sections, rows, rows[1:]):
        panel = seam if y == 2 else keys if y > 2 else shell
        center = seam if y >= -13 else shell
        colors = (base, shell, seam, panel, panel, center, panel, panel, seam, shell, base)
        for k, color in enumerate(colors):
            face((a[k], a[k+1], b[k+1], b[k]), color, color != seam)
    face(rows[0][::-1], shell)
    face(rows[-1], base)

    # Only the exposed arc of the rubber wheel, with a chamfer on each side.
    wheel = []
    for angle in range(-60, 101, 20):
        t = radians(angle)
        wheel.append([point(x, 30+r*sin(t), 24.6+r*cos(t))
                      for x, r in ((-3.6, 9), (-2.7, 10), (2.7, 10), (3.6, 9))])
    for a, b in zip(wheel, wheel[1:]):
        for k in range(3):
            face((a[k], a[k+1], b[k+1], b[k]), tire if k == 1 else trim, False)
    face([row[0] for row in wheel], tire, False)
    face([row[-1] for row in reversed(wheel)], tire, False)

    # The DPI switch follows the slope of the palm.
    outline = [(-2,-5), (2,-5), (3,-4), (3,4), (2,5), (-2,5), (-3,4), (-3,-4)]
    def switch(scale, height):
        return [point(x*scale, -3+y*scale, 37-.10*y*scale+height) for x,y in outline]

    lower, upper = switch(1, -.5), switch(.87, 1.45)
    for i in range(8):
        face((lower[i-1], lower[i], upper[i], upper[i-1]), tire)
    face(upper, trim, False)

    # Two thumb switches on the left side. The inner faces are buried.
    for start, end, x, z, slope in [(-11, 3, -30.8, 16, -.07), (6, 21, -30.4, 15, -.16)]:
        def button(depth, inset):
            return [point(x-depth, y, z+slope*(y-start)+dz)
                    for y, dz in ((start+inset, 2-inset), (end-inset, 2-inset),
                                  (end-inset, -2+inset), (start+inset, -2+inset))]
        inside, outside = button(-.7, 0), button(1.1, .55)
        for i in range(4):
            face((inside[i-1], inside[i], outside[i], outside[i-1]), seam, False)
        face(outside, silver, False)

    data = bpy.data.meshes.new('Mouse | Wireless')
    data.from_pydata(vertices, [], faces)
    rgb = runpy.run_path(str(Path(__file__).with_name('style.py')))['rgb']
    colors = data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    for poly, (swatch, smooth) in zip(data.polygons, paint):
        poly.use_smooth = smooth
        color = rgb(swatch)
        for i in poly.loop_indices:
            colors.data[i].color = color
    data.color_attributes.active_color = colors
    material = pad.active_material.copy()
    material.name = 'Mouse | Satin plastic'
    material.diffuse_color = rgb(shell)
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = .49
    data.materials.append(material)
    data.update()
    return data


def build_mouse(scene):
    if 'Mouse' in scene.objects:
        raise ValueError('Mouse already present')
    pad = scene.objects['Mouse_Pad']
    group = bpy.data.collections.new('09 Mouse')
    scene.collection.children.link(group)
    mouse = bpy.data.objects.new('Mouse', mouse_mesh(pad))
    group.objects.link(mouse)
    mouse.parent = pad
    mouse.location = (pad.dimensions.x*.31, -.015, pad.dimensions.z)
    mouse.rotation_euler.z = radians(5)
    bpy.context.view_layer.update()
    return mouse


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved optimized desk.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Mouse.blend')
    if output.exists():
        raise FileExistsError(output)
    build_mouse(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Mouse'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the mouse scene')
