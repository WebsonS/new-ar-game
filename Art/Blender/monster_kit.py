"""Procedural sculpting kit for MONARK X monsters (headless Blender, bpy 5 + numpy + scipy + scikit-image).

SDF field -> sparse marching cubes -> brush strokes / noise displacement -> vertex painting
-> Cycles render, or decimate + UV + bake + FBX for Unity. 1 unit = 1 m, Z up, monsters face -Y.
"""
import os
for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"): os.environ.setdefault(_k, "1")      # worker processes do the parallel work
import multiprocessing as mp
import numpy as np
from scipy.spatial import cKDTree
from scipy import sparse

F32 = np.float32
A = lambda *v: np.array(v, F32)
norm = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
sstep = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
mix = lambda a, b, t: a + (b - a) * (t[..., None] if np.ndim(t) else t)
srgb = lambda *c: (np.array(c) / 255.0) ** 2.2


def axes(z, y=(0, 1, 0)):
    """Rotation whose columns are X, Y, Z; Z exact, Y as near as possible to y."""
    z = norm(A(*z)); x = norm(np.cross(A(*y), z)); return np.stack([x, np.cross(z, x), z], 1).astype(F32)


def euler(x=0, y=0, z=0):
    cx, sx, cy, sy, cz, sz = [g(np.radians(a)) for a in (x, y, z) for g in (np.cos, np.sin)]
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])).astype(F32)


# ---------------------------------------------------------------- SDF primitives
def pmap(fn, jobs):
    """Fork-based parallel map, so closures work."""
    global _job
    _job = fn
    with mp.get_context('fork').Pool(4) as p: return p.map(_run, jobs, chunksize=1)


def _run(j): return _job(j)


def ell(c, r, R=None):
    c, r = A(*c), A(*r)
    def f(p):
        q = p - c
        if R is not None: q = q @ R
        a = np.linalg.norm(q / r, axis=-1); b = np.linalg.norm(q / (r * r), axis=-1)
        return a * (a - 1) / np.maximum(b, 1e-6)
    return f


def spline(pts, n=5, closed=False):
    """Catmull-Rom through rows of pts (any width, so radii can ride along)."""
    P = np.asarray(pts, float)
    P = np.vstack([P[-1], P, P[:2]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    seg = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
           for a, b, c, d in zip(P, P[1:], P[2:], P[3:])]
    return np.vstack(seg + [P[-2]])


def tube(pts, rad, n=4, closed=False, squash=None):
    """Swept round tube with a varying radius. squash=(axis, factor) flattens it along an axis."""
    rad = np.broadcast_to(rad, len(pts))
    S = spline(np.column_stack([pts, rad]), n, closed).astype(F32); S[:, 3] = np.maximum(S[:, 3], 1e-4)
    T = None
    if squash is not None:
        a = norm(A(*squash[0])); T = (np.eye(3) + (1 / squash[1] - 1) * np.outer(a, a)).astype(F32)
        S[:, :3] = S[:, :3] @ T
    def f(p):
        q = p if T is None else p @ T
        out = np.full(p.shape[:-1], 1e3, F32)
        for a, b in zip(S, S[1:]):
            ba = b[:3] - a[:3]; pa = q - a[:3]
            t = np.clip(pa @ ba / max(ba @ ba, 1e-9), 0, 1)
            d = np.sqrt(np.maximum(((pa - t[..., None] * ba) ** 2).sum(-1), 0)) - (a[3] + (b[3] - a[3]) * t)
            np.minimum(out, d, out)
        return out if T is None else out * min(squash[1], 1)
    return f


def shard(base, tip, r, seed, sides=6):
    """Broken crystal: irregular planes round an axis plus slanted breaks at the tip."""
    g = np.random.default_rng(seed); base, tip = A(*base), A(*tip); L = np.linalg.norm(tip - base); R = axes(tip - base, (.3, .9, .1))
    an = (np.arange(sides) + g.uniform(-.3, .3, sides)) * 2 * np.pi / sides
    N = np.column_stack([np.cos(an), np.sin(an), g.uniform(.45, 1.0, sides) * r / L]); D = r * g.uniform(.65, 1.1, sides)
    an = g.uniform(0, 6.28) + np.array([0, 2.3, 4.2]); s = g.uniform(.7, 2.2, 3)
    N = np.vstack([N, np.column_stack([np.cos(an) * s, np.sin(an) * s, np.ones(3)])]); N = norm(N)
    D = np.append(D, N[-3:, 2] * L).astype(F32); N = N.astype(F32)
    return lambda p: ((p - base) @ R @ N.T - D).max(-1)


def frustum(a, b, ra, rb):
    """Capped cone from a to b, with sharp rims."""
    a, b = A(*a), A(*b); L = np.linalg.norm(b - a); z = (b - a) / L
    def f(p):
        h = (p - a) @ z; r = np.linalg.norm((p - a) - h[..., None] * z, axis=-1)
        return np.maximum((r - ra - (rb - ra) * np.clip(h / L, 0, 1)) * .8, np.maximum(-h, h - L))
    return f


def polygon2d(P):
    P = np.asarray(P, F32); P = P[np.linalg.norm(P - np.roll(P, -1, 0), axis=1) > 1e-6]
    def f(u, v):
        d = np.full(u.shape, 1e6, F32); s = np.ones(u.shape, F32)
        for a, b in zip(P, np.roll(P, 1, 0)):
            e = b - a; wx, wy = u - a[0], v - a[1]
            t = np.clip((wx * e[0] + wy * e[1]) / (e @ e), 0, 1)
            np.minimum(d, (wx - e[0] * t) ** 2 + (wy - e[1] * t) ** 2, d)
            c = np.stack([v >= a[1], v < b[1], e[0] * wy > e[1] * wx])
            s[c.all(0) | (~c).all(0)] *= -1
        return s * np.sqrt(d)
    return f


class Field:
    """Ordered list of smooth union (+1), subtraction (-1) and intersection (0) operations."""
    def __init__(s): s.ops = []; s.frame()
    def frame(s, o=(0, 0, 0), R=np.eye(3), scale=1.0, mirror=False):
        s.fr = (A(*o), np.asarray(R, F32), F32(scale), mirror); return s
    def op(s, fn, k=.01, mode=1): s.ops.append((fn, float(k * s.fr[2]), mode, s.fr))
    def add(s, fn, k=.01): s.op(fn, k, 1)
    def sub(s, fn, k=.01): s.op(fn, k, -1)
    def clip(s, fn, k=.01): s.op(fn, k, 0)
    def world(s, q): o, R, k, _ = s.fr; return np.asarray(q, F32) * k @ R.T + o

    @staticmethod
    def _call(fn, fr, P):
        o, R, k, m = fr; q = (P - o) @ R / k
        if m: q[..., 0] = np.abs(q[..., 0])
        return (fn(q) * k).astype(F32)

    @staticmethod
    def _blend(a, b, k, mode):
        if mode < 1: a, b = -a, (b if mode < 0 else -b)
        h = np.maximum(k - np.abs(a - b), 0) / k; d = np.minimum(a, b) - h * h * k * .25
        return d if mode == 1 else -d

    def __call__(s, P, cell=None, C=None, r=None):
        """Distances at P. Points are grouped in cells, and an operation is skipped where it cannot matter."""
        P = np.asarray(P, F32)
        if cell is None:
            z = .024; key = np.floor(P / z).astype(np.int64)
            u, cell = np.unique(key @ np.array([1, 1 << 20, 1 << 40]), return_inverse=True)
            C = np.zeros((len(u), 3), F32); C[cell] = (key + .5) * z; r = z * .87
        c = np.full(len(C), 1e3, F32); v = np.full(len(P), 1e3, F32)
        for fn, k, mode, fr in s.ops:
            fc = s._call(fn, fr, C); m = 2.6 * r + k
            act = (fc - c < m) if mode == 1 else (-fc - c > -m) if mode < 0 else (fc - c > -m)
            c = s._blend(c, fc, k, mode)
            if not act.any(): continue
            i = np.flatnonzero(act[cell])
            v[i] = s._blend(v[i], s._call(fn, fr, P[i]), k, mode)
        return v

    def many(s, P):
        """Parallel evaluation of a large point set, sorted so that chunks are spatially compact."""
        P = np.asarray(P, F32); o = np.argsort((np.floor(P / .05).astype(np.int64) + 50) @ np.array([1, 200, 40000])); v = np.empty(len(P), F32)
        v[o] = np.concatenate(pmap(lambda i: s(P[i]), np.array_split(o, max(len(P) // 60000, 1)))); return v

    def raycast(s, o, d, n=70):
        o = np.atleast_2d(np.asarray(o, F32)); d = norm(np.atleast_2d(np.asarray(d, F32))); t = np.zeros(len(o), F32)
        for _ in range(n): t += s(o + d * t[:, None]) * .7
        return o + d * t[:, None]

    def mesh(s, lo, hi, h, B=8):
        """Sparse marching cubes with voxel size h; neighbouring blocks are welded by shared grid edges."""
        from skimage.measure import marching_cubes
        lo = A(*lo); w = h * B; n = np.ceil((A(*hi) - lo) / w / 4).astype(int)
        I = np.stack(np.meshgrid(*map(np.arange, n), indexing='ij'), -1).reshape(-1, 3)
        I = I[np.abs(s.many(lo + (I + .5) * w * 4)) < w * 4 * 1.3]
        sub = np.stack(np.meshgrid(*[np.arange(4)] * 3, indexing='ij'), -1).reshape(-1, 3)
        I = (I[:, None] * 4 + sub).reshape(-1, 3); C = lo + (I + .5).astype(F32) * w
        keep = np.abs(s.many(C)) < w * 1.3; I, C = I[keep], C[keep]
        g = np.stack(np.meshgrid(*[np.arange(B + 1)] * 3, indexing='ij'), -1).reshape(-1, 3)
        def work(j):
            i = I[j:j + 400]; P = lo + ((i[:, None] * B + g) * h).reshape(-1, 3).astype(F32); Vs, Fs, n0 = [], [], 0
            D = s(P, np.repeat(np.arange(len(i)), len(g)), C[j:j + 400], w * .87).reshape(len(i), B + 1, B + 1, B + 1)
            D[np.abs(D) < 1e-7] = 1e-7
            for b, d in zip(i, D):
                if d.min() < 0 < d.max():
                    v, f, _, _ = marching_cubes(d, 0, gradient_direction='ascent', allow_degenerate=False)
                    Vs.append(v + b * B); Fs.append(f + n0); n0 += len(v)
            return (np.vstack(Vs), np.vstack(Fs)) if Vs else (np.zeros((0, 3)), np.zeros((0, 3), int))
        R = pmap(work, range(0, len(I), 400)); off = np.cumsum([0] + [len(r[0]) for r in R])
        Vs = [r[0] for r in R]; Fs = [r[1] + o for r, o in zip(R, off)]
        V = np.vstack(Vs); F = np.vstack(Fs); rn = np.round(V); ax = np.abs(V - rn).argmax(1)
        key = rn.astype(np.int64); q = np.arange(len(V)); key[q, ax] = np.floor(V[q, ax])
        _, first, inv = np.unique(key @ np.array([4, 1 << 20, 1 << 40]) + ax, return_index=True, return_inverse=True)
        F = inv[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        return Sculpt((lo + V[first] * h).astype(F32), F.astype(np.int32))


# ---------------------------------------------------------------- noise
_g = np.random.default_rng(7); _perm = np.tile(_g.permutation(256), 3); _grad = norm(_g.normal(size=(256, 3))).astype(F32)


def noise(P, scale=1.0, octaves=1):
    out = 0
    for o in range(octaves):
        p = np.asarray(P, F32) * scale * 2**o + 31.7 * o; i = np.floor(p).astype(int); f = p - i; i &= 255
        u = f * f * f * (f * (f * 6 - 15) + 10); n = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    h = _perm[_perm[_perm[i[:, 0] + dx] + i[:, 1] + dy] + i[:, 2] + dz]
                    w = np.prod(np.where([dx, dy, dz], u, 1 - u), axis=1)
                    n = n + w * (_grad[h] * (f - A(dx, dy, dz))).sum(1)
        out = out + n * 1.6 / 2**o
    return out


def voronoi(P, size, seed=0, stretch=(1, 1, 1)):
    """F1, F2 (in metres) and a compact cell index, for jittered hashed cells."""
    p = (np.asarray(P, F32) * A(*stretch) / size); i = np.floor(p).astype(np.int64); d1 = np.full(len(p), 9., F32); d2 = d1.copy(); cid = np.zeros(len(p), np.int64)
    for o in np.stack(np.meshgrid(*[(-1, 0, 1)] * 3, indexing='ij'), -1).reshape(-1, 3):
        c = i + o; h = _perm[_perm[_perm[(c[:, 0] + seed) & 255] + (c[:, 1] & 255)] + (c[:, 2] & 255)]
        d = np.linalg.norm(c + .5 + _grad[h] * .55 - p, axis=1); near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d)); d1 = np.where(near, d, d1); cid = np.where(near, (c + 5000) @ np.array([1, 10000, 100000000]), cid)
    return d1 * size, d2 * size, np.unique(cid, return_inverse=True)[1]


# ---------------------------------------------------------------- sculpting on the mesh
class Sculpt:
    def __init__(s, V, F): s.V, s.F = V, F
    def normals(s):
        a, b, c = (s.V[s.F[:, i]] for i in range(3)); n = np.cross(b - a, c - a)
        return norm(np.stack([sum(np.bincount(s.F[:, j], n[:, i], len(s.V)) for j in range(3)) for i in range(3)], 1)).astype(F32)
    def smoother(s):
        i = s.F[:, [0, 1, 2]].ravel(); j = s.F[:, [1, 2, 0]].ravel(); n = len(s.V)
        M = sparse.coo_matrix((np.ones(len(i), F32), (i, j)), (n, n)).tocsr(); M = M + M.T
        return sparse.diags(1 / np.maximum(np.asarray(M.sum(1)).ravel(), 1)) @ M
    def relax(s, it=2):
        M = s.smoother()
        for _ in range(it):
            for w in (.5, -.52): s.V = (s.V + w * (M @ s.V - s.V)).astype(F32)
    def push(s, d): s.V = (s.V + s.normals() * np.asarray(d)[:, None]).astype(F32)
    def cavity(s, radii=(.0025, .008)):
        """Signed curvature at physical radii, scaled to about -1 (crease) .. +1 (edge)."""
        M = s.smoother(); N = s.normals(); V = s.V; out = []; k = 0; e = np.linalg.norm(s.V[s.F[:, 0]] - s.V[s.F[:, 1]], axis=1).mean()
        for r in radii:
            n = max(int((r / e) ** 2 * 1.5), k + 1)
            while k < n: V = M @ V; k += 1
            out.append(np.clip(((s.V - V) * N).sum(1) / r * 5, -1, 1))
        return out
    def strokes(s, lines, width, depth, ridge=.35, taper=True):
        """Brush strokes: each line is an (n,3) polyline near the surface. Returns displacement (negative = crease)."""
        T = cKDTree(s.V); P, W = [], []
        for l in lines:
            l = spline(l, 14); q = s.V[T.query(l, workers=-1)[1]]
            if len(q) > 6: q[1:-1] = (q[:-2] + q[1:-1] * 2 + q[2:]) / 4
            t = np.linspace(0, 1, len(q)); P.append(q); W.append(np.sin(np.pi * np.clip(t, .04, .96)) ** .7 if taper else np.ones(len(q)))
        P, W = np.vstack(P), np.concatenate(W); d, i = cKDTree(P).query(s.V, distance_upper_bound=width * 4, workers=-1)
        ok = np.isfinite(d); out = np.zeros(len(s.V), F32); x = d[ok] / width
        out[ok] = (np.exp(-x * x) - ridge * np.exp(-(x - 1.9) ** 2)) * W[i[ok]] * depth; return out
    def dabs(s, pts, radius, height):
        d, i = cKDTree(pts).query(s.V, distance_upper_bound=np.max(radius) * 3, workers=-1); ok = np.isfinite(d)
        out = np.zeros(len(s.V), F32); r = np.broadcast_to(radius, len(pts)); h = np.broadcast_to(height, len(pts))
        out[ok] = np.exp(-(d[ok] / r[i[ok]]) ** 2) * h[i[ok]]; return out
    def keep(s, m):
        """Keep the vertices in mask m."""
        F = s.F[m[s.F].all(1)]; u, i = np.unique(F, return_inverse=True); return Sculpt(s.V[u], i.reshape(-1, 3).astype(np.int32))
    def ao(s, field, dist=.05):
        N = s.normals(); o = 0; W = 0
        for t in (.12, .3, .6, 1.0):
            h = dist * t; w = 1 / (t + .25); o = o + w * np.clip(field.many(s.V + N * h) / h, 0, 1); W += w
        return o / W


def revolve(c, R, rad, n=96):
    """Sphere-like grid whose pole is -Y of R; returns the Sculpt and unit local coordinates."""
    t, p = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, 2 * n, endpoint=False), indexing='ij')
    q = np.stack([np.sin(t) * np.cos(p), -np.cos(t), np.sin(t) * np.sin(p)], -1).reshape(-1, 3); m = 2 * n
    i = np.arange((n - 1) * m); j = i // m * m + (i + 1) % m; F = np.vstack([np.stack([i, i + m, j], 1), np.stack([j, i + m, j + m], 1)])
    return Sculpt((A(*c) + q @ np.asarray(R).T * rad).astype(F32), F.astype(np.int32)), q


# ---------------------------------------------------------------- Blender side
def add_mesh(name, V, F):
    import bpy
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).tolist(), [], np.asarray(F).tolist()); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def read_mesh(o):
    """Evaluated, triangulated geometry of an object."""
    import bpy
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh(); me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3, F32); me.vertices.foreach_get('co', V); F = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', F)
    return V.reshape(-1, 3), F.reshape(-1, 3)


def drape(sheets, collider, frames=45, thickness=.003, subdiv=2):
    """Cloth simulation. sheets = [(V, quads, pinned vertex ids)]. Returns one thick, subdivided Sculpt."""
    import bpy
    S = reset(); c = add_mesh('col', collider.V, collider.F); d = c.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, 40000 / len(collider.F))
    V, F = read_mesh(c); bpy.data.objects.remove(c); c = add_mesh('col', V, F); c.modifiers.new('c', 'COLLISION'); c.collision.thickness_outer = .004; c.collision.cloth_friction = 25
    obs = []
    for V, F, pin in sheets:
        o = add_mesh('cloth', V, F); g = o.vertex_groups.new(name='pin'); g.add([int(i) for i in pin], 1, 'REPLACE'); m = o.modifiers.new('cloth', 'CLOTH'); q = m.settings
        q.quality = 8; q.mass = .25; q.vertex_group_mass = 'pin'; q.tension_stiffness = q.compression_stiffness = 12; q.shear_stiffness = 4; q.bending_stiffness = .06; q.air_damping = 2
        m.collision_settings.distance_min = .004; m.collision_settings.use_self_collision = True; m.collision_settings.self_distance_min = .003; m.point_cache.frame_end = frames
        obs.append(o)
    for i in range(1, frames + 1): S.frame_set(i)
    Vs, Fs, n = [], [], 0
    for o in obs:
        m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = subdiv; m = o.modifiers.new('t', 'SOLIDIFY'); m.thickness = thickness; m.offset = 0
        V, F = read_mesh(o); Vs.append(V); Fs.append(F + n); n += len(V)
    return Sculpt(np.vstack(Vs), np.vstack(Fs))


def reset():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene
    S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.render.threads_mode = 'FIXED'; S.render.threads = 4; S.unit_settings.scale_length = 1
    return S


def save_part(path, s, col, orm, emi=None):
    np.savez(path, V=s.V, F=s.F, col=np.asarray(col, F32), orm=np.asarray(orm, F32),
             emi=np.zeros((len(s.V), 3), F32) if emi is None else np.asarray(emi, F32))


def load_part(path, mat, name):
    """npz -> object with the vertex-painted colour, ORM and emission layers."""
    import bpy
    z = np.load(path); V, F = z['V'], z['F']; me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32)); me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    for k in ('col', 'orm', 'emi'):
        a = me.attributes.new(k, 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.clip(z[k], 0, 50).ravel())
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat); return ob


def material(name, sss=0, bump=(), aniso=0, coat=0, clay=False, spec=.5):
    """Principled BSDF driven by the painted layers. bump = [(kind, scale, metres), ...] micro detail."""
    import bpy
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N['Principled BSDF']
    at = {}
    for k in ('col', 'orm', 'emi'): at[k] = N.new('ShaderNodeAttribute'); at[k].attribute_name = k; at[k].name = k
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(at['orm'].outputs['Vector'], sep.inputs[0])
    if clay:
        b.inputs['Base Color'].default_value = (.32, .29, .27, 1); b.inputs['Roughness'].default_value = .55; return m
    L.new(at['col'].outputs['Color'], b.inputs['Base Color']); L.new(sep.outputs[1], b.inputs['Roughness']); L.new(sep.outputs[2], b.inputs['Metallic'])
    L.new(at['emi'].outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1
    b.inputs['Specular IOR Level'].default_value = spec; b.inputs['Anisotropic'].default_value = aniso
    b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .25
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (1, .42, .22); b.inputs['Subsurface Scale'].default_value = .006
    co = N.new('ShaderNodeTexCoord'); prev = None
    for kind, sc, dist in bump:
        x = N.new('ShaderNodeTexVoronoi' if kind == 'cells' else 'ShaderNodeTexWave' if kind == 'weave' else 'ShaderNodeTexNoise')
        x.inputs['Scale'].default_value = sc; L.new(co.outputs['Object'], x.inputs['Vector'])
        if kind == 'weave': x.bands_direction = 'DIAGONAL'; x.inputs['Distortion'].default_value = 2
        u = N.new('ShaderNodeBump'); u.inputs['Distance'].default_value = dist; u.inputs['Strength'].default_value = .8
        L.new(x.outputs[0], u.inputs['Height'])
        if prev: L.new(prev.outputs[0], u.inputs['Normal'])
        prev = u
    if prev: L.new(prev.outputs[0], b.inputs['Normal'])
    return m


def light(kind, loc, target, power, col, size=.5):
    import bpy
    from mathutils import Vector
    d = bpy.data.lights.new(kind, kind); d.energy = power; d.color = col
    if kind == 'AREA': d.size = size
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new(kind, d); bpy.context.scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o


def camera(loc, target, lens, fstop=None):
    import bpy
    from mathutils import Vector
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_start = .01; o = bpy.data.objects.new('cam', c); S = bpy.context.scene
    S.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); S.camera = o
    if fstop: c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = (Vector(target) - Vector(loc)).length
    return o


def world(top, bottom, strength=1):
    """Cheap image-based light: a soft vertical gradient."""
    import bpy
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links
    g = N.new('ShaderNodeTexGradient'); c = N.new('ShaderNodeTexCoord'); m = N.new('ShaderNodeMapping'); r = N.new('ShaderNodeValToRGB')
    m.inputs['Rotation'].default_value = (0, np.pi / 2, 0); m.inputs['Location'].default_value = (.5, 0, 0); m.inputs['Scale'].default_value = (.5, .5, .5)
    L.new(c.outputs['Generated'], m.inputs[0]); L.new(m.outputs[0], g.inputs[0]); L.new(g.outputs[0], r.inputs[0]); L.new(r.outputs[0], N['Background'].inputs[0])
    r.color_ramp.elements[0].color = (*bottom, 1); r.color_ramp.elements[1].color = (*top, 1); N['Background'].inputs[1].default_value = strength


def render(path, w, h, samples):
    import bpy
    S = bpy.context.scene; S.render.resolution_x, S.render.resolution_y = w, h; S.cycles.samples = samples; S.cycles.use_denoising = True
    S.cycles.adaptive_threshold = .02; S.cycles.max_bounces = 6; S.cycles.sample_clamp_indirect = 4
    S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
    S.render.film_transparent = True; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'
    S.render.filepath = path; bpy.ops.render.render(write_still=True)


def grade(path, out, centre=(.5, .45), tint=(74, 86, 98), bloom=.4, fog=.5, seed=3):
    """Composite over smoky dungeon fog, then bloom, vignette and grain."""
    from PIL import Image
    from scipy.ndimage import gaussian_filter, zoom
    im = np.asarray(Image.open(path).convert('RGBA'), F32) / 255; h, w = im.shape[:2]; g = np.random.default_rng(seed)
    def smoke(base):
        o = 0
        for i in range(6):
            n = base * 2**i; o = o + zoom(g.random((n + 3, n + 3)), (h / n, w / n), order=3)[:h, :w] / 1.7**i
        return (o - o.min()) / np.ptp(o)
    y, x = np.mgrid[:h, :w]; r = np.hypot((x / w - centre[0]) * w / h, y / h - centre[1]); s = smoke(2)
    bg = np.exp(-(r / .42) ** 2)[..., None] * (.35 + .9 * s[..., None]) * np.array(tint) / 255 + .018
    a = im[..., 3:]; c = im[..., :3] * a + bg * (1 - a)
    f = fog * sstep(.80, 1.02, y / h + .25 * (smoke(3) - .5))[..., None] * .55; c = c * (1 - f) + np.array(tint) / 255 * .75 * f
    hot = np.clip(c - .62, 0, 1) * (np.ptp(c, axis=2, keepdims=True) > .12)
    c = c + bloom * sum(gaussian_filter(hot, (k * h / 1000, k * h / 1000, 0)) * v for k, v in ((5, .8), (20, 1.1), (60, 1.6)))
    c = c * (1 - .55 * np.clip(r - .35, 0, 1))[..., None] + g.normal(0, .008, (h, w, 1))
    Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).save(out)


# ---------------------------------------------------------------- game mesh: decimate, unwrap, bake, export
def tidy(V, F, weight=None, least=.004):
    """Weld duplicate points and drop crumbs smaller than `least` of the faces; both stop a collapse early."""
    from scipy.sparse.csgraph import connected_components
    _, a, i = np.unique(np.round(np.asarray(V) / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True); V = V[a]; F = i.reshape(-1)[F]; weight = None if weight is None else weight[a]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]; n = len(V); _, c = connected_components(sparse.coo_matrix((np.ones(len(F) * 2), (F[:, [0, 1]].ravel(), F[:, [1, 2]].ravel())), (n, n)), directed=False)
    k = c[F[:, 0]]; F = F[np.bincount(k)[k] > least * len(F)]; u, j = np.unique(F, return_inverse=True); return V[u], j.reshape(-1, 3).astype(np.int32), None if weight is None else weight[u]


def decimate(V, F, tris, weight=None, factor=1.0, voxel=.0025):
    """Collapse to about `tris` triangles. weight (0..1 per vertex) keeps more detail where it is high."""
    import bpy
    V, F, weight = tidy(V, F, weight)
    if weight is not None and len(F) > 12 * tris: v, F = decimate(V, F, 8 * tris, voxel=0); weight = weight[cKDTree(V).query(v)[1]]; V = v
    me = bpy.data.meshes.new('d'); me.vertices.add(len(V)); me.vertices.foreach_set('co', np.asarray(V, F32).ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index', np.asarray(F, np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32)); me.update(calc_edges=True); o = bpy.data.objects.new('d', me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); m.use_collapse_triangulate = True
    if weight is not None:
        g = o.vertex_groups.new(name='w'); q = np.round(np.clip(weight, 0, 1) * 8).astype(int)
        for k in range(1, 9): g.add(np.flatnonzero(q == k).tolist(), k / 8, 'REPLACE')
        m.vertex_group = 'w'; m.invert_vertex_group = True; m.vertex_group_factor = factor
    r = tris / len(F)
    for _ in range(4):                                                                         # weighted collapse misses its ratio, so correct it
        m.ratio = min(r, 1); v, f = read_mesh(o)
        if .93 * tris <= len(f) <= tris: break
        r *= .985 * tris / max(len(f), 1)
    if len(f) > 1.15 * tris and voxel:                                                          # tangled layers cannot collapse: fuse them first
        o.modifiers.clear(); m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = voxel; v, f = read_mesh(o); bpy.data.objects.remove(o); return decimate(v, f, tris, voxel=0)
    bpy.data.objects.remove(o); return v, f


def outward(path):
    """Field.mesh winds its triangles inwards. Turn a cached part inside out if its signed volume is negative, before baking."""
    z = dict(np.load(path)); V = z['V'].astype(float) - z['V'].mean(0); F = z['F']
    if (V[F[:, 0]] * np.cross(V[F[:, 1]], V[F[:, 2]])).sum() < 0: z['F'] = F[:, ::-1].copy(); np.savez(path, **z); return True


def charts(V, F, spread=.42, least=8):
    """Group triangles into large, gently curved patches (best-first region growing, then crumbs merged). Returns a chart id per face."""
    import heapq
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]).astype(float); E = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1); o = np.lexsort(E.T); f = o // 3; same = (E[o][1:] == E[o][:-1]).all(1); adj = [[] for _ in F]
    for a, b in zip(f[:-1][same], f[1:][same]): adj[a].append(b); adj[b].append(a)
    sm = n.copy()
    for _ in range(2): sm = np.array([sm[i] + sm[a].sum(0) for i, a in enumerate(adj)])
    u = norm(sm); c = np.full(len(F), -1); k = 0
    for seed in np.argsort(-np.linalg.norm(n, axis=1)):
        if c[seed] >= 0: continue
        mean = u[seed] * 0; h = [(0., int(seed))]
        while h:
            _, i = heapq.heappop(h)
            if c[i] >= 0 or (mean.any() and u[i] @ norm(mean) < spread): continue
            c[i] = k; mean = mean + n[i] + 1e-9 * u[i]; m = norm(mean)
            for j in adj[i]:
                if c[j] < 0: heapq.heappush(h, (1 - float(u[j] @ m), j))
        k += 1
    for _ in range(6):                                                                         # give crumbs to the neighbour that shares most edges
        size = np.bincount(c, minlength=k)
        for i in np.flatnonzero(size[c] < least):
            q = [c[j] for j in adj[i] if c[j] != c[i] and size[c[j]] > size[c[i]]]
            if q: c[i] = max(set(q), key=q.count)
    return c


def game_mesh(tmp, budget, weights=None, size=None, margin=.0015):
    """Low-poly version of the cached parts. budget = {part: tris}; weights = {part: fn(V) -> 0..1};
    size = {part: relative texel density}. Returns {part: (V, F, corner UVs)} sharing one atlas."""
    import bpy
    reset(); out, Vs, Fs, ids, n = {}, [], [], [], 0
    for k, (p, t) in enumerate(budget.items()):
        c = f'{tmp}/low_{p}.npz'; src = f'{tmp}/{p}.npz'
        if os.path.exists(c) and os.path.getmtime(c) > os.path.getmtime(src) and int(np.load(c)['t']) == t: z = np.load(c); v, f = z['V'], z['F']
        else: z = np.load(src); V, F = z['V'], z['F']; w = weights[p](V) if weights and p in weights else None; v, f = decimate(V, F, t, w); np.savez(c, V=v, F=f, t=t)
        out[p] = [v, f]; Vs.append(v * (size or {}).get(p, 1)); Fs.append(f + n); ids += [k] * len(f); n += len(v); print(' low', p, len(f), flush=True)
    V, F = np.vstack(Vs), np.vstack(Fs); o = add_mesh('atlas', V, F); bpy.context.view_layer.objects.active = o; o.select_set(True); o.data.uv_layers.new(name='UVMap'); c = charts(V, F)
    E = np.sort(F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1); q = np.lexsort(E.T); same = (E[q][1:] == E[q][:-1]).all(1); a, b = q[:-1][same], q[1:][same]
    ev = np.empty(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get('vertices', ev); ev = np.sort(ev.reshape(-1, 2), 1).astype(np.int64) @ (1 << 32, 1); ids = np.array(ids)
    def read():
        uv = np.empty(len(o.data.loops) * 2, F32); o.data.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2); d = uv[:, 1:] - uv[:, :1]; return uv, (d[:, 0, 0] * d[:, 1, 1] - d[:, 0, 1] * d[:, 1, 0]) / 2
    for spread in (.75, .92, None):                                                            # charts that fold or fail to flatten are split into flatter ones
        o.data.edges.foreach_set('use_seam', np.isin(ev, E[a[c[a // 3] != c[b // 3]]].astype(np.int64) @ (1 << 32, 1)))
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0); bpy.ops.object.mode_set(mode='OBJECT')
        if spread: bad = np.isin(c, np.unique(c[read()[1] <= 1e-9])); c = np.where(bad, 0, c); c[bad] = c.max() + 1 + charts(V, F[bad], spread, 4)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=margin, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
    uv, ar = read()
    for k, p in enumerate(budget): out[p].append(uv[ids == k])
    print(' uv', len(np.unique(c)), 'charts, cover', round(float(np.abs(ar).sum()), 3), 'bad tris', int((ar <= 1e-10).sum()), {p: round(float(np.abs(ar[ids == k]).sum()), 3) for k, p in enumerate(budget)}, flush=True); bpy.data.objects.remove(o); return out


def uv_object(name, V, F, UV):
    o = add_mesh(name, V, F); l = o.data.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', np.asarray(UV, F32).ravel()); o.data.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); return o


def join_low(low, name):
    n = np.cumsum([0] + [len(l[0]) for l in low]); return uv_object(name, np.vstack([l[0] for l in low]), np.vstack([l[1] + a for l, a in zip(low, n)]), np.vstack([l[2] for l in low]))


def bake_maps(low, groups, load_high, size=2048, cage=.007, emi_scale=1.0, cache=None, ao_dist=0):
    """Cycles selected-to-active bake. groups = lists of parts that do not touch each other, so that a part never
    picks up its neighbour; load_high(parts) must build the scene and return the high-poly objects.
    ao_dist > 0 traces ambient occlusion over that distance (needs outward normals, see outward) instead of reading the painted layer.
    cache = folder: finished groups are kept there, so an interrupted bake resumes (delete bake_*.npz to start again).
    Returns float arrays: base (linear), normal (OpenGL Y+), orm (AO, roughness, metallic), emission (linear / emi_scale)."""
    import bpy
    from scipy.ndimage import distance_transform_edt
    def q_ao(t, c):
        if ao_dist: n = t.nodes.new('ShaderNodeAmbientOcclusion'); n.samples = 16; n.inputs['Distance'].default_value = ao_dist; t.links.new(n.outputs['AO'], c.inputs[0])
    maps = {k: np.full((size * size, 4), -9, F32) for k in ('base', 'normal', 'orm', 'emission')}
    for ps in groups:
        part = f'{cache}/bake_{ps[0]}.npz'
        if cache and os.path.exists(part):
            z = np.load(part)
            for k, a in maps.items(): a[z['i_' + k]] = z[k]
            continue
        keep = {}; high = load_high(ps); S = bpy.context.scene; S.cycles.samples = 1; S.cycles.use_denoising = False; o = join_low([low[p] for p in ps], 'low'); m = bpy.data.materials.new('target'); m.use_nodes = True; N = m.node_tree.nodes; o.data.materials.append(m)
        tex = N.new('ShaderNodeTexImage'); N.active = tex; mats = {h.data.materials[0].name: h.data.materials[0] for h in high}.values()
        for ob in S.objects: ob.select_set(ob in high)
        o.select_set(True); bpy.context.view_layer.objects.active = o
        for k, a in maps.items():
            for q in mats:
                if k == 'normal': continue
                t = q.node_tree; b = t.nodes['Principled BSDF']; e = t.nodes.get('bake') or t.nodes.new('ShaderNodeEmission'); e.name = 'bake'; src = lambda s: b.inputs[s].links[0].from_socket
                if k == 'orm':
                    c = t.nodes.new('ShaderNodeCombineColor'); x = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(t.nodes['orm'].outputs['Vector'], x.inputs[0]); t.links.new(x.outputs[0], c.inputs[0]); q_ao(t, c); t.links.new(src('Roughness'), c.inputs[1]); t.links.new(src('Metallic'), c.inputs[2]); t.links.new(c.outputs[0], e.inputs[0])
                else: t.links.new(src('Base Color' if k == 'base' else 'Emission Color'), e.inputs[0])
                e.inputs[1].default_value = 1 / emi_scale if k == 'emission' else 1; t.links.new(e.outputs[0], next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
            if k == 'normal':
                for q in mats: t = q.node_tree; t.links.new(t.nodes['Principled BSDF'].outputs[0], next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
            im = bpy.data.images.new(k, size, size, alpha=True, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(np.full(size * size * 4, -9, F32)); tex.image = im
            S.cycles.samples = 4 if k == 'normal' else 1
            bpy.ops.object.bake(type='NORMAL' if k == 'normal' else 'EMIT', use_selected_to_active=True, cage_extrusion=cage, max_ray_distance=cage * 2.5, margin=0, use_clear=False, normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z')
            v = np.empty(size * size * 4, F32); im.pixels.foreach_get(v); v = v.reshape(-1, 4); hit = (v[:, 0] > -8) & (v[:, 3] > .5); a[hit] = v[hit]; keep['i_' + k] = np.flatnonzero(hit); keep[k] = v[hit].astype(np.float16); bpy.data.images.remove(im)
        if cache: np.savez(part, **keep)
        print(' baked', ps, int(hit.sum()), 'texels', flush=True)
    hole = (maps['base'][:, :3].max(1) <= 0).reshape(size, size); d, i = distance_transform_edt(hole, return_indices=True)                     # pad every island (and any missed ray) from its nearest texel
    return {k: v[:, :3].reshape(size, size, 3)[i[0], i[1]] for k, v in maps.items()}, float(1 - hole.mean())


def save_maps(maps, folder, name):
    """PNG set for Unity: base colour and emission in sRGB, normal and ORM linear."""
    from PIL import Image
    os.makedirs(folder, exist_ok=True); enc = lambda x: np.where(x < .0031308, x * 12.92, 1.055 * np.clip(x, 1e-6, None) ** (1 / 2.4) - .055); P = {}
    for k, f, c in (('base', 'BaseColor', 1), ('normal', 'Normal', 0), ('orm', 'ORM', 0), ('emission', 'Emission', 1)):
        a = np.clip(maps[k], 0, 1); a = enc(a) if c else a; P[k] = f'{folder}/{name}_{f}.png'; Image.fromarray((np.clip(a[::-1], 0, 1) * 255 + .5).astype(np.uint8)).save(P[k])
    return P


def game_material(name, P, emi_strength=1.0, ao=True):
    """Principled BSDF that reads the baked PNG set, as the game will."""
    import bpy
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N['Principled BSDF']; T = {}
    for k, f in P.items(): T[k] = N.new('ShaderNodeTexImage'); T[k].image = bpy.data.images.load(f, check_existing=True); T[k].image.colorspace_settings.name = 'sRGB' if k in ('base', 'emission') else 'Non-Color'
    x = N.new('ShaderNodeSeparateColor'); L.new(T['orm'].outputs[0], x.inputs[0]); L.new(x.outputs[1], b.inputs['Roughness']); L.new(x.outputs[2], b.inputs['Metallic']); L.new(T['base'].outputs[0], b.inputs['Base Color'])
    n = N.new('ShaderNodeNormalMap'); L.new(T['normal'].outputs[0], n.inputs['Color']); L.new(n.outputs[0], b.inputs['Normal']); L.new(T['emission'].outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emi_strength; return m


def export_fbx(objects, path):
    """FBX for Unity: forward -Z, up Y, import scale 1, no leftover rotation."""
    import bpy
    for o in bpy.context.scene.objects: o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'ARMATURE'}, axis_forward='-Z', axis_up='Y', global_scale=1, apply_scale_options='FBX_SCALE_ALL', bake_space_transform=True, mesh_smooth_type='FACE', add_leaf_bones=False, path_mode='RELATIVE')
