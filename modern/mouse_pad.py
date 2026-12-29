"""Build the keyboard and mouse mat on the saved desk with phone stand."""
from collections import Counter
from math import cos, sin, pi
from pathlib import Path
import re
import runpy
from xml.etree import ElementTree

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


WIDTH, DEPTH, THICKNESS = .80, .36, .0035
PAPER, RUBBER = 'd9dadd', '55535a'
RED, ORANGE, GOLD = 'd00000', 'e85d04', 'ffba08'
HERE = Path(__file__).resolve().parent


def bezier(a, b, c, d, n):
    a,b,c,d = map(Vector,(a,b,c,d))
    return [a*(1-t)**3 + b*(3*t*(1-t)**2) + c*(3*t*t*(1-t)) + d*t**3
            for t in (i/n for i in range(n+1))]


def simplify(points, tolerance=.11):
    # Keep corners while discarding sub-millimetre changes in the printed mark.
    if len(points)<3:
        return points
    a,b = points[0],points[-1]
    delta = b-a
    if delta.length < 1e-6:
        distances = [(p-a).length for p in points]
    else:
        distances = [abs(delta.cross(p-a))/delta.length for p in points]
    k = distances.index(max(distances))
    if distances[k] <= tolerance:
        return [a,b]
    return simplify(points[:k+1])[:-1] + simplify(points[k:])


def wordmark():
    """Convert the project's outlined Framework SVG, including letter counters."""
    svg = ElementTree.parse(HERE/'Logotipo_FrameWork_Color.svg').getroot()
    _,_,width,height = map(float,svg.attrib['viewBox'].split())
    scale = 37/width

    def walk(node, transforms):
        if 'transform' in node.attrib:
            matrix = node.attrib['transform'].removeprefix('matrix(').removesuffix(')')
            transforms = [tuple(map(float,matrix.split(',')))] + transforms
        if node.tag.endswith('}path'):
            rgb = re.search(r'rgb\(([^)]+)\)',node.attrib['style'])[1]
            color = bytes(map(int,rgb.split(','))).hex()
            tokens = iter(re.findall(r'[A-Za-z]|-?\d+(?:\.\d+)?',node.attrib['d']))

            def read():
                x,y = float(next(tokens)),float(next(tokens))
                for a,b,c,d,e,f in transforms:
                    x,y = a*x+c*y+e,b*x+d*y+f
                return Vector((460+x*scale,221+(y-height)*scale))

            for command in tokens:
                if command=='M':
                    loop = [read()]
                elif command=='C':
                    loop.extend(bezier(loop[-1],read(),read(),read(),6)[1:])
                elif command=='L':
                    loop.append(read())
                elif command=='Z':
                    if (loop[-1]-loop[0]).length>.0001:
                        loop.append(loop[0])
                    yield simplify(loop)[:-1],color
                else:
                    raise ValueError(command)
        for child in node:
            yield from walk(child,transforms)
    yield from walk(svg,[])


def print_layout():
    # Use the reference image's 516 x 233 coordinate system, with Y down.
    corners = []
    for k,(x,y) in enumerate(((506,223),(10,223),(10,10),(506,10))):
        corners.append([(x+10*cos(t),y+10*sin(t)) for t in
                        ((k+j/5)*pi/2 for j in range(6))])
    yield sum(corners,[]),PAPER
    yield (bezier((123,0),(92,48),(47,89),(0,126),10)+
           bezier((0,174),(75,123),(134,64),(175,0),10)),RED
    yield (bezier((190,0),(142,75),(82,143),(0,196),12)+corners[1][::-1]+
           bezier((15,233),(112,175),(192,83),(241,0),12)),ORANGE
    yield (bezier((253,0),(211,77),(136,177),(47,233),12)+
           bezier((120,233),(207,163),(267,77),(304,0),12)),GOLD
    yield from wordmark()


def pad_mesh():
    # Fill the printed areas as a single continuous top with no stacked decals.
    coords, loops, palette = [],[],[]
    for points,color in print_layout():
        # CDT assigns face IDs to counterclockwise contours. Normalize both
        # the lettering and its enclosed holes before using even-odd fills.
        area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))
        if area < 0:
            points.reverse()
        loops.append(list(range(len(coords),len(coords)+len(points))))
        coords.extend(Vector(p) for p in points)
        palette.append(color)
    xy,_,tris,_,_,owners = delaunay_2d_cdt(coords,[],loops,1,.0002)
    if {i for ids in owners for i in ids} != set(range(len(loops))):
        raise RuntimeError('A printed contour was lost during triangulation')
    verts = [((p.x/516-.5)*WIDTH,(.5-p.y/233)*DEPTH,THICKNESS) for p in xy]
    faces,colors = [],[]
    perimeter = Counter()
    for tri,ids in zip(tris,owners):
        if 0 not in ids:
            continue
        a,b,c = tri
        if (xy[b]-xy[a]).cross(xy[c]-xy[a])>0:
            b,c = c,b
        faces.append((a,b,c))
        colors.append(palette[max(ids)] if len(ids)%2==0 else PAPER)
        perimeter.update(((a,b),(b,c),(c,a)))

    # Only the outside needs a rubber edge. The underside sits on the desk.
    bottom = {}
    for a,b in perimeter:
        if (b,a) in perimeter:
            continue
        for i in (a,b):
            if i not in bottom:
                bottom[i] = len(verts)
                verts.append((*verts[i][:2],0))
        faces.append((b,a,bottom[a],bottom[b]))
        colors.append(RUBBER)

    mesh = bpy.data.meshes.new('Mouse pad | Framework')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    rgb = runpy.run_path(str(HERE/'style.py'))['rgb']
    swatches = {code:rgb(code) for code in set(colors)}
    attr = mesh.color_attributes.new(name='Color',type='BYTE_COLOR',domain='CORNER')
    for face,color in zip(mesh.polygons,colors):
        for index in face.loop_indices:
            attr.data[index].color = swatches[color]
    mesh.color_attributes.active_color = attr
    solid = runpy.run_path(str(HERE/'solid.py'))['make_solid']
    mat = solid('Framework | Printed fabric',rgb(PAPER))
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = .88
    paint = tree.nodes.new('ShaderNodeVertexColor')
    paint.layer_name = attr.name
    paint.location = bsdf.location + Vector((-260,0))
    tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
    mesh.materials.append(mat)
    return mesh


def build_pad(scene):
    if 'Mouse_Pad' in scene.objects:
        raise ValueError('The mat is already present')
    desk = scene.objects['Desk']
    group = bpy.data.collections.new('08 Mouse pad')
    scene.collection.children.link(group)
    pad = bpy.data.objects.new('Mouse_Pad',pad_mesh())
    group.objects.link(pad)
    pad.parent = desk
    pad.location = (0,-.157,desk['surface_z'])
    pad['surface_z'] = desk['surface_z']+THICKNESS
    phone = scene.objects['Phone_Stand']
    phone.location.xy = (-.718,-.273)
    bpy.context.view_layer.update()
    return pad


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run in background Blender on the saved phone stand scene.')
    output = Path(bpy.data.filepath).with_name('Framework_Modern_Mouse_Pad.blend')
    if output.exists():
        raise FileExistsError(output)
    scene = bpy.context.scene
    build_pad(scene)
    scene.name = 'Framework Modern | Mouse pad'
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output),copy=True,compress=True):
        raise RuntimeError('Could not save the mouse pad scene')
