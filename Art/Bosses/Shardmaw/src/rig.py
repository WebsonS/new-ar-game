"""Skeleton, skin weights and pose solver of the Shardmaw. Pose = {bone: 4x4 that carries rest space to posed space}. +x is the beast's left, it faces -y."""
import os
import numpy as np
from scipy.spatial.transform import Rotation as Rot
import beast
from beast import *
from kit import _plates

B = {}                                   # name: (parent, head, tail)


def bone(n, parent, head, tail):
    B[n] = (parent, np.asarray(head, float), np.asarray(tail, float))


HINGE = from_head(JAW_O)
bone('root', None, V(0, 0, 0), V(0, .25, 0))
bone('hips', 'root', V(0, .95, 1.20), V(0, .45, 1.22))
bone('spine1', 'hips', V(0, .45, 1.22), V(0, -.05, 1.35))
bone('chest', 'spine1', V(0, -.05, 1.35), V(0, -.50, 1.60))
bone('neck1', 'chest', V(0, -.50, 1.60), V(0, -.75, 1.62))
bone('neck2', 'neck1', V(0, -.75, 1.62), V(0, -.98, 1.62))
bone('head', 'neck2', V(0, -.98, 1.62), V(0, -2.2, 1.45))
bone('jaw', 'head', HINGE, V(0, -1.95, .95))
bone('crest1', 'neck1', V(0, -.55, 1.95), V(0, -.40, 2.25))
bone('crest2', 'chest', V(0, -.05, 1.95), V(0, .15, 2.35))
FORE = [V(.42, -.10, 1.80), V(.86, -.38, 1.50), V(1.09, -.06, .90), V(.99, -.74, .24), V(.98, -1.06, .10), V(.98, -1.40, .04)]
HIND = [V(.50, 1.02, 1.15), V(.66, .62, .74), V(.72, 1.20, .33), V(.74, .76, .10), V(.74, .48, .04)]
J = {}
for s, x in (('L', 1), ('R', -1)):
    m = V(x, 1, 1)
    J['fore' + s], J['hind' + s] = [p * m for p in FORE], [p * m for p in HIND]
    for names, par, pts in ((('shoulder', 'upperarm', 'forearm', 'hand', 'toes'), 'chest', FORE), (('thigh', 'shin', 'foot', 'hindtoes'), 'hips', HIND)):
        for i, n in enumerate(names):
            bone(f'{n}_{s}', par, pts[i] * m, pts[i + 1] * m)
            par = f'{n}_{s}'
    bone('spikes_' + s, 'shoulder_' + s, V(.80, -.35, 1.85) * m, V(1.0, -.05, 2.35) * m)
TP = [np.array(t[:3]) for t in TAIL]
for i in range(6):
    bone(f'tail{i + 1}', 'hips' if i == 0 else f'tail{i}', TP[i], TP[i + 1])
BN = list(B)
BI = {n: i for i, n in enumerate(BN)}


# ---------------------------------------------------------------- weights
def chain_w(t, knots, names, soft):
    """names[i] owns t between knots[i-1] and knots[i]"""
    W = np.zeros((len(t), len(BN)))
    lo = np.ones(len(t))
    for i, n in enumerate(names):
        hi = step(knots[i] - soft, knots[i] + soft, t) if i < len(knots) else 0 * t
        W[:, BI[n]] += lo - hi if i < len(names) - 1 else lo
        lo = hi
    return W


def seg_t(P, pts):
    """arc coordinate in joint units along a polyline"""
    best, bt = np.full(len(P), 9.), np.zeros(len(P))
    for i in range(len(pts) - 1):
        d = pts[i + 1] - pts[i]
        t = (P - pts[i]) @ d / d.dot(d)
        tc = np.clip(t, 0, 1)
        r = np.linalg.norm(P - pts[i] - tc[:, None] * d, axis=1)
        m = r < best
        best[m], bt[m] = r[m], i + tc[m]
    return bt


def parts_d(P):
    """distances to trunk, fore limbs and hind limbs"""
    q = F(mir(P))
    c = lambda pts, r: tube(q, [(*p, k) for p, k in zip(pts, r)])[0]
    return trunk(F(P)), np.minimum(ell(q, (.90, -.42, 1.50), (.36, .42, .44)), c(FORE[1:], (.28, .2, .16, .13, .06))), np.minimum(rell(q, (.60, .92, .98), (.27, .50, .40), 'x', 48), c(HIND[1:], (.2, .11, .12, .05)))


def smooth_w(P):
    """body weights as a smooth field"""
    P = np.asarray(P, float)
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
    ye = y + 2 * np.maximum(0, 1.42 - z) * (y < 0) + 1.4 * np.maximum(0, x - .36) * (y < 0)
    ye = np.minimum(ye, np.maximum(y, -.25))
    T = chain_w(-ye, [-.45, .05, .56, .80, 1.12], ['hips', 'spine1', 'chest', 'neck1', 'neck2', 'head'], .14)
    tail = (y > 1.30) & (x < .5) | (P[:, 0] > .30) & (y > 1.75) | (P[:, 0] > 1.12) & (y > .85)
    T[tail] = chain_w(seg_t(P[tail], TP), [.10, 1, 2, 3, 4, 5], ['hips'] + [f'tail{i}' for i in range(1, 7)], .22)
    dt, df, dh = parts_d(P)
    kf, kh = step(-.12, .16, dt - df) * ~tail * (y < .35), step(-.10, .14, dt - dh) * ~tail * (y > .35)
    W = T * (1 - kf - kh)[:, None]
    for s, m in (('L', P[:, 0] > 0), ('R', P[:, 0] <= 0)):
        g = lambda pts: [p * V(1 if s == 'L' else -1, 1, 1) for p in pts]
        W[m] += kf[m, None] * chain_w(seg_t(P[m], g(FORE)), [1.22, 2, 3, 4], [n + s for n in ('shoulder_', 'upperarm_', 'forearm_', 'hand_', 'toes_')], .17)
        th = seg_t(P[m], g(HIND))
        th = np.where(P[m, 2] > .66, np.minimum(th, 1 + step(.84, .66, P[m, 2]) * .8), th)               # the back of the thigh is not shin
        W[m] += kh[m, None] * chain_w(th, [1, 2, 3], [n + s for n in ('thigh_', 'shin_', 'foot_', 'hindtoes_')], .15)
    return W


def scales():
    """every stone plate of the body: big slabs and grown scales, kept from the sculpt's own seeds"""
    p = OUT + 'low/plates.npz'
    if not os.path.exists(p):
        bare = lambda q: np.where((s := field(q)[0]) > .068, s * 1.12 - .01, 0) * (q[:, 2] > .07)
        a = [np.concatenate(k) for k in zip(grow(lambda P: flesh(P), (-1.6, -1.45, .03), (2.1, 2.7, 2.4), bare, lambda q: field(q)[1], 21, .72, .03, .10, .12, .74), slabs())]
        np.savez(p, C=a[0], R=a[1], D=a[2])
    z = np.load(p)
    return F(z['C']), F(z['R']), F(z['D'])


def owner(P, k=14):
    """nearest plate and its distance"""
    C, R, D = scales()
    best, who = np.full(len(P), 9.), np.zeros(len(P), int)
    big = np.arange(len(C)) >= len(C) - len(slabs()[0])
    for g in (np.flatnonzero(~big), np.flatnonzero(big)):
        i = g[cKDTree(C[g]).query(P, k)[1]]
        for c in range(k):
            d = _plates(F(P), i[:, c:c + 1].astype(np.int64), C, R, D)
            m = d < best
            best[m], who[m] = d[m], i[m, c]
    return best, C[who]


def body_w(P):
    d, c = owner(P)
    W = smooth_w(P)
    k = np.maximum(step(.030, .012, d), step(.06, .12, flesh(F(P))))[:, None]                                       # a plate moves as one stone
    W = W * (1 - k) + smooth_w(c) * k
    cry = crystals()
    dc = np.stack([one(cry, i, P) for i in range(len(cry.A))], 1)
    i = dc.argmin(1)
    base = np.asarray(cry.A[i], float)
    m = (dc.min(1) < .016) | (dc.min(1) < d.clip(.03)) & (flesh(F(P)) > .07)     # whatever stands clear of the body and the plates is crystal
    Wc = smooth_w(base)
    ax = cry.R[i, :, 1]
    up = ((P - base) * ax).sum(1) / cry.D[i, 1]                             # 0 root .. 1 tip
    for n, sel in (('spikes_L', (base[:, 0] > .45) & (base[:, 1] < 0) & (base[:, 2] > 1.4)), ('spikes_R', (base[:, 0] < -.45) & (base[:, 1] < 0) & (base[:, 2] > 1.4)),
                   ('crest1', (np.abs(base[:, 0]) < .3) & (base[:, 1] < -.36) & (base[:, 2] > 1.6)), ('crest2', (np.abs(base[:, 0]) < .3) & (np.abs(base[:, 1]) < .36) & (base[:, 2] > 1.6))):
        b = step(.12, .30, up) * sel
        Wc *= (1 - b)[:, None]
        Wc[:, BI[n]] += b
    W[m] = Wc[m]
    return W, m


def one(cry, i, P):
    return tube(F(P), [(*(cry.A[i] - cry.R[i, :, 1] * .05), cry.D[i, 0] * 1.0), (*(cry.A[i] + cry.R[i, :, 1] * cry.D[i, 1]), cry.D[i, 0] * .35)])[0]


def weights(n, P):
    P = np.asarray(P, float)
    W = np.zeros((len(P), len(BN)))
    if n in ('jaw', 'teethj'):
        W[:, BI['jaw']] = 1
    elif n == 'claws':
        for b, m in (('toes_L', (P[:, 0] > 0) & (P[:, 1] < 0)), ('toes_R', (P[:, 0] < 0) & (P[:, 1] < 0)), ('hindtoes_L', (P[:, 0] > 0) & (P[:, 1] > 0)), ('hindtoes_R', (P[:, 0] < 0) & (P[:, 1] > 0))):
            W[m, BI[b]] = 1
    elif n == 'body':
        W, hard = body_w(P)
        f = np.load(OUT + 'low/low.npz')['body/f']
        _, u = np.unique(P.round(5), axis=0, return_inverse=True)
        u = u.ravel(); g = u[f]; N = u.max() + 1
        from scipy.sparse import coo_matrix
        A = coo_matrix((np.ones(6 * len(f)), (np.r_[g[:, 0], g[:, 1], g[:, 2], g[:, 1], g[:, 2], g[:, 0]], np.r_[g[:, 1], g[:, 2], g[:, 0], g[:, 0], g[:, 1], g[:, 2]])), (N, N)).tocsr()
        cnt = np.bincount(u)[:, None]
        X = np.stack([np.bincount(u, W[:, k], N) for k in range(W.shape[1])], 1) / cnt
        h = np.bincount(u, hard, N)[:, None] / cnt > .5
        X0 = X.copy()
        for _ in range(4):                                                # seams between plates share the bend
            X = np.where(h, X0, .4 * X + .6 * (A @ X) / np.asarray(A.sum(1)))
        W = X[u]
    else:
        W[:, BI['head']] = 1
    top = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, top, 1)
    w[w < .03] = 0
    return top, w / w.sum(1, keepdims=True)


def low_skin():
    """rest vertices and bone weights of every part"""
    p = OUT + 'low/skin.npz'
    z = np.load(OUT + 'low/low.npz')
    names = [k[:-2] for k in z if k[-2:] == '/v']
    if not os.path.exists(p) or os.path.getmtime(p) < max(os.path.getmtime(OUT + 'low/low.npz'), os.path.getmtime(__file__)):
        o = {}
        for n in names:
            o[n + '/t'], o[n + '/w'] = weights(n, z[n + '/v'])
        np.savez(p, **o)
    s = np.load(p)
    return {n: (z[n + '/v'].astype(float), s[n + '/t'], s[n + '/w']) for n in names}


def skin(P, top, w, M):
    A = np.stack([M[n] for n in BN]) if isinstance(M, dict) else M
    H = np.c_[P, np.ones(len(P))]
    out = np.zeros_like(P, dtype=float)
    for k in range(4):
        out += w[:, k, None] * np.einsum('nij,nj->ni', A[top[:, k], :3], H)
    return out


# ---------------------------------------------------------------- pose solver
eul = lambda e: Rot.from_euler('xyz', e, degrees=True).as_matrix()        # world axes: x nose down (+), y roll, z turn to its left (+)
tp = lambda M, p: M[:3, :3] @ p + M[:3, 3]


def about(M, p, R):
    """turn the part carried by M by R around rest point p, in M's own space"""
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, p - R @ p
    return M @ T


def basis(d, n):
    d = unit(d)
    n = unit(n - n.dot(d) * d)
    return np.stack([d, n, np.cross(d, n)], 1)


def place(R, p_rest, p_new):
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R, p_new - R @ p_rest
    return M


def ik(a, b, c, root, target, pole):
    """two-bone solve in world space; a, b, c are rest joints, returns both bone matrices and the reached end"""
    la, lb = np.linalg.norm(b - a), np.linalg.norm(c - b)
    v = target - root
    d = np.clip(np.linalg.norm(v), abs(la - lb) + .10, (la + lb) * .995)
    v = unit(v)
    p = unit(pole - pole.dot(v) * v)
    ca = (la * la + d * d - lb * lb) / (2 * la * d)
    mid = root + v * la * ca + p * la * np.sqrt(max(0, 1 - ca * ca))
    end = root + v * d
    rn = b - (a + (c - a) * ((b - a) @ (c - a)) / ((c - a) @ (c - a)))
    f = lambda x, y, X, Y: place(basis(Y - X, p) @ basis(y - x, rn).T, x, X)
    return f(a, b, root, mid), f(b, c, mid, end), end


def turn(a, b):
    """shortest rotation from a to b"""
    a, b = unit(a), unit(b)
    ax = np.cross(a, b); s = np.linalg.norm(ax)
    return Rot.from_rotvec(ax / (s + 1e-9) * np.arctan2(s, a @ b))


A3 = lambda x: np.asarray(x, float)


def solve(c):
    """controls -> matrices (the tail hangs rigid here, anim.py swings it)"""
    M = {'root': np.eye(4)}
    H = np.eye(4)
    H[:3, 3] = c['hips']
    M['hips'] = about(H, B['hips'][1], eul(c['hipr']))
    M['spine1'] = about(M['hips'], B['spine1'][1], eul(A3(c['spine']) * .5))
    M['chest'] = about(M['spine1'], B['chest'][1], eul(A3(c['spine']) * .5))
    M['neck1'] = about(M['chest'], B['neck1'][1], eul(A3(c['neck']) * .5))
    M['neck2'] = about(M['neck1'], B['neck2'][1], eul(A3(c['neck']) * .5))
    M['head'] = about(M['neck2'], B['head'][1], eul(c['head']))
    M['jaw'] = about(M['head'], HINGE, rotx(float(np.ravel(c['jaw'])[0])))
    fl = float(np.ravel(c['flare'])[0])
    M['crest1'], M['crest2'] = about(M['neck1'], B['crest1'][1], rotx(fl * .8)), about(M['chest'], B['crest2'][1], rotx(fl * .5))
    miss = {}
    for s, x in (('L', 1), ('R', -1)):
        a, S_, E, W_, K, T = J['fore' + s]
        r = A3(c['par' + s]); h = float(c['pa' + s][2])
        PM = place(eul(r), K, K + c['pa' + s])                             # the paw pivots on its knuckles
        wr = tp(PM, W_)
        sh = about(M['chest'], a, eul(c['sh' + s]))
        q = turn(sh[:3, :3] @ (W_ - a), wr - tp(sh, a))
        q = Rot.from_rotvec(np.clip(np.linalg.norm(q.as_rotvec()), 0, .9) * unit(q.as_rotvec()) * .30).as_matrix()      # the blade follows the reach
        M['shoulder_' + s] = place(q @ sh[:3, :3], a, tp(sh, a))
        M['spikes_' + s] = about(M['shoulder_' + s], B['spikes_' + s][1], eul((fl * .6, x * fl * .7, 0)))
        pole = M['chest'][:3, :3] @ (E - (S_ + W_) / 2) + A3(c['el' + s]) * (x, 1, 1)
        M['upperarm_' + s], M['forearm_' + s], end = ik(S_, E, W_, tp(M['shoulder_' + s], S_), wr, pole)
        miss['pa' + s] = np.linalg.norm(end - wr)
        M['hand_' + s] = place(eul(r), W_, end)
        air = step(.015, .20, h)
        tr = eul((r[0] * air + min(r[0], 0) * (1 - air) + float(np.ravel(c['cu' + s])[0]), r[1] * air, r[2]))
        M['toes_' + s] = place(tr, K, tp(M['hand_' + s], K))
        L, N_, A, K, T = J['hind' + s]
        r = A3(c['ftr' + s]); h = float(c['ft' + s][2])
        PM = place(eul(r), K, K + c['ft' + s])
        M['thigh_' + s], M['shin_' + s], end = ik(L, N_, A, tp(M['hips'], L), tp(PM, A), M['hips'][:3, :3] @ (N_ - (L + A) / 2) * .5 + V(.25 * x, -.5, 0) + A3(c['kn' + s]) * (x, 1, 1))
        miss['ft' + s] = np.linalg.norm(end - tp(PM, A))
        M['foot_' + s] = place(eul(r), A, end)
        air = step(.015, .16, h)
        M['hindtoes_' + s] = place(eul((r[0] * air + min(r[0], 0) * (1 - air), r[1] * air, r[2])), K, tp(M['foot_' + s], K))
    for i in range(1, 7):
        M[f'tail{i}'] = M['hips']
    return M, miss


Z3 = (0, 0, 0)
NEUTRAL = dict(hips=Z3, hipr=Z3, spine=Z3, neck=Z3, head=Z3, jaw=0, flare=0, tail=(0, 0), **{k + s: Z3 for s in 'LR' for k in ('sh', 'pa', 'par', 'el', 'ft', 'ftr', 'kn')}, cuL=0, cuR=0)

if __name__ == '__main__':
    S = low_skin()
    t, w = S['body'][1:]
    print(len(BN), 'bones; body mass per bone:', {n: int((w * (t == i)).sum()) for i, n in enumerate(BN)})
