"""Fit two shorter Venetian blinds into the rear wall of the Modern desk corner."""
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent
LEFT, BACK = -.93, .430
WINDOW_CENTER = .263
GLASS_Y = .570


def shorten_blinds(scene):
    root = scene.objects['Blinds']
    blades = scene.objects['Blind_Slats']
    rows = blades.modifiers['Slats per panel']
    pitch = rows.constant_offset_displace.z
    spacing = root['panel_spacing']
    new_count = round(rows.count*.75)
    drop = (rows.count-new_count)*pitch
    rows.count = new_count
    for obj in root.children:
        obj.modifiers['Window panels'].count = 2
        obj.location.x = -spacing/2
        if obj != blades:
            # Keep the bottom rail fixed. Move the headrail, its wand and the
            # upper ends of the tapes together without stretching the hardware.
            for vertex in obj.data.vertices:
                if vertex.co.z > blades.location.z:
                    vertex.co.z -= drop
            obj.data.update()
    root.location.x = WINDOW_CENTER
    root['height'] -= drop
    width = max(v.co.x for v in blades.data.vertices)*2
    root['width'] = width+spacing
    return root, spacing-width


def build(scene):
    if 'Wall_Back' in scene.objects:
        raise ValueError('The desk corner is already present')
    blinds, gap = shorten_blinds(scene)
    group = bpy.data.collections.new('19 Desk corner')
    scene.collection.children.link(group)
    solid = runpy.run_path(str(HERE/'solid.py'))['make_solid']
    rgb = runpy.run_path(str(HERE/'style.py'))['rgb']
    plaster = solid('Walls | Warm chalk', rgb('E7E1D8'))
    trim = solid('Window | Painted white', rgb('F7F5F0'))
    sky = solid('Window | Diffused daylight', rgb('E9F1FB'))
    for mat, value in ((plaster,.94), (trim,.55), (sky,.96)):
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Roughness'].default_value = mat.roughness = value
        if mat == sky:
            bsdf.inputs['Emission Color'].default_value = rgb('F0F6FF')
            bsdf.inputs['Emission Strength'].default_value = 1.25

    def mesh(name, vertices, faces, mat):
        data = bpy.data.meshes.new(name)
        data.from_pydata(vertices, [], faces)
        data.update()
        data.materials.append(mat)
        obj = bpy.data.objects.new(name, data)
        group.objects.link(obj)
        return obj

    def rect(x0, x1, y, z0, z1):
        # Counterclockwise when viewed from the desk (-Y).
        return [(x0,y,z0), (x1,y,z0), (x1,y,z1), (x0,y,z1)]

    def surround(name, loops, mat):
        vertices = [v for loop in loops for v in loop]
        faces = []
        for a in range(0,len(vertices)-4,4):
            for i in range(4):
                j = (i+1)%4
                faces.append((a+i,a+j,a+j+4,a+i+4))
        return mesh(name,vertices,faces,mat)

    # Leave a wall return behind the lamp. The walls extend past the front
    # camera's framing so slight changes of view don't expose an outside edge.
    x = blinds.location.x
    half = blinds['width']/2 + .004
    lo, hi = x-half, x+half
    sill = blinds.location.z-.008
    lintel = blinds.location.z+blinds['height']+.002
    def opening(y, border=0):
        return rect(lo-border, hi+border, y, sill-border, lintel+border)

    surround('Wall_Back', [rect(LEFT,3.2,BACK,-1,3.2), opening(BACK,.032)], plaster)
    mesh('Wall_Left', [(LEFT,-3,-1), (LEFT,BACK,-1), (LEFT,BACK,3.2),
                       (LEFT,-3,3.2)], [(0,1,2,3)], plaster)
    # The first strips form a fine stepped casing. The last four quads are
    # the window reveals, carrying the opening back to the luminous pane.
    surround('Window_Casing', [opening(BACK,.032), opening(BACK-.010,.032),
             opening(BACK-.013,.029), opening(BACK-.013,.003),
             opening(BACK-.010), opening(GLASS_Y)], trim)
    mesh('Window_Daylight', opening(GLASS_Y), [(0,1,2,3)], sky)

    def box(name, left, right, front, rear, bottom, top):
        vertices = rect(left,right,front,bottom,top) + rect(left,right,rear,bottom,top)
        # The rear is against the pane or buried in the wall.
        return mesh(name,vertices,[(0,1,2,3), (0,4,5,1), (1,5,6,2),
                                   (2,6,7,3), (3,7,4,0)], trim)

    divider = gap/2-.003
    box('Window_Mullion', x-divider,x+divider,BACK+.008,GLASS_Y,sill,lintel)
    box('Window_Sill', lo-.049,hi+.049,BACK-.050,BACK-.013,sill-.024,sill)
    bpy.context.view_layer.update()
    return group


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Modern blinds scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Corner.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the desk corner')
