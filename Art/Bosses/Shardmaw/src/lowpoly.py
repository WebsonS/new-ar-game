"""Game mesh of the Shardmaw: drop buried faces, collapse every part to its budget, unwrap into one 2k atlas. -> /tmp/bl/shard/low/low.npz"""
import bpy, os, time
import numpy as np
import fast_simplification, xatlas
from beast import *
from look import add_mesh

VGF = .12
LOW = OUT + 'low/low.npz'
BUDGET = dict(head=7100, horns=900, jaw=2000, teeth=1450, teethj=1150, eyes=130, claws=1300, body=20900)
DENSITY = dict(head=1.75, horns=1.0, jaw=1.45, teeth=1.25, teethj=1.15, eyes=2.6, claws=1.2, body=.78)
sk = lambda P: HS * skull0(to_head(P))
jw = lambda P: HS * ploft(mir(to_jaw(to_head(P))), JAW)
BURIED = dict(head=lambda P: flesh(P) + .07, horns=lambda P: sk(P) + .015, teeth=lambda P: sk(P) + .012, teethj=lambda P: jw(P) + .012, eyes=None, jaw=lambda P: sk(P) + .06,
              claws=lambda P: flesh(P) + .02, body=lambda P: sk(P) + .06)


def compact(v, f):
    used, inv = np.unique(f, return_inverse=True)
    return v[used], inv.reshape(-1, 3)


if __name__ == '__main__':
    os.makedirs(OUT + 'low', exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    low = {}
    for n, b in BUDGET.items():
        t0 = time.time()
        z = np.load(OUT + n + '.npz')
        v, f = compact(z['v'].astype('f'), z['f'])
        if BURIED[n]:
            f = f[~(BURIED[n](F(v)) < 0)[f].all(1)]
            v, f = compact(v, f)
        v, f = fast_simplification.simplify(v, f, target_count=max(b * 5, 4000), agg=3)
        o = add_mesh(n, v, f)
        o.data.validate()
        g = o.vertex_groups.new(name='w')
        v = np.array([p.co[:] for p in o.data.vertices])
        soft = np.clip(1 - .5 * step(.30, .20, v[:, 2]) * (v[:, 1] < 1.1) * (np.hypot(v[:, 0] - 1.6, v[:, 1] - 1.9) > .7), .0, 1) if n == 'body' else np.ones(len(v))
        for i, w in enumerate(soft):
            g.add([i], float(w), 'REPLACE')
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        d = o.modifiers.new('d', 'DECIMATE')
        d.ratio, d.use_collapse_triangulate = min(1, b * .985 / len(o.data.polygons)), True
        if n == 'body':
            d.vertex_group, d.vertex_group_factor = 'w', VGF
        bpy.ops.object.modifier_apply(modifier='d')
        o.select_set(False)
        me = o.data
        v, f = np.empty(len(me.vertices) * 3, 'f'), np.empty(len(me.loops), 'i')
        me.vertices.foreach_get('co', v); me.loops.foreach_get('vertex_index', f)
        v, f = v.reshape(-1, 3), f.reshape(-1, 3)
        v[:, 2] = np.maximum(v[:, 2], 0)
        ar = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
        low[n] = compact(v, f[ar > 1e-9])
        c = low[n][0][low[n][1]].mean(1)
        print(n, len(low[n][1]), 'paw faces', int((c[:, 2] < .25).sum()) if n == 'body' else '', 'min z', low[n][0][:, 2].min().round(4), f'{time.time() - t0:.0f}s', flush=True)
    at, out = xatlas.Atlas(), {}
    for n in low:
        at.add_mesh(low[n][0] * DENSITY[n], low[n][1].astype('u4'))
    co, po = xatlas.ChartOptions(), xatlas.PackOptions()
    co.max_iterations, co.normal_deviation_weight, co.max_cost = 4, .35, 24.
    co.roundness_weight, co.straightness_weight, co.normal_seam_weight = 0., 0., .5
    po.resolution, po.padding, po.bilinear = 2048, 4, True
    for tpu in range(214, 120, -10):                                # the densest layout that still fits one page
        po.texels_per_unit = tpu
        at.generate(co, po)
        if at.atlas_count == 1:
            break
    print('atlas', at.width, at.height, 'pages', at.atlas_count, 'charts', at.chart_count, 'use', at.utilization)
    s = max(at.width, at.height)
    for i, n in enumerate(low):
        vm, f, uv = at[i]
        out[n + '/v'], out[n + '/f'], out[n + '/uv'] = low[n][0], vm[f], uv[f] * (at.width / s, at.height / s)
    print('triangles', sum(len(out[n + '/f']) for n in low))
    np.savez(LOW, **out)
