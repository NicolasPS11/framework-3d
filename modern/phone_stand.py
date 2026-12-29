"""Folded phone cradle on the solid desk. Run on the saved speaker scene."""
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector


# Cross section in millimetres. Positive Y goes toward the monitor.
HALF_WIDTH = 39.
THICKNESS = 2.2
TILT = 65.
TURN = 26.


def direction(angle):
    return Vector((cos(radians(angle)), sin(radians(angle))))


def build_stand(scene):
    if 'Phone_Stand' in scene.objects:
        raise ValueError('A phone stand is already present')
    verts, faces, materials = [], [], []
    smooth = []
    half = THICKNESS / 2

    def strip(rows, offsets, material):
        # Four corners at each station describe one half of the folded strip.
        # Leave the symmetry plane open except along the charging cutout.
        first = len(verts)
        for p, angle, inner, outer in rows:
            normal = direction(angle+90)
            for x, offset in ((inner,offsets[0]),(inner,offsets[1]),
                              (outer,offsets[1]),(outer,offsets[0])):
                y,z = p+normal*offset
                verts.append((x*.001,y*.001,z*.001))

        def face(indices, curved=False):
            faces.append(indices)
            materials.append(material)
            smooth.append(curved)

        face(tuple(range(first+3,first-1,-1)))
        for k in range(len(rows)-1):
            start = first+4*k
            for i in range(4):
                if i == 0 and rows[k][2] == rows[k+1][2] == 0:
                    continue
                a, b = start+i, start+(i+1)%4
                face((a,b,b+4,a+4),i in (1,3))
        face(tuple(range(len(verts)-4,len(verts))))

    # Rounded leading corners and a rolled transition from foot to rear ramp.
    foot = [(Vector((y,half)),0,0,x) for y,x in
            ((-47,33),(-45.24,37.24),(-41,HALF_WIDTH),(35,HALF_WIDTH))]
    heel = Vector((35,half+8))
    for angle in (37,75,112):
        foot.append((heel-8*direction(angle+90),angle,0,HALF_WIDTH))
    ramp = foot[-1][0]
    for run, gap in ((28,0),(29.9,4.53),(34.4,6.4),(80,6.4)):
        foot.append((ramp+run*direction(112),112,gap,HALF_WIDTH))

    # Split backrest. The opening widens near the phone's charging port.
    crest = foot[-1][0]+9*direction(202)
    for angle in (139,165,192,218,180+TILT):
        foot.append((crest-9*direction(angle+90),angle,6.4,HALF_WIDTH))
    back = foot[-1][0]
    for run,gap in ((40,6.4),(42.8,7.6),(44,10.4),(44.3,14),
                    (45.2,16.8),(48,18),(60,18)):
        foot.append((back+run*direction(180+TILT),180+TILT,gap,HALF_WIDTH))

    # Reverse the bend to form the cushioned trough and continuous front lip.
    center = foot[-1][0]-10*direction(270+TILT)
    def bend(angle, inner=18, outer=HALF_WIDTH):
        return (center+10*direction(angle+90),angle,inner,outer)
    for angle in (215,185,155,125):
        foot.append(bend(angle))
    foot.extend([bend(113,17),bend(106,14),bend(105.5,0),bend(92,0)])
    tip = foot[-1][0]
    for run, edge in ((3,39),(5.83,37.83),(7,35)):
        foot.append((tip+run*direction(92),92,0,edge))
    strip(foot,(-half,half),0)

    pads = [(back+run*direction(180+TILT),180+TILT,inner,outer)
            for run,inner,outer in ((53,22,35),(55,20,37),(60,20,37))]
    pads.extend(bend(a,20,37) for a in (215,185,155))
    pads.append(bend(125,22,35))
    strip(pads,(-half-1.4,-half),1)

    mesh = bpy.data.meshes.new('Phone stand | Folded graphite')
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(scene.objects['Riser_Supports'].active_material)
    mesh.materials.append(scene.objects['Monitor_Screen'].active_material)
    for poly,index,shade in zip(mesh.polygons,materials,smooth):
        poly.material_index = index
        poly.use_smooth = shade
    mesh.update()
    group = bpy.data.collections.new('07 Phone stand')
    scene.collection.children.link(group)
    obj = bpy.data.objects.new('Phone_Stand',mesh)
    group.objects.link(obj)
    obj.parent = scene.objects['Desk']
    obj.location = (-.372,-.180,obj.parent['surface_z'])
    obj.rotation_euler.z = radians(TURN)
    symmetry = obj.modifiers.new('Matching cradle arms','MIRROR')
    symmetry.use_clip = True
    symmetry.merge_threshold = .00001
    bpy.context.view_layer.update()
    return obj


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved speaker scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Phone_Stand.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    build_stand(scene)
    scene.name = 'Framework Modern | Phone stand'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output),copy=True,compress=True):
        raise RuntimeError('Could not save phone stand scene')
