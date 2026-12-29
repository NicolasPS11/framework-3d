"""Run in background Blender on Framework_Modern_Gengar_Glow.blend."""
from pathlib import Path

import bpy
from mathutils import Vector


# Similar finishes share one Principled shader. Keep the display surfaces,
# emission, printed cup and vector artwork independently editable.
FINISHES = (
    ('Hardware | Painted metal', .37, (
        'Carbon | Coated metal', 'Graphite | Coated metal', 'Task lamp | Black enamel')),
    ('Accessories | Satin', .47, (
        'Mouse | Satin plastic', 'Miniature | Painted resin', 'Sony | Graphite',
        'Carbon | Satin housing', 'Gengar | Painted vinyl')),
    ('Accessories | Matte', .67, (
        'Graphite.001', 'Monitor | Carbon', 'Monitor | Display',
        'Keycaps | Charcoal', 'Keyboard | Frame')),
    ('Textiles | Woven', .89, ('Framework | Woven mat', 'Framework | Printed fabric')),
    ('Window | Satin paint', .55, ('Window | Painted white', 'Blinds | Warm ivory')),
    ('Dark porous surfaces', .96, ('Mic | Foam', 'Soil | Umber')),
)


def principled(material):
    return next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def consolidate(scene):
    remap = {}
    for label, roughness, names in FINISHES:
        sources = [bpy.data.materials[name] for name in names]
        material = sources[0].copy()
        material.name = label
        shader = principled(material)
        shader.inputs['Roughness'].default_value = roughness
        base = shader.inputs['Base Color']
        if not base.is_linked:
            tree = material.node_tree
            color = tree.nodes.new('ShaderNodeVertexColor')
            color.layer_name = 'Color'
            color.location = shader.location.x - 260, shader.location.y
            tree.links.new(color.outputs['Color'], base)
        remap.update(dict.fromkeys(sources, material))

    # Process linked speakers and keyboard rows once. Corner colors preserve
    # sharp boundaries even when two faces now share a single material slot.
    for mesh in {o.data for o in scene.objects if o.type == 'MESH'}:
        old = list(mesh.materials)
        if not any(m in remap for m in old):
            continue
        colors = mesh.color_attributes.get('Color')
        if colors is None:
            colors = mesh.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
        if colors.domain != 'CORNER':
            raise ValueError(f'Unexpected color domain on {mesh.name}')
        mapped = [remap.get(m, m) for m in old]
        slots = list(dict.fromkeys(mapped))
        indices = [slots.index(m) for m in mapped]
        assignments = []
        for face in mesh.polygons:
            src = old[face.material_index]
            base = principled(src).inputs['Base Color']
            if not base.is_linked:
                for i in face.loop_indices:
                    colors.data[i].color = base.default_value
            assignments.append(indices[face.material_index])
        mesh.materials.clear()
        for mat in slots:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', assignments)
        mesh.update()

    for old in remap:
        if not old.users:
            bpy.data.materials.remove(old)
    nickel = bpy.data.materials['Mic | Nickel']
    principled(nickel).inputs['Metallic'].default_value = 1.0
    for mat in {slot.material for obj in scene.objects for slot in obj.material_slots}:
        inputs = principled(mat).inputs
        mat.roughness = inputs['Roughness'].default_value
        mat.metallic = inputs['Metallic'].default_value


def trim_walls(scene):
    # Saved 16:9 camera plus 5 degrees of yaw and 4 of pitch each way.
    # Only the outer ring moves. Keep the window and the shared corner fixed.
    rear = scene.objects['Wall_Back']
    side = scene.objects['Wall_Left']
    corner = rear.matrix_world @ rear.data.vertices[0].co
    for obj, bounds in (
        (rear, [(corner.x, corner.y), (1.82, corner.y)]),
        (side, [(corner.x, -2.75), (corner.x, corner.y)]),
    ):
        inverse = obj.matrix_world.inverted()
        for i, (x, y) in enumerate(bounds + bounds[::-1]):
            z = -.55 if i < 2 else 1.90
            obj.data.vertices[i].co = inverse @ Vector((x, y, z))
        obj.data.update()


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Open Framework_Modern_Gengar_Glow.blend in background Blender.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Finishes.blend')
    if output.exists():
        raise FileExistsError(output)
    consolidate(bpy.context.scene)
    trim_walls(bpy.context.scene)
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the updated scene.')
