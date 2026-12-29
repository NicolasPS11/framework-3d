"""Run on Framework_Modern_Mouse_Pad.blend to create the editable optimized copy."""
from pathlib import Path
import runpy

import bpy

HERE = Path(__file__).resolve().parent


def simplify_pad(pad):
    settings = runpy.run_path(str(HERE / 'mouse_pad.py'))
    rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
    paper, rubber = rgb(settings['PAPER']), rgb(settings['RUBBER'])
    original = pad.data
    x, y, h = pad.dimensions.x / 2, pad.dimensions.y / 2, pad.dimensions.z

    # Reuse only the ink from the existing vector artwork. Its blank spaces
    # and letter counters now show the single fabric face underneath.
    ink = original.color_attributes['Color']
    points, faces, colors, ids = [], [], [], {}
    for face in original.polygons:
        color = ink.data[face.loop_start].color[:]
        if face.normal.z < .99 or all(abs(a-b) < .005 for a,b in zip(color, paper)):
            continue
        for i in face.vertices:
            if i not in ids:
                ids[i] = len(points)
                points.append((*original.vertices[i].co.xy, 0))
        faces.append(tuple(ids[i] for i in face.vertices))
        colors.append(color)

    def colored_mesh(name, coords, polygons, swatches):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(coords, [], polygons)
        mesh.materials.append(original.materials[0])
        attr = mesh.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
        for face, color in zip(mesh.polygons, swatches):
            for i in face.loop_indices:
                attr.data[i].color = color
        mesh.color_attributes.active_color = attr
        mesh.update()
        return mesh

    artwork = bpy.data.objects.new('Mouse_Pad_Print', colored_mesh('Framework ink', points, faces, colors))
    pad.users_collection[0].objects.link(artwork)
    artwork.parent = pad
    artwork.location.z = h + .00012  # Separate the two surfaces for depth testing.
    artwork.visible_shadow = False

    # Open underneath. Only the four uprights control the corner radius,
    # independently of the thickness of the rubber edge.
    rect = [(-x,-y), (x,-y), (x,y), (-x,y)]
    verts = [(u,v,z) for z in (0,h) for u,v in rect]
    sides = [(i,j,j+4,i+4) for i,j in enumerate((1,2,3,0))]
    base = colored_mesh('Mat | Rectangle', verts, [(4,5,6,7)] + sides, [paper] + [rubber]*4)
    weights = base.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')
    for edge in base.edges:
        if abs(int(edge.vertices[0]) - int(edge.vertices[1])) == 4:
            weights.data[edge.index].value = 1
    pad.data = base
    bevel = pad.modifiers.new('Round corners', 'BEVEL')
    bevel.limit_method = 'WEIGHT'
    bevel.width = .013
    bevel.segments = 3
    if not original.users:
        bpy.data.meshes.remove(original)


def simplify_speakers(scene):
    speakers = runpy.run_path(str(HERE / 'speakers.py'))
    pair = [scene.objects['Speaker_' + side] for side in 'LR']
    original = pair[0].data
    mesh = speakers['speaker_mesh'](scene, woofer_steps=16, tweeter_steps=12)
    for obj in pair:
        obj.data = mesh

    # Mask out the cabinet, stands and circular boundaries of each cone.
    protected = {speakers['WHITE'], speakers['CONE']}
    keep = {i for f in mesh.polygons if f.material_index in protected for i in f.vertices}
    interior = {i for f in mesh.polygons if f.use_smooth for i in f.vertices} - keep
    group = pair[0].vertex_groups.new(name='Driver interiors')
    group.add(sorted(interior), 1, 'REPLACE')
    for obj in pair:
        mod = obj.modifiers.new('Simplify drivers', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.vertex_group = group.name
        mod.vertex_group_factor = 10
        mod.ratio = .80
        mod.use_symmetry = True
        mod.symmetry_axis = 'X'
    if not original.users:
        bpy.data.meshes.remove(original)


def optimize(scene):
    if 'Mouse_Pad_Print' in scene.objects:
        raise ValueError('Use the original mouse pad scene.')
    simplify_pad(scene.objects['Mouse_Pad'])
    simplify_speakers(scene)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved mouse pad scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Optimized.blend')
    if output.exists():
        raise FileExistsError(output)
    optimize(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Optimized'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the optimized copy')
