"""Replace the small lamp in a copy of the daylight scene. Coordinates in mm."""
from math import cos, sin, radians, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Vector
from mathutils.geometry import convex_hull_2d


HERE = Path(__file__).resolve().parent
Part = runpy.run_path(str(HERE/'microphone.py'))['Part']
ZERO = Vector((0, 0, 0))
UP = Vector((0, 0, 1))
FRONT = Vector((0, -1, 0))
SHOULDER = Vector((0, 0, 64))
ELBOW = Vector((-145, -75, 355))
WRIST = Vector((76, -270, 538))
AXIS = Vector((.48, -.56, -.676)).normalized()
STUD = Vector((-AXIS.z, 0, AXIS.x)).normalized()
NECK = WRIST + 71*STUD


def finishes():
    rgb = runpy.run_path(str(HERE/'style.py'))['rgb']
    solid = runpy.run_path(str(HERE/'solid.py'))['make_solid']
    black = solid('Task lamp | Black enamel', rgb('26252A'))
    glow = solid('Task lamp | Warm opal', rgb('FFF2DC'))
    for material, rough in ((black, .34), (glow, .60)):
        bsdf = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Roughness'].default_value = material.roughness = rough
        if material == glow:
            bsdf.inputs['Emission Color'].default_value = rgb('FFD299')
            bsdf.inputs['Emission Strength'].default_value = 1.35
    return black, glow


def hinge(part, center, pins, black, steel):
    # Wrap each hinge plate around the bar ends and its pivot.
    points = [Vector((p.x+dx, p.z+dz)) for p in pins
              for dx,dz in ((-8,-6),(0,-10),(8,-6),(8,6),(0,10),(-8,6))]
    outline = [points[i] for i in convex_hull_2d(points)]
    if sum(a.cross(b) for a,b in zip(outline,outline[1:]+outline[:1])) < 0:
        outline.reverse()
    part.loft([[center+Vector((p.x,y,p.y)) for p in outline] for y in (10,-10)],black)
    for offset in pins:
        part.round(center+offset, FRONT, [(10,4.5),(12.4,3.6)],steel,6,'end')


def cable(part, path, black):
    rings = []
    for i, p in enumerate(path):
        tangent = (path[min(i+1,len(path)-1)] - path[max(i-1,0)]).normalized()
        u = tangent.cross(FRONT).normalized()
        v = tangent.cross(u)
        rings.append([p+2.4*(u*cos(tau*k/5)+v*sin(tau*k/5)) for k in range(5)])
    part.loft(rings, black, True, 'none')


def linkage(part, a, b, distance, black, graphite):
    # Thin paired links with a tension spring between them.
    side = (b-a).cross(FRONT).normalized()*distance
    for sign in (-1,1):
        part.bar(a+sign*side, b+sign*side, 11, 12, black, caps='none')
    p = a.lerp(b,.06)+side
    q = a.lerp(b,.46)-side
    axis = (q-p).normalized()
    length = (q-p).length
    part.round(p,axis,[(0,2),(length,2)],black,5,'none')
    part.round(p,axis,[(10,3.5),(14,6),(length-14,6),(length-10,3.5)],graphite,7,'none')
    return side


def build(scene):
    objs = scene.objects
    top = objs['Desk_Top']
    old = objs['Desk_Lamp']
    group = old.users_collection[0]
    beam = next(o for o in objs['Lamp_Shade'].children
                if o.type == 'LIGHT' and o.data.type == 'SPOT')
    side_x = old.matrix_world.translation.x
    # Only the two previous lamp meshes are replaced in this unsaved copy.
    beam.parent = None
    for obj in (objs['Lamp_Shade'], old):
        bpy.data.objects.remove(obj, do_unlink=True)
    black, glow = finishes()
    steel = bpy.data.materials['Mic | Nickel']
    graphite = objs['Riser_Supports'].active_material
    t = top.dimensions.z*1000
    base = Part(group, objs['Desk'], 'Desk_Lamp', ZERO, ZERO)
    base.obj.location = (side_x-.024, top.dimensions.y/2-.030, objs['Desk']['surface_z'])
    # C clamp on the back edge. Its lower screw presses against the desktop.
    bracket = [(-29,0),(30,0),(30,-t-30),(-12,-t-30),(-12,-t-39),
               (35,-t-39),(40,-t-34),(40,5),(36,9),(-29,9)]
    base.loft([[Vector((x,y,z)) for y,z in bracket] for x in (-20,20)],black)
    base.round(ZERO,UP,[(9,19),(15,19),(18,12),(62,12)],black,10,'none')
    base.round(ZERO,UP,[(-t-51,4),(-t-6,4)],steel,8,'none')
    base.round(ZERO,UP,[(-t-6,14),(-t,14)],graphite,8,'start')
    base.bar(Vector((-21,0,-t-54)), Vector((21,0,-t-54)), 15, 11, black, 2)
    base.finish()

    lower = Part(group,base.obj,'Lamp_LowerArm',SHOULDER,ZERO)
    p = linkage(lower,SHOULDER,ELBOW,16,black,graphite)
    hinge(lower,SHOULDER,[-p,p,-17*UP],black,steel)
    upper = Part(group,lower.obj,'Lamp_UpperArm',ELBOW,SHOULDER)
    q = linkage(upper,ELBOW,WRIST,21,black,graphite)
    hinge(lower,ELBOW,[-p,p,-q,q],black,steel)
    cable(lower,[ELBOW+Vector(v) for v in
          [(-6,4,-13),(-28,7,2),(-30,7,21),(-20,7,33),(-3,7,34),(14,3,23)]],black)
    lower.finish()
    hinge(upper,WRIST,[-q,q,23*STUD],black,steel)
    upper.round(WRIST,STUD,[(21,5.5),(43,5.5)],steel,8,'none')
    upper.finish()

    head = Part(group,upper.obj,'Lamp_Shade',WRIST,ELBOW)
    # Rounded socket housing flows into a wide bell and a rolled inner lip.
    sides = 18
    head.round(NECK,AXIS,[(-68,13),(-63,26),(-52,36),(-39,39),
               (7,39),(18,44),(35,65),(56,79),(78,86),(99,89),
               (102,88),(102,84),(97,83),(100,46)],black,sides)
    # The diffuser shares the inner rim vertices with the housing.
    head.mesh.materials.append(glow)
    first = len(head.faces) - sides - 2
    for i in range(first,first+sides):
        head.settings[i] = (1,True)
    head.settings[-1] = (1,False)
    cable(head,[WRIST+Vector(v) for v in
          [(-13,0,14),(-22,4,46),(-21,9,65),(-12,14,77),
           (3,19,79),(15,24,70),(23,27,61),(38,27,58)]],black)
    head.finish()

    # Keep one spot and the existing window source. The emitter sits just
    # outside the opal face, with a radius slightly smaller than the aperture.
    beam.parent = head.obj
    beam.matrix_parent_inverse.identity()
    beam.location = (NECK+AXIS*113-WRIST)*.001
    bpy.context.view_layer.update()
    target = objs['Mouse_Pad'].matrix_world @ Vector((-.095,.008,.007))
    aim = head.obj.matrix_world.inverted() @ target - beam.location
    beam.rotation_mode = 'QUATERNION'
    beam.rotation_quaternion = aim.to_track_quat('-Z','Y')
    light = beam.data
    light.use_temperature = True
    light.temperature = 3000
    light.shadow_soft_size = .072
    light.spot_size = radians(106)
    light.spot_blend = .84
    light.use_shadow = True
    bpy.context.view_layer.update()
    return base.obj


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved daylight scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Swing_Lamp.blend')
    if output.exists():
        raise FileExistsError(output)
    build(bpy.context.scene)
    bpy.context.scene.name = 'Framework Modern | Swing lamp'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the lamp scene')
