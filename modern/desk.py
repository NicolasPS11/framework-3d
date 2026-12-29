"""Two-level desk in metres. Front is -Y. All dimensions are finished sizes."""
from math import cos, sin, pi
import bpy

WIDTH, DEPTH, HEIGHT = 1.60, .75, .75
TOP = .033
JOINT = HEIGHT - TOP
LEG_X, LEG_Y = .659, .273
SPLAY_X, SPLAY_Y = .087, .053
SHOULDER, FOOT = .065, .035
APRON = .075
SHELF_WIDTH, SHELF_DEPTH, SHELF_Y = 1.16, .29, .185
CLEARANCE, SHELF_THICKNESS = .103, .022
SHELF_HEIGHT = HEIGHT + CLEARANCE + SHELF_THICKNESS


def pivot(group, name, at=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    group.objects.link(obj)
    obj.parent = parent
    obj.location = at
    obj.empty_display_size = .045
    return obj


def rectangle(w, d, z, x=0., y=0., radius=0.):
    points = []
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        cx, cy = x + sx*(w/2-radius), y + sy*(d/2-radius)
        for j in range(4 if radius else 1):
            t = (i + j/3)*pi/2
            points.append((cx+radius*cos(t), cy+radius*sin(t), z))
    return points


def part(group, parent, name, at, rings, mat, bevel, mirror=()):
    n = len(rings[0])
    last = (len(rings)-1)*n
    faces = [tuple(reversed(range(n))), tuple(range(last, last+n))]
    for start in range(0, last, n):
        for i in range(n):
            a, b = start+i, start+(i+1)%n
            faces.append((a,b,b+n,a+n))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([v for ring in rings for v in ring], [], faces)
    mesh.update()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.parent, obj.location = parent, at
    for p in mesh.polygons:
        p.use_smooth = True
    if mirror:
        mod = obj.modifiers.new("Symmetry", 'MIRROR')
        mod.mirror_object = parent
        mod.use_axis = tuple(i in mirror for i in range(3))
        mod.use_mirror_merge = False
    edge = obj.modifiers.new("Soft edges", 'BEVEL')
    edge.width = bevel
    edge.segments = 2 if name == "Desk_Top" else 1
    edge.limit_method = 'ANGLE'
    edge.angle_limit = .56
    edge.harden_normals = True
    obj.modifiers.new("Panel normals", 'WEIGHTED_NORMAL').keep_sharp = True
    return obj


def build_desk(group, palette):
    base = pivot(group, 'Desk')
    base['surface_z'] = HEIGHT
    part(group, base, 'Desk_Top', (0, 0, HEIGHT-TOP/2),
         [rectangle(WIDTH, DEPTH, z, radius=.016) for z in (-TOP/2, TOP/2)],
         palette['ivory'], .0035)
    # A single front-left leg, mirrored around the desk centre in both axes.
    part(group, base, 'Desk_Legs', (-LEG_X, -LEG_Y, JOINT),
         [rectangle(FOOT, FOOT, -JOINT, -SPLAY_X, -SPLAY_Y),
          rectangle(SHOULDER, SHOULDER, 0)], palette['leg'], .003, (0, 1))

    # Rails meet the inner planes of the splayed legs all the way down.
    def span(centre, splay, drop):
        return 2*centre-SHOULDER + (2*splay+SHOULDER-FOOT)*drop/JOINT
    ends = (APRON, 0.)
    part(group, base, 'Desk_Apron', (0, -LEG_Y, JOINT-APRON/2),
         [rectangle(span(LEG_X, SPLAY_X, t), .031, APRON/2-t) for t in ends],
         palette['walnut'], .0018, (1,))
    part(group, base, 'Desk_SideRails', (-LEG_X, 0, JOINT-APRON/2),
         [rectangle(.031, span(LEG_Y, SPLAY_Y, t), APRON/2-t) for t in ends],
         palette['side'], .0018, (0,))
    return base


def build_riser(group, base, palette):
    root = pivot(group, 'Riser', (0, SHELF_Y, HEIGHT), base)
    root['surface_z'] = SHELF_HEIGHT
    root['clearance'] = CLEARANCE
    h = SHELF_THICKNESS/2
    # A slim undercut catches the lower edge of the walnut shelf.
    part(group, root, 'Riser_Shelf', (0, 0, CLEARANCE+h),
         [rectangle(SHELF_WIDTH-2*k, SHELF_DEPTH-2*k, z, radius=.011-k)
          for k,z in ((.005,-h), (0.,-h+.005), (0.,h))],
         palette['walnut'], .0016)
    part(group, root, 'Riser_Supports', (-SHELF_WIDTH/2+.082, 0, CLEARANCE/2),
         [rectangle(.026, SHELF_DEPTH-.036, z) for z in (-CLEARANCE/2,CLEARANCE/2)],
         palette['ink'], .002, (0,))
    return root
