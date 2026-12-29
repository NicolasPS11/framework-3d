"""Run on the saved Modern desk in background Blender to create a solid copy."""
from pathlib import Path
import runpy

import bpy


def make_solid(name, color):
    material = bpy.data.materials.new(name)
    if not material.node_tree:
        material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = color
    shader.inputs['Roughness'].default_value = .68
    material.diffuse_color = color
    return material


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Open the saved desk in background Blender.')
    src = Path(bpy.data.filepath)
    output = src.with_name(src.stem + '_Solid.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    rgb = runpy.run_path(str(Path(__file__).with_name('style.py')))['rgb']
    white = make_solid('Porcelain white', rgb('faf9f5'))
    brown = make_solid('Walnut brown', rgb('aa5e39'))
    charcoal = make_solid('Graphite', rgb('413d42'))
    old = set()
    for name, material in (
        ('Desk_Top', white), ('Desk_Legs', brown), ('Desk_Apron', brown),
        ('Desk_SideRails', brown), ('Riser_Shelf', brown), ('Riser_Supports', charcoal)
    ):
        mesh = scene.objects[name].data
        old.update(mesh.materials)
        mesh.materials[0] = material
    for mat in old:
        if not mat.users:
            bpy.data.materials.remove(mat)
    scene.name = 'Framework Modern | Solid'
    scene.cycles.max_bounces = 4
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            shading = area.spaces.active.shading
            shading.type = 'MATERIAL'
            shading.studio_light = 'studio.exr'
            shading.use_scene_world = False
            shading.use_scene_lights = False
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save solid desk')


if __name__ == '__main__':
    main()
