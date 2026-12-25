"""python hero.py hero|closeup width height samples out.png : beauty shots of the high poly"""
import sys, bpy
import numpy as np
import rig
from look import *
from stage import stage, grade

HERO = dict(rig.NEUTRAL, hips=(-.03, -.02, -.05), hipr=(2, 3, -4), spine=(-9, -4, -4), head=(2, -8, 14), footL=(.12, .10, 0), footrL=(0, 0, 20), footR=(-.05, -.16, 0), footrR=(0, 0, -18),
            wpos=(-.78, -.46, 1.80), waxis=(-.06, -.10, -1), wedge=(-1, .15, 0), lh=(.78, -.16, 1.22), lhdir=(.05, -.35, -1), curlL=.25, claviR=(0, -4, 0))
SHOTS = dict(hero=((.95, -5.2, .50), (-.10, 0, 1.63), 50), closeup=((1.0, -2.5, 1.95), (.02, -.05, 2.12), 52))


def poser(c):
    M = rig.solve(c)

    def f(n, bind, v):
        z = np.load(W + n + '.npz')
        if bind == 'weapon':
            v = v @ rig.WR.T + rig.WO
        return rig.skin(v, *rig.weights(bind, v, z['uv'] if 'uv' in z else None), M)
    return f, M


if __name__ == '__main__':
    shot, w, h, spp, out = sys.argv[1], *map(int, sys.argv[2:5]), sys.argv[5]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    f, M = poser(HERO)
    load(pose=f)
    stage(*SHOTS[shot])
    from model import CORE
    light('POINT', rig.tp(M['Spine3'], CORE + (0, -.02, 0)), (0, 0, 0), 7, (.10, 1, .34), .05)
    render('/tmp/bl/raw.png', w, h, spp)
    grade('/tmp/bl/raw.png', out)
