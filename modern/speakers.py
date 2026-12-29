"""Matched desktop speakers. Run in background Blender on the microphone scene."""
from math import cos, sin, tan, radians, tau
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


# Cabinet measurements in mm. The local origin is on the desktop.
WIDTH, HEIGHT, DEPTH = 114, 180, 144
TILT = radians(10)
TOE_IN = radians(6)
WHITE, BLACK, CONE, RUBBER = range(4)


def speaker_mesh(scene, woofer_steps=20, tweeter_steps=14):
    points, faces, shading = [], [], []

    def vertex(x, y, z):
        points.append((x*.001, y*.001, z*.001))
        return len(points)-1

    def cabinet_point(x, z, recess):
        # The bottom rear edge clears the desk by 8 mm.
        y = recess - DEPTH/2
        return vertex(x, y*cos(TILT)+z*sin(TILT),
                      8 + (DEPTH-recess)*sin(TILT)+z*cos(TILT))

    def face(indices, mat, smooth=False):
        faces.append(indices)
        shading.append((mat,smooth))

    def bridge(a, b, mat, smooth=False):
        for i in range(len(a)):
            j = (i+1) % len(a)
            face((a[i],a[j],b[j],b[i]),mat,smooth)

    def outline(inset, depth):
        corners = ((1,1),(-1,1),(-1,-1),(1,-1))
        return [cabinet_point(sx*(WIDTH/2-5)+(5-inset)*cos(t),
                              HEIGHT/2+sz*(HEIGHT/2-5)+(5-inset)*sin(t),depth)
                for k,(sx,sz) in enumerate(corners)
                for t in ((k+j/2)*tau/4 for j in range(3))]

    # Open rear, rounded vertical edges and a narrow bevel around the baffle.
    rear, rim, front = outline(0,DEPTH), outline(0,2), outline(2,0)
    bridge(rear,rim,WHITE)
    bridge(rim,front,WHITE)

    def driver(center, steps, profile):
        def ring(radius, depth):
            return [cabinet_point(radius*cos(i*tau/steps),
                                  center+radius*sin(i*tau/steps),depth)
                    for i in range(steps)]
        opening = last = ring(profile[0][0],0)
        for radius, depth, material in profile[1:]:
            loop = ring(radius,depth)
            bridge(last,loop,material,material!=WHITE)
            last = loop
        face(last,BLACK,True)
        return opening

    # Profiles go from the white recess across the suspension to the dust cap.
    woofer = driver(74,woofer_steps,[(47,0,WHITE),(43,4,WHITE),(40,4,BLACK),
                           (36,1,RUBBER),(32,5,RUBBER),(16,12,CONE),
                           (12,6,BLACK),(6,3,BLACK)])
    tweeter = driver(148,tweeter_steps,[(21,0,WHITE),(19,2,WHITE),(15,2,BLACK),
                             (12,5,CONE),(9,1,RUBBER),(5,0,BLACK)])
    def port(w, h, d):
        return [cabinet_point(x,12+z,d) for x,z in ((w,h),(-w,h),(-w,-h),(w,-h))]
    slot, inside = port(41,2.4,0), port(40,1.9,3)
    bridge(slot,inside,BLACK)
    face(inside,RUBBER)

    # Triangulate only the white area between the three actual openings.
    # Map the result back onto the same vertices as the recessed components.
    loops = [front,woofer,tweeter,slot]
    ids = [i for loop in loops for i in loop]
    xy = [Vector((points[i][0],points[i][2])) for i in ids]
    polygons, start = [], 0
    for loop in loops:
        polygons.append(list(range(start,start+len(loop))))
        start += len(loop)
    _,_,tris,source,_,owners = delaunay_2d_cdt(xy,[],polygons,1,1e-8)
    for tri,owners_here in zip(tris,owners):
        if owners_here == [0]:
            face(tuple(ids[source[i][0]] for i in tri),WHITE)

    # A bent black stand, open through the middle, with two front crossbars.
    def sole(y):
        return 8+DEPTH/2*sin(TILT)-y*tan(TILT)

    def rail(left,right,section):
        a,b = [[vertex(x,y,z) for y,z in section] for x in (left,right)]
        bridge(a,b,BLACK)
        face(tuple(reversed(a)),BLACK)
        face(b,BLACK)

    for x in (-49,42):
        rail(x,x+7,[(-64,0),(62,0),(66,4),(66,sole(66)),(-64,sole(-64)),
                    (-64,sole(-64)-4),(60,sole(60)-4),(60,4),(-64,4)])
    rail(-42,42,[(-64,0),(-57,0),(-57,4),(-64,4)])
    rail(-42,42,[(-64,sole(-64)-4),(-57,sole(-57)-4),(-57,sole(-57)),(-64,sole(-64))])

    data = bpy.data.meshes.new('Speaker | Shared cabinet and stand')
    data.from_pydata(points,[],faces)
    for name in ('Desk_Top','Monitor_Bezel','Riser_Supports','Mic_Capsule'):
        data.materials.append(scene.objects[name].active_material)
    for poly,(index,smooth) in zip(data.polygons,shading):
        poly.material_index = index
        poly.use_smooth = smooth
    data.update()
    return data


def build_speakers(scene):
    if 'Speaker_L' in scene.objects or 'Speaker_R' in scene.objects:
        raise ValueError('The speaker pair is already present')
    desk = scene.objects['Desk']
    shelf = scene.objects['Riser_Shelf']
    data = speaker_mesh(scene)
    group = bpy.data.collections.new('06 Speakers')
    scene.collection.children.link(group)
    for sign,side in ((-1,'L'),(1,'R')):
        speaker = bpy.data.objects.new('Speaker_'+side,data)
        group.objects.link(speaker)
        speaker.parent = desk
        speaker.location = (sign*(shelf.dimensions.x/2+.084),.084,desk['surface_z'])
        speaker.rotation_euler.z = -sign*TOE_IN
    bpy.context.view_layer.update()
    return group


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved microphone scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Speakers.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    build_speakers(scene)
    scene.name = 'Framework Modern | Speakers'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output),copy=True,compress=True):
        raise RuntimeError('Failed to save speaker scene')
