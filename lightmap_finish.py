"""Filter the linear Cycles bake, encode and check the web maps, then preview."""
from types import SimpleNamespace
import struct

import bpy
import numpy as np
from io_scene_gltf2.io.exp.ktx import KtxEncoder
from io_scene_gltf2.io.imp.gltf2_io_ktx import KtxDecoder

import lightmap_uv


RANGE = 5.0
MODEL = 'Framework_v13_gradients'
OUT = 'Framework_v14_baked'


def filter_map(raw, boxes):
    """Edge-aware smoothing inside each island, then independent padding."""
    rgb = np.clip(raw[:,:,:3], 0, RANGE).astype(np.float32)
    mask = raw[:,:,3] > .5
    # Suppress Monte Carlo noise on the large low-frequency surfaces.
    # No filter touches the outside of a chart's rectangle.
    for x,y,w,h,_ in boxes:
        if w*h < 90:
            continue
        block = rgb[y:y+h,x:x+w]
        valid = mask[y:y+h,x:x+w]
        r = 5 if (w,h) == (532,342) else 3 if min(w,h) > 80 else 1
        src = np.pad(block, ((r,r),(r,r),(0,0)), mode='edge')
        ok = np.pad(valid, r, mode='edge')
        accum = np.zeros_like(block)
        weight = np.zeros((h,w), np.float32)
        for j in range(2*r+1):
            for i in range(2*r+1):
                sample = src[j:j+h,i:i+w]
                diff = np.abs(sample[:,:,1]-block[:,:,1]) / (.10+.18*block[:,:,1])
                dist = ((i-r)**2+(j-r)**2) / (r*r*.7)
                k = np.exp(-dist-.5*diff**2) * ok[j:j+h,i:i+w]
                weight += k
                accum += sample * k[:,:,None]
        block[valid] = accum[valid]/weight[valid,None]
    # Extend texels into unoccupied space. Eight pixels separate the
    # tight boxes. A chart may never borrow a neighbour's lighting.
    result = np.zeros_like(rgb)
    g = lightmap_uv.GUTTER//2
    for x,y,w,h,_ in boxes:
        src = rgb[y:y+h,x:x+w]
        valid = mask[y:y+h,x:x+w]
        if not valid.any():
            raise ValueError(f'Unlit UV island at {x},{y}')
        if not valid.all():
            # Exact nearest samples on small islands. For sparse large
            # projections split the distance calculation into small chunks.
            missing = np.argwhere(~valid)
            filled = np.argwhere(valid)
            if len(filled)*len(missing) < 2000000:
                for start in range(0,len(missing),128):
                    v = missing[start:start+128]
                    dist = ((v[:,None,:]-filled[None,:,:])**2).sum(2)
                    src[tuple(v.T)] = src[tuple(filled[dist.argmin(1)].T)]
            else:
                # Small strips along a large panel perimeter.
                for j,i in missing:
                    for reach in (2,4,8,16,32,128,1024):
                        yy,xx = max(j-reach,0),max(i-reach,0)
                        pts = np.argwhere(valid[yy:j+reach+1,xx:i+reach+1])
                        if len(pts):
                            pts += [yy,xx]
                            src[j,i] = src[tuple(pts[((pts-[j,i])**2).sum(1).argmin()])]
                            break
        result[y-g:y+h+g,x-g:x+w+g] = np.pad(src, ((g,g),(g,g),(0,0)),mode='edge')
    return result / RANGE


def ktx(path, pixels):
    n = len(pixels)
    rc = KtxEncoder.encode_file({}, str(path), pixels.ravel(), n,n,3, quality=90,
                                is_data=True, use_uastc=True, compress=15)
    if rc != 0:
        raise RuntimeError(f'KTX2 encoding failed: {rc}')
    header = path.read_bytes()
    assert header[:12] == b'\xabKTX 20\xbb\r\n\x1a\n' and struct.unpack_from('<I',header,44)[0] == 2
    w,h,raw = KtxDecoder.decode_file(SimpleNamespace(), str(path))
    assert (w,h) == (n,n)
    decoded = np.frombuffer(raw,dtype=np.float32).reshape((h,w,4))
    error = np.mean(np.abs(decoded[:,:,:3]-pixels))
    print('KTX2',n,len(header),'bytes, decoded MAE',error,flush=True)
    if not np.isfinite(error) or error > .015:
        raise ValueError('KTX2 round trip exceeded the error threshold')
    return decoded.copy()


def packed_preview(work, pixels):
    # Blender's packed preview uses the decoded KTX2 pixel values verbatim.
    n = len(pixels)
    path = work / f'Framework_lightmap_{n}.png'
    image = bpy.data.images.new(path.stem, width=n, height=n, alpha=False, is_data=True)
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.filepath_raw = str(path)
    image.file_format = 'PNG'
    image.save()
    bpy.data.images.remove(image)
    image = bpy.data.images.load(str(path), check_existing=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pack()
    image.filepath = '//' + path.name
    check = np.empty_like(pixels)
    image.pixels.foreach_get(check.ravel())
    assert np.max(np.abs(check-pixels)) < .005
    return image


def bind(mat, image):
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    if bsdf.inputs['Emission Strength'].default_value > 0:
        return
    out = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    color = bsdf.inputs['Base Color']
    # The original Principled graph is kept for the web material. Only
    # Blender's display path needs to evaluate the lightmap explicitly.
    def new(kind, x,y):
        node = tree.nodes.new(kind)
        node.location = (x,y)
        node['fw_preview'] = True
        return node
    uv = new('ShaderNodeUVMap',-680,520)
    uv.uv_map = 'Lightmap'
    tex = new('ShaderNodeTexImage',-450,520)
    tex.image = image
    tex.extension = 'EXTEND'
    tree.links.new(uv.outputs[0],tex.inputs['Vector'])
    mul = new('ShaderNodeMix',-70,540)
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1
    if color.is_linked:
        tree.links.new(color.links[0].from_socket, mul.inputs[6])
    else:
        mul.inputs[6].default_value = color.default_value
    tree.links.new(tex.outputs['Color'], mul.inputs[7])
    light = new('ShaderNodeEmission',190,540)
    tree.links.new(mul.outputs[2], light.inputs['Color'])
    light.inputs['Strength'].default_value = RANGE
    tree.links.new(light.outputs[0],out.inputs['Surface'])
    out.location = (460,420)
    mat['fw_lightmap'] = True


def finish(root, work):
    raw = np.load(work / 'cycles.npz')
    boxes = raw['boxes']
    pixels = filter_map(raw['pixels'],boxes)
    maps = {1024:pixels, 512:pixels.reshape(512,2,512,2,3).mean((1,3))}
    for size in (512,1024):
        decoded = ktx(work / f'Framework_lightmap_{size}.ktx2', maps[size])
        bpy.ops.wm.open_mainfile(filepath=str(root / (MODEL+'.blend')))
        scene = bpy.context.scene
        layout = lightmap_uv.build(scene)
        assert np.array_equal([c.box for c in layout], boxes)
        image = packed_preview(work, decoded)
        for mat in {slot.material for o in scene.objects for slot in o.material_slots}:
            bind(mat, image)
        scene['fw_lightmap'] = f'Materials/Lightmaps/Framework_lightmap_{size}.ktx2'
        scene['fw_lightmap_range'] = RANGE
        scene['fw_lightmap_channel'] = 1
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
        scene.render.engine = 'CYCLES'
        scene.cycles.max_bounces = 0
        for a in bpy.context.screen.areas:
            if a.type == 'VIEW_3D':
                space = a.spaces.active
                space.shading.type = 'MATERIAL'
                space.shading.use_scene_lights = True
                space.shading.use_scene_world = True
        assert not bpy.data.cameras and not bpy.data.lights
        bpy.context.preferences.filepaths.save_version = 0
        scene.render.filepath = '//'
        path = work / f'{OUT}_{size}.blend'
        saved = bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,compress=True,relative_remap=False)
        if 'FINISHED' not in saved:
            raise RuntimeError(f'Could not save {path}')
        # Compare the decoded maps using the original framing but no lights,
        # no world lighting and no indirect rays. Camera is never saved.
        import runpy
        runpy.run_path(str(root / 'lighting_preview.py'))['setup'](scene)
        for o in list(scene.objects):
            if o.type == 'LIGHT':
                bpy.data.objects.remove(o, do_unlink=True)
        scene.world = None
        scene.cycles.samples = 48
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.max_bounces = 0
        scene.cycles.use_denoising = False
        scene.render.filepath = str(work / f'{OUT}_{size}.png')
        bpy.ops.render.render(write_still=True)
