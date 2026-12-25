"""Front, side and back of the baked model in the idle stance. python turnaround.py out.png"""
import bpy, sys
import numpy as np
from export import build, play
from look import *
from mathutils import Matrix, Vector

arm, obs, acts, an = build()
play(arm, acts['Hask_Idle']); bpy.context.scene.frame_set(0)
dg = bpy.context.evaluated_depsgraph_get()
him = bpy.data.collections.new('him')
for i, yaw in enumerate((0, -90, 180)):
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        c = bpy.data.objects.new('c', me)
        c.matrix_world = Matrix.Translation(((i - 1) * 3.8, 0, 0)) @ Matrix.Rotation(np.radians(yaw), 4, 'Z')
        him.objects.link(c)
    x = (i - 1) * 3.8
    p = Vector((.05, -.05, 1.75)); p.rotate(Matrix.Rotation(np.radians(yaw), 3, 'Z'))
    light('POINT', (x + p.x, p.y, p.z), (0, 0, 0), 6, (.10, 1, .34), .05)
bpy.context.scene.collection.children.link(him)
for o in obs:
    o.hide_render = True
g = N('floor'); m = g.finish((.035, .038, .040), .8)
for k in ([(-12, -9, 0), (12, -9, 0), (12, 7, 0), (-12, 7, 0)], [(-14, 6, -1), (14, 6, -1), (14, 6, 9), (-14, 6, 9)]):
    add_mesh('g', np.array(k, float), np.array([[0, 1, 2, 3]]), m)
light('AREA', (-5, -7, 6), (0, 0, 1.5), 1300, (.95, .98, 1), 3.)
light('AREA', (6, -6, 3), (0, 0, 1.5), 260, (.7, .85, 1), 4.)
for x in (-3.8, 0, 3.8):
    o = light('AREA', (x + 1.6, 2.6, 3.4), (x, 0, 1.6), 260, (.3, 1, .55), 1.2); o.light_linking.receiver_collection = him
    o = light('AREA', (x - 1.6, 2.4, 3.6), (x, 0, 1.6), 200, (.8, .9, 1), 1.2); o.light_linking.receiver_collection = him
world((.3, .35, .4), .35)
c = camera((0, -16, 3.6), (0, 0, 1.55), 50)
c.data.type, c.data.ortho_scale = 'ORTHO', 11.4
render(sys.argv[1], 1920, 700, 48)
