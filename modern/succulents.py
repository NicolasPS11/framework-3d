"""Eight desktop succulents. Run in Blender's Text Editor for a new collection.

build_succulent(group, style) returns the movable pot with soil and foliage
parented to it. All measurements below are in mm. Object colours are for the
Solid viewport only. No materials, image files, lighting or cameras are needed.
"""

from math import cos, sin, tau, radians, pi
from random import Random

import bpy
from mathutils import Vector, Euler


IVORY = (.90, .790, .665)
CLAY = (.79, .455, .245)
EARTH = (.115, .064, .043)
SOIL = 54
SIDES = 16
UP = Vector((0, 0, 1))
GOLDEN_ANGLE = pi * (3 - 5**.5)


def radial(angle):
    return Vector((cos(angle), sin(angle), 0))


class Shape:
    """Build rings from the bottom up, sharing vertices between bands."""

    def __init__(self):
        self.points, self.faces = [], []

    def vertex(self, p):
        self.points.append(tuple(v * .001 for v in p))
        return len(self.points)-1

    def ring(self, points, previous=None):
        ring = tuple(self.vertex(p) for p in points)
        if previous is not None:
            for i in range(len(ring)):
                self.faces.append((previous[i-1], previous[i], ring[i], ring[i-1]))
        return ring

    def fan(self, ring, point, bottom=False):
        apex = self.vertex(point)
        for i in range(len(ring)):
            face = (ring[i-1], ring[i], apex)
            self.faces.append(face[::-1] if bottom else face)

    def mesh(self, name, smooth=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        if smooth:
            for face in mesh.polygons:
                face.use_smooth = True
        return mesh


def place(group, name, mesh, colour, parent=None):
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.parent = parent
    obj.color = (*colour, 1)
    return obj


def planter():
    # Two shallow grooves below a rolled rim. Stop the inside wall at the soil.
    profile = [(23, 0), (28, 1.6), (37, 11), (43, 23), (45, 34),
               (44, 42), (42.8, 43), (43.6, 44), (42.2, 48),
               (41, 48.8), (41.7, 49.7), (38, 56.8), (36, 58.3),
               (33.4, 58.3), (32.4, 56.8), (32.9, SOIL)]
    pot, soil = Shape(), Shape()
    ring = None
    for r, z in profile:
        outline = [radial(tau*i/SIDES)*r + UP*z for i in range(SIDES)]
        ring = pot.ring(outline, ring)
        if z == 0:
            pot.faces.append(ring[::-1])
    soil.fan(soil.ring(outline), (0, 0, SOIL+1.2))
    mesh = pot.mesh("Planter | rounded ceramic")
    mesh.polygons[0].use_smooth = False
    return mesh, soil.mesh("Soil | surface")


def leaf(geo, base, angle, tilt, length, width, kind):
    # Local axes follow the leaf, with the upper surface facing the centre.
    axis = radial(angle)*cos(tilt) + UP*sin(tilt)
    side = radial(angle + pi/2)
    normal = axis.cross(side)
    if kind == "plump":
        profile = [(.32, .79, 0), (.7, 1, 0), (.93, .63, .04)]
        section = [(cos(tau*i/6), .79*sin(tau*i/6)) for i in range(6)]
        tip = .06
    elif kind == "spear":
        profile = [(.31, .92, .1), (.72, 1, -.22), (.94, .56, -.38)]
        section = [(1, .36), (0, .03), (-1, .36), (-.6, -.11), (0, -.33), (.6, -.11)]
        tip = -.49
    else:
        profile = [(.42, .85, .02), (.77, 1, .015)]
        section = [(1, .18), (0, .11), (-1, .18), (-.58, -.22), (0, -.36), (.58, -.22)]
        tip = .28
    ring = None
    for t, size, rise in profile:
        centre = base + axis*(length*t) + normal*(width*rise)
        first = ring is None
        ring = geo.ring((centre + (side*x + normal*z)*(width*size)
                         for x, z in section), ring)
        if first:
            geo.fan(ring, base, bottom=True)
    geo.fan(ring, base + axis*length + normal*(tip*width))


def rosette(kind, rng):
    # Spiral from the wide skirt of the plant to the tightly furled centre.
    tiers = {
        "blue": [(11, 3, 41, 13.8, 16, 1), (9, 2, 37, 12, 32, 5),
                 (6, 1, 29, 10, 51, 9), (4, .5, 21, 7, 73, 13)],
        "plump": [(7, 4, 29, 10.6, 28, 0), (6, 3, 36, 11, 53, 1),
                  (4, 1, 40, 10, 76, 2)],
        "spear": [(6, 1, 39, 9.3, 36, 0), (5, .8, 50, 8.5, 62, 0),
                  (3, .4, 57, 7, 80, 0)],
    }
    geo = Shape()
    for level, (count, radius, length, width, pitch, lift) in enumerate(tiers[kind]):
        for i in range(count):
            a = tau*i/count + level*GOLDEN_ANGLE + rng.uniform(-.09, .09)
            base = radial(a)*radius + UP*(SOIL+lift)
            leaf(geo, base, a, radians(pitch+rng.uniform(-5, 5)),
                 length*rng.uniform(.92, 1.08), width*rng.uniform(.93, 1.06), kind)
    return geo


def jade(rng):
    # One tapered stack per stem, alternating the orientation of each tier.
    geo = Shape()
    for i, levels in enumerate((8, 6, 5, 7, 4, 6, 5)):
        angle = i*tau/6 + .2
        base = radial(angle)*(15 if i else 1) + UP*(SOIL-1.5)
        lean = rng.uniform(.16, .33) if i else .12
        axis = UP + radial(angle)*lean
        ring = None
        for j in range(levels):
            radius = 9.3*(1-.26*j/levels)
            for t, scale in ((0, .67), (.71, 1)):
                centre = base + axis*((j+t)*7.3)
                ring = geo.ring((centre+radial(k*tau/5+angle+j*.50)*radius*scale
                                 for k in range(5)), ring)
        geo.fan(ring, base + axis*(levels*7.3+.9))
    return geo


def sedum(rng):
    geo = Shape()
    # Small clusters of fleshy diamond-shaped leaves.
    for i in range(19):
        a, r = GOLDEN_ANGLE*i, 26*(i/18)**.5
        base = radial(a)*r + UP*(SOIL-.8)
        height = 27 - r*.44 + rng.uniform(-3, 3)
        for j in range(5):
            b = a+j*GOLDEN_ANGLE
            reach = radial(a)*r*.33 + radial(b)*(8 if j else 1)
            tip = base + reach + UP*(height+(6 if not j else rng.uniform(-3, 2)))
            centre = base.lerp(tip, .81)
            ring = geo.ring(centre+radial(b+k*pi/2)*6.0 for k in range(4))
            geo.fan(ring, base+radial(b)*1.4, bottom=True)
            geo.fan(ring, tip)
    return geo


def cactus(style, rng):
    geo, buds = Shape(), Shape()
    # Distance from centre, direction, radius, height, ribs and outward lean.
    if style == "barrel":
        stems = [(0, 0, 25, 38, 12, 0)]
        stems += [(23, i*tau/7, 8.7, rng.uniform(11, 19), 4, 3) for i in range(7)]
    elif style == "column":
        stems = [(4, 1.6, 16, 50, 9, 4), (16, -1.7, 12, 27, 6, 2),
                 (17, .15, 10, 20, 5, 3), (18, 3.4, 8, 15, 4, 3)]
    else:
        stems = [(1, 1, 13, 41, 7, 4)]
        stems += [(18, i*tau/6, rng.uniform(9, 12), h, 5, 5)
                  for i, h in enumerate((26, 33, 22, 28, 16, 19))]
    for index, (radius, a, size, height, ribs, drift) in enumerate(stems):
        origin = radial(a)*radius + UP*(SOIL-1)
        axis = radial(a)*drift + UP*height
        ring = None
        profile = [(0, .75), (.42, 1), (.8, .85), (.95, .51)]
        if style == "barrel" and index == 0:
            profile = [(0, .78), (.37, 1), (.68, .94), (.88, .71), (.97, .38)]
        for t, width in profile:
            centre = origin + axis*t
            groove = .76 if ribs >= 7 else .89
            ring = geo.ring((centre + radial(k*pi/ribs+a)*size*width*(groove if k%2 else 1)
                             for k in range(2*ribs)), ring)
            # Keep the bases open where they disappear into the soil.
            if t == 0 or (index and style != "column") or (style == "column" and index > 1):
                continue
            # A few tiny raised areoles on the ribs, without individual spines.
            for k in range(ribs):
                direction = radial(a + k*tau/ribs)
                tangent = UP.cross(direction)
                p = centre + direction*(size*width-.6)
                normal = (direction + UP*(1.1 if t > .7 else .12)).normalized()
                across = normal.cross(tangent)
                loop = buds.ring(p+v for v in (tangent, across, -tangent, -across))
                buds.fan(loop, p+normal*1.55)
        geo.fan(ring, origin+axis)
    return geo, buds


# Display order follows the photograph from the nearest row to the back.
STYLES = {
    "Moonstones": ("plump", IVORY, (.39, .54, .65), (-75, -120)),
    "Spear": ("spear", CLAY, (.32, .45, .30), (75, -120)),
    "Sedum": ("sedum", CLAY, (.36, .55, .105), (-160, 0)),
    "Stacked jade": ("jade", IVORY, (.16, .34, .115), (-20, 0)),
    "Blue rosette": ("blue", CLAY, (.27, .50, .56), (120, 0)),
    "Barrel cactus": ("barrel", IVORY, (.125, .34, .085), (-99, 115)),
    "Column cactus": ("column", CLAY, (.16, .245, .069), (38, 115)),
    "Cluster cactus": ("cluster", IVORY, (.32, .40, .11), (175, 115)),
}


def build_succulent(group, style, shared=None):
    kind, clay, green, _ = STYLES[style]
    rng = Random(kind)
    pot, soil = shared if shared else planter()
    root = place(group, style+" | Pot", pot, clay)
    place(group, style+" | Soil", soil, EARTH, root)
    if kind in ("blue", "plump", "spear"):
        plant = rosette(kind, rng)
    elif kind == "jade":
        plant = jade(rng)
    elif kind == "sedum":
        plant = sedum(rng)
    else:
        plant, dots = cactus(kind, rng)
        place(group, style+" | Areoles", dots.mesh(style+" spots", False),
              (.73, .54, .24), root)
    mesh = plant.mesh(style)
    if kind in ("barrel", "column", "cluster"):
        # Smooth each lobe but leave a crease between adjacent ribs.
        ribs = {"barrel": 12, "column": 9, "cluster": 7}[kind]
        end = ribs*2*(5 if kind == "barrel" else 4)
        for edge in mesh.edges:
            i, j = edge.vertices
            if max(i,j) < end and i % 2 and abs(i-j) == 2*ribs:
                edge.use_edge_sharp = True
    place(group, style+" | Plant", mesh, green, root)
    return root


def build_scene(only=None):
    context = bpy.context
    scene = context.scene
    if scene.objects or scene.collection.children or bpy.data.filepath:
        scene = bpy.data.scenes.new("Succulents")
        context.window.scene = scene
    scene.name = only or "Succulents"
    scene.unit_settings.system = 'METRIC'
    shared = planter()
    for name in ([only] if only else STYLES):
        group = bpy.data.collections.new(name)
        scene.collection.children.link(group)
        root = build_succulent(group, name, shared)
        if not only:
            x, y = STYLES[name][-1]
            root.location = (x*.001, y*.001, 0)
    context.view_layer.update()
    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'SOLID'
            space.shading.color_type = 'OBJECT'
            space.shading.show_cavity = True
            space.overlay.show_floor = space.overlay.show_cursor = False
            space.overlay.show_axis_x = space.overlay.show_axis_y = False
            space.overlay.show_relationship_lines = False
            view = space.region_3d
            view.view_perspective = 'ORTHO'
            view.view_rotation = Euler((radians(60 if only else 51), 0, 0)).to_quaternion()
            view.view_location = (0, 0, .05)
            view.view_distance = .18 if only else .75
    return scene


if __name__ == "__main__":
    build_scene()
