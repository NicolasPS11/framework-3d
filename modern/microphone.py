"""Add the broadcast microphone to the solid desk with clock.

Run on the saved desk in background Blender. Part coordinates are millimetres
relative to the clamp swivel, with the front of the desk at negative Y.
"""
from math import cos, sin, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

X, FRONT, UP = Vector((1,0,0)), Vector((0,-1,0)), Vector((0,0,1))


class Part:
    """Build a single editable mesh for components moving about one pivot."""
    def __init__(self, group, parent, name, origin, parent_origin):
        self.mesh = bpy.data.meshes.new(name)
        self.obj = bpy.data.objects.new(name, self.mesh)
        group.objects.link(self.obj)
        self.obj.parent = parent
        self.obj.location = (origin - parent_origin) * .001
        self.origin = origin
        self.points, self.faces, self.settings = [], [], []

    def loft(self, rings, mat, smooth=False, caps='both'):
        n = len(rings[0])
        first = len(self.points)
        self.points.extend((v-self.origin)*.001 for ring in rings for v in ring)
        last = len(self.points)-n
        if mat.name not in self.mesh.materials:
            self.mesh.materials.append(mat)
        index = self.mesh.materials.find(mat.name)
        for k in range(first,last,n):
            for i in range(n):
                a, b = k+i, k+(i+1)%n
                self.faces.append((a,b,b+n,a+n))
                self.settings.append((index,smooth))
        # Skip buried end faces at connections and hidden rear pivot faces.
        if caps in ('both','start'):
            self.faces.append(tuple(reversed(range(first,first+n))))
            self.settings.append((index,False))
        if caps in ('both','end'):
            self.faces.append(tuple(range(last,last+n)))
            self.settings.append((index,False))

    def round(self, origin, axis, profile, mat, steps=8, caps='both'):
        u = axis.cross(FRONT if abs(axis.y)<.95 else UP).normalized()
        v = axis.cross(u)
        circle = [u*cos(tau*i/steps)+v*sin(tau*i/steps) for i in range(steps)]
        self.loft([[origin+axis*d+p*r for p in circle] for d,r in profile],mat,True,caps)

    def bar(self, a, b, depth, width, mat, bevel=0, caps='both'):
        axis = (b-a).normalized()
        v = axis.cross(FRONT if abs(axis.y)<.95 else UP).normalized()
        u = v.cross(axis)
        x, y, k = depth/2, width/2, bevel
        profile = [(x,y),(-x,y),(-x,-y),(x,-y)]
        if k:
            profile = [(x,y-k),(x-k,y),(-x+k,y),(-x,y-k),
                       (-x,-y+k),(-x+k,-y),(x-k,-y),(x,-y+k)]
        self.loft([[p+i*u+j*v for i,j in profile] for p in (a,b)],mat,caps=caps)

    def finish(self):
        self.mesh.from_pydata(self.points, [], self.faces)
        for face,(index,smooth) in zip(self.mesh.polygons,self.settings):
            face.material_index = index
            face.use_smooth = smooth
        self.mesh.update()


def hinge(part, center, radius, angle, dark, trim):
    part.round(center, FRONT, [(-19,radius),(18,radius),(21,radius-3)],dark,10,'end')
    part.round(center, FRONT, [(21,9),(27,8)],trim,8,'end')
    handle = cos(angle)*X+sin(angle)*UP
    part.bar(center+26*FRONT-4*handle,center+26*FRONT+28*handle,7,8,trim)


def build_microphone(scene):
    if 'Microphone' in scene.objects:
        raise ValueError('The desk already has a microphone')
    top = scene.objects['Desk_Top']
    dark = scene.objects['Monitor_Bezel'].active_material
    trim = scene.objects['Riser_Supports'].active_material
    here = Path(__file__).resolve().parent
    rgb = runpy.run_path(str(here/'style.py'))['rgb']
    solid = runpy.run_path(str(here/'solid.py'))['make_solid']
    foam = solid('Mic | Foam',rgb('19181d'))
    steel = solid('Mic | Nickel',rgb('b3aea4'))
    for mat,roughness,metal in ((steel,.32,.65),(foam,.96,0)):
        shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Metallic'].default_value = metal

    group = bpy.data.collections.new('05 Microphone')
    scene.collection.children.link(group)
    root = bpy.data.objects.new('Microphone',None)
    group.objects.link(root)
    root.empty_display_size = .025
    root.parent = top
    root.location = (top.dimensions.x/2-.032,-.026,top.dimensions.z/2)
    zero = Vector((0,0,0))
    shoulder = Vector((0,0,111))
    elbow = Vector((98,46,508))
    wrist = Vector((-293,-90,585))
    swivel = wrist + Vector((37,0,-177))

    # C bracket, seat, lower screw and hand grip. The jaw follows the slab.
    base = Part(group,root,'Mic_Clamp',zero,zero)
    t = top.dimensions.z * 1000
    profile = [(-22,0),(32,0),(32,-t-25),(-12,-t-25),
               (-12,-t-33),(36,-t-33),(41,-t-28),(41,4),(36,9),(-22,9)]
    base.loft([[Vector((x,y,z)) for x,z in profile] for y in (16,-16)],dark)
    base.round(zero,UP,[(9,16),(104,16)],dark,10,'none')
    base.round(zero,UP,[(-t-6,14),(-t,14)],trim,8,'start')
    base.round(zero,UP,[(-t-46,3.7),(-t-6,3.7)],steel,6,'none')
    base.bar(Vector((-20,0,-t-47)),Vector((20,0,-t-47)),13,10,dark)
    base.finish()

    lower = Part(group,base.obj,'Mic_LowerArm',shoulder,zero)
    lower.bar(shoulder,elbow,24,27,dark,3,'none')
    hinge(lower,shoulder,24,-.45,dark,trim)
    lower.finish()
    upper = Part(group,lower.obj,'Mic_UpperArm',elbow,shoulder)
    upper.bar(elbow,wrist,28,32,dark,4,'none')
    hinge(upper,elbow,24,.17,dark,trim)
    upper.finish()

    mount = Part(group,upper.obj,'Mic_Yoke',wrist,elbow)
    hinge(mount,wrist,26,1.08,dark,trim)
    down = Vector((.14,0,-1)).normalized()
    mount.round(wrist,down,[(13,16),(50,16),(55,13)],dark,10,'end')
    mount.round(wrist,down,[(55,9),(68,9)],steel,8,'none')
    mount.round(wrist,down,[(68,12),(77,12),(79,8),(116,8)],dark,8,'start')
    fork = wrist+down*112
    mount.bar(fork-37*FRONT,fork+37*FRONT,13,17,dark)
    for side in (-1,1):
        shift = side*35*FRONT
        mount.bar(fork+shift,swivel+shift,8,19,trim,1.5,'start')
    mount.round(swivel,FRONT,[(-43,11),(41,11),(44,9)],dark,10,'end')
    mount.finish()

    capsule = Part(group,mount.obj,'Mic_Capsule',swivel,wrist)
    axis = Vector((.56,0,.83)).normalized()
    capsule.round(swivel,axis,[(-119,23),(-116,29),(-111,31),(-21,31)],foam,12,'start')
    capsule.round(swivel,axis,[(-21,31),(-17,31),(-15,29)],trim,12,'none')
    capsule.round(swivel,axis,[(-15,29),(72,29),(88,27),(91,25)],dark,12,'end')
    capsule.finish()

    # Short cable loop from the yoke socket to the rear of the capsule.
    socket = wrist+down*91-22*X
    lead = Part(group,mount.obj,'Mic_Lead',socket,wrist)
    lead.bar(socket,socket+22*X,10,10,dark,caps='none')
    lead.round(socket,down,[(-20,9),(22,9)],dark,8)
    path = [socket+down*12, socket+Vector((14,-6,19)),socket+Vector((36,-9,27)),
            socket+Vector((52,-10,26)),socket+Vector((66,-10,16)),
            swivel+axis*64+FRONT*14]
    rings = []
    for i,p in enumerate(path):
        tangent = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        normal = tangent.cross(FRONT).normalized()
        side = tangent.cross(normal)
        rings.append([p+2.1*(cos(j*tau/5)*normal+sin(j*tau/5)*side) for j in range(5)])
    lead.loft(rings,dark,True,'none')
    lead.finish()
    bpy.context.view_layer.update()
    return root


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Open the saved desk with clock in background Blender.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Microphone.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    build_microphone(scene)
    scene.name = 'Framework Modern | Microphone'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Failed to save the microphone scene')
