"""python shot.py view width height samples out.png [grey|stage] [part,part]"""
import sys, bpy
from skin import *

if __name__ == '__main__':
    view, w, h, spp, out = sys.argv[1], *map(int, sys.argv[2:5]), sys.argv[5]
    mode = sys.argv[6] if len(sys.argv) > 6 else 'stage'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    load(sys.argv[7].split(',') if len(sys.argv) > 7 else None)
    if mode == 'stage':
        stage(*SHOTS[view])
    else:                                                        # plain room light, no fog
        n = N('grey')
        add_mesh('g', F([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)]), np.array([[0, 1, 2, 3]]), n.finish((.18, .18, .18), .9))
        cam(*SHOTS[view])
        world((.75, .76, .78), .55)
        light('AREA', (-2.5, -4, 4.5), (0, -.5, 1), 260, (1, .97, .92), 2.)
        light('AREA', (3, 2.5, 4.5), (0, -.5, 1), 160, (1, 1, 1), 2.)
    raw = out.replace('.png', '_raw.png')
    render(raw, w, h, spp)
    grade(raw, out) if mode == 'stage' else os.replace(raw, out)
    if mode == 'stage':
        os.remove(raw)
