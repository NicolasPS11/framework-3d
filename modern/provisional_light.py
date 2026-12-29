"""Create a separate, render-ready copy of the desk without rendering it."""
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def setup(scene):
    group = bpy.data.collections.new('Temporary | Render setup')
    scene.collection.children.link(group)
    light = bpy.data.lights.new('Soft spotlight', 'SPOT')
    light.energy = 470
    light.color = (1.0, .948, .89)
    light.spot_size = radians(88)
    light.spot_blend = .68
    light.shadow_soft_size = .62
    spot = bpy.data.objects.new('Temporary | Soft spotlight', light)
    group.objects.link(spot)
    spot.location = (-1.45, -2.35, 3.05)
    aim(spot, (.05, 0, .75))

    # Keep a pale background while allowing the spotlight to shape the shadows.
    world = bpy.data.worlds.new('Temporary | Studio')
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    tree = world.node_tree
    background = next(n for n in tree.nodes if n.type == 'BACKGROUND')
    background.inputs['Color'].default_value = (.87, .90, .96, 1)
    rays = tree.nodes.new('ShaderNodeLightPath')
    rays.location = (-640, 0)
    strength = tree.nodes.new('ShaderNodeMapRange')
    strength.location = (-400, 0)
    strength.inputs['To Min'].default_value = .26
    strength.inputs['To Max'].default_value = .78
    tree.links.new(rays.outputs['Is Camera Ray'], strength.inputs['Value'])
    tree.links.new(strength.outputs['Result'], background.inputs['Strength'])

    # F12 requires a camera. Keep an existing one if the scene already has one.
    if scene.camera is None:
        data = bpy.data.cameras.new('Desk framing')
        data.lens = 65
        camera = bpy.data.objects.new('Temporary | Render camera', data)
        group.objects.link(camera)
        target = Vector((0, 0, .651))
        pitch = radians(9)
        camera.location = target + 5.18*Vector((0, -cos(pitch), sin(pitch)))
        aim(camera, target)
        scene.camera = camera

    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.camera = scene.camera
            space.region_3d.view_perspective = 'CAMERA'
            space.shading.use_scene_lights = True
            space.shading.use_scene_world = True
    bpy.context.view_layer.update()


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved desk scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Provisional_Light.blend')
    if output.exists():
        raise FileExistsError(output)
    setup(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Provisional light'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the lighting copy')
