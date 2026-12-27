"""Create a separate Cycles lighting study from the saved Framework lamp scene.

In Blender, open Framework_v12_lamp.blend and run this script from the
Text Editor. The background process reads the saved model only. The lights
and camera live exclusively in the preview copy. No baking or export.
"""
from pathlib import Path
import subprocess

import bpy
from mathutils import Vector


def link(group, data):
    obj = bpy.data.objects.new(data.name, data)
    group.objects.link(obj)
    return obj


def area_light(group, name, position, direction, size, watts, kelvin):
    data = bpy.data.lights.new(name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.normalize = True
    data.energy = watts
    data.use_temperature = True
    data.temperature = kelvin
    obj = link(group, data)
    obj.location = position
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
    return obj


def setup(scene):
    group = bpy.data.collections.new('PREVIEW ONLY | Lighting and camera')
    scene.collection.children.link(group)
    scene.name = 'Framework | Lighting preview'

    world = bpy.data.worlds.new('Preview | Sky fill 6500 K')
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    tree = world.node_tree
    background = next(n for n in tree.nodes if n.type == 'BACKGROUND')
    sky = tree.nodes.new('ShaderNodeBlackbody')
    sky.location = background.location + Vector((-240, 0))
    sky.inputs['Temperature'].default_value = 6500
    tree.links.new(sky.outputs['Color'], background.inputs['Color'])
    background.inputs['Strength'].default_value = .28

    area_light(group, 'Window | 5500 K', (-1.65, -1.05, 2.32),
               (1.62, 1.11, -1.49), (1.32, 1.85), 145, 5500)
    # The original front diffuser stays emissive. A narrow vertical rectangle
    # just inside the rear opening throws a wash onto the paper behind it.
    spill = area_light(group, 'Lamp | Wall wash 3000 K', (.001, .012, .272),
                       (-.60, 1, 0), (.010, .410), 2.35, 3000)
    spill.parent = scene.objects['Lamp']

    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .022
    scene.cycles.max_bounces = 5
    scene.cycles.preview_samples = 16
    scene.cycles.use_preview_denoising = True
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    camera = link(group, bpy.data.cameras.new('Preview | Desk'))
    scene.camera = camera
    camera.data.lens = 58
    camera.data.clip_start = .02
    camera.location = (0, -3.13, 1.54)
    camera.rotation_euler = (Vector((0, 0, .897)) - camera.location).to_track_quat(
        '-Z', 'Y').to_euler()
    camera.data.passepartout_alpha = 1.0
    for area in bpy.context.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        space = area.spaces.active
        space.shading.type = 'MATERIAL'
        space.shading.use_scene_lights = True
        space.shading.use_scene_world = True
        space.shading.use_scene_lights_render = True
        space.shading.use_scene_world_render = True
        space.overlay.show_extras = False
        space.overlay.show_relationship_lines = False
        space.region_3d.view_perspective = 'CAMERA'
        space.region_3d.view_camera_offset = (0, 0)
        space.region_3d.view_camera_zoom = 15
    bpy.context.view_layer.update()


def main():
    source = Path(bpy.data.filepath)
    scene = bpy.context.scene
    if not source.is_file() or not {'Lamp', 'Desk_Top', 'Wall'} <= set(scene.objects.keys()):
        raise ValueError('Open a saved Framework desk with the lamp first.')
    if any(ob.type in {'LIGHT', 'CAMERA'} for ob in scene.objects):
        raise ValueError('Start from the model without the preview rig.')
    if not bpy.app.background:
        text = getattr(bpy.context.space_data, 'text', None)
        script = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
        subprocess.run([bpy.app.binary_path, '--background', '--factory-startup',
                        str(source), '--python-exit-code', '1', '--python', script],
                       check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return

    name = source.stem + '_preview_lighting'
    output = source.with_name(name + '.blend')
    n = 1
    while output.exists() or output.with_suffix('.png').exists():
        n += 1
        output = source.with_name(f'{name}_{n:02}.blend')
    setup(scene)
    scene.render.filepath = '//' + output.with_suffix('.png').name
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Preview save failed')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
