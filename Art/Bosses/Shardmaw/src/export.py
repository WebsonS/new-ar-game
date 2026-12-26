"""Armature, one skinned mesh and the actions -> Shardmaw.fbx; then import it again and measure every frame."""
import bpy, os, sys
import numpy as np
from mathutils import Matrix
import rig
from rig import *
from anim import LENGTH, FPS
from look import add_mesh
from look_low import baked

FBX = os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..'] * 4, 'Assets/_Project/Art/Shardmaw/Shardmaw.fbx')


def skinned(z, S, arm, mat):
    V_, F_, U_, T_, W_, k = [], [], [], [], [], 0
    for n, (v, t, w) in S.items():
        V_.append(v); F_.append(z[n + '/f'] + k); U_.append(z[n + '/uv']); T_.append(t); W_.append(w); k += len(v)
    v, f, uv, t, w = (np.concatenate(a) for a in (V_, F_, U_, T_, W_))
    o = add_mesh('Shardmaw', v, f, mat)
    o.data.uv_layers.new(name='UVMap').uv.foreach_set('vector', uv.astype('f').ravel())
    gs = [o.vertex_groups.new(name=n) for n in BN]
    for c in range(4):
        for i in np.flatnonzero(w[:, c]):
            gs[t[i, c]].add([int(i)], float(w[i, c]), 'REPLACE')
    o.modifiers.new('Armature', 'ARMATURE').object = arm
    o.parent = arm
    return o


def armature():
    a = bpy.data.objects.new('Shardmaw_Rig', bpy.data.armatures.new('Shardmaw_Rig'))
    bpy.context.scene.collection.objects.link(a)
    bpy.context.view_layer.objects.active = a
    bpy.ops.object.mode_set(mode='EDIT')
    for n, (p, h, t) in B.items():
        e = a.data.edit_bones.new(n)
        e.head, e.tail = h, t
        if p:
            e.parent = a.data.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    for p in a.pose.bones:
        p.rotation_mode = 'QUATERNION'
    return a


def action(arm, name, A):
    """rest-to-pose matrices -> local keys on every frame"""
    rest = np.array([np.array(arm.data.bones[n].matrix_local) for n in BN])
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    slot = act.slots.new('OBJECT', arm.name)
    bag = act.layers.new('L').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    T = len(A)
    fr = np.arange(T, dtype='f')
    G = A @ rest
    for i, n in enumerate(BN):
        p = B[n][0]
        L = np.linalg.inv(rest[i]) @ G[:, i] if p is None else np.linalg.inv(np.linalg.inv(rest[BI[p]]) @ rest[i]) @ np.linalg.inv(G[:, BI[p]]) @ G[:, i]
        q = np.array([Matrix(m[:3, :3]).to_quaternion() for m in L])
        for j in range(1, T):
            if q[j] @ q[j - 1] < 0:
                q[j] *= -1
        for path, d in (('rotation_quaternion', q), ('location', L[:, :3, 3])):
            for c in range(d.shape[1]):
                fc = bag.fcurves.new(f'pose.bones["{n}"].{path}', index=c)
                fc.keyframe_points.add(T)
                fc.keyframe_points.foreach_set('co', np.stack([fr, d[:, c]], 1).astype('f').ravel())
                fc.keyframe_points.foreach_set('interpolation', np.ones(T, 'i'))
    act.frame_range = (0, T - 1)
    return act, slot


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.unit_settings.system = FPS, 'METRIC'
    z, S, an = np.load(OUT + 'low/low.npz'), low_skin(), np.load(OUT + 'low/anim.npz')
    arm = armature()
    ob = skinned(z, S, arm, baked())
    acts = {n: action(arm, n, an[n]) for n in LENGTH}
    arm.animation_data_create()
    return arm, ob, acts, an


def play(arm, a):
    arm.animation_data.action = a[0]
    arm.animation_data.action_slot = a[1]


def verts(ob):
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    v = np.empty(len(e.data.vertices) * 3, 'f'); e.data.vertices.foreach_get('co', v)
    m = np.array(e.matrix_world)
    return v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


if __name__ == '__main__':
    arm, ob, acts, an = build()
    play(arm, acts['Idle']); bpy.context.scene.frame_set(0)
    os.makedirs(os.path.dirname(FBX), exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=FBX, object_types={'ARMATURE', 'MESH'}, global_scale=1., apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', bake_space_transform=False,
                             add_leaf_bones=False, use_armature_deform_only=True, bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False, bake_anim_step=1., bake_anim_simplify_factor=0.,
                             mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = FPS
    bpy.ops.import_scene.fbx(filepath=FBX)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    ms = [o for o in bpy.data.objects if o.type == 'MESH']
    o = ms[0]
    o.data.calc_loop_triangles()
    c = np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices])
    print('RE-IMPORT', len(ms), 'mesh', len(o.data.loop_triangles), 'tris', len(o.data.materials), 'material', len(arm.data.bones), 'bones, max influences', max(len([g for g in v.groups if g.weight > 0]) for v in o.data.vertices),
          'box', c.min(0).round(2), c.max(0).round(2), 'scale', arm.scale[:], len(bpy.data.actions), 'actions')
    W = {}
    for n, i in (('hand_L', 0), ('hand_R', 0), ('foot_L', 0), ('foot_R', 0)):
        W[n] = [v.index for v in o.data.vertices if any(o.vertex_groups[g.group].name in (n.replace('hand', 'toes').replace('foot', 'hindtoes'),) and g.weight > .95 for g in v.groups)]
    for n in LENGTH:
        a = next(a for a in bpy.data.actions if a.name.split('|')[-1] == n or a.name.split('|')[1:2] == [n])
        arm.animation_data.action = a
        arm.animation_data.action_slot = a.slots[0]
        f0, f1 = map(int, a.frame_range)
        zs, prev, slip = [], None, (0, 0, '')
        for f in range(f0, f1 + 1):
            s.frame_set(f)
            v = verts(o)
            zs.append(v[:, 2].min())
            if prev is not None:
                for k, ix in W.items():
                    p, q = prev[ix], v[ix]
                    m = (p[:, 2] < .004) & (q[:, 2] < .004)                        # points resting on the floor in both frames
                    if m.sum() > 5:
                        d = np.median(np.linalg.norm((q - p)[m, :2], axis=1))
                        slip = max(slip, (d, (f - f0) / FPS, k))
            prev = v
        zs = np.array(zs) * 100
        print(f'{n:11s}{(f1 - f0) / FPS:5.2f} s  frame0 {zs[0]:5.2f}  lowest vertex {zs.min():5.2f} .. {zs.max():5.2f} cm  fastest resting paw {slip[0] * 100:.1f} cm/frame @{slip[1]:.2f} {slip[2]}', flush=True)
