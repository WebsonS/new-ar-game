"""PBR materials for the high poly, part loading, and the fog and rim-light stage."""
import bpy, math, glob, os
import numpy as np
W = '/tmp/bl/w/'
GREEN = (.047, 1, .26, 1)            # #3DFF8A in linear light
BAKE = False                         # bake.py swaps the ray-traced AO for a stored one


class N:
    """tiny node-graph writer"""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name)
        s.m.use_nodes = True
        s.t = s.m.node_tree
        s.t.nodes.clear()
        s.pos = s.attr('rest', 'Vector')

    def node(s, kind, out=0, _in=None, **props):
        n = s.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (_in or {}).items():
            s.put(n.inputs[k], v)
        return n.outputs[out]

    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.t.links.new(v, sock)
        elif isinstance(v, tuple) and len(v) == 3 and sock.type == 'RGBA':
            sock.default_value = (*v, 1)
        else:
            sock.default_value = v

    def attr(s, name, out='Fac'):
        return s.node('ShaderNodeAttribute', out, attribute_name=name)

    def mul(s, v, k):
        return s.node('ShaderNodeVectorMath', 0, {0: v, 1: k}, operation='MULTIPLY')

    def noise(s, scale, detail=5, rough=.6, dist=0., stretch=None, off=0.):
        v = s.mul(s.pos, stretch) if stretch else s.pos
        if off:
            v = s.node('ShaderNodeVectorMath', 0, {0: v, 1: (off, off * .7, -off)}, operation='ADD')
        return s.node('ShaderNodeTexNoise', 0, {'Vector': v, 'Scale': float(scale), 'Detail': float(detail), 'Roughness': rough, 'Distortion': dist})

    def rng(s, v, a, b, c=0., d=1.):
        return s.node('ShaderNodeMapRange', 0, {0: v, 1: a, 2: b, 3: c, 4: d}, interpolation_type='SMOOTHSTEP')

    def op(s, o, a, b=0., clamp=False):
        return s.node('ShaderNodeMath', 0, {0: a, 1: b}, operation=o, use_clamp=clamp)

    def mix(s, f, a, b):
        n = s.t.nodes.new('ShaderNodeMix')
        n.data_type = 'RGBA'
        for i, v in ((0, f), (6, a), (7, b)):
            s.put(n.inputs[i], v)
        return n.outputs[2]

    def mixf(s, f, a, b):
        n = s.t.nodes.new('ShaderNodeMix')
        for i, v in ((0, f), (2, a), (3, b)):
            s.put(n.inputs[i], v)
        return n.outputs[0]

    def ao(s, d=.07):
        if BAKE:
            return s.attr('aov')
        return s.node('ShaderNodeAmbientOcclusion', 'AO', {'Distance': d}, samples=6)

    def finish(s, col, rough, metal=0., bump=None, bd=.002, emit=None, es=1., **pr):
        p = s.t.nodes.new('ShaderNodeBsdfPrincipled')
        s.put(p.inputs['Base Color'], col)
        s.put(p.inputs['Roughness'], rough)
        s.put(p.inputs['Metallic'], metal)
        if bump is not None:
            s.put(p.inputs['Normal'], s.node('ShaderNodeBump', 0, {'Height': bump, 'Distance': bd, 'Strength': 1.}))
        if emit is not None:
            s.put(p.inputs['Emission Color'], emit)
            s.put(p.inputs['Emission Strength'], es)
        for k, v in pr.items():
            s.put(p.inputs[k.replace('_', ' ')], v)
        s.node('ShaderNodeOutputMaterial', None, {'Surface': p.outputs[0]}) if False else s.t.links.new(p.outputs[0], s.t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
        return s.m


def dirtlayer(n, col, rough, metal, moss=.8):
    """splat grave dirt into cavities and moss onto what faces up"""
    cav = n.rng(n.op('ADD', n.ao(), n.op('MULTIPLY', n.noise(24), .35)), .95, .45)
    broad = n.rng(n.attr('curv2'), .0002, -.0022)
    d = n.op('MAXIMUM', n.op('MULTIPLY', cav, .85), n.op('MULTIPLY', broad, .75))
    col = n.mix(d, col, n.mix(n.noise(60), (.013, .010, .007), (.045, .034, .023)))
    rough = n.mixf(d, rough, .95)
    metal = n.mixf(d, metal, 0.)
    up = n.node('ShaderNodeSeparateXYZ', 2, {0: n.attr('restn', 'Vector')})
    m = n.op('MULTIPLY', n.op('MULTIPLY', n.rng(up, .25, .85), n.rng(n.noise(9, 6, .7), .53, .66)), moss)
    col = n.mix(m, col, n.mix(n.noise(140), (.010, .016, .006), (.045, .058, .020)))
    return col, n.mixf(m, rough, .97), n.mixf(m, metal, 0.)


def iron(name='iron', dark=1., aniso=0., bare=0.):
    n = N(name)
    big, fine = n.noise(6, 8, .65), n.noise(70, 6, .7)
    col = n.mix(n.rng(n.noise(15, 8, .7), .35, .7), (.012 * dark, .012 * dark, .014 * dark), (.050 * dark, .048 * dark, .050 * dark))
    metal, rough = .92, n.mixf(fine, .34, .66)
    # brushed or scratched streaks
    scr = n.rng(n.noise(26, 4, .75, 1.2, (1, 1, .06) if not bare else (.08, 1, 1), 3.), .60, .72)
    col = n.mix(n.op('MULTIPLY', scr, .40), col, (.20, .20, .21))
    # rust splat
    r = n.op('MULTIPLY', n.rng(n.op('ADD', big, n.op('MULTIPLY', fine, .35)), .70, .86), .9)
    col = n.mix(r, col, n.mix(n.noise(45, 6, .7), (.020, .008, .004), (.150, .052, .020)))
    metal, rough = n.mixf(r, metal, .15), n.mixf(r, rough, .90)
    col, rough, metal = dirtlayer(n, col, rough, metal, .8 if not bare else .35)
    # worn edges
    e = n.op('ADD', n.rng(n.attr('curv1'), .00045, .0013), n.op('MULTIPLY', n.rng(n.attr('curv2'), .0022, .0060), .5), True)
    e = n.op('MULTIPLY', e, n.rng(n.noise(32, 6, .75), .36, .60))
    col = n.mix(e, col, (.42, .41, .40))
    metal, rough = n.mixf(e, metal, 1.), n.mixf(e, rough, .27)
    if bare:                                             # ground cutting edge of the cleaver
        g = n.op('MULTIPLY', n.attr('edge'), n.rng(n.noise(18, 6, .7), .25, .55))
        col, metal, rough = n.mix(g, col, (.36, .36, .37)), n.mixf(g, metal, 1.), n.mixf(g, rough, .30)
    b = n.op('ADD', n.op('MULTIPLY', n.noise(180, 5, .7), .5), n.op('SUBTRACT', n.op('MULTIPLY', r, n.op('ADD', fine, .4)), n.op('MULTIPLY', scr, .35)))
    return n.finish(col, rough, metal, b, .0016, Anisotropic=aniso)


def flesh():
    n = N('flesh')
    c = n.mix(n.rng(n.noise(12, 7, .7), .35, .7), (.034, .018, .012), (.120, .066, .042))
    c = n.mix(n.rng(n.noise(30, 5, .7, 0, (1, 1, .15)), .52, .70), c, (.075, .020, .013))
    c = n.mix(n.rng(n.attr('curv1'), .0002, .0011), c, (.19, .115, .075))
    c = n.mix(n.rng(n.attr('curv2'), .0003, -.0030), c, (.008, .005, .004))
    c = n.mix(n.rng(n.ao(.05), .8, .3), c, (.006, .004, .003))
    b = n.op('ADD', n.noise(60, 6, .7, 0, (1, 1, .12)), n.op('MULTIPLY', n.noise(260, 3), .4))
    glow = n.op('MULTIPLY', n.attr('core'), .50)
    return n.finish(c, n.mixf(n.noise(40), .42, .72), 0., b, .0022, GREEN, glow,
                    Subsurface_Weight=.35, Subsurface_Radius=(.9, .35, .2), Subsurface_Scale=.012)


def bone():
    n = N('bone')
    c = n.mix(n.rng(n.noise(16, 8, .7), .3, .7), (.085, .062, .038), (.33, .275, .185))
    c = n.mix(n.rng(n.noise(34, 6, .8), .52, .68), c, (.030, .018, .010))
    c = n.mix(n.rng(n.attr('curv2'), .0008, -.0020), c, (.018, .012, .008))
    b = n.op('ADD', n.noise(110, 6, .8), n.op('MULTIPLY', n.noise(30, 4, .6, 0, (1, 1, 1)), .7))
    return n.finish(c, .62, 0., b, .0016, GREEN, n.op('MULTIPLY', n.attr('core'), .35), Subsurface_Weight=.2, Subsurface_Radius=(.8, .5, .3), Subsurface_Scale=.008)


def obsidian():
    n = N('obsidian')
    c = n.mix(n.rng(n.noise(9, 7, .7), .35, .7), (.005, .005, .006), (.022, .023, .026))
    e = n.op('MULTIPLY', n.rng(n.attr('curv1'), .0010, .0022), n.rng(n.noise(40, 5, .7), .35, .6))
    c = n.mix(e, c, (.17, .18, .18))
    rough = n.mixf(n.rng(n.noise(28, 8, .75), .35, .65), .20, .52)
    # hairline glowing cracks, only near the roots
    v = n.node('ShaderNodeTexVoronoi', 0, {'Vector': n.node('ShaderNodeVectorMath', 0, {0: n.pos, 1: n.mul(n.node('ShaderNodeTexNoise', 1, {'Vector': n.pos, 'Scale': 14.}), (.05, .05, .05))}, operation='ADD'), 'Scale': 13.}, feature='DISTANCE_TO_EDGE')
    cr = n.op('MULTIPLY', n.rng(v, .014, .002), n.op('MULTIPLY', n.attr('root'), n.rng(n.noise(8, 3), .46, .58)))
    b = n.op('ADD', n.noise(55, 7, .75), n.op('MULTIPLY', cr, -3.))
    return n.finish(c, rough, 0., b, .0022, GREEN, n.op('MULTIPLY', cr, 7.), Specular_IOR_Level=.75)


def cloth(name='cloth', lo=(.010, .0095, .010), hi=(.034, .031, .030)):
    n = N(name)
    c = n.mix(n.rng(n.noise(7, 8, .7), .3, .72), lo, hi)
    c = n.mix(n.rng(n.noise(20, 7, .75, .5), .55, .72), c, (.075, .058, .042))
    c = n.mix(n.rng(n.attr('hem'), .0, 1.), c, n.mix(n.noise(30, 6, .7), (.020, .015, .010), (.085, .065, .045)))
    c = n.mix(n.rng(n.attr('curv2'), .001, .005), c, (.085, .080, .074))
    c = n.mix(n.rng(n.attr('curv2'), .000, -.004), c, (.003, .003, .003))
    wv = n.node('ShaderNodeTexWave', 1, {'Vector': n.pos, 'Scale': 95., 'Distortion': 2.5, 'Detail': 2.}, bands_direction='Z')
    wh = n.node('ShaderNodeTexWave', 1, {'Vector': n.pos, 'Scale': 95., 'Distortion': 2.5, 'Detail': 2.}, bands_direction='DIAGONAL')
    b = n.op('ADD', n.op('MULTIPLY', n.op('ADD', wv, wh), .22), n.op('ADD', n.noise(90, 6, .75), n.op('MULTIPLY', n.noise(24, 5, .6, 0, (1, 1, .3)), 1.6)))
    return n.finish(c, .93, 0., b, .0026, Sheen_Weight=.25, Sheen_Roughness=.5)


def flat(name, col, emit=0.):
    n = N(name)
    return n.finish(col, .9, 0., emit=GREEN if emit else None, es=emit)


def eye():
    n = N('glow')
    return n.finish((0, 0, 0), .9, 0., emit=n.mix(n.attr('hot'), GREEN, (.45, 1, .62, 1)), es=n.mixf(n.attr('hot'), 1.2, 13.))


def ember():
    n = N('ember')
    f = n.rng(n.op('ADD', n.attr('curv2'), n.op('MULTIPLY', n.noise(26, 6, .7), .006)), .0005, .0062)
    return n.finish((.004, .012, .007), .4, 0., emit=n.mix(f, (.004, .30, .06, 1), (.35, 1, .55, 1)), es=n.mixf(f, .35, 3.0))


def materials():
    return dict(iron=iron(), metalbits=iron('metalbits', 2.2), blade=iron('blade', 1.5, .6, 1.), flesh=flesh(), bone=bone(), obsidian=obsidian(), cloth=cloth(),
                leather=cloth('leather', (.012, .007, .004), (.050, .028, .016)), void=flat('void', (.001, .001, .001)), glow=eye(), ember=ember())


def add_mesh(name, v, f, mat=None, coll=None):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', np.asarray(v, 'f').ravel())
    me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.astype('i').ravel())
    me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, f.shape[1], dtype='i'))
    me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    me.update()
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def put_attr(me, name, data):
    vec = data.ndim == 2
    a = me.attributes.new(name, 'FLOAT_VECTOR' if vec else 'FLOAT', 'POINT')
    a.data.foreach_set('vector' if vec else 'value', np.asarray(data, 'f').ravel())


def normals(v, f):
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n = np.stack([sum(np.bincount(f[:, i], fn[:, k], len(v)) for i in range(f.shape[1])) for k in range(3)], 1)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def masks(name, v):
    """vertex masks the shaders splat with"""
    from joints import HEAD_O, HEAD_R
    from model import CORE, ANT_BASE
    o = {}
    d = np.linalg.norm((v - CORE) * (1, 1, .8), axis=1)
    o['core'] = np.clip(1 - d / .20, 0, 1) ** 2.2 if name in ('ribs', 'trunk') else np.zeros(len(v))
    if name == 'antlers':
        q = (v - HEAD_O) @ HEAD_R
        o['root'] = np.clip(1.25 - np.min([np.linalg.norm(q - b, axis=1) for b in ANT_BASE], 0) / .20, 0, 1)
    if name == 'shoulder_shards':
        o['root'] = np.clip((2.10 - v[:, 2]) / .10, 0, 1)
    if name == 'eyes':
        q = (v - HEAD_O) @ HEAD_R
        o['hot'] = np.exp(-((np.abs(q[:, 0]) - .044) / .017) ** 2)
    if name == 'lychgate':
        o['edge'] = np.clip(1 - (v[:, 0] + .25) / .055, 0, 1) * (v[:, 2] > .3)
    return o


def load(names=None, pose=lambda name, bind, v: v):
    mats = materials()
    obs = {}
    for p in sorted(glob.glob(W + '*.npz')):
        n = os.path.basename(p)[:-4]
        if names and n not in names:
            continue
        z = np.load(p)
        v, f = z['v'], z['f']
        ob = add_mesh(n, pose(n, str(z['bind']), v), f, mats[str(z['mat'])])
        put_attr(ob.data, 'rest', v)
        put_attr(ob.data, 'restn', normals(v, f))
        for i in (0, 1):
            put_attr(ob.data, f'curv{i + 1}', z['curv'][:, i])
        for k, a in {**masks(n, v), **({'hem': z['hem']} if 'hem' in z else {})}.items():
            put_attr(ob.data, k, a)
        obs[n] = ob
    return obs


def light(kind, loc, at, power, col, size=1.):
    from mathutils import Vector
    d = bpy.data.lights.new('L', kind)
    d.energy, d.color = power, col
    if kind == 'AREA':
        d.size = size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new('L', d)
    o.location = loc
    o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def camera(loc, at, lens):
    from mathutils import Vector
    c = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    c.location, c.data.lens = loc, lens
    c.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(c)
    bpy.context.scene.camera = c
    return c


def world(col, s=1.):
    w = bpy.data.worlds.new('W')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (*col, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = s
    bpy.context.scene.world = w


def render(path, w, h, spp, engine='CYCLES'):
    s = bpy.context.scene
    s.render.engine = engine
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.filepath = path
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Medium High Contrast'
    if engine == 'CYCLES':
        c = s.cycles
        c.samples, c.use_denoising, c.denoiser = spp, True, 'OPENIMAGEDENOISE'
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 6, 2, 3, 24
        c.sample_clamp_indirect = 4
        s.render.use_persistent_data = True
    bpy.ops.render.render(write_still=True)
