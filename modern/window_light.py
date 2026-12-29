"""Center the two blinds, resize their opening and add soft daylight."""
from pathlib import Path

import bpy
from mathutils import Vector


def fit_window(scene):
    objects = scene.objects
    root = objects['Blinds']
    desk = objects['Desk_Top']
    slats = objects['Blind_Slats']
    rows = slats.modifiers['Slats per panel']
    center = desk.matrix_world.translation.x
    width = desk.dimensions.x - .180
    old_width = root['width']
    shrink = (old_width-width)/2
    spacing = root['panel_spacing'] - shrink
    drop = (rows.count-22)*rows.constant_offset_displace.z
    rows.count = 22

    # Keep the sill, wall depth, slat pitch and trim thickness unchanged.
    old_center = root.matrix_world.translation.x
    mid_height = root.matrix_world.translation.z + root['height']/2
    for name in ('Wall_Back', 'Window_Casing', 'Window_Mullion',
                 'Window_Daylight', 'Window_Sill'):
        obj = objects[name]
        matrix = obj.matrix_world.copy()
        inverse = matrix.inverted()
        for v in obj.data.vertices:
            if name == 'Wall_Back' and v.index < 4:
                continue  # The outer edges of the wall stay in the corner.
            p = matrix @ v.co
            offset = p.x-old_center
            p.x = center+offset
            if name != 'Window_Mullion':
                p.x += shrink if offset < 0 else -shrink
            if p.z > mid_height:
                p.z -= drop
            v.co = inverse @ p
        obj.data.update()

    root.location.x = center
    root['width'] = width
    root['height'] -= drop
    root['panel_spacing'] = spacing
    for obj in root.children:
        obj.location.x = -spacing/2
        obj.modifiers['Window panels'].constant_offset_displace.x = spacing
        # Move each side inward instead of scaling the wands or ladder tapes.
        shift = shrink * (.35 if obj.name == 'Blind_Ladder_Tapes' else .5)
        for v in obj.data.vertices:
            v.co.x += shift if v.co.x < 0 else -shift
            if obj != slats and v.co.z > slats.location.z:
                v.co.z -= drop
        obj.data.update()
    bpy.context.view_layer.update()
    return root


def add_daylight(scene, root):
    pane = scene.objects['Window_Daylight']
    pad = scene.objects['Mouse_Pad']
    # The opaque sky card stays visible to the camera. It must not block
    # light samples from outdoors. The frame and individual slats cast shadows.
    pane.visible_shadow = False
    data = bpy.data.lights.new('Window | Soft daylight', 'AREA')
    data.shape = 'RECTANGLE'
    data.size = root['width'] + .10
    data.size_y = .54
    data.use_temperature = True
    data.temperature = 5500
    data.energy = 65
    data.use_shadow = True
    light = bpy.data.objects.new('Window_Area', data)
    pane.users_collection[0].objects.link(light)
    rear = max((pane.matrix_world @ v.co).y for v in pane.data.vertices)
    light.location = (root.matrix_world.translation.x, rear+.25,
                      root.matrix_world.translation.z + root['height']*.78)
    target = pad.matrix_world @ Vector((0, 0, pad.dimensions.z))
    light.rotation_euler = (target-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()
    return light


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved corner scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Daylight.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    if 'Window_Area' in scene.objects:
        raise ValueError('The window light already exists.')
    add_daylight(scene, fit_window(scene))
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the daylight copy')
