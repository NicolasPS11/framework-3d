"""Add the original Framework mug and coaster to the Modern keyboard scene."""
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent


def add_mug(scene):
    if 'Cup' in scene.objects or 'Coaster' in scene.objects:
        raise ValueError('The mug or coaster is already present.')
    desk = scene.objects['Desk']
    top = scene.objects['Desk_Top']
    group = bpy.data.collections.new('11 Mug and coaster')
    scene.collection.children.link(group)
    holder = runpy.run_path(str(HERE / 'coaster.py'))['build_set'](group)
    holder.parent = desk
    # Leave 6 cm between the projecting tip of the coaster and the right edge.
    holder.location = (top.dimensions.x / 2 - .130, -.250, desk['surface_z'])

    # Retain the packed mug print and use the original SVG fills on the coaster.
    solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
    for name in ('Navy', 'Gold', 'Red', 'Orange'):
        mark = group.objects['Framework_' + name]
        material = solid('Framework | ' + name, mark.color[:])
        mark.data.materials.append(material)
        if name == 'Navy':
            holder.data.materials.append(material)
    enamel = solid('Coaster | White enamel', (1, 1, 1, 1))
    for name in ('Coaster_White', 'Coaster_Rim'):
        group.objects[name].data.materials.append(enamel)
    handle = solid('Cup | Glazed handle', (1, 1, 1, 1))
    group.objects['Cup_Handle'].data.materials.append(handle)
    for obj in group.objects:
        if obj.type == 'CURVE':
            obj.data.resolution_u = 3
        if obj.name != 'Cup':
            shader = next(n for n in obj.active_material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            shader.inputs['Roughness'].default_value = .32 if obj.name == 'Cup_Handle' else .42
    bpy.context.view_layer.update()
    return holder


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved keyboard scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Mug.blend')
    if output.exists():
        raise FileExistsError(output)
    add_mug(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Mug'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the mug scene')
