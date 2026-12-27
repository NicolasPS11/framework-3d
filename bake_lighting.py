"""Cycles lightmap for the saved Framework v13 scene. Run in background Blender.

Run with --python bake_lighting.py from this directory. Optional arguments
after -- are 'test' (fast check) or 'finish' (reuse the cached bake).
The original scenes are never saved. No glTF export is involved.
"""
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
import lightmap_uv

WORK = Path(tempfile.gettempdir()) / 'Framework_v14_bake'
MODEL = 'Framework_v13_gradients'
SIZE = lightmap_uv.SIZE


def open_scene(name):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / (name+'.blend')), load_ui=False)
    bpy.context.view_layer.update()
    return bpy.context.scene


def faces(mesh):
    for tri in mesh.loop_triangles:
        yield tuple(mesh.vertices[i].co[:] for i in tri.vertices)


def complete_shapes():
    # Evaluate the same simplification stack as the web model, stopping
    # before visibility culling. Store only coordinates, never this scene.
    sc = open_scene('Framework_v09')
    runpy.run_path(str(ROOT / 'optimize_scene.py'))['simplify'](sc)
    graph = bpy.context.evaluated_depsgraph_get()
    full = {}
    for o in sc.objects:
        if o.type == 'MESH':
            full[o.name] = list(faces(o.evaluated_get(graph).data))
    full['Lamp'] = list(faces(open_scene('Lamp').objects['Lamp'].data))
    return full


def key(points):
    return tuple(sorted(tuple(round(x, 6) for x in p) for p in points))


def restore_occluders(scene, objects, full):
    """Add just the culled triangles so nothing shadows its own duplicate."""
    verts, tris, mats, indices = [], [], [], []
    for obj in objects:
        src = {key(tri): tri for tri in full[obj.name]}
        current = {key(t) for t in faces(obj.data)}
        missing = src.keys() - current
        if not missing:
            continue
        if len(current - src.keys()) > 0:
            raise RuntimeError(f'Geometry changed for {obj.name}: {len(current - src.keys())} triangles')
        mat = bpy.data.materials.new('Bake only | ' + obj.name)
        if not mat.node_tree:
            mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = obj.color
        mats.append(mat)
        for k in sorted(missing):
            start = len(verts)
            verts.extend([tuple(obj.matrix_world @ Vector(p)) for p in src[k]])
            tris.append((start,start+1,start+2))
            indices.append(len(mats)-1)
    m = bpy.data.meshes.new('Temporary occluder faces')
    m.from_pydata(verts, [], tris)
    for mat in mats:
        m.materials.append(mat)
    m.polygons.foreach_set('material_index', np.asarray(indices, np.int32))
    m.update()
    hidden = bpy.data.objects.new('Bake only | restored surfaces', m)
    scene.collection.objects.link(hidden)
    print('Restored', len(tris), 'hidden triangles', flush=True)


def bake_mesh(scene, objects, image):
    # One atlas, one bake pass. Keep custom corner normals and the original
    # diffuse shaders, including the mug print and vegetation vertex colors.
    verts, tris, colors, normals, texcoords, atlas = [], [], [], [], [], []
    indices, mats = [], []
    for obj in objects:
        m = obj.data
        start = len(verts)
        normal_matrix = obj.matrix_world.to_3x3().inverted().transposed()
        verts.extend((obj.matrix_world @ v.co)[:] for v in m.vertices)
        col = m.color_attributes.get('Color')
        colors.extend(c.color[:] for c in col.data) if col else colors.extend([(1.,)*4]*len(m.vertices))
        for tri in m.loop_triangles:
            mat = obj.material_slots[tri.material_index].material
            if mat not in mats:
                mats.append(mat)
            indices.append(mats.index(mat))
            tris.append(tuple(i+start for i in tri.vertices))
            for i in tri.loops:
                normals.append((normal_matrix @ m.corner_normals[i].vector).normalized()[:])
                texcoords.append(m.uv_layers[0].data[i].uv[:])
                atlas.append(m.uv_layers[1].data[i].uv[:])
        obj.hide_render = True
    m = bpy.data.meshes.new('Temporary atlas proxy')
    m.from_pydata(verts, [], tris)
    for mat in mats:
        m.materials.append(mat)
        tree = mat.node_tree
        # An explicit UV0 link keeps the mug mark out of UV1 during the bake.
        for tex in list(tree.nodes):
            if tex.type == 'TEX_IMAGE':
                coord = tree.nodes.new('ShaderNodeUVMap')
                coord.uv_map = 'UVMap'
                tree.links.new(coord.outputs[0], tex.inputs['Vector'])
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        tree.nodes.active = node
    m.polygons.foreach_set('material_index', np.asarray(indices, np.int32))
    m.polygons.foreach_set('use_smooth', np.ones(len(tris), dtype=bool))
    for name, coords in [('UVMap',texcoords),('Lightmap',atlas)]:
        layer = m.uv_layers.new(name=name, do_init=False)
        layer.data.foreach_set('uv', np.asarray(coords, np.float32).ravel())
    m.uv_layers.active_index = 1
    m.uv_layers[1].active_render = True
    c = m.color_attributes.new(name='Color', type='BYTE_COLOR', domain='POINT')
    c.data.foreach_set('color', np.asarray(colors, np.float32).ravel())
    m.update()
    m.normals_split_custom_set(normals)
    target = bpy.data.objects.new('Bake only | UV1 receiver', m)
    scene.collection.objects.link(target)
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.context.view_layer.update()
    print('Atlas proxy', len(tris), 'triangles', flush=True)


def bake(test):
    full = complete_shapes()
    scene = open_scene(MODEL+'_preview_lighting')
    charts = lightmap_uv.build(scene)
    objects = [o for o in scene.objects if o.type == 'MESH']
    restore_occluders(scene, objects, full)
    image = bpy.data.images.new('Framework indirect and direct', width=SIZE, height=SIZE,
                                float_buffer=True, alpha=True, is_data=True)
    bake_mesh(scene, objects, image)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 4 if test else 128
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.render.bake.target = 'IMAGE_TEXTURES'
    scene.render.bake.use_selected_to_active = False
    result = bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT','INDIRECT'},
                                 uv_layer='Lightmap', margin=0, use_clear=True)
    if 'FINISHED' not in result:
        raise RuntimeError('Cycles bake failed')
    pixels = np.empty((SIZE,SIZE,4), np.float32)
    image.pixels.foreach_get(pixels.ravel())
    covered = pixels[:,:,3] > 0
    print('Coverage', covered.mean(), 'Light', np.percentile(pixels[covered,:3],[0,10,50,95,99.9,100]))
    if not np.isfinite(pixels).all() or np.mean(pixels[covered,:3]) < .001:
        raise RuntimeError('Invalid lightmap')
    np.savez(WORK / ('test.npz' if test else 'cycles.npz'), pixels=pixels,
             boxes=np.array([c.box for c in charts], np.int32))


def deliver():
    """Keep both web resolutions and use the smaller one in the saved scene."""
    name = 'Framework_v14_baked'
    files = {
        name+'_512.blend': name+'.blend',
        name+'_512.png': name+'_preview.png',
        name+'_1024.png': 'Materials/Previews/'+name+'_1024.png',
    }
    for n in (512, 1024):
        filename = f'Framework_lightmap_{n}.ktx2'
        files[filename] = 'Materials/Lightmaps/' + filename
    for src,dst in files.items():
        if not (WORK/src).is_file():
            raise FileNotFoundError(WORK/src)
        if (ROOT/dst).exists():
            raise FileExistsError(f'Preserved {ROOT/dst}. New files remain in {WORK}')
    for src,dst in files.items():
        path = ROOT/dst
        path.parent.mkdir(exist_ok=True, parents=True)
        with (WORK/src).open('rb') as source, path.open('xb') as target:
            shutil.copyfileobj(source,target)
        print('Saved',path,path.stat().st_size)


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Run in background Blender to keep the current session untouched.')
    WORK.mkdir(exist_ok=True)
    action = sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'all'
    if action != 'finish':
        bake(action == 'test')
    if action != 'test':
        from lightmap_finish import finish
        finish(ROOT, WORK)
        deliver()
