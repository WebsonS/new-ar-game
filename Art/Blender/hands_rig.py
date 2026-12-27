"""First-person arms: both hands of hands.py with finger bones, posed and animated in camera space, exported for Unity.
Usage: python hands_rig.py
Framed for a landscape screen (vertical field of view about 60 degrees). The model's origin is the camera. WeaponR and PotionL are bones with the axes of the weapons (tip +Z, cutting side +Y)."""
import json, os, sys
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
from hands import *
from hound_rig import YUP, smooth_weights

FPS = 30; f8 = lambda *v: np.array(v, float); unit = lambda v: np.asarray(v, float) / np.linalg.norm(v); S = np.diag([-1., 1, 1])
rv = lambda axis, deg: Rot.from_rotvec(unit(axis) * np.radians(deg)).as_matrix()
cam = lambda v: f8(-v[0], -v[2], v[1])                                                       # (right, up, forward) as the player sees it -> Blender; authored for the right hand, the left is mirrored

# ---------------------------------------------------------------- right-hand skeleton in hand space
J = {n: [f8(*p) for p in JO[n][0]] for n in JO}; AX = {}
for n in JO: x = f8(*JO[n][1]); t = J[n][3] - J[n][2]; AX[n] = x if (np.cross(x, t) @ f8(0, 0, 1) < 0) == (n != 'thumb') else -x
AX['thumb'] = unit(AX['thumb']); AX['thumb'] *= np.sign(-(np.cross(AX['thumb'], J['thumb'][3] - J['thumb'][1]) @ f8(1, 0, .3)))      # + bends towards the palm
BONES = [('Forearm', None, f8(0, .26, 0), f8(0, 0, 0)), ('Hand', 'Forearm', f8(0, 0, 0), f8(0, -.09, .004))]
for n in JO: BONES += [(f'{n.title()}{k + 1}', 'Hand' if k == 0 else f'{n.title()}{k}', J[n][k], J[n][k + 1]) for k in range(3)]
NM = [b[0] for b in BONES]; IX = {n: i for i, n in enumerate(NM)}
ROD_A = unit((1, -.52, -.06)); ROD_C = unit(f8(-.1, -1, -.25) - ROD_A * (f8(-.1, -1, -.25) @ ROD_A)); ROD = np.stack([np.cross(ROD_C, ROD_A), ROD_C, ROD_A], 1)       # the weapon's axes in hand space


def finger_fk(n, q):
    """q = knuckle bend, sideways, middle, tip (degrees, on top of the rest pose); the thumb takes a rotation vector, then two bends."""
    P, x = J[n], AX[n]; R = Rot.from_rotvec(np.radians(q[:3])).as_matrix() if n == 'thumb' else rv((0, 0, 1), q[1]) @ rv(x, q[0]); a, b = (q[3], q[4]) if n == 'thumb' else (q[2], q[3])
    R2 = R @ rv(x, a); R3 = R2 @ rv(x, b); p1 = P[0] + R @ (P[1] - P[0]); p2 = p1 + R2 @ (P[2] - P[1]); return (R, R2, R3), (P[0], p1, p2, p2 + R3 @ (P[3] - P[2]))


def off_rod(p, g): d = p - g; return np.linalg.norm(d - np.outer(d @ ROD_A, ROD_A), axis=1)
def grasp(R):
    """Close the hand round a handle of radius R (metres). Returns the handle centre and all finger angles."""
    g = f8(.000, -.0775, -.0065 - R); out = {}; u = np.linspace(0, 1, 5)[:, None]
    for i, n in enumerate(FINGERS):
        r = RAD[i]; pad = -.0010
        def cost(q):
            _, P = finger_fk(n, (q[0], -SPLAY[i] * .7, q[1], q[2])); e = [off_rod(a + (b - a) * u, g) - R - r * k - o for a, b, k, o in ((P[0], P[1], .95, pad), (P[1], P[2], .85, -.0015), (P[2], P[3], .78, -.0025))]; e = np.concatenate([e[0][2:], e[1], e[2]]); return np.append(np.where(e < 0, e * 3, e) * 1000, [(q[2] - q[1] * .6) * .02])
        q = least_squares(cost, (55, 60, 35), bounds=((5, 5, 20), (95, 112, 85))).x; out[n] = f8(q[0], -SPLAY[i] * .7, q[1], q[2])
    return g, wrap_thumb(out, R, g)


def wrap_thumb(out, R=None, g=None, over=(.55, .45)):
    """Lay the thumb over the middle joints of index and middle finger."""
    Pi, Pm = finger_fk('index', out['index'])[1], finger_fk('middle', out['middle'])[1]; u = np.linspace(0, 1, 5)[:, None]; mid = (Pi[1] + Pi[2]) / 2 if g is None else (Pi[2] + Pi[3]) / 2 - ROD_A * .003; c = np.mean([*Pi, *Pm], 0); w = unit(mid - (g + ROD_A * ((mid - g) @ ROD_A) if g is not None else c)); aim = mid * over[0] + (mid if g is not None else (Pm[1] + Pm[2]) / 2) * over[1] + w * (RAD[0] * .8 + (.0088 if g is None else .0070))
    def cost(q):
        P = finger_fk('thumb', q)[1]; T = np.vstack([a + (b - a) * u for a, b in zip(P[1:], P[2:])]); e = [(P[3] - aim) * 1000 * 1.2, q[:3] * .05, (q[3:] - f8(22, 28)) * .06]
        for F, r in ((Pi, RAD[0]), (Pm, RAD[1])): e.append(np.concatenate([np.minimum(seg(T, a, b) - r * .9 - .0092, 0) for a, b in zip(F, F[1:])]) * 1500)
        if g is not None: e.append(np.minimum(off_rod(T, g) - R - .0095, 0) * 1500)
        return np.concatenate(e)
    best = min((least_squares(cost, s, bounds=((-50, -5, -45, -10, -10), (50, 80, 45, 65, 75))) for s in ((0, 30, 0, 20, 25), (-20, 45, 20, 20, 25), (10, 40, -20, 30, 30))), key=lambda r: r.cost); out['thumb'] = best.x; return out


g_, GRIP = grasp(.0172); gb_, BOTTLE = grasp(.0255)
FIST = {n: f8(66 + 2 * i, -SPLAY[i] * .95, 86, 52) for i, n in enumerate(FINGERS)}; wrap_thumb(FIST)
REST = {n: f8(14 + 5 * i, -SPLAY[i] * .4, 20 + 5 * i, 10 + 3 * i) for i, n in enumerate(FINGERS)}; REST['thumb'] = f8(0, 0, 0, 4, 6)
LOOSE = {n: f8(38 + 7 * i, -SPLAY[i] * .8, 40 + 5 * i, 22 + 3 * i) for i, n in enumerate(FINGERS)}; LOOSE['thumb'] = f8(0, 14, 4, 14, 18)
FLAT = {n: f8(-6 + 2 * i, -SPLAY[i] * .5, 2 + 3 * i, 2) for i, n in enumerate(FINGERS)}; FLAT['thumb'] = f8(0, -8, 0, 0, 4)
HANDS = dict(loose=LOOSE, flat=FLAT, fist=FIST, grip=GRIP, bottle=BOTTLE, rest=REST); vec = lambda h: np.concatenate([HANDS[h][n] for n in JO]); CUT = np.cumsum([0, 4, 4, 4, 4, 5])


# ---------------------------------------------------------------- poses: (anchor, first axis, second axis, elbow direction, fingers)
def fist(pos, fwd, back, elbow, h='fist'): y = -unit(cam(fwd)); z = cam(back); z = unit(z - y * (z @ y)); return cam(pos), np.stack([np.cross(y, z), y, z], 1), unit(cam(elbow)), vec(h), 0.
def hold(pos, tip, edge, elbow, h='grip'):
    """edge None: the wrist stays straight, so the cutting side follows from the forearm."""
    a = unit(cam(tip)); c = cam(edge) if edge else -unit(cam(elbow)); c = unit(c - a * (c @ a)); return cam(pos), np.stack([np.cross(c, a), c, a], 1) @ ROD.T, unit(cam(elbow)), vec(h), 1. if h == 'grip' else 2.
GUARD = fist((.128, -.135, .42), (-.22, .42, .88), (.30, .90, -.30), (.42, -.62, -.66)); GUARD2 = fist((.118, -.122, .39), (-.22, .50, .84), (.30, .90, -.30), (.42, -.66, -.62)); LOW = fist((.190, -.225, .43), (-.30, .20, .93), (.45, .88, -.2), (.42, -.55, -.72), 'loose'); LOWF = fist((.150, -.170, .40), (-.20, .30, .93), (.35, .9, -.2), (.42, -.60, -.66)); AWAY = fist((.215, -.245, .40), (-.30, .20, .93), (.45, .88, -.2), (.42, -.55, -.72), 'loose')
HIT = fist((.004, -.048, .54), (-.24, .30, 1), (.24, .95, -.2), (.46, -.62, -.64)); SNAP = fist((.032, -.085, .49), (-.24, .36, .95), (.26, .93, -.25), (.45, -.62, -.65))
COVER = fist((.078, -.020, .35), (-.34, .92, .16), (.86, .22, -.46), (.36, -.92, -.16)); COVER2 = fist((.086, -.042, .33), (-.34, .92, .16), (.86, .22, -.46), (.36, -.92, -.16))
TUCK = fist((.100, -.060, .35), (-.32, .90, .26), (.84, .28, -.46), (.38, -.90, -.22)); BRACE = fist((.118, -.020, .395), (-.12, 1, .10), (.10, .10, -1), (.40, -.90, -.18), 'flat')
HOLD = hold((.150, -.165, .46), (-.26, 1, .50), None, (.50, -.40, -.77))
# Swings: wind-up, fast arc, carry past the centre, settle. (frame, grip position, blade tip, side that should lead, elbow)
def lead(pos, tip, want, elbow, most=56):
    """The blade turned about its own length so that `want` leads, as far as a human wrist allows (most degrees of bend)."""
    if want is None: return hold(pos, tip, None, elbow)
    a = unit(cam(tip)); w = cam(want); u = unit(np.cross(a, w)); v = np.cross(u, a); e = unit(cam(elbow)); C = [np.cos(t) * v + np.sin(t) * u for t in np.radians(np.arange(-180, 180, 4))]
    H = [np.stack([np.cross(c, a), c, a], 1) @ ROD.T for c in C]; b = np.degrees([np.arccos(np.clip(h[:, 1] @ e, -1, 1)) for h in H]); i = np.argmin(b) if b.min() > most else max(np.flatnonzero(b <= most), key=lambda k: C[k] @ unit(w)); return cam(pos), H[i], e, vec('grip'), 1.
SW = lambda *k: [(0, HOLD)] + [(f, lead(p, t, c, e)) for f, p, t, c, e in k]
S1 = SW((2, (.200, -.070, .43), (.35, 1, .10), None, (.60, -.60, -.53)), (3.3, (.222, -.040, .41), (.70, .80, -.08), None, (.62, -.62, -.48)), (4.2, (.140, -.035, .52), (.50, .55, .72), (-1, 0, .3), (.68, -.42, -.60)), (5, (.020, -.060, .59), (-.12, .28, 1), (-1, -.3, 0), (.72, -.32, -.62)),
        (6, (-.100, -.105, .54), (-.85, .06, .60), (-.4, -.5, .3), (.76, -.34, -.55)), (7.5, (-.165, -.140, .47), (-1, -.06, .16), (-.2, 0, 1), (.82, -.40, -.42)), (10, (-.180, -.150, .45), (-1, -.12, .08), (-.2, 0, 1), (.82, -.42, -.40)), (14.5, (.040, -.185, .44), (-.75, .75, .40), None, (.62, -.46, -.64)), (17.5, (.160, -.176, .455), (-.18, 1, .42), None, (.50, -.40, -.77)))
S2 = SW((2.2, (-.060, -.135, .44), (-.90, .48, .15), None, (.76, -.48, -.44)), (3.5, (-.130, -.150, .43), (-1, .10, .10), None, (.80, -.44, -.40)), (4.3, (-.070, -.125, .53), (-.75, .15, .70), (.2, 1, .2), (.70, -.50, -.50)), (5, (.040, -.085, .59), (-.10, .35, 1), (.3, 1, 0), (.55, -.62, -.56)),
        (6, (.150, -.035, .53), (.55, .72, .55), (.2, .6, .3), (.46, -.74, -.50)), (7.5, (.205, -.005, .46), (.80, .75, .02), None, (.46, -.76, -.46)), (10, (.215, -.010, .45), (.82, .70, -.05), None, (.46, -.76, -.46)), (14.5, (.185, -.110, .45), (.15, 1, .30), None, (.50, -.58, -.64)), (17.5, (.143, -.160, .465), (-.32, 1, .55), None, (.50, -.40, -.77)))
S3 = SW((3, (.160, -.020, .44), (.12, 1, .02), None, (.46, -.80, -.38)), (6, (.125, .070, .42), (.25, .90, -.45), None, (.40, -.86, -.30)), (7.5, (.120, .082, .42), (.27, .85, -.52), None, (.40, -.86, -.30)), (8.3, (.090, .060, .51), (.05, 1, .30), None, (.46, -.70, -.54)), (9, (.050, -.045, .59), (-.14, .75, .75), (-.2, -1, .4), (.42, -.36, -.83)),
        (10, (.020, -.155, .55), (-.42, .26, .88), (-.1, -1, .4), (.36, -.12, -.93)), (11.3, (.010, -.182, .525), (-.52, .10, .85), (-.1, -1, .4), (.36, -.09, -.93)), (13, (.014, -.162, .535), (-.46, .24, .86), (-.1, -1, .4), (.36, -.12, -.93)), (16, (.014, -.171, .53), (-.50, .18, .86), (-.1, -1, .4), (.36, -.11, -.93)), (21, (.105, -.185, .455), (-.45, .88, .50), None, (.52, -.42, -.75)), (24, (.158, -.172, .455), (-.20, 1, .44), None, (.50, -.40, -.77)))
OFF = lambda a, T: [(0, LOW), (a, FWD), (a + 2.4, BACK), (a + 5, BACK), (T - 3, LOW), (T, LOW)]          # the off hand reaches out in the wind-up and is pulled back by the strike
FWD = fist((.155, -.150, .47), (-.24, .42, .88), (.45, .85, -.2), (.42, -.62, -.66), 'loose'); BACK = fist((.245, -.200, .36), (-.24, .45, .86), (.55, .8, -.2), (.40, -.70, -.60))
WARD = hold((.088, -.075, .40), (-1, .30, .12), (.35, 1, .30), (.42, -.80, -.42)); WARD2 = hold((.092, -.092, .42), (-1, .30, .12), (.35, 1, .30), (.42, -.80, -.42))
SHOW = hold((.040, -.110, .36), (-.10, 1, .10), (-.65, -.05, 1), (.50, -.80, -.35), 'bottle'); SIP = hold((.020, -.085, .245), (-.12, .42, -.90), (-.70, .75, .35), (.66, -.72, .22), 'bottle'); SIP2 = hold((.018, -.066, .235), (-.10, .05, -1), (-.70, .80, .15), (.66, -.72, .22), 'bottle')
REACH = hold((.115, -.300, .36), (-.10, 1, .10), (-.65, -.05, 1), (.45, -.85, -.30), 'bottle')
SPACE = {0: g_, 1: g_, 2: gb_}


def path(keys, T, loop=False, breathe=1.):
    """Smooth key poses, with no wrist bent past 58 degrees, into per-frame (rotation of forearm and hand, wrist position, finger angles)."""
    t = f8(*[k for k, _ in keys]); P = [p for _, p in keys]; at = np.arange(T + 1.); cv = lambda v: PchipInterpolator(t, np.array(v))(np.clip(at, t[0], t[-1])) if len(t) > 1 else np.repeat(np.array(v), T + 1, 0)
    pos, y, z, el, fg = cv([p[0] for p in P]), cv([p[1][:, 1] for p in P]), cv([p[1][:, 2] for p in P]), cv([p[2] for p in P]), cv([p[3] for p in P]); g = cv([SPACE[int(p[4])] for p in P]); out = []
    for i in range(T + 1):
        b = 2 * np.pi * i / T; k = breathe * (1 if loop else np.sin(np.pi * i / T)); yy = unit(y[i]); zz = unit(z[i] - yy * (z[i] @ yy)); H = np.stack([np.cross(yy, zz), yy, zz], 1)
        if loop: H = Rot.from_rotvec(np.radians(f8(1.3 * np.sin(b + .8), .7 * np.sin(b + 2), .8 * np.sin(b + 1.4)) * k)).as_matrix() @ H
        p = pos[i] + (f8(.0016 * np.sin(b + .5), .0022 * np.sin(b + 1.2), .0052 * np.sin(b)) * k if loop else 0); e = unit(el[i]); c = np.degrees(np.arccos(np.clip(e @ H[:, 1], -1, 1))); e = rv(np.cross(H[:, 1], e), 58) @ H[:, 1] if c > 58 else e; up = H[:, 2] * .55 + unit(H[:, 2] - e * (H[:, 2] @ e)) * .45; up = unit(up - e * (up @ e)); A_ = np.stack([np.cross(e, up), e, up], 1)
        q = fg[i] + (np.sin(b + np.arange(21) * .3) * .9 * k if loop else 0); out.append((A_, H, p - H @ g[i], q))
    return out


L_, R_ = 'L', 'R'
CLIPS = dict(                                                                                   # frames at 30 per second: right-hand keys, left-hand keys, loop, frame of full reach
    Idle=(90, [(0, GUARD)], [(0, GUARD2)], True, None),
    PunchR=(13, [(0, GUARD), (1, SNAP), (2.6, HIT), (4, HIT), (8, SNAP), (13, GUARD)], [(0, GUARD2), (3, TUCK), (5, TUCK), (13, GUARD2)], False, 3),
    PunchL=(13, [(0, GUARD), (3, TUCK), (5, TUCK), (13, GUARD)], [(0, GUARD2), (1, SNAP), (2.6, HIT), (4, HIT), (8, SNAP), (13, GUARD2)], False, 3),
    Block=(60, [(0, COVER)], [(0, COVER2)], True, None),
    Drink=(39, [(0, GUARD), (10, LOWF), (28, LOWF), (39, GUARD)], [(0, GUARD2), (5, REACH), (11, SHOW), (13, SHOW), (18, SIP), (26, SIP2), (33, REACH), (39, GUARD2)], False, 20),
    HoldIdle=(90, [(0, HOLD)], [(0, LOW)], True, None),
    Swing1=(20, S1 + [(20, HOLD)], OFF(3.2, 20), False, 5),
    Swing2=(20, S2 + [(20, HOLD)], [(0, LOW), (3.2, BACK), (5.6, FWD), (8.5, FWD), (17, LOW), (20, LOW)], False, 5),
    Swing3=(27, S3 + [(27, HOLD)], OFF(7, 27), False, 9),
    HoldBlock=(60, [(0, WARD)], [(0, BRACE)], True, None),
    HoldDrink=(39, [(0, HOLD)], [(0, LOW), (5, REACH), (11, SHOW), (13, SHOW), (18, SIP), (26, SIP2), (33, REACH), (39, LOW)], False, 20))


# ---------------------------------------------------------------- both arms as one skeleton
ALL, PAR, HEAD, TAIL, ZAX = ['Root'], [-1], [f8(0, 0, 0)], [f8(0, -.05, 0)], [f8(0, 0, 1)]
for s, M in (('R', np.eye(3)), ('L', S)):
    o = len(ALL)
    for n, p, h, t in BONES: ALL.append(n + s); PAR.append(0 if p is None else o + IX[p]); HEAD.append(M @ h); TAIL.append(M @ t); ZAX.append(f8(0, 0, 1) if n != 'Thumb' else f8(1, 0, 1))
    c = g_ if s == 'R' else S @ gb_; k = M @ ROD; ALL.append('WeaponR' if s == 'R' else 'PotionL'); PAR.append(o + IX['Hand']); HEAD.append(c); TAIL.append(c + k[:, 1] * .05); ZAX.append(k[:, 2])
HEAD, TAIL = np.array(HEAD), np.array(TAIL); NB = len(ALL); ARM = len(BONES) + 1


def solve(keys):
    """Global rotation and head position of every bone, per frame."""
    T, r, l, loop, _ = keys; Q = np.tile(np.eye(3), (T + 1, NB, 1, 1)); X = np.tile(HEAD, (T + 1, 1, 1))
    for o, side, M in ((1, r, np.eye(3)), (1 + ARM, l, S)):
        for i, (A_, H, w, q) in enumerate(path(side, T, loop)):
            put = lambda k, R, x: (Q.__setitem__((i, o + k), M @ R @ M), X.__setitem__((i, o + k), M @ x)); put(0, A_, w + A_ @ f8(0, .26, 0)); put(1, H, w); put(len(BONES), H, w + H @ (g_ if o == 1 else gb_))
            for j, n in enumerate(JO):
                Rs, P = finger_fk(n, q[CUT[j]:CUT[j + 1]])
                for k in range(3): put(IX[f'{n.title()}{k + 1}'], H @ Rs[k], w + H @ P[k])
    return Q, X


def weights(V, F, part):
    W = np.zeros((len(V), NB)); fore = sstep(-.004, .020, V[:, 1]) if part in ('hand', 'strap') else np.full(len(V), float(part == 'sleeve')); col = lambda n: 1 + IX[n]; fing = np.zeros((len(V), 5, 3)); d = np.empty((len(V), 5))
    if part in ('hand', 'nails'):
        for j, n in enumerate(JO):
            P = J[n]; base = P[0] + (f8(0, .02, 0) if n != 'thumb' else 0); d[:, j] = np.min([seg(V, a, b) for a, b in ((base, P[0] + 1e-6), (P[0], P[1]), (P[1], P[2]), (P[2], P[3]))], 0) / ((*RAD, .0125)[j] / .010)
            w = []
            for k, r in ((0, .0085 if n != 'thumb' else .016), (1, .0055 if n != 'thumb' else .008), (2, .0046 if n != 'thumb' else .006)): b = unit(unit(P[k + 1] - P[k]) + (unit(P[k] - P[k - 1]) if k else (f8(0, -1, 0) if n != 'thumb' else unit(P[1] - P[0])))); w.append(sstep(-r, r, (V - P[k]) @ b - (.010 if n == 'thumb' and k == 0 else 0)))
            fing[:, j] = np.stack([w[0] * (1 - w[1]), w[0] * w[1] * (1 - w[2]), w[0] * w[1] * w[2]], 1)
        a = np.exp(-(d - d.min(1, keepdims=True)) / (.0016 if part == 'hand' else .0001)); a /= a.sum(1, keepdims=True); fing *= a[:, :, None]
        for j, n in enumerate(JO):
            for k in range(3): W[:, col(f'{n.title()}{k + 1}')] = fing[:, j, k]
    if part == 'hand': W[:, 1 + IX['Hand']] = 1 - W.sum(1); W = np.maximum(smooth_weights(V, F, W, np.full(len(V), .0030)), 0); W[:, 1 + IX['Hand']] = 0
    W[:, 1 + IX['Hand']] = np.maximum(1 - W.sum(1), 0); W *= (1 - fore)[:, None]; W[:, 1 + IX['Forearm']] += fore; W[W < .015] = 0; k = np.argsort(-W, 1)[:, :4]; X = np.zeros_like(W); np.put_along_axis(X, k, np.take_along_axis(W, k, 1), 1); return X / X.sum(1, keepdims=True)


def export():
    import bpy
    from mathutils import Matrix, Vector
    z = np.load(f'{TMP}/game.npz'); Vs, Fs, Us, Ws, n = [], [], [], [], 0
    for p in BUDGET:
        v, f, u = z[p + '_0'].astype(float), z[p + '_1'], z[p + '_2'].reshape(-1, 3, 2); w = weights(v, f, p); v = v.copy()
        if p == 'sleeve': v[:, 1] += np.maximum(v[:, 1] - .18, 0) * .55                            # long enough to leave the screen in a full punch
        for M, o in ((np.eye(3), 0), (S, ARM)):
            Vs.append(v @ M); Fs.append((f if not o else f[:, ::-1]) + n); Us.append(u if not o else u[:, ::-1]); n += len(v); W = np.zeros_like(w); W[:, 1 + o:1 + o + ARM] = w[:, 1:1 + ARM]; Ws.append(W)
    V, F, U, W = map(np.vstack, (Vs, Fs, Us, Ws)); np.savez(f'{TMP}/rig.npz', V=V, F=F, W=W)
    sc = reset(); sc.render.fps = FPS; sc.unit_settings.system = 'METRIC'; a = bpy.data.armatures.new('HandsRig'); arm = bpy.data.objects.new('HandsRig', a); sc.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for i, b in enumerate(ALL): e = a.edit_bones.new(b); e.head, e.tail = Vector(YUP @ HEAD[i]), Vector(YUP @ TAIL[i]); e.parent = a.edit_bones[ALL[PAR[i]]] if PAR[i] >= 0 else None; e.use_connect = False; e.align_roll(Vector(YUP @ ZAX[i]))
    bpy.ops.object.mode_set(mode='OBJECT'); o = uv_object('Hands', V @ YUP.T, F, U); o.data.materials.append(bpy.data.materials.new('M_Hands'))
    for i, b in enumerate(ALL):
        g = o.vertex_groups.new(name=b)
        for w in np.unique(W[:, i].round(4)):
            if w > 0: g.add(np.flatnonzero(W[:, i].round(4) == w).tolist(), float(w), 'REPLACE')
    o.parent = arm; o.modifiers.new('rig', 'ARMATURE').object = arm; arm.matrix_world = Matrix.Rotation(np.pi / 2, 4, 'X')
    B0 = np.array([a.bones[b].matrix_local for b in ALL]); C4 = np.eye(4); C4[:3, :3] = YUP; Z0 = np.linalg.inv(C4) @ B0; ad = arm.animation_data_create(); t0 = 1; meta = {}
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    for name, key in CLIPS.items():
        Q, X = solve(key); T = len(Q); M = np.tile(np.eye(4), (T, NB, 1, 1)); M[:, :, :3, :3] = Q; M[:, :, :3, 3] = X - np.einsum('tbij,bj->tbi', Q, HEAD); M = M @ Z0[None]; act = bpy.data.actions.new(name); ad.action = act
        for i, b in enumerate(ALL):
            j = PAR[i]; loc = np.linalg.inv(np.linalg.inv(Z0[j]) @ Z0[i])[None] @ np.linalg.inv(M[:, j]) @ M[:, i] if j >= 0 else np.linalg.inv(Z0[i])[None] @ M[:, i]; q = np.array([Matrix(x[:3, :3]).to_quaternion() for x in loc])
            for k in range(1, T): q[k] *= np.sign(q[k] @ q[k - 1]) or 1
            for pth, val in (('location', loc[:, :3, 3]), ('rotation_quaternion', q)):
                for c in range(val.shape[1]): fc = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{pth}', index=c, group_name=b); fc.keyframe_points.add(T); fc.keyframe_points.foreach_set('co', np.stack([np.arange(T, dtype=float), val[:, c]], 1).ravel()); fc.keyframe_points.foreach_set('interpolation', [1] * T); fc.update()
        slot = ad.action_slot; ad.action = None; tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, t0, act); st.name = name
        if slot: st.action_slot = slot
        t0 += T + 10; meta[name] = dict(length=round(key[0] / FPS, 3), loop=key[3], **({} if key[4] is None else {'hit' if 'Drink' not in name else 'sip': round(key[4] / FPS, 3)}))
    sc.frame_start, sc.frame_end = 1, t0
    for x in sc.objects: x.select_set(x in (arm, o))
    bpy.ops.export_scene.fbx(filepath=OUT + '/Hands.fbx', use_selection=True, object_types={'MESH', 'ARMATURE'}, axis_forward='-Z', axis_up='Y', global_scale=1, apply_scale_options='FBX_SCALE_ALL', bake_space_transform=False, mesh_smooth_type='OFF', use_tspace=False, add_leaf_bones=False, use_armature_deform_only=False, bake_anim=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0, path_mode='STRIP')
    meta['Drink']['potion_visible'] = meta['HoldDrink']['potion_visible'] = [round(5 / FPS, 3), round(33 / FPS, 3)]
    json.dump(dict(fps=FPS, origin='the camera: parent under it with no offset', sockets=dict(WeaponR='any weapon, no offset', PotionL='Weapons/Potion, no offset'), clips=meta), open(OUT + '/README_timings.json', 'w'), indent=1); print('tris', len(F), 'bones', NB, 'clips', len(CLIPS))


if __name__ == '__main__':
    for n, h in HANDS.items(): print(n, {k: v.round(0).tolist() for k, v in h.items()})
    for n, (T, r, l, _, _) in CLIPS.items():
        for s, k in (('R', r), ('L', l)): b = [np.degrees(np.arccos(np.clip(H[:, 1] @ A_[:, 1], -1, 1))) for A_, H, _, _ in path(k, T)]; print(f'{n}{s} wrist bend up to {max(b):.0f}', end='; ')
    print(); export()
