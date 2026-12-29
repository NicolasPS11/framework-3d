"""Three untitled hardbacks for the right bay of the Modern riser."""
from math import cos, radians, sin
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent
# Bottom to top. Dimensions and offsets in mm. Turn the middle book to show pages.
STACK = (
    # color, width, depth, height, x, y, yaw
    ('GOLD',   229, 158, 26,  0,  0,  -2),
    ('ORANGE', 213, 147, 20,  4, -3, 184),
    ('RED',    198, 134, 24, -6, -6,  -5),
)


def build(scene):
    if 'Books' in scene.objects:
        raise ValueError('Books already present')
    desk = scene.objects['Desk']
    stripes = runpy.run_path(str(HERE / 'mouse_pad.py'))
    rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
    paper = rgb('F4E8D1')
    vertices, faces, colors, groups = [], [], [], {}

    def face(indices, color):
        faces.append(tuple(indices))
        colors.append(color)

    def hardback(name, width, depth, h, dx, dy, yaw, base):
        color = rgb(stripes[name])
        w, d, c = width/2, depth/2, 2.5
        cs, sn = cos(radians(yaw)), sin(radians(yaw))
        start = len(vertices)

        def point(x, y, z):
            vertices.append(((dx+x*cs-y*sn)*.001, (dy+x*sn+y*cs)*.001, (base+z)*.001))
            return len(vertices)-1

        # A single folded jacket with two small chamfers along the spine.
        profile = [(-d+3,0), (d,0), (d,c), (-d+c,c), (-d+c,h-c),
                   (d,h-c), (d,h), (-d+3,h), (-d,h-3), (-d,3)]
        left, right = [[point(x,y,z) for y,z in profile] for x in (-w,w)]
        face(reversed(left), color)
        face(right, color)
        for i in range(len(profile)):
            if base == 0 and i == 1:
                continue  # Against the desktop.
            face((left[i-1],left[i],right[i],right[i-1]), color)

        # Only three page edges are exposed between the boards.
        edge = [(-w+2,-d+c),(w-2,-d+c),(w-2,d-2),(-w+2,d-2)]
        low, high = [[point(x,y,z) for x,y in edge] for z in (c,h-c)]
        for i in (1,2,3):
            j = (i+1)%4
            face((low[i], low[j], high[j], high[i]), paper)
        groups[name.title()] = list(range(start,len(vertices)))

    height = 0
    for book in STACK:
        hardback(*book, base=height)
        height += book[3]

    mesh = bpy.data.meshes.new('Framework | Hardbacks')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    attr = mesh.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    for poly, color in zip(mesh.polygons, colors):
        for i in poly.loop_indices:
            attr.data[i].color = color
    mesh.color_attributes.active_color = attr
    mesh.materials.append(scene.objects['Mouse_Pad_Print'].active_material)

    group = bpy.data.collections.new('16 Books')
    scene.collection.children.link(group)
    stack = bpy.data.objects.new('Books', mesh)
    group.objects.link(stack)
    stack.parent = desk
    stack.location = (.336, .154, desk['surface_z'])
    for name, indices in groups.items():
        stack.vertex_groups.new(name=name).add(indices, 1, 'REPLACE')
    bpy.context.view_layer.update()
    return stack


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Sony camera scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Books.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Books'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the books scene')
