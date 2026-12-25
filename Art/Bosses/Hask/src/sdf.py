"""Small signed-distance sculpting kit (numpy + numba). Points are (N,3) float32 arrays, negative is inside."""
import numpy as np
from numba import njit, prange
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes

F = np.float32


@njit(fastmath=True)
def _h(i, j, k, s):
    n = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ (s * 2654435761)
    n = (n ^ (n >> 13)) * 1274126177 & 0xffffffff
    n = (n ^ (n >> 16)) * 668265263 & 0xffffffff
    return ((n ^ (n >> 15)) & 0xffffff) / 16777216.0


@njit(parallel=True, fastmath=True)
def _noise(P, sx, sy, sz, octv, ridged, seed):
    out = np.empty(len(P), np.float32)
    for a in prange(len(P)):
        x, y, z = P[a, 0] * sx, P[a, 1] * sy, P[a, 2] * sz
        amp, tot, norm = 1.0, 0.0, 0.0
        for o in range(octv):
            i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
            u, v, w = x - i, y - j, z - k
            u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
            r = 0.0
            for c in range(8):
                p, q, t = c & 1, (c >> 1) & 1, c >> 2
                r += (u if p else 1 - u) * (v if q else 1 - v) * (w if t else 1 - w) * _h(i + p, j + q, k + t, seed + o)
            r = 2 * r - 1
            if ridged:
                r = 1 - 2 * abs(r)
            tot += amp * r
            norm += amp
            amp *= .5
            x, y, z = x * 2.03 + 7.1, y * 2.03 + 3.3, z * 2.03 + 5.7
        out[a] = tot / norm
    return out


def noise(P, scale, octaves=3, ridged=False, seed=1):
    s = np.broadcast_to(np.asarray(scale, float), 3)
    return _noise(P, s[0], s[1], s[2], octaves, ridged, seed)


@njit(parallel=True, fastmath=True)
def voro(P, scale, seed=1):
    """returns F1, F2-F1 (edge distance) and a facet value (random plane per cell), all in metres"""
    out = np.empty((len(P), 3), np.float32)
    for a in prange(len(P)):
        x, y, z = P[a, 0] * scale, P[a, 1] * scale, P[a, 2] * scale
        i0, j0, k0 = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        f1, f2, fac = 9., 9., 0.
        for i in range(i0 - 1, i0 + 2):
            for j in range(j0 - 1, j0 + 2):
                for k in range(k0 - 1, k0 + 2):
                    dx = x - i - _h(i, j, k, seed)
                    dy = y - j - _h(i, j, k, seed + 11)
                    dz = z - k - _h(i, j, k, seed + 23)
                    d = np.sqrt(dx * dx + dy * dy + dz * dz)
                    if d < f1:
                        f2, f1 = f1, d
                        fac = dx * (_h(i, j, k, seed + 31) - .5) + dy * (_h(i, j, k, seed + 37) - .5) + dz * (_h(i, j, k, seed + 41) - .5)
                    elif d < f2:
                        f2 = d
        out[a, 0], out[a, 1], out[a, 2] = f1 / scale, (f2 - f1) / scale, 2 * fac / scale
    return out


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def smax(a, b, k):
    return -smin(-a, -b, k)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ell(P, c, r):
    q = (P - F(c)) / F(r)
    k = np.linalg.norm(q, axis=1)
    return (k - 1) * np.linalg.norm(P - F(c), axis=1) / np.maximum(k, 1e-4)


def box(P, c, h, r=0., R=None):
    q = P - F(c)
    if R is not None:
        q = q @ F(R)
    q = np.abs(q) - F(h) + F(r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - F(r)


def spline(pts, n=24):
    pts = np.asarray(pts, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts[:, :3], axis=0), axis=1))]
    s = np.linspace(0, t[-1], n)
    p = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    i = np.clip(np.searchsorted(t, s, 'right') - 1, 0, len(pts) - 2)
    u = ((s - t[i]) / (t[i + 1] - t[i]))[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return F(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3))


@njit(parallel=True, fastmath=True)
def _tube(P, C, ref):
    n = len(C) - 1
    L = np.zeros(n + 1)
    for s in range(n):
        L[s + 1] = L[s] + np.sqrt((C[s + 1, 0] - C[s, 0]) ** 2 + (C[s + 1, 1] - C[s, 1]) ** 2 + (C[s + 1, 2] - C[s, 2]) ** 2)
    out = np.empty((len(P), 4), np.float32)
    for a in prange(len(P)):
        best, bs, bt = 1e9, 0, 0.
        for s in range(n):
            ax, ay, az = C[s, 0], C[s, 1], C[s, 2]
            dx, dy, dz = C[s + 1, 0] - ax, C[s + 1, 1] - ay, C[s + 1, 2] - az
            px, py, pz = P[a, 0] - ax, P[a, 1] - ay, P[a, 2] - az
            t = (px * dx + py * dy + pz * dz) / (dx * dx + dy * dy + dz * dz)
            t = min(max(t, 0.), 1.)
            r = C[s, 3] + (C[s + 1, 3] - C[s, 3]) * t
            d = np.sqrt((px - t * dx) ** 2 + (py - t * dy) ** 2 + (pz - t * dz) ** 2) - r
            if d < best:
                best, bs, bt = d, s, t
        s, t = bs, bt
        tx, ty, tz = C[s + 1, 0] - C[s, 0], C[s + 1, 1] - C[s, 1], C[s + 1, 2] - C[s, 2]
        l = np.sqrt(tx * tx + ty * ty + tz * tz)
        tx, ty, tz = tx / l, ty / l, tz / l
        k = ref[0] * tx + ref[1] * ty + ref[2] * tz
        ux, uy, uz = ref[0] - k * tx, ref[1] - k * ty, ref[2] - k * tz
        m = np.sqrt(ux * ux + uy * uy + uz * uz) + 1e-9
        ux, uy, uz = ux / m, uy / m, uz / m
        vx, vy, vz = ty * uz - tz * uy, tz * ux - tx * uz, tx * uy - ty * ux
        qx, qy, qz = P[a, 0] - C[s, 0] - t * l * tx, P[a, 1] - C[s, 1] - t * l * ty, P[a, 2] - C[s, 2] - t * l * tz
        out[a, 0] = best
        out[a, 1] = (L[s] + t * l) / L[n]
        out[a, 2] = np.arctan2(qx * vx + qy * vy + qz * vz, qx * ux + qy * uy + qz * uz)
        out[a, 3] = C[s, 3] + (C[s + 1, 3] - C[s, 3]) * t
    return out


def tube(P, pts, ref=(0, -1, 0), n=24):
    """pts rows are x,y,z,radius. Returns distance, 0..1 along, angle from ref, radius."""
    return _tube(P, spline(pts, n), F(ref)).T


def tubes(P, curves, k=.01, n=16):
    d = None
    for c in curves:
        e = tube(P, c, n=n)[0]
        d = e if d is None else smin(d, e, k)
    return d


def loft(P, rows, p=2.):
    """rows: z, cx, cy, rx, r_front(-y), r_back(+y), keel. Stacked rounded sections along z."""
    r = np.asarray(rows, float)
    z = np.clip(P[:, 2], r[0, 0], r[-1, 0])
    g = np.linspace(r[0, 0], r[-1, 0], 400)
    cx, cy, rx, rf, rb, ke = (np.interp(z, g, PchipInterpolator(r[:, 0], r[:, i])(g)).astype(F) for i in range(1, 7))
    x, y = P[:, 0] - cx, P[:, 1] - cy
    ry = np.where(y < 0, rf, rb)
    l = np.sqrt(x * x + y * y) + 1e-5
    ke = 1 + ke * np.maximum(-y / l, 0) ** 10
    k = ((np.abs(x) / rx) ** p + (np.abs(y) / ry) ** p) ** (1 / p) / ke + 1e-5
    d = l * (1 - 1 / k)
    return np.maximum(d, np.abs(P[:, 2] - z) - 0.0 + np.minimum(d, 0))


def plate(form, region, t=.004, rim=.004, rw=.012, k=.004):
    """armour sheet of half thickness t on form=0, limited to region<0, with a rolled rim at the border"""
    return smax(np.abs(form) - t - rim * step(-rw, -rw * .3, region), region, k)


def mesh(f, lo, hi, h):
    """marching cubes that only evaluates blocks near the surface"""
    B = 6
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    nb = np.ceil((hi - lo) / (h * B)).astype(int)
    c = np.stack(np.meshgrid(*[np.arange(n) for n in nb], indexing='ij'), -1).reshape(-1, 3)
    dc = f(F(lo + (c + .5) * B * h))
    act = c[np.abs(dc) < B * h * 1.6]
    vol = np.repeat(np.repeat(np.repeat(np.where(dc < 0, F(-1), F(1)).reshape(nb), B, 0), B, 1), B, 2)
    o = np.stack(np.meshgrid(*[np.arange(B)] * 3, indexing='ij'), -1).reshape(-1, 3)
    for s in range(0, len(act), 8000):
        idx = (act[s:s + 8000, None] * B + o[None]).reshape(-1, 3)
        vol[idx[:, 0], idx[:, 1], idx[:, 2]] = f(F(lo + (idx + .5) * h))
    vol = np.pad(vol, 1, constant_values=1)
    v, t, _, _ = marching_cubes(vol, 0)
    return F(lo + (v - .5) * h), t[:, ::-1].astype(np.int32)
