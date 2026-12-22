"""Framework coaster and empty mug. Dimensions in millimetres, +Y toward monitor.

The artwork uses the actual absolute M/L/C/Z paths and nested transforms of
Logo_FrameWork_1.svg. Native Bezier splines remain editable in the saved file.
Only the perimeter, edge profile and mug are inferred from the photograph.
"""

from math import atan2, cos, sin, tau, radians
from pathlib import Path
import re
from xml.etree import ElementTree

import bpy
from mathutils import Vector


SVG = Path(__file__).with_name("Logo_FrameWork_1.svg")
# Compact raster of Logotipo_FrameWork_Color.svg, including white UV padding.
MUG_PRINT = Path(__file__).with_name("Mug_logo.png")
ORIGIN = Vector((41.6, 41.9))
HEIGHT = 6.5
WHITE = (1, 1, 1, 1)


def linear_color(rgb):
    def channel(v):
        v /= 255
        return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
    return (*map(channel, rgb), 1)


def split(segment, t):
    a, b, c, d = segment
    e, f, g = a.lerp(b, t), b.lerp(c, t), c.lerp(d, t)
    h, i = e.lerp(f, t), f.lerp(g, t)
    p = h.lerp(i, t)
    return (a, e, h, p), (p, i, g, d)


def clip_left(segments):
    """The source artboard clips the leftmost 0.23 mm of three shapes."""
    visible = []
    for seg in segments:
        start, end = seg[0].x >= 0, seg[-1].x >= 0
        if start and end:
            visible.append(seg)
        elif start != end:
            lo, hi = 0., 1.
            for _ in range(30):
                t = (lo+hi)/2
                if (split(seg, t)[0][-1].x >= 0) == start:
                    lo = t
                else:
                    hi = t
            visible.append(split(seg, t)[0 if start else 1])
    result = []
    for i, seg in enumerate(visible):
        a, b = visible[i-1][-1], seg[0]
        if (b-a).length > .00001:
            result.append((a, a, b, b))
        result.append(seg)
    return result


def artwork(path):
    doc = ElementTree.parse(path).getroot()
    x0, y0, width, height = map(float, doc.attrib['viewBox'].split())
    if (x0, y0, width, height) != (0, 0, 1080, 989):
        raise ValueError("Unexpected Framework artboard")
    layers = []

    def walk(node, matrices):
        if 'transform' in node.attrib:
            transform = node.attrib['transform']
            if not transform.startswith("matrix("):
                raise ValueError(transform)
            matrices = [tuple(map(float, transform[7:-1].split(',')))] + matrices
        if node.tag.endswith('}path'):
            rgb = tuple(map(int, re.search(r'rgb\(([^)]+)\)', node.attrib['style'])[1].split(',')))
            tokens = iter(re.findall(r'[a-zA-Z]|-?\d+(?:\.\d+)?', node.attrib['d']))

            def read():
                x, y = float(next(tokens)), float(next(tokens))
                for a, b, c, d, e, f in matrices:
                    x, y = a*x+c*y+e, b*x+d*y+f
                return Vector((x/10, (height-y)/10))

            contours = []
            segments = []
            for command in tokens:
                if command == 'M':
                    start = point = read()
                elif command == 'C':
                    segment = (point, read(), read(), read())
                    segments.append(segment)
                    point = segment[-1]
                elif command == 'L':
                    end = read()
                    segments.append((point, point, end, end))
                    point = end
                elif command == 'Z':
                    if point != start:
                        segments.append((point, point, start, start))
                    contours.append(clip_left(segments))
                    segments = []
                else:
                    raise ValueError(f"Unsupported SVG command {command}")
            layers.append((rgb, contours))
        for child in node:
            walk(child, matrices)

    walk(doc, [])
    if [len(loops) for _, loops in layers] != [2, 1, 1, 1]:
        raise ValueError("Expected the five Framework logo contours")
    return layers


def outline():
    # The two upper steps follow the projecting stripes of the die-cut badge.
    pts = [Vector((3.2, -3.3))]

    def line(x, y):
        pts.append(Vector((x, y)))

    def arc(b, c, d, steps=4):
        section = (pts[-1], Vector(b), Vector(c), Vector(d))
        pts.extend(split(section, i/steps)[0][-1] for i in range(1, steps+1))

    line(78.3, -3.3)
    arc((83, -3.3), (86.65, .45), (86.65, 5.1), 5)
    line(86.65, 35.6)
    arc((86.65, 38.6), (87.5, 40.1), (89.3, 42.5))
    arc((97.6, 53.8), (105.2, 67.6), (111, 81.4), 7)
    arc((112.2, 84.1), (110.2, 87.05), (107.25, 87.05), 5)
    line(96.1, 87.05)
    arc((92.6, 87.05), (91.1, 88.5), (92.6, 91.7))
    line(95.9, 96.6)
    arc((97.1, 99.35), (95.1, 102.25), (92.1, 102.25), 5)
    line(76, 102.25)
    arc((71, 102.25), (71.7, 98.45), (66.4, 98.45))
    line(51.4, 98.45)
    arc((46.7, 98.45), (44.3, 87.05), (38, 87.05), 6)
    line(4.7, 87.05)
    arc((.1, 87.05), (-3.4, 83.3), (-3.4, 78.7), 5)
    line(-3.4, 3.6)
    arc((-3.4, -.3), (-.5, -3.3), (3.2, -3.3), 5)
    return [p-ORIGIN for p in pts[:-1]]


def link(group, name, data, color, parent=None):
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.color = color
    obj.parent = parent
    return obj


def surface(group, name, parent, color, contours, edge=None):
    # The white surround uses the same five loops as holes. All colours lie
    # on a single plane without decals, hidden layers or depth offsets.
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '2D'
    curve.fill_mode = 'FRONT'
    curve.resolution_u = 8
    if edge is not None:
        spline = curve.splines.new('POLY')
        spline.points.add(len(edge)-1)
        for p, v in zip(spline.points, edge):
            p.co = (v.x*.001, v.y*.001, 0, 1)
        spline.use_cyclic_u = True
    for loop in contours:
        spline = curve.splines.new('BEZIER')
        spline.bezier_points.add(len(loop)-1)
        for i, bp in enumerate(spline.bezier_points):
            prev, seg = loop[i-1], loop[i]
            bp.handle_left_type = bp.handle_right_type = 'FREE'
            bp.co = ((seg[0]-ORIGIN)*.001).to_3d()
            bp.handle_left = ((prev[2]-ORIGIN)*.001).to_3d()
            bp.handle_right = ((seg[1]-ORIGIN)*.001).to_3d()
            if prev[2] == prev[3]:
                bp.handle_left_type = 'VECTOR'
            if seg[0] == seg[1]:
                bp.handle_right_type = 'VECTOR'
        spline.use_cyclic_u = True
    obj = link(group, name, curve, color, parent)
    obj.location.z = HEIGHT*.001
    return obj


def bands(group, name, parent, color, rings, bottom=False, cap=False):
    n = len(rings[0])
    faces = []
    for row in range(len(rings)-1):
        for i in range(n):
            a, b = row*n+i, row*n+(i+1)%n
            faces.append((a, b, b+n, a+n))
    if bottom:
        faces.append(tuple(reversed(range(n))))
    if cap:
        faces.append(tuple(range(n*(len(rings)-1), n*len(rings))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(.001*x for x in p) for ring in rings for p in ring], [], faces)
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth = len(f.vertices) == 4
    return link(group, name, mesh, color, parent)


def build_coaster(group, path=SVG):
    layers = artwork(path)
    edge = outline()

    def rim(z, scale):
        return [(p.x*scale, p.y*scale, z) for p in edge]

    base = bands(group, "Coaster", None, linear_color(layers[0][0]),
                 [rim(0, .993), rim(.4, 1), rim(5.25, 1)], bottom=True)
    bands(group, "Coaster_Rim", base, WHITE, [rim(5.25, 1), rim(6.15, 1), rim(HEIGHT, .994)])
    surface(group, "Coaster_White", base, WHITE,
            [loop for _, loops in layers for loop in loops], [v*.994 for v in edge])
    for label, (rgb, loops) in zip(("Navy", "Gold", "Red", "Orange"), layers):
        obj = surface(group, "Framework_"+label, base, linear_color(rgb), loops)
        obj["svg_fill"] = "#%02X%02X%02X" % rgb
    return base


def mug_print(body):
    """Wrap the print over eight existing panels. Leave the inside plain."""
    mesh = body.data
    uv = mesh.uv_layers.new(name="Cup_Print")
    for face in mesh.polygons:
        z = face.center.z
        x, y = face.center.xy
        # Only the outer wall between 14 and 81 mm carries the print.
        front = .014 < z < .081 and face.normal.y > .5 and x*x + y*y > .034**2
        for i in face.loop_indices:
            v = mesh.vertices[mesh.loops[i].vertex_index].co
            if front:
                u = .5 + atan2(-v.x, v.y) / radians(120)
                uv.data[i].uv = (u, .5 + (v.z-.0475)/.07435)
            else:
                # Sample the padded white margin on the lip, underside and back.
                uv.data[i].uv = (.05 + v.x, .05 + v.y*.45 + v.z*.3)
    image = bpy.data.images.load(str(MUG_PRINT), check_existing=True)
    image.colorspace_settings.name = 'sRGB'
    if not image.packed_file:
        image.pack()
    mat = bpy.data.materials.new("Cup | White ceramic with Framework print")
    mat.use_nodes = True
    tree = mat.node_tree
    shader = next(node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = .32
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (shader.location.x-340, shader.location.y)
    tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    tree.nodes.active = tex
    mesh.materials.append(mat)


def build_mug(group):
    # Revolve the entire section, including a soft lip and an empty interior.
    profile = [(27, 0), (29, .7), (31.5, 3), (33, 7), (34, 14),
               (37, 81), (36.6, 82.1), (35.5, 82.6),
               (34.4, 82.1), (34, 81), (31, 14), (30, 10), (27, 7.5)]
    body = bands(group, "Cup", None, WHITE,
                 [[(r*cos(i*tau/24), r*sin(i*tau/24), z) for i in range(24)]
                  for r, z in profile], bottom=True, cap=True)
    # A D-shaped grip with broader attachments at the ceramic body.
    path = [(34.7, 66), (41, 67), (49, 67.5), (55, 65), (59, 60),
            (60, 53), (59, 46), (56, 39), (51, 33), (44, 27), (38, 24), (32.7, 23.3)]
    rings = []
    for i, (x, z) in enumerate(path):
        tangent = (Vector(path[min(i+1, len(path)-1)])-Vector(path[max(0, i-1)])).normalized()
        normal = Vector((-tangent.y, 0, tangent.x))
        width = 5.2 if i in (0, len(path)-1) else 4.1
        rings.append([Vector((x, 0, z)) + normal*width*cos(k*tau/8)
                      - Vector((0, 5.7*sin(k*tau/8), 0)) for k in range(8)])
    bands(group, "Cup_Handle", body, WHITE, rings)
    body.rotation_euler.z = radians(195)
    mug_print(body)
    return body


def build_set(group):
    holder = build_coaster(group)
    cup = build_mug(group)
    cup.parent = holder
    cup.location = (-.011, .012, HEIGHT*.001)
    return holder
