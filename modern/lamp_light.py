"""Aim the desk lamp's spotlight across the workspace, in a new scene copy."""
from math import radians
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def setup(scene):
    head = scene.objects['Lamp_Shade']
    pad = scene.objects['Mouse_Pad']
    # Place the emitter just outside the lip so the diffuser cannot block it.
    mouth = max(v.co.z for v in head.data.vertices)
    local = Vector((0, 0, mouth + .004))
    origin = head.matrix_world @ local
    candidates = [o for o in scene.objects if o.type == 'LIGHT'
                  and o.data.type == 'SPOT' and (o.matrix_world.translation-origin).length < .05]
    if candidates:
        spot = min(candidates, key=lambda o: (o.matrix_world.translation-origin).length)
    else:
        spot = bpy.data.objects.new('Lamp_Spot', bpy.data.lights.new('Lamp | Warm beam', 'SPOT'))
        head.users_collection[0].objects.link(spot)

    # Bias the aim toward the far half of the mat to soften the nearer hotspot.
    target = pad.matrix_world @ Vector((.095, .018, pad.dimensions.z))
    spot.parent = head
    spot.matrix_parent_inverse = Matrix.Identity(4)
    spot.location = local
    direction = head.matrix_world.inverted() @ target - local
    spot.rotation_mode = 'QUATERNION'
    spot.rotation_quaternion = direction.to_track_quat('-Z', 'Y')
    light = spot.data
    light.color = (1, 1, 1)
    light.use_temperature = True
    light.temperature = 3500
    light.energy = 18
    light.spot_size = radians(84)
    light.spot_blend = .88
    light.shadow_soft_size = .025
    light.use_shadow = True
    bpy.context.view_layer.update()
    return spot


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved lamp scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Warm_Lamp.blend')
    if output.exists():
        raise FileExistsError(output)
    setup(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the lighting copy')
