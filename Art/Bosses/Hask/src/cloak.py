"""Burial cloak, tabards and shroud strips: cloth simulation over the sculpt, then torn, wrinkled and thickened."""
import bpy, sys
import numpy as np
from sdf import *
from joints import *
from model import PARTS, save
from look import add_mesh

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
BODY = ['cuirass', 'plackart', 'pauldronL', 'pauldronR', 'vambraceL', 'vambraceR', 'legplateL', 'legplateR', 'tassets', 'sabatonL', 'sabatonR', 'trunk', 'cowl', 'gauntletL', 'gauntletR']


def body(P):
    d = np.full(len(P), 9, F)
    for n in BODY:
        lo, hi = F(PARTS[n][3]), F(PARTS[n][4])
        m = np.all((P > lo) & (P < hi), 1)
        if m.any():
            d[m] = np.minimum(d[m], PARTS[n][0](P[m]))
    return d - .010


v, f = mesh(body, (-1.1, -.6, -.02), (1.1, .5, 2.45), .028)
a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
if np.einsum('ij,ij->', a, np.cross(b, c)) < 0:
    f = f[:, ::-1]
col = add_mesh('body', v, f)
floor = add_mesh('floor', F([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)]), np.array([[0, 1, 2, 3]]))
for o in (col, floor):
    o.modifiers.new('c', 'COLLISION')
    o.collision.thickness_outer, o.collision.cloth_friction = .008, 12


def sheet(top, drop, nu, nv, flare, fold, back, seed):
    """grid hung from a curve; returns points (nu,nv,3)"""
    rng = np.random.default_rng(seed)
    C = spline([(*p, 0) for p in top], nu)[:, :3]
    u = np.linspace(1, -1, nu)[:, None]            # curves run from his left to his right
    w = np.linspace(0, 1, nv)[None]
    ph = rng.uniform(0, 6)
    X = C[:, None, 0] + u * flare * w ** .8 + (.035 * np.sin(w * 7 + seed) + .02 * np.sin(w * 15 + seed * 2)) * w ** .5 * (nu < 60)
    Y = C[:, None, 1] + back(u) * w ** .7 + fold * w ** .6 * np.sin(u * 11 + ph + np.sin(u * 5 + 1) * 1.6 + 1.3 * np.sin(w * 3 + u * 2)) * (1 + .5 * np.sin(u * 7 + 2))
    Z = C[:, None, 2] - drop * w
    return np.stack([X + 0 * w, Y, Z + 0 * u], -1)


SHEETS = {
    # name: grid, bone set
    'cloak': (sheet([(.37, .10, 2.16), (.27, .22, 2.18), (.12, .275, 2.19), (0, .285, 2.19), (-.12, .275, 2.17), (-.27, .22, 2.13), (-.37, .10, 2.09)], 2.13, 90, 90, .42, .085, lambda u: .34 - .40 * u ** 2, 1), 'cloak'),
    'tabardF': (sheet([(.11, -.150, 1.375), (0, -.170, 1.37), (-.11, -.150, 1.375)], .98, 30, 90, .04, .02, lambda u: -.10 + 0 * u, 2), 'tabardF'),
    'tabardB': (sheet([(.15, .215, 1.40), (0, .235, 1.40), (-.15, .215, 1.40)], .80, 36, 80, .05, .025, lambda u: .05 + 0 * u, 3), 'tabardB'),
    'skirtL': (sheet([(.13, -.13, 1.36), (.20, -.02, 1.36), (.18, .12, 1.36)], .80, 34, 70, .10, .02, lambda u: 0 * u, 5), 'skirtL'),
    'skirtR': (sheet([(-.13, -.13, 1.36), (-.20, -.02, 1.36), (-.18, .12, 1.36)], .72, 34, 70, .10, .02, lambda u: 0 * u, 9), 'skirtR'),
    'stripR': (sheet([(-.17, -.255, 2.02), (-.23, -.225, 2.03), (-.28, -.17, 2.03)], .66, 18, 90, -.02, .012, lambda u: -.10 + 0 * u, 4), 'chest'),
}
sims = {}
for n, (G, _) in SHEETS.items():
    nu, nv = G.shape[:2]
    i = np.arange(nu * nv).reshape(nu, nv)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    o = add_mesh(n, G.reshape(-1, 3), q)
    vg = o.vertex_groups.new(name='pin')
    vg.add(i.ravel().tolist(), .30 if n == 'cloak' else .03, 'REPLACE')          # soft goal keeps the drape broad
    vg.add(i[:, 0].tolist(), 1, 'REPLACE')
    vg.add(i[:, 1].tolist(), .6, 'REPLACE')
    m = o.modifiers.new('cloth', 'CLOTH')
    s = m.settings
    s.quality, s.mass, s.air_damping = 6, .35, 2
    s.tension_stiffness = s.compression_stiffness = 25
    s.shear_stiffness, s.bending_stiffness = 6, .6
    s.vertex_group_mass, s.pin_stiffness = 'pin', 40
    s.effector_weights.gravity = .5
    m.collision_settings.collision_quality, m.collision_settings.distance_min = 2, .006
    m.point_cache.frame_end = 45
    sims[n] = o
sc.frame_end = 45
for fr in range(1, 46):
    sc.frame_set(fr)
dg = bpy.context.evaluated_depsgraph_get()

from scipy.ndimage import zoom
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
for n, (G, bind) in SHEETS.items():
    nu, nv = G.shape[:2]
    e = sims[n].evaluated_get(dg).data
    co = np.empty(len(e.vertices) * 3, F)
    e.vertices.foreach_get('co', co)
    co = co.reshape(nu, nv, 3)
    np.save(f'/tmp/bl/w/{n}_sim.npy', co)
    k = 8 if n == 'cloak' else 5
    g = np.stack([zoom(co[..., i], k, order=3, mode='nearest') for i in range(3)], -1)
    U, V_ = g.shape[:2]
    uu, vv = np.meshgrid(np.linspace(-1, 1, U), np.linspace(0, 1, V_), indexing='ij')
    len_v = np.linalg.norm(np.diff(G[nu // 2], axis=0), axis=1).sum()
    wid = np.linalg.norm(np.diff(G[:, nv // 2], axis=0), axis=1).sum()
    S = F(np.stack([uu * wid / 2, vv * len_v, 0 * uu], -1).reshape(-1, 3))          # cloth space, metres
    sd = 300 + len(n)
    rag = .5 + .5 * noise(S, (6, 2.2, 1), 4, seed=sd)                                 # long vertical tatters
    hem = 1 - .30 * rag ** 1.5 - .06 * (.5 + .5 * noise(S, (38, 9, 1), 4, seed=sd + 1))
    vf = S[:, 1] / len_v
    cut = vf - hem
    sl = np.abs(noise(S + F(.04) * noise(S, 9, 3)[:, None], (4.2, .55, 1), 2, seed=sd + 2)) - .034 * step(.5, .95, vf) - .02 * step(.5, .8, vf) * noise(S, 30, 2)   # slits
    cut = np.maximum(cut, -sl)
    holes = noise(S, (13, 8, 1), 3, seed=sd + 3) - .66 + .22 * vf
    cut = np.maximum(cut, holes * .5)
    side = np.abs(uu.ravel()) - 1 + .05 * (1 + noise(S, (3, 9, 1), 3, seed=sd + 4))
    cut = np.maximum(cut, side) if n == 'cloak' else np.maximum(cut, side * .7)
    keep = (cut < 0)
    idx = np.arange(U * V_).reshape(U, V_)
    q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    q = q[keep[q].all(1)]
    t = np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    lab = connected_components(coo_matrix((np.ones(2 * len(t)), (np.r_[t[:, 0], t[:, 0]], np.r_[t[:, 1], t[:, 2]])), (U * V_,) * 2), False)[1]
    t = t[lab[t[:, 0]] == np.bincount(lab[t[:, 0]]).argmax()]                        # no floating scraps
    P = F(g.reshape(-1, 3))
    fn = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
    nr = np.stack([sum(np.bincount(t[:, i], fn[:, k2], len(P)) for i in range(3)) for k2 in range(3)], 1)
    nr = F(nr / (np.linalg.norm(nr, axis=1, keepdims=True) + 1e-12))
    Sw = S + F(.05) * np.stack([noise(S, 6, 2, seed=i) for i in (91, 92, 93)], 1)
    wr = .0075 * noise(Sw, (13, 6, 1), 4, ridged=True, seed=sd + 5) + .0022 * noise(S, (60, 40, 1), 3, ridged=True, seed=sd + 6)
    P = P + nr * wr[:, None]
    # two skins joined along every torn border
    ed = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    key = np.sort(ed, 1)
    _, inv, cnt = np.unique(key[:, 0] * len(P) + key[:, 1], return_inverse=True, return_counts=True)
    bd = ed[cnt[inv] == 1]
    m = len(P)
    allf = np.vstack([t, t[:, ::-1] + m, np.c_[bd[:, 1], bd[:, 0], bd[:, 0] + m], np.c_[bd[:, 1], bd[:, 0] + m, bd[:, 1] + m]])
    allv = np.vstack([P + nr * .0014, P - nr * .0014])
    np.savez(f'/tmp/bl/sheet_{n}.npz', v=P, f=t)
    fray = np.clip(1 + cut / .10, 0, 1)
    used = np.unique(allf)
    new = np.zeros(2 * m, int); new[used] = np.arange(len(used))
    save(n, F(allv[used]), new[allf], 'cloth', bind, hem=F(np.r_[fray, fray][used]), uv=F(np.vstack([np.c_[uu.ravel(), vv.ravel()]] * 2)[used]))
    print(n, len(allf) // 1000, 'k tris', P[t].min((0, 1)).round(2), P[t].max((0, 1)).round(2), flush=True)
