"""Place the original compact keyboard on the Modern mouse pad."""
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent


def add_keyboard(scene):
    if 'Keyboard' in scene.objects:
        raise ValueError('Keyboard already present')
    pad = scene.objects['Mouse_Pad']
    group = bpy.data.collections.new('10 Keyboard')
    scene.collection.children.link(group)
    keyboard = runpy.run_path(str(HERE / 'keyboard.py'))['build_keyboard'](group)
    keyboard.parent = pad
    keyboard.location = (-.035, scene.objects['Mouse'].location.y,
                         scene.objects['Mouse_Pad_Print'].location.z)

    # Match the solid finishes from the original scene, once per shared mesh.
    solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
    rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
    white = solid('Keycaps | Chalk', rgb('E9E8E4'))
    dark = solid('Keycaps | Charcoal', rgb('55555C'))
    frame = solid('Keyboard | Frame', rgb('898990'))
    for obj in keyboard.children:
        mesh = obj.data
        if mesh.materials:
            continue
        if obj.name == 'Keyboard_Tray':
            mesh.materials.append(frame)
        elif obj.name == 'Keyboard_Modifiers' or obj.name.startswith('Keyboard_Row_5'):
            mesh.materials.append(dark)
        else:
            mesh.materials.append(white)
        if obj.name == 'Keyboard_Keys':
            mesh.materials.append(dark)
            for face in mesh.polygons:
                face.material_index = int(face.center.y > 0)  # Tab and space bar
    bpy.context.view_layer.update()
    return keyboard


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Modern mouse scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Keyboard.blend')
    if output.exists():
        raise FileExistsError(output)
    add_keyboard(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Keyboard'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the keyboard scene')
