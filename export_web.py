"""Export the saved Framework scene in a disposable Blender process.

Open in Blender's Text Editor and press Alt+P with the full source scene open.
Or run: blender -b Framework_v02.blend --python-exit-code 1 -P export_web.py
Outputs go beside the source with a _web suffix. Bake on the full source first
when textures are ready, then rerun this export. Keep the parts assembled.
"""

from itertools import product
from math import cos, radians, tan
from pathlib import Path
import subprocess

import bpy
from mathutils import Vector


# Front-facing orbit. Blender Z is Three.js Y. The default target is 0.95 m
# above the desk's floor origin. Include extra margin for reframing the shot.
AZIMUTH = 30
ELEVATION = (-15, 25)
MIN_RADIUS = 1.4
TARGET_CORNERS = [Vector(p) for p in product((-.10, .10), (0, .15), (.65, 1.15))]
YAW = radians(AZIMUTH)
MIN_DEPTH = MIN_RADIUS * cos(YAW) * cos(radians(max(map(abs, ELEVATION))))
CONTACT_EPS = 0.000002


def always_facing_away(a, b, c):
    # For a point on this triangle, n dot (eye - point) must be positive
    # to see its front. Bound this over the entire orbit, including zoom.
    n = (b-a).cross(c-a).normalized()
    pitch = ELEVATION[1] if n.z >= 0 else ELEVATION[0]
    slope = abs(n.x)*tan(YAW) - n.y + n.z*tan(radians(pitch))/cos(YAW)
    if slope >= -1e-6:
        return False
    return max(n.dot(t-a) for t in TARGET_CORNERS) + MIN_DEPTH*slope < -1e-5


def contact_planes(parts):
    """Include rectangular support faces tilted with the keyboard tray."""
    planes = []
    for name, (mesh, points) in parts.items():
        for face in mesh.polygons:
            if len(face.vertices) != 4:
                continue
            a, b, c, d = (points[i] for i in face.vertices)
            u, v = b-a, d-a
            width, height = u.length, v.length
            if min(width, height) < CONTACT_EPS or (c-a-u-v).length > CONTACT_EPS:
                continue
            u.normalize()
            v.normalize()
            if abs(u.dot(v)) < 1e-6:
                planes.append((name, u.cross(v), a, u, v, width, height))
    return planes


def covered(name, points, planes):
    # Remove just the smaller member of an opposing, flush pair. A strict
    # inset leaves the supporting surface and all visible edge bevels intact.
    a, b, c = points
    n = (b-a).cross(c-a).normalized()
    e = CONTACT_EPS
    for owner, normal, anchor, u, v, width, height in planes:
        if name == owner or n.dot(normal) > -0.999999:
            continue
        if all(abs(normal.dot(p-anchor)) < e and e < (p-anchor).dot(u) < width-e
               and e < (p-anchor).dot(v) < height-e for p in points):
            return True
    return False


def trim(name, source, points, planes):
    keep = []
    for tri in source.loop_triangles:
        xyz = [points[i] for i in tri.vertices]
        if not (always_facing_away(*xyz) or covered(name, xyz, planes)):
            keep.append(tri)
    return subset(name, source, keep)


def subset(name, source, keep):
    if not keep:
        raise ValueError(f"Unexpected empty part: {name}")
    if len(keep) == len(source.loop_triangles):
        return source

    # Keep intact polygons. Only split a polygon if part of it was culled.
    # In that case use Blender's original diagonals and per-corner data.
    by_face = {}
    for tri in keep:
        by_face.setdefault(tri.polygon_index, []).append(tri)
    faces = []
    for idx, tris in by_face.items():
        poly = source.polygons[idx]
        if len(tris) == len(poly.vertices)-2:
            faces.append((poly, poly.loop_indices))
        else:
            faces.extend((poly, tri.loops[:]) for tri in tris)
    indices = sorted({i for tri in keep for i in tri.vertices})
    remap = {old: new for new, old in enumerate(indices)}
    corners = [i for _, loops in faces for i in loops]
    out = bpy.data.meshes.new(name + "_web")
    out.from_pydata([source.vertices[i].co[:] for i in indices], [],
                    [tuple(remap[source.loops[i].vertex_index] for i in loops)
                     for _, loops in faces])
    for material in source.materials:
        out.materials.append(material)
    for face, (original, _) in zip(out.polygons, faces):
        face.material_index = original.material_index
        face.use_smooth = original.use_smooth
    for layer in source.uv_layers:
        uv = out.uv_layers.new(name=layer.name, do_init=False)
        for dst, idx in zip(uv.data, corners):
            dst.uv = layer.data[idx].uv
        uv.active_render = layer.active_render
    out.update()
    if any(p.use_smooth for p in out.polygons):
        out.normals_split_custom_set([source.corner_normals[i].vector[:] for i in corners])
    return out


def trim_source(context, scene):
    graph = context.evaluated_depsgraph_get()
    parts = {}
    for obj in scene.objects:
        if obj.type == 'MESH':
            evaluated = obj.evaluated_get(graph)
            mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True,
                                                  depsgraph=graph)
            mesh.calc_loop_triangles()
            parts[obj.name] = mesh, [evaluated.matrix_world @ v.co for v in mesh.vertices]
    planes = contact_planes(parts)
    before = after = 0
    for name, (mesh, points) in parts.items():
        obj = scene.objects[name]
        trimmed = trim(name, mesh, points, planes)
        before += len(mesh.loop_triangles)
        after += len(trimmed.loop_triangles)
        print(f"{name}: {len(mesh.loop_triangles)} -> {len(trimmed.loop_triangles)}")
        obj.modifiers.clear()
        obj.data = trimmed
    context.view_layer.update()
    print(f"Framework: {before} -> {after} triangles ({1-after/before:.1%} removed)")


def export(source):
    context = bpy.context
    scene = context.scene
    if len(bpy.data.scenes) != 1 or not {'Desk_Top', 'Monitor_Screen', 'Wall'} <= set(scene.objects.keys()):
        raise ValueError("Use the complete single-scene Framework source file.")
    # The optimizer has already tested the shared meshes for all placements.
    # A second trim would create separate copies and discard that sharing.
    optimized = bool(scene.get("geometry_optimized"))
    if not optimized:
        trim_source(context, scene)
    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = True
            space.overlay.show_floor = False
            space.overlay.show_extras = False
            space.overlay.show_relationship_lines = False
            space.shading.show_backface_culling = True
    output = source.with_name(source.stem + "_web.blend")
    glb = output.with_suffix(".glb")
    result = bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB',
        export_animations=False, export_cameras=False, export_lights=False,
        export_texcoords=True, export_normals=True, export_yup=True,
        export_apply=optimized)
    if 'FINISHED' not in result:
        raise RuntimeError("GLB export failed")
    bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True)
    print(output, glb)


def main():
    source = Path(bpy.data.filepath)
    if source.suffix.lower() != ".blend" or source.stem.endswith("_web"):
        raise ValueError("Open the saved, untrimmed Framework scene first.")
    if bpy.app.background:
        export(source)
    else:
        # Never strip modifiers or faces in the artist's working session.
        text = getattr(bpy.context.space_data, "text", None)
        script = bpy.path.abspath(text.filepath) if text and text.filepath else __file__
        subprocess.run([bpy.app.binary_path, "--background", "--factory-startup",
                        str(source), "--python-exit-code", "1", "--python", script],
                       check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


if __name__ == "__main__":
    main()
