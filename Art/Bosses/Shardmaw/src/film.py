"""Moves reel of the baked game model from the player's eye. python film.py plate | test clip t ... | run worker workers | join"""
import bpy, sys, os, time, subprocess
import numpy as np
from PIL import Image
from skin import *
from export import build, play, verts
from scipy.ndimage import distance_transform_edt
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as proj

REEL = ('Roar', 'Stalk', 'SwipeR', 'SwipeL', 'Combo3', 'Lunge', 'Slam', 'ShardBurst', 'Stagger', 'Idle', 'Death')
R = '/tmp/bl/shard/reel/'
OUTF = '/mnt/project-files/renders/bosses/Shardmaw_new_moves.mp4'
W_, H_ = 1280, 720


def shot(path, spp, clear):
    s = bpy.context.scene
    s.render.film_transparent = clear
    s.render.image_settings.color_mode = 'RGBA' if clear else 'RGB'
    render(path, W_, H_, spp)


if __name__ == '__main__':
    os.makedirs(R, exist_ok=True)
    mode = sys.argv[1]
    fr = []
    an0 = np.load(OUT + 'low/anim.npz')
    for c in REEL:
        n = len(an0[c]) - 1
        fr += [(c, f) for f in range(0, 30 if c == 'Idle' else n, 2)] + ([(c, n)] * 12 if c == 'Death' else [])
    if mode == 'join':
        import imageio_ffmpeg
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error', '-framerate', '15', '-i', R + '%05d.jpg', '-vf', "eq=gamma=1.2:contrast=1.12:saturation=1.1,crop=1152:648:30:24,scale=1280:720:flags=lanczos,curves=all='0/0 0.3/0.15 0.55/0.45 1/1'", '-r', '30', '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUTF], check=True)
        print(len(fr), 'frames', len(fr) / 15, 's'); sys.exit()
    arm, ob, acts, an = build()
    floor()
    cam((-2.05, -6.6, 1.6), (.0, -.6, 1.60), 41)                                      # 4.8 m from the head
    world((.10, .125, .15), 1.)
    fogcard((1.5, 7.5, 2.6), (26, 16), 1., (.13, .155, .18, 1), 1, 1.0, .9)
    him = bpy.data.collections.new('him'); him.objects.link(ob)
    light('AREA', (-4.2, -5.2, 5.2), (0, -.8, 1.2), 980, (.95, .98, 1.), 1.6)
    light('AREA', (3.6, -5.0, 2.4), (0, -.8, 1.2), 210, (.75, .88, 1.), 2.)
    for p, e in (((3.4, 3.4, 4.0), 800), ((-3.6, 3.2, 3.6), 600)):
        light('AREA', p, (0, 0, 1.4), e, (.42, .78, 1.), 1.).light_linking.receiver_collection = him
    s = bpy.context.scene
    O = bpy.data.objects
    sett = [o for o in O if o.name.startswith('fog') or o.name in ('floor', 'rubble', 'monoliths')]
    s.cycles.max_bounces = 3
    if mode == 'plate':
        ob.hide_render = True
        shot(R + 'back.png', 64, False)
        sys.exit()
    for o in sett:
        bpy.data.objects.remove(o)
    fl = add_mesh('catch', np.array([(-6, -6, 0), (6, -6, 0), (6, 3.1, 0), (-6, 3.1, 0)], float), np.array([[0, 1, 2, 3]]))
    fl.is_shadow_catcher = True
    back = np.asarray(Image.open(R + 'back.png').convert('RGB'), float)
    s.cycles.denoising_quality, s.cycles.denoising_prefilter = 'FAST', 'FAST'
    if mode == 'test':
        todo = [(f'{R}t{i}.jpg', c, round(float(t) * 30)) for i, (c, t) in enumerate(zip(sys.argv[2::2], sys.argv[3::2]))]
    else:
        i, n = int(sys.argv[2]), int(sys.argv[3])
        todo = [(f'{R}{k:05d}.jpg', *fr[k]) for k in range(i, len(fr), n)]
        s.render.threads_mode, s.render.threads = 'FIXED', max(1, 4 // n)
    t0 = time.time()
    for p, c, f in todo:
        if os.path.exists(p) and mode == 'run':
            continue
        if time.time() - t0 > 500:
            break
        play(arm, acts[c]); s.frame_set(f)
        q = p.replace('.jpg', '_h.png')
        v = verts(ob)[::7]                                                              # render only the box around it and its shadow
        v = np.concatenate([v, v * (1, 1, 0) + (.5, .5, 0)])
        x, y = np.array([proj(s, s.camera, Vector(k))[:2] for k in v[::5]]).T
        b = x.min() - .05, x.max() + .06, y.min() - .06, y.max() + .06
        s.render.use_border = True
        s.render.border_min_x, s.render.border_max_x, s.render.border_min_y, s.render.border_max_y = b
        shot(q, 6, True)
        h = np.asarray(Image.open(q), float).copy(); os.remove(q)
        m = np.zeros((H_, W_)); m[max(0, int(H_ * (1 - b[3]))):int(H_ * (1 - b[2])), max(0, int(W_ * b[0])):int(W_ * b[1])] = 1
        h[..., 3] *= np.clip(distance_transform_edt(np.pad(m, 1, mode='edge'))[1:-1, 1:-1] / 40, 0, 1)
        a = h[..., 3:] / 255
        o = back * (1 - a) + h[..., :3] * a
        Image.fromarray(o.clip(0, 255).astype('u1')).save(p + '.tmp', 'JPEG', quality=93); os.replace(p + '.tmp', p)
        if mode == 'test':
            print('frame', round(time.time() - t0, 1), flush=True)
