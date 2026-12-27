"""Cinderhide rig, clips and export.  python cinderhide_rig.py build | clips | export | sheet Clip:f,f/Clip:f out.png [az] | game | reel
Walks on four legs; rears into a hunched fighting stance so its head and swipes are at the player's eye level."""
import os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cinderhide import *

DST = os.path.join(ART, 'Cinderhide'); NAME = 'Cinderhide'
F_, H_ = {k: D(*v) for k, v in FORE.items()}, {k: D(*v) for k, v in HIND.items()}
L_ = lambda p, s: D(p[0] * s, p[1], p[2])
BONES = [('root', None, D(0, 0, 0), D(0, -.3, 0)), ('pelvis', 'root', D(0, .56, 1.04), D(0, .86, .96)), ('tail', 'pelvis', D(0, .84, .97), D(0, .93, .91)),
         ('spine1', 'pelvis', D(0, .56, 1.04), D(0, .12, 1.12)), ('spine2', 'spine1', D(0, .12, 1.12), D(0, -.33, 1.22)), ('chest', 'spine2', D(0, -.33, 1.22), D(0, -.66, 1.19)),
         ('neck', 'chest', D(0, -.70, 1.17), D(0, -.97, 1.13)), ('head', 'neck', hs((0, -1.0, 1.13)), hs((0, -1.39, 1.09))), ('jaw', 'head', hs(JAW_HINGE) * D(0, 1, 1), hs((0, -1.29, .875))),
         ('ear.L', 'head', hs((.155, -1.0, 1.31)), hs((.17, -1.0, 1.40))), ('ear.R', 'head', hs((-.155, -1.0, 1.31)), hs((-.17, -1.0, 1.40)))]
for s, n in ((1, 'L'), (-1, 'R')):
    BONES += [(f'scapula.{n}', 'chest', D(s * .16, -.42, 1.22), L_(F_['S'], s)), (f'upperarm.{n}', f'scapula.{n}', L_(F_['S'], s), L_(F_['E'], s)), (f'forearm.{n}', f'upperarm.{n}', L_(F_['E'], s), L_(F_['W'], s)),
              (f'hand.{n}', f'forearm.{n}', L_(F_['W'], s), L_(F_['P'], s) + D(0, -.16, 0)), (f'thigh.{n}', 'pelvis', L_(H_['H'], s), L_(H_['K'], s)), (f'shin.{n}', f'thigh.{n}', L_(H_['K'], s), L_(H_['A'], s)),
              (f'foot.{n}', f'shin.{n}', L_(H_['A'], s), L_(H_['P'], s) + D(0, -.12, 0))]
SK = Skeleton(BONES); IX = SK.IX
COUNTS = None


def load_low():
    z = np.load(TMP + '/bake_low.npz'); parts = list(BUDGET); V, F, UV, P = [], [], [], []; n = 0
    for k, p in enumerate(parts): v, f, uv = z[f'{p}_0'], z[f'{p}_1'], z[f'{p}_2']; V.append(v); F.append(f + n); UV.append(uv); P.append(np.full(len(v), k)); n += len(v)
    return np.vstack(V), np.vstack(F), np.vstack(UV), np.concatenate(P), parts


def skin(V, F, pid, parts):
    W = np.zeros((len(V), SK.NB)); M = {p: pid == k for k, p in enumerate(parts)}; flesh = M['body'] | M['head']
    i = np.flatnonzero(flesh); remap = -np.ones(len(V), int); remap[i] = np.arange(len(i)); Ff = F[flesh[F].all(1)]; Vf = V[i]
    side = lambda s: (lambda V: 3 * (V[:, 0] * s < -.03))
    R = {'pelvis': .28, 'tail': .10, 'spine1': .33, 'spine2': .36, 'chest': .34, 'neck': .26, 'head': (.20, lambda V: 2 * (V[:, 1] > -.95)), 'jaw': (.08, lambda V: 9 * (V[:, 1] > -1.0))}
    for s, n in ((1, 'L'), (-1, 'R')):
        R.update({f'scapula.{n}': (.20, side(s)), f'upperarm.{n}': (.16, side(s)), f'forearm.{n}': (.12, side(s)), f'hand.{n}': (.10, side(s)), f'thigh.{n}': (.19, side(s)), f'shin.{n}': (.11, side(s)), f'foot.{n}': (.09, side(s))})
    sig = .07 - .035 * sstep(.75, .35, Vf[:, 2]) * (np.abs(Vf[:, 0]) > .12)
    Wf = nearest_bone_weights(SK, Vf, remap[Ff], R, sig)
    # jaw: below the mouth line, in front of the hinge (head coordinates), blended
    q = hinv(Vf); jw = sstep(.99, .95, q[:, 2] + .04 * sstep(-1.12, -1.36, q[:, 1])) * sstep(-1.04, -1.12, q[:, 1]) * (np.abs(q[:, 0]) < .17) * (q[:, 2] > .80)
    Wf *= (1 - jw)[:, None]; Wf[:, IX['jaw']] += jw; W[i] = top4(Wf)
    T = cKDTree(Vf)
    for p in ('tufts',):                                                                     # each clump copies the skin under its root
        m = np.flatnonzero(M[p]); f = F[M[p][F].all(1)]; l = components(f - m[0], len(m)) if len(f) else np.zeros(len(m), int)
        for c in np.unique(l):
            k = m[l == c]; W[k] = Wf[T.query(V[k])[1]].mean(0)
    def rigid(p, pick):
        m = np.flatnonzero(M[p]); f = F[M[p][F].all(1)] - m[0]; l = components(f, len(m))
        for c in np.unique(l): k = m[l == c]; W[k] = 0; W[k, IX[pick(V[k].mean(0))]] = 1
    near = lambda c, names: min(names, key=lambda n: seg(c[None], SK.h(n), SK.t(n))[0])
    rigid('claws', lambda c: near(c, ['hand.L', 'hand.R', 'foot.L', 'foot.R']))
    rigid('shards', lambda c: near(c, ['spine1', 'spine2', 'chest', 'neck', 'head', 'forearm.L', 'forearm.R', 'upperarm.L', 'upperarm.R']))
    rigid('eyes', lambda c: 'head'); rigid('teeth', lambda c: 'jaw' if hinv(c)[2] < .955 else 'head')
    return top4(W)


def build():
    V, F, UV, pid, parts = load_low(); W = skin(V, F, pid, parts); np.savez(TMP + '/rig.npz', V=V, F=F, UV=UV, W=W, pid=pid); print('  verts', len(V), 'tris', len(F), 'bones', SK.NB, 'max influences', int((W > 0).sum(1).max()))


# ---------------------------------------------------------------- poses
HOMEF = {s: L_(F_['W'], s) for s in (1, -1)}; HOMEH = {s: L_(H_['A'], s) for s in (1, -1)}
BASE = dict(root=D(0, 0, 0), yaw=0., pel=D(0, 0, 0), sp1=D(0, 0, 0), sp2=D(0, 0, 0), chest=D(0, 0, 0), neck=D(0, 0, 0), head=D(0, 0, 0), jaw=4., ear=0., tail=D(0, 0, 0),
            fL=HOMEF[1], fR=HOMEF[-1], hL=HOMEH[1], hR=HOMEH[-1], ikL=1., ikR=1., uaL=D(0, 0, 0), faL=D(0, 0, 0), paL=D(0, 0, 0), uaR=D(0, 0, 0), faR=D(0, 0, 0), paR=D(0, 0, 0),
            scL=D(0, 0, 0), scR=D(0, 0, 0), hpL=0., hpR=0., fpL=0., fpR=0., rr=0., ihL=1., ihR=1.)


def posefn(v, f=0, c=None):
    v = {**BASE, **v}
    e = lambda k: E(*v[k]); rot = {'root': Rz(float(v['yaw'])) @ Ry(float(v['rr'])), 'pelvis': e('pel'), 'spine1': e('sp1'), 'spine2': e('sp2'), 'chest': e('chest'), 'neck': e('neck'), 'head': e('head'), 'jaw': Rx(float(v['jaw']) - 4), 'tail': e('tail'),
           'ear.L': E(float(v['ear']), 0, -float(v['ear']) * .5), 'ear.R': E(float(v['ear']), 0, float(v['ear']) * .5), 'scapula.L': e('scL'), 'scapula.R': e('scR')}
    for s, n in (('L', 'L'), ('R', 'R')): rot[f'upperarm.{n}'] = e('ua' + s); rot[f'forearm.{n}'] = e('fa' + s); rot[f'hand.{n}'] = e('pa' + s)
    ik = []
    for s, n in ((1, 'L'), (-1, 'R')):
        ik.append((f'upperarm.{n}', f'forearm.{n}', f'hand.{n}', v['f' + n], D(s * .15, 1, 0), float(v['ik' + n]), Rx(float(v['hp' + n]))))
        ik.append((f'thigh.{n}', f'shin.{n}', f'foot.{n}', v['h' + n], D(s * .1, -1, .1), float(v['ih' + n]), Rx(float(v['fp' + n]))))
    return solve(SK, rot, v['root'], ik)


def pts(v):
    """Key heights for tuning: muzzle tip, eye, chest front, paw tips."""
    Q, p = posefn(v); P = lambda b, o: p[IX[b]] + Q[IX[b]] @ (np.asarray(o, float))
    return dict(muzzle=P('head', hs((0, -1.43, 1.06)) - SK.h('head')).round(2), eye=P('head', hs(EYE) - SK.h('head')).round(2), pawL=P('hand.L', SK.t('hand.L') - SK.h('hand.L')).round(2), pawR=P('hand.R', SK.t('hand.R') - SK.h('hand.R')).round(2), top=max(P('head', D(0, 0, .12))[2], p[IX['chest']][2]).round(2))


# ---------------------------------------------------------------- clips
CB = dict(root=D(0, .20, -.05), pel=D(-8, 0, 0), sp1=D(-12, 0, 0), sp2=D(-8, 0, 0), chest=D(0, 0, 0), neck=D(20, 0, 0), head=D(15, 0, 0), jaw=10., ear=-12., ikL=0., ikR=0.,
          uaL=D(-38, 0, -6), uaR=D(-38, 0, 6), faL=D(-28, 0, 0), faR=D(-28, 0, 0), paL=D(25, 0, 0), paR=D(25, 0, 0), hL=HOMEH[1] + D(.05, .10, 0), hR=HOMEH[-1] + D(-.05, .02, 0), tail=D(15, 0, 0))
cb = lambda **k: {**CB, **k}
def V3(*a): return D(*a)
def breathe(T, a=1.0):
    return lambda f, v: dict(sp2=D(-1.6 * a * np.sin(2 * np.pi * f / T), 0, 0), chest=D(1.2 * a * np.sin(2 * np.pi * f / T + .6), 0, 0), head=D(.8 * a * np.sin(2 * np.pi * f / T + 1.2), 0, 0), root=D(0, 0, .006 * a * np.sin(2 * np.pi * f / T)))


def quad_gait(T, v, duty, phase, lift, bob, pitch=0, flex=0, sway=0):
    """Looping four-legged gait: paws planted move back at the ground speed v (m/s), so the clip plays in place."""
    stride = v * T / FPS * duty
    def fn(f, x):
        o = {}
        for k, ph in phase.items():
            p, up = gait_foot(f / T + ph, duty, stride, lift[0] if k[0] == 'f' else lift[1], (0, 0, 0)); o[k] = p
        u = 2 * np.pi * f / T
        o.update(root=D(0, 0, bob * np.cos(2 * u)), pel=D(pitch * np.sin(u), sway * np.sin(u), 0), sp1=D(flex * np.sin(u + 1.2), -sway * np.sin(u), 0), sp2=D(-flex * np.sin(u + 1.6) * .6, 0, 0),
                 neck=D(-3 * np.cos(2 * u), 0, 0), head=D(2 * np.cos(2 * u + .5), sway * .6 * np.sin(u + .8), 0), chest=D(0, 0, sway * .4 * np.sin(u)))
        return o
    return fn


def clips():
    C = []
    c = Clip('Idle', 120, True, BASE); c.key(0, jaw=4.).layer(breathe(120 / 2, 1.4)).layer(lambda f, v: dict(neck=D(4 * np.sin(2 * np.pi * f / 120), 8 * np.sin(2 * np.pi * f / 120 + 1), 0), head=D(0, 6 * np.sin(2 * np.pi * f / 120 + 1.5), 3 * np.sin(2 * np.pi * f / 60)), jaw=3 * max(np.sin(2 * np.pi * f / 60), 0)))
    C.append(c)
    c = Clip('Wander', 40, True, BASE); c.meta['speed'] = .9; c.key(0, neck=D(6, 0, 0), head=D(4, 0, 0)).layer(quad_gait(40, .9, .66, dict(hL=0, fL=.22, hR=.5, fR=.72), (.13, .11), .025, 2.5, 2.5, 4)); C.append(c)
    c = Clip('Chase', 20, True, BASE); c.meta['speed'] = 3.6; c.key(0, root=D(0, 0, -.04), neck=D(10, 0, 0), head=D(2, 0, 0), jaw=14.).layer(quad_gait(20, 3.6, .38, dict(fL=0, fR=.1, hL=.5, hR=.6), (.26, .22), .05, 6, 8, 2)); C.append(c)
    c = Clip('Alert', 50, False, BASE).keys([(12, dict(neck=D(-14, 0, 0), head=D(-10, 0, 0), jaw=6., ear=-10.)), (20, 'out', dict(neck=D(-10, 8, 0), head=D(-8, 6, 0))),
        (34, 'out', cb(jaw=44., head=D(5, 0, 0))), (42, cb(jaw=40.)), (50, 'out', cb())]); c.meta['phases'] = dict(windup=[0, 20], active=[20, 34], recovery=[34, 50]); C.append(c)
    c = Clip('CombatIdle', 72, True, cb()); c.key(0, **cb()).layer(breathe(36, 2.2)).layer(lambda f, v: dict(root=D(.02 * np.sin(2 * np.pi * f / 72), 0, 0), pel=D(0, 0, 2.5 * np.sin(2 * np.pi * f / 72)), uaL=D(4 * np.sin(2 * np.pi * f / 36), 0, 0), uaR=D(4 * np.sin(2 * np.pi * f / 36 + 1), 0, 0), jaw=6 * max(0, np.sin(2 * np.pi * f / 72))))
    C.append(c)
    # double-claw swipe: right arm cocked high and back (long, readable), across at chest/head height, then the left
    c = Clip('Attack_DoubleSwipe', 80, False, cb()); y0 = .20
    c.keys([(14, dict(root=D(0, y0 + .06, -.04), sp2=D(-10, 6, 4), chest=D(-2, 8, 0), neck=D(16, -6, 0), uaR=D(-115, -55, 0), faR=D(-30, 0, 0), paR=D(10, 0, 0), uaL=D(-30, 0, 0), jaw=30.)),
            (24, 'lin', dict(uaR=D(-121, -58, 0), sp2=D(-11, 7, 4), jaw=34.)),
            (28, 'in', dict(root=D(0, y0 - .22, -.06), pel=D(-8, 0, 0), sp1=D(-6, 0, 0), sp2=D(0, -4, 0), chest=D(0, -6, 0), neck=D(-4, 0, 0), head=D(6, 0, 0), uaR=D(-74, 10, 0), faR=D(0, 0, 0), paR=D(30, 0, 0))),
            (31, 'out', dict(uaR=D(-66, 45, 0), faR=D(-10, 0, 0), sp2=D(0, -8, 0), chest=D(0, -10, 0))),
            (38, dict(uaL=D(-112, 55, 0), faL=D(-30, 0, 0), chest=D(0, -12, 0), jaw=26.)),
            (43, 'in', dict(root=D(0, y0 - .30, -.06), uaL=D(-74, -10, 0), faL=D(0, 0, 0), paL=D(30, 0, 0), chest=D(0, 6, 0), sp2=D(0, 4, 0), uaR=D(-50, 10, 0), faR=D(-20, 0, 0))),
            (46, 'out', dict(uaL=D(-66, -45, 0), faL=D(-10, 0, 0), chest=D(0, 10, 0))),
            (64, cb(root=D(0, y0 - .30, -.05), jaw=18.)), (80, 'out', cb(root=D(0, y0 - .30, -.05)))])
    c.key(0, hR=CB['hR'], hL=CB['hL']).key(26, hR=CB['hR']).key(30, 'out', hR=CB['hR'] + D(0, -.22, .0)).key(41, hL=CB['hL']).key(46, 'out', hL=CB['hL'] + D(0, -.30, 0)).key(62, hR=CB['hR'] + D(0, -.22, 0)).key(68, hR=CB['hR'] + D(0, -.30, 0))
    c.meta.update(phases=dict(windup=[0, 26], active=[26, 46], recovery=[46, 80]), start_distance=1.95); C.append(c)
    # overhead slam: rears to full height, long hold, crashes both paws down in front, stays low and open
    c = Clip('Attack_OverheadSlam', 105, False, cb()); y0 = .20
    c.keys([(10, dict(root=D(0, y0 + .04, -.13), uaL=D(-20, 0, -6), uaR=D(-20, 0, 6), jaw=6.)),
            (30, 'out', dict(root=D(0, y0 + .30, .02), pel=D(-24, 0, 0), sp1=D(-26, 0, 0), sp2=D(-12, 0, 0), chest=D(-6, 0, 0), neck=D(14, 0, 0), head=D(8, 0, 0), uaL=D(-160, 0, -16), uaR=D(-160, 0, 16), faL=D(-30, 0, 0), faR=D(-30, 0, 0), jaw=46., ear=-20.)),
            (38, 'lin', dict(pel=D(-27, 0, 0), uaL=D(-166, 0, -18), uaR=D(-166, 0, 18), jaw=48.)),
            (44, 'in', dict(root=D(0, y0 - .40, -.22), pel=D(0, 0, 0), sp1=D(8, 0, 0), sp2=D(6, 0, 0), chest=D(0, 0, 0), neck=D(-26, 0, 0), head=D(-8, 0, 0), uaL=D(-70, 0, -4), uaR=D(-70, 0, 4), faL=D(0, 0, 0), faR=D(0, 0, 0), paL=D(30, 0, 0), paR=D(30, 0, 0), jaw=24.)),
            (48, 'out', dict(root=D(0, y0 - .42, -.20), neck=D(-24, 0, 0))), (70, dict(root=D(0, y0 - .42, -.19), head=D(-6, -8, 6), neck=D(-24, 6, 0), jaw=14.)), (78, dict(head=D(-6, 8, -6), neck=D(-24, -6, 0))), (88, dict(head=D(-6, 0, 0), neck=D(-22, 0, 0))),
            (105, 'out', cb(root=D(0, y0 - .40, -.05)))])
    c.key(0, hL=CB['hL'], hR=CB['hR']).key(16, hL=CB['hL'], hR=CB['hR']).key(26, 'out', hL=CB['hL'] + D(0, .06, 0), hR=CB['hR'] + D(0, .06, 0)).key(40, hL=CB['hL'] + D(0, .06, 0)).key(46, 'in', hL=CB['hL'] + D(0, -.40, 0), hR=CB['hR'] + D(0, -.30, 0)).key(90, hL=CB['hL'] + D(0, -.40, 0), hR=CB['hR'] + D(0, -.30, 0)).key(100, hR=CB['hR'] + D(0, -.40, 0))
    c.meta.update(phases=dict(windup=[0, 38], active=[38, 47], recovery=[47, 105]), start_distance=2.05, events=dict(ember_burst=45)); C.append(c)
    # lunging bite: draws back, then drives the jaws forward at head height and snaps
    c = Clip('Attack_LungeBite', 72, False, cb()); y0 = .20
    c.keys([(12, dict(root=D(0, y0 + .16, -.12), neck=D(6, 0, 0), head=D(4, 0, 0), jaw=4., uaL=D(-20, 0, -10), uaR=D(-20, 0, 10), ear=-24.)), (19, 'lin', dict(root=D(0, y0 + .18, -.13), jaw=10.)),
            (24, 'in', dict(root=D(0, y0 - .95, -.04), pel=D(-6, 0, 0), sp1=D(-10, 0, 0), sp2=D(-6, 0, 0), neck=D(10, 0, 0), head=D(2, 0, 0), jaw=46., uaL=D(-70, 0, -14), uaR=D(-70, 0, 14), faL=D(-20, 0, 0), faR=D(-20, 0, 0))),
            (27, 'snap', dict(jaw=6., head=D(6, 0, 0))), (34, dict(head=D(8, 0, 14), neck=D(12, 8, 0))), (39, dict(head=D(8, 0, -12), neck=D(12, -8, 0))),
            (54, cb(root=D(0, y0 - .70, -.05), jaw=14.)), (72, 'out', cb(root=D(0, y0 - .70, -.05)))])
    c.key(0, hL=CB['hL'], hR=CB['hR']).key(20, hL=CB['hL'], hR=CB['hR']).key(26, 'out', hL=CB['hL'] + D(0, -.55, .0), hR=CB['hR'] + D(0, -.85, 0)).key(54, hL=CB['hL'] + D(0, -.70, 0), hR=CB['hR'] + D(0, -.85, 0)).key(60, hR=CB['hR'] + D(0, -.70, 0))
    c.meta.update(phases=dict(windup=[0, 21], active=[21, 28], recovery=[28, 72]), start_distance=2.6); C.append(c)
    c = Clip('Hit', 18, False, cb()).keys([(3, 'snap', dict(neck=D(8, 10, 0), head=D(0, 14, -10), sp2=D(-12, 6, 0), root=D(0, .27, -.04), jaw=26.)), (18, 'out', cb())]); C.append(c)
    # stagger: drops on all fours, head low (about 1.2 m) and shaking, then rears back up
    q = dict(root=D(0, .05, -.03), pel=D(0, 0, 0), sp1=D(0, 0, 0), sp2=D(0, 0, 0), chest=D(0, 0, 0), neck=D(10, 0, 0), head=D(8, 0, 0), ikL=1., ikR=1., uaL=D(0, 0, 0), uaR=D(0, 0, 0), faL=D(0, 0, 0), faR=D(0, 0, 0), paL=D(0, 0, 0), paR=D(0, 0, 0), jaw=20.)
    c = Clip('Stagger', 80, False, cb()).keys([(4, 'snap', dict(sp2=D(-14, 0, 0), head=D(-6, 0, 0), root=D(0, .30, -.02))), (14, 'in', q), (17, 'out', dict(root=D(0, .05, -.08))), (30, dict(head=D(14, 14, 18), neck=D(12, -10, 0))), (38, dict(head=D(12, -14, -18), neck=D(12, 10, 0))), (46, dict(head=D(10, 8, 10))), (56, q), (74, 'out', cb()), (80, cb())])
    c.key(0, fL=CB['hL'] * 0 + HOMEF[1] + D(0, -.1, 0), fR=HOMEF[-1] + D(0, -.1, 0)).key(14, fL=HOMEF[1] + D(0, -.1, 0)); c.meta.update(phases=dict(windup=[0, 0], active=[0, 0], recovery=[0, 80])); C.append(c)
    c = Clip('Death', 110, False, cb()).keys([(10, dict(sp2=D(-16, 0, 0), neck=D(4, 0, 0), head=D(-10, 0, 0), jaw=40., uaL=D(-60, 0, -20), uaR=D(-60, 0, 20))), (30, 'in', dict(q, jaw=30.)), (40, dict(head=D(20, 0, 0), neck=D(20, 0, 0), root=D(0, .05, -.15))),
            (62, 'in', dict(rr=78., root=D(.55, .05, -.30), ihL=0., ihR=0., ikL=0., ikR=0., neck=D(10, -10, 0), head=D(5, -14, 0), jaw=34., uaL=D(-30, 0, -20), uaR=D(-50, 0, 30))), (68, 'out', dict(rr=74., root=D(.57, .05, -.30))), (110, dict(rr=75., root=D(.57, .05, -.30), jaw=26., head=D(8, -16, 0)))])
    c.key(0, ihL=1., ihR=1., ikL=0., ikR=0.).key(40, ihL=1., ihR=1.); C.append(c)
    for c in C:
        if not c.loop:
            r = np.array([c.values(f)['root'][1] for f in range(c.T + 1)]); y0_ = r[0]
            if np.abs(r - y0_).max() > .01: c.meta['root_y'] = r - y0_
    return C


STRIKE = {'Attack_DoubleSwipe': [('right paw', 'hand.R', None, .12), ('left paw', 'hand.L', None, .12)], 'Attack_OverheadSlam': [('right paw', 'hand.R', None, .14), ('left paw', 'hand.L', None, .14)], 'Attack_LungeBite': [('jaws', 'head', hs((0, -1.43, 1.0)), .12)]}


def strikers():
    o = {}
    for k, l in STRIKE.items(): o[k] = [(a, b, (SK.t(b) - SK.h(b)) if off is None else (off - SK.h(b)), r) for a, b, off, r in l]
    return o


def anim():
    C = clips(); B = bake_clips(SK, C, posefn); z = np.load(TMP + '/rig.npz')
    for c in C:
        Q, p = B[c.name]; lo = np.array([lbs(z['V'][::5], z['W'][::5], Q[f], p[f], SK.HEAD)[:, 2].min() for f in range(len(Q))]); k = np.minimum(lo + .01, 0)
        if k.min() < -.005:
            from scipy.ndimage import minimum_filter1d, uniform_filter1d
            k = uniform_filter1d(minimum_filter1d(k, 7, mode='nearest'), 7, mode='nearest'); p[:, :, 2] -= k[:, None]; print('  grounded', c.name, round(float(-k.min()), 3), 'm')
    np.savez(TMP + '/clips.npz', **{f'{n}_Q': q for n, (q, p) in B.items()}, **{f'{n}_p': p for n, (q, p) in B.items()})
    z = np.load(TMP + '/rig.npz')
    for c in C:
        Q, p = B[c.name]; lo = min(lbs(z['V'][::7], z['W'][::7], Q[f], p[f], SK.HEAD)[:, 2].min() for f in range(0, len(Q), 3))
        hd = point_track(Q, p, SK, 'head', hs(EYE) - SK.h('head'))[:, 2]; print(f'  {c.name:20s} frames {c.T:3d}  lowest vertex {lo * 100:5.1f} cm  eye height {hd.min():.2f}..{hd.max():.2f} m')
    return C, B


def sheet(spec, path, az='-60', w='1600', cols='6'):
    """Posed game mesh copies side by side in one Cycles render (quick look at poses)."""
    import bpy
    reset(); z = np.load(TMP + '/rig.npz'); C = {c.name: c for c in clips()}; jobs = [(s.split(':')[0], int(f)) for s in spec.split('/') for f in s.split(':')[1].split(',')]
    m = game_material('g', {k: f'{OUT}/Cinderhide_{f}.png' for k, f in (('base', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emission', 'Emission'))}, EMI); a = np.radians(float(az)); cols = min(int(cols), len(jobs)); rows = -(-len(jobs) // cols)
    rgt = D(np.cos(a), np.sin(a), 0); vw = D(-np.sin(a), np.cos(a), 0); sx_, sy_ = 3.0, 3.2
    for i, (n, f) in enumerate(jobs):
        v = C[n].values(f); Q, p = posefn(v); V = lbs(z['V'], z['W'], Q, p, SK.HEAD); r, c = divmod(i, cols); off = rgt * ((c - (cols - 1) / 2) * sx_) + D(0, 0, -r * sy_); o = uv_object('m', V + off, z['F'], z['UV'].reshape(-1, 2)); o.data.materials.append(m)
        g = add_mesh('g', np.array([rgt * x * 1.4 + vw * y * 1.4 + off for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), np.array([[0, 1, 2], [0, 2, 3]])); g.data.materials.append(material('fl', clay=True))
        pl = add_mesh('pl', np.array([off + D(-.05, -1.6, 0), off + D(.05, -1.6, 0), off + D(.05, -1.6, 1.6), off + D(-.05, -1.6, 1.6)]), np.array([[0, 1, 2], [0, 2, 3]])); pl.data.materials.append(material('pl', clay=True))   # 1.6 m post where the player stands
    ctr = D(0, 0, 1.2 - (rows - 1) * sy_ / 2); cam = camera(ctr - vw * 30 + D(0, 0, 2), ctr, 50); cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(cols * sx_, rows * sy_ * 1.6); cam.data.clip_end = 80
    world((.55, .62, .72), (.22, .2, .2), 1.1); light('SUN', ctr - vw * 5 + rgt * -3 + D(0, 0, 6), ctr, 3.2, (1, .95, .9), .2); W_ = int(w); render(path, W_, int(W_ * rows * sy_ / (cols * sx_)), 8)



def export():
    C = clips(); cl = np.load(TMP + '/clips.npz'); B = {c.name: (cl[c.name + '_Q'], cl[c.name + '_p']) for c in C}; z = np.load(TMP + '/rig.npz')
    textures_unity(OUT, NAME, DST); export_rig(SK, NAME, z['V'], z['F'], z['UV'], z['W'], B, C, DST)
    T = timings(SK, C, B, DST, NAME, strikers(), dict(ember_burst='Attack_OverheadSlam frame 45: spawn the ember burst / ground crack VFX at the paws (radius about 1.6 m)', emission='T_Cinderhide_Emission at intensity 5 (HDR, bloom on); dim it to 0 over the Death clip'))
    for n, e in T.items():
        if 'hits' in e: print(f"  {n:20s} windup {e['windup']} active {e['active']} recovery {e['recovery']}", [(h['part'], h['frames'], h['reach_forward'], h['height']) for h in e['hits']])
    sp = {c.name: c.meta.get('speed') for c in C}
    info = dict(id='cinderhide', name='Cinderhide, the Magma Bear', zone='hall', height_m=dict(on_four_legs=1.45, fighting_stance=1.8, full_rear=2.75), eye_m=dict(fighting=1.65, stunned=1.2), bones=SK.NB, triangles=int(len(z['F'])),
                note='Stats, speeds and damage are untested starting points, not balanced values. Nothing here has been tested in Unity or on a phone.',
                personality='Slow to anger and impossible to calm once roused. It treats the hall as its den and anything that walks in as a threat to the embers it sleeps on.',
                fight='Walks on four legs, rears into a hunched stance at eye level to fight. Telegraphs: the right arm rises high and trembles (double swipe), it stands fully upright and roars (overhead slam, long opening after it with the head low), it rocks back with ears flat (lunging bite).',
                stats=dict(untested=True, maxHealth=420, posture=120, defense=14, attributes=dict(strength=16, agility=5, vitality=14, intelligence=2, perception=7), aggroRadius=14, leashRadius=26, xp=160),
                speeds=dict(untested=True, wander=sp['Wander'], chase=sp['Chase'], turnDegPerSec=90),
                attacks=[dict(clip='Attack_DoubleSwipe', damage=[24, 28], postureDamage=[18, 22], cooldown=3.5, start_distance=1.95, untested=True), dict(clip='Attack_OverheadSlam', damage=48, postureDamage=45, cooldown=7.0, start_distance=2.05, vfx='ember_burst at frame 45', untested=True),
                         dict(clip='Attack_LungeBite', damage=32, postureDamage=26, cooldown=4.5, start_distance=2.6, untested=True)],
                loot=[dict(id='cinderclaw', name='Cinderclaw', type='claw gauntlet', effect='burn'), dict(id='cinder_core', name='Cinder Core', type='material')],
                materials=dict(M_Cinderhide_Body=['T_Cinderhide_BaseColor', 'T_Cinderhide_Normal', 'T_Cinderhide_MetallicSmoothness', 'T_Cinderhide_Emission', 'T_Cinderhide_AO'], emission_strength=EMI))
    json.dump(info, open(f'{DST}/{NAME}.json', 'w'), indent=1)

def verify(): verify_fbx(SK, f'{DST}/{NAME}.fbx', TMP + '/rig.npz', TMP + '/clips.npz', ['Idle', 'Attack_DoubleSwipe'], (0, 29))

MOVIE = [('Idle:0-90:-50', 5.5, .9, 0), ('Wander:0-80:-70', 5.5, .9, 0), ('Chase:0-40:-80', 6.5, .9, 0), ('Alert:0-50:-40', 5.5, 1.0, 2.4), ('CombatIdle:0-72:-40', 5.5, 1.0, 2.4),
         ('Attack_DoubleSwipe:0-80:-60', 6.0, 1.1, 1.95), ('Attack_DoubleSwipe:0-80:999', 6.0, 1.1, 1.95), ('Attack_OverheadSlam:0-105:-70', 6.5, 1.2, 2.05), ('Attack_OverheadSlam:0-105:999', 6.5, 1.2, 2.05),
         ('Attack_LungeBite:0-72:-60', 6.0, 1.1, 2.6), ('Attack_LungeBite:0-72:999', 6.0, 1.1, 2.6), ('Hit:0-18:-40', 5.5, 1.0, 2.4), ('Stagger:0-80:-50', 5.5, 1.0, 2.4), ('Death:0-110:-120', 6.0, .8, 0)]
def movie(out=RENDERS + '/Cinderhide_moves.mp4'): reel_movie(DST, NAME, MOVIE, out, EMI)

def game(clip='Attack_DoubleSwipe', frame='22', spp='64'):
    """First-person still of the game mesh (baked textures) at fight distance: the player's eye at 1.6 m."""
    import bpy
    C = {c.name: c for c in clips()}; c = C[clip]; f = int(frame); z = np.load(TMP + '/rig.npz'); Q, p = posefn(c.values(f)); V = lbs(z['V'], z['W'], Q, p, SK.HEAD); d = c.meta.get('start_distance', 2.2)
    lookdev(['floor']); o = uv_object('g', V, z['F'], z['UV'].reshape(-1, 2)); o.data.materials.append(game_material('g', {k: f'{OUT}/Cinderhide_{n}.png' for k, n in (('base', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emission', 'Emission'))}, EMI))
    camera((.12, -d - .35, 1.6), (0, -.5, 1.42), 26, None); render(TMP + '/r_game.png', 1350, 1080, int(spp)); grade(TMP + '/r_game.png', RENDERS + '/Cinderhide_game.png', fog=.5)


if __name__ == '__main__':
    t0 = time.time(); cmd = sys.argv[1]; os.makedirs(TMP, exist_ok=True); globals()[cmd](*sys.argv[2:]); print(cmd, round(time.time() - t0, 1), 's')
