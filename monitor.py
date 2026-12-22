"""Framework monitor, modelled in metres. Screen faces -Y, feet rest on Z=0."""

from math import cos, sin, pi, hypot

import bpy


DIAGONAL_INCHES = 32.0
SCREEN_WIDTH = DIAGONAL_INCHES * 0.0254 * 16 / hypot(16, 9)
SCREEN_HEIGHT = SCREEN_WIDTH * 9 / 16
RIM, CHIN = 0.0036, 0.017
CLEARANCE = 0.136
REAR = 0.042
HUB_HEIGHT = 0.056
CORNER_STEPS = 3


def _part(group, root, name, vertices, faces, pivot, bevel=0):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x-pivot[0], y-pivot[1], z-pivot[2])
                      for x, y, z in vertices], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.parent = root
    obj.location = pivot
    if bevel:
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        edge = obj.modifiers.new("Edge radius", 'BEVEL')
        edge.width = bevel
        edge.segments = 1
        edge.limit_method = 'ANGLE'
        edge.angle_limit = 0.24
        edge.harden_normals = True
        obj.modifiers.new("Flat panels", 'WEIGHTED_NORMAL').keep_sharp = True
    return obj


def _bridge(faces, a, b, skip=None):
    for i in range(len(a)):
        if i != skip:
            j = (i + 1) % len(a)
            faces.append((a[i], b[i], b[j], a[j]))


def _panel(group, root):
    w = SCREEN_WIDTH / 2
    bottom = CLEARANCE + CHIN
    top = bottom + SCREEN_HEIGHT
    centre = (bottom + top) / 2
    # One independent display quad. The housing has a matching open aperture.
    def aperture(y, gap):
        return [(w+gap, y, bottom-gap), (w+gap, y, top+gap),
                (-w-gap, y, top+gap), (-w-gap, y, bottom-gap)]

    screen = _part(group, root, "Monitor_Screen", aperture(0.0012, 0),
                   [(0, 1, 2, 3)], (0, 0.0012, centre))
    uv = screen.data.uv_layers.new(name="UVMap")
    for corner, point in zip(uv.data, ((1, 0), (1, 1), (0, 1), (0, 0))):
        corner.uv = point
    # Solid viewport distinction only. No material or image is assigned.
    screen.color = (0.14, 0.16, 0.19, 1)
    vertices = aperture(0.0012, 0) + aperture(0, 0.0007)
    faces = []
    _bridge(faces, range(4), range(4, 8))

    def rim(y, inset, radius):
        start = len(vertices)
        for k, (sx, sz) in enumerate(((1,-1), (1,1), (-1,1), (-1,-1))):
            cx = sx * (w + RIM - inset - radius)
            cz = (top + RIM if sz > 0 else CLEARANCE) - sz * (inset + radius)
            for i in range(CORNER_STEPS + 1):
                angle = (k - 1 + i / CORNER_STEPS) * pi / 2
                vertices.append((cx + radius*cos(angle), y, cz + radius*sin(angle)))
        return range(start, len(vertices))

    # Connect sharp display corners to the rounded exterior without a second
    # surface beneath the screen. The lower border is deeper than the sides.
    outer = rim(0, 0.0008, 0.0032)
    for k in range(4):
        start = k * (CORNER_STEPS + 1)
        end = start + CORNER_STEPS
        for i in range(start, end):
            faces.append((4+k, outer[i], outer[i+1]))
        faces.append((4+k, outer[end], outer[(end+1) % len(outer)], 4+(k+1) % 4))

    # Narrow edge highlight, slim sidewall and a shallow tapered rear cover.
    for profile in ((0.0008, 0, 0.004), (0.015, 0, 0.004),
                    (0.017, 0.002, 0.003), (0.017, 0.018, 0.009),
                    (0.038, 0.062, 0.016), (REAR, 0.076, 0.017)):
        following = rim(*profile)
        _bridge(faces, outer, following)
        outer = following
    hub = len(vertices)
    vertices.append((0, REAR, centre))
    for i, v in enumerate(outer):
        faces.append((hub, outer[(i+1) % len(outer)], v))
    _part(group, root, "Monitor_Housing", vertices, faces, (0, REAR, centre))


def _foot(group, root):
    # A single continuous Y-shaped casting. Cross-sections run left to right.
    # Each tuple gives X, near/far Y, bottom Z and top Z.
    arm = [(0.026, 0.024, 0.084, 0.024, HUB_HEIGHT),
           (0.255, -0.090, -0.054, 0, 0.022),
           (0.275, -0.100, -0.066, 0, 0.019)]
    vertices, faces, rings = [], [], []
    for sign, sections in ((-1, reversed(arm)), (1, arm)):
        for x, front, back, low, high in sections:
            rings.append(range(len(vertices), len(vertices)+4))
            vertices.extend([(sign*x, front, low), (sign*x, back, low),
                             (sign*x, back, high), (sign*x, front, high)])
    faces.extend([tuple(reversed(rings[0])), tuple(rings[-1])])
    for i in range(len(rings)-1):
        _bridge(faces, rings[i+1], rings[i], skip=1 if i == 2 else None)

    # The third contact is behind the upright, hidden in the front view.
    left, right = rings[2:4]
    prev = (left[1], left[2], right[2], right[1])
    for y, half, low, high in ((0.135, 0.018, 0, 0.021), (0.151, 0.018, 0, 0.018)):
        ring = range(len(vertices), len(vertices)+4)
        vertices.extend([(-half,y,low), (-half,y,high), (half,y,high), (half,y,low)])
        _bridge(faces, ring, prev)
        prev = ring
    faces.append(tuple(prev))
    _part(group, root, "Monitor_Base", vertices, faces, (0, 0.054, 0), 0.002)


def _neck(group, root):
    vertices, faces = [], []
    for z, half, front, back in ((HUB_HEIGHT, 0.023, 0.030, 0.078),
                                 (CLEARANCE+0.014, 0.019, REAR, 0.074),
                                 (CLEARANCE+0.17, 0.018, REAR, 0.074)):
        vertices.extend([(-half,front,z), (half,front,z), (half,back,z), (-half,back,z)])
    faces.extend([(3,2,1,0), (8,9,10,11)])
    _bridge(faces, range(4,8), range(4))
    _bridge(faces, range(8,12), range(4,8))
    _part(group, root, "Monitor_Neck", vertices, faces, (0, 0.054, HUB_HEIGHT), 0.0025)


def build_monitor(group):
    root = bpy.data.objects.new("Monitor", None)
    root.empty_display_size = 0.035
    group.objects.link(root)
    _foot(group, root)
    _neck(group, root)
    _panel(group, root)
    return root
