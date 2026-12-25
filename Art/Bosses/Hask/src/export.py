"""Build Hask's armature, skinned meshes and actions, write Hask.fbx, then import it again and measure."""
import bpy, os, sys
import numpy as np
from mathutils import Matrix, Vector
import rig
from rig import B, BN, BI
from look import add_mesh, normals
from look_low import baked
from lowpoly import CLOTH
from sheet import low_skin

FBX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Hask.fbx')
FPS = 30


def skinned(name, parts, z, S, arm, mat):
    V_, F_, U_, T_, W_, k = [], [], [], [], [], 0
    for n in parts:
        v, t, w = S[n]
        f, uv = z[n + '/f'], z[n + '/uv']
        sides = ((1, f, uv), (-1, f[:, ::-1], uv[:, ::-1])) if n in CLOTH else ((0, f, uv),)      # the back of the cloth shares the front's texture
        nr = normals(v, f)
        for s, ff, uu in sides:
            V_.append(v + nr * .0015 * s); F_.append(ff + k); U_.append(uu); T_.append(t); W_.append(w); k += len(v)
    v, f, uv, t, w = (np.concatenate(a) for a in (V_, F_, U_, T_, W_))
    o = add_mesh(name, v, f, mat)
    o.data.uv_layers.new(name='UVMap').uv.foreach_set('vector', uv.astype('f').ravel())
    gs = [o.vertex_groups.new(name=n) for n in BN]
    for c in range(4):
        for i in np.flatnonzero(w[:, c]):
            gs[t[i, c]].add([int(i)], float(w[i, c]), 'REPLACE')
    m = o.modifiers.new('Armature', 'ARMATURE')
    m.object, m.use_deform_preserve_volume = arm, True
    o.parent = arm
    return o


def armature():
    a = bpy.data.objects.new('Hask_Rig', bpy.data.armatures.new('Hask_Rig'))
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
    G = A @ rest                                                                 # posed bone matrices, (T, bones, 4, 4)
    for i, n in enumerate(BN):
        p = B[n][0]
        L = G[:, i] if p is None else np.linalg.inv(np.linalg.inv(rest[BI[p]]) @ rest[i]) @ np.linalg.inv(G[:, BI[p]]) @ G[:, i]
        if p is None:
            L = np.linalg.inv(rest[i]) @ L
        q = np.array([Matrix(m[:3, :3]).to_quaternion() for m in L])
        for j in range(1, T):
            if q[j] @ q[j - 1] < 0:
                q[j] *= -1
        for path, d in (('rotation_quaternion', q), ('location', L[:, :3, 3])):
            for c in range(d.shape[1]):
                fc = bag.fcurves.new(f'pose.bones["{n}"].{path}', index=c)
                fc.keyframe_points.add(T)
                fc.keyframe_points.foreach_set('co', np.stack([fr, d[:, c]], 1).astype('f').ravel())
                fc.keyframe_points.foreach_set('interpolation', np.ones(T, 'i'))            # linear
    act.frame_range = (0, T - 1)
    return act, slot


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.unit_settings.system = FPS, 'METRIC'
    z, S, an = np.load('/tmp/bl/low.npz'), low_skin(), np.load('/tmp/bl/anim.npz')
    arm = armature()
    names = [k[:-2] for k in z if k[-2:] == '/v']
    obs = [skinned('Hask', [n for n in names if n != 'lychgate'], z, S, arm, baked('Hask')), skinned('Lychgate', ['lychgate'], z, S, arm, baked('Lychgate'))]
    acts = {n: action(arm, n, an[n]) for n in an}
    arm.animation_data_create()
    return arm, obs, acts, an


def play(arm, a):
    arm.animation_data.action = a[0]
    arm.animation_data.action_slot = a[1]


if __name__ == '__main__':
    arm, obs, acts, an = build()
    play(arm, acts['Hask_Idle'])
    bpy.context.scene.frame_end = 120
    bpy.ops.wm.save_as_mainfile(filepath='/tmp/bl/hask_rig.blend')
    truth = {}
    probe = lambda ob, n: np.array([(ob.matrix_world @ v.co)[:] for v in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices][::50])
    for n, f in (('Hask_Idle', 0), ('Hask_GateSlam', 53), ('Hask_Death', 150)):
        play(arm, acts[n]); bpy.context.scene.frame_set(f)
        truth[n, f] = arm.matrix_world @ arm.pose.bones['Weapon'].tail, arm.matrix_world @ arm.pose.bones['Head'].tail
        want = [an[n][f][BI[b]] @ np.r_[B[b][2], 1] for b in ('Weapon', 'Head')]
        print('solver vs rig', n, [round((Vector(w[:3]) - t).length * 1000, 2) for w, t in zip(want, truth[n, f])], 'mm')
    play(arm, acts['Hask_Idle']); bpy.context.scene.frame_set(0)
    xf = '--noxf' not in sys.argv
    bpy.ops.export_scene.fbx(filepath=FBX, object_types={'ARMATURE', 'MESH'}, global_scale=1., apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', bake_space_transform=xf,
                             add_leaf_bones=False, use_armature_deform_only=True, bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False, bake_anim_step=1., bake_anim_simplify_factor=0.,
                             mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    bpy.ops.import_scene.fbx(filepath=FBX)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    tris = 0
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.data.calc_loop_triangles()
            c = np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices])
            infl = max(len([g for g in v.groups if g.weight > 0]) for v in o.data.vertices)
            tris += len(o.data.loop_triangles)
            print(o.name, len(o.data.loop_triangles), 'tris', len(c), 'verts, rest box', c.min(0).round(3), c.max(0).round(3), 'max influences', infl, 'uv', len(o.data.uv_layers), 'scale', o.matrix_world.to_scale()[:])
    print('total', tris, 'tris;', len(arm.data.bones), 'bones; rig scale', arm.scale[:], 'rot', arm.rotation_euler[:])
    for a in sorted(bpy.data.actions, key=lambda a: a.name):
        s, e = a.frame_range
        print(f'{a.name}: {(e - s) / FPS:.2f} s')
    for (n, f), t in truth.items():
        a = next(a for a in bpy.data.actions if n in a.name)
        arm.animation_data.action = a
        if a.slots:
            arm.animation_data.action_slot = a.slots[0]
        bpy.context.scene.frame_set(int(a.frame_range[0]) + f)
        print('fbx vs rig heads', n, (arm.matrix_world @ arm.pose.bones['Weapon'].head)[:], t[0][:])
