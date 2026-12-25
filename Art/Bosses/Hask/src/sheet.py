"""Contact sheet of one clip: python sheet.py clip out.png view t0 t1 ..."""
import sys, bpy
import numpy as np
import rig
from look import *
from look_low import baked


def low_skin(z=None):
    """rest vertices and bone weights of every low part"""
    z = z or np.load('/tmp/bl/low.npz')
    out = {}
    for k in z:
        if k[-2:] == '/v':
            n = k[:-2]
            s = np.load(W + n + '.npz'); bind = str(s['bind'])
            v = z[k].astype(float)
            uv = None
            if 'uv' in s:
                from scipy.spatial import cKDTree
                uv = s['uv'][cKDTree(s['v']).query(v)[1]]
            if bind == 'weapon':
                v = v @ rig.WR.T + rig.WO
            out[n] = (v, *rig.weights(bind, v, uv))
    return out


if __name__ == '__main__':
    clip, out, view, ts = sys.argv[1], sys.argv[2], sys.argv[3], [float(a) for a in sys.argv[4:]]
    A = np.load('/tmp/bl/anim.npz')[clip]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    z, S = np.load('/tmp/bl/low.npz'), low_skin()
    H, L = baked('Hask'), baked('Lychgate')
    yaw = np.radians({'front': 0, 'q': -38, 'side': -85, 'ql': 38, 'back': 180}[view])
    R = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
    nc = min(5, len(ts)); nr = -(-len(ts) // nc)
    w, h = 3.6, 4.1
    for i, t in enumerate(ts):
        M = {b: A[min(round(t * 30), len(A) - 1)][j] for j, b in enumerate(rig.BN)}
        for n, (v, tp_, wt) in S.items():
            p = rig.skin(v, tp_, wt, M) @ R.T
            p += (i % nc * w, 0, -(i // nc) * h)
            o = add_mesh(n, p, z[n + '/f'], L if n == 'lychgate' else H)
            o.data.uv_layers.new(name='UVMap').uv.foreach_set('vector', z[n + '/uv'].astype('f').ravel())
        add_mesh('fl', np.array([(-1.75, -2.5, 0), (1.75, -2.5, 0), (1.75, 2, 0), (-1.75, 2, 0)]) + (i % nc * w, 0, -(i // nc) * h - .005), np.array([[0, 1, 2, 3]]))
    c = camera(((nc - 1) * w / 2, -20, 5.0 + 1.75 - (nr - 1) * h / 2), ((nc - 1) * w / 2, 0, 1.75 - (nr - 1) * h / 2), 50)
    c.data.type, c.data.ortho_scale = 'ORTHO', max(nc * w, nr * h)
    world((.5, .55, .6), 1.)
    l = light('SUN', (-3, -6, 6), (0, 0, 0), 5, (1, .97, .92)); l.data.angle = .2
    k = 1500 / max(nc * w, nr * h)
    render(out, int(nc * w * k), int(nr * h * k), 6)
