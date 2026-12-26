"""Baked material, and a picture of the game mesh in the sculpt's plain light: python look_low.py view size spp out.png"""
import bpy, os, sys
import numpy as np
from skin import *
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Textures/')


def baked(glow=5.):
    m = bpy.data.materials.new('Shardmaw')
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes['Principled BSDF']

    def im(k, data):
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = bpy.data.images.load(f'{TEX}Shardmaw_{k}.png', check_existing=True)
        n.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        return n.outputs[0]
    nm, mul = t.nodes.new('ShaderNodeNormalMap'), t.nodes.new('ShaderNodeMix')
    mul.data_type, mul.blend_type, mul.inputs[0].default_value = 'RGBA', 'MULTIPLY', .6
    for a, b in ((im('BaseColor', False), mul.inputs[6]), (im('AO', True), mul.inputs[7]), (mul.outputs[2], p.inputs['Base Color']), (im('Roughness', True), p.inputs['Roughness']),
                 (im('Normal', True), nm.inputs['Color']), (nm.outputs[0], p.inputs['Normal']), (im('Emission', False), p.inputs['Emission Color'])):
        t.links.new(a, b)
    p.inputs['Emission Strength'].default_value = glow
    return m


def low_object(z, n, mat, v=None):
    o = add_mesh('low_' + n, z[n + '/v'] if v is None else v, z[n + '/f'], mat)
    o.data.uv_layers.new(name='UVMap').uv.foreach_set('vector', z[n + '/uv'].astype('f').ravel())
    return o


if __name__ == '__main__':
    view, sz, spp, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    z = np.load(OUT + 'low/low.npz')
    m = baked()
    for k in z:
        if k[-2:] == '/v':
            low_object(z, k[:-2], m)
    n = N('grey')
    add_mesh('g', F([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)]), np.array([[0, 1, 2, 3]]), n.finish((.18, .18, .18), .9))
    cam(*SHOTS[view])
    world((.75, .76, .78), .55)
    light('AREA', (-2.5, -4, 4.5), (0, -.5, 1), 260, (1, .97, .92), 2.)
    light('AREA', (3, 2.5, 4.5), (0, -.5, 1), 160, (1, 1, 1), 2.)
    render(out, sz, sz, spp)
