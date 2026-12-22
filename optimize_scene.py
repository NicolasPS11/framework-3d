"""Build a separate low-poly Blender scene from Framework_v09.blend.

Open the full source in Blender, then run this file in the Text Editor.
The background worker saves a new .blend only. Keep the original for edits
and lighting bakes. The reduced copy assumes the front orbit in export_web.py.
"""

from collections import defaultdict
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess

import bpy
from mathutils import Vector


def helper():
    spec = spec_from_file_location("visibility", Path(__file__).with_name("export_web.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rings(mesh, indices, count, name, smooth, cap=False):
    """Keep the selected cross sections of a regular loft."""
    verts = [mesh.vertices[index*count+i].co[:] for index in indices for i in range(count)]
    faces = []
    for p in range(0, len(verts)-count, count):
        for i in range(count):
            a, b = p+i, p+(i+1)%count
            faces.append((a, b, b+count, a+count))
    if cap:
        faces.append(tuple(range(len(verts)-count, len(verts))))
    out = bpy.data.meshes.new(name)
    out.from_pydata(verts, [], faces)
    out.update()
    for f in out.polygons:
        f.use_smooth = smooth
    return out


def simple_curves(obj):
    """Adapt the sample count to curvature, including the white negative space."""
    # Subdivide until both controls are within 0.045 mm of the chord.
    def flatten(a, b, c, d, points, depth=0):
        chord = d-a
        deviation = max((p-a).cross(chord).length for p in (b, c))
        if deviation <= .000045*chord.length or depth >= 12:
            points.append(a)
            return
        ab, bc, cd = (a+b)/2, (b+c)/2, (c+d)/2
        abc, bcd = (ab+bc)/2, (bc+cd)/2
        mid = (abc+bcd)/2
        flatten(a, ab, abc, mid, points, depth+1)
        flatten(mid, bcd, cd, d, points, depth+1)

    dest = bpy.data.curves.new(obj.name+"_adaptive", 'CURVE')
    dest.dimensions = '2D'
    dest.fill_mode = 'FRONT'
    for loop in obj.data.splines:
        pts = []
        if loop.type == 'BEZIER':
            bp = loop.bezier_points
            for i, p in enumerate(bp):
                nxt = bp[(i+1) % len(bp)]
                flatten(p.co, p.handle_right, nxt.handle_left, nxt.co, pts)
        else:
            pts = [p.co.to_3d() for p in loop.points]
        spline = dest.splines.new('POLY')
        spline.points.add(len(pts)-1)
        for p, v in zip(spline.points, pts):
            p.co = (*v, 1.0)
        spline.use_cyclic_u = True
    obj.data = dest


def simplify(scene):
    # Retain one small groove and the raised lip. The omitted bottom cap
    # touches the desktop. All eight pots use the same replacement mesh.
    pot = scene.objects["Moonstones | Pot"].data
    if len(pot.vertices) != 256:
        raise ValueError("Expected the 16-section Framework planter")
    reduced = rings(pot, (0, 2, 3, 4, 6, 7, 11, 13, 15), 16,
                    "Shared planter", True)
    # Meet the desktop at the extrapolated lower sidewall.
    for v in list(reduced.vertices)[:16]:
        v.co *= 26.0 / 23.0
    reduced.update()
    keys = {}
    for ob in scene.objects:
        if ob.type == 'CURVE':
            simple_curves(ob)
            continue
        if ob.type != 'MESH':
            continue
        if ob.data == pot:
            ob.data = reduced
        elif ob.name.startswith("Keyboard_Row_"):
            # Keep the original live Array modifiers, spacing and key heights.
            # Omit the hidden bottom and the sub-millimetre bevel band.
            if ob.data not in keys:
                keys[ob.data] = rings(ob.data, (0, 2), 4, ob.data.name+"_low", False, True)
            ob.data = keys[ob.data]
        elif ob.name.startswith(("Desk_Leg", "Desk_Beam")):
            for mod in ob.modifiers:
                if mod.type == 'BEVEL':
                    mod.segments = 1
        else:
            # Only simplify untextured parts.
            ratio = {
                "Moonstones | Plant": .70, "Spear | Plant": .70,
                "Stacked jade | Plant": .72, "Blue rosette | Plant": .68,
                "Barrel cactus | Plant": .76, "Column cactus | Plant": .76,
                "Cluster cactus | Plant": .76,
                "Mouse_Body": .66, "Mouse_Buttons": .74, "Mouse_Wheel": .75,
                "Cup_Handle": .75,
            }.get(ob.name)
            if ob.name.endswith(" | Areoles"):
                # Use a triangular base for each tiny raised tip.
                points, faces = [], []
                for i in range(0, len(ob.data.vertices), 5):
                    a, b, c, d, tip = [ob.data.vertices[i+j].co for j in range(5)]
                    k = len(points)
                    points.extend([a, b.lerp(c, .4), d.lerp(c, .4), tip])
                    faces.extend([(k+j, k+(j+1)%3, k+3) for j in range(3)])
                dots = bpy.data.meshes.new(ob.name+"_low")
                dots.from_pydata(points, [], faces)
                dots.update()
                ob.data = dots
            if ratio and not ob.data.uv_layers:
                mod = ob.modifiers.new("Reduce small details", 'DECIMATE')
                mod.ratio = ratio
    bpy.context.view_layer.update()
    # Convert only the simplified artwork, leaving the original Beziers
    # in the source. Drop zero-area triangles generated at winding changes.
    curves = [o for o in scene.objects if o.type == 'CURVE']
    if curves:
        layer = bpy.context.view_layer
        active = layer.objects.active.name if layer.objects.active else None
        selected = {o.name for o in bpy.context.selected_objects}
        names = {o.name for o in curves}
        for o in scene.objects:
            o.select_set(o.name in names)
        layer.objects.active = curves[0]
        if not bpy.ops.object.convert.poll() or 'FINISHED' not in bpy.ops.object.convert(target='MESH'):
            raise RuntimeError("Could not triangulate the coaster artwork")
        for o in scene.objects:
            if o.name in names:
                mesh = o.data
                verts = [v.co[:] for v in mesh.vertices]
                tris = [tuple(t.vertices) for t in mesh.loop_triangles if t.area > 1e-14]
                mesh.clear_geometry()
                mesh.from_pydata(verts, [], tris)
                mesh.update()
            o.select_set(o.name in selected)
        if active:
            layer.objects.active = scene.objects[active]
        layer.update()


def cull(scene, web):
    """Test the union of all placements before cutting a shared mesh."""
    graph = bpy.context.evaluated_depsgraph_get()
    copies, groups, parts = {}, defaultdict(list), {}
    for ob in scene.objects:
        if ob.type != 'MESH':
            continue
        array = next((m for m in ob.modifiers if m.type == 'ARRAY'), None)
        if array or not ob.modifiers:
            mesh = ob.data
        else:
            mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(graph),
                preserve_all_data_layers=True, depsgraph=graph)
        mesh.calc_loop_triangles()
        groups[mesh].append(ob)
        count = array.count if array else 1
        step = array.constant_offset_displace if array else Vector()
        copies[ob.name] = [[ob.matrix_world @ (v.co + step*i) for v in mesh.vertices]
                            for i in range(count)]
        if not array:
            parts[ob.name] = mesh, copies[ob.name][0]
    planes = web.contact_planes(parts)
    for mesh, objects in groups.items():
        name = objects[0].name
        keep = []
        for tri in mesh.loop_triangles:
            # The circular flat base of the cup rests on the logo surface.
            if name == 'Cup' and all(abs(mesh.vertices[i].co.z) < 1e-7 for i in tri.vertices):
                continue
            # Keep the complete wheel for scrolling.
            visible = name == 'Mouse_Wheel'
            for ob in objects:
                for points in copies[ob.name]:
                    xyz = [points[i] for i in tri.vertices]
                    if not web.always_facing_away(*xyz) and not web.covered(ob.name, xyz, planes):
                        visible = True
                        break
                if visible:
                    break
            if visible:
                keep.append(tri)
        if name == 'Coaster':
            # Each surviving bottom bevel needs its corresponding wall.
            # The base is built from two consecutive bands of equal length.
            count = len(mesh.vertices)//3
            faces = {tri.polygon_index for tri in keep}
            faces.update({i+count for i in faces if i < count})
            keep = [tri for tri in mesh.loop_triangles if tri.polygon_index in faces]
        dest = web.subset(name, mesh, keep)
        for ob in objects:
            if not ob.name.startswith("Keyboard_Row_"):
                ob.modifiers.clear()
            ob.data = dest
    bpy.context.view_layer.update()


def clean_defaults(scene):
    # Omit empty optional attributes and edit-mode selections from the copy.
    for mesh in {o.data for o in scene.objects if o.type == 'MESH'}:
        for key in ('.select_vert', '.select_edge', '.select_poly',
                    'material_index', 'sharp_edge', 'sharp_face'):
            attr = mesh.attributes.get(key)
            if attr is not None and (key.startswith('.select') or
                                     not any(d.value for d in attr.data)):
                mesh.attributes.remove(attr)


def stats(scene):
    totals = defaultdict(int)
    graph = bpy.context.evaluated_depsgraph_get()
    for ob in scene.objects:
        if ob.type in ('CURVE', 'MESH'):
            evaluated = ob.evaluated_get(graph)
            mesh = evaluated.to_mesh()
            totals[ob.users_collection[0].name] += len(mesh.loop_triangles)
            evaluated.to_mesh_clear()
    print(dict(totals), sum(totals.values()))
    return sum(totals.values())


def main():
    ctx = bpy.context
    source = Path(bpy.data.filepath)
    if source.suffix.lower() != '.blend' or ctx.scene.get('geometry_optimized'):
        raise ValueError("Open the complete saved source first")
    if not bpy.app.background:
        text = getattr(ctx.space_data, 'text', None)
        path = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
        subprocess.run([bpy.app.binary_path, '--background', '--factory-startup', str(source),
                        '--python-exit-code', '1', '--python', path], check=True,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return
    scene = ctx.scene
    if len(bpy.data.scenes) != 1 or 'Moonstones | Pot' not in scene.objects:
        raise ValueError("Expected the full Framework desk scene")
    web = helper()
    original = stats(scene)
    simplify(scene)
    simplified = stats(scene)
    cull(scene, web)
    clean_defaults(scene)
    final = stats(scene)
    print(f"{original} source, {original-simplified} simplified, "
          f"{simplified-final} culled, {final} final")
    for area in ctx.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.show_backface_culling = True
    scene["front_orbit"] = "Yaw +/-30 deg, elevation -15 to 25 deg, radius >=1.4 m"
    scene["geometry_optimized"] = True
    output = source.with_name(source.stem + '_optimized.blend')
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError("Could not save the optimized Blender file")


if __name__ == '__main__':
    main()
