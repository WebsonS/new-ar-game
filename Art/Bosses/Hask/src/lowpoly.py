"""Game mesh: cull what can never be seen, collapse every part to its triangle budget, unwrap and pack (2k Hask, 1k Lychgate). -> /tmp/bl/low.npz"""
import bpy, time
import numpy as np
import fast_simplification, xatlas
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree
from look import W, add_mesh

BUDGET = dict(helm=3000, skullvoid=60, jaw=350, eyes=110, antlers=2950, shoulder_shards=650, cowl=1300, cuirass=2500, plackart=700, ribs=2200, trunk=1200, ember=250,
              armfleshL=420, armfleshR=420, legfleshL=360, legfleshR=360, pauldronL=1700, pauldronR=1000, vambraceL=1150, vambraceR=1150, gauntletL=1900, gauntletR=1900,
              legplateL=1550, legplateR=1550, sabatonL=850, sabatonR=850, waistwrap=300, belt=400, tassets=1200, keys=600, lychgate=2800,
              cloak=1720, tabardF=230, tabardB=230, skirtL=170, skirtR=170, stripR=130)               # cloth is built once, then given a back side
CLOTH = ('cloak', 'tabardF', 'tabardB', 'skirtL', 'skirtR', 'stripR')
DENSITY = dict(helm=1.8, jaw=1.2, eyes=1.2, cuirass=1.3, ribs=1.05, trunk=.8, cloak=.62, tabardB=.6, skirtL=.6, skirtR=.6, legfleshL=.6, legfleshR=.6, skullvoid=.1, antlers=.85)
GROUPS = [('helm', 'skullvoid', 'jaw', 'eyes'), ('trunk', 'ribs', 'cuirass', 'plackart', 'waistwrap', 'belt', 'ember'), ('pauldronL',), ('pauldronR', 'shoulder_shards'),
          *[(f'vambrace{s}', f'armflesh{s}', f'gauntlet{s}') for s in 'LR'], *[(f'legplate{s}', f'legflesh{s}', f'sabaton{s}') for s in 'LR'], ('tassets',)]     # move almost rigidly together


def seen(v, f, trees, n=48):
    """faces from which at least one ray escapes, grown by two rings"""
    k = np.arange(n) + .5
    ph, z = k * 2.39996, 1 - 2 * k / n
    D = np.stack([np.cos(ph) * np.sqrt(1 - z * z), np.sin(ph) * np.sqrt(1 - z * z), z], 1)
    t = v[f]
    c = t.mean(1)
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    ok = np.zeros(len(f), bool)
    for i in range(len(f)):
        o = c[i] + fn[i] * .0012
        for d in D[D @ fn[i] > .08]:
            if all(T.ray_cast(o, d, 1.2)[0] is None for T in trees):
                ok[i] = True
                break
    for _ in range(2):
        vv = np.zeros(len(v), bool)
        vv[f[ok]] = True
        ok = vv[f].any(1)
    return ok


def compact(v, f):
    used, inv = np.unique(f, return_inverse=True)
    return v[used], inv.reshape(-1, 3)


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mid = {}
    for n, b in BUDGET.items():
        z = np.load(f'/tmp/bl/sheet_{n}.npz' if n in CLOTH else W + n + '.npz')
        v, f = compact(z['v'].astype('f'), z['f'])
        mid[n] = fast_simplification.simplify(v, f, target_count=60000 if n in CLOTH else max(b * 4, 2500), agg=2 if n in CLOTH else 4)      # cloth keeps its torn hem
    for g in GROUPS:
        T = {n: BVHTree.FromPolygons(mid[n][0].tolist(), mid[n][1].tolist()) for n in g}
        for n in g:
            if n != 'eyes':
                k = seen(*mid[n], list(T.values()))
                print(n, 'visible', k.mean().round(2), flush=True)
                mid[n] = compact(mid[n][0], mid[n][1][k])
    low = {}
    for n, b in BUDGET.items():
        o = add_mesh(n, *mid[n])
        o.data.validate()                                          # duplicate faces hang the decimator
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        d = o.modifiers.new('d', 'DECIMATE')
        b *= .832
        d.ratio, d.use_collapse_triangulate = min(1, b / len(o.data.polygons)), True
        bpy.ops.object.modifier_apply(modifier='d')
        o.select_set(False)
        me = o.data
        v, f = np.empty(len(me.vertices) * 3, 'f'), np.empty(len(me.loops), 'i')
        me.vertices.foreach_get('co', v); me.loops.foreach_get('vertex_index', f)
        v, f = v.reshape(-1, 3), f.reshape(-1, 3)
        ar = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
        low[n] = compact(v, f[ar > 1e-9])
    out = {}
    for group, res in (([n for n in low if n != 'lychgate'], 2048), (['lychgate'], 1024)):
        at = xatlas.Atlas()
        for n in group:
            at.add_mesh(low[n][0] * DENSITY.get(n, .9), low[n][1].astype('u4'))
        co, po = xatlas.ChartOptions(), xatlas.PackOptions()
        co.max_iterations, co.normal_deviation_weight, co.max_cost = 4, .7, 12.
        co.roundness_weight, co.straightness_weight, co.normal_seam_weight = 0., 0., .5
        po.resolution, po.padding, po.bilinear, po.bruteForce = res, 5, True, res < 2048
        at.generate(co, po)
        print('atlas', at.width, at.height, 'pages', at.atlas_count, 'charts', at.chart_count, 'use', at.utilization)
        for i, n in enumerate(group):
            vm, f, uv = at[i]
            v = low[n][0]
            out[n + '/v'], out[n + '/f'], out[n + '/uv'] = v, vm[f], uv[f] * (at.width / max(at.width, at.height), at.height / max(at.width, at.height))
    tot = {n: len(out[n + '/f']) * (2 if n in CLOTH else 1) for n in low}
    print('triangles', sum(tot.values()), tot)
    np.savez('/tmp/bl/low.npz', **out)
