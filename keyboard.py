"""Compact 15 by 5 unit keyboard. Metres, front edge along -Y, origin at the desk."""

import bpy


PITCH = 0.01905
WIDTH = 15 * PITCH + 0.012
DEPTH = 5 * PITCH + 0.012
RISE = 0.009

# Widths in switch spacings. The stepped Return occupies the missing
# 1.5 and 1.25 units at the right ends of rows two and three.
ROWS = (
    (1,) * 13 + (2,),
    (1.5,) + (1,) * 12,
    (1.75,) + (1,) * 12,
    (1.25,) + (1,) * 11 + (2.75,),
    (1.25,) * 3 + (6.25,) + (1.25,) * 4,
)
ACCENTS = ({0, 13}, set(), {0}, {0, 12}, {0, 1, 2, 4, 5, 6, 7})


def deck(y):
    return 0.009 + RISE * (y / DEPTH + 0.5)


class Geometry:
    """Collect disconnected keycaps in one mesh per viewport colour."""

    def __init__(self):
        self.vertices = []
        self.faces = []

    def ring(self, xy, height):
        start = len(self.vertices)
        self.vertices.extend((x, y, height(y)) for x, y in xy)
        return tuple(range(start, len(self.vertices)))

    def join(self, lower, upper):
        for i in range(len(lower)):
            self.faces.append((lower[i-1], lower[i], upper[i], upper[i-1]))

    def finish(self, group, parent, name, color):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        group.objects.link(obj)
        obj.parent = parent
        obj.color = (*color, 1)
        return obj


def tray():
    geo = Geometry()
    # Each corner is clipped once. The frame slopes upward toward the monitor.
    def outline(inset, corner):
        x, y = WIDTH/2 - inset, DEPTH/2 - inset
        return [(x-corner, -y), (x, -y+corner), (x, y-corner), (x-corner, y),
                (-x+corner, y), (-x, y-corner), (-x, -y+corner), (-x+corner, -y)]

    ring = geo.ring(outline(0.0015, 0.0018), lambda y: 0)
    geo.faces.append(ring[::-1])
    for inset, corner, height in ((0, 0.0025, lambda y: 0.0015),
                                  (0, 0.0025, lambda y: deck(y) + 0.003),
                                  (0.001, 0.002, lambda y: deck(y) + 0.004)):
        following = geo.ring(outline(inset, corner), height)
        geo.join(ring, following)
        ring = following
    # Transition from the eight outer vertices to a rectangular recessed bed.
    x, y = WIDTH/2 - 0.004, DEPTH/2 - 0.004
    opening = [(x, -y), (x, y), (-x, y), (-x, -y)]
    lip = geo.ring(opening, lambda y: deck(y) + 0.004)
    for i in range(4):
        geo.faces.append((ring[2*i], ring[2*i+1], lip[i]))
        geo.faces.append((ring[2*i+1], ring[(2*i+2) % 8], lip[(i+1) % 4], lip[i]))
    plate = geo.ring(opening, deck)
    geo.join(lip, plate)
    geo.faces.append(plate)
    return geo


def keycap(geo, column, row, units, stepped=False):
    x = (column - 7.5) * PITCH
    y = (2.5 - row) * PITCH

    def footprint(inset):
        left, right = x + inset, x + units*PITCH - inset
        top, low = y - inset, y - PITCH + inset
        if stepped:
            inner = left + 0.25*PITCH
            return [(inner, low-PITCH), (right, low-PITCH), (right, top),
                    (left, top), (left, low), (inner, low)]
        return [(left, low), (right, low), (right, top), (left, top)]

    base = geo.ring(footprint(0.00065), deck)
    shoulder = geo.ring(footprint(0.00215), lambda y: deck(y) + 0.0087)
    top = geo.ring(footprint(0.00295), lambda y: deck(y) + 0.0095)
    geo.faces.append(base[::-1])
    geo.join(base, shoulder)
    geo.join(shoulder, top)
    geo.faces.append(top)


def build_keyboard(group):
    root = bpy.data.objects.new("Keyboard", None)
    root.empty_display_size = 0.015
    group.objects.link(root)
    keys, accents = Geometry(), Geometry()
    for row, widths in enumerate(ROWS):
        column = 0
        for index, width in enumerate(widths):
            keycap(accents if index in ACCENTS[row] else keys, column, row, width)
            column += width
    keycap(accents, 13.5, 1, 1.5, stepped=True)
    # Solid viewport colours only. No materials, light sources or legends.
    tray().finish(group, root, "Keyboard_Tray", (0.33, 0.34, 0.36))
    keys.finish(group, root, "Keyboard_Keys", (0.87, 0.87, 0.85))
    accents.finish(group, root, "Keyboard_Modifiers", (0.20, 0.20, 0.215))
    return root
