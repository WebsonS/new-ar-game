"""Shared helpers for the hall monsters (Cinderhide, Brakka, Gorebristle, Mottle).
Sculpting stays in monster_kit (SDF + marching cubes + strokes). This file adds: hair ribbons, render floor,
dungeon lookdev, stills, and the generic rig / animation / FBX export used by every hall monster.
All maths in Blender space: metres, Z up, the monster faces -Y. Monsters are sculpted at game size (scale 1)."""
import os, sys, json, time, subprocess
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monster_kit import *
from scipy.spatial.transform import Rotation as Rot

HERE = os.path.dirname(os.path.abspath(__file__)); ART = os.path.join(HERE, '../../Assets/_Project/Art'); RENDERS = '/mnt/project-files/renders/monsters'
D = lambda *v: np.array(v, float); unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)
FPS = 30


# ---------------------------------------------------------------- hair (grooming curves -> ribbons for renders, normals for the game)
def strands(root, dirs, N, L, width, droop, col, g, clumps=None, pull=.6, K=5, curl=.16):
    """Tapered hair ribbons bent by gravity and drawn into clumps. Returns V, F, colour per vertex, t (0 root .. 1 tip)."""
    n = len(root); t = np.linspace(0, 1, K)[None, :, None]; L = L[:, None, None]; bend = g.normal(0, curl, (n, 1, 3)); P = root[:, None] + (dirs[:, None] + bend * t) * t * L + A(0, 0, -1) * droop[:, None, None] * t * t * L
    if clumps is not None: i = cKDTree(root[clumps]).query(root)[1]; P = P + (P[clumps][i] - P) * (pull * t ** 1.3)
    X = norm(np.cross(dirs, N) + g.normal(0, .25, (n, 3)))[:, None]; w = (np.broadcast_to(width, n)[:, None, None] * (1 - t ** 1.6 * .93)); V = np.stack([P - X * w, P + X * w], 2).reshape(-1, 3)
    b = (np.arange(n)[:, None] * 2 * K + np.arange(K - 1) * 2).ravel(); F = np.vstack([np.stack([b, b + 1, b + 3], 1), np.stack([b, b + 3, b + 2], 1)])
    return V.astype(F32), F.astype(np.int32), np.repeat(col, 2 * K, 0), np.tile(np.repeat(np.linspace(0, 1, K), 2), n)


def flow_dir(P, N, segs, fall=.25, r=.08):
    """Groom direction: blend of nearby guide segments (a -> b), laid on the surface."""
    out = np.zeros_like(P); W = 0
    for a, b in segs:
        a, b = A(*a), A(*b); e = b - a; t = np.clip((P - a) @ e / (e @ e), 0, 1); w = np.exp(-(np.linalg.norm(P - a - t[:, None] * e, axis=1) / r)); out += w[:, None] * norm(e); W = W + w
    out = out / np.maximum(W, 1e-9)[:, None] - A(0, 0, fall); return norm(out - N * (out * N).sum(1, keepdims=True))


# ---------------------------------------------------------------- render floor and stage
def build_floor(tmp, half=2.6, y0=-.3, n=900, cell=.42):
    x, y = np.meshgrid(np.linspace(-half, half, n), np.linspace(-half, half, n) + y0, indexing='ij'); P = np.column_stack([x.ravel(), y.ravel(), x.ravel() * 0]).astype(F32); i = np.arange(n * n).reshape(n, n); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    s = Sculpt(P.copy(), np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]).astype(np.int32)); W = P + np.stack([noise(P, 5, 2), noise(P + 4, 5, 2), P[:, 2]], 1) * .04; W[:, 2] = .1; a1, a2, cid = voronoi(W, cell, 4)
    h = np.random.default_rng(3).uniform(-.016, 0, cid.max() + 1)[cid]; gap = sstep(.036, .005, a2 - a1); s.V[:, 2] = h - .026 * gap + .007 * noise(P, 7, 4) - .008; n1 = noise(P, 4, 4)
    col = mix(srgb(56, 58, 62), srgb(30, 32, 36), sstep(-.3, .4, n1)) * (1 - .8 * gap)[:, None]; save_part(tmp + '/floor.npz', s, col, np.column_stack([gap * 0 + 1, .32 + .35 * sstep(-.4, .3, noise(P, 3, 3)), gap * 0]))


def stage(tmp, mats, parts, key=(-1.0, -1.9, 1.9), c=(0, -.1, .9), k=2.2, glow=()):
    """Dungeon light: warm key, two cold rims, low fill; glow = [(pos, power, colour)] point lights from the monster itself."""
    S = reset(); mats = mats() if callable(mats) else mats
    for p in parts: load_part(f'{tmp}/{p}.npz', mats[p], p)
    world((.10, .14, .19), (.012, .012, .015), .55)
    light('AREA', tuple(np.array(key) * k), c, 46 * k * k, (1, .88, .76), .6 * k); light('AREA', (1.5 * k, 1.3 * k, 1.5 * k), c, 85 * k * k, (.50, .75, 1), .5 * k); light('AREA', (-1.5 * k, 1.5 * k, 1.7 * k), c, 70 * k * k, (.62, .80, 1), .5 * k)
    light('AREA', (1.6 * k, -1.6 * k, .5 * k), c, 9 * k * k, (.35, .6, .85), 1.2 * k)
    for p, w, col in glow: light('POINT', p, c, w, col, .05)
    return S


def load_strands(path, mat, name):
    """Hair ribbons saved with save_part (no smoothing issues: they are open sheets)."""
    return load_part(path, mat, name)


def still(tmp, view, cams, scale, spp, out, fog=.6, seed=0):
    import bpy
    from PIL import Image
    loc, tgt, lens, fs, (w, h) = cams[view]; camera(loc, tgt, lens, fs); bpy.context.scene.cycles.seed = seed
    render(f'{tmp}/r_{view}.png', int(w * scale), int(h * scale), spp); grade(f'{tmp}/r_{view}.png', out, fog=fog)


# ---------------------------------------------------------------- skeleton, poses, IK
def Rx(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def Ry(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def Rz(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def E(p=0, y=0, r=0): return Rz(y) @ Rx(p) @ Ry(r)                                        # + pitch = nose down, + yaw = turn to the monster's left (+X), + roll = lean to its left
def frame3(d, x): d = unit(d); x = unit(x - d * (x @ d)); return np.stack([d, x, np.cross(d, x)], 1)


class Skeleton:
    """bones = [(name, parent, head, tail)]. Rest orientation of every bone is the world axes, so local rotations read in world terms."""
    def __init__(s, bones):
        s.bones = bones; s.NAME = [b[0] for b in bones]; s.IX = {n: i for i, n in enumerate(s.NAME)}; s.PAR = [s.IX[b[1]] if b[1] else -1 for b in bones]
        s.HEAD = np.array([b[2] for b in bones], float); s.TIP = np.array([b[3] for b in bones], float); s.NB = len(bones)
    def h(s, n): return s.HEAD[s.IX[n]]
    def t(s, n): return s.TIP[s.IX[n]]

    def pose(s, rot, root=np.zeros(3), world=None):
        """rot: {bone: 3x3 local}; world: {bone: 3x3 world} overrides (IK). Returns world rotations Q and heads p."""
        Q = np.zeros((s.NB, 3, 3)); p = np.zeros((s.NB, 3)); world = world or {}
        for i, n in enumerate(s.NAME):
            j = s.PAR[i]; R = rot.get(n, np.eye(3))
            if j < 0: Q[i] = R; p[i] = s.HEAD[i] + root
            else: Q[i] = world[n] if n in world else Q[j] @ R; p[i] = p[j] + Q[j] @ (s.HEAD[i] - s.HEAD[j])
        return Q, p

    def ik2(s, Q, p, a, b, c, target, pole, end=None):
        """Two-bone IK in place: bones a (upper) and b (lower) reach `target` with the joint bending towards `pole`; c is the end bone (moved with b unless end given)."""
        ia, ib, ic = s.IX[a], s.IX[b], s.IX[c]; A0, B0, C0 = s.HEAD[ia], s.HEAD[ib], s.HEAD[ic]; l1, l2 = np.linalg.norm(B0 - A0), np.linalg.norm(C0 - B0)
        Ap = p[ia]; T = np.asarray(target, float); dv = T - Ap; L = np.linalg.norm(dv); L = np.clip(L, abs(l1 - l2) + 1e-4, (l1 + l2) * .9995); dn = dv / np.linalg.norm(dv); T = Ap + dn * L
        ca = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); pl = np.asarray(pole, float); pl = unit(pl - dn * (pl @ dn)); K = Ap + dn * l1 * ca + pl * l1 * np.sqrt(max(1 - ca * ca, 0))
        def rest_pole(h0, j0, e0):
            d = unit(e0 - h0); w = j0 - h0 - d * ((j0 - h0) @ d); return unit(w) if np.linalg.norm(w) > 1e-5 else unit(np.cross(d, D(1, 0, 0)))
        rp = rest_pole(A0, B0, C0)
        Fa = frame3(K - Ap, pl - unit(K - Ap) * 0); Fa0 = frame3(B0 - A0, rp); Qa = Fa @ Fa0.T
        Fb = frame3(T - K, pl); Fb0 = frame3(C0 - B0, rp); Qb = Fb @ Fb0.T
        Q[ia] = Qa; p[ib] = K; Q[ib] = Qb; p[ic] = T
        if end is not None: Q[ic] = end
        else: Q[ic] = Qb
        s._carry(Q, p, ic)
        return Q, p

    def _carry(s, Q, p, i0, local=None):
        """Recompute children of bone i0 from its (changed) world transform, keeping their local rotations."""
        for i in range(i0 + 1, s.NB):
            j = s.PAR[i]; chain = j
            while chain >= 0 and chain != i0: chain = s.PAR[chain]
            if chain == i0:
                R = (local or {}).get(s.NAME[i], np.eye(3)); Q[i] = Q[j] @ R; p[i] = p[j] + Q[j] @ (s.HEAD[i] - s.HEAD[j])


def lbs(V, W, Q, p, HEAD):
    """Linear blend skinning with world rotations Q and heads p (rest heads HEAD)."""
    return np.einsum('vb,vbi->vi', W, np.einsum('bij,vbj->vbi', Q, V[:, None] - HEAD[None]) + p[None])


# ---------------------------------------------------------------- weights
def seg(P, a, b): e = b - a; t = np.clip((P - a) @ e / max(e @ e, 1e-12), 0, 1); return np.linalg.norm(P - a - t[:, None] * e, axis=1)


def smooth_weights(V, F, W, sig):
    """Implicit diffusion over the surface (never through the air), sig = blend radius per vertex."""
    from scipy.sparse import coo_matrix, diags, identity
    from scipy.sparse.linalg import splu
    E_ = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0); l = np.linalg.norm(V[E_[:, 0]] - V[E_[:, 1]], axis=1).clip(.004); n = len(V)
    a = coo_matrix((1 / l ** 2, (E_[:, 0], E_[:, 1])), shape=(n, n)); a = a + a.T; deg = np.maximum(np.asarray((a > 0).sum(1)).ravel(), 1); L = diags(4 / deg) @ (diags(np.asarray(a.sum(1)).ravel()) - a)
    return splu((identity(n) + diags(np.broadcast_to(sig, n) ** 2 / 2) @ L).tocsc()).solve(W)


def top4(W):
    W = np.maximum(W, 0); W[W < .02] = 0; k = np.argsort(-W, 1)[:, :4]; X = np.zeros_like(W); np.put_along_axis(X, k, np.take_along_axis(W, k, 1), 1); s = X.sum(1, keepdims=True); X[s[:, 0] == 0, 0] = 1; return X / np.maximum(X.sum(1, keepdims=True), 1e-9)


def nearest_bone_weights(sk, V, F, radii, sig, mask=None):
    """radii = {bone: radius or (radius, extra cost fn(V))}. Nearest bone by relative distance, then diffusion over the surface."""
    names = list(radii); d = []
    for n in names:
        r = radii[n]; cost = 0
        if isinstance(r, tuple): r, fn = r; cost = fn(V)
        d.append(seg(V, sk.h(n), sk.t(n)) / r + cost)
    k = np.array([sk.IX[n] for n in names])[np.argmin(d, 0)]; W = np.zeros((len(V), sk.NB)); W[np.arange(len(V)), k] = 1
    return top4(smooth_weights(V, F, W, sig))


def components(F, n):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    return connected_components(coo_matrix((np.ones(len(F) * 2), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n)), directed=False)[1]


def rigid_weights(sk, V, F, pick):
    """Each connected piece follows one bone: pick(centre) -> bone name."""
    l = components(F, len(V)); W = np.zeros((len(V), sk.NB))
    for i in np.unique(l): m = l == i; W[m, sk.IX[pick(V[m].mean(0))]] = 1
    return W


# ---------------------------------------------------------------- clips
def ease(kind, u):
    u = np.clip(u, 0, 1)
    if kind == 'lin': return u
    if kind == 'in': return u ** 2.6                                                     # accelerates into the strike
    if kind == 'out': return 1 - (1 - u) ** 2.6                                          # decelerates (recovery, landing)
    if kind == 'snap': return 1 - (1 - u) ** 4.5                                         # whip: almost all the travel in the first frames
    if kind == 'hold': return 0 * u
    return u * u * (3 - 2 * u)                                                           # smooth


class Track:
    """Keys of one channel: (frame, value, easing into this key). Values are floats or arrays."""
    def __init__(s): s.k = []
    def at(s, f):
        k = s.k
        if f <= k[0][0]: return np.asarray(k[0][1], float)
        for (f0, v0, _), (f1, v1, e) in zip(k, k[1:]):
            if f <= f1: u = ease(e, (f - f0) / max(f1 - f0, 1e-9)); return np.asarray(v0, float) + (np.asarray(v1, float) - np.asarray(v0, float)) * u
        return np.asarray(k[-1][1], float)


class Clip:
    """Key poses on named channels plus optional procedural layers. A pose function turns channel values into Q, p."""
    def __init__(s, name, frames, loop=False, base=None):
        s.name, s.T, s.loop = name, frames, loop; s.tr = {}; s.base = dict(base or {}); s.layers = []; s.meta = dict(hits=[], phases={})
    def key(s, f, e='s', **ch):
        for c, v in ch.items():
            t = s.tr.setdefault(c, Track())
            if not t.k and f > 0: t.k.append((0, s.base.get(c, v), 's'))
            t.k.append((f, v, e)); t.k.sort(key=lambda x: x[0])
        return s
    def keys(s, ks):
        for k in ks:
            f, e, ch = k[0], (k[1] if isinstance(k[1], str) else 's'), k[-1]; s.key(f, e, **ch)
        return s
    def layer(s, fn): s.layers.append(fn); return s
    def values(s, f):
        v = {c: np.asarray(x, float) for c, x in s.base.items()}
        for c, t in s.tr.items(): v[c] = t.at(f)
        for fn in s.layers:
            for c, x in fn(f, v).items(): v[c] = v.get(c, 0) + np.asarray(x, float)
        return v


def gait_foot(phase, duty, stride, lift, home, v=None):
    """Foot offset along y (forward = -y) and height for a looping gait: stance moves back linearly, swing arcs forward."""
    ph = phase % 1.0
    if ph < duty: u = ph / duty; y = stride * (u - .5); z = 0
    else: u = (ph - duty) / (1 - duty); y = stride * (.5 - (u * u * (3 - 2 * u))); z = lift * np.sin(np.pi * u) ** .8
    return D(home[0], home[1] + y, home[2] + z), (ph >= duty)


def bake_clips(sk, clips, posefn):
    """Evaluate every clip: posefn(values, frame, clip) -> (Q, p). Returns {name: (Q[T], p[T])}."""
    out = {}
    for c in clips:
        n = c.T + (0 if c.loop else 1); Qs = np.zeros((n, sk.NB, 3, 3)); Ps = np.zeros((n, sk.NB, 3))
        for f in range(n): Qs[f], Ps[f] = posefn(c.values(f), f, c)
        out[c.name] = (Qs, Ps)
    return out


def point_track(Qs, Ps, sk, bone, off):
    i = sk.IX[bone]; return Ps[:, i] + np.einsum('tij,j->ti', Qs[:, i], np.asarray(off, float))


# ---------------------------------------------------------------- export
YUP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)                                   # Blender (x, y, z) -> (x, z, -y): the monster faces +Z in Unity


def export_rig(sk, name, V, F, UV, W, baked, clips, dst, material_names=('Body',), mat_index=None, custom_normals=None):
    """Mesh + armature + one take per clip (root motion removed: clips are in place), Unity axes, zero node rotation."""
    import bpy
    from mathutils import Matrix, Vector
    reset(); S = bpy.context.scene; S.render.fps = FPS; turn = Matrix.Rotation(np.pi / 2, 4, 'X')
    a = bpy.data.armatures.new(name + 'Rig'); arm = bpy.data.objects.new(name + 'Rig', a); S.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for i, n in enumerate(sk.NAME):
        e = a.edit_bones.new(n); e.head, e.tail = Vector(YUP @ sk.HEAD[i]), Vector(YUP @ sk.TIP[i]); e.parent = a.edit_bones[sk.NAME[sk.PAR[i]]] if sk.PAR[i] >= 0 else None; e.use_connect = False
    for n in sk.NAME: a.edit_bones[n].align_roll(Vector(YUP @ (D(0, 0, 1) if abs(unit(sk.t(n) - sk.h(n))[2]) < .8 else D(0, 1, 0))))
    bpy.ops.object.mode_set(mode='OBJECT')
    o = uv_object(name, V @ YUP.T, F, UV.reshape(-1, 2)); m = o.data
    for mn in material_names: m.materials.append(bpy.data.materials.new(f'M_{name}_{mn}'))
    if mat_index is not None: m.polygons.foreach_set('material_index', np.asarray(mat_index, np.int32))
    if custom_normals is not None: m.normals_split_custom_set_from_vertices((custom_normals @ YUP.T).tolist())
    for i, n in enumerate(sk.NAME):
        g = o.vertex_groups.new(name=n); w = W[:, i].round(4)
        for x in np.unique(w):
            if x > 0: g.add(np.flatnonzero(w == x).tolist(), float(x), 'REPLACE')
    o.parent = arm; o.modifiers.new('rig', 'ARMATURE').object = arm; arm.matrix_world = turn
    B0 = np.array([a.bones[n].matrix_local for n in sk.NAME]); C4 = np.eye(4); C4[:3, :3] = YUP; Z0 = np.linalg.inv(C4) @ B0; ad = arm.animation_data_create(); t0 = 1
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    for c in clips:
        Q, p = baked[c.name]; p = p.copy(); p[:, :, 1] -= c.meta.get('root_y', np.zeros(len(p)))[:, None]     # in place
        T = len(Q); M = np.tile(np.eye(4), (T, sk.NB, 1, 1)); M[:, :, :3, :3] = Q; M[:, :, :3, 3] = p - np.einsum('tbij,bj->tbi', Q, sk.HEAD); M = M @ Z0[None]; act = bpy.data.actions.new(c.name); act.use_fake_user = True; ad.action = act
        for i, b in enumerate(sk.NAME):
            j = sk.PAR[i]; loc = np.linalg.inv(np.linalg.inv(Z0[j]) @ Z0[i])[None] @ np.linalg.inv(M[:, j]) @ M[:, i] if j >= 0 else np.linalg.inv(Z0[i])[None] @ M[:, i]; q = np.array([Matrix(x[:3, :3]).to_quaternion() for x in loc])
            for k in range(1, T): q[k] *= np.sign(q[k] @ q[k - 1]) or 1
            for path, val in (('location', loc[:, :3, 3]), ('rotation_quaternion', q)):
                for ci in range(val.shape[1]): f = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=ci, group_name=b); f.keyframe_points.add(T); f.keyframe_points.foreach_set('co', np.stack([np.arange(T, dtype=float), val[:, ci]], 1).ravel()); f.keyframe_points.foreach_set('interpolation', [1] * T); f.update()
        slot = ad.action_slot; ad.action = None; tr = ad.nla_tracks.new(); tr.name = c.name; st = tr.strips.new(c.name, t0, act); st.name = c.name
        if slot: st.action_slot = slot
        t0 += T + 10
    S.frame_start, S.frame_end = 1, t0; os.makedirs(dst, exist_ok=True)
    for x in S.objects: x.select_set(x in (arm, o))
    bpy.ops.export_scene.fbx(filepath=f'{dst}/{name}.fbx', use_selection=True, object_types={'MESH', 'ARMATURE'}, axis_forward='-Z', axis_up='Y', global_scale=1, apply_scale_options='FBX_SCALE_ALL', bake_space_transform=False, mesh_smooth_type='OFF', use_tspace=False, add_leaf_bones=False, use_armature_deform_only=True, bake_anim=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0, path_mode='STRIP')
    print('  exported', f'{dst}/{name}.fbx', round(os.path.getsize(f'{dst}/{name}.fbx') / 1e6, 2), 'MB')


def timings(sk, clips, baked, dst, name, strikers, notes=None):
    """README_timings.json: per attack the windup / active / recovery frames (as authored), the measured hit window of the striking points,
    reach in metres in front of the clip's start position, and height span of the strike."""
    out = {}
    for c in clips:
        Q, p = baked[c.name]; e = dict(length=round(c.T / FPS, 3), loop=c.loop, frames=c.T)
        ph = c.meta.get('phases');
        if ph: e.update(windup=ph['windup'], active=ph['active'], recovery=ph['recovery'])
        ry = c.meta.get('root_y')
        if ry is not None and np.abs(ry).max() > .01: e['root_motion_forward'] = dict(total=round(float(-ry[-1]), 3), fps=FPS, metres=[round(float(-x), 4) for x in ry])
        if c.meta.get('speed'): e['ground_speed'] = round(c.meta['speed'], 3)
        hs = []
        for part, bone, off, rad in strikers.get(c.name, []):
            P = point_track(Q, p, sk, bone, off); v = np.linalg.norm(np.diff(P, axis=0), axis=1) * FPS; a0, a1 = ph['active'] if ph else (0, len(v)); w = np.arange(len(v)); m = (v > .45 * v[a0:a1 + 1].max()) & (w >= a0 - 3) & (w <= a1 + 3)
            if not m.any(): continue
            i = np.flatnonzero(m); win = [int(i[0]), int(i[-1]) + 1]; seg_ = P[win[0]:win[1] + 1]
            hs.append(dict(part=part, window=[round(win[0] / FPS, 3), round(win[1] / FPS, 3)], frames=win, peak_speed=round(float(v[a0:a1 + 1].max()), 1), reach_forward=round(float(-seg_[:, 1].min()) + rad, 2), side=round(float(np.abs(seg_[:, 0]).max()) + rad, 2), height=[round(float(seg_[:, 2].min()) - rad, 2), round(float(seg_[:, 2].max()) + rad, 2)], radius=rad))
        if hs: e['hits'] = hs; e['reach_m'] = max(h['reach_forward'] for h in hs)
        if c.meta.get('start_distance'): e['start_distance'] = c.meta['start_distance']
        out[c.name] = e
    note = dict(units='seconds, frames at 30 fps and metres; forward is the direction the monster faces at the start of the clip (+Z in Unity)', windup='telegraph: frames [from, to] before the hit, the player reads it here', active='frames in which the attack can hurt', recovery='opening after the attack: the monster cannot cancel it', hits='window = when the striking point moves faster than 45% of its peak speed (measured on the exported keys); reach_forward = furthest point in front of the clip origin plus the radius of the striking part; height = lowest..highest point of that part over the window', root_motion_forward='clips are exported in place: move the monster forward by this curve (one value per frame) and planted feet stay put', ground_speed='move at exactly this speed while the loop plays and the planted feet stay put', start_distance='distance from the monster origin to the player at which the attack was staged')
    if notes: note.update(notes)
    json.dump(dict(notes=note, fps=FPS, clips=out), open(f'{dst}/README_timings.json', 'w'), indent=1); return out


def textures_unity(src_folder, name, dst, extra=None):
    """Unity texture set from the baked maps: BaseColor, Normal, MetallicSmoothness (R metal, A smoothness), Emission, AO."""
    from PIL import Image
    os.makedirs(dst, exist_ok=True); src = lambda n: Image.open(f'{src_folder}/{name}_{n}.png').convert('RGB')
    if extra: extra(src)
    else: src('BaseColor').save(f'{dst}/T_{name}_BaseColor.png')
    src('Normal').save(f'{dst}/T_{name}_Normal.png'); src('Emission').save(f'{dst}/T_{name}_Emission.png'); o = np.asarray(src('ORM'), float) / 255
    sv = lambda x, f: Image.fromarray((x.clip(0, 1) * 255 + .5).astype(np.uint8)).save(f'{dst}/T_{name}_{f}.png'); sv(np.dstack([o[..., 2]] * 3 + [1 - o[..., 1]]), 'MetallicSmoothness'); sv(o[..., 0], 'AO')


def reel(dst, name, dist, h, emi, specs, dummy=0, expo=None, out=None):
    """Preview video through three.js (Art/Blender/reel). specs = ['Clip:from-to:azimuth', ...]."""
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH='/tmp/pwb'); env['DUMMY'] = str(dummy)
    if expo: env['EXPO'] = str(expo)
    if out:
        return subprocess.run(['node', '/tmp/three/reel.js', os.path.abspath(dst), name, out, ','.join(specs), str(dist), str(h), str(emi)], env=env, capture_output=True, text=True)
    return subprocess.run(['bash', '/tmp/three/all.sh', os.path.abspath(dst), name, str(dist), str(h), str(emi)] + list(specs), env=env, capture_output=True, text=True)


def part_rot(q, k): return Rot.from_rotvec(Rot.from_matrix(q).as_rotvec() * k).as_matrix()
def mixr(a, b, k): return a if k <= 0 else b if k >= 1 else a @ part_rot(a.T @ b, k)


def ik_world(sk, a, b, c, Ap, target, pole):
    """World rotations of bones a, b so that the head of c lands on target (clamped to reach), bending towards pole."""
    ia, ib, ic = sk.IX[a], sk.IX[b], sk.IX[c]; A0, B0, C0 = sk.HEAD[ia], sk.HEAD[ib], sk.HEAD[ic]; l1, l2 = np.linalg.norm(B0 - A0), np.linalg.norm(C0 - B0)
    dv = np.asarray(target, float) - Ap; L = np.clip(np.linalg.norm(dv), abs(l1 - l2) + 1e-4, (l1 + l2) * .999); dn = dv / max(np.linalg.norm(dv), 1e-9); T = Ap + dn * L
    ca = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); pl = unit(np.asarray(pole, float) - dn * (np.asarray(pole, float) @ dn)); K = Ap + dn * l1 * ca + pl * l1 * np.sqrt(max(1 - ca * ca, 0))
    d0 = unit(C0 - A0); rp = B0 - A0 - d0 * ((B0 - A0) @ d0); rp = unit(rp) if np.linalg.norm(rp) > 1e-5 else unit(np.cross(d0, D(1, 0, 0)))
    Qa = frame3(K - Ap, pl) @ frame3(B0 - A0, rp).T; Qb = frame3(T - K, pl) @ frame3(C0 - B0, rp).T; return Qa, Qb, T


def solve(sk, rot, root, ik):
    """FK from local rotations, then IK chains: ik = [(a, b, c, target, pole, weight, end_world or None)]. Blends IK with FK by weight."""
    Q, p = sk.pose(rot, root)
    if not ik: return Q, p
    rot = dict(rot)
    for a, b, c, tgt, pole, w, endw in ik:
        if w <= 0: continue
        Qa, Qb, _ = ik_world(sk, a, b, c, p[sk.IX[a]], tgt, pole); Pa = Q[sk.PAR[sk.IX[a]]]
        la = Pa.T @ Qa; lb = Qa.T @ Qb; rot[a] = mixr(rot.get(a, np.eye(3)), la, w); rot[b] = mixr(rot.get(b, np.eye(3)), lb, w)
        if endw is not None: rot[c] = mixr(rot.get(c, np.eye(3)), Qb.T @ endw, w)
    return sk.pose(rot, root)


def verify_fbx(sk, path, rig_npz, clips_npz, names, frames=(0,)):
    """Re-import the FBX and compare skinned vertices with the numpy solver (bind pose and a few frames)."""
    import bpy
    reset(); bpy.context.scene.render.fps = FPS; bpy.ops.import_scene.fbx(filepath=path); arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); o = next(o for o in bpy.data.objects if o.type == 'MESH'); m = o.data
    z = np.load(rig_npz); cl = np.load(clips_npz); tris = sum(len(p.vertices) - 2 for p in m.polygons); print('  tris', tris, 'verts', len(m.vertices), 'bones', len(arm.data.bones), 'actions', len(bpy.data.actions))
    def world():
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); P = np.empty(len(m.vertices) * 3, F32); e.data.vertices.foreach_get('co', P); M = np.array(e.matrix_world); return P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    for n in names:
        act = next(a for a in bpy.data.actions if a.name.split('|')[-1] == n); ad = arm.animation_data or arm.animation_data_create()
        for t in ad.nla_tracks: t.mute = True
        ad.action = act
        if act.slots: ad.action_slot = act.slots[0]
        for f in frames:
            bpy.context.scene.frame_set(int(round(act.frame_range[0])) + f); P = world(); R = lbs(z['V'], z['W'], cl[n + '_Q'][f], cl[n + '_p'][f], sk.HEAD)
            print(f'  {n} f{f}: max error {np.abs(P - R).max():.4f} m (z err {np.abs(P[:, 2] - R[:, 2]).max():.4f}); fbx z range {P[:, 2].min():.2f}..{P[:, 2].max():.2f} y {P[:, 1].min():.2f}..{P[:, 1].max():.2f}')


def reel_movie(dst, name, parts, out, emi=5, expo=None, procs=3):
    """parts = [(spec 'Clip:from-to:az', dist, look_height, dummy_metres)], rendered three at a time, joined into out (mp4)."""
    from concurrent.futures import ThreadPoolExecutor
    tmp = f'/tmp/three/parts_{name}'; os.makedirs(tmp, exist_ok=True)
    def one(a):
        i, (spec, dist, h, dm) = a; env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH='/tmp/pwb', DUMMY=str(dm)); o = f'{tmp}/{i:02d}.mp4'
        if expo: env['EXPO'] = str(expo)
        r = subprocess.run(['node', '/tmp/three/reel.js', os.path.abspath(dst), name, o, spec, str(dist), str(h), str(emi)], env=env, capture_output=True, text=True); return o, r.stdout[-200:] + r.stderr[-300:]
    with ThreadPoolExecutor(procs) as ex: res = list(ex.map(one, enumerate(parts)))
    for o, log in res:
        if not os.path.exists(o): print('  failed', o, log)
    open(f'{tmp}/list.txt', 'w').write(''.join(f'file {o}\n' for o, _ in res if os.path.exists(o)))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{tmp}/list.txt', '-c', 'copy', out], check=True); print('  movie', out, round(os.path.getsize(out) / 1e6, 1), 'MB')
