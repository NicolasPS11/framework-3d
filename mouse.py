"""Wireless mouse. Profiles in mm, Blender units in metres. Nose points to +Y."""

from math import cos, sin, pi

import bpy
import bmesh


# Centre Y, half-width, crown Z, sweep of the transverse section.
# The last sections follow the diagonal cut behind the click panels.
BACK = [
    (-58, 4, 7, 0), (-56, 11, 14, 0), (-51, 18, 22, 0),
    (-43, 24, 30, 0), (-32, 28, 36, 0), (-19, 30.7, 39.2, 0),
    (-6, 31.7, 39.6, -1), (5, 32, 38.4, -6), (12, 32, 37, -11),
]
FRONT = [
    (12.8, 32, 36.8, -11), (22, 31.7, 34.5, -10),
    (35, 30.8, 30.8, -9), (46, 29.6, 26.5, -9),
    (51, 29, 24.1, -9.5), (55, 28.5, 22, -10),
    (58, 27.6, 19.8, -11),
]
SHELL = (0.15, 0.16, 0.18)
BUTTON = (0.19, 0.20, 0.22)
TRIM = (0.065, 0.07, 0.08)


def part(group, root, name, points, faces, color, origin=(0, 0, 0), mirror=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple((p[i]-origin[i])*0.001 for i in range(3))
                      for p in points], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    if not mirror:
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    for edge in bm.edges:
        edge.smooth = edge.calc_face_angle(0) < 0.82
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.parent = root
    obj.location = tuple(v*0.001 for v in origin)
    obj.color = (*color, 1)
    if mirror:
        mod = obj.modifiers.new("Symmetric shell", 'MIRROR')
        mod.merge_threshold = 0.00001
        mod.use_clip = True
    return obj


def point(profile, t, lift=0):
    y, width, z, sweep = profile
    return (width*t, y + sweep*t**1.42,
            z - (z-4)*(0.28*t*t + 0.34*t**6) + lift)


def strip(faces, previous, current, closed=False):
    start = 0 if closed else 1
    for i in range(start, len(current)):
        faces.append((previous[i-1], previous[i], current[i], current[i-1]))


def shell(group, root):
    vertices, faces = [], []
    previous = None
    for profile in BACK + FRONT:
        y, w, z, sweep = profile
        # Step down under the two paddles to leave a narrow reveal.
        recess = -1.9 if y >= FRONT[0][0] else 0
        row = [point(profile, t, recess) for t in (0, .23, .55, .79, .925)]
        row.extend([(.99*w, y+sweep, z*.31), (w, y+sweep, z*.16),
                    (.94*w, y+sweep, 0), (0, y, 0)])
        indices = list(range(len(vertices), len(vertices)+len(row)))
        vertices.extend(row)
        if previous is not None:
            strip(faces, previous, indices)
        else:
            faces.append(tuple(reversed(indices)))
        previous = indices
    # Close the swept nose in strips so the underside follows its outline.
    underside = len(faces)-1
    edge = [previous[-1]]
    for i in (1, 2, 3):
        x, y, _ = vertices[previous[i]]
        edge.append(len(vertices))
        vertices.append((x, y, 0))
    edge.append(previous[-2])
    for i in range(3):
        faces.append((previous[i], previous[i+1], edge[i+1], edge[i]))
    faces.append((*previous[3:8], edge[3]))
    # Split the last underside face along the same curved edge.
    last = faces[underside]
    faces[underside] = (last[0], last[1], last[2], *edge[1:4], last[3])
    part(group, root, "Mouse_Body", vertices, faces, SHELL, mirror=True)


def paddles(group, root):
    # Widen the central opening around the wheel, closing it at the nose.
    vertices, faces = [], []
    previous = None
    for profile, inner in zip(FRONT, (7.1, 7.1, 7.1, 6.9, 4.8, .55, .55)):
        t = inner/profile[1]
        row = [point(profile, t, -.35), point(profile, t+.025, .05),
               point(profile, .55, .05), point(profile, .79, .05),
               point(profile, .917, -.25), point(profile, .91, -2.55),
               point(profile, t, -2.55)]
        indices = list(range(len(vertices), len(vertices)+len(row)))
        vertices.extend(row)
        if previous is None:
            faces.append(tuple(reversed(indices)))
        else:
            strip(faces, previous, indices, closed=True)
        previous = indices
    faces.append(tuple(previous))
    part(group, root, "Mouse_Buttons", vertices, faces, BUTTON, mirror=True)


def wheel(group, root):
    # A rounded tyre with a true axle pivot for scrolling.
    vertices, faces = [], []
    centre = (0, 34.5, 25.8)
    steps = 16
    for x, r in [(-3.3, 9.2), (-2.4, 10.1), (2.4, 10.1), (3.3, 9.2)]:
        ring = []
        for i in range(steps):
            a = 2*pi*i/steps
            ring.append(len(vertices))
            vertices.append((x, centre[1]+r*cos(a), centre[2]+r*sin(a)))
        if x < -3:
            faces.append(tuple(reversed(ring)))
        else:
            strip(faces, previous, ring, closed=True)
        previous = ring
    faces.append(tuple(ring))
    part(group, root, "Mouse_Wheel", vertices, faces, TRIM, centre)


def controls(group, root):
    # Small raised thumb switches on the left and a single oval top switch.
    for name, centre, half_width, half_length, side in (
            ("Mouse_DPI", (0, 17.6, 34.7), 2.9, 4.1, False),
            ("Mouse_Thumb_Back", (-30.2, -7.4, 14.8), 2.65, 6.7, True),
            ("Mouse_Thumb_Front", (-30.2, 7.4, 14.8), 2.65, 6.7, True)):
        vertices, faces = [], []
        for depth, scale in ((-1.8, 1), (1.6, 1), (2.2, .79)):
            ring = []
            for i in range(8):
                a = 2*pi*i/8 + pi/8
                u = half_width*scale*cos(a)
                v = half_length*scale*sin(a)
                delta = (-depth, v, u) if side else (u, v, depth-.25*v)
                ring.append(len(vertices))
                vertices.append(tuple(x+d for x, d in zip(centre, delta)))
            if depth < 0:
                faces.append(tuple(reversed(ring)))
            else:
                strip(faces, previous, ring, closed=True)
            previous = ring
        faces.append(tuple(ring))
        part(group, root, name, vertices, faces, TRIM, centre)


def build_mouse(group):
    root = bpy.data.objects.new("Mouse", None)
    root.empty_display_size = 0.01
    group.objects.link(root)
    shell(group, root)
    paddles(group, root)
    wheel(group, root)
    controls(group, root)
    return root
