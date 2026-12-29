"""Light the existing purple surfaces without changing Gengar's artwork."""
from pathlib import Path

import bpy


def build(scene):
    figure = scene.objects['Gengar']
    light = scene.objects['Gengar_Fill'].data
    mesh = figure.data
    colors = mesh.color_attributes['Color']
    if colors.domain != 'CORNER' or len(mesh.materials) != 1:
        raise ValueError('Use the original painted Gengar scene.')

    # Keep the original vertex colors and shader on the printed facial features.
    # Constant emission on the purple faces also works in a glTF material.
    shell = mesh.materials[0].copy()
    shell.name = 'Gengar | Soft violet glow'
    shader = next(n for n in shell.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Emission Color'].default_value = (.46, .22, .95, 1)
    shader.inputs['Emission Strength'].default_value = .62
    mesh.materials.append(shell)
    for poly in mesh.polygons:
        r, g, b, _ = colors.data[poly.loop_start].color_srgb
        # Both violet paints have a bright blue channel and a darker green.
        # The near-black outlines, red eyes and ivory teeth stay non-emissive.
        if b > .5 and b > r > g:
            poly.material_index = 1
    mesh.update()
    light.energy = .32
    bpy.context.view_layer.update()


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on Framework_Modern_Gengar_Light.blend.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Gengar_Glow.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the glow scene')
