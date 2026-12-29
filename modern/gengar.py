"""Add a small waving Gengar to the center of the Modern riser. Units are mm."""
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


HERE = Path(__file__).resolve().parent
VIOLET, PLUM = '7750A5', '684292'
RED, INK, WHITE = 'E43529', '21172E', 'FFF8EF'


class Figure:
    def __init__(self):
        self.points, self.faces, self.colors = [], [], []
        self.parts = {}

    def part(self, name):
        self.parts[name] = len(self.points)

    def vertex(self, point):
        self.points.append(tuple(point))
        return len(self.points)-1

    def face(self, indices, color=VIOLET):
        self.faces.append(tuple(indices))
        self.colors.append(color)

    def bridge(self, a, b, color=VIOLET):
        for i in range(len(a)):
            self.face((a[i-1], a[i], b[i], b[i-1]), color)

    def sweep(self, profile, n, color=VIOLET):
        """Sweep an elliptical section, leaving the buried end open."""
        centers = [Vector(p[:3]) for p in profile]
        u = Vector((1, 0, 0))
        ring = None
        for i, (x, y, z, width, depth) in enumerate(profile):
            center = centers[i]
            if width == 0:
                end = self.vertex(center)
                for k in range(n):
                    self.face((ring[k-1], ring[k], end), color)
                return
            axis = (centers[min(i+1, len(profile)-1)] - centers[max(0, i-1)]).normalized()
            if abs(u.dot(axis)) > .97:
                u = Vector((0, 1, 0))
            v = axis.cross(u).normalized()
            u = v.cross(axis)
            new = [self.vertex(center + u*(width*cos(t)) + v*(depth*sin(t)))
                   for t in (tau*k/n for k in range(n))]
            if ring:
                self.bridge(ring, new, color)
            ring = new
        self.face(ring, color)

    def finish(self, group):
        mesh = bpy.data.meshes.new('Gengar | Waving')
        mesh.from_pydata([tuple(x*.001 for x in p) for p in self.points], [], self.faces)
        mesh.update()
        rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
        solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
        attr = mesh.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
        palette = {color:rgb(color) for color in set(self.colors)}
        for face, color in zip(mesh.polygons, self.colors):
            face.use_smooth = True
            for index in face.loop_indices:
                attr.data[index].color = palette[color]
        mesh.color_attributes.active_color = attr
        material = solid('Gengar | Painted vinyl', palette[VIOLET])
        tree = material.node_tree
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Roughness'].default_value = .48
        color = tree.nodes.new('ShaderNodeVertexColor')
        color.layer_name = attr.name
        color.location = shader.location + Vector((-240,0))
        tree.links.new(color.outputs['Color'], shader.inputs['Base Color'])
        mesh.materials.append(material)
        obj = bpy.data.objects.new('Gengar', mesh)
        group.objects.link(obj)
        stops = list(self.parts.values())[1:]+[len(self.points)]
        for (name, first), stop in zip(self.parts.items(), stops):
            obj.vertex_groups.new(name=name).add(list(range(first, stop)), 1, 'REPLACE')
        return obj


def expression():
    # Outlines on the front of the head, in X/Z. Later contours take priority.
    yield RED, [(-17.6,52.3), (-13.2,50.4), (-8.5,48.8), (-4,47.6), (-1,47.2),
                (-3.6,44.9), (-6.5,43.5), (-9.1,43.3), (-11.9,44.4), (-14.6,47)]
    yield RED, [(1.6,46.9), (3.6,52.1), (6.7,56.1), (9.2,57.2), (11.7,56.6),
                (14.4,54.3), (15.7,51.7), (15.6,48.9), (14.4,47.3),
                (11.8,46.3), (7.2,46.8), (4,47)]
    yield INK, [(-7.3,48.4), (-4,47.55), (-4.05,46.1), (-4.8,45.1),
                (-6,45.25), (-7,46.4)]
    yield WHITE, [(-6.7,47.97), (-4.6,47.44), (-4.7,46.4), (-5.2,45.9),
                  (-6.15,46.4)]
    for color, w, h in ((INK,1.53,3.14), (WHITE,.93,2.37)):
        yield color, [(12.65+w*cos(t)-.28*h*sin(t), 51.1+h*sin(t))
                      for t in (i*tau/10 for i in range(10))]
    yield WHITE, [(7.8,56.1), (9.6,56.5), (11.9,55.6), (14.25,53.25),
                  (11.65,55.05), (9.65,55.8)]

    # Six teeth. The dark separators lean with the upward curl of the smile.
    top = [(-17.6,42.2), (-15,40.8), (-11.5,40.1), (-5.6,39.85), (1,40.3),
           (7.4,41.7), (12.9,43.6), (16.1,45.1), (18,46.6)]
    bottom = [(-17.1,40.3), (-14.7,36.9), (-10.1,33.5), (-3.7,30.7),
              (3.1,29.1), (9.55,29.4), (14.9,31.7), (17.7,35.4), (18.8,40.2)]
    # Share vertices between teeth and dividers so the enamel has no slivers.
    def divided(curve):
        edge = list(curve[:2])
        for i in range(2,7):
            x,z = curve[i]
            for j in (i-1,i+1):
                dx = curve[j][0]-x
                f = .19/abs(dx)
                edge.append((x+f*dx, z+f*(curve[j][1]-z)))
        return edge+curve[-2:]

    upper, lower = divided(top), divided(bottom)
    yield WHITE, upper + lower[::-1]
    for i in range(2,12,2):
        yield INK, [upper[i], upper[i+1], lower[i+1], lower[i]]


def body(m):
    m.part('Body and face')
    # Height, half-width and depth. The face replaces the front panels so the
    # expression sits on the same curved surface, without floating decals.
    profile = [(8,9,8), (11,17,14), (16,21.6,17.8), (24,24.2,20.4),
               (35,25.1,21.5), (45,24.8,21.2), (53,23.4,19.2), (60,18.2,15),
               (64,11,9.6), (65,5,5)]
    rows = []
    for j, (z,rx,ry) in enumerate(profile):
        row = {}
        for k in range(-8,8):
            if 3 < j < 7 and -3 < k < 3:
                continue
            t = k*pi/8
            row[k] = m.vertex((rx*sin(t), -ry*cos(t), z))
        if j:
            prev = rows[-1]
            for k in range(-8,8):
                if 4 <= j <= 7 and -3 <= k < 3:
                    continue
                nxt = k+1 if k<7 else -8
                m.face((prev[k], prev[nxt], row[nxt], row[k]))
        rows.append(row)
    m.face(reversed(rows[0].values()))
    m.face(rows[-1].values())
    border = ([rows[3][k] for k in range(-3,4)] + [rows[j][3] for j in range(4,7)]
              + [rows[7][k] for k in range(3,-4,-1)] + [rows[j][-3] for j in range(6,3,-1)])
    points = [Vector((m.points[i][0], m.points[i][2])) for i in border]
    loops, colors = [list(range(len(points)))], [VIOLET]
    for color, line in expression():
        coords = [Vector(p) for p in line]
        if sum(a.cross(b) for a,b in zip(coords,coords[1:]+coords[:1])) < 0:
            coords.reverse()
        loops.append(list(range(len(points), len(points)+len(coords))))
        points.extend(coords)
        colors.append(color)
    # Support points keep the cheeks and smile round between contours.
    for z in (29,35,41,47,53,57):
        points.extend(Vector((x,z)) for x in range(-18,19,6))
    xy,_,tris,sources,_,owners = delaunay_2d_cdt(points, [], loops, 1, .0001)
    ids = []
    for (x,z), source in zip(xy,sources):
        if source and source[0] < len(border):
            ids.append(border[source[0]])
            continue
        a,b = next((a,b) for a,b in zip(profile,profile[1:]) if a[0] <= z <= b[0])
        f = (z-a[0])/(b[0]-a[0])
        rx,ry = (a[i]+f*(b[i]-a[i]) for i in (1,2))
        ids.append(m.vertex((x,-ry*sqrt(1-(x/rx)**2),z)))
    for tri, layers in zip(tris,owners):
        if 0 not in layers:
            continue
        m.face([ids[i] for i in tri], colors[max(layers)])


def silhouette(m):
    m.part('Ears and crest')
    m.sweep([(-14,0,54,10,8), (-21,0,59,8.3,6.5), (-34,1,70,0,0)], 8)
    m.sweep([(12,0,54,10.5,8.5), (15.7,0,62,8,6.5), (21.5,1,80,0,0)], 8)
    for x,z,r in ((-9,65.6,3.6), (-4,71.3,5), (1.6,68.8,4.3), (6,67.7,3.7)):
        m.sweep([(x,3,62,r,r*.87), (x-1.5,4,z,0,0)], 5)
    m.part('Tail')
    m.sweep([(15,11,16,6,6), (24,13,22,5,4), (31,13,34.5,0,0)], 6, PLUM)
    for sign in (-1,1):
        m.part('Left foot' if sign<0 else 'Right foot')
        # Flat soles share a contact plane; only the tops of the toes show.
        x = sign*17
        m.sweep([(x,0,0,9.5,10), (x,0,4,10,10.8), (x,0,9,9.6,9.5),
                 (sign*13,0,18,8.2,9)], 8)
        for i in (-1,0,1):
            m.sweep([(x+4*i,-7,2.2,2.9,2.2),
                     (x+5*i+sign*1.6,-14+abs(i)*1.8,.5,0,0)], 5)


def arms(m):
    m.part('Waving hand')
    m.sweep([(19,0,46,10,10), (30,-2,45.5,7.7,8.2), (37,-5,46,6.9,6.7),
             (41,-8,50.1,5.8,5.1), (42,-9,53.2,3.6,3.2)], 7)
    for x,z,tx,tz in ((37,50,37.4,56), (41.6,51.6,44.3,58.6), (45,50.4,49.3,55)):
        m.sweep([(x,-9,z,2.65,2.9), ((tx+x)*.5,-10,(tz+z)*.5,2.05,2),
                 (tx,-10.5,tz,0,0)], 5)
    m.part('Bent arm')
    m.sweep([(-19,0,40,9.5,9.2), (-26,-4,34.2,7.4,7.6), (-26,-9,30,6.5,6),
             (-23,-14,30,5.4,5.7), (-21.6,-15,31,3.8,4.2)], 7)
    for x,z,tx,tz in ((-24,33,-21,35.6), (-22.4,31,-18.8,32.6), (-21.8,28.6,-18.2,29.2)):
        m.sweep([(x,-15,z,2.3,2.2), (tx,-18,tz,0,0)], 5)


def build(scene):
    if 'Gengar' in scene.objects:
        raise ValueError('Gengar already present')
    shelf = scene.objects['Riser_Shelf']
    group = bpy.data.collections.new('14 Gengar')
    scene.collection.children.link(group)
    model = Figure()
    for part in (body, silhouette, arms):
        part(model)
    obj = model.finish(group)
    obj.parent = shelf
    obj.location = (0, min(v.co.y for v in shelf.data.vertices)+.067,
                    max(v.co.z for v in shelf.data.vertices))
    bpy.context.view_layer.update()
    return obj


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Hollow Knight scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Gengar.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Gengar'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the Gengar scene')
