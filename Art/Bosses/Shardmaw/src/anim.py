"""Shardmaw's clips: key poses -> eased controls -> IK -> tail springs -> floor pass. python anim.py [clip ...] -> /tmp/bl/shard/low/anim.npz"""
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator
import rig
from rig import *

FPS = 30
# angles: x + nose down / - rear up, y + leans to its left, z + turns to its left. pa/ft = paw offset from rest (fore / hind; outward x is + on the left, - on the right), par/ftr its rotation (x + lifts the heel)
IDLE = {**NEUTRAL, **dict(hips=(0, .03, -.055), hipr=(1.5, 0, 0), spine=(2, 0, 0), neck=(4, 0, 0), head=(-2, 0, 0), jaw=-9, tail=(0, 0))}
P = lambda t, **k: (t, k)
RESET = lambda t: (t, None)


def both(k, v):
    """the same key on both sides, mirrored"""
    v = tuple(v)
    r = (-v[0], v[1], v[2]) if k in ('pa', 'ft') else (v[0], -v[1], -v[2]) if k in ('par', 'ftr', 'sh') else v
    return {k + 'L': v, k + 'R': r}


def mirror(keys):
    """swap left and right"""
    out = []
    for t, k in keys:
        if k is not None:
            n = {}
            for a, v in k.items():
                b = a[:-1] + {'L': 'R', 'R': 'L'}[a[-1]] if a[-1] in 'LR' else a
                stem = a[:-1] if a[-1] in 'LR' else a
                if stem in ('pa', 'ft', 'hips'):
                    v = (-v[0], v[1], v[2])
                elif stem in ('par', 'ftr', 'sh', 'hipr', 'spine', 'neck', 'head'):
                    v = (v[0], -v[1], -v[2])
                elif stem == 'tail':
                    v = (v[0], -v[1])
                n[b] = v
            k = n
        out.append((t, k))
    return out


# right paw: drawn back and up behind the shoulder, then dragged across to its left
SWIPE = [RESET(0),
         P(.30, hips=(.10, .10, -.12), hipr=(1, 4, -6), spine=(0, 5, -8), neck=(4, 0, 6), head=(0, 2, 8), paR=(-.04, .10, .10), parR=(25, 0, 0), tail=(4, 14)),
         P(.62, hips=(.17, .15, -.12), hipr=(-6, 6, -11), spine=(-8, 8, -15), neck=(0, 0, 12), head=(2, 4, 14), shR=(-10, 10, -10), paR=(-.42, .30, .95), parR=(38, 20, -28), cuR=24, elR=(.9, .5, .2), flare=8, jaw=-2, tail=(8, 26)),
         P(.86, hips=(.18, .17, -.13), hipr=(-8, 6, -12), spine=(-10, 9, -18), neck=(-1, 0, 13), head=(3, 5, 16), paR=(-.50, .40, 1.08), parR=(44, 24, -32), flare=10, tail=(9, 30)),
         P(.95, hips=(.12, .02, -.12), hipr=(-2, 2, -3), spine=(-3, 2, -5), neck=(-6, 0, 2), head=(-3, 0, 5), paR=(-.36, -.52, .82), parR=(-10, 26, -8), cuR=-14, jaw=6, tail=(4, 8)),
         P(1.02, hips=(.04, -.12, -.13), hipr=(0, -4, 6), spine=(0, -4, 8), neck=(-13, 0, -7), head=(-3, -3, -5), shR=(4, -6, 10), paR=(.46, -.88, .60), parR=(-4, 40, 30), cuR=0, elR=(1.0, -.4, -1.0), jaw=12, tail=(-2, -18)),
         P(1.10, hips=(-.04, -.15, -.14), hipr=(1, -6, 9), spine=(1, -7, 12), neck=(-12, 0, -14), head=(-2, -5, -9), paR=(1.30, -.66, .56), parR=(4, 34, 62), cuR=16, flare=2, tail=(-4, -34)),
         P(1.20, hips=(-.06, -.14, -.14), spine=(1, -8, 15), neck=(-9, 0, -15), head=(-1, -5, -11), paR=(1.44, -.40, .60), parR=(12, 26, 74), jaw=2, tail=(-4, -40)),
         P(1.42, hips=(-.02, -.08, -.17), hipr=(4, -3, 7), spine=(6, -4, 11), neck=(6, 0, -5), head=(-1, -2, -5), shR=Z3, paR=(.62, -.36, .22), parR=(14, 6, 30), cuR=6, tail=(-1, -18)),
         P(1.60, hips=(.0, .0, -.12), hipr=(3, 0, 2), spine=(5, -1, 3), neck=(6, 0, -1), head=(-2, 0, 0), paR=(.05, -.03, .02), parR=(3, 0, 3), elR=Z3, cuR=0, flare=0, tail=(0, -4)), RESET(1.8)]
SLAM_UP = dict(hips=(0, .34, -.10), hipr=(-44, 0, 0), spine=(-12, 0, 0), neck=(16, 0, 0), head=(26, 0, 0), flare=14, **both('kn', (.5, 0, 0)))
CLIPS = dict(
    Idle=[RESET(0), P(.55, hips=(.012, .035, -.040), spine=(.5, 0, 0), neck=(2, 0, 2), head=(-2, 0, 4), jaw=-7, flare=2, shL=(-1.5, 0, 0), shR=(-1.5, 0, 0), tail=(1, 5)),
          P(1.05, hips=(.0, .03, -.052), spine=(1.5, 0, 0), neck=(3, 0, 0), head=(-3, 1, 1), jaw=-8, flare=1, tail=(0, 1)),
          P(1.55, hips=(-.012, .025, -.072), spine=(3.5, 0, 0), neck=(5, 0, -2), head=(-1, 0, -4), jaw=-11, flare=-1, shL=(1.5, 0, 0), shR=(1.5, 0, 0), tail=(-1, -5)), RESET(2.0)],
    Roar=[RESET(0), P(.40, hips=(0, .12, -.16), hipr=(4, 0, 0), spine=(8, 0, 0), neck=(12, 0, 0), head=(12, 0, 0), jaw=-13, flare=-3, tail=(-3, 0)),
          P(.62, hips=(0, .15, -.19), spine=(10, 0, 0), neck=(15, 0, 0), head=(16, 0, 0), flare=-4),
          P(.86, hips=(0, -.06, -.02), hipr=(-5, 0, 0), spine=(-8, 0, 0), neck=(-12, 0, 0), head=(-12, 0, 0), jaw=20, flare=20, **both('sh', (-6, 0, 0)), tail=(10, 0)),
          P(1.02, hips=(0, -.08, -.01), spine=(-10, 0, 0), neck=(-15, 0, 0), head=(-14, 2, 4), jaw=25, flare=24, tail=(13, 4)),
          P(1.24, neck=(-14, 0, 3), head=(-12, -3, 8), jaw=22, flare=20, tail=(11, 10)), P(1.46, neck=(-15, 0, -2), head=(-14, 3, -5), jaw=25, flare=24, tail=(13, -8)),
          P(1.68, hips=(0, -.07, -.02), neck=(-13, 0, -2), head=(-11, -2, -6), jaw=21, flare=19, tail=(10, -10)),
          P(2.02, hips=(0, .02, -.10), hipr=(2, 0, 0), spine=(4, 0, 0), neck=(6, 0, 0), head=(3, 0, 0), jaw=-2, flare=4, **both('sh', Z3), tail=(1, -2)), RESET(2.5)],
    SwipeR=SWIPE, SwipeL=mirror(SWIPE),
    Combo3=[RESET(0)] + mirror([
        P(.26, hips=(.13, .12, -.12), hipr=(-3, 5, -9), spine=(-5, 7, -12), neck=(2, 0, 10), head=(1, 3, 11), shR=(-8, 8, -8), paR=(-.34, .20, .66), parR=(32, 16, -22), cuR=20, elR=(.8, .5, .2), flare=6, tail=(6, 20)),
        P(.60, hips=(.17, .16, -.13), hipr=(-7, 6, -12), spine=(-9, 9, -17), neck=(0, 0, 13), head=(3, 4, 15), paR=(-.48, .38, 1.02), parR=(42, 22, -30), flare=9, tail=(8, 28)),
        P(.75, hips=(.10, .0, -.15), hipr=(-2, 1, -1), spine=(-3, 1, -3), neck=(-6, 0, 2), head=(-3, 0, 5), paR=(-.34, -.54, .80), parR=(-8, 26, -8), cuR=-12, jaw=6, tail=(3, 4)),
        P(.82, hips=(.03, -.13, -.17), hipr=(0, -4, 6), spine=(0, -4, 8), neck=(-13, 0, -7), head=(-3, -3, -5), shR=(4, -6, 8), paR=(.50, -.88, .58), parR=(4, 34, 34), cuR=4, elR=(1.0, -.4, -1.0), tail=(-2, -20)),
        P(.90, hips=(-.05, -.16, -.17), hipr=(1, -5, 9), spine=(1, -7, 12), neck=(-11, 0, -13), head=(-2, -4, -9), paR=(1.22, -.62, .52), parR=(8, 26, 58), cuR=12, tail=(-4, -32)),
        P(1.02, hips=(-.12, -.10, -.16), hipr=(1, -6, 14), spine=(0, -8, 18), neck=(3, 0, -13), head=(0, -4, -14), shR=Z3, paR=(.46, -.40, .12), parR=(10, 4, 22), elR=Z3, cuR=0, tail=(-2, -30))])
        + [P(1.02, paR=(-.30, .12, .62), parR=(30, 16, -20), cuR=18, elR=(.8, .5, .2)),
           P(1.16, hips=(.16, .06, -.16), hipr=(-4, 5, -13), spine=(-5, 8, -18), neck=(1, 0, 14), head=(2, 4, 15), shR=(-8, 8, -8), paR=(-.46, .32, .98), parR=(42, 22, -30), paL=(-.02, -.34, 0), parL=(0, 0, 4), cuL=0, tail=(6, 28)),
           P(1.30, hips=(.10, -.10, -.18), hipr=(-1, 1, -1), spine=(-2, 1, -3), neck=(-6, 0, 2), head=(-3, 0, 5), paR=(-.34, -.62, .80), parR=(-8, 26, -8), cuR=-12, jaw=6, tail=(2, 2)),
           P(1.37, hips=(.02, -.22, -.19), hipr=(1, -4, 6), spine=(0, -4, 8), neck=(-13, 0, -7), head=(-3, -3, -5), shR=(4, -6, 8), paR=(.50, -.98, .58), parR=(4, 34, 34), cuR=4, elR=(1.0, -.4, -1.0), tail=(-2, -22)),
           P(1.45, hips=(-.05, -.25, -.19), hipr=(2, -5, 9), spine=(1, -7, 12), neck=(-11, 0, -13), head=(-2, -4, -10), paR=(1.22, -.72, .52), parR=(8, 26, 58), cuR=12, tail=(-4, -34)),
           P(1.55, spine=(1, -7, 14), paR=(1.32, -.50, .55), parR=(10, 22, 66), tail=(-4, -38)),
           P(1.76, hips=(.0, .10, -.18), hipr=(-10, 0, 2), spine=(-2, 0, 4), neck=(8, 0, -2), head=(6, 0, -2), shR=Z3, paR=(.12, -.60, .72), parR=(20, 0, 6), cuR=6, elR=Z3, paL=(-.02, -.32, .20), parL=(28, 0, 2), cuL=6, jaw=-6, tail=(2, -8), **both('ft', (.0, .0, 0))),
           P(1.98, **{**SLAM_UP, 'hips': (0, .30, -.12), 'hipr': (-37, 0, 0), 'spine': (-10, 0, 0)}, paL=(.02, -.38, 1.75), parL=(20, 0, 0), paR=(-.02, -.38, 1.75), parR=(20, 0, 0), cuL=22, cuR=22, jaw=4, tail=(10, 0)),
           P(2.21, hips=(0, .33, -.11), hipr=(-40, 0, 0), spine=(-13, 0, 0), paL=(.04, -.20, 1.98), paR=(-.04, -.20, 1.98), parL=(30, 0, 0), parR=(30, 0, 0), jaw=8, tail=(12, 0)),
           P(2.31, hips=(0, .10, -.12), hipr=(-16, 0, 0), spine=(-2, 0, 0), neck=(6, 0, 0), head=(6, 0, 0), paL=(.0, -.62, 1.05), paR=(.0, -.62, 1.05), parL=(-10, 0, 0), parR=(-10, 0, 0), cuL=-12, cuR=-12, tail=(4, 0)),
           P(2.38, hips=(0, -.14, -.20), hipr=(6, 0, 0), spine=(8, 0, 0), neck=(2, 0, 0), head=(-6, 0, 0), paL=(-.02, -.52, 0), paR=(.02, -.52, 0), parL=Z3, parR=Z3, cuL=0, cuR=0, jaw=12, flare=18, tail=(-3, 0)),
           P(2.48, hips=(0, -.16, -.27), hipr=(9, 0, 0), spine=(11, 0, 0), neck=(4, 0, 0), head=(-8, 0, 0), flare=8, jaw=6, tail=(-4, 0)),
           P(2.62, hips=(0, -.14, -.22), hipr=(7, 0, 0), spine=(8, 0, 0), flare=3), P(2.80, hips=(0, -.13, -.24), spine=(9, 0, 0), neck=(6, 0, 0), jaw=-3, flare=0, tail=(-2, 0)),
           P(2.94, paL=(-.02, -.52, 0), paR=(.02, -.30, .12), parR=(18, 0, 0), hips=(.05, -.06, -.17), hipr=(5, 2, 0), **both('ft', Z3), **both('ftr', Z3), **both('kn', Z3)),
           P(3.08, paR=Z3, parR=Z3, paL=(-.02, -.50, 0), hips=(-.03, -.02, -.13)), P(3.21, paL=(0, -.26, .11), parL=(18, 0, 0), hips=(-.05, .02, -.09), hipr=(2, -2, 0), spine=(4, 0, 0)), P(3.32, paL=Z3, parL=Z3), RESET(3.4)],
    Slam=[RESET(0), P(.34, hips=(0, .14, -.20), hipr=(5, 0, 0), spine=(8, 0, 0), neck=(6, 0, 0), head=(2, 0, 0), jaw=-12, tail=(-4, 0), flare=-3),
          P(.50, hips=(0, .18, -.22), hipr=(3, 0, 0), **both('pa', (.0, .0, 0))),
          P(.85, **SLAM_UP, **both('pa', (.03, -.30, 1.70)), **both('par', (22, 0, 0)), cuL=22, cuR=22, jaw=0, tail=(10, 0)),
          P(1.10, hips=(0, .37, -.08), hipr=(-50, 0, 0), spine=(-15, 0, 0), neck=(18, 0, 0), head=(28, 0, 0), **both('pa', (.06, -.10, 2.12)), **both('par', (32, 0, 0)), jaw=10, flare=20, tail=(13, 0)),
          P(1.46, hips=(0, .39, -.075), hipr=(-53, 0, 0), spine=(-17, 0, 0), **both('pa', (.08, -.02, 2.18)), **both('par', (38, 0, 0)), jaw=14, flare=22, tail=(14, 0)),
          P(1.57, hips=(0, .16, -.10), hipr=(-24, 0, 0), spine=(-4, 0, 0), neck=(8, 0, 0), head=(10, 0, 0), **both('pa', (.02, -.60, 1.28)), **both('par', (-8, 0, 0)), cuL=-14, cuR=-14, tail=(6, 0)),
          P(1.65, hips=(0, -.16, -.20), hipr=(7, 0, 0), spine=(9, 0, 0), neck=(2, 0, 0), head=(-7, 0, 0), **both('pa', (.0, -.56, 0)), **both('par', Z3), cuL=0, cuR=0, jaw=16, flare=26, tail=(-3, 0)),
          P(1.77, hips=(0, -.18, -.31), hipr=(11, 0, 0), spine=(12, 0, 0), neck=(5, 0, 0), head=(-8, 0, 0), flare=10, jaw=8, tail=(-5, 0)),
          P(1.95, hips=(0, -.16, -.24), hipr=(8, 0, 0), spine=(9, 0, 0), flare=3, jaw=2), P(2.25, hips=(0, -.15, -.27), spine=(10, 0, 0), neck=(8, 0, 0), head=(-4, 0, 0), jaw=-3, flare=0, tail=(-2, 0)),
          P(2.42, hips=(.06, -.06, -.19), hipr=(6, 2, 0), paR=(.0, -.32, .12), parR=(18, 0, 0), paL=(0, -.56, 0), **both('ft', Z3), **both('ftr', Z3), **both('kn', Z3)),
          P(2.56, paR=Z3, parR=Z3, paL=(0, -.54, 0), hips=(-.03, -.02, -.14)), P(2.72, paL=(0, -.28, .12), parL=(18, 0, 0), hips=(-.05, .02, -.09), hipr=(2, -2, 0), spine=(4, 0, 0), neck=(5, 0, 0), head=(-2, 0, 0)), P(2.86, paL=Z3, parL=Z3), RESET(3.0)],
    Lunge=[RESET(0), P(.32, hips=(0, .24, -.24), hipr=(3, 0, 0), spine=(4, 0, 0), neck=(-2, 0, 0), head=(-2, 0, 0), jaw=-12, flare=-3, tail=(4, 6)),
           P(.62, hips=(0, .34, -.33), hipr=(3, 0, 0), spine=(5, 0, 0), neck=(-6, 0, 0), head=(0, 0, 0), jaw=-2, flare=-4, tail=(7, 8)),
           P(.74, hips=(0, .36, -.34), spine=(6, 0, 0), neck=(-8, 0, 0), jaw=4),
           P(.86, hips=(0, -.10, -.12), hipr=(-2, 0, 0), spine=(-4, 0, 0), neck=(-6, 0, 0), head=(-10, 0, 0), jaw=24, flare=6, paL=(0, -.34, .16), parL=(-6, 0, 0), paR=(0, -.22, .14), parR=(-6, 0, 0), tail=(5, 0)),
           P(.94, hips=(0, -.40, -.12), hipr=(-1, 0, 0), spine=(-1, 0, 0), neck=(-1, 0, 0), head=(-9, 0, 0), jaw=25, paL=(0, -.58, .0), parL=Z3, paR=(0, -.50, .0), parR=Z3, **both('ftr', (18, 0, 0)), tail=(0, 0)),
           P(1.00, hips=(0, -.45, -.15), hipr=(1, 0, 0), spine=(1, 0, 0), neck=(5, 0, 0), head=(6, 0, 0), jaw=-15, flare=12, tail=(-3, 0)),
           P(1.10, hips=(0, -.45, -.20), hipr=(4, 0, 0), spine=(4, 0, 0), neck=(8, 4, 8), head=(5, 11, 6), flare=5, tail=(-4, -8)), P(1.24, neck=(8, -4, -7), head=(2, -10, -6), tail=(-3, 8)),
           P(1.42, hips=(0, -.32, -.22), hipr=(5, 0, 0), spine=(7, 0, 0), neck=(9, 0, 0), head=(-2, 0, 0), jaw=-9, flare=0, tail=(-1, 2), paL=(0, -.58, 0), paR=(0, -.50, 0)),
           P(1.55, hips=(.05, -.18, -.15), hipr=(4, 2, 0), paR=(0, -.24, .11), parR=(16, 0, 0), paL=(0, -.56, 0), **both('ftr', Z3)), P(1.68, paR=Z3, parR=Z3, paL=(0, -.54, 0), hips=(-.03, -.08, -.12)),
           P(1.80, paL=(0, -.26, .11), parL=(16, 0, 0), hips=(-.05, .0, -.08), hipr=(2, -2, 0), spine=(3, 0, 0)), P(1.92, paL=Z3, parL=Z3), RESET(2.0)],
    ShardBurst=[RESET(0), P(.40, hips=(0, .16, -.20), hipr=(7, 0, 0), spine=(12, 0, 0), neck=(20, 0, 0), head=(18, 0, 0), jaw=-14, flare=-8, **both('pa', (-.12, .10, 0)), **both('sh', (6, 0, 0)), tail=(-3, 14)),
                P(.80, hips=(0, .24, -.30), hipr=(9, 0, 0), spine=(15, 0, 0), neck=(26, 0, 0), head=(24, 0, 0), flare=-12, **both('pa', (-.20, .22, 0)), **both('par', (6, 0, -8)), tail=(-3, 26)),
                P(1.02, hips=(.012, .25, -.32), flare=-14, spine=(16, 0, 1)), P(1.14, hips=(-.008, .255, -.33), flare=-15, spine=(17, 0, -1), neck=(27, 0, 0), head=(25, 0, 0)),
                P(1.24, hips=(0, .12, -.06), hipr=(-22, 0, 0), spine=(-8, 0, 0), neck=(-8, 0, 0), head=(-10, 0, 0), jaw=22, flare=34, **both('pa', (.62, -.10, 1.05)), **both('par', (-20, -30, 40)), cuL=-20, cuR=-20, **both('el', (.6, .3, .3)), **both('sh', (-6, -12, 0)), tail=(12, -6)),
                P(1.33, hips=(0, .14, -.05), hipr=(-27, 0, 0), spine=(-11, 0, 0), neck=(-12, 0, 0), head=(-12, 0, 0), jaw=26, flare=40, **both('pa', (.80, .0, 1.32)), **both('par', (-28, -40, 48)), tail=(15, -10)),
                P(1.50, hips=(0, .14, -.06), hipr=(-26, 0, 0), flare=34, **both('pa', (.78, .02, 1.28)), jaw=24),
                P(1.70, hips=(0, -.04, -.20), hipr=(3, 0, 0), spine=(4, 0, 0), neck=(4, 0, 0), head=(-2, 0, 0), jaw=6, flare=12, **both('pa', (.14, -.12, 0)), **both('par', Z3), cuL=0, cuR=0, **both('el', Z3), **both('sh', Z3), tail=(-2, 0)),
                P(1.82, hips=(0, -.03, -.25), hipr=(6, 0, 0), spine=(8, 0, 0), neck=(8, 0, 0), flare=4, jaw=-2), P(1.98, hips=(.04, .0, -.18), **both('pa', (.14, -.12, 0))),
                P(2.08, paR=(-.07, -.06, .08), parR=(12, 0, 0), paL=(.13, -.12, 0)), P(2.17, paR=Z3, parR=Z3, paL=(.12, -.11, 0), hips=(-.03, .02, -.11), hipr=(3, 0, 0), spine=(5, 0, 0)), P(2.26, paL=(.06, -.06, .08), parL=(12, 0, 0)), P(2.35, paL=Z3, parL=Z3), RESET(2.4)],
    Stagger=[RESET(0), P(.11, hips=(.04, .10, -.10), hipr=(-4, -4, 4), spine=(-5, -5, 6), neck=(-10, -4, 12), head=(-14, -10, 14), jaw=16, flare=12, tail=(6, -16)),
             P(.26, hips=(.09, .24, -.14), hipr=(-3, -7, 9), spine=(-3, -8, 12), neck=(2, -6, 14), head=(2, -14, 12), jaw=22, paR=(.10, .22, .14), parR=(20, 0, 0), flare=4, tail=(3, 14)),
             P(.42, hips=(.08, .20, -.24), hipr=(4, -6, 7), spine=(8, -7, 8), neck=(14, -5, 8), head=(12, -12, 4), jaw=14, paR=(.12, .30, 0), parR=Z3, flare=-3, tail=(-2, 10)),
             P(.72, hips=(.06, .18, -.22), spine=(9, -5, 5), neck=(15, 3, 0), head=(8, 6, -6), jaw=6, tail=(-1, 0)),
             P(.92, hips=(.05, .14, -.16), hipr=(3, -3, 3), spine=(6, -3, 2), neck=(8, 0, 0), head=(0, 2, -3), jaw=-2, paR=(.12, .28, 0)), P(1.10, paR=(.06, .12, .11), parR=(16, 0, 0)), P(1.26, paR=Z3, parR=Z3, hips=(0, .05, -.09), hipr=(2, 0, 0), spine=(3, 0, 0)), RESET(1.5)],
    Death=[RESET(0), P(.16, hips=(.03, .11, -.10), hipr=(-4, -4, 4), spine=(-6, -5, 5), neck=(-14, 0, 8), head=(-16, -8, 8), jaw=20, flare=14, tail=(8, -10)),
           P(.48, hips=(.06, .22, -.10), hipr=(-17, 5, 2), spine=(-10, 4, 0), neck=(-8, 0, 2), head=(-8, 6, -6), jaw=25, flare=18, paR=(-.02, -.16, .52), parR=(24, 0, 0), cuR=18, tail=(9, 8)),
           P(.74, hips=(-.05, .02, -.24), hipr=(6, -10, 2), spine=(9, -8, 3), neck=(12, 0, -4), head=(8, -10, -2), jaw=8, flare=0, paR=(.10, -.10, 0), parR=Z3, cuR=0, elR=(1.0, .4, .2), tail=(-1, 4)),
           P(1.02, hips=(.0, .04, -.22), hipr=(1, -5, 0), spine=(1, -4, 0), neck=(-6, 0, 5), head=(-10, 4, 8), jaw=20, flare=5, tail=(2, -6)),
           P(1.24, hips=(.03, .0, -.30), hipr=(4, 3, 0), spine=(5, 4, 0), neck=(-3, 2, 4), head=(-6, 4, 4), jaw=14, elL=(.6, .3, .3), ftL=(.10, .12, 0), ftR=(-.04, .06, 0)),
           P(1.40, hips=(.06, -.10, -.50), hipr=(6, 9, -3), spine=(7, 8, -3), neck=(-2, 4, 4), head=(-4, 0, 2), jaw=16, paL=(.10, -.55, .10), parL=(-10, 0, 8), paR=(.0, .10, 0), elR=(1.4, .3, -.2), ftL=(.28, .36, 0), ftrL=(0, 0, 26), knL=(1.2, 0, -.1), knR=(1.1, 0, 0)),
           P(1.53, hips=(.09, -.18, -.74), hipr=(3, 13, -5), spine=(5, 10, -5), neck=(14, -4, 10), head=(8, -22, 4), jaw=5, flare=16, paL=(.16, -.92, 0), parL=(0, 0, 10), paR=(-.16, .18, 0), parR=(0, 0, -24), elL=(1.0, .3, -.8), elR=(1.5, .4, -.7), ftL=(.42, .56, 0), ftrL=(0, 0, 40), ftR=(-.14, .10, 0), ftrR=(0, 0, -16), tail=(-3, 0)),
           P(1.64, hips=(.09, -.18, -.67), hipr=(3, 11, -5), flare=2, neck=(8, -4, 10), head=(5, -20, 5), jaw=0), P(1.78, hips=(.09, -.18, -.76), hipr=(3, 14, -5), neck=(20, -6, 13), head=(8, -28, 8), jaw=3),
           P(2.12, neck=(4, -2, 4), head=(-8, -8, 0), jaw=15, hips=(.09, -.17, -.73)), P(2.26, neck=(3, -2, 3), head=(-9, -7, -1), jaw=17), P(2.52, neck=(24, -8, 15), head=(9, -34, 10), jaw=6, flare=-4, hips=(.09, -.18, -.77), tail=(0, 0)),
           P(2.62, neck=(21, -8, 15), jaw=2), P(2.74, neck=(25, -8, 15), jaw=5), P(3.0, hips=(.09, -.18, -.78), flare=-6)],
)
LENGTH = dict(Idle=2., Stalk=1.6, Roar=2.5, SwipeR=1.8, SwipeL=1.8, Combo3=3.4, Slam=3., Lunge=2., ShardBurst=2.4, Stagger=1.5, Death=3.)
LOOPS = ('Idle', 'Stalk')
WALK_T, STRIDE, STANCE = 1.6, .78, .66                                             # ground speed = STRIDE / (STANCE * WALK_T)
LEAD = dict(hips=.05, hipr=.05, spine=.03, neck=-.02, head=-.045, flare=-.03)      # hips first, then the back; the head arrives late


def controls(keys, step_ok=True):
    out, cur = [], dict(IDLE)
    for t, k in keys:
        cur = dict(IDLE) if k is None else {**cur, **k}
        if out and abs(out[-1][0] - t) < 1e-6:                                     # a second key at the same time adds to the first
            out[-1] = (t, cur)
        else:
            out.append((t, cur))
    T = np.array([t for t, _ in out])
    f = {k: PchipInterpolator(T, np.array([np.atleast_1d(np.asarray(c[k], float)) for _, c in out])) for k in IDLE}
    lead = {**LEAD, 'jaw': 0}

    def at(t):
        c = {k: g(np.clip(t + lead.get(k, 0) * np.clip(min(t, T[-1] - t) / .25, 0, 1), 0, T[-1])) for k, g in f.items()}
        i = min(np.searchsorted(T, t, 'right') - 1, len(T) - 2)
        s = (t - T[i]) / (T[i + 1] - T[i])
        for k in ('paL', 'paR', 'ftL', 'ftR'):                                      # a paw that changes place on the floor is lifted, not dragged
            p, q = out[i][1][k], out[i + 1][1][k]
            d = np.hypot(q[0] - p[0], q[1] - p[1])
            if d > .02 and max(p[2], q[2]) < .001 and T[-1] - t > -1e-6 and step_ok:
                c[k][2] += np.sin(np.pi * s) * min(.07, .5 * d)
        return c
    return at, T[-1]


def walk(t):
    """four beats: left hind, left fore, right hind, right fore; the head hangs low and swings against the shoulders"""
    ph = t / WALK_T * 2 * np.pi
    c = {k: np.array(v, float) for k, v in IDLE.items()}
    for k, o in (('ftL', 0.), ('paL', .25), ('ftR', .5), ('paR', .75)):
        u = (t / WALK_T - o) % 1                                                   # 0 = the paw lands
        fore, x = k[:2] == 'pa', (1 if k[-1] == 'L' else -1)
        if u < STANCE:
            v = u / STANCE
            y, z, p = -STRIDE / 2 + STRIDE * v, 0, 30 * np.clip((v - .74) / .26, 0, 1) ** 1.5
        else:
            v = (u - STANCE) / (1 - STANCE); e = v * v * (3 - 2 * v)
            y, z = STRIDE / 2 - STRIDE * e, (.20 if fore else .13) * np.sin(np.pi * v) ** 1.2
            p = 30 * (1 - min(1, v / .55)) ** 1.2 - (16 if fore else 10) * np.sin(np.pi * np.clip((v - .30) / .50, 0, 1)) 
            if fore:
                c['cu' + k[-1]] = np.array([12 * np.sin(np.pi * v) ** 2])
        c[k] = V(-x * .06, y + (.03 if fore else .0), z)
        c[k[:2] + 'r' + k[-1]] = V(p, 0, 0)
    s = np.sin
    c['hips'] = V(.05 * s(ph - .5), .03 + .012 * s(2 * ph), -.10 + .022 * s(2 * ph - 1.2))
    c['hipr'] = V(2 + 1.2 * s(2 * ph + .5), 4.5 * s(ph - .3), 6 * s(ph + .2))
    c['spine'] = V(4 + 1.5 * s(2 * ph - .6), -7 * s(ph - 1.6), -9 * s(ph + .2))
    c['shL'], c['shR'] = V(5 * s(ph - 1.6), 0, 0), V(-5 * s(ph - 1.6), 0, 0)
    c['neck'] = V(13 + 2 * s(2 * ph - 1.4), 2 * s(ph - 1.9), 4 * s(ph - .2))
    c['head'] = V(-5 - 2.5 * s(2 * ph - 2.0), 3 * s(ph - 2.2), 3 * s(ph - .5))
    c['jaw'] = np.array([-8 + 2.5 * s(2 * ph - 2.4)])
    c['flare'] = np.array([1.5 * s(2 * ph - 1.)])
    c['tail'] = V(1, -13 * s(ph - .6))
    return c


# ---------------------------------------------------------------- tail
TREST = np.array(TP)
TR = np.array([t[3] for t in TAIL])
TL = np.linalg.norm(np.diff(TREST, axis=0), axis=1)


def tail_goal(M, c):
    pit, yaw = np.ravel(c['tail'])
    X, R = [tp(M['hips'], TREST[0])], M['hips'][:3, :3]
    flat = turn(R @ V(0, 1, 0), V(0, 1, 0)).as_matrix() @ R                         # the far tail stays level, only its root follows the hips
    for i in range(1, 7):
        k = min(1, i / 4)
        Q = eul((-pit * i / 3.5, 0, -yaw * i / 3.5)) @ Rot.from_rotvec(Rot.from_matrix(flat @ R.T).as_rotvec() * k).as_matrix() @ R
        X.append(X[-1] + Q @ (TREST[i] - TREST[i - 1]))
    return np.array(X)


def clampz(X):
    for i in range(1, 7):
        d = X[i] - X[i - 1]
        X[i] = X[i - 1] + d / np.linalg.norm(d) * TL[i - 1]
        lo = TREST[i, 2] - (.0 if i > 2 else .10)
        if X[i, 2] < lo:
            d = X[i] - X[i - 1]
            dz = np.clip(lo - X[i - 1, 2], -TL[i - 1] * .98, TL[i - 1] * .98)
            h = d * (1, 1, 0); h = h / (np.linalg.norm(h) + 1e-9) * np.sqrt(TL[i - 1] ** 2 - dz * dz)
            X[i] = X[i - 1] + h + (0, 0, dz)
    return X


def tail(MS, CS, loop, x0=None):
    """each joint chases its goal, the tip latest: lag and overshoot"""
    G = [clampz(tail_goal(M, c)) for M, c in zip(MS, CS)]
    n = len(G)
    seq = list(range(n - 1)) * 4 + [n - 1] if loop else list(range(n))
    X = (G[0] if x0 is None else x0).copy(); U = np.zeros_like(X)
    w = np.array([0, 22, 17, 13, 10.5, 9, 8.])[:, None]
    out = [None] * n
    for a, i in enumerate(seq):
        g = G[i]
        gp = G[seq[max(0, a - 1)]]
        for b in range(6):
            dt = 1 / FPS / 6
            q = gp + (g - gp) * (b + 1) / 6
            U += (w * w * (q - X) - 2 * .62 * w * U) * dt
            X = X + U * dt
            X[0] = q[0]
            Y = clampz(X.copy()); U += (Y - X) * 4; X = Y
        out[i] = X.copy()
    if loop:
        out[-1] = out[0].copy()
    return out


def tail_bones(M, X):
    p = 'hips'
    for i in range(6):
        n = f'tail{i + 1}'
        R = M[p][:3, :3]
        M[n] = place(turn(R @ (TREST[i + 1] - TREST[i]), X[i + 1] - X[i]).as_matrix() @ R, TREST[i], X[i])
        p = n


# ---------------------------------------------------------------- floor
S = low_skin()
NAMES = ('body', 'claws', 'head', 'horns', 'jaw', 'teethj')
VV, TT, WW = (np.concatenate([S[n][i] for n in NAMES]) for i in range(3))
DOM = TT[:, 0]
grp = lambda *n: np.isin(DOM, [BI[k] for k in BN if any(k.startswith(a) for a in n)])
G_TAIL, G_HEAD, G_TRUNK = grp('tail'), grp('head', 'jaw', 'neck', 'crest1'), grp('hips', 'spine', 'chest', 'shoulder', 'crest2')
G_PAW, G_LEG = grp('hand', 'toes', 'foot', 'hindtoes'), grp('upperarm', 'forearm', 'thigh', 'shin')


def low(M, m):
    return skin(VV[m], TT[m], WW[m], M)[:, 2]


G_LIMB = [grp('upperarm_L', 'forearm_L'), grp('upperarm_R', 'forearm_R'), grp('thigh_L', 'shin_L'), grp('thigh_R', 'shin_R')]


def pose(c, fix):
    """solve, then push the trunk and the head out of the floor"""
    c = {k: np.array(v, float) for k, v in c.items()}
    c['hips'][2] += fix[0]; c['neck'][0] -= fix[1]
    for k, a in zip(('elL', 'elR', 'knL', 'knR'), fix[2:]):
        c[k][2] += a
    return (*solve(c), c)


EDG = np.unique(np.sort(np.concatenate([(f := np.load(OUT + 'low/low.npz')['body/f'])[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)
L0 = np.linalg.norm(S['body'][0][EDG[:, 0]] - S['body'][0][EDG[:, 1]], axis=1)


def stretch(M):
    v = skin(*S['body'], M)
    return np.linalg.norm(v[EDG[:, 0]] - v[EDG[:, 1]], axis=1) - L0


def clip(name, x0):
    at, dur = (walk, WALK_T) if name == 'Stalk' else controls(CLIPS[name], name != 'Death')
    n = round(LENGTH[name] * FPS)
    assert abs(dur - LENGTH[name]) < 1e-6
    fix = np.zeros((n + 1, 6))
    for it in range(12):
        res = [pose(at(i / FPS), fix[i]) for i in range(n + 1)]
        a = np.array([[max(0, .004 - low(M, G_TRUNK).min()), max(0, .004 - low(M, G_HEAD).min()), *(max(0, .002 - low(M, g).min()) for g in G_LIMB)] for M, _, _ in res])
        if a.max() < .003:
            break
        if it > 3:
            a[:, 0] = a[:, 0] + np.array([max(0, .002 - low(M, G_LEG | G_PAW).min()) for M, _, _ in res]) * (name == 'Death')
        add = a * (1, 48, 4, 4, 4, 4)
        for k in range(3):                                                        # spread the push over the neighbouring frames so nothing pops
            add = np.maximum(add, .75 * np.maximum(np.r_[add[1:], add[-1:]], np.r_[add[:1], add[:-1]]))
        if name != 'Death':
            add[[0, -1]] = 0
        fix += add
    MS = [r[0] for r in res]
    X = tail(MS, [r[2] for r in res], name in LOOPS, x0)
    if name not in LOOPS:
        X[0] = x0.copy()
        for j in range(12):                                                       # come to rest in the idle tail
            if name != 'Death':
                w = 1 - j / 12; w = w * w * (3 - 2 * w)
                X[-1 - j] = clampz(X[-1 - j] * (1 - w) + x0 * w)
    for M, x in zip(MS, X):
        for _ in range(12):
            tail_bones(M, x)
            z, done = low(M, G_TAIL), True
            for i in range(6):
                k = DOM[G_TAIL] == BI[f'tail{i + 1}']
                if z[k].min() < .0:
                    done = False
                    x[i + 1:, 2] += -z[k].min() + .002
            if done:
                break
    Z = np.array([[low(M, g).min() for g in (G_PAW, G_LEG, G_TRUNK, G_HEAD, G_TAIL)] for M in MS])
    mm = {}
    for i, r in enumerate(res):
        for k, v in r[1].items():
            mm[k] = max(mm.get(k, (0, 0)), (v, i / FPS))
    bad = ' '.join(f'{k} {v * 100:.0f}cm@{t:.2f}' for k, (v, t) in mm.items() if v > .01)
    f = lambda c: f'{Z[:, c].min() * 100:5.1f}@{Z[:, c].argmin() / FPS:.2f}'
    lo = Z.min(1)
    print(f'{name:11s} lowest {lo.min() * 100:5.1f}..{lo.max() * 100:4.1f} cm | min paw {f(0)} leg {f(1)} trunk {f(2)} head {f(3)} tail {f(4)} | push {fix[:, 0].max() * 100:.0f}cm {fix[:, 1].max():.0f}deg | stretch {max((stretch(M).max(), i) for i, M in enumerate(MS[::3]))} short: {bad}', flush=True)
    return np.array([[M[b] for b in BN] for M in MS]), X[0]


if __name__ == '__main__':
    import os
    p = OUT + 'low/anim.npz'
    out = {}
    out['Idle'], x0 = clip('Idle', None)
    for n in LENGTH:
        if n != 'Idle' and (len(sys.argv) < 2 or n in sys.argv[1:]):
            out[n] = clip(n, x0)[0]
    old = dict(np.load(p)) if os.path.exists(p) and len(sys.argv) > 1 else {}
    np.savez(p, **{n: {**old, **out}[n] for n in LENGTH if n in {**old, **out}})
