"""Moves reel of the baked model in the fog set. The camera never moves, so the set is rendered once and Hask is laid over it with his shadow.
python film.py plates | python film.py test clip t ... | python film.py run start step  (frames go to /tmp/bl/reel, laid over the plates there)"""
import bpy, sys, os, time
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from mathutils import Vector
from export import build, play
from stage import stage
from look import *

REEL = ('Hask_Salute', 'Hask_GateSlam', 'Hask_ThresholdSweep', 'Hask_DragAndRise', 'Hask_ShoulderBar', 'Hask_TwoTolls', 'Hask_Stagger', 'Hask_Death')
R = '/tmp/bl/reel/'
W_, H_ = 1280, 720


def shot(path, spp, clear):
    s = bpy.context.scene
    s.render.film_transparent = clear
    s.render.image_settings.color_mode = 'RGBA' if clear else 'RGB'
    render(path, W_, H_, spp)


if __name__ == '__main__':
    os.makedirs(R, exist_ok=True)
    mode = sys.argv[1]
    arm, obs, acts, an = build()
    stage((2.5, -8.4, 1.45), (-.25, -.35, 1.68), 41)
    core = light('POINT', (0, 0, 0), (0, 0, 0), 7, (.10, 1, .34), .05)
    core.parent, core.parent_type, core.parent_bone = arm, 'BONE', 'Spine2'
    core.location = (.06, -.10, .06)
    O = bpy.data.objects
    fogs = [o for o in O if o.name.startswith('fog')]
    front, sett = fogs[-1:], fogs[:-1] + [O['ground'], O['debris'], O['stones']]
    s = bpy.context.scene
    hide = lambda L, h: [setattr(o, 'hide_render', h) for o in L]
    if mode == 'plates':
        hide(obs + front, True)
        shot(R + 'back.png', 64, False)
        hide(front, False); hide(sett, True)
        shot(R + 'front.png', 32, True)
        sys.exit()
    hide(front + sett, True)
    fl = add_mesh('catch', np.array([(-5, -5, 0), (5, -5, 0), (5, 5, 0), (-5, 5, 0)], float), np.array([[0, 1, 2, 3]]))
    fl.is_shadow_catcher = True
    s.cycles.max_bounces = 3
    back, fr_ = np.asarray(Image.open(R + 'back.png').convert('RGB'), float), np.asarray(Image.open(R + 'front.png'), float)
    s.cycles.use_auto_tile = False
    s.cycles.denoising_quality, s.cycles.denoising_prefilter = 'FAST', 'FAST'
    for i in [o for o in sett]:
        bpy.data.objects.remove(i)
    spp = int(os.environ.get('SPP', 5))
    fr = [(c, f) for c in REEL for f in range(len(an[c]))]
    todo = [(f'{R}t{i}.jpg', c, round(float(t) * 30)) for i, (c, t) in enumerate(zip(sys.argv[2::2], sys.argv[3::2]))] if mode == 'test' else \
        [(f'{R}{k:05d}.jpg', *fr[k]) for k in range(int(sys.argv[2]), len(fr), int(sys.argv[3]))]
    if mode == 'run':
        s.render.threads_mode, s.render.threads = 'FIXED', max(1, 4 // int(sys.argv[3]))
    for p, c, f in todo:
        if os.path.exists(p) and mode == 'run':
            continue
        t0 = time.time()
        play(arm, acts[c]); s.frame_set(f)
        from bpy_extras.object_utils import world_to_camera_view as proj                # render only the box around him
        pts = [b.tail for b in arm.pose.bones] + [arm.pose.bones['Weapon'].matrix @ Vector((x, 1.9, x)) for x in (-.3, .3)] + [arm.pose.bones['Head'].matrix @ Vector((x, 1.1, z)) for x in (-.8, .8) for z in (-.3, .3)]
        P = np.array([proj(s, s.camera, Vector(v))[:2] for v in pts])
        (x0, y0), (x1, y1) = P.min(0) - (.11, .15), P.max(0) + (.17, .13)
        s.render.use_border = True
        s.render.border_min_x, s.render.border_max_x, s.render.border_min_y, s.render.border_max_y = x0, x1, y0, y1
        q = p.replace('.jpg', '_h.png')
        shot(q, spp, True)
        h = np.asarray(Image.open(q), float); os.remove(q)
        m = np.zeros((H_, W_)); m[max(0, int(H_ * (1 - y1))):int(H_ * (1 - y0)), max(0, int(W_ * x0)):int(W_ * x1)] = 1
        h[..., 3] *= np.clip(distance_transform_edt(np.pad(m, 1, mode='edge'))[1:-1, 1:-1] / 90, 0, 1)                  # let the shadow fade at the border of the box
        o = back * (1 - h[..., 3:] / 255) + h[..., :3] * h[..., 3:] / 255
        o = o * (1 - fr_[..., 3:] / 255) + fr_[..., :3] * fr_[..., 3:] / 255
        Image.fromarray(o.clip(0, 255).astype('u1')).save(p, quality=93)
        if mode == 'test':
            print('frame', round(time.time() - t0, 1), flush=True)
