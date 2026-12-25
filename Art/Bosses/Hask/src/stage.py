"""Foggy graveyard stage for the beauty shots."""
import bpy
import numpy as np
from sdf import *
from joints import rot
from look import *


def fogcard(loc, size, dens, col, seed, scale=1.4, fall=2.2):
    """camera-facing sheet of noise fog, soft at the borders"""
    n = N('fog')
    uv = n.pos
    v = n.node('ShaderNodeVectorMath', 0, {0: uv, 1: (seed * 3.1, seed * 1.7, seed * .9)}, operation='ADD')
    f = n.node('ShaderNodeTexNoise', 0, {'Vector': v, 'Scale': scale * 2, 'Detail': 7., 'Roughness': .58, 'Distortion': .9})
    c = n.node('ShaderNodeVectorMath', 1, {0: uv, 1: (.5, .5, 0.)}, operation='DISTANCE')
    a = n.op('MULTIPLY', n.op('MULTIPLY', n.rng(f, .36, .68), n.rng(c, .5, max(0., .5 - .22 * fall))), dens)
    e = n.node('ShaderNodeEmission', 0, {'Color': col, 'Strength': 1.})
    out = n.t.nodes.new('ShaderNodeOutputMaterial')
    n.put(out.inputs[0], n.node('ShaderNodeMixShader', 0, {0: a, 1: n.node('ShaderNodeBsdfTransparent'), 2: e}))
    x, y = size
    o = add_mesh('fog', F([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)]) / 2, np.array([[0, 1, 2, 3]]), n.m)
    put_attr(o.data, 'rest', F([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]))
    o.location = loc
    o.rotation_euler = bpy.context.scene.camera.rotation_euler
    for k in ('visible_shadow', 'visible_diffuse', 'visible_glossy'):
        setattr(o, k, False)


def rock(name='rock'):
    n = N(name)
    c = n.mix(n.rng(n.noise(5, 8, .7), .3, .7), (.012, .012, .013), (.055, .055, .056))
    c = n.mix(n.rng(n.noise(3, 6, .7, 0, None, 4.), .55, .7), c, (.016, .022, .010))
    return n.finish(c, n.mixf(n.noise(9), .45, .9), 0., n.op('ADD', n.noise(18, 9, .72), n.op('MULTIPLY', n.noise(3.5, 6, .6), 2.)), .03)


def sculpt(name, f, lo, hi, h, mat):
    v, t = mesh(f, lo, hi, h)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    o = add_mesh(name, v, t if np.einsum('ij,ij->', a, np.cross(b, c)) > 0 else t[:, ::-1], mat)
    put_attr(o.data, 'rest', v)
    return o


def grave():
    r = rock()

    def ground(P):
        d = P[:, 2] + .012 - .05 * noise(P * F([1, 1, 0]), 1.6, 5, seed=3) * step(.5, 1.6, np.linalg.norm(P[:, :2], axis=1)) - .012 * noise(P * F([1, 1, 0]), 7, 4)
        return d - .010 * step(.02, 0, voro(P * F([1, 1, .2]), 3.2, 4)[:, 1]) * -1
    sculpt('ground', ground, (-5, -3.2, -.3), (5, 6, .4), .025, r)
    rng = np.random.default_rng(5)

    def debris(P):
        d = np.full(len(P), 9, F)
        for i in range(70):
            a, R = rng2.uniform(0, 6.28), rng2.uniform(1.5, 4.4)
            c, s = V3(R * np.cos(a), R * np.sin(a) * .9 + .3), rng2.uniform(.02, .085) * (1 + .30 * R)
            if c[1] < -.9:
                s *= .35
            m = np.linalg.norm(P - F(c), axis=1) < s * 3
            if m.any():
                d[m] = np.minimum(d[m], box(P[m], c, (s, s * .7, s * .55), s * .1, rot('z', rng2.uniform(0, 180)) @ rot('x', rng2.uniform(-30, 30))) + facets_(P[m], s))
        return d
    V3 = lambda x, y: (x, y, .02)
    facets_ = lambda P, s: .9 * voro(P, 1.1 / s * .5, 3)[:, 2] + .010 * noise(P, 12, 3)

    def dfix(P):
        global rng2
        rng2 = np.random.default_rng(5)
        return debris(P)
    sculpt('debris', dfix, (-4.6, -3.2, -.2), (4.6, 4.6, .6), .018, r)

    def stones(P):
        d = np.full(len(P), 9, F)
        for x, y, w, h, tl, tw in ((-1.75, 1.5, .34, 1.15, 9, 8), (1.75, 1.9, .30, .95, -13, -14), (-2.9, 3.0, .38, 1.5, -6, 20), (2.9, 3.3, .36, 1.7, 8, -10), (.75, 3.6, .32, 1.0, 5, 4), (-.9, 4.3, .36, 1.35, -9, 0)):
            q = (P - F((x, y, 0))) @ F(rot('z', tw) @ rot('y', tl))
            e = np.maximum(np.maximum(np.abs(q[:, 0]) - w, np.abs(q[:, 1]) - .09), np.maximum(-.3 - q[:, 2], np.where(q[:, 2] > h - w, np.hypot(q[:, 0], q[:, 2] - h + w) - w, -9)))
            d = np.minimum(d, e)
        return d + .010 * noise(P, 9, 4) + .6 * voro(P, 5, 8)[:, 2] * step(.3, .6, noise(P, 2.5, 2)) + .02 * np.maximum(noise(P, 5, 3), 0)
    sculpt('stones', stones, (-3.6, 1.0, -.1), (3.6, 4.8, 1.9), .02, r)


def stage(cam, at, lens, green=1.):
    him = bpy.data.collections.new('him')                                        # green rims light only him
    for o in bpy.context.scene.collection.objects:
        him.objects.link(o)
    grave()
    camera(cam, at, lens)
    c = np.array(cam)
    d = np.array(at) - c
    d[2] = 0
    L = np.linalg.norm(d)
    d /= L
    r = np.array([-d[1], d[0], 0]) * -1
    p = lambda dist, side, z: tuple(c * (1, 1, 0) + d * (L + dist) + r * side + (0, 0, z))
    world((.10, .12, .13), .25)
    fogcard(p(7.5, 0, 2.3), (18, 14), 1., (.115, .125, .125, 1), 1, 1.0, .9)
    fogcard(p(5.5, .3, 2.0), (9, 8), .85, (.17, .20, .19, 1), 2, 1.2, 1.9)       # pale glow behind him
    fogcard(p(3.0, -1.2, .7), (8, 3.4), .55, (.10, .135, .12, 1), 3)
    fogcard(p(1.2, 1.3, .45), (6, 1.9), .45, (.07, .115, .09, 1), 4)
    fogcard(p(-1.5, -.6, .10), (6, 1.1), .42, (.06, .075, .068, 1), 5)
    light('AREA', p(-3.4, -2.6, 4.2), at, 420, (.92, .97, 1.), 1.2)               # cold key, high and to one side
    rims = [light('AREA', p(3.2, 2.2, 3.3), at, 520 * green, (.10, 1., .36), .9),
            light('AREA', p(3.4, -2.0, 2.4), at, 300 * green, (.16, 1., .45), .9)]
    for o in rims:
        o.light_linking.receiver_collection = him
    light('POINT', p(1.6, .3, 1.1), at, 30, (.10, 1., .36), .5)
    light('AREA', p(3.0, -.4, 5.0), at, 260, (.75, .88, 1.), 1.6)                 # hair light
    light('AREA', p(-4., 2.5, .8), at, 16, (.6, .75, .8), 2.)


def grade(src, dst):
    """contrast, vignette, faint grain and dust, like the key art"""
    from PIL import Image, ImageFilter
    im = Image.open(src).convert('RGB')
    a = np.asarray(im, F) / 255
    h, w = a.shape[:2]
    br = np.asarray(Image.fromarray((np.clip(a - .55, 0, 1) * 255 * 2.2).clip(0, 255).astype('u1')).filter(ImageFilter.GaussianBlur(w * .014)), F) / 255
    a = 1 - (1 - a) * (1 - .45 * br)                                            # bloom
    y, x = np.mgrid[:h, :w]
    a *= (1 - .55 * np.clip(np.hypot((x / w - .5) * 1.15, y / h - .47) - .28, 0, 1) ** 1.2 * 1.9)[..., None]
    g = np.random.default_rng(1).normal(0, .012, (h, w, 1))
    a = np.clip(a + g, 0, 1)
    Image.fromarray((a * 255).astype('u1')).save(dst)
