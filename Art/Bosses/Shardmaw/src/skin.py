"""Materials, loading, the cold fog stage and the cameras of the Shardmaw."""
import bpy, math, glob, os
import numpy as np
import kit
from kit import *
import look
from look import N, add_mesh, put_attr, normals, light, world, render
from stage import fogcard, sculpt, grade

GLOW = tuple(((c + .055) / 1.055) ** 2.4 for c in (0x7F / 255, 0xE3 / 255, 0xFF / 255))      # gate rank colour, swap here
DEEP = (GLOW[0] * .35, GLOW[1] * .55, GLOW[2])


def warped(n, k=.03):
    return n.node('ShaderNodeVectorMath', 0, {0: n.pos, 1: n.mul(n.node('ShaderNodeTexNoise', 1, {'Vector': n.pos, 'Scale': 13., 'Detail': 4.}), (k, k, k))}, operation='ADD')


def chisel(n):
    """height of small knapped facets, conchoidal ripples and grain"""
    v = lambda sc: n.node('ShaderNodeTexVoronoi', 0, {'Vector': warped(n), 'Scale': sc})
    return n.op('ADD', n.op('ADD', n.op('MULTIPLY', v(27.), .55), n.op('MULTIPLY', v(66.), .45)), n.op('ADD', n.noise(75, 9, .74), n.op('MULTIPLY', n.noise(15, 7, .7, .6, (1, 1, 3.)), .8)))


def rock_layers(n, lo, hi, dust=1.):
    c = n.mix(n.rng(n.noise(7, 8, .7), .32, .7), lo, hi)
    c = n.mix(n.rng(n.noise(3.2, 5, .6, 1.), .5, .72), c, tuple(x * .55 for x in lo))
    cav = n.rng(n.op('ADD', n.ao(.09), n.op('MULTIPLY', n.noise(20), .25)), 1.0, .42)
    c = n.mix(n.op('MULTIPLY', cav, .85), c, (.002, .002, .0025))
    e = n.op('MULTIPLY', n.rng(n.attr('curv1'), .0009, .0034), n.rng(n.noise(26, 6, .75), .38, .62))
    c = n.mix(n.op('MULTIPLY', e, .75), c, (.105, .108, .115))
    rough = n.mixf(n.noise(34, 6, .7), .50, .82)
    pol = n.op('MULTIPLY', n.rng(n.attr('curv1'), .0016, .0042), n.rng(n.noise(11, 4, .7, off=4.), .50, .60))     # fresh glassy chips
    rough = n.mixf(pol, rough, .24)
    cell = n.node('ShaderNodeSeparateColor', 0, {0: n.node('ShaderNodeTexVoronoi', 1, {'Vector': warped(n), 'Scale': 24.})})      # some knapped faces are glassier
    rough = n.mixf(n.op('MULTIPLY', n.rng(cell, .72, .80), n.rng(n.attr('curv2'), .0, .006)), rough, .30)
    up = n.node('ShaderNodeSeparateXYZ', 2, {0: n.attr('restn', 'Vector')})
    d = n.op('MULTIPLY', n.op('MULTIPLY', n.rng(up, .45, .95), n.rng(n.noise(8, 7, .72), .44, .66)), .42 * dust)
    return n.mix(d, c, (.075, .072, .068)), n.mixf(d, rough, .95)


def stonemat():
    n = N('stone')
    c, r = rock_layers(n, (.007, .007, .008), (.027, .027, .030))
    h = n.attr('hide')
    hc = n.mix(n.rng(n.noise(30, 6, .7), .35, .7), (.006, .005, .005), (.024, .020, .019))
    c, r = n.mix(h, c, n.mix(n.rng(n.ao(.05), .9, .35), hc, (.002, .002, .002))), n.mixf(h, r, .74)
    gm = n.attr('gem')
    c, r = n.mix(n.op('MULTIPLY', gm, .5), c, (.004, .0045, .006)), n.op('MULTIPLY', r, n.mixf(gm, 1., .58))
    g = n.attr('glow')
    c = n.mix(g, c, (.001, .002, .003))
    th = n.op('MULTIPLY', n.attr('throat'), n.rng(n.noise(16, 6, .7), .25, .7))
    wr = n.node('ShaderNodeTexVoronoi', 0, {'Vector': n.pos, 'Scale': 42.}, feature='DISTANCE_TO_EDGE')
    b = n.op('ADD', chisel(n), n.op('MULTIPLY', n.op('MULTIPLY', n.rng(wr, 0., .25), h), .6))
    hot = n.op('MULTIPLY', n.op('POWER', g, 2.), n.rng(n.noise(7, 4, .7), .30, .62))
    es = n.op('ADD', n.op('MULTIPLY', hot, 5.), n.op('MULTIPLY', th, 2.6))
    return n.finish(c, r, 0., b, .0034, n.mix(n.op('POWER', g, 3.), (*DEEP, 1), (*GLOW, 1)), es, Specular_IOR_Level=.42)


def glass(name, rough=(.26, .55), dust=.4):
    """horn, tooth, claw and crystal: blacker, tighter highlights, light seeps through thin tips"""
    n = N(name)
    c, r = rock_layers(n, (.004, .004, .005), (.018, .019, .022), dust)
    r = n.op('MULTIPLY', r, n.mixf(n.noise(12, 6, .7), rough[0] / .6, rough[1] / .6))
    t = n.attr('tip')
    c = n.mix(n.op('MULTIPLY', t, .7), c, (.075, .095, .105))
    b = chisel(n)
    return n.finish(c, r, 0., b, .0028, (*DEEP, 1), n.op('MULTIPLY', n.attr('root'), .6), Specular_IOR_Level=.55, Subsurface_Weight=n.op('MULTIPLY', t, .5), Subsurface_Radius=(.4, .8, 1.), Subsurface_Scale=.02)


def eyemat():
    n = N('eye')
    h = n.attr('hot')
    s = n.attr('slit')
    f = n.rng(n.noise(60, 4, .7, 0, (1, 1, .3)), .2, .8)                      # iris fibres
    k = n.op('MULTIPLY', s, n.mixf(f, .55, 1.))
    return n.finish((0, 0, 0), .15, 0., emit=n.mix(h, (*DEEP, 1), (*GLOW, 1)), es=n.op('MULTIPLY', n.mixf(h, .8, 9.), k))


def load(names=None):
    mats = dict(stone=stonemat(), glass=glass('glass'), horn=glass('horn', (.42, .75), .8), eye=eyemat())
    for p in sorted(glob.glob(OUT + '*.npz')):
        n = os.path.basename(p)[:-4]
        if n == 'block' or names and n not in names:
            continue
        z = np.load(p)
        o = add_mesh(n, z['v'], z['f'], mats[str(z['mat'])])
        put_attr(o.data, 'rest', z['v']); put_attr(o.data, 'restn', normals(z['v'], z['f']))
        put_attr(o.data, 'curv1', z['curv'][:, 0]); put_attr(o.data, 'curv2', z['curv'][:, 1])
        for k in z.files:
            if k not in ('v', 'f', 'curv', 'mat'):
                put_attr(o.data, k, z[k])


def cam(loc, at, vfov):
    c = look.camera(loc, at, 35)
    c.data.sensor_fit = 'VERTICAL'
    c.data.angle = math.radians(vfov)


def floor():
    n = N('floor')
    c = n.mix(n.rng(n.noise(4, 8, .7), .3, .7), (.010, .010, .011), (.040, .041, .044))
    c = n.mix(n.rng(n.ao(.12), .9, .4), c, (.003, .003, .003))
    m = n.finish(c, n.mixf(n.rng(n.noise(2.2, 7, .7), .38, .6), .22, .85), 0., n.op('ADD', n.noise(22, 9, .72), n.op('MULTIPLY', n.noise(4, 6, .6), 2.)), .016)

    def ground(P):
        q = P * F((1, 1, 0))
        w = warp(q, .05, 2.2, 8)
        r = np.linalg.norm(P[:, :2] - F((0, .1)), axis=1)
        slab = step(.030, .0, voro(w * F((1, 1, 0)) + F((0, 0, .5)), .95, 4)[:, 1]) * .030
        fine = step(.012, .0, voro(warp(q, .04, 5, 3) + F((0, 0, .3)), 2.6, 9)[:, 1]) * .012 * step(-.1, .3, noise(q, 1.1, 2, seed=6))
        up = .10 * np.maximum(noise(q, .8, 4, seed=3), 0) * step(2.2, 4.5, r)
        return P[:, 2] + slab + fine + .005 * (1 + noise(q, 5, 4)) - up
    sculpt('floor', ground, (-6, -4.2, -.12), (6, 6.5, .3), .02, m)
    rng = np.random.default_rng(7)
    rows = []
    for i in range(70):
        a, R = rng.uniform(0, 6.28), rng.uniform(1.9, 5.)
        s = rng.uniform(.025, .075) * (1 + .22 * R)
        rows.append((R * np.cos(a), R * np.sin(a) + .3, 0, *rng.normal(0, 1, 3), s, s * 2.2, 0))
    R_ = Shards(rows, 3)
    sculpt('rubble', lambda P: R_(P) + .5 * stone(P), (-5.6, -4, -.15), (5.6, 6, .6), .016, m)
    big = Shards([(-2.9, 3.4, -.3, -.12, .2, 1, .5, 2.3, .1), (3.2, 3.9, -.3, .22, .15, 1, .55, 2.9, .1), (-4.4, 5.2, -.3, .1, .1, 1, .7, 3.6, 0), (4.9, 5.6, -.3, -.15, .1, 1, .8, 3.3, 0), (2.1, 4.9, -.2, -.3, .1, 1, .35, 1.5, 0)], 8)
    sculpt('monoliths', lambda P: big(P) + .06 * noise(P, 3, 4) + 2 * stone(P), (-5.4, 2.4, -.1), (6, 6.5, 3.8), .03, m)


def stage(cam_, at, vfov, fog=1., key=1.):
    him = bpy.data.collections.new('him')
    for o in bpy.context.scene.collection.objects:
        him.objects.link(o)
    floor()
    cam(cam_, at, vfov)
    c = np.array(cam_, float); d = np.array(at, float) - c
    d[2] = 0
    d /= np.linalg.norm(d)
    r = np.array([d[1], -d[0], 0])
    L = np.linalg.norm(c[:2])                                    # distances from the beast's middle, along the view
    p = lambda dist, side, z: tuple(c * (1, 1, 0) + d * (L + dist) + r * side + (0, 0, z))
    world((.10, .125, .15), .30)
    fogcard(p(8.5, 0, 2.6), (24, 16), 1., (.085, .100, .115, 1), 1, 1.0, .9)
    fogcard(p(5.8, .2, 2.4), (11, 8), .85 * fog, (.260, .320, .360, 1), 2, 1.2, 1.9)
    fogcard(p(3.2, -1.6, .8), (8, 3.2), .50 * fog, (.080, .105, .125, 1), 3)
    fogcard(p(1.6, 1.8, .5), (6, 1.9), .40 * fog, (.060, .080, .095, 1), 4)
    fogcard(p(-3.0, -.9, .02), (4, .7), .30 * fog, (.045, .055, .062, 1), 5)
    light('AREA', p(-2.2, -3.6, 4.6), (0, -1, 1.4), 300 * key, (.90, .96, 1.), .7)
    rims = [light('AREA', p(3.0, 2.8, 3.6), (0, -.3, 1.6), 950, (.36, .74, 1.), .8),
            light('AREA', p(3.0, -2.8, 3.2), (0, -.3, 1.6), 700, (.42, .78, 1.), .8),
            light('AREA', p(.9, 4.0, 1.7), (.9, -.7, 1.), 300, (.40, .76, 1.), .8), light('AREA', p(1.2, -4.0, 1.2), (-.9, -.7, .9), 130, (.45, .78, 1.), .8),
            light('AREA', p(2.2, -.2, 5.4), (0, -.5, 1.8), 330, (.66, .87, 1.), 1.4)]
    for o in rims:
        o.light_linking.receiver_collection = him
    light('AREA', p(2.6, 0, 5.2), (0, 0, 0), 160, (.70, .85, 1.), 2.)
    light('AREA', p(-4.2, 3.2, .9), (0, -1, 1.), 60, (.55, .75, .9), 2.)
    face = light('SPOT', p(-3.9, -1.5, 3.3), (0, -1.75, 1.55), 260 * key, (.92, .97, 1.), .25)       # picks the skull out of the dark
    face.data.spot_size, face.data.spot_blend = math.radians(30), .9
    for m in bpy.data.materials:
        if m.name.startswith('fog'):
            next(x for x in m.node_tree.nodes if x.type == 'TEX_NOISE').inputs['Distortion'].default_value = .2


# camera, target, vertical fov ; the player's eye is 3.5 m in front of the face
SHOTS = dict(front=((0, -4.2, 1.6), (0, -1.5, 1.66), 34), player=((0, -5.05, 1.6), (0, 0, 1.6), 60), hero=((-2.7, -4.3, .75), (.10, -.35, 1.22), 42), face=((-.75, -3.6, 1.42), (0, -1.55, 1.66), 34),
             side=((-7.2, -.4, 1.5), (0, 0, 1.3), 30), back=((3.4, 5.2, 2.4), (.2, .3, 1.), 36), paw=((-1.5, -2.7, .7), (-.95, -.8, .35), 34), torso=((-3.0, -2.6, 2.3), (-.4, -.1, 1.5), 34))
