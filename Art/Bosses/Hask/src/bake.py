"""Bake the sculpt onto the game mesh: BaseColor, Normal (OpenGL), ORM, Emission. python bake.py -> ../Textures/*.png"""
import bpy, os, time
import numpy as np
from scipy.ndimage import distance_transform_edt, binary_erosion
from scipy.spatial import cKDTree
from PIL import Image
from look import add_mesh, load, normals
from lowpoly import CLOTH
import rig

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Textures/')
EMAX = 4.                                    # Emission texture 1.0 = strength 4
TW = lambda v: v @ rig.WR.T + rig.WO        # weapon space to rest world


def low_object(z, n, mat=None):
    o = add_mesh('low_' + n, z[n + '/v'], z[n + '/f'], mat)
    o.data.uv_layers.new(name='UVMap').uv.foreach_set('vector', z[n + '/uv'].astype('f').ravel())
    return o


def rewire(m):
    """expose shader inputs as emission: returns {pass: socket}, output node"""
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
    ao.inputs['Distance'].default_value, ao.samples = .30, 12
    c = t.nodes.new('ShaderNodeCombineColor')
    for i, s in enumerate((ao.outputs['AO'], src('Roughness'), src('Metallic'))):
        t.links.new(s, c.inputs[i])
    e = t.nodes.new('ShaderNodeVectorMath'); e.operation = 'SCALE'
    if p.inputs['Emission Strength'].links or p.inputs['Emission Strength'].default_value > 0 and p.inputs['Emission Color'].links or m.name == 'glow':
        t.links.new(src('Emission Color'), e.inputs[0]); t.links.new(src('Emission Strength'), e.inputs['Scale'])
    else:
        e.inputs['Scale'].default_value = 0
    res = {}
    for k, s in dict(BaseColor=src('Base Color'), ORM=c.outputs[0], Emission=e.outputs[0]).items():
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


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a < .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


if __name__ == '__main__':
    z = np.load('/tmp/bl/low.npz')
    names = [k[:-2] for k in z if k[-2:] == '/v']
    imgs = {}
    for atlas, group, res in (('Hask', [n for n in names if n != 'lychgate'], 2048), ('Lychgate', ['lychgate'], 1024)):
        for n in group:
            t0 = time.time()
            bpy.ops.wm.read_factory_settings(use_empty=True)
            sc = bpy.context.scene
            sc.render.engine = 'CYCLES'
            sc.cycles.samples, sc.cycles.use_denoising = 6, False
            hi = load([n] + (['rivets'] if n in ('cuirass', 'helm') else []))
            if n not in CLOTH and n != 'lychgate':                                      # neighbours only cast occlusion
                for m in names:
                    if m not in CLOTH and m not in (n, 'lychgate', 'ember', 'eyes'):
                        add_mesh('n_' + m, z[m + '/v'], z[m + '/f'])
            mat = bpy.data.materials.new('target'); mat.use_nodes = True
            tex = mat.node_tree.nodes.new('ShaderNodeTexImage'); mat.node_tree.nodes.active = tex
            lo = low_object(z, n, mat)
            hv = np.empty(len(hi[n].data.vertices) * 3, 'f'); hi[n].data.vertices.foreach_get('co', hv)
            t, w = z[n + '/v'][z[n + '/f']], np.random.default_rng(0).dirichlet((1, 1, 1), (8, len(z[n + '/f'])))
            d = cKDTree(hv.reshape(-1, 3)).query(np.einsum('kfi,fij->kfj', w, t).reshape(-1, 3), workers=4)[0]
            ext = float(np.clip(np.percentile(d, 99.5) * 1.25 + .001, .0025, .022))
            wires = {m.name: rewire(m) for m in bpy.data.materials if m.name != 'target' and m.users}
            for o in bpy.data.objects:
                o.select_set(o in hi.values() or o == lo)
            bpy.context.view_layer.objects.active = lo
            cov = raster(z[n + '/uv'], res)
            for ps in ('BaseColor', 'Normal', 'ORM', 'Emission'):
                for t, socks, dst in wires.values():
                    t.links.new(socks[ps], dst)
                im = bpy.data.images.new(ps, res, res, alpha=True, float_buffer=True, is_data=True)
                im.generated_color = (0, 0, 0, 0)
                tex.image = im
                bpy.ops.object.bake(type='NORMAL' if ps == 'Normal' else 'EMIT', use_selected_to_active=True, cage_extrusion=ext, max_ray_distance=ext * 2.4 + .002,
                                    margin=0, use_clear=False, normal_space='TANGENT')
                a = np.empty(res * res * 4, 'f'); im.pixels.foreach_get(a); a = a.reshape(res, res, 4)
                A = imgs.setdefault((atlas, ps), np.zeros((res, res, 4), 'f'))
                hit = a[..., 3] > .5
                A[hit] = a[hit]
            C = imgs.setdefault((atlas, 'cov'), np.zeros((res, res), bool)); C |= cov
            print(f'{n:16s} cage {ext * 1000:.1f} mm  miss inside islands {(binary_erosion(cov, iterations=2) & ~hit).sum() / max(1, cov.sum()):.3%}  {time.time() - t0:.0f}s', flush=True)
    np.savez('/tmp/bl/bake.npz', **{f'{a}_{p}': i for (a, p), i in imgs.items()})
    for (a, p), im in imgs.items():
        if p == 'cov':
            continue
        bad = im[..., 3] < .5
        if p == 'Normal':
            bad |= im[..., 2] < .52                                                    # facing away from the low poly: a wrong hit
        ij = distance_transform_edt(bad, return_distances=False, return_indices=True)
        c = im[ij[0], ij[1], :3]
        if p == 'Normal':
            q = c * 2 - 1
            c = q / (np.linalg.norm(q, axis=2, keepdims=True) + 1e-9) * .5 + .5
        c = srgb(c / EMAX if p == 'Emission' else c) if p in ('BaseColor', 'Emission') else np.clip(c, 0, 1)
        Image.fromarray((c[::-1] * 255 + .5).astype('u1')).save(f'{OUT}{a}_{p}.png')
