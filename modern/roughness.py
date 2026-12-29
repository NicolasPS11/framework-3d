"""Tune finishes in a separate copy of the Modern studio scene."""
from pathlib import Path

import bpy


def tune(scene):
    # Use object slots so adjusting the glass doesn't change the phone pads,
    # and metal supports don't change the rubber on the speakers or clock.
    finishes = {}

    def finish(objects, roughness, slot=0, variant=None):
        for name in objects:
            slots = scene.objects[name].data.materials
            material = slots[slot]
            if variant:
                key = (material, variant)
                if key not in finishes:
                    copy = material.copy()
                    copy.name = variant
                    finishes[key] = copy
                material = slots[slot] = finishes[key]
            shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            socket = shader.inputs['Roughness']
            if socket.is_linked:
                raise ValueError(f'Unexpected roughness map on {name}')
            socket.default_value = roughness
            material.roughness = roughness

    # The legs, apron, rails and shelf share walnut. The tabletop and white
    # speaker cabinets share the same satin finish.
    finish(['Riser_Shelf'], .55)
    finish(['Desk_Top'], .50)
    finish(['Riser_Supports', 'Monitor_Shoulder', 'Monitor_Elbow', 'Phone_Stand'],
           .38, variant='Graphite | Coated metal')
    finish(['Monitor_Clamp', 'Monitor_Post', 'Monitor_LowerArm', 'Monitor_UpperArm',
            'Mic_Clamp', 'Mic_LowerArm', 'Mic_UpperArm', 'Mic_Yoke'],
           .38, variant='Carbon | Coated metal')
    finish(['Monitor_Bezel', 'Clock_Case'], .45, variant='Carbon | Satin housing')
    finish(['Monitor_Screen'], .18, variant='Monitor | Front glass')
    finish(['Keyboard_Keys', 'Keyboard_Modifiers', 'Keyboard_Tray'], .65)
    finish(['Cup', 'Cup_Handle'], .30)
    finish(['Mouse_Pad', 'Mouse_Pad_Print'], .90, variant='Framework | Woven mat')
    finish(['Column cactus | Pot'], .78)
    finish(['Column cactus | Soil'], .97)
    finish(['Column cactus | Plant'], .58)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the provisional lighting scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Roughness.blend')
    if output.exists():
        raise FileExistsError(output)
    tune(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the roughness copy')
