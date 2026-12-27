"""Projection charts and a deterministic, pixel-aligned UV1 atlas for Framework."""
from collections import defaultdict
from math import atan2, ceil, cos, pi, sin

import bpy
import numpy as np


SIZE = 1024
GUTTER = 8
LAYER = 'Lightmap'


def realize(scene):
    """Give array copies and linked objects their own lighting coordinates."""
    dg = bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        if obj.modifiers:
            if any(m.type != 'ARRAY' for m in obj.modifiers):
                raise ValueError('Use the optimized v13 source')
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(dg),
                preserve_all_data_layers=True, depsgraph=dg)
            obj.modifiers.clear()
            obj.data = mesh
        elif obj.data.users > 1:
            obj.data = obj.data.copy()
        for slot in obj.material_slots:
            if slot.link == 'OBJECT':
                mat = slot.material
                slot.link = 'DATA'
                slot.material = mat
        if obj.data.uv_layers.get(LAYER) or len(obj.data.uv_layers) > 1:
            raise ValueError('Lighting requires a free second UV channel')
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name='UVMap', do_init=False)
        obj.data.uv_layers.new(name=LAYER, do_init=False)
        obj.data.uv_layers.active_index = 0
        obj.data.uv_layers[0].active_render = True
    bpy.context.view_layer.update()


def charts(obj):
    """Keep connected faces together when they project in the same direction."""
    m = obj.data
    buckets = defaultdict(list)
    for p in m.polygons:
        axis = max(range(3), key=lambda i: abs(p.normal[i]))
        buckets[axis, p.normal[axis] > 0].append(p.index)
    for (axis, positive), faces in buckets.items():
        edges = defaultdict(list)
        for i in faces:
            for edge in m.polygons[i].edge_keys:
                edges[edge].append(i)
        left = set(faces)
        for seed in faces:
            if seed not in left:
                continue
            queue = [seed]
            left.remove(seed)
            for i in queue:
                for edge in m.polygons[i].edge_keys:
                    for j in edges[edge]:
                        if j in left:
                            queue.append(j)
                            left.remove(j)
            yield Chart(obj, queue, axis, positive)


class Chart:
    def __init__(self, obj, faces, axis, positive):
        self.obj = obj
        self.faces = faces
        self.axis = axis
        self.positive = positive
        m = obj.data
        self.loops = [i for f in faces for i in m.polygons[f].loop_indices]
        a, b = (axis+1) % 3, (axis+2) % 3
        if not positive:
            a, b = b, a
        co = [m.vertices[m.loops[i].vertex_index].co for i in self.loops]
        pts = np.array([(v[a]*obj.scale[a], v[b]*obj.scale[b]) for v in co])
        # Rotate slender, diagonal parts to avoid wasting most of their box.
        angles = {0.}
        for dx, dy in np.diff(pts, axis=0):
            angles.add(round(atan2(dy, dx) % (pi/2), 5))
        best = float('inf')
        for angle in sorted(angles):
            c, s = cos(angle), sin(angle)
            xy = pts @ [[c,-s],[s,c]]
            low = xy.min(axis=0)
            extent = xy.max(axis=0) - low
            area = extent[0]*extent[1]
            if area < best:
                best = area
                self.size = extent
                self.xy = (xy-low)/np.maximum(extent, 1e-12)
        if min(self.size) < 1e-9:
            raise ValueError(f'Collapsed projection on {obj.name}, face {faces[0]}')
        self.fixed = None
        name = obj.name
        if name == 'Wall':
            self.fixed = (532, 342)
        elif name == 'Desk_Top' and min(self.size) > .5:
            self.fixed = (764, 348) if positive else (184, 55)
        elif name == 'Monitor_Screen':
            self.fixed = (184, 102)

    def dimensions(self, scale):
        if self.fixed:
            return self.fixed
        n = self.obj.name
        density = 420
        if n == 'Desk_Top':
            density = 260
        elif n.startswith('Desk_'):
            density = 95
        elif n.startswith('Monitor_'):
            density = 125
        elif n.startswith('Keyboard_'):
            density = 315 if n != 'Keyboard_Tray' else 210
        elif n == 'Lamp':
            density = 110
        elif n.endswith(' | Areoles'):
            density = 150
        elif n.startswith(('Framework_', 'Coaster')):
            density = 330
        elif n == 'Cup' or n.endswith(' | Pot'):
            density = 520
        return tuple(max(3, ceil(length * scale * density)) for length in self.size)

    def commit(self):
        x, y, w, h, rotate = self.box
        xy = self.xy.copy()
        if rotate:
            xy = np.column_stack((1-xy[:,1], xy[:,0]))
        xy = (xy*(w-1,h-1) + (x+.5,y+.5))/SIZE
        m = self.obj.data
        for i, p in zip(self.loops, xy):
            m.uv_layers[1].data[i].uv = p
            if self.obj.name not in ('Cup', 'Monitor_Screen'):
                m.uv_layers[0].data[i].uv = p


def pack(atlas, scale):
    # Keep a half gutter around each rectangle. A skyline keeps the small
    # islands in the empty strips above or alongside the large receivers.
    heights = np.zeros(SIZE, dtype=np.int32)
    dims = {c: c.dimensions(scale) for c in atlas}
    for c in sorted(atlas, key=lambda c: (-min(dims[c]), -max(dims[c]))):
        a,b = dims[c]
        options = []
        for w,h,rot in [(a,b,False),(b,a,True)]:
            if rot and (w == h or c.fixed):
                continue
            stripe = np.lib.stride_tricks.sliding_window_view(heights,w+GUTTER).max(1)
            x = int(stripe.argmin())
            y = int(stripe[x])
            options.append((y+h+GUTTER, y, x, w, h, rot))
        top,y,x,w,h,rot = min(options)
        if top > SIZE:
            return False
        heights[x:x+w+GUTTER] = top
        c.box = (x+GUTTER//2, y+GUTTER//2, w, h, rot)
    return True


def build(scene):
    realize(scene)
    atlas = [c for o in scene.objects if o.type == 'MESH' for c in charts(o)]
    print('Charts', len(atlas), flush=True)
    for scale in (1.6, 1.4, 1.2, 1., .9, .8, .7, .6, .5, .4, .3, .2):
        if pack(atlas, scale):
            break
    else:
        raise RuntimeError('Atlas is full')
    occupied = np.zeros((SIZE,SIZE), bool)
    for c in atlas:
        c.commit()
        x,y,w,h,_ = c.box
        g = GUTTER//2
        part = occupied[y-g:y+h+g,x-g:x+w+g]
        assert part.shape == (h+GUTTER,w+GUTTER) and not part.any()
        part[:] = True
    print('Atlas scale', scale, 'packed boxes', occupied.mean(), flush=True)
    return atlas
