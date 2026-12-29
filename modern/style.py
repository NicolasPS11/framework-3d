"""Lightweight illustrated finishes, no image dependencies or outline shells."""
import bpy

# Key in world space. Thresholds are dot products against the surface normal.
KEY = (-.43, -.50, .75)
BANDS = ((-.12,.015), (.29,.025), (.655,.025), (.85,.018))


def rgb(code):
    def linear(c):
        v = c/255
        return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
    return tuple(linear(v) for v in bytes.fromhex(code)) + (1.,)


def finish(name, swatches, grain=None):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = rgb(swatches[2])
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind, label, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.label, n.location = label, (x,y)
        return n

    surface = node('NewGeometry', 'Surface', -1120, 330)
    key = node('VectorMath', 'Illustrated key', -900, 330)
    key.operation = 'DOT_PRODUCT'
    key.inputs[1].default_value = KEY
    link(surface.outputs['Normal'], key.inputs[0])
    remap = node('Math', 'Signed to unit range', -690, 330)
    remap.operation = 'MULTIPLY_ADD'
    remap.inputs[1].default_value = remap.inputs[2].default_value = .5
    link(key.outputs['Value'], remap.inputs[0])
    bands = node('ValToRGB', 'Shadow / midtone / light / edge', -480, 330)
    ramp = bands.color_ramp
    ramp.interpolation = 'EASE'
    ramp.elements[0].color = rgb(swatches[0])
    ramp.elements[1].color = rgb(swatches[-1])
    for i,(threshold,soft) in enumerate(BANDS):
        ramp.elements.new(.5+.5*(threshold-soft)).color = rgb(swatches[i])
        ramp.elements.new(.5+.5*(threshold+soft)).color = rgb(swatches[i+1])
    link(remap.outputs[0], bands.inputs[0])
    color = bands.outputs[0]
    if grain:
        tex = node('TexCoord', 'Local coordinates', -1120, -115)
        stretch = node('VectorMath', 'Grain direction', -900, -115)
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = grain
        link(tex.outputs['Object'], stretch.inputs[0])
        noise = node('TexNoise', 'Walnut figure', -690, -115)
        noise.inputs['Scale'].default_value = 1.
        noise.inputs['Detail'].default_value = 1.6
        noise.inputs['Distortion'].default_value = .34
        link(stretch.outputs[0], noise.inputs['Vector'])
        streaks = node('ValToRGB', 'Fine streaks', -480, -115)
        r = streaks.color_ramp
        r.elements[0].position, r.elements[0].color = .28, rgb('b98871')
        r.elements[1].position, r.elements[1].color = .65, rgb('ffffff')
        r.elements.new(.43).color = rgb('f1e0cc')
        r.elements.new(.46).color = rgb('dcbba6')
        link(noise.outputs[0], streaks.inputs[0])
        tint = node('MixRGB', 'Walnut tint', -130, 310)
        tint.blend_type = 'MULTIPLY'
        tint.inputs[0].default_value = .57
        link(color, tint.inputs[1])
        link(streaks.outputs[0], tint.inputs[2])
        color = tint.outputs[0]
    ao = node('AmbientOcclusion', 'Contact shading', -110, -135)
    ao.inputs['Distance'].default_value = .23
    ao.samples = 12
    shadow = node('MixRGB', 'Cool shadows', 110, -130)
    shadow.inputs[1].default_value = rgb('625971')
    shadow.inputs[2].default_value = (1.,1.,1.,1.)
    link(ao.outputs['AO'], shadow.inputs[0])
    mul = node('MixRGB', 'Contact tint', 315, 290)
    mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1
    link(color, mul.inputs[1])
    link(shadow.outputs[0], mul.inputs[2])
    emit = node('Emission', 'Painted surface', 530, 290)
    link(mul.outputs[0], emit.inputs[0])
    out = node('OutputMaterial', 'Finish', 750, 290)
    link(emit.outputs[0], out.inputs['Surface'])
    return mat


def palette():
    wood = ('542c25','78412e','9d5434','bd7751','df9d6a')
    return {
        'walnut': finish('Walnut | Long grain', wood, (2.4, 88, 88)),
        'side': finish('Walnut | Side grain', wood, (88, 2.4, 88)),
        'leg': finish('Walnut | Vertical grain', wood, (86, 86, 3.1)),
        'ink': finish('Graphite', ('191821','302c32','454047','5b5352','8a807b')),
        'ivory': finish('Porcelain white', ('a49ba0','c8c3c5','e6e3df','fbfaf5','ffffff')),
    }
