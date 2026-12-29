"""Three banks of ivory Venetian blinds behind the Modern desk, in metres."""
from math import cos, radians, sin, tau
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent
WIDTH, GAP = .772, .042
COUNT, PITCH = 35, .039
DEPTH, TILT = .050, radians(36)
BOTTOM_RAIL, HEAD_RAIL = .020, .046
FIRST = BOTTOM_RAIL + .020
HEAD = FIRST + (COUNT-1)*PITCH + .020
HEIGHT = HEAD + HEAD_RAIL


class Profile:
    def __init__(self):
        self.points = []
        self.faces = []

    def section(self, points, capped=True):
        """Extrude a Y/Z profile across a panel. Open strips use no end caps."""
        start = len(self.points)
        n = len(points)
        for x in (-WIDTH/2, WIDTH/2):
            self.points.extend((x,y,z) for y,z in points)
        for i in range(n if capped else n-1):
            a, b = start+i, start+(i+1)%n
            self.faces.append((a, b, b+n, a+n))
        if capped:
            self.faces.append(tuple(reversed(range(start, start+n))))
            self.faces.append(tuple(range(start+n, start+2*n)))

    def rail(self, z, depth, height):
        y, k = depth/2, .002
        self.section([(-y+k,z), (y,z), (y,z+height), (-y+k,z+height),
                      (-y,z+height-k), (-y,z+k)])

    def tape(self, x, y, width):
        # The flat ladder tapes are visible from both sides through the gaps.
        i = len(self.points)
        self.points.extend([(x-width/2,y,BOTTOM_RAIL), (x+width/2,y,BOTTOM_RAIL),
                            (x+width/2,y,HEAD), (x-width/2,y,HEAD)])
        self.faces.append((i,i+1,i+2,i+3))

    def wand(self, x, y):
        # Six-sided tilt wand with a short, slightly wider grip.
        previous = None
        for z, radius in ((HEAD-.75,.004), (HEAD-.68,.004),
                          (HEAD-.673,.0025), (HEAD,.0025)):
            ring = []
            for i in range(6):
                t = tau*i/6
                ring.append(len(self.points))
                self.points.append((x+radius*cos(t),y+radius*sin(t),z))
            if previous:
                for i in range(6):
                    self.faces.append((previous[i-1],previous[i],ring[i],ring[i-1]))
            else:
                self.faces.append(tuple(reversed(ring)))
            previous = ring

    def make(self, name, group, root, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        group.objects.link(obj)
        obj.parent = root
        obj.location.x = -(WIDTH+GAP)
        return obj


def repeat(obj, label, count, offset):
    array = obj.modifiers.new(label, 'ARRAY')
    array.count = count
    array.use_relative_offset = False
    array.use_constant_offset = True
    array.constant_offset_displace = offset
    array.use_merge_vertices = False


def build(scene):
    if 'Blinds' in scene.objects:
        raise ValueError('Blinds already present')
    group = bpy.data.collections.new('18 Venetian blinds')
    scene.collection.children.link(group)
    root = bpy.data.objects.new('Blinds', None)
    group.objects.link(root)
    root.empty_display_size = .045
    root.location = (0, .480, scene.objects['Desk']['surface_z']+.048)
    root['width'] = 3*WIDTH + 2*GAP
    root['height'] = HEIGHT
    root['panel_spacing'] = WIDTH + GAP

    solid = runpy.run_path(str(HERE/'solid.py'))['make_solid']
    rgb = runpy.run_path(str(HERE/'style.py'))['rgb']
    ivory = solid('Blinds | Warm ivory', rgb('F1EEE6'))
    linen = solid('Blinds | Woven tapes', rgb('CBC6BC'))
    for mat, value in ((ivory,.54), (linen,.88)):
        shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Roughness'].default_value = mat.roughness = value
        mat.use_backface_culling = False

    # A shallow crown catches light along each blade. The front lip faces
    # toward the room (-Y), and the back edge rises toward the window.
    dy, dz = DEPTH*cos(TILT)/2, DEPTH*sin(TILT)/2
    blade = Profile()
    blade.section([(dy,dz), (0,.0016), (-dy,-dz), (-dy,-dz-.0014)], capped=False)
    slats = blade.make('Blind_Slats', group, root, ivory)
    slats.location.z = FIRST
    repeat(slats, 'Slats per panel', COUNT, (0,0,PITCH))

    hardware = Profile()
    hardware.rail(0, .051, BOTTOM_RAIL)
    hardware.rail(HEAD, .067, HEAD_RAIL)
    hardware.wand(WIDTH/2-.035, -.029)
    rails = hardware.make('Blind_Rails_and_Wands', group, root, ivory)

    cords = Profile()
    for x in (-WIDTH*.35, WIDTH*.35):
        cords.tape(x, -dy-.0005, .0045)
        cords.tape(x, dy+.0005, .0025)
    tapes = cords.make('Blind_Ladder_Tapes', group, root, linen)
    for obj in (slats, rails, tapes):
        repeat(obj, 'Window panels', 3, (WIDTH+GAP,0,0))
    bpy.context.view_layer.update()
    return root


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved warm lamp scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Blinds.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the blinds scene')
