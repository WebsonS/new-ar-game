"""What the Shardmaw needs on top of Hask's sdf.py: angular lofts, stone plates, crystals, growing, saving."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../Hask/src'))
import numpy as np
from numba import njit, prange
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from sdf import *
from sdf import F, _h

OUT = '/tmp/bl/shard/'
V = lambda *a: np.array(a, float)
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def rotx(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


@njit(parallel=True, fastmath=True)
def _ploft(P, y0, dy, S):
    out = np.empty(len(P), np.float32)
    K, M = S.shape[0], S.shape[1]
    for a in prange(len(P)):
        x, y, z = abs(P[a, 0]), P[a, 1], P[a, 2]
        u = min(max((y - y0) / dy, 0.), K - 1.001)
        k = int(u); u -= k
        best, inside = 1e9, False
        px, pz = S[k, M - 1, 0] * (1 - u) + S[k + 1, M - 1, 0] * u, S[k, M - 1, 1] * (1 - u) + S[k + 1, M - 1, 1] * u
        for m in range(M):
            qx, qz = S[k, m, 0] * (1 - u) + S[k + 1, m, 0] * u, S[k, m, 1] * (1 - u) + S[k + 1, m, 1] * u
            if (pz > z) != (qz > z) and x < (qx - px) * (z - pz) / (qz - pz) + px:
                inside = not inside
            if m > 0:                                             # the closing edge is the mirror plane
                ex, ez = qx - px, qz - pz
                t = min(max(((x - px) * ex + (z - pz) * ez) / (ex * ex + ez * ez + 1e-12), 0.), 1.)
                best = min(best, np.hypot(x - px - t * ex, z - pz - t * ez))
            px, pz = qx, qz
        out[a] = max(-best if inside else best, y0 - y, y - y0 - (K - 1) * dy) * .9
    return out


def ploft(P, rows, n=80):
    """rows: (y, (x,z), (x,z)...): right half outline from top centre to bottom centre, lofted along y"""
    y = np.array([r[0] for r in rows], float)
    s = np.array([r[1:] for r in rows], float)
    g = np.linspace(y[0], y[-1], n)
    return _ploft(P, y[0], g[1] - g[0], PchipInterpolator(y, s)(g))


@njit(parallel=True, fastmath=True)
def _plates(P, idx, C, R, D):
    out = np.empty(len(P), np.float32)
    for a in prange(len(P)):
        best = 1e9
        for j in range(idx.shape[1]):
            i = idx[a, j]
            dx, dy, dz = P[a, 0] - C[i, 0], P[a, 1] - C[i, 1], P[a, 2] - C[i, 2]
            x = dx * R[i, 0, 0] + dy * R[i, 1, 0] + dz * R[i, 2, 0]
            y = dx * R[i, 0, 1] + dy * R[i, 1, 1] + dz * R[i, 2, 1]
            z = dx * R[i, 0, 2] + dy * R[i, 1, 2] + dz * R[i, 2, 2]
            w, l, t, bend, skew, cut, keel = D[i, 0], D[i, 1], D[i, 2], D[i, 3], D[i, 4], D[i, 5], D[i, 6]
            x = abs(x - skew * y)
            z += bend * x * x / w - .25 * bend * y * y / l
            s = keel * t / w
            d = (z - t + s * x) / np.sqrt(1 + s * s)
            d = max(d, -z - t, x - w, -y - .6 * l, y - l * cut)
            d = max(d, (x * l + (y - .05 * l) * w * 1.05 - w * l) / np.sqrt(w * w * 1.1 + l * l))
            best = min(best, d)
        out[a] = best
    return out


class Plates:
    """union of keeled, pointed stone scales; only the nearest few are evaluated"""
    def __init__(s, C, R, D, k=10):
        s.C, s.R, s.D = F(C), F(R), F(D)
        o = np.argsort(-s.D[:, 1])
        s.sets = [(g, cKDTree(s.C[g])) for g in np.array_split(o, max(1, min(4, len(o) // 60)))]
        s.k = k

    def __call__(s, P):
        d = np.full(len(P), 9, F)
        for g, t in s.sets:
            i = t.query(P, min(s.k, len(g)), workers=-1)[1].reshape(len(P), -1)
            d = np.minimum(d, _plates(P, g[i].astype(np.int64), s.C, s.R, s.D))
        return d


def frame(n, flow, lift):
    """columns: across, along (tip lifted off the surface), outward"""
    n, f = unit(n), unit(flow - (flow * unit(n)).sum(-1, keepdims=True) * unit(n))
    lift = np.asarray(lift)[..., None]
    f2, n2 = f * np.cos(lift) + n * np.sin(lift), n * np.cos(lift) - f * np.sin(lift)
    return np.stack([np.cross(f2, n2), f2, n2], -1)


def grad(f, p, e=4e-3):
    p = F(p)
    return unit(np.stack([f(p + F(np.eye(3)[i] * e)) - f(p - F(np.eye(3)[i] * e)) for i in range(3)], 1))


def grow(f, lo, hi, size, flow, seed=1, space=.62, h=.03, lift=.20, thick=.17, wide=.62, keel=.8):
    """scatter scales over f=0, biggest first; size(p) in metres (0 = bare), flow(p) = where tips point"""
    rng = np.random.default_rng(seed)
    v, t = mesh(f, lo, hi, h)
    p = v[t].mean(1) + rng.normal(0, h * .2, (len(t), 3))
    s = size(p) * rng.uniform(.72, 1.28, len(p))
    p, s = p[s > .012], s[s > .012]
    p, s = p[np.argsort(-s)], np.sort(s)[::-1]
    alive, keep = np.ones(len(p), bool), []
    tr = cKDTree(p)
    for i in range(len(p)):
        if alive[i]:
            keep.append(i)
            alive[tr.query_ball_point(p[i], s[i] * space)] = False
    p, s = p[keep], s[keep]
    n = grad(f, p, .02)
    p = p - n * f(F(p))[:, None]
    fl = flow(p) + rng.normal(0, .12, p.shape)
    m = len(p)
    D = np.stack([s * wide * rng.uniform(.8, 1.2, m), s * rng.uniform(.85, 1.2, m), s * thick * rng.uniform(.8, 1.3, m), rng.uniform(.25, .5, m), rng.normal(0, .15, m), rng.uniform(.72, 1.05, m), rng.uniform(.7, 1.3, m) * keel], 1)
    return p + n * (s * .05)[:, None], frame(n, fl, lift * rng.uniform(.6, 1.5, m)), D


def join(*sets):
    return Plates(*[np.concatenate(a) for a in zip(*sets)])


@njit(parallel=True, fastmath=True)
def _shards(P, A, R, D, seed):
    out = np.empty(len(P), np.float32)
    for a in prange(len(P)):
        best = 1e9
        for i in range(len(A)):
            r, L, bend = D[i, 0], D[i, 1], D[i, 2]
            dx, dy, dz = P[a, 0] - A[i, 0], P[a, 1] - A[i, 1], P[a, 2] - A[i, 2]
            far = np.sqrt((dx - R[i, 0, 1] * L * .5) ** 2 + (dy - R[i, 1, 1] * L * .5) ** 2 + (dz - R[i, 2, 1] * L * .5) ** 2) - L * .75 - r
            if far > best or far > .1:
                best = min(best, max(far, .05))
                continue
            x = dx * R[i, 0, 0] + dy * R[i, 1, 0] + dz * R[i, 2, 0]
            y = dx * R[i, 0, 1] + dy * R[i, 1, 1] + dz * R[i, 2, 1]
            z = dx * R[i, 0, 2] + dy * R[i, 1, 2] + dz * R[i, 2, 2]
            z += bend * y * y / L
            s = max(y / L, 0.)
            d = -y - .3 * L
            for k in range(5):
                q = (k + .55 * _h(i, k, 3, seed)) * 1.2566
                ca, sa = np.cos(q), np.sin(q)
                rr = r * (.72 + .5 * _h(i, k, 7, seed))
                u = x * ca + z * sa
                d = max(d, u - rr * (1 - .5 * s))                  # flank
                tip = .22 + .55 * _h(i, k, 9, seed)                # chisel tip, a different slope on each facet
                d = max(d, (u * tip * L + (y - L) * rr * .55) / np.sqrt(tip * tip * L * L + rr * rr * .3))
            best = min(best, d)
        out[a] = best
    return out


class Shards:
    """broken crystals: rows of base, direction, radius, length, bend"""
    def __init__(s, rows, seed=1):
        r = np.asarray(rows, float)
        s.A, a = F(r[:, :3]), unit(r[:, 3:6])
        ref = np.where(np.abs(a[:, 1:2]) > .9, [[0, 0, 1.]], [[0, -1., 0]])
        x = unit(np.cross(a, ref))
        s.R, s.D, s.seed = F(np.stack([x, a, np.cross(x, a)], -1)), F(r[:, 6:9]), seed

    def __call__(s, P):
        return _shards(P, s.A, s.R, s.D, s.seed)


def facets(P, amp, scale, seed=2):
    return amp * voro(P, scale, seed)[:, 2] + amp * .4 * voro(P, scale * 2.7, seed + 7)[:, 2]


def warp(P, a, s, seed=3):
    return P + F(a) * np.stack([noise(P, s, 2, seed=seed + 9 * i) for i in range(3)], 1)


def stone(P, a=1., seed=5):
    """knapped faces, pits and grain, in metres"""
    return a * (.075 * voro(P, 11, seed)[:, 2] + .06 * voro(P, 34, seed + 1)[:, 2] + .0022 * noise(P, 22, 4, ridged=True, seed=seed) + .0007 * noise(P, 110, 2, seed=seed + 2))


class Cracks:
    """branching polylines laid on the surface f=0, carved in and lit from below"""
    def __init__(s, f, seeds, seed=1, step_=.012, wander=.42, jag=.010):
        s.jag = jag
        rng = np.random.default_rng(seed)
        pts, stack = [], [(V(*p), unit(V(*d)), L, w) for p, d, L, w in seeds]
        while stack:
            p, d, L, w = stack.pop()
            n0 = int(L / step_)
            for i in range(n0):
                n = grad(f, p[None], .01)[0]
                p = p - n * f(F(p[None]))[0]
                d = unit(d + rng.normal(0, wander, 3) * (rng.random() < .45))
                d = unit(d - n * (d @ n))
                ww = w * (1 - .6 * i / n0)
                pts.extend([*(p + n * o), ww * (1 - 9 * abs(o))] for o in (-.03, -.015, 0, .015, .03))        # a cleft, not a tunnel
                if rng.random() < .07 and L > .15:
                    stack.append((p.copy(), unit(d + rng.choice([-1, 1]) * 1.1 * np.cross(n, d)), (L - i * step_) * rng.uniform(.4, .7), ww * .75))
                p = p + d * step_
        s.p = np.array(pts)
        s.t = cKDTree(s.p[:, :3])

    def __call__(s, P):
        """distance to the crack minus its half width, and that half width"""
        q = warp(P, s.jag, 30, 71)
        d, i = s.t.query(q, workers=-1, distance_upper_bound=.12)
        i = np.minimum(i, len(s.p) - 1)
        w = F(s.p[i, 3])
        return F(np.minimum(d, .12)) - w, w


def build(name, f, lo, hi, h, mat, attrs=lambda v: {}, crumbs=.002):
    """mesh, drop crumbs, relax the stair steps, measure curvature at two widths, store"""
    import time
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    t0 = time.time()
    v, fc = mesh(f, lo, hi, h)
    a, b, c = v[fc[:, 0]], v[fc[:, 1]], v[fc[:, 2]]
    if np.einsum('ij,ij->', a.astype(float), np.cross(b, c)) < 0:
        fc = fc[:, ::-1]
    e = np.vstack([fc[:, [0, 1]], fc[:, [1, 2]], fc[:, [2, 0]]])
    A = coo_matrix((np.ones(len(e), F), (e[:, 0], e[:, 1])), (len(v),) * 2).tocsr()
    lab = connected_components(A, False)[1]
    cnt = np.bincount(lab)
    keep = cnt[lab] > max(100, cnt.max() * crumbs)
    if not keep.all():
        fc = (np.cumsum(keep) - 1)[fc[keep[fc[:, 0]]]]
        v, A = v[keep], A[keep][:, keep]
    A = A + A.T
    A.data[:] = 1
    deg = np.asarray(A.sum(1), F)

    def smooth(x, k):
        for _ in range(k):
            x = A @ x / deg
        return x
    v = F(v + .6 * (smooth(v, 1) - v))
    fn = np.cross(v[fc[:, 1]] - v[fc[:, 0]], v[fc[:, 2]] - v[fc[:, 0]])
    nr = unit(np.stack([sum(np.bincount(fc[:, i], fn[:, k], len(v)) for i in range(3)) for k in range(3)], 1))
    n1 = max(2, round((.015 / h) ** 2 * .7)); n2 = min(160, round((.04 / h) ** 2 * .7))
    s1 = smooth(v, n1)
    curv = np.stack([((v - s) * nr).sum(1) for s in (s1, smooth(s1, max(1, n2 - n1)))], 1)
    np.savez(OUT + name + '.npz', v=v, f=fc.astype(np.int32), curv=F(curv), mat=mat, **{k: F(x) for k, x in attrs(v).items()})
    print(f'{name:10s}{len(fc) // 1000:6d}k tris {time.time() - t0:5.0f}s  min {v.min(0).round(3)} max {v.max(0).round(3)}', flush=True)
