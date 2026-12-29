"""Cycles diffuse lighting atlas for Framework_Modern_UV.blend."""
from pathlib import Path
import os
import tempfile
import time

import bpy
import numpy as np

UV = 'UVMap_Lightmap'
SIZE = 2048
SAMPLES = 512


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def configure(scene, samples, gpu):
    scene.render.engine = 'CYCLES'
    if gpu:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'HIP'
        prefs.refresh_devices()
        for device in prefs.devices:
            device.use = device.type == 'HIP' and '7700S' in device.name
        if not any(device.use for device in prefs.devices):
            raise RuntimeError('Requested HIP device unavailable')
    scene.cycles.device = 'GPU' if gpu else 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.use_light_tree = True
    scene.cycles.use_guiding = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 4
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False


def setup_target(scene):
    # Work only in the temporary bake session. Joining the targets makes one
    # Cycles pass for the whole atlas, with the same scene-wide occlusion.
    bpy.ops.object.select_all(action='DESELECT')
    meshes = [o for o in scene.objects if o.type == 'MESH']
    for obj in meshes:
        assert obj.data.uv_layers[UV].active_render and not obj.hide_render
        obj.select_set(True)
        # Keep the original print coordinates accessible on the joined mesh.
        if obj.name == 'Cup':
            obj.data.uv_layers[0].name = 'UVMap'
            for node in obj.active_material.node_tree.nodes:
                if node.type == 'UVMAP':
                    node.uv_map = 'UVMap'
        if not obj.visible_shadow:
            # The window sky card and printed mat are intentionally shadowless.
            # Recreate their object visibility per material after joining.
            for slot in obj.material_slots:
                mat = slot.material.copy()
                slot.material = mat
                tree = mat.node_tree
                path = tree.nodes.new('ShaderNodeLightPath')
                clear = tree.nodes.new('ShaderNodeBsdfTransparent')
                mix = tree.nodes.new('ShaderNodeMixShader')
                out = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
                tree.links.new(path.outputs['Is Shadow Ray'], mix.inputs[0])
                tree.links.new(out.inputs['Surface'].links[0].from_socket, mix.inputs[1])
                tree.links.new(clear.outputs[0], mix.inputs[2])
                tree.links.new(mix.outputs[0], out.inputs['Surface'])
    # Keep the original corner normals through the temporary join, including
    # smooth bevels and weighted normals on the desk.
    active = scene.objects['Desk_Top']
    normals = []
    expected_uv = []
    for obj in [active]+[o for o in bpy.context.view_layer.objects
                         if o.type == 'MESH' and o != active]:
        rotation = (active.matrix_world.inverted() @ obj.matrix_world).to_3x3()
        expected_uv.extend([x.uv[:] for x in obj.data.uv_layers[UV].data])
        normals.extend([rotation @ n.vector for n in obj.data.corner_normals])
    bpy.context.view_layer.objects.active = active
    if 'FINISHED' not in bpy.ops.object.join():
        raise RuntimeError('Join failed')
    mesh = active.data
    assert len(mesh.loop_triangles) == 12818
    assert expected_uv == [x.uv[:] for x in mesh.uv_layers[UV].data], 'Unexpected join order'
    mesh.normals_split_custom_set(normals)
    mesh.uv_layers.active = mesh.uv_layers[UV]
    mesh.uv_layers[UV].active_render = True
    mesh.update()
    return active


def bake(size, samples, gpu):
    start = time.perf_counter()
    scene = bpy.context.scene
    configure(scene, samples, gpu)
    obj = setup_target(scene)
    image = bpy.data.images.new('Framework irradiance', width=size, height=size,
                                alpha=True, float_buffer=True, is_data=True)
    for mat in set(obj.data.materials):
        # Pure metal has no diffuse output. Sample the incident light there
        # with a diffuse proxy and retain the real nickel shader on delivery.
        if mat.name == 'Mic | Nickel':
            principled(mat).inputs['Metallic'].default_value = 0.
        tree = mat.node_tree
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        tree.nodes.active = node
    bpy.context.view_layer.update()
    print('Cycles',scene.cycles.device,size,samples,len(obj.data.materials),flush=True)
    status = bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT','INDIRECT'},
                                 use_selected_to_active=False, use_clear=True,
                                 uv_layer=UV, margin=0, margin_type='EXTEND')
    if 'FINISHED' not in status:
        raise RuntimeError('Lighting bake failed')
    pixels = np.empty((size,size,4), dtype=np.float32)
    image.pixels.foreach_get(pixels.ravel())
    mask = pixels[:,:,3] > .5
    print('bake seconds',round(time.perf_counter()-start,2),'coverage',mask.mean(),
          'quantiles',np.percentile(pixels[mask,:3],[0,5,50,95,99.9,100]), flush=True)
    assert np.isfinite(pixels).all() and pixels[mask,:3].mean() > .01
    return pixels

def filter_atlas(pixels):
    """Filter sampling noise locally. Do not average across UV atlas gaps."""
    rgb = pixels[:,:,:3].copy()
    valid = pixels[:,:,3] > .5
    if not .48 < valid.mean() < .57:
        raise ValueError('Unexpected lightmap coverage')
    # Two small edge-aware passes. Preserve high contrast contact shadows.
    for step in (1, 2):
        guide = rgb.mean(axis=2)
        variance = (.012 + .075 * guide)**2
        total = valid.astype(np.float32) * 4
        result = rgb*total[:,:,None]
        for dy, dx in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
            delta = (dy*step, dx*step)
            diff = guide-np.roll(guide, delta, axis=(0,1))
            w = np.exp(-.5 * diff*diff / variance)
            w *= 1. if dy and dx else 2.
            w *= valid & np.roll(valid, delta, axis=(0,1))
            total += w
            result += w[:,:,None]*np.roll(rgb, delta, axis=(0,1))
        rgb = result/np.maximum(total[:,:,None], 1.)
    # The atlas has 12 px gutters. Extend only into empty texels and stop
    # short of each adjacent chart, including the outer six-pixel border.
    for _ in range(5):
        count = np.zeros_like(valid, dtype=np.uint8)
        padded = np.zeros_like(rgb)
        for delta in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
            count += np.roll(valid, delta, axis=(0,1))
            padded += np.roll(rgb, delta, axis=(0,1))
        border = (~valid) & (count > 0)
        rgb[border] = padded[border]/count[border,None]
        valid |= border
    return rgb


def pack_atlas(rgb, directory):
    # Keep the scene's render settings intact while writing scene-linear
    # half floats. Embed the EXR so no external lightmap is required.
    image = bpy.data.images.new('Atlas buffer', width=SIZE, height=SIZE,
                                alpha=False, float_buffer=True, is_data=True)
    rgba = np.ones((SIZE,SIZE,4), dtype=np.float32)
    rgba[:,:,:3] = rgb
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    path = Path(directory)/'Framework_Lighting.exr'
    writer = bpy.data.scenes.new('Atlas writer')
    settings = writer.render.image_settings
    settings.file_format = 'OPEN_EXR'
    settings.color_mode = 'RGB'
    settings.color_depth = '16'
    settings.exr_codec = 'ZIP'
    image.save_render(str(path), scene=writer)
    bpy.data.scenes.remove(writer)
    bpy.data.images.remove(image)
    atlas = bpy.data.images.load(str(path), check_existing=False)
    atlas.colorspace_settings.name = 'Non-Color'
    atlas.pixels.foreach_get(rgba.ravel())
    if not np.allclose(rgba[:,:,:3],rgb,rtol=.001,atol=.0001):
        raise ValueError('HDR atlas changed during encoding')
    atlas.pack()
    atlas.filepath_raw = '//' + path.name
    return atlas

def lighting_group(atlas):
    group = bpy.data.node_groups.new('Framework | Baked diffuse light', 'ShaderNodeTree')
    group.interface.new_socket(name='Base color', in_out='INPUT', socket_type='NodeSocketColor')
    group.interface.new_socket(name='Lighting', in_out='OUTPUT', socket_type='NodeSocketShader')
    nodes, links = group.nodes, group.links
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = UV
    uv.location = (-820, 20)
    texture = nodes.new('ShaderNodeTexImage')
    texture.image = atlas
    texture.location = (-610, 20)
    texture.extension = 'EXTEND'
    links.new(uv.outputs['UV'], texture.inputs['Vector'])
    source = nodes.new('NodeGroupInput')
    source.location = (-530, 220)
    product = nodes.new('ShaderNodeMixRGB')
    product.blend_type = 'MULTIPLY'
    product.inputs[0].default_value = 1.
    product.location = (-260, 130)
    links.new(source.outputs[0], product.inputs[1])
    links.new(texture.outputs['Color'], product.inputs[2])
    emission = nodes.new('ShaderNodeEmission')
    emission.location = (-30, 130)
    links.new(product.outputs[0], emission.inputs['Color'])
    output = nodes.new('NodeGroupOutput')
    output.location = (200, 130)
    links.new(emission.outputs[0], output.inputs[0])
    return group


def connect(scene, atlas):
    group = lighting_group(atlas)
    materials = {m for obj in scene.objects if obj.type=='MESH' for m in obj.data.materials}
    for mat in materials:
        tree = mat.node_tree
        nodes, links = tree.nodes, tree.links
        bsdf = principled(mat)
        # A conductor reflects its environment and has no diffuse component.
        if bsdf.inputs['Metallic'].default_value == 1.:
            continue
        base = bsdf.inputs['Base Color']
        output = next(n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        light = nodes.new('ShaderNodeGroup')
        light.node_tree = group
        light.label = 'Baked diffuse | UV 2'
        light.width = 230
        light.location = (bsdf.location.x, bsdf.location.y+205)
        light.inputs[0].default_value = base.default_value
        if base.is_linked:
            link = base.links[0]
            links.new(link.from_socket, light.inputs[0])
            links.remove(link)
        # Only diffuse lighting goes through the atlas. Keep specular reflections,
        # roughness, and authored emission in the original Principled shader.
        base.default_value = (0.,0.,0.,1.)
        bsdf.label = 'Reflections and original emission'
        add = nodes.new('ShaderNodeAddShader')
        add.location = (bsdf.location.x+340, bsdf.location.y+95)
        output.location = (bsdf.location.x+560, bsdf.location.y+95)
        links.new(light.outputs[0], add.inputs[0])
        links.new(bsdf.outputs[0], add.inputs[1])
        links.new(add.outputs[0], output.inputs['Surface'])
        mat.cycles.emission_sampling = 'NONE'

    for obj in scene.objects:
        if obj.type == 'LIGHT':
            obj.hide_render = True
            obj.hide_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                shading = area.spaces.active.shading
                shading.use_scene_lights = True
                shading.use_scene_world = True
    scene['baked_lightmap'] = atlas.name
    scene['lightmap_samples'] = SAMPLES
    scene['lightmap_passes'] = 'Diffuse direct + indirect, linear RGB, no albedo'
    scene['lightmap_dilation_px'] = 5
    bpy.context.view_layer.update()


def finish(pixels, output):
    with tempfile.TemporaryDirectory(prefix='fw_atlas_') as directory:
        atlas = pack_atlas(filter_atlas(pixels), directory)
        connect(bpy.context.scene, atlas)
        bpy.context.preferences.filepaths.file_preview_type = 'NONE'
        if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(output), copy=True, compress=True):
            raise RuntimeError('Could not save baked lighting')


if __name__ == '__main__':
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Run on Framework_Modern_UV.blend in background Blender.')
    source = Path(bpy.data.filepath)
    if source.name != 'Framework_Modern_UV.blend':
        raise ValueError('Expected the unbaked Framework_Modern_UV.blend scene')
    output = source.with_name('Framework_Modern_Baked.blend')
    if output.exists():
        raise FileExistsError(output)
    pixels = bake(SIZE, SAMPLES, os.environ.get('FW_BAKE_DEVICE', 'CPU') == 'HIP')
    # Restore all original objects, visibility, materials, and custom normals.
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
    finish(pixels, output)
