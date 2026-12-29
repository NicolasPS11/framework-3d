"""Clean the saved Modern finishes scene without applying its modifiers."""
from pathlib import Path
from math import radians

import bpy
import bmesh
from mathutils import Matrix


EPS = 1e-7  # Only coincident vertices, in metres.


def weld(mesh, capsule=False):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=EPS)
    if capsule:
        # Keep the old split normals at both joins of the microphone collar.
        for edge in bm.edges:
            if len({f.material_index for f in edge.link_faces}) > 1:
                edge.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def join_stand(mesh):
    """Fit the stand crossbars into both rails, removing buried end caps."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    paint = bm.loops.layers.color['Color']
    for x in (-.042, .042):
        caps = [f for f in bm.faces if all(abs(v.co.x-x) < EPS and v.co.z < .033
                                           for v in f.verts)]
        if sorted(len(f.verts) for f in caps) != [4, 4, 9]:
            raise ValueError('Unexpected speaker rail profile')
        rail = max(caps, key=lambda face: len(face.verts))
        color = rail.loops[0][paint][:]
        slot = rail.material_index
        # Split where both crossbars end, 7 mm from the front edge.
        for edge in list(rail.edges):
            a, b = sorted(edge.verts, key=lambda v: v.co.y)
            if a.co.y < -.057 < b.co.y:
                fraction = (-.057-a.co.y)/(b.co.y-a.co.y)
                bmesh.utils.edge_split(edge, a, fraction)
        bmesh.ops.delete(bm, geom=caps, context='FACES')
        inner = [v for v in bm.verts if abs(v.co.x-x) < EPS and v.co.z < .033]
        bmesh.ops.remove_doubles(bm, verts=inner, dist=EPS)
        rim = [e for e in bm.edges if e.is_boundary and
               all(abs(v.co.x-x) < EPS and v.co.z < .033 for v in e.verts)]
        if len(rim) != 9:
            raise ValueError('Unexpected stand opening')
        wall = bmesh.ops.holes_fill(bm, edges=rim, sides=9)['faces'][0]
        wall.material_index = slot
        for loop in wall.loops:
            loop[paint] = color
    bm.normal_update()
    joints = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() < .001 and
              all(abs(abs(v.co.x)-.042) < EPS and v.co.y <= -.057+EPS
                  and v.co.z < .033 for v in e.verts)]
    if len(joints) != 12:
        raise ValueError('Unexpected speaker stand seams')
    bmesh.ops.dissolve_edges(bm, edges=joints, use_verts=True)
    if any(not e.is_manifold or not e.is_contiguous for e in bm.edges
           if all(v.co.z < .033 and abs(v.co.x) <= .049+EPS for v in e.verts)):
        raise ValueError('Open or inverted stand joint')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def clean_coaster(scene):
    # The white inlay and the five colored contours share straight SVG spans.
    # Vector handles avoid redundant samples along those lines.
    for name in ('Coaster_White', 'Framework_Navy', 'Framework_Red',
                 'Framework_Orange', 'Framework_Gold'):
        obj = scene.objects[name]
        for spline in obj.data.splines:
            points = spline.bezier_points
            for i, p in enumerate(points):
                q = points[(i+1) % len(points)]
                line = q.co-p.co
                if all(line.cross(h-p.co).length < 1e-12 for h in (p.handle_right, q.handle_left)):
                    p.handle_right_type = q.handle_left_type = 'VECTOR'
    # Blender fills 2D curves in local coordinates. Reorient the fill axis so
    # aligned holes no longer produce flat triangles, keeping world points fixed.
    white = scene.objects['Coaster_White']
    turn = Matrix.Rotation(radians(60), 4, 'Z')
    white.data.transform(turn)
    white.matrix_basis = white.matrix_basis @ turn.inverted()


def clean(scene):
    weld(scene.objects['Mic_Capsule'].data, capsule=True)
    weld(scene.objects['Sony_Camera'].data)
    pair = [scene.objects['Speaker_' + side] for side in 'LR']
    if pair[0].data != pair[1].data:
        raise ValueError('Expected linked speakers')
    join_stand(pair[0].data)
    # Compensate for the smaller stand so the driver cones keep their original
    # evaluated vertices under the shared decimation settings.
    for speaker in pair:
        speaker.modifiers['Simplify drivers'].ratio = .794
    clean_coaster(scene)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run on Framework_Modern_Finishes.blend in background Blender.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Clean.blend')
    if output.exists():
        raise FileExistsError(output)
    clean(bpy.context.scene)
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save cleaned scene')
