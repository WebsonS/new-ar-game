"""Bake the sculpt onto the game mesh. python bake.py part ... -> /tmp/bl/shard/low/bake_<part>.npz ; python bake.py join -> ../Textures/*.png"""
import bpy, os, sys, time
import numpy as np
from scipy.ndimage import distance_transform_edt, binary_erosion, grey_closing, gaussian_filter
from scipy.spatial import cKDTree
from PIL import Image
from skin import *

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Textures/')
RES = 2048
LOW = OUT + 'low/'


def rewire(m):
    """expose shader inputs as emission: {pass: socket}"""
    t = m.node_tree
    p = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')

    def src(name):
        i = p.inputs[name]
        if i.links:
            return i.links[0].from_socket
        r = t.nodes.new('ShaderNodeRGB' if i.type == 'RGBA' else 'ShaderNodeValue').outputs[0]
        r.default_value = i.default_value
        return r
    ao = t.nodes.new('ShaderNodeAmbientOcclusion')
    ao.inputs['Distance'].default_value, ao.samples = .35, 12
    c = t.nodes.new('ShaderNodeCombineColor')
    for i, s in enumerate((ao.outputs['AO'], src('Roughness'), src('Emission Strength'))):
        if i == 2:
            s = next(iter([t.nodes.new('ShaderNodeMath')]))
            s.operation = 'MULTIPLY'; s.inputs[1].default_value = .1
            t.links.new(src('Emission Strength'), s.inputs[0]); s = s.outputs[0]
        t.links.new(s, c.inputs[i])
    res = {}
    for k, s in dict(BaseColor=src('Base Color'), ORE=c.outputs[0]).items():
        em = t.nodes.new('ShaderNodeEmission')
        t.links.new(s, em.inputs[0])
        res[k] = em.outputs[0]
    res['Normal'] = p.outputs[0]
    return t, res, out.inputs[0]


def raster(uv, res):
    from PIL import ImageDraw
    im = Image.new('1', (res, res)); d = ImageDraw.Draw(im)
    for t in uv * res:
        d.polygon([(x - .5, res - y - .5) for x, y in t], fill=1)
    return np.asarray(im)[::-1]


def bake(n, z):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising = 6, False
    load([n])
    hi = bpy.data.objects[n]
    for m in BUD:                                                                  # neighbours only cast occlusion
        if m not in (n, 'eyes'):
            add_mesh('n_' + m, z[m + '/v'], z[m + '/f'])
    mat = bpy.data.materials.new('target'); mat.use_nodes = True
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage'); mat.node_tree.nodes.active = tex
    lo = add_mesh('low_' + n, z[n + '/v'], z[n + '/f'], mat)
    lo.data.uv_layers.new(name='UVMap').uv.foreach_set('vector', z[n + '/uv'].astype('f').ravel())
    hv = np.load(OUT + n + '.npz')['v']
    t, w = z[n + '/v'][z[n + '/f']], np.random.default_rng(0).dirichlet((1, 1, 1), (8, len(z[n + '/f'])))
    d = cKDTree(hv[::2]).query(np.einsum('kfi,fij->kfj', w, t).reshape(-1, 3), workers=4)[0]
    ext = float(np.clip(np.percentile(d, 99) * 1.25 + .001, .0025, .035))
    wires = {m.name: rewire(m) for m in bpy.data.materials if m.name != 'target' and m.users}
    for o in bpy.data.objects:
        o.select_set(o in (hi, lo))
    bpy.context.view_layer.objects.active = lo
    cov, res = raster(z[n + '/uv'], RES), {}
    for ps in ('BaseColor', 'Normal', 'ORE'):
        for t, socks, dst in wires.values():
            t.links.new(socks[ps], dst)
        im = bpy.data.images.new(ps, RES, RES, alpha=True, float_buffer=True, is_data=True)
        im.generated_color = (0, 0, 0, 0)
        tex.image = im
        bpy.ops.object.bake(type='NORMAL' if ps == 'Normal' else 'EMIT', use_selected_to_active=True, cage_extrusion=ext, max_ray_distance=ext * 2.4 + .002, margin=0, use_clear=False, normal_space='TANGENT')
        a = np.empty(RES * RES * 4, 'f'); im.pixels.foreach_get(a); a = a.reshape(RES, RES, 4)
        res[ps] = a.astype('f2')
        hit = a[..., 3] > .5
    np.savez_compressed(f'{LOW}bake_{n}.npz', cov=cov, **res)
    print(f'{n:8s} cage {ext * 1000:.1f} mm  miss {(binary_erosion(cov, iterations=2) & ~hit).sum() / max(1, cov.sum()):.3%}  {time.time() - t0:.0f}s', flush=True)


BUD = ('head', 'horns', 'jaw', 'teeth', 'teethj', 'eyes', 'claws', 'body')
srgb = lambda a: np.where(a < .0031308, a * 12.92, 1.055 * np.clip(a, 1e-9, 1) ** (1 / 2.4) - .055)


def join():
    os.makedirs(TEX, exist_ok=True)
    A, part = {}, 0
    for n in BUD:
        b = np.load(f'{LOW}bake_{n}.npz')
        for k in ('BaseColor', 'Normal', 'ORE'):
            a = b[k].astype('f')
            D = A.setdefault(k, np.zeros_like(a))
            hit = a[..., 3] > .5
            D[hit] = a[hit]
        if n in ('claws', 'teeth', 'teethj', 'horns'):
            part = np.maximum(part, hit * 1.)
    out = {}
    for k, im in A.items():
        bad = im[..., 3] < .5
        if k == 'Normal':
            bad |= im[..., 2] < .52                                                # facing away from the low poly: a wrong hit
        ij = distance_transform_edt(bad, return_distances=False, return_indices=True)
        out[k] = im[ij[0], ij[1], :3]
    q = out['Normal'] * 2 - 1
    nrm = q / (np.linalg.norm(q, axis=2, keepdims=True) + 1e-9) * .5 + .5
    curv = lambda r: np.gradient(gaussian_filter(q[..., 0], r), axis=1) + np.gradient(gaussian_filter(q[..., 1], r), axis=0)
    edge = np.clip(curv(1.) / .16 - .25, 0, 1) * .5 + np.clip(curv(3.) / .06 - .25, 0, 1) * .5
    edge *= distance_transform_edt(~bad) > 4                                         # no wear along the seams
    part = gaussian_filter(part, 1.)[..., None]
    b = out['BaseColor'] * (3.2 + 2.6 * part)                                         # dark charcoal, not black: the game has no bounce light
    b = b + edge[..., None] * (.10 + .10 * part) * np.array((.86, .97, 1.08))         # worn edges draw the plates, claws and teeth
    out['BaseColor'] = b / (1 + 1.6 * b)
    ore = out['ORE']
    e = ore[..., 2] * 10
    e = np.maximum(e, .8 * gaussian_filter(grey_closing(e, 5), .5))                 # joins the beads of the cracks into lines
    e = np.clip(e / 7, 0, 1) ** .48
    e[e < .14] = 0
    e = np.maximum(e, .3 * edge * part[..., 0])                                      # claw, horn and tooth edges glimmer
    glow = np.array((0x7F, 0xE3, 0xFF)) / 255
    im8 = lambda a, m: Image.fromarray((np.clip(a, 0, 1)[::-1] * 255 + .5).astype('u1')).save(f'{TEX}Shardmaw_{m}.png')
    ore[..., 1] = .55 + .40 * np.clip((ore[..., 1] - .30) / .60, 0, 1)                # never glossier than the game's light can take
    im8(srgb(out['BaseColor']), 'BaseColor'); im8(nrm, 'Normal'); im8(ore[..., 0], 'AO'); im8(ore[..., 1], 'Roughness'); im8(e, 'EmissionMask'); im8(e[..., None] * glow, 'Emission')
    print('base', srgb(out['BaseColor']).mean().round(3), 'rough', ore[..., 1].min(), ore[..., 1].mean(), 'emission lit', (e > .2).mean())


if __name__ == '__main__':
    if sys.argv[1] == 'join':
        join()
    else:
        z = np.load(LOW + 'low.npz')
        for n in sys.argv[1:]:
            bake(n, z)
