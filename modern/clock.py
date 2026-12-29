"""Add the desk clock to the solid monitor scene in background Blender."""
from math import cos, sin, pi
from pathlib import Path
import runpy

import bpy


WIDTH, HEIGHT, DEPTH = .155, .071, .046
RADIUS, FOOT = .0215, .0018
FRONT = -DEPTH / 2


def contour(y, inset):
    # The same rounded profile defines both the bezel and the display edge.
    x, z = WIDTH/2-RADIUS, HEIGHT/2-RADIUS
    r = RADIUS-inset
    return [(sx*x+r*cos(t), y, sz*z+r*sin(t))
            for i, (sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in ((i+j/5)*pi/2 for j in range(6))]


def mesh(group, root, name, verts, faces, material, height):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.parent = root
    obj.location.z = height
    return obj


def case(group, root, carbon, glass):
    rings = [contour(y, inset) for y, inset in (
        (-FRONT,.001), (FRONT+.003,0), (FRONT+.0006,.001),
        (FRONT,.0032), (FRONT+.0009,.0044))]
    n = len(rings[0])
    faces = []
    # The rear cap is outside the frontal viewing range.
    for start in range(0, n*(len(rings)-1), n):
        for i in range(n):
            a, b = start+i, start+(i+1)%n
            faces.append((a,b,b+n,a+n))
    mid = FOOT + HEIGHT/2
    body = mesh(group, root, 'Clock_Case', [v for ring in rings for v in ring],
                faces, carbon, mid)
    for poly in body.data.polygons:
        poly.use_smooth = True
    body.modifiers.new('Soft rim', 'WEIGHTED_NORMAL').weight = 25
    # Keep the blank face independent for a possible Three.js time display.
    panel = mesh(group, root, 'Clock_Display', rings[-1], [tuple(range(n))], glass, mid)
    uv = panel.data.uv_layers.new(name='UVMap')
    for loop, (x, _, z) in zip(uv.data, rings[-1]):
        loop.uv = (.5+x/(WIDTH-.0088), .5+z/(HEIGHT-.0088))


def controls(group, root, trim):
    verts, faces = [], []
    def pad(x, half_w, half_d, z, h, taper, top):
        start = len(verts)
        for offset, inset in ((0,0), (h,taper)):
            verts.extend((x+sx*(half_w-inset), sy*(half_d-inset), z+offset)
                         for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)))
        for i in range(4):
            a,b = start+i, start+(i+1)%4
            faces.append((a,b,b+4,a+4))
        if top:
            faces.append(tuple(range(start+4,start+8)))

    # Three low buttons and two feet. Omit the hidden contact surfaces.
    for x, width in ((-.0335,.012), (0.,.050), (.0335,.012)):
        pad(x,width/2,.005,HEIGHT+FOOT,.0012,.0007,True)
    for x in (-.055,.055):
        pad(x,.0027,.014,0.,FOOT+.0005,-.0004,False)
    mesh(group, root, 'Clock_Buttons_Feet', verts, faces, trim, 0.)


def build_clock(scene):
    if 'Clock' in scene.objects:
        raise ValueError('The scene already has a clock')
    shelf = scene.objects['Riser_Shelf']
    carbon = scene.objects['Monitor_Bezel'].active_material
    trim = scene.objects['Riser_Supports'].active_material
    here = Path(__file__).resolve().parent
    rgb = runpy.run_path(str(here/'style.py'))['rgb']
    solid = runpy.run_path(str(here/'solid.py'))['make_solid']
    glass = solid('Clock | Smoked glass', rgb('100d13'))
    shader = next(n for n in glass.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = .20
    group = bpy.data.collections.new('04 Clock')
    scene.collection.children.link(group)
    root = bpy.data.objects.new('Clock', None)
    group.objects.link(root)
    root.parent = shelf
    root.empty_display_size = .015
    root.location = (shelf.dimensions.x/2-WIDTH/2-.040,
                     -shelf.dimensions.y/2+DEPTH/2+.050, shelf.dimensions.z/2)
    case(group, root, carbon, glass)
    controls(group, root, trim)
    bpy.context.view_layer.update()
    return root


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run on the saved monitor scene in background Blender.')
    src = Path(bpy.data.filepath)
    output = src.with_name(src.stem+'_Clock.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    build_clock(scene)
    scene.name = 'Framework Modern | Desk, monitor and clock'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the desk with clock')
