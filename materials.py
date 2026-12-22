"""Apply Framework's first material pass to a saved v09 scene.

Run in the Blender text editor for an in-memory update. Background mode
writes a new copy beside the input. Never exports or rebuilds geometry.
"""
from math import atan2, tau
from pathlib import Path
from zipfile import ZipFile

import bpy
from mathutils import Vector


def rgba(code):
    def linear(c):
        x = c / 255
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    return (*map(linear, bytes.fromhex(code.lstrip('#'))), 1)


def color_maps(folder):
    def packed(path):
        im = bpy.data.images.load(str(path), check_existing=False)
        im.colorspace_settings.name = 'sRGB'
        if tuple(im.size) != (1024, 1024):
            raise ValueError(f"Unexpected image size for {path.name}")
        im.pack()
        im.filepath = '//Materials/Originals/' + path.name
        return im

    # Only the color map is needed from the ceramic material package.
    with ZipFile(folder / 'Porcelain001_1K-JPG.zip') as archive:
        path = folder / 'Porcelain001_1K-JPG_Color.jpg'
        if not path.exists():
            path.write_bytes(archive.read(path.name))
        ceramic = packed(path)
    return (ceramic, packed(folder / 'cheiridopsis_succulent_diff_1k.jpg'),
            packed(folder / 'potted_plant_04_diff_1k.jpg'))


def finish(name, color, roughness, image=None, tint=None):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = rgba(color)
    mat.roughness = roughness
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = roughness
    base = shader.inputs['Base Color']
    base.default_value = mat.diffuse_color
    if image:
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = shader.location + Vector((-580, 0))
        # Keep the source image intact. A constant factor tints each cultivar.
        mix = tree.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.location = shader.location + Vector((-240, 0))
        mix.inputs[0].default_value = 1
        mix.inputs[7].default_value = rgba(tint or color)
        tree.links.new(tex.outputs['Color'], mix.inputs[6])
        tree.links.new(mix.outputs[2], base)
        tree.nodes.active = tex
    return mat


def assign(ob, mat, per_object=False):
    if not ob.material_slots:
        ob.data.materials.append(mat)
    if per_object:
        ob.material_slots[0].link = 'OBJECT'
    ob.material_slots[0].material = mat
    ob.color = mat.diffuse_color


def pot_uv(mesh):
    # Stretch the top of the cylindrical projection over the rolled lip.
    uv = mesh.uv_layers.new(name='Porcelain')
    def height(p):
        if p.xy.length < .0331 and p.z > .05:
            return .94 + (.0583 - p.z) * 10
        return .02 + p.z * 14.5 + max(0, .038 - p.xy.length) * 12 * (p.z > .056)
    for face in mesh.polygons:
        for i in face.loop_indices:
            p = mesh.vertices[mesh.loops[i].vertex_index].co
            # The seam lies on the back. Wrapping is enabled on the image.
            u = .5 + atan2(p.x, -p.y) / tau
            if face.center.x < 0 and u > .95:
                u -= 1
            uv.data[i].uv = (u, height(p))


def islands(mesh):
    links = [set() for _ in mesh.vertices]
    for edge in mesh.edges:
        i, j = edge.vertices
        links[i].add(j)
        links[j].add(i)
    remaining = set(range(len(links)))
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        group = [seed]
        for i in group:
            for j in sorted(links[i] & remaining):
                remaining.remove(j)
                group.append(j)
        yield group


def foliage_uv(mesh, style):
    # Pixel bounds measured on the two original 1K atlases, top-left origin.
    # Map each separate fleshy leaf or cactus stem along its length.
    striped = 'cactus' in style or style == 'Spear'
    uv = mesh.uv_layers.new(name='Foliage')
    mapped = {}
    for n, group in enumerate(islands(mesh)):
        points = [mesh.vertices[i].co for i in group]
        center = sum(points, Vector()) / len(points)
        radial = Vector((center.x, center.y, 0)).normalized()
        axis = Vector((0, 0, 1))
        if style in ('Blue rosette', 'Moonstones', 'Spear'):
            # A projected leaf points outwards, and the inner tier points up.
            axis = (radial * min(1, center.xy.length / .016) +
                    Vector((0, 0, max(.24, (center.z - .054) / .022)))).normalized()
        side = Vector((-radial.y, radial.x, 0)) if radial.length else Vector((1, 0, 0))
        along = [p.dot(axis) for p in points]
        across = [p.dot(side) for p in points]
        def unit(x, samples):
            return (x - min(samples)) / max(max(samples) - min(samples), 1e-9)
        for i, length, width in zip(group, along, across):
            t, s = unit(length, along), 2 * unit(width, across) - 1
            if n % 2:
                s = -s
            if striped:
                x, y = 704 + s * (9 - 3*t), 445 - t * (91 + n % 4 * 4)
            elif style in ('Sedum', 'Stacked jade'):
                x, y = 765 + s * 19, 383 + t * (126 + n % 5 * 6)
            else:
                x, y = 439 + s * 24, 787 + t * (193 + n % 5 * 5)
            mapped[i] = (x / 1024, 1 - y / 1024)
    for loop in mesh.loops:
        uv.data[loop.index].uv = mapped[loop.vertex_index]


def plants(objects, folder):
    ceramic, leaf, striped = color_maps(folder)
    ivory = finish('Porcelain | Ivory', 'F8EEE0', .46, ceramic)
    sand = finish('Porcelain | Sand', 'E6BD94', .51, ceramic)
    earth = finish('Soil | Umber', '493529', .95)
    dots = finish('Cactus | Areoles', 'E4CB91', .78)
    blue = finish('Leaves | Powder blue', '89A5AB', .56, leaf, 'A8D5FF')
    jade = finish('Leaves | Jade', '558052', .44, leaf, '82BF9A')
    lime = finish('Leaves | Sedum', '94AC58', .5, leaf, 'CDF198')
    sage = finish('Leaves | Sage', '6E904B', .53, striped, 'DCEECA')
    pine = finish('Cactus | Pine', '416532', .62, striped, '96BD91')
    foliage = {'Moonstones': blue, 'Blue rosette': blue, 'Sedum': lime,
               'Stacked jade': jade, 'Spear': sage, 'Barrel cactus': pine,
               'Column cactus': pine, 'Cluster cactus': sage}
    for ob in objects:
        style, sep, part = ob.name.partition(' | ')
        if not sep or style not in foliage:
            continue
        if part == 'Pot':
            if not ob.data.uv_layers:
                pot_uv(ob.data)
            # Keep one mesh for all eight pots, with individual finishes.
            assign(ob, sand if ob.color[1] < .6 else ivory, per_object=True)
        elif part == 'Plant':
            foliage_uv(ob.data, style)
            assign(ob, foliage[style])
        elif part == 'Soil':
            assign(ob, earth)
        elif part == 'Areoles':
            assign(ob, dots)


def accessories(objects):
    shell = finish('Mouse | Soft black', '222328', .53)
    graphite = finish('Mouse | Graphite switches', '505258', .48)
    rubber = finish('Mouse | Rubber', '191A1C', .81)
    for ob in objects['Mouse'].children:
        assign(ob, {'Mouse_Body': shell, 'Mouse_Buttons': graphite}.get(ob.name, rubber))

    white = finish('Keycaps | Chalk', 'E9E8E4', .47)
    dark = finish('Keycaps | Charcoal', '55555C', .49)
    tray = finish('Keyboard | Frame', '898990', .54)
    for ob in objects['Keyboard'].children:
        if ob.name == 'Keyboard_Tray':
            assign(ob, tray)
        elif ob.name == 'Keyboard_Modifiers' or ob.name.startswith('Keyboard_Row_5'):
            assign(ob, dark)
        else:
            assign(ob, white)
    # Keyboard_Keys contains Tab and the white space bar.
    keys = objects['Keyboard_Keys'].data
    keys.materials.append(dark)
    for face in keys.polygons:
        face.material_index = int(face.center.y > 0)

    for label in ('Navy', 'Red', 'Orange', 'Gold'):
        ob = objects['Framework_' + label]
        mat = finish('Framework | ' + label, ob['svg_fill'], .42)
        assign(ob, mat)
        if label == 'Navy':
            assign(objects['Coaster'], mat)
    enamel = finish('Coaster | White enamel', 'FFFFFF', .42)
    for name in ('Coaster_White', 'Coaster_Rim'):
        assign(objects[name], enamel)
    assign(objects['Cup_Handle'], finish('Cup | Glazed handle', 'FFFFFF', .32))


def apply_materials(scene, folder):
    objects = scene.objects
    if not all(name in objects for name in ('Cup', 'Framework_Gold', 'Mouse',
                                             'Blue rosette | Plant', 'Keyboard_Keys')):
        raise ValueError('Open the complete Framework v09 scene first')
    if any(ob.material_slots for ob in objects if ob.name.startswith(
            ('Keyboard_', 'Mouse_', 'Coaster', 'Framework_', 'Cup_Handle'))
            or ' | ' in ob.name):
        raise ValueError('This scene already has accessory materials')
    plants(objects, folder)
    accessories(objects)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'MATERIAL'
    bpy.context.view_layer.update()


if __name__ == '__main__':
    source = Path(bpy.data.filepath)
    output = source.with_name('Framework_v10_materials.blend')
    if bpy.app.background and output.exists():
        raise FileExistsError(output)
    apply_materials(bpy.context.scene, source.parent / 'Materials' / 'Originals')
    if bpy.app.background:
        bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True)
