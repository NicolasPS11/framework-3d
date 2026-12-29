"""Add a soft violet accent to the saved desk scene, following Gengar."""
from collections import Counter
from pathlib import Path

import bpy
from mathutils import Vector


def add_gengar_light(scene):
    if 'Gengar_Fill' in scene.objects:
        raise ValueError('Gengar already has a fill light.')
    figure = scene.objects['Gengar']
    colors = figure.data.color_attributes['Color']
    # Take the dominant violet directly from the figure's linear RGB colors.
    violet = Counter(tuple(c.color[:3]) for c in colors.data).most_common(1)[0][0]
    peak = max(violet)
    point = bpy.data.lights.new('Gengar | Soft violet', 'POINT')
    point.color = tuple(.12 + .88 * channel / peak for channel in violet)
    point.energy = .32
    point.shadow_soft_size = .13
    point.use_shadow = True
    point.normalize = True

    light = bpy.data.objects.new('Gengar_Fill', point)
    figure.users_collection[0].objects.link(light)
    light.parent = figure
    # In front of the face, below the microphone and clear of the desktop.
    light.location = Vector((0, -.160, .157))
    bpy.context.view_layer.update()
    return light


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved swing lamp scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Gengar_Light.blend')
    if output.exists():
        raise FileExistsError(output)
    add_gengar_light(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the lighting copy')
