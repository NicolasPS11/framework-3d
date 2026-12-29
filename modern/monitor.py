"""Front-facing display and articulated desktop clamp, in metres.

Run with Blender in background on Framework_Modern_Solid.blend.
"""
from math import cos, sin, pi, hypot, radians
from pathlib import Path
import runpy

import bpy
from mathutils import Vector, Euler


DIAGONAL = 32 * .0254
WIDTH = DIAGONAL * 16 / hypot(16, 9)
HEIGHT = WIDTH * 9 / 16
BEZEL, CHIN = .006, .016
GAP = .075
SCREEN_Y = .145


def shell(group, root, name, origin, sections, material, caps=True):
    """Join matched profile loops. The first section points toward the last."""
    points = [Vector(v) - origin for section in sections for v in section]
    n = len(sections[0])
    faces = []
    for start in range(0, len(points)-n, n):
        for i in range(n):
            a, b = start+i, start+(i+1)%n
            faces.append((a,b,b+n,a+n))
    if caps:
        faces.extend((tuple(reversed(range(n))), tuple(range(len(points)-n, len(points)))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    obj.parent = root
    obj.location = origin - root.location
    return obj


def panel(group, root, center, edge, glass):
    x, z = WIDTH/2, HEIGHT/2
    def corners(y, inset):
        r = .005-inset
        return [center+Vector((sx*(x+BEZEL-.005)+r*cos(t), y,
                               sz*(z+(BEZEL if sz>0 else CHIN)-.005)+r*sin(t)))
                for i,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
                for t in (i*pi/2, i*pi/2+pi/4, (i+1)*pi/2)]

    def aperture(y):
        # Three points per corner correspond to the rounded outer profile.
        return [center+Vector((a,y,b)) for a,b in
                ((x,z-.005),(x,z),(x-.005,z),(-x+.005,z),(-x,z),(-x,z-.005),
                 (-x,-z+.005),(-x,-z),(-x+.005,-z),(x-.005,-z),(x,-z),(x,-z+.005))]

    # Open back and an actual cutout for the display, with a shallow reveal.
    shell(group, root, 'Monitor_Bezel', center,
          [corners(.023,.002), corners(0.,0.), corners(-.0015,.0015),
           aperture(-.0015), aperture(0.)], edge, caps=False)
    mesh = bpy.data.meshes.new('Monitor_Screen')
    mesh.from_pydata([(-x,0,-z),(x,0,-z),(x,0,z),(-x,0,z)], [], [(0,1,2,3)])
    mesh.update()
    uv = mesh.uv_layers.new(name='UVMap')
    for loop, xy in zip(uv.data, ((0,0),(1,0),(1,1),(0,1))):
        loop.uv = xy
    mesh.materials.append(glass)
    screen = bpy.data.objects.new('Monitor_Screen', mesh)
    group.objects.link(screen)
    screen.parent = root
    screen.location = center - root.location


def arm(group, root, thickness, center, black, trim):
    base = root.location.copy()
    # The upper plate slips under the shelf. Only the narrow post passes
    # through the 45 mm gap between the shelf and the desk's rear edge.
    profile = [(-.052,0),(.021,0),(.021,-thickness),(-.032,-thickness),
               (-.032,-thickness-.009),(.030,-thickness-.009),(.030,.008),
               (.023,.013),(-.046,.013),(-.052,.009)]
    shell(group, root, 'Monitor_Clamp', base,
          [[base+Vector((x,y,z)) for y,z in profile] for x in (-.037,.037)], black)

    def circle(r):
        return [(r*cos(i*pi/6),r*sin(i*pi/6)) for i in range(12)]

    shoulder = base + Vector((0,0,.155))
    elbow = Vector((-.494,base.y,base.z+.277))
    shell(group, root, 'Monitor_Post', base,
          [[base+Vector((x,y,z)) for x,y in circle(r)] for z,r in
           ((.013,.020),(.025,.020),(.028,.017),(.155,.017))], black)

    def link(name, p, q, height, depth):
        axis = (q-p).normalized()
        front = Vector((0,-1,0))
        up = axis.cross(front).normalized()
        across = up.cross(axis)
        def ring(origin, h, w):
            k = .004
            return [origin+across*a+up*b for a,b in
                    ((w,h-k),(w-k,h),(-w+k,h),(-w,h-k),(-w,-h+k),
                     (-w+k,-h),(w-k,-h),(w,-h+k))]
        shell(group, root, name, p, [ring(p,height/2,depth/2),
              ring(q,height*.41,depth*.47)], black)

    link('Monitor_LowerArm', shoulder, elbow, .037, .033)
    link('Monitor_UpperArm', elbow, center+Vector((-.055,.024,.068)), .052, .037)
    for label,p,r in (('Shoulder',shoulder,.021),('Elbow',elbow,.028)):
        shell(group, root, 'Monitor_'+label, p,
              [[p+Vector((x,y,z)) for x,z in circle(radius)]
               for y,radius in ((.022,r),(-.022,r),(-.025,r-.003))], trim)


def build_monitor(scene):
    if 'Monitor' in scene.objects:
        raise ValueError('The scene already has a monitor')
    desk = scene.objects['Desk']
    top = scene.objects['Desk_Top']
    desktop = desk['surface_z']
    shelf = scene.objects['Riser']['surface_z']
    tools = Path(__file__).resolve().parent
    solid = runpy.run_path(str(tools/'solid.py'))['make_solid']
    rgb = runpy.run_path(str(tools/'style.py'))['rgb']
    black = solid('Monitor | Carbon', rgb('232429'))
    trim = scene.objects['Riser_Supports'].active_material
    glass = solid('Monitor | Display', rgb('50545b'))
    group = bpy.data.collections.new('03 Monitor')
    scene.collection.children.link(group)
    root = bpy.data.objects.new('Monitor', None)
    group.objects.link(root)
    root.empty_display_size = .036
    root.parent = desk
    root.location = (-.301, top.dimensions.y/2-.021, desktop)
    center = Vector((0,SCREEN_Y,shelf+GAP+CHIN+HEIGHT/2))
    panel(group, root, center, black, glass)
    arm(group, root, top.dimensions.z, center, black, trim)
    bpy.context.view_layer.update()
    return root


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the solid desk file')
    src = Path(bpy.data.filepath)
    output = src.with_name(src.stem+'_Monitor.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    build_monitor(scene)
    scene.name = 'Framework Modern | Desk and monitor'
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active.region_3d
            view.view_perspective = 'PERSP'
            view.view_rotation = Euler((radians(81),0,0)).to_quaternion()
            view.view_location = (0,0,.77)
            view.view_distance = 2.36
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Failed to save the monitor scene')


if __name__ == '__main__':
    main()
