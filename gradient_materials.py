"""Create a compact Framework material variant from the saved v12 lamp model.

Run in Blender's Text Editor or with --background and --python. The v12
model and downloaded originals are left intact. Run lighting_preview.py
on the resulting blend to make the separate lit comparison.
"""
from math import sin
from pathlib import Path
import subprocess

import bpy


# sRGB endpoints for each plant, from the shaded base to the leaf tips.
FOLIAGE = {
    'Stacked jade': ('284F36', '689555'),
    'Sedum': ('425E26', '94AE56'),
    'Blue rosette': ('345C62', '8692AB'),
    'Barrel cactus': ('152D15', '4C6828'),
    'Spear': ('2B3515', '718633'),
    'Cluster cactus': ('28370E', '677E34'),
    'Column cactus': ('182B10', '426424'),
    'Moonstones': ('415D66', '898FA9'),
}
COLOR = 'Color'


def ramp(a, b, weight):
    rgb = zip(bytes.fromhex(a), bytes.fromhex(b))
    t = max(0., min(1., weight))
    return (*(round(x + (y-x)*t) / 255 for x, y in rgb), 1.)


def material(name, roughness, vertex_color=True):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.roughness = roughness
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = roughness
    if vertex_color:
        color = tree.nodes.new('ShaderNodeVertexColor')
        color.layer_name = COLOR
        color.location = (shader.location.x - 290, shader.location.y)
        tree.links.new(color.outputs['Color'], shader.inputs['Base Color'])
    else:
        shader.inputs['Base Color'].default_value = (.8, .8, .8, 1)
    return mat


def components(mesh):
    """Connected groups are separate leaves, rosettes or cactus stems."""
    links = [[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        links[a].append(b)
        links[b].append(a)
    seen = set()
    for i in range(len(links)):
        if i in seen:
            continue
        group = [i]
        seen.add(i)
        for j in group:
            for k in links[j]:
                if k not in seen:
                    seen.add(k)
                    group.append(k)
        yield group


def leaves(mesh, style, data):
    # Radial distance follows the splayed outer leaves as well as the
    # upright ones. Stemmed plants use height within each individual stem.
    lo, hi = FOLIAGE[style]
    for n, group in enumerate(components(mesh)):
        measures = []
        for i in group:
            p = mesh.vertices[i].co
            if style in ('Moonstones', 'Blue rosette', 'Spear'):
                measures.append((p.x**2 + p.y**2 + (p.z - .054)**2)**.5)
            else:
                measures.append(p.z)
        start = min(measures)
        span = max(max(measures) - start, 1e-7)
        variation = .055 * sin(2.4*n + .7)
        for i, distance in zip(group, measures):
            t = (distance - start) / span
            data[i].color_srgb = ramp(lo, hi, .08 + .9*t + variation)


def paint(obj, finish):
    mesh = obj.data
    layer = mesh.color_attributes.new(name=COLOR, type='BYTE_COLOR', domain='POINT')
    mesh.color_attributes.active_color = layer
    mesh.color_attributes.render_color_index = mesh.color_attributes.active_color_index
    if obj.name == 'Desk_Top':
        for v in mesh.vertices:
            x, y, z = v.co
            # The edge is slightly richer than the horizontal work surface.
            t = .55 + .16*x - .56*y + 9*(z-.02)
            layer.data[v.index].color_srgb = ramp('C3956D', 'DAB087', t)
    elif obj.name == 'Wall':
        for v in mesh.vertices:
            layer.data[v.index].color_srgb = ramp('AD9F89', 'DAD7D1', .5 + v.co.z / 4)
    else:
        leaves(mesh, obj.name.split(' | ')[0], layer.data)
    obj.color = tuple(sum(c.color[i] for c in layer.data) / len(layer.data) for i in range(4))
    obj.active_material = finish
    # Only remove the UV sets that previously sampled the four image maps.
    for uv in list(mesh.uv_layers):
        if uv.name in {'Oak veneer', 'Paper', 'Foliage'}:
            mesh.uv_layers.remove(uv)
    mesh.update()


def apply(scene):
    objects = scene.objects
    targets = [objects['Desk_Top'], objects['Wall']]
    targets += [objects[style + ' | Plant'] for style in FOLIAGE]
    old = {obj.active_material for obj in targets}
    if None in old or any(obj.data.color_attributes for obj in targets):
        raise ValueError('Expected the textured v12 desk, wall and eight plants.')
    images = {node.image for mat in old for node in mat.node_tree.nodes
              if node.type == 'TEX_IMAGE' and node.image}
    if len(images) != 4:
        raise ValueError('Expected four surface images in the source scene.')
    paint(targets[0], material('Desk | Honey oak gradient', .42))
    paint(targets[1], material('Wall | Linen gradient', .88))
    leaf_mat = material('Plants | Vertex tints', .53)
    for plant in targets[2:]:
        paint(plant, leaf_mat)

    # Keep the pre-existing white monitor appearance and the screen UVs.
    monitor = material('Monitor | Soft white', .5, vertex_color=False)
    for obj in objects['Monitor'].children:
        if obj.type == 'MESH' and not obj.material_slots:
            obj.data.materials.append(monitor)

    for mat in old:
        if not mat.users:
            bpy.data.materials.remove(mat)
    for image in images:
        if not image.users:
            bpy.data.images.remove(image)
    bpy.context.view_layer.update()


def main():
    source = Path(bpy.data.filepath)
    scene = bpy.context.scene
    if not source.is_file() or 'Lamp' not in scene.objects or bpy.data.lights or bpy.data.cameras:
        raise ValueError('Open Framework_v12_lamp.blend without its temporary lighting rig.')
    if not bpy.app.background:
        text = getattr(bpy.context.space_data, 'text', None)
        script = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
        subprocess.run([bpy.app.binary_path, '--background', '--factory-startup',
                        str(source), '--python-exit-code', '1', '--python', script],
                       check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return
    output = source.with_name('Framework_v13_gradients.blend')
    if output.exists():
        raise FileExistsError(output)
    apply(scene)
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save gradient scene')


if __name__ == '__main__':
    main()
