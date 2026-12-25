"""Skeleton, skin weights and pose solver. Pose = {bone: 4x4 world matrix that carries rest space to posed space}."""
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from joints import *
from sdf import step

B = {}                                   # name: (parent, head, tail)


def bone(n, parent, head, tail):
    B[n] = (parent, np.asarray(head, float), np.asarray(tail, float))


bone('Root', None, V(0, 0, 0), V(0, .25, 0))
bone('Hips', 'Root', J['hips'], J['spine1'])
bone('Spine1', 'Hips', J['spine1'], J['spine2'])
bone('Spine2', 'Spine1', J['spine2'], J['chest'])
bone('Spine3', 'Spine2', J['chest'], J['neck'])
bone('Neck', 'Spine3', J['neck'], J['head'])
bone('Head', 'Neck', J['head'], J['top'])
GRIP = V(0, -.040, .100) * HS                 # centre of the closed fist, hand frame
for s in 'LR':
    b = lambda n: f'{n}.{s}'
    bone(b('Clavicle'), 'Spine3', J['clavi' + s], J['arm' + s])
    bone(b('UpperArm'), b('Clavicle'), J['arm' + s], J['elbow' + s])
    bone(b('Pauldron'), b('Clavicle'), J['arm' + s] + V(0, 0, .02), J['arm' + s] + V(.16 if s == 'L' else -.16, 0, .02))
    bone(b('Forearm'), b('UpperArm'), J['elbow' + s], J['wrist' + s])
    bone(b('Hand'), b('Forearm'), J['wrist' + s], J['hand' + s])
    for f, n in (('index', 'Index'), ('ring', 'Fingers'), ('thumb', 'Thumb')):
        p, _ = finger(f, s)
        bone(f'{n}1.{s}', b('Hand'), p[0], p[1])
        bone(f'{n}2.{s}', f'{n}1.{s}', p[1], p[3])
    bone(b('Thigh'), 'Hips', J['leg' + s], J['knee' + s])
    bone(b('Shin'), b('Thigh'), J['knee' + s], J['ankle' + s])
    bone(b('Foot'), b('Shin'), J['ankle' + s], J['toe' + s])
    bone(b('Toe'), b('Foot'), J['toe' + s], J['toeend' + s])
CH = {}
for n, sx in (('L', 1), ('C', 0), ('R', -1)):               # chains run down the middle of the simulated cloth
    CH['Cloak' + n] = [V(sx * x, ys if sx else yc, z) for x, ys, yc, z in ((.30, .19, .31, 2.12), (.40, .22, .40, 1.62), (.46, .27, .46, 1.12), (.53, .345, .51, .62), (.57, .42, .51, .19))]
CH['Tabard'] = [V(0, -.165 - .02 * i, 1.36 - .30 * i) for i in range(4)]
CH['TabardB'] = [V(0, .23, z) for z in (1.38, 1.13, .88, .64)]
for c, pts in CH.items():
    for i in range(len(pts) - 1):
        bone(f'{c}{i + 1}', ('Hips' if c[:6] == 'Tabard' else 'Spine3') if i == 0 else f'{c}{i}', pts[i], pts[i + 1])
HR = hand_frame('R')
WO = J['wristR'] + HR @ GRIP
WR = np.stack([-HR[:, 2], np.cross(HR[:, 0], -HR[:, 2]), HR[:, 0]], 1)      # weapon axes at rest: z along the thumb side, -x (edge) away from the palm heel
bone('Weapon', 'Hand.R', WO, WO + WR[:, 2] * .5)
BN = list(B)
BI = {n: i for i, n in enumerate(BN)}


# ---------------------------------------------------------------- weights
def chain_w(t, knots, names, soft):
    """names[i] owns t between knots[i-1] and knots[i]"""
    W = np.zeros((len(t), len(BN)))
    lo = np.zeros(len(t)) + 1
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
    return bt, best


def weights(bind, P, uv=None):
    P = np.asarray(P, float)
    z = P[:, 2]
    W = np.zeros((len(P), len(BN)))
    s = bind[-1]
    rigid = {'head': 'Head', 'hips': 'Hips', 'weapon': 'Weapon', 'chest': 'Spine3', 'chest,spine2': 'Spine3', 'pauldron' + s: 'Pauldron.' + s}
    if bind in rigid and uv is None:
        W[:, BI[rigid[bind]]] = 1
        if bind == 'hips':                                                    # low hip lames follow the thighs a little
            k = .45 * step(1.30, 1.05, z) * step(.03, .14, np.abs(P[:, 0]))
            W[:, BI['Hips']] = 1 - k
            W[P[:, 0] > 0, BI['Thigh.L']], W[P[:, 0] <= 0, BI['Thigh.R']] = k[P[:, 0] > 0], k[P[:, 0] <= 0]
    elif bind == 'rivets':
        W[z > 2.18, BI['Head']] = 1
        W[z <= 2.18, BI['Spine3']] = 1
    elif bind == 'spine':
        W = chain_w(z + .55 * np.minimum(P[:, 1] - .05, 0) * (z > 2.05), [1.50, 1.68, 1.84, 2.07, 2.20], ['Hips', 'Spine1', 'Spine2', 'Spine3', 'Neck', 'Head'], .06)
    elif bind in ('spine1,spine2', 'wraps'):
        W = chain_w(z, [1.49, 1.60], ['Hips', 'Spine1', 'Spine2'], .035)
    elif bind == 'cowl':
        W = chain_w(z - .5 * P[:, 1], [2.27], ['Spine3', 'Neck'], .10)
    elif bind[:3] == 'arm':
        t, _ = seg_t(P, [J['clavi' + s], J['arm' + s], J['elbow' + s], J['wrist' + s], J['wrist' + s] + unit(J['wrist' + s] - J['elbow' + s]) * .4])
        names = [n + s for n in ('Clavicle.', 'UpperArm.', 'Forearm.', 'Hand.')]
        W = chain_w(t, [.95, 2.0, 3.0], names, .16) if bind[:4] != 'armp' else chain_w(t, [.0, 1.84, 9], names, .004)
    elif bind[:4] == 'legp':
        K = J['knee' + s]
        W[:, BI['Thigh.' + s]] = np.where(z > K[2] + .115, 1, np.where(z > K[2] - .12, .5, 0))
        W[:, BI['Shin.' + s]] = 1 - W[:, BI['Thigh.' + s]]
    elif bind[:3] == 'leg':
        t, _ = seg_t(P, [J['leg' + s], J['knee' + s], J['ankle' + s]])
        W = chain_w(t, [.07, 1.0, 1.97], ['Hips', 'Thigh.' + s, 'Shin.' + s, 'Foot.' + s], .10)
    elif bind[:4] == 'foot':
        W = chain_w(-P[:, 1], [-J['toe' + s][1]], ['Foot.' + s, 'Toe.' + s], .03)
    elif bind[:4] == 'hand':
        W[:, BI['Hand.' + s]] = 1
        best = np.full(len(P), 9.)
        palm = np.linalg.norm(((P - J['wrist' + s]) @ hand_frame(s) / HS - (0, -.012, .052)) / (1.15, .62, 1.55), axis=1) - .046
        for f, n in (('index', 'Index'), ('mid', 'Fingers'), ('ring', 'Fingers'), ('pinky', 'Fingers'), ('thumb', 'Thumb')):
            pts, r = finger(f, s)
            t, d = seg_t(P, pts)
            m = (d < best) & (d < .040) & (t > .03) & (palm > -.004)
            best[m] = d[m]
            w = chain_w(t[m], [.0, 1.0], ['Hand.' + s, n + '1.' + s, n + '2.' + s], .10)
            W[m] = w
    elif bind in ('skirtL', 'skirtR', 'chest'):                    # loose cloth
        k = step(.08, .75, uv[:, 1])
        if bind == 'chest':
            W[:, BI['Spine3']], W[:, BI['Hips']] = 1 - step(1.75, 1.45, z), step(1.75, 1.45, z)
        else:
            W[:, BI['Hips']], W[:, BI['Thigh.' + s]] = 1 - .85 * k, .85 * k
    elif bind[:6] == 'tabard':
        c = 'Tabard' + bind[6:].replace('F', '')
        t, _ = seg_t(P, CH[c])
        W = chain_w(t, [.12, 1, 2], ['Hips', c + '1', c + '2', c + '3'], .3)
    elif bind == 'cloak':
        u = uv[:, 0] * -1 if P[uv[:, 0] > .5, 0].mean() < 0 else uv[:, 0]
        a = np.clip(1 - np.abs(np.stack([u - .72, u, u + .72], 1)) / .72, 0, 1)
        a[u > .72], a[u < -.72] = (1, 0, 0), (0, 0, 1)
        t = np.interp(z, [p[2] for p in CH['CloakC']][::-1], [4, 3, 2, 1, 0])
        for i, c in enumerate('LCR'):
            W += a[:, i:i + 1] * chain_w(t, [.10, 1, 2, 3], ['Spine3'] + [f'Cloak{c}{k}' for k in (1, 2, 3, 4)], .35)
    top = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, top, 1)
    w[w < .02] = 0
    assert (w.sum(1) > 0).all(), bind
    return top, w / w.sum(1, keepdims=True)


def skin(P, top, w, M):
    A = np.stack([M[n] for n in BN])
    H = np.c_[P, np.ones(len(P))]
    out = np.zeros_like(P, dtype=float)
    for k in range(4):
        m = w[:, k] > 0
        out[m] += w[m, k, None] * np.einsum('nij,nj->ni', A[top[m, k], :3], H[m])
    return out


# ---------------------------------------------------------------- pose solver
eul = lambda e: Rot.from_euler('xyz', e, degrees=True).as_matrix()            # world axes: x bow (+) / rear (-), y roll, z turn


def about(M, p, R):
    """turn the part carried by M by R around rest point p, in M's own space"""
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = p - R @ p
    return M @ T


tp = lambda M, p: M[:3, :3] @ p + M[:3, 3]


def frame(d, n):
    d = unit(d)
    n = unit(n - n.dot(d) * d)
    return np.stack([d, n, np.cross(d, n)], 1)


def place(R, p_rest, p_new):
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = p_new - R @ p_rest
    return M


def ik(M, a, b, c, root, target, pole):
    """two-bone solve in world space; a, b, c are rest joints, returns both bone matrices"""
    la, lb = np.linalg.norm(b - a), np.linalg.norm(c - b)
    v = target - root
    d = np.clip(np.linalg.norm(v), abs(la - lb) + .02, (la + lb) * .998)
    v = unit(v)
    p = unit(pole - pole.dot(v) * v)
    ca = (la * la + d * d - lb * lb) / (2 * la * d)
    mid = root + v * la * ca + p * la * np.sqrt(max(0, 1 - ca * ca))
    end = root + v * d
    rn = b - (a + (c - a) * ((b - a) @ (c - a)) / ((c - a) @ (c - a)))        # which way the joint points at rest
    f = lambda x, y, X, Y, r, n: place(frame(Y - X, n) @ frame(y - x, r).T, x, X)
    return f(a, b, root, mid, rn, p), f(b, c, mid, end, rn, p), end


def solve(c):
    """controls -> matrices. c keys: hips(pos offset) hipr spine neck head claviL/R, footL/R (offset), footrL/R, kneeL/R,
    wpos waxis wedge (weapon grip, blade direction, edge direction), lh (left-hand target or None for grip), grip2"""
    M = {'Root': np.eye(4)}
    H = np.eye(4)
    H[:3, 3] = c['hips']
    M['Hips'] = about(H, J['hips'], eul(c['hipr']))
    sp = np.asarray(c['spine'], float)
    for n, p, k in (('Spine1', 'Hips', .30), ('Spine2', 'Spine1', .35), ('Spine3', 'Spine2', .35)):
        M[n] = about(M[p], B[n][1], eul(sp * k))
    M['Neck'] = about(M['Spine3'], B['Neck'][1], eul(np.asarray(c['head']) * .4))
    M['Head'] = about(M['Neck'], B['Head'][1], eul(np.asarray(c['head']) * .6))
    for s in 'LR':
        M['Clavicle.' + s] = about(M['Spine3'], B['Clavicle.' + s][1], eul(c['clavi' + s]))
        L, K, A = J['leg' + s], J['knee' + s], J['ankle' + s]
        fr = eul(c['footr' + s])
        ball = J['toe' + s]
        FM = place(fr, ball, ball + c['foot' + s])                            # feet pivot on the ball
        M['Thigh.' + s], M['Shin.' + s], end = ik(M, L, K, A, tp(M['Hips'], L), tp(FM, A), V(.25 if s == 'L' else -.25, -1, 0) + M['Hips'][:3, :3] @ V(0, -.6, 0))
        M['Foot.' + s] = place(fr, A, end)
        tr = eul((min(0, c['footr' + s][0]) + max(0, c['footr' + s][0]) * step(.02, .16, float(c['foot' + s][2])), 0, c['footr' + s][2]))      # toes stay flat while the heel lifts
        M['Toe.' + s] = place(tr, ball, tp(M['Foot.' + s], ball))
    # weapon drives the hands
    wz = unit(np.asarray(c['waxis'], float))
    ed = np.asarray(c['wedge'], float)
    ed = unit(ed - ed.dot(wz) * wz)
    WM = np.stack([-ed, np.cross(wz, -ed), wz], 1)

    def hand(s, gp, R):
        """R: hand frame in the world; gp: where the fist centre goes"""
        wr = gp - R @ GRIP
        sh = tp(M['Clavicle.' + s], J['arm' + s])
        side = 1 if s == 'L' else -1
        up, fo, end = ik(M, J['arm' + s], J['elbow' + s], J['wrist' + s], sh, wr, M['Spine3'][:3, :3] @ np.asarray(c.get('elbow' + s, (side * .8, .55, -.6)), float))
        M['UpperArm.' + s], M['Forearm.' + s] = up, fo
        M['Hand.' + s] = place(R @ hand_frame(s).T, J['wrist' + s], end)
        q = Rot.from_matrix(M['Clavicle.' + s][:3, :3].T @ up[:3, :3])
        rest_dir = unit(J['elbow' + s] - J['arm' + s])
        q = Rot.from_rotvec(np.cross(rest_dir, q.apply(rest_dir)) / (np.linalg.norm(np.cross(rest_dir, q.apply(rest_dir))) + 1e-9) * np.arccos(np.clip(rest_dir @ q.apply(rest_dir), -1, 1)) * .5)
        M['Pauldron.' + s] = about(M['Clavicle.' + s], B['Pauldron.' + s][1], q.as_matrix())
        return end + R @ GRIP

    def fist(s, axis, gp):
        """hand frame that wraps a handle: thumb along axis, fingers pointing away from the shoulder"""
        sh = tp(M['Clavicle.' + s], J['arm' + s])
        z = gp - sh + V(0, 0, -.12)
        z = unit(z - z.dot(axis) * axis)
        y = np.cross(z, axis)
        return np.stack([axis, y, z], 1)

    def handed(R, s):          # the left hand frame is left-handed (mirrored)
        d = np.linalg.det(hand_frame(s))
        return R if np.linalg.det(R) * d > 0 else np.stack([R[:, 0], -R[:, 1], R[:, 2]], 1)
    R = handed(fist('R', wz, np.asarray(c['wpos'], float)), 'R')
    g = hand('R', np.asarray(c['wpos'], float), R)
    M['Weapon'] = place(WM @ WR.T, WO, g)
    k = c.get('grip2', 0)
    free = c['lh'] if c.get('lhspace', 1) == 0 else tp(M['Spine3'], np.asarray(c['lh'], float))
    gl = g - wz * .24
    RL = handed(fist('L', wz, gl), 'L')
    fz = unit(M['Spine3'][:3, :3] @ np.asarray(c.get('lhdir', (.1, -.45, -1)), float))
    fx = V(-.35, -1, 0) @ M['Spine3'][:3, :3].T
    fx = unit(fx - fx.dot(fz) * fz)
    RF = handed(np.stack([fx, np.cross(fz, fx), fz], 1), 'L')
    if k <= 0:
        RL = RF
    elif k < 1:
        r0, r1 = Rot.from_matrix(RF @ hand_frame('L').T), Rot.from_matrix(RL @ hand_frame('L').T)
        RL = (Rot.from_rotvec((r1 * r0.inv()).as_rotvec() * k) * r0).as_matrix() @ hand_frame('L')
    hand('L', free * (1 - k) + gl * k, RL)
    for s, cu in (('R', 1.), ('L', max(k, c.get('curlL', .15)))):
        ax = hand_frame(s)[:, 0]
        sg = np.sign(np.cross(ax, hand_frame(s)[:, 2]) @ -hand_frame(s)[:, 1])
        for n, a1, a2 in (('Index', 62, 88), ('Fingers', 66, 90), ('Thumb', 22, 48)):
            a = ax if n != 'Thumb' else unit(hand_frame(s) @ V(.3, 1. * 0 + .2, .9)) * -1
            sgn = sg if n != 'Thumb' else (1 if s == 'R' else -1) * -1
            for i, ang in ((1, a1), (2, a2)):
                p = f'{n}{i - 1}.{s}' if i == 2 else 'Hand.' + s
                M[f'{n}{i}.{s}'] = about(M[p], B[f'{n}{i}.{s}'][1], Rot.from_rotvec(a * sgn * np.radians(ang * cu)).as_matrix())
    for n in CH:                      # hang rigid; anim.py replaces this with springs
        for i in range(1, len(CH[n])):
            M[f'{n}{i}'] = M[B[f'{n}{i}'][0]]
    return M


NEUTRAL = dict(hips=(0, 0, 0), hipr=(0, 0, 0), spine=(0, 0, 0), head=(0, 0, 0), claviL=(0, 0, 0), claviR=(0, 0, 0), footL=(0, 0, 0), footR=(0, 0, 0), footrL=(0, 0, 0), footrR=(0, 0, 0),
               wpos=tuple(WO), waxis=tuple(WR[:, 2]), wedge=tuple(-WR[:, 0]), lh=tuple(J['wristL'] + hand_frame('L') @ GRIP), grip2=0)
