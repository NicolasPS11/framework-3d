"""Prepare a separate, static bake copy of Framework_Modern_Clean.blend."""
from collections import defaultdict, deque
from math import ceil, cos, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import box_fit_2d

SIZE = 2048
GAP = 12
LIGHTMAP = 'UVMap_Lightmap'


def realize(scene):
    """Freeze evaluated geometry only in this copy, retaining object hierarchy."""
    meshes = [o for o in scene.objects if o.type == 'MESH']
    graph = bpy.context.evaluated_depsgraph_get()
    frozen = {o: bpy.data.meshes.new_from_object(o.evaluated_get(graph),
              preserve_all_data_layers=True, depsgraph=graph)
              for o in meshes if o.modifiers or o.data.users > 1}
    for obj, mesh in frozen.items():
        obj.modifiers.clear()
        obj.data = mesh

    bpy.ops.object.select_all(action='DESELECT')
    curves = [o for o in scene.objects if o.type == 'CURVE']
    for obj in curves:
        obj.select_set(True)
    if curves:
        bpy.context.view_layer.objects.active = curves[0]
        bpy.ops.object.convert(target='MESH')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.update()
    objects = [o for o in scene.objects if o.type == 'MESH']
    # Include inherited scale. Restore parent transforms first, then compute
    # child locations against the new parent before baking scale into vertices.
    unit = Vector((1, 1, 1))
    saved = {o: o.matrix_world.copy() for o in objects
             if (o.matrix_world.to_scale()-unit).length > 1e-5}
    for obj in sorted(saved, key=lambda o: o.parent in saved):
        loc, rot, scale = saved[obj].decompose()
        obj.data.transform(Matrix.Diagonal((*scale, 1)))
        obj.matrix_world = Matrix.LocRotScale(loc, rot, unit)
        obj.scale = unit
        obj.data.update()
        bpy.context.view_layer.update()
    return objects


def density(obj, normal):
    # Reserve detail for the desk and small nearby objects. Reduce allocation
    # for large plain surfaces, undersides, and independently lit displays.
    name = obj.name
    if name.startswith('Wall_'):
        return .32
    if name in {'Window_Daylight', 'Monitor_Screen', 'Clock_Display'}:
        return .20
    if name.startswith(('Blind_', 'Window_')):
        return .48
    if name in {'Desk_Top', 'Riser_Shelf', 'Mouse_Pad'}:
        return .34 if normal.z < -.85 else 1.30
    if name.startswith('Desk_') or name == 'Riser_Supports':
        return .65
    if name.startswith(('Coaster', 'Framework_')):
        return 2.
    if name == 'Books':
        return .70
    if name in {'Gengar', 'Hollow_Knight', 'Mouse', 'Cup', 'Cup_Handle'}:
        return 1.55
    return 1.


def chart(obj, faces, normal):
    mesh = obj.data
    loops = [i for f in faces for i in mesh.polygons[f].loop_indices]
    u = normal.orthogonal().normalized()
    v = normal.cross(u)
    coords = [mesh.vertices[mesh.loops[i].vertex_index].co for i in loops]
    xy = np.array([(p.dot(u), p.dot(v)) for p in coords])
    angle = box_fit_2d(xy.tolist())
    c, s = cos(angle), sin(angle)
    rotated = xy @ np.array([[c, s], [-s, c]])
    if np.prod(np.ptp(rotated, axis=0)) < np.prod(np.ptp(xy, axis=0)):
        xy = rotated
    xy -= xy.min(axis=0)
    w, h = xy.max(axis=0)
    if min(w, h) < 1e-9:
        raise ValueError(f'Collapsed projection on {obj.name} {faces}')
    if h > w:
        xy = np.column_stack((xy[:, 1], w-xy[:, 0]))
        w, h = h, w
    return obj, loops, xy / (w, h), w, h, density(obj, normal)


def unwrap(obj):
    # Adjacent faces share one planar projection while the angle stays
    # within 57 degrees of the seed. Never project through a back face.
    mesh = obj.data
    normals = [p.normal.copy() for p in mesh.polygons]
    by_edge = defaultdict(list)
    for p in mesh.polygons:
        for edge in p.edge_keys:
            by_edge[edge].append(p.index)
    neighbors = defaultdict(list)
    for pair in by_edge.values():
        if len(pair) == 2:
            a, b = pair
            neighbors[a].append(b)
            neighbors[b].append(a)
    available = set(range(len(normals)))
    for seed in sorted(available, key=lambda f: -mesh.polygons[f].area):
        if seed not in available:
            continue
        axis = normals[seed]
        queue = deque([seed])
        available.remove(seed)
        faces = []
        while queue:
            f = queue.popleft()
            faces.append(f)
            for n in neighbors[f]:
                if n in available and axis.dot(normals[n]) > .55 and normals[n].dot(normals[f]) > .20:
                    available.remove(n)
                    queue.append(n)
        yield chart(obj, faces, axis)


def pack(charts, size, gap, factor, minimum):
    # A skyline in integer texels keeps even very thin parts off adjacent
    # islands. Boxes include half a gutter on every side.
    heights = np.zeros(size, dtype=np.int32)
    boxes = []
    for i, (_, _, _, w, h, weight) in enumerate(charts):
        scale = factor * weight
        width = max(minimum, ceil(w*scale))
        height = max(minimum, ceil(h*scale))
        boxes.append((width+gap, height+gap, i))
    layout = [None]*len(charts)
    for w, h, i in sorted(boxes, key=lambda b: (b[1], b[0]), reverse=True):
        if w > size:
            return None
        # Rolling maximum using block prefix/suffix maxima.
        columns = heights[:size//w*w].reshape((-1, w))
        end = len(columns)*w
        left = np.maximum.accumulate(columns, axis=1).ravel()
        right = np.maximum.accumulate(columns[:, ::-1], axis=1)[:, ::-1].ravel()
        if end < size:
            left = np.concatenate((left, np.maximum.accumulate(heights[end:])))
        count = size-w+1
        base = np.maximum(right[:count], left[w-1:])
        x = int(base.argmin())
        y = int(base[x])
        if y+h > size:
            return None
        heights[x:x+w] = y+h
        layout[i] = (x+gap//2, y+gap//2, w-gap, h-gap)
    return layout


def fit(charts, size=SIZE, gap=GAP, minimum=4):
    low, high = 0., size/max(c[3]*c[5] for c in charts)
    result = None
    for _ in range(11):
        factor = (low+high)*.5
        layout = pack(charts, size, gap, factor, minimum)
        if layout is None:
            high = factor
        else:
            result, low = layout, factor
    if not result:
        raise ValueError('Atlas too small')
    return result, low


def assign(charts, layout, size, layer):
    for (obj, indices, xy, _, _, _), (x, y, w, h) in zip(charts, layout):
        uv = obj.data.uv_layers[layer].data
        for i, coord in zip(indices, ((xy*(w,h)+(x,y))/size).tolist()):
            uv[i].uv = coord


def build(scene):
    objects = realize(scene)
    charts = []
    # The cup's image normally uses Blender's default render UV. Pin it to
    # the printed artwork before making the second set the bake default.
    tree = scene.objects['Cup'].active_material.node_tree
    image = next(n for n in tree.nodes if n.type == 'TEX_IMAGE')
    if not image.inputs['Vector'].is_linked:
        source = tree.nodes.new('ShaderNodeUVMap')
        source.uv_map = 'Cup_Print'
        source.location = image.location.x - 250, image.location.y
        tree.links.new(source.outputs['UV'], image.inputs['Vector'])
    for obj in objects:
        mesh = obj.data
        parts = list(unwrap(obj))
        charts.extend(parts)
        if obj.name not in {'Cup', 'Clock_Display', 'Monitor_Screen'}:
            # Generated curve UVs collapse to a line. Make TEXCOORD_0 usable
            # on all previously untextured meshes and retain authored maps.
            if mesh.uv_layers:
                mesh.uv_layers.remove(mesh.uv_layers[0])
            mesh.uv_layers.new(name='UVMap', do_init=False)
            local, _ = fit(parts, 512, 4, 2)
            assign(parts, local, 512, 0)
        layer = mesh.uv_layers.new(name=LIGHTMAP, do_init=False)
        mesh.uv_layers.active = layer
        layer.active_render = True
    layout, scale = fit(charts)
    # Padding includes six pixels around the outer edge and twelve between
    # adjacent boxes. Confirm it before saving.
    occupied = np.zeros((SIZE, SIZE), dtype=bool)
    for x, y, w, h in layout:
        box = occupied[y-GAP//2:y+h+GAP//2, x-GAP//2:x+w+GAP//2]
        if box.shape != (h+GAP, w+GAP) or box.any():
            raise ValueError('Invalid lightmap padding')
        box[:] = True
    assign(charts, layout, SIZE, 1)
    for obj in objects:
        obj.data.update()
    scene.render.bake.margin = 4
    scene['lightmap_size'] = SIZE
    scene['lightmap_gap_px'] = GAP
    bpy.context.view_layer.update()
    print('Lightmap', len(charts), 'islands', round(scale), 'base pixels/m')
    return charts, layout


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run on Framework_Modern_Clean.blend in background Blender.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_UV.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save UV scene.')
