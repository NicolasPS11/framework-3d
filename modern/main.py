"""Run in Blender with Alt+P, or blender -b -t 0 -P modern/main.py.

The background build starts from an empty scene and always saves a new file.
The Text Editor build adds a separate scene without saving the open project.
"""
from importlib.util import module_from_spec, spec_from_file_location
from math import radians
from pathlib import Path
import sys

import bpy
from mathutils import Euler

text = getattr(bpy.context.space_data, "text", None)
HERE = Path(bpy.path.abspath(text.filepath) if text and text.filepath else __file__).resolve().parent


def part(name):
    spec = spec_from_file_location('modern_' + name, HERE / (name+'.py'))
    module = module_from_spec(spec)
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    return module


def collection(scene, name):
    group = bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group


def build():
    if bpy.app.background:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
    else:
        scene = bpy.data.scenes.new('Framework Modern')
        bpy.context.window.scene = scene
    scene.name = 'Framework Modern'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    scene.view_settings.view_transform = 'Standard'
    scene.render.engine = 'CYCLES'
    scene.cycles.preview_samples = 12
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 0
    scene.cycles.use_denoising = False
    desk = part('desk')
    palette = part('style').palette()
    base = desk.build_desk(collection(scene, '01 Desk'), palette)
    desk.build_riser(collection(scene, '02 Riser'), base, palette)
    bpy.context.view_layer.update()
    for area in bpy.context.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        space = area.spaces.active
        space.shading.type = 'MATERIAL'
        space.shading.color_type = 'MATERIAL'
        space.shading.studiolight_background_alpha = 0.
        space.overlay.show_overlays = True
        for item in ('floor','axis_x','axis_y','cursor','relationship_lines','extras'):
            setattr(space.overlay, 'show_'+item, False)
        view = space.region_3d
        view.view_perspective = 'PERSP'
        view.view_rotation = Euler((radians(74), 0, radians(19))).to_quaternion()
        view.view_location = (0, 0, .46)
        view.view_distance = 2.25
    return scene


def main():
    build()
    if bpy.app.background:
        output = HERE.parent / 'Framework_Modern.blend'
        version = 1
        while output.exists():
            version += 1
            output = HERE.parent / f'Framework_Modern_{version:02}.blend'
        if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True):
            raise RuntimeError('Failed to save desk')


if __name__ == '__main__':
    main()
