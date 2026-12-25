"""Decimate every part to its triangle budget, unwrap, pack one 2k atlas for Hask and one 1k for Lychgate. -> /tmp/bl/low.blend"""
import bpy
import numpy as np
from scipy.spatial import cKDTree
from look import W, add_mesh, put_attr
import rig

K = .735
BUDGET = dict(helm=3300, skullvoid=100, jaw=350, eyes=120, antlers=3500, shoulder_shards=700, cowl=1500, cuirass=2700, plackart=900, ribs=2700, trunk=2500, ember=350,
              armfleshL=450, armfleshR=450, legfleshL=400, legfleshR=400, pauldronL=1900, pauldronR=1150, vambraceL=1350, vambraceR=1350, gauntletL=2100, gauntletR=2100,
              legplateL=1800, legplateR=1800, sabatonL=950, sabatonR=950, waistwrap=450, belt=450, tassets=1400, keys=900, lychgate=3000,
              cloak=1700, tabardF=300, tabardB=300, skirtL=230, skirtR=230, stripR=150)                    # cloth is counted once and then doubled
CLOTH = ('cloak', 'tabardF', 'tabardB', 'skirtL', 'skirtR', 'stripR')
DENSITY = dict(helm=1.7, jaw=1.2, eyes=.8, cuirass=1.25, ribs=1.05, trunk=.85, cloak=.62, tabardB=.6, skirtL=.6, skirtR=.6, legfleshL=.55, legfleshR=.55, skullvoid=.1, lychgate=1.)

if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obs, total = {}, 0
    for n, b in BUDGET.items():
        z = np.load(W + n + '.npz')
        src = np.load(f'/tmp/bl/sheet_{n}.npz') if n in CLOTH else z
        v, f = src['v'], src['f']
        used = np.unique(f)
        m = np.zeros(len(v), int); m[used] = np.arange(len(used))
        o = add_mesh(n, v[used], m[f])
        bpy.context.view_layer.objects.active = o
        for p in bpy.data.objects:
            p.select_set(p == o)
        for tgt in ([b * K * 12, b * K] if len(f) > b * 30 else [b * K]):
            d = o.modifiers.new('d', 'DECIMATE')
            d.ratio = min(1, tgt / len(o.data.polygons))
            d.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier='d')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.delete_loose()
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.13, island_margin=0, area_weight=.3, scale_to_bounds=False)
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode='OBJECT')
        # real-world texel density times the wish list
        me = o.data
        uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].uv.foreach_get('vector', uv)
        uv = uv.reshape(-1, 3, 2)
        co = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        li = np.empty(len(me.loops), 'i'); me.loops.foreach_get('vertex_index', li); t = co[li.reshape(-1, 3)]
        e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        ua, a3 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum(), np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()
        uv = uv * np.sqrt(a3 / ua) * DENSITY.get(n, .9) * .25
        me.uv_layers[0].uv.foreach_set('vector', uv.astype('f').ravel())
        total += len(me.polygons) * (2 if n in CLOTH else 1)
        obs[n] = o
        print(n, len(me.polygons), flush=True)
    print('total', total)
    for group in ([n for n in obs if n != 'lychgate'], ['lychgate']):
        for p in bpy.data.objects:
            p.select_set(p.name in group)
        bpy.context.view_layer.objects.active = obs[group[0]]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=.0022, shape_method='CONCAVE')
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.wm.save_as_mainfile(filepath='/tmp/bl/low.blend')
