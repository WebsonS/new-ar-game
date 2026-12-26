"""Contact sheet of one clip: python sheet.py clip out.jpg view t0 t1 ..."""
import sys, bpy
from rig import *
from look import *
from look_low import baked, low_object

if __name__ == '__main__':
    name, out, view, ts = sys.argv[1], sys.argv[2], sys.argv[3], [float(a) for a in sys.argv[4:]]
    A = np.load(OUT + 'low/anim.npz')[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    z, S, H = np.load(OUT + 'low/low.npz'), low_skin(), baked()
    yaw = np.radians({'front': 0, 'q': 40, 'side': 90, 'ql': -40, 'back': 180}[view])
    R = Rot.from_euler('z', yaw).as_matrix()
    nc = min(4, len(ts)); nr = -(-len(ts) // nc)
    w, h = (5.6 if view in ('side', 'q', 'ql') else 4.2), 4.3
    for i, t in enumerate(ts):
        M = A[min(round(t * 30), len(A) - 1)]
        off = np.array((i % nc * w, 0, -(i // nc) * h))
        for n, (v, t_, wt) in S.items():
            low_object(z, n, H, skin(v, t_, wt, M) @ R.T + off)
        add_mesh('fl', np.array([(-w * .49, -2.6, 0), (w * .49, -2.6, 0), (w * .49, 3, 0), (-w * .49, 3, 0)]) + off - (0, 0, .004), np.array([[0, 1, 2, 3]]))
    cx, cz = (nc - 1) * w / 2, 1.85 - (nr - 1) * h / 2
    c = camera((cx, -20, cz + 2.6), (cx, 0, cz), 50)
    c.data.type, c.data.ortho_scale = 'ORTHO', max(nc * w, nr * h)
    world((.6, .65, .7), 1.6)
    light('SUN', (-3, -6, 6), (0, 0, 0), 9, (1, .97, .92)).data.angle = .2
    k = 1400 / max(nc * w, nr * h)
    bpy.context.scene.render.image_settings.file_format = 'JPEG'
    render(out, int(nc * w * k), int(nr * h * k), 6)
