"""Framework v11. Run on v10_materials in Blender, after materials.py.

Interactive use updates the current scene in memory. Background use saves
a separate version without changing the input file.

Color sources (CC0)
https://polyhaven.com/a/oak_veneer_02
https://ambientcg.com/view?id=Wallpaper001A
"""
import importlib.util
from pathlib import Path

import bpy


def helpers(folder):
    spec = importlib.util.spec_from_file_location('framework_finishes', folder / 'materials.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def packed_color(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    if tuple(image.size) != (1024, 1024):
        raise ValueError(f'Expected a 1K color map at {path}')
    image.colorspace_settings.name = 'sRGB'
    image.pack()
    image.filepath = '//Materials/Originals/' + path.name
    return image


def map_surface(mesh, label, project):
    layer = mesh.uv_layers.new(name=label)
    for face in mesh.polygons:
        for i in face.loop_indices:
            p = mesh.vertices[mesh.loops[i].vertex_index].co
            layer.data[i].uv = project(p, face.normal)
    mesh.uv_layers.active = layer
    layer.active_render = True


def oak_uv(p, normal):
    # Lay the grain along the width and fold it over the long rounded edge.
    # On the end strips the grain runs along the depth of the desktop.
    x, y, z = p
    if abs(normal.x) > max(abs(normal.y), abs(normal.z)):
        return (.5 + y / 1.6, .64 + z / 1.25)
    if abs(normal.y) > .01:
        v = (.371 + .02 - z + (abs(y) - .371) * (.8 if z > 0 else -.8))
        y = v if normal.y > 0 else -v
    return (.5 + x / 1.6, .5 + y / 1.25)


def solid_pots(pots, lib):
    clay = lib.finish('Ceramic | Burnt terracotta', 'C66B46', .34)
    blue = lib.finish('Ceramic | Lagoon', '447578', .265)
    previous = {o.active_material for o in pots}
    images = {n.image for mat in previous for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE'}
    for pot in pots:
        mat = clay if pot.active_material.name.endswith('Sand') else blue
        lib.assign(pot, mat, per_object=True)
    for mesh in {o.data for o in pots}:
        # Replace the underlying slot as well as the object overrides. Otherwise
        # the linked mesh keeps the unused porcelain texture in the file.
        mesh.materials[0] = blue
        uv = mesh.uv_layers.get('Porcelain')
        if uv:
            mesh.uv_layers.remove(uv)
    for mat in previous:
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    for image in images:
        if image.users == 0:
            bpy.data.images.remove(image)


def apply(scene, root):
    lib = helpers(root)
    folder = root / 'Materials' / 'Originals'
    top, wall = scene.objects['Desk_Top'], scene.objects['Wall']
    bars = [o for o in scene.objects if o.name.startswith('Desk_Leg_') or o.name == 'Desk_Beam']
    pots = [o for o in scene.objects if o.name.endswith(' | Pot')]
    if (len(pots) != 8 or len(bars) != 5 or
            any(o.material_slots for o in [top, wall, *bars]) or
            any(not o.active_material or o.active_material.name not in
                ('Porcelain | Ivory', 'Porcelain | Sand') for o in pots)):
        raise ValueError('Expected the Framework v10 desk and eight porcelain planters')
    oak = packed_color(folder / 'oak_veneer_02_diff_1k.jpg')
    paper = packed_color(folder / 'Wallpaper001A_1K-JPG_Color.jpg')
    frame = lib.finish('Desk | Carbon black powder coat', '242529', .43)
    for bar in bars:
        lib.assign(bar, frame)
    map_surface(top.data, 'Oak veneer', oak_uv)
    lib.assign(top, lib.finish('Desk | Honey oak', 'C89464', .42, oak, 'F0E2D4'))
    map_surface(wall.data, 'Paper', lambda p, n: (.5 + p.x / 1.3, .5 + p.z / 1.3))
    lib.assign(wall, lib.finish('Wall | Warm stone wallpaper', 'C9C1B5', .88, paper, 'E2D9CE'))
    solid_pots(pots, lib)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    source = Path(bpy.data.filepath)
    output = source.with_name('Framework_v11_oak.blend')
    if bpy.app.background and output.exists():
        raise FileExistsError(output)
    apply(bpy.context.scene, source.parent)
    if bpy.app.background:
        bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True)
