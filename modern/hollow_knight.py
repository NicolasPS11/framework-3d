"""Build the bench miniature on the Modern riser. Local measurements are in mm."""
from math import cos, sin, pi, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
IRON, EDGE, DARK = '404855', '7F8B99', '252D3A'
STONE, SLATE = '475467', '58667A'
MASK, BLACK, CLOAK, FOLD = 'E7F0F6', '090C14', '253E70', '172747'


class Miniature:
    """One mesh with solid corner colors and selectable groups for each part."""

    def __init__(self):
        self.vertices, self.faces, self.paint = [], [], []
        self.parts = {}

    def part(self, name):
        self.parts[name] = len(self.vertices)

    def ring(self, points):
        start = len(self.vertices)
        self.vertices.extend(tuple(v*.001 for v in p) for p in points)
        return tuple(range(start, len(self.vertices)))

    def face(self, indices, color, smooth=False):
        self.faces.append(indices)
        self.paint.append((color, smooth))

    def bridge(self, a, b, color, smooth=True):
        for i in range(len(a)):
            self.face((a[i-1], a[i], b[i], b[i-1]), color, smooth)

    def turn(self, x, y, profile, n, cap=True):
        """Stack rings from bottom to top. Omit occluded bottom faces."""
        previous = None
        for z, rx, ry, color in profile:
            loop = self.ring((x+rx*sin(t), y-ry*cos(t), z)
                             for t in (tau*i/n for i in range(n)))
            if previous:
                self.bridge(previous, loop, color)
            previous = loop
        if cap:
            self.face(loop, color)
        return loop

    @staticmethod
    def sections(path):
        for i, (x, z, radius) in enumerate(path):
            a = path[max(i-1, 0)]
            b = path[min(i+1, len(path)-1)]
            dx, dz = Vector((b[0]-a[0], b[1]-a[1])).normalized()
            yield x, z, dz*radius, -dx*radius

    def sweep(self, path, y, color, n=5):
        previous = None
        for x, z, u, v in self.sections(path):
            r = (u*u+v*v)**.5
            loop = self.ring((x+u*cos(t), y+sin(t)*r, z+v*cos(t))
                             for t in (tau*i/n for i in range(n)))
            if previous:
                self.bridge(previous, loop, color)
            previous = loop
        self.face(loop, color)

    def strip(self, path, y, color):
        # Front-facing ironwork and tapered leaves have no hidden backs.
        last = None
        for x, z, u, v in self.sections(path):
            pair = self.ring(((x-u, y, z-v), (x+u, y, z+v)))
            if last:
                self.face((*last, *reversed(pair)), color)
            last = pair

    def board(self, left, right, front, back, z, h, color):
        def layer(height):
            return self.ring([(left,front,height), (right,front,height),
                              (right,back,height), (left,back,height)])
        low, high = layer(z), layer(z+h)
        self.bridge(low, high, color, False)
        self.face(high, color)

    def finish(self, group):
        mesh = bpy.data.meshes.new('Hollow Knight | Bench miniature')
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
        colors = mesh.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
        palette = {code: rgb(code) for code, _ in self.paint}
        for poly, (code, smooth) in zip(mesh.polygons, self.paint):
            poly.use_smooth = smooth
            for i in poly.loop_indices:
                colors.data[i].color = palette[code]
        mesh.color_attributes.active_color = colors
        solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
        mat = solid('Miniature | Painted resin', rgb(IRON))
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Roughness'].default_value = .47
        paint = tree.nodes.new('ShaderNodeVertexColor')
        paint.layer_name = colors.name
        paint.location = shader.location + Vector((-240, 0))
        tree.links.new(paint.outputs['Color'], shader.inputs['Base Color'])
        mesh.materials.append(mat)
        obj = bpy.data.objects.new('Hollow_Knight', mesh)
        group.objects.link(obj)
        ends = list(self.parts.values())[1:] + [len(self.vertices)]
        for (name, start), end in zip(self.parts.items(), ends):
            obj.vertex_groups.new(name=name).add(list(range(start, end)), 1., 'REPLACE')
        return obj


def plinth(m):
    m.part('Stone base')
    m.turn(0, 0, [(0,32.5,32.5,DARK), (2.2,32.5,32.5,DARK),
                  (3,31.4,31.4,STONE)], 24)
    # Low, faceted paving along the visible front of the plinth.
    for row, (y, count, width) in enumerate(((-10, 6, 8.1), (-18, 5, 7.6), (-25, 4, 5.8))):
        for i in range(count):
            x = (i-(count-1)*.5)*width
            edge = m.ring((x+u*width, y+v, 3) for u,v in
                          ((-.46,-2), (.29,-3), (.46,-1), (.42,3), (-.40,3)))
            peak, = m.ring([(x,y,3.65+.25*((i+row)%3))])
            for k in range(5):
                m.face((edge[k-1], edge[k], peak), SLATE if (i+row)%3 else '505C6D')


def lamppost(m):
    m.part('Streetlamp')
    x, y = -19.5, 5
    profile = [(3,4,DARK), (4.4,4,IRON), (5,3.5,EDGE),
               (16,3,IRON), (16.6,3.7,EDGE), (17.7,3.7,IRON),
               (18.2,3,EDGE), (57,2.1,IRON), (57.6,2.9,EDGE),
               (58.6,2.9,IRON), (59,2.2,EDGE)]
    m.turn(x,y, [(z,r,r,c) for z,r,c in profile], 6, False)
    for i in range(3):
        z = 5.5 + i*3.45
        r = 3.57-i*.15
        band = m.ring((x+r*sin(t), y-r*cos(t), z+.95*(1-sin(t))+h)
                      for t in (-pi/3, 0, pi/3) for h in (-.53,.53))
        for k in (0,2):
            m.face((band[k],band[k+2],band[k+3],band[k+1]), EDGE, True)

    # The highest point of the arch is exactly 90 mm above the shelf.
    arch = [(x,58.7,2.25)]
    for i in range(9):
        t = pi*(1-i/8)
        arch.append((-7.75+11.75*cos(t), 76+11.75*sin(t), 2.25))
    m.sweep(arch, y, IRON, 6)
    spiral = []
    for i in range(23):
        angle = pi+i*.45
        radius = 9.1-i*.37
        spiral.append((-9.15+radius*cos(angle), 75.4+radius*sin(angle), .63-i*.012))
    m.strip(spiral, y, EDGE)
    for i in range(1, 8):
        t = pi+i*.45
        r = 9.1-i*.37
        m.strip([(-9.15+d*cos(t), 75.4+d*sin(t), .31) for d in (r-5.3, r)], y+.15, IRON)
    m.strip([(-9.15,80.35,.43), (-9.15,86.4,.43)], y+.15, IRON)
    bell = [(67,4.7,DARK), (67.7,4.7,EDGE), (73.8,2.1,IRON),
            (74,2.9,EDGE), (75.4,2.9,IRON), (76.4,2.2,EDGE)]
    m.turn(4,y, [(z,r,r,c) for z,r,c in bell], 6, False)
    m.turn(4,y, [(65.9,1.4,1.4,'FFE1A3'), (67.1,3,3,'FFE1A3')], 6, False)


def bench(m):
    m.part('Wrought iron bench')
    for y in (-5.5,-2.3,.9):
        m.board(-14.6,16.6,y,y+2.9,10.2,1.5,IRON)
    for z in (12.7,23):
        m.board(-14,16,3.1,4.4,z,1.05,EDGE)
    for sign in (-1,1):
        def rail(profile, y, color=IRON):
            m.strip([(1+sign*x,z,w) for x,z,w in profile], y, color)
        for y in (-4.7,3.4):
            rail([(16,3,.85), (14.9,5,.63), (14,11,.98)], y, DARK)
        rail([(14,10,.95), (14.4,17,.68), (15,24.5,.65)], 3.2)
        rail([(5,13,.44), (7,17,.42), (11,18,.42), (13,20,.42),
              (12,22,.42), (10,22,.42), (9,20.5,.40), (10.5,20,.35)], 3.5)
        rail([(14.5,14,.4), (12,16.8,.42), (9.5,16.2,.42), (9.7,14.6,.34)], 3.65)
        rail([(5,23.5,.42), (6.2,21,.42), (8.4,20,.4), (9,22,.4)], 3.6)

    m.part('Reeds')
    for i, (tx, tz, bend) in enumerate(((13,31,-3), (16,36,-3), (20,35,-2.8),
                                       (25,29,-1.5), (28,25,-.8), (29,17,0))):
        bx = 19.6 + i*.7
        m.strip([(bx,3,1.15), (bx+.4,9,1.12), ((bx+tx)*.5+bend, tz*.64,.92),
                 (tx-.45, tz-3,.46), (tx,tz,.08)], 5.6+i*.42, IRON if i%2 else DARK)


def knight(m):
    m.part('Feet and cloak')
    for sign in (-1,1):
        x = 1 + sign*1.45
        m.turn(x,-6.35, [(9.2,.8,.9,BLACK), (10.1,1.28,1.46,BLACK),
                         (12.65,1.15,1.32,BLACK)], 6)
    # Alternating radii create folds and a pointed, scalloped hem.
    previous = None
    for z, width, depth in ((11.8,5.7,5.15), (14.7,3.75,3.8), (18.9,2.35,2.3)):
        points = []
        for i in range(16):
            t = tau*i/16
            f = .79 if i%2 else 1
            points.append((1+width*f*sin(t), -2.2-depth*f*cos(t), z+(.95 if i%2 and z<12 else 0)))
        loop = m.ring(points)
        if previous:
            for i in range(16):
                m.face((previous[i-1],previous[i],loop[i],loop[i-1]), CLOAK if i%2 else FOLD)
        previous = loop
    m.turn(1,-2.2, [(17.3,2.65,2.6,FOLD), (18,3.25,3.1,CLOAK),
                    (19.5,2.5,2.45,FOLD)], 8, False)

    m.part('Mask and horns')
    profile = [(18.35,2.75,2.6,MASK), (19.6,5.1,3.9,MASK),
               (22.3,5.95,4.65,MASK), (26.5,5.7,4.4,MASK),
               (28.25,4.3,3.25,MASK), (28.7,2.3,1.9,MASK)]
    m.turn(1,-2.2,profile,12)

    def eye_point(x, z):
        # Match the front two facets of the twelve-sided mask at this height.
        i = 1 if z < 22.3 else 2
        a, b = profile[i:i+2]
        f = (z-a[0])/(b[0]-a[0])
        rx, ry = (a[k]+f*(b[k]-a[k]) for k in (1,2))
        u = abs(x)/rx
        depth = min(1-(2-3**.5)*u, (1+3**.5)/2-u)
        return (1+x,-2.2-ry*depth-.16,z)

    for sign in (-1,1):
        path = [(4.35,26.6,1.45), (6.75,29.4,1.22), (7.15,32,1),
                (6.3,34.1,.84), (4.3,36.9,.09)]
        m.sweep([(1+sign*x,z,r) for x,z,r in path], -2.2, MASK)
        # Slightly convex black insets follow the two sides of the mask.
        eye = m.ring(eye_point(sign*3.03+1.72*cos(t), 22.55+2.04*sin(t))
                     for t in (tau*i/12 for i in range(12)))
        center, = m.ring([(1+sign*3.03,-6.72,22.55)])
        for i in range(len(eye)):
            m.face((eye[i-1],eye[i],center), BLACK, True)


def build(scene):
    if 'Hollow_Knight' in scene.objects:
        raise ValueError('Miniature already present')
    shelf = scene.objects['Riser_Shelf']
    cactus = scene.objects['Column cactus | Pot']
    group = bpy.data.collections.new('13 Hollow Knight')
    scene.collection.children.link(group)
    model = Miniature()
    for part in (plinth, lamppost, bench, knight):
        part(model)
    obj = model.finish(group)
    obj.parent = shelf
    obj.location = (cactus.location.x+.090, cactus.location.y,
                    max(v.co.z for v in shelf.data.vertices))
    bpy.context.view_layer.update()
    return obj


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Modern cactus scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Hollow_Knight.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Hollow Knight'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the miniature scene')
