"""Add one column cactus to the left end of the Modern riser."""
from math import radians
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent


def add_cactus(scene):
    style = 'Column cactus'
    if style + ' | Pot' in scene.objects:
        raise ValueError('The cactus is already present.')
    shelf = scene.objects['Riser_Shelf']
    group = bpy.data.collections.new('12 Cactus')
    scene.collection.children.link(group)
    plants = runpy.run_path(str(HERE / 'succulents.py'))
    pot = plants['build_succulent'](group, style)
    pot.parent = shelf
    left = min(v.co.x for v in shelf.data.vertices)
    front = min(v.co.y for v in shelf.data.vertices)
    top = max(v.co.z for v in shelf.data.vertices)
    pot.location = (left + .080, front + .073, top)
    pot.rotation_euler.z = radians(18)
    pot.scale = (.093 / .090,) * 3

    solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
    rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
    for part, name, color in (
        ('Pot', 'Ceramic | Burnt terracotta', 'C66B46'),
        ('Plant', 'Cactus | Pine', '416532'),
        ('Areoles', 'Cactus | Areoles', 'E4CB91'),
        ('Soil', 'Soil | Umber', '493529'),
    ):
        obj = group.objects[style + ' | ' + part]
        obj.data.materials.append(solid(name, rgb(color)))
    bpy.context.view_layer.update()
    return pot


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Modern mug scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Cactus.blend')
    if output.exists():
        raise FileExistsError(output)
    add_cactus(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Cactus'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the cactus scene')
