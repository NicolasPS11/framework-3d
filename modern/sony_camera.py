"""Place a compact mirrorless camera in the left bay under the riser."""
from math import cos, sin, radians, tau
from pathlib import Path
import runpy

import bpy


HERE = Path(__file__).resolve().parent
BODY, GRIP, PLATE = '242429', '19191D', '3E3E45'
RIM, METAL, BLACK = '303037', '686972', '101014'


def camera_mesh():
    # Millimetres. The lens faces -Y. Colors share one material across the prop.
    points, faces, paint = [], [], []

    def ring(coords):
        start = len(points)
        points.extend(tuple(x*.001 for x in p) for p in coords)
        return tuple(range(start, len(points)))

    def face(indices, color, smooth=False):
        faces.append(indices)
        paint.append((color, smooth))

    def band(a, b, color, smooth=False):
        for i in range(len(a)):
            face((a[i-1],a[i],b[i],b[i-1]), color, smooth)

    def housing(outline, levels):
        previous = None
        for z, color in levels:
            loop = ring((x,y,z) for x,y in outline)
            if previous:
                band(previous,loop,color)
            previous = loop
        face(loop, color)

    # Clipped body corners and a projecting right-hand grip on the viewer's left.
    housing([(-55,-16),(56,-16),(60,-12),(60,14),(57,17),(-57,17),
             (-60,14),(-60,-11)], [(0,BODY),(57,BODY),(65,PLATE)])
    housing([(-60,-12),(-60,-27),(-56,-34),(-49,-36),(-37,-36),
             (-32,-33),(-29,-16),(-29,-12)], [(0,GRIP),(54,GRIP),(58,RIM)])

    def dial(x,y,z,r,h,color):
        housing([(x+r*cos(t),y+r*sin(t)) for t in (i*tau/8 for i in range(8))],
                [(z,BLACK),(z+h,color)])

    dial(-47,5,65,8,2.5,BLACK)
    dial(-27,4,65,9,4,RIM)
    dial(-42,-26,58,6.5,2.6,BLACK)
    dial(-42,-26,60.6,4.5,1.4,METAL)
    housing([(8,-6),(28,-6),(28,14),(8,14)], [(65,BLACK),(67,GRIP)])

    # Concentric lens steps include the recessed optical glass and iris.
    lens = [(16,29.5,BLACK), (22,31,METAL), (47,31,BODY), (55,30,GRIP),
            (55,26.5,BLACK), (54,17,RIM),
            (51,14,BLACK), (51,11,'375F59'), (52,6,'1D393B')]
    previous, last_depth = None, None
    for depth, radius, color in lens:
        loop = ring((10+radius*cos(t), -depth, 31.5+radius*sin(t))
                    for t in (i*tau/14 for i in range(14)))
        if previous:
            band(previous,loop,color,depth != last_depth)
        previous, last_depth = loop, depth
    face(loop,'101C24')
    face(ring([(3,-52.2,36),(6,-52.2,37),(7,-52.2,39),(4,-52.2,38)]),'97B9AE')

    # Small flat badge on the top plate. No font or image dependency.
    def letter(x, outline):
        loop = ring((x+u*.85,-16.15,58.9+v*.85) for u,v in outline)
        area = sum(a*d-c*b for (a,b),(c,d) in zip(outline,outline[1:]+outline[:1]))
        face(loop if area > 0 else loop[::-1], 'ECECE9')

    letter(-24, [(0,0),(4,0),(4,3),(1,3),(1,4),(4,4),(4,5),(0,5),
                 (0,2),(3,2),(3,1),(0,1)])
    for x,y,w,h in [(0,0,4,1),(0,4,4,1),(0,1,1,3),(3,1,1,3)]:
        letter(-19.6, [(x,y),(x+w,y),(x+w,y+h),(x,y+h)])
    letter(-15.2, [(0,0),(1,0),(1,3.2),(3.2,0),(4.2,0),(4.2,5),
                   (3.2,5),(3.2,1.8),(1,5),(0,5)])
    letter(-10.6, [(0,5),(1.3,5),(2.35,3),(3.4,5),(4.7,5),
                   (2.9,2),(2.9,0),(1.8,0),(1.8,2)])

    mesh = bpy.data.meshes.new('Sony | Compact mirrorless')
    mesh.from_pydata(points, [], faces)
    mesh.update()
    rgb = runpy.run_path(str(HERE / 'style.py'))['rgb']
    solid = runpy.run_path(str(HERE / 'solid.py'))['make_solid']
    colors = mesh.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    palette = {code:rgb(code) for code,_ in paint}
    for poly,(code,smooth) in zip(mesh.polygons,paint):
        poly.use_smooth = smooth
        for i in poly.loop_indices:
            colors.data[i].color = palette[code]
    mesh.color_attributes.active_color = colors
    mat = solid('Sony | Graphite', palette[BODY])
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = .46
    color = tree.nodes.new('ShaderNodeVertexColor')
    color.layer_name = colors.name
    color.location = (shader.location.x-240,shader.location.y)
    tree.links.new(color.outputs['Color'], shader.inputs['Base Color'])
    mesh.materials.append(mat)
    return mesh


def build(scene):
    if 'Sony_Camera' in scene.objects:
        raise ValueError('Camera prop already present')
    desk = scene.objects['Desk']
    group = bpy.data.collections.new('15 Sony camera')
    scene.collection.children.link(group)
    obj = bpy.data.objects.new('Sony_Camera', camera_mesh())
    group.objects.link(obj)
    obj.parent = desk
    obj.location = (-.385,.130,desk['surface_z'])
    obj.rotation_euler.z = radians(-10)
    bpy.context.view_layer.update()
    return obj


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved Modern desk.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Sony_Camera.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    # The manually adjusted miniature scene predates the center figurine.
    if 'Hollow_Knight' in scene.objects and 'Gengar' not in scene.objects:
        runpy.run_path(str(HERE / 'gengar.py'))['build'](scene)
    build(scene)
    scene.name = 'Framework Modern | Sony camera'
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
        raise RuntimeError('Could not save the camera scene')
