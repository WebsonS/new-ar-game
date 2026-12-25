"""Materials for the baked game mesh."""
import bpy, os
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Textures/')


def baked(name, glow=4.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes['Principled BSDF']

    def im(k, data):
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = bpy.data.images.load(f'{TEX}{name}_{k}.png', check_existing=True)
        n.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        return n.outputs[0]
    sep, nm, mul = t.nodes.new('ShaderNodeSeparateColor'), t.nodes.new('ShaderNodeNormalMap'), t.nodes.new('ShaderNodeMix')
    orm = im('ORM', True)
    t.links.new(orm, sep.inputs[0])
    mul.data_type, mul.blend_type, mul.inputs[0].default_value = 'RGBA', 'MULTIPLY', .6
    t.links.new(im('BaseColor', False), mul.inputs[6])
    t.links.new(sep.outputs[0], mul.inputs[7])
    t.links.new(mul.outputs[2], p.inputs['Base Color'])
    t.links.new(sep.outputs[1], p.inputs['Roughness'])
    t.links.new(sep.outputs[2], p.inputs['Metallic'])
    t.links.new(im('Normal', True), nm.inputs['Color'])
    t.links.new(nm.outputs[0], p.inputs['Normal'])
    t.links.new(im('Emission', False), p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value = glow
    return m
