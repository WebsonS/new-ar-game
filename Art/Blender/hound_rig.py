"""Vesk, the Shardling Hound: fur cards, skeleton, skin weights, animation clips, FBX export, previews.
  hound_rig.py build            mesh + fur + weights + textures   (cached in $HOUND_TMP/rig.npz)
  hound_rig.py anim             solve every clip and print contact checks (cached in $HOUND_TMP/clips.npz)
  hound_rig.py export           FBX, README_timings.json, Vesk.json
  hound_rig.py verify           re-import the FBX and measure it
  hound_rig.py sheet Clip:f,f.. out.png [azimuth]   small contact sheet
  hound_rig.py movie a b | encode | still
All maths is done in Blender space (Z up, the hound faces -Y, metres); the FBX data is written Y up."""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hound import *
from scipy.sparse import coo_matrix, diags, identity
from scipy.sparse.linalg import splu
from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); DST = os.path.join(HERE, '../../Assets/_Project/Art/Vesk'); RENDERS = '/mnt/project-files/renders/monsters'
D = lambda *v: np.array(v, float); unit = lambda v: np.asarray(v, float) / np.linalg.norm(v); hq = lambda *v: np.asarray(HO, float) + np.asarray(HR, float) @ D(*v) * HS
COUNTS = dict(body=(2120, 4250), head=(493, 1100), mask=(902, 1800), ridge=(593, 1229), eyes=(34, 60), teeth=(282, 480), tongue=(47, 90), claws=(216, 360), leather=(125, 254), metal=(162, 300))   # vertices, tris in Vesk.fbx
FPS = 30

# ---------------------------------------------------------------- skeleton, built on the prowl pose of the mesh
J = {s: [D(*p) for p in FORE[s]] + [D(*p) for p in HIND[s]] for s in (-1, 1)}
PAWDIR = {('F', -1): (unit((-.05, -.55, -.80)), D(-.05, -.84, .50)), ('F', 1): (unit((.10, -1, 0)), D(0, 0, 1)), ('H', -1): (unit((-.08, -1, 0)), D(0, 0, 1)), ('H', 1): (unit((.14, -1, 0)), D(0, 0, 1))}
STRETCH = {}                                                                               # the lifted foreleg was sculpted 17% shorter than the standing one: match the bone lengths
for a, b in ((1, 2), (2, 3)): STRETCH[a] = np.linalg.norm(J[1][b] - J[1][a]) / np.linalg.norm(J[-1][b] - J[-1][a])
OLD = [p.copy() for p in J[-1]]
for a in (1, 2):
    d = (OLD[a + 1] - OLD[a]) * STRETCH[a] + J[-1][a] - J[-1][a + 1]
    for k in range(a + 1, 5): J[-1][k] = J[-1][k] + d
T5 = [D(*p) for p in TAIL]
BONES = [('root', None, D(0, 0, 0), D(0, -.2, 0)), ('pelvis', 'root', D(0, .34, .777), D(0, .52, .715)), ('spine1', 'pelvis', D(0, .34, .777), D(0, .17, .780)), ('spine2', 'spine1', D(0, .17, .780), D(0, -.02, .770)), ('spine3', 'spine2', D(0, -.02, .770), D(0, -.30, .800)),
         ('ribs', 'spine2', D(0, .02, .66), D(0, .02, .56)), ('neck1', 'spine3', D(0, -.30, .800), D(-.014, -.45, .757)), ('neck2', 'neck1', D(-.014, -.45, .757), D(-.075, -.61, .685)), ('head', 'neck2', D(-.075, -.61, .685), hq(0, -1.7, -.2)), ('jaw', 'head', hq(0, -.10, -.42), hq(0, -1.5, -1.12)),
         ('ear.L', 'head', hq(.55, .30, .38), hq(.84, 1.34, .30)), ('ear.R', 'head', hq(-.55, .30, .38), hq(-.84, 1.34, .30)), ('tag', 'neck1', D(-.058, -.405, .495), D(-.058, -.405, .40))]
BONES += [(f'tail{i + 1}', f'tail{i}' if i else 'pelvis', T5[i], T5[(1, 2, 3, 5)[i]]) for i in range(4)]
SIDE = {-1: 'R', 1: 'L'}                                                                   # facing -Y, +X is the animal's left
for s in (-1, 1):
    n = '.' + SIDE[s]; j = J[s]
    for i, (b, p) in enumerate((('scapula', 'spine3'), ('upperarm', 'scapula' + n), ('forearm', 'upperarm' + n), ('carpus', 'forearm' + n))): BONES.append((b + n, p, j[i], j[i + 1]))
    BONES.append(('foretoes' + n, 'carpus' + n, j[4], j[4] + PAWDIR['F', s][0] * .09))
    for i, (b, p) in enumerate((('thigh', 'pelvis'), ('shin', 'thigh' + n), ('hock', 'shin' + n))): BONES.append((b + n, p, j[5 + i], j[6 + i]))
    BONES.append(('hindtoes' + n, 'hock' + n, j[8], j[8] + PAWDIR['H', s][0] * .09))
NAME = [b[0] for b in BONES]; IX = {n: i for i, n in enumerate(NAME)}; PAR = [IX[b[1]] if b[1] else -1 for b in BONES]; HEAD = np.array([b[2] for b in BONES]); TIP = np.array([b[3] for b in BONES]); NB = len(BONES)


def seg(P, a, b): e = b - a; t = np.clip((P - a) @ e / (e @ e), 0, 1); return np.linalg.norm(P - a - t[:, None] * e, axis=1)


def smooth_weights(V, F, W, sig):
    """Implicit diffusion over the surface (never through the air), sig = blend radius per vertex."""
    E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0); l = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1).clip(.004); n = len(V)
    a = coo_matrix((1 / l ** 2, (E[:, 0], E[:, 1])), shape=(n, n)); a = a + a.T; deg = np.asarray((a > 0).sum(1)).ravel(); L = diags(4 / deg) @ (diags(np.asarray(a.sum(1)).ravel()) - a)
    return splu((identity(n) + diags(sig ** 2 / 2) @ L).tocsc()).solve(W)


def flesh_weights(V, F):
    """Body skin: nearest bone by relative radius, then diffusion."""
    rad, dd = [], []
    def put(n, d): rad.append(IX[n]); dd.append(d)
    dz = D(0, 0, -.10)
    for n, r in (('pelvis', .13), ('spine1', .13), ('spine2', .15), ('spine3', .15)): put(n, seg(V, HEAD[IX[n]] + dz, TIP[IX[n]] + dz) / r)
    put('neck1', seg(V, HEAD[IX['neck1']] + D(0, 0, -.05), TIP[IX['neck1']] + D(0, 0, -.06)) / .115); put('neck2', seg(V, HEAD[IX['neck2']] + D(0, 0, -.05), TIP[IX['neck2']] + D(0, 0, -.03)) / .10)
    for i in range(1, 5): b = IX[f'tail{i}']; put(f'tail{i}', seg(V, HEAD[b], TIP[b]) / .04 + (.35 if i == 1 else 0))
    for s in (-1, 1):
        n = '.' + SIDE[s]; far = 9 * (V[:, 0] * s < -.02)
        for b, r in (('scapula', .062), ('upperarm', .058), ('forearm', .046), ('carpus', .04), ('foretoes', .05), ('thigh', .085), ('shin', .05), ('hock', .036), ('hindtoes', .05)): i = IX[b + n]; put(b + n, seg(V, HEAD[i], TIP[i]) / r + far)
    d = np.array(dd); W = np.zeros((len(V), NB)); k = np.array(rad)[d.argmin(0)]; W[np.arange(len(V)), k] = 1
    low = sstep(.52, .34, V[:, 2]) * (np.abs(V[:, 0]) > .05); tail = sstep(.60, .68, V[:, 1]); sig = .062 - .034 * np.maximum(low, tail) - .012 * sstep(.20, .10, V[:, 2])
    return smooth_weights(V, F, W, sig)


def head_mix(V, W):
    """Skull, jaw and ears as functions of position, so the head and body meshes agree along their hidden seam."""
    q = (V - HO) @ HR / HS; W = W.copy(); H = np.zeros((len(V), NB)); H[:, IX['head']] = 1
    ang = np.degrees(np.arctan2(-(q[:, 2] + .42), -(q[:, 1] + .10))); r = np.hypot(q[:, 1] + .10, q[:, 2] + .42); jw = sstep(9, 21, ang) * sstep(120, 80, ang) * sstep(.10, .42, r) * (q[:, 1] < .1)
    H[:, IX['jaw']] = jw; H[:, IX['head']] = 1 - jw
    t = sstep(1.45, .35, q[:, 1]) * (V[:, 1] < -.40) * sstep(-1.75, -1.35, q[:, 2]); W = W * (1 - t)[:, None] + H * t[:, None]
    for s in (-1, 1):
        a, b = D(s * .50, .28, .36), D(s * .84, 1.34, .36); e = b - a; u = (q - a) @ e / (e @ e); w = sstep(.0, .35, u) * (seg(q, a, b) < .30) * (np.abs(q[:, 0]) > .5) * (q[:, 2] > .15); w = w * sstep(.33, .22, seg(q, a, b)); i = IX['ear.' + SIDE[s]]; W *= (1 - w)[:, None]; W[:, i] += w
    return W


def top4(W):
    W = np.maximum(W, 0); W[W < .02] = 0; cut = np.sort(W, 1)[:, -4][:, None]; W = np.where(W >= cut, W, 0); k = np.argsort(-W, 1)[:, :4]; X = np.zeros_like(W); np.put_along_axis(X, k, np.take_along_axis(W, k, 1), 1); return X / X.sum(1, keepdims=True)


def skin(V, F):
    """Weights for the whole game mesh, part by part."""
    o = np.cumsum([0] + [c[0] for c in COUNTS.values()]); fo = np.cumsum([0] + [c[1] for c in COUNTS.values()]); W = np.zeros((len(V), NB)); S = {p: slice(o[i], o[i + 1]) for i, p in enumerate(COUNTS)}; Fp = {p: F[fo[i]:fo[i + 1]] - o[i] for i, p in enumerate(COUNTS)}
    b = V[S['body']]; wb = flesh_weights(b, Fp['body']); rib = .55 * np.exp(-((b[:, 1] - .02) / .17) ** 2) * sstep(.74, .60, b[:, 2]) * (1 - wb[:, [IX[n + x] for n in ('upperarm', 'forearm', 'thigh', 'shin') for x in ('.L', '.R')]].sum(1).clip(0, 1)); wb *= (1 - rib)[:, None]; wb[:, IX['ribs']] = rib
    W[S['body']] = head_mix(b, wb); h = V[S['head']]; i = cKDTree(b).query(h, 4)[1]; W[S['head']] = head_mix(h, wb[i].mean(1))
    for p in ('mask', 'eyes'): W[S[p], IX['head']] = 1
    W[S['tongue'], IX['jaw']] = 1; W[S['leather'], IX['neck1']] = 1
    def comps(p): v = V[S[p]]; f = Fp[p]; n, l = connected_components(coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(len(v),) * 2), directed=False); return v, l, n
    v, l, n = comps('teeth')
    for i in range(n): W[S['teeth'].start + np.flatnonzero(l == i), IX['jaw' if ((v[l == i].mean(0) - HO) @ HR / HS)[2] < -.72 else 'head']] = 1
    v, l, n = comps('metal')
    for i in range(n): c = v[l == i].mean(0); W[S['metal'].start + np.flatnonzero(l == i), IX['tag' if c[2] < .50 and abs(c[1] + .4) < .05 else 'neck1']] = 1
    v, l, n = comps('claws')
    for i in range(n): c = v[l == i].mean(0); m = [(np.linalg.norm(c - TIP[IX[f + '.' + s]]), f + '.' + s) for f in ('foretoes', 'hindtoes') for s in 'LR']; d, t = min(m); W[S['claws'].start + np.flatnonzero(l == i), IX[t if d < .085 else t.replace('foretoes', 'carpus').replace('hindtoes', 'hock')]] = 1
    v, l, n = comps('ridge')
    for i in range(n):
        m = np.flatnonzero(l == i); y0 = v[m, 1] - .5 * (v[m, 2] - .83).clip(0)                 # where the blade is rooted, the blades lean back
        if n and len(m) < 100: y0 = np.full(len(m), (v[m, 1] - .3 * (v[m, 2] - .8).clip(0)).mean())
        for j, y in zip(m, y0): W[S['ridge'].start + j, IX[('tail4' if v[j, 1] > .85 else 'tail1') if v[m, 1].mean() > .56 else 'neck1' if y < -.37 else 'spine3' if y < -.02 else 'spine2' if y < .17 else 'spine1' if y < .33 else 'pelvis']] = 1
    return top4(W), S


# ---------------------------------------------------------------- fur
def strand_texture(path, n=512, g=np.random.default_rng(4)):
    """Four clumps side by side, root at the top (v = 1): drawn at 3x, shrunk, colour bled under the alpha."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import gaussian_filter
    k = 3; N = n * k; w = N // 4; A_ = Image.new('L', (N, N)); C = Image.new('L', (N, N)); da, dc = ImageDraw.Draw(A_), ImageDraw.Draw(C)
    for c, (cnt, spread) in enumerate(((105, .30), (90, .34), (74, .30), (56, .26))):
        tips = g.uniform(-.26, .26, 5)
        for i in range(cnt):
            x0 = c * w + w * (.5 + g.uniform(-1, 1) * spread * 1.15); tip = c * w + w * (.5 + tips[g.integers(5)] + g.normal(0, .025)); L = N * min(.985, g.uniform(.5, 1.02) ** .7 * (1 - .22 * (abs(x0 / w - c - .5) / .4) ** 2)); b = g.normal(0, .05) * w; t = np.linspace(0, 1, 15)
            x = (x0 + (tip - x0) * t ** 1.7 + b * np.sin(t * np.pi)).clip(c * w + 9, (c + 1) * w - 9); y = t * L; v = int(255 * g.uniform(.28, 1) ** 1.3); wd = g.uniform(3.5, 8)
            for q in range(14): u = max(1, int(round(wd * (1 - t[q]) ** .6))); da.line([(x[q], y[q]), (x[q + 1], y[q + 1])], 255, u); dc.line([(x[q], y[q]), (x[q + 1], y[q + 1])], int(v * (.45 + .7 * t[q])) if v * (.45 + .7 * t[q]) < 255 else 255, u)
    a = np.asarray(A_.resize((n, n), Image.LANCZOS), float) / 255; c = np.asarray(C.resize((n, n), Image.LANCZOS), float) / 255; m = gaussian_filter(a, 5) + 1e-4; fill = gaussian_filter(c, 5) / m; c = np.where(a > .05, c / np.maximum(a, .05), fill).clip(0, 1); a = np.clip(a * 1.25, 0, 1)
    rgb = np.stack([c * f for f in (.215, .200, .200)], 2); Image.fromarray((np.dstack([rgb, a]).clip(0, 1) * 255).astype(np.uint8), 'RGBA').save(path)


def fur_cards(V, F, budget=2500):
    """Curved cards rooted in the skin along the fur flow; returns V, F, UV, normals, index of the root vertex and barycentrics for skinning."""
    g = np.random.default_rng(11); tri = V[F]; nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); ar = np.linalg.norm(nrm, axis=1); VN = np.zeros_like(V); [np.add.at(VN, F[:, i], nrm) for i in range(3)]; VN = norm(VN)
    f = g.choice(len(F), 60000, p=ar / ar.sum()); r = np.sqrt(g.random(60000)); s = g.random(60000); B = np.stack([1 - r, r * (1 - s), r * s], 1); P = (tri[f] * B[..., None]).sum(1); N = norm((VN[F[f]] * B[..., None]).sum(1)); q = (P - HO) @ HR / HS
    ring = (P - NC) @ NA; notface = (q[:, 1] > .45) | (P[:, 1] > -.40); el = np.min([np.linalg.norm(P - J[s_][2] - D(0, .03, -.02), axis=1) for s_ in (-1, 1)], 0); hk = np.min([np.linalg.norm(P - J[s_][7] - D(0, -.01, .05), axis=1) for s_ in (-1, 1)], 0)
    leg = np.min([seg(P, J[s_][a], J[s_][a + 1]) for s_ in (-1, 1) for a in (2, 3)], 0) < .06
    Z_ = dict(ruff=((P[:, 1] < -.20) & (P[:, 1] > -.56) & (P[:, 2] > .60) & notface & ~leg, 250, .034, .105, .040, .42, .25, 3), chest=((P[:, 1] < -.18) & (P[:, 1] > -.54) & (P[:, 2] < .64) & (P[:, 2] > .43) & (np.abs(P[:, 0]) < .125) & notface & ~leg, 95, .036, .110, .042, .38, .55, 3),
              tail=((P[:, 1] > .56) & (P[:, 2] > .36) & (np.linalg.norm(P - np.array(T5)[np.argmin([np.linalg.norm(P - t, axis=1) for t in T5], 0)], axis=1) < .10) & (np.abs(P[:, 0] - .03) < .08), 125, .023, .085, .034, .36, .45, 3),
              rump=((P[:, 1] > .50) & (P[:, 1] < .60) & (P[:, 2] > .50) & (np.abs(P[:, 0]) < .10), 24, .030, .07, .036, .30, .4, 3), elbow=((el < .06) & (N[:, 1] > .1), 34, .020, .065, .030, .40, .3, 2), hock=((hk < .06) & (N[:, 1] > .3), 30, .018, .050, .026, .40, .3, 2),
              back=((np.abs(P[:, 0]) > .012) & (np.abs(P[:, 0]) < .05) & (P[:, 2] > .78) & (P[:, 1] > -.2) & (P[:, 1] < .42), 46, .036, .055, .036, .38, .1, 2), flank=((P[:, 1] > -.20) & (P[:, 1] < -.02) & (P[:, 2] > .56) & (P[:, 2] < .80) & ~leg, 50, .034, .075, .040, .20, .3, 2))
    out = []; n0 = 0
    for zone, (m, cnt, gap, L, w, lift, droop, K) in Z_.items():
        i = np.flatnonzero(m & (np.abs(ring) > .012)); T = []; 
        while gap > .004 and len(T) < cnt:                                                 # dart throwing; the gap shrinks until the zone is full
            for k in i[g.permutation(len(i))]:
                if len(T) >= cnt: break
                if not T or np.min(np.linalg.norm(P[T] - P[k], axis=1)) > gap: T.append(k)
            gap *= .8
        T = np.array(T); p, n = P[T].astype(float), N[T].astype(float); d = unitv(flow(p, n) + n * lift * g.uniform(.7, 1.4, len(T))[:, None] + g.normal(0, .10, (len(T), 3))); x = unitv(np.cross(d, n)); n2 = np.cross(x, d); a = g.normal(0, .35, len(T))[:, None]; x = unitv(x * np.cos(a) + n2 * np.sin(a)); ln = L * g.uniform(.75, 1.25, len(T)) * (1 - .35 * (np.abs(ring[T]) < .05)); wd = w * g.uniform(.8, 1.25, len(T)); t = np.linspace(0, 1, K)
        C = p[:, None] - n[:, None] * .006 + d[:, None] * (t * 1.0)[None, :, None] * ln[:, None, None] - D(0, 0, 1) * (droop * t ** 2)[None, :, None] * ln[:, None, None] * .8; W_ = wd[:, None] * np.interp(t, [0, .5, 1], [.38, .52, .40])
        v = np.stack([C - x[:, None] * W_[..., None], C + x[:, None] * W_[..., None]], 2).reshape(-1, 3); col = g.integers(0, 4, len(T)); flip = g.random(len(T)) < .5; u = np.stack([np.where(flip, .97, .03), np.where(flip, .03, .97)], 1) / 4 + col[:, None] / 4
        uv = np.stack([np.repeat(u[:, None], K, 1), np.broadcast_to((1 - t * .99)[None, :, None], (len(T), K, 2))], -1).reshape(-1, 2); b = (np.arange(len(T))[:, None] * 2 * K + np.arange(K - 1) * 2).ravel(); f_ = np.vstack([np.stack([b, b + 1, b + 3], 1), np.stack([b, b + 3, b + 2], 1)]) + n0
        nn = unitv(n + d * .15); out.append((v, f_, uv, np.repeat(nn, 2 * K, 0), np.repeat(F[f[T]], 2 * K, 0), np.repeat(B[T], 2 * K, 0))); n0 += len(v); print('  fur', zone, len(T), 'cards', len(f_), 'tris')
    r = [np.vstack([o[k] for o in out]) for k in range(6)]; print('  fur tris', len(r[1])); return r


unitv = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-9)


def textures(V, F, UV):
    """Unity set from the baked maps; the raw red on the tail (and a little on the scruff) is toned down to dry, dark hide."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import gaussian_filter
    os.makedirs(DST, exist_ok=True); src = lambda n: Image.open(f'{OUT}/Vesk_{n}.png').convert('RGB'); a = np.asarray(src('BaseColor'), float) / 255; n = len(a); c = V[F].mean(1); nb = COUNTS['body'][1]; m = Image.new('L', (n, n)); dr = ImageDraw.Draw(m)
    for i in range(nb):
        k = max(sstep(.52, .60, c[i, 1]) * (abs(c[i, 0] - .02) < .1) * (c[i, 2] > .36), .45 * (c[i, 1] < -.2) * (c[i, 2] > .78))
        if k > 0: dr.polygon([(u * n, (1 - v) * n) for u, v in UV[i]], int(255 * k), int(255 * k))
    k = gaussian_filter(np.asarray(m, float) / 255, 2)[..., None]; red = (a[..., :1] - a[..., 1:].mean(2, keepdims=True)).clip(0) / a.max(2, keepdims=True).clip(.02); lum = a.mean(2, keepdims=True); dry = lum * D(1.12, .98, .93) * .9 + .03; a = a + (dry - a) * k * sstep(.12, .45, red) * .86
    save = lambda x, f: Image.fromarray((x.clip(0, 1) * 255 + .5).astype(np.uint8)).save(f'{DST}/T_Vesk_{f}.png'); save(a, 'BaseColor'); src('Normal').save(f'{DST}/T_Vesk_Normal.png'); src('Emission').save(f'{DST}/T_Vesk_Emission.png'); o = np.asarray(src('ORM'), float) / 255; save(np.dstack([o[..., 2]] * 3 + [1 - o[..., 1]]), 'MetallicSmoothness'); save(o[..., 0], 'AO'); strand_texture(f'{DST}/T_Vesk_Fur.png')


def build():
    import bpy
    reset(); bpy.ops.import_scene.fbx(filepath=OUT + '/Vesk.fbx'); o = bpy.context.selected_objects[0]; m = o.data; M = np.array(o.matrix_world); V = np.array([v.co for v in m.vertices]) @ M[:3, :3].T + M[:3, 3]; F = np.array([p.vertices[:] for p in m.polygons]); UV = np.array([l.uv for l in m.uv_layers[0].data]).reshape(-1, 3, 2)
    assert len(V) == sum(c[0] for c in COUNTS.values()) and len(F) == sum(c[1] for c in COUNTS.values()), 'Vesk.fbx changed: update COUNTS'
    global HEAD, TIP; keep = HEAD.copy(), TIP.copy(); n = '.R'
    for b, j in (('upperarm', 1), ('forearm', 2), ('carpus', 3), ('foretoes', 4)): HEAD[IX[b + n]] = OLD[j]; TIP[IX[b + n]] = OLD[j + 1] if j < 4 else OLD[4] + PAWDIR['F', -1][0] * .09
    HEAD[IX['scapula' + n]], TIP[IX['scapula' + n]] = OLD[0], OLD[1]; W, S = skin(V, F); HEAD, TIP = keep; dV = np.zeros_like(V)              # weights on the sculpted pose, then lengthen the short foreleg through them
    for b, j in (('upperarm', 1), ('forearm', 2), ('carpus', 3), ('foretoes', 4)):
        w = W[:, IX[b + n]][:, None]; e = OLD[j + 1] - OLD[j] if j < 4 else D(0, 0, 1); k = STRETCH.get(j, 1) - 1; t = ((V - OLD[j]) @ e / (e @ e)).clip(-.2, 1.2)[:, None]; dV += w * (J[-1][j] - OLD[j] + t * e * k)
    V = V + dV; print('  mesh', len(F), 'tris, foreleg stretch', {k: round(v, 3) for k, v in STRETCH.items()}); nb = COUNTS['body']; c = fur_cards(V[:nb[0]], F[:nb[1]]); wf = top4((W[c[4]] * c[5][..., None]).sum(1)); textures(V, F, UV)
    np.savez(TMP + '/rig.npz', V=np.vstack([V, c[0]]), F=np.vstack([F, c[1] + len(V)]), UV=np.vstack([UV, c[2][c[1]]]), W=np.vstack([W, wf]), nf=len(F), FN=c[3]); print('  bones', NB, 'total tris', len(F) + len(c[1]), 'max influences', int((np.vstack([W, wf]) > 0).sum(1).max()))
# ---------------------------------------------------------------- pose solver (numpy, no constraints: what is solved is what is exported)
from scipy.interpolate import PchipInterpolator
def Rx(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def Ry(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def Rz(a): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def E(p, y=0, r=0): return Rz(y) @ Rx(p) @ Ry(r)                                          # + pitch = nose down, + yaw = to the animal's left, + roll = back towards its left
def frame(d, x): d = unit(d); x = unit(x - d * (x @ d)); return np.stack([d, x, np.cross(d, x)], 1)
def between(a, b):
    a, b = unit(a), unit(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / max(1 + c, 1e-6)
HRT = np.asarray(HR, float); H_ = lambda n: HEAD[IX[n]]; C0 = H_('spine2').copy()
FEET = [('F', 1), ('F', -1), ('H', 1), ('H', -1)]; FN_ = ['FL', 'FR', 'HL', 'HR']; HOME = {('F', 1): D(.108, -.47, 0), ('F', -1): D(-.108, -.47, 0), ('H', 1): D(.105, .47, 0), ('H', -1): D(-.105, .47, 0)}
FWD = .066; DOWN = {('F', 1): .070, ('F', -1): .063, ('H', 1): .068, ('H', -1): .068}; M0 = {'F': unit((0, -.22, -.97)), 'H': unit((0, -.08, -.99))}
BASE = dict(x=0, y=0, z=-.03, P=0, F=4, Y=0, B=0, R=0, T=0, n1=-8, n2=-6, ny=0, hp=14, hy=0, hr=0, jaw=-15, tp=0, tc=0, ty=0, ear=0, earR=0, br=0, g=0, stiff=1, sc=0)


class Solver:
    """Turns channels + foot targets into world rotations and joint positions; tail, tag, neck and head follow through on springs."""
    def __init__(s): s.st = {}; s.bad = []
    def spring(s, k, target, w, z, dt=1 / FPS, n=6):
        t = np.asarray(target, float)
        if k not in s.st: s.st[k] = [t.copy(), np.zeros_like(t), t.copy()]
        x, v, old = s.st[k]; h = dt / n
        for i in range(n): g = old + (t - old) * (i + 1) / n; v = v + h * (w * w * (g - x) - 2 * z * w * (v - .6 * (t - old) / dt)); x = x + h * v
        s.st[k] = [x, v, t.copy()]; return x
    def pose(s, c, feet, world=0):
        Q = np.tile(np.eye(3), (NB, 1, 1)); p = HEAD.copy(); W = D(0, -world, 0)
        def child(n, q): i = IX[n]; j = PAR[i]; Q[i] = q; p[i] = p[j] + Q[j] @ (HEAD[i] - HEAD[j])
        q = [E(c['P'] + f * c['F'], c['Y'] + f * c['B'], c['R'] + f * c['T']) for f in (-.5, -.22, .12, .5)]; i1, i2 = IX['spine1'], IX['spine2']; Q[IX['pelvis']], Q[i1], Q[i2] = q[:3]; p[i2] = C0 + D(c['x'], c['y'], c['z']); p[i1] = p[i2] - q[1] @ (HEAD[i2] - HEAD[i1]); p[IX['pelvis']] = p[i1]; child('spine3', q[3]); child('ribs', q[2]); p[IX['ribs']] += q[2] @ D(0, 0, -c['br'])
        cp, cy, cr = c['P'] + .5 * c['F'], c['Y'] + .5 * c['B'], c['R'] + .5 * c['T']; k = c['stiff']                                            # neck and head aim mostly in world space, as a stalking animal's do
        a = s.spring('n1', (c['n1'] + .55 * cp, .45 * c['ny'] + .7 * cy, .7 * cr), 34 * k, .62); child('neck1', E(*a) @ Rz(5)); a = s.spring('n2', (c['n2'] + .25 * cp, c['ny'] + .4 * cy, .45 * cr), 30 * k, .56); child('neck2', E(*a) @ Rz(16))
        a = s.spring('hd', (c['hp'], c['ny'] + c['hy'] + .2 * cy, c['hr'] + .25 * cr), 30 * k, .5); qh = E(*a) @ HRT.T; child('head', qh); child('jaw', qh @ HRT @ Rx(c['jaw']) @ HRT.T)
        for n, sg in (('ear.L', 1), ('ear.R', -1)): e = c['ear'] + (c['earR'] if sg < 0 else 0); child(n, qh @ HRT @ Rz(sg * e * .5) @ Rx(-e * .5) @ HRT.T)                 # + = pricked
        for i in range(4):
            n = f'tail{i + 1}'; b = IX[n]; j = PAR[b]; w = (.9, .7, .6, .6)[i]; qt = Q[j] @ E(c['tp'] * (1, .5, .2, .1)[i] + c['tc'] * w, 0) @ Rz(c['ty'] * w); child(n, qt); tip = TIP[b] - HEAD[b]; L = np.linalg.norm(tip)
            x = s.spring(n, p[b] + qt @ tip + W, (30, 25, 21, 18)[i], (.6, .5, .42, .36)[i]) - W; x = p[b] + unit(x - p[b]) * L; Q[b] = between(qt @ tip, x - p[b]) @ qt; s.st[n][0] = x + W
        b = IX['tag']; child('tag', Q[IX['neck1']]); d0 = D(0, 0, -.095); x = s.spring('tag', p[b] + d0 + W, 14, .38) - W; d = unit(x - p[b]); d[2] = min(d[2], -.45); d = unit(d); s.st['tag'][0] = p[b] + d * .095 + W; Q[b] = between(d0, d) @ Rz(.45 * c['ny'] + 5)
        for f, ft in zip(FEET, feet): s.leg(f, ft, Q, p, child, c)
        return Q, p
    def leg(s, f, t, Q, p, child, c):
        k, sd = f; n = '.' + SIDE[sd]; fore = k == 'F'; a, b, m, toe, base = ('upperarm', 'forearm', 'carpus', 'foretoes', 'spine3') if fore else ('thigh', 'shin', 'hock', 'hindtoes', 'pelvis'); ia, ib, im, it = (IX[v + n] for v in (a, b, m, toe)); Qb = Q[IX[base]]
        lay = t.get('lay', 0); G = Rz(t.get('yaw', 0) + sd * (6 if fore else 9)); G = G if lay == 0 else between(D(0, 0, 1), unit(D(0, 0, 1) * (1 - lay) + Qb @ D(0, 0, 1) * lay)) @ G; Rt = G @ Rx(t['t']); dt, up = Rt @ D(0, -1, 0), Rt @ D(0, 0, 1); paw = D(t['x'], t['y'], t['z']) - dt * FWD + up * DOWN[f]; Lm = np.linalg.norm(HEAD[it] - HEAD[im]); L1, L2 = np.linalg.norm(HEAD[ib] - HEAD[ia]), np.linalg.norm(HEAD[im] - HEAD[ib]); md = lambda ang: G @ Rx(ang) @ M0[k]
        if fore:
            sc = IX['scapula' + n]; child('scapula' + n, Qb); v = Qb.T @ (paw - md(t['m']) * Lm - p[sc]); an = np.degrees(np.arctan2(v[1] + .14, -v[2])); r = np.clip(.42 * an, -24, 26); lift = np.clip(.30 * (.62 - np.linalg.norm(v)), -.02, .05) + c['sc']; p[sc] += Qb @ D(0, 0, lift); Q[sc] = Qb @ Rx(r); child(a + n, Q[sc]); root = p[ia]
        else: child(a + n, Qb); root = p[ia]
        R_ = lambda ang: np.linalg.norm(paw - md(ang) * Lm - root); m0 = t['m']; lim = .985 * (L1 + L2)
        if R_(m0) > lim:                                                                   # heel lifts by itself when the leg runs out of length
            for e in np.arange(1, 80):
                if R_(m0 + e) <= lim: lo = m0 + e - 1; m0 = lo + (R_(lo) - lim) / max(R_(lo) - R_(lo + 1), 1e-9); break
                if e < 30 and R_(m0 - e) <= lim: lo = m0 - e + 1; m0 = lo - (R_(lo) - lim) / max(R_(lo) - R_(lo - 1), 1e-9); break
        dm = md(m0); ca = paw - dm * Lm; v = ca - root; dist = np.linalg.norm(v); s.short = max(0, dist - .9995 * (L1 + L2)); s.bad += [(round(100 * s.short, 1), n[1] + k)] if s.short > .001 and t['z'] < 1e-6 else []; u = v / dist; dist = np.clip(dist, abs(L1 - L2) * 1.05, .9995 * (L1 + L2)); pole = Qb @ (D(sd * .12, 1, .1) if fore else D(sd * .30, -1, .15)); w = unit(pole - u * (pole @ u)); co = (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist); e = root + (u * co + w * np.sqrt(max(0, 1 - co * co))) * L1; ca = root + u * dist
        n0 = np.cross(HEAD[ib] - HEAD[ia], HEAD[im] - HEAD[ib]); n1 = np.cross(e - root, ca - e); p[ib], p[im], p[it] = e, ca, ca + dm * Lm; Q[ia] = frame(e - root, n1) @ frame(HEAD[ib] - HEAD[ia], n0).T; Q[ib] = frame(ca - e, n1) @ frame(HEAD[im] - HEAD[ib], n0).T
        d0, u0 = PAWDIR[f]; x0 = np.cross(d0, u0); Q[im] = frame(dm, np.cross(dt, up)) @ frame(HEAD[it] - HEAD[im], x0).T; Q[it] = frame(dt, np.cross(dt, up)) @ frame(d0, x0).T


def lbs(V, W, Q, p): return np.einsum('vb,vbi->vi', W, np.einsum('bij,vbj->vbi', Q, V[:, None] - HEAD[None]) + p[None])


# ---------------------------------------------------------------- clips
def curve(keys, T, loop=False):
    d = {}; [d.__setitem__(round(float(f), 2), v) for f, v in keys]; k = np.array(sorted(d.items()), float)
    if len(k) == 1: return lambda t: k[0, 1]
    if loop: k = np.vstack([k + [-T, 0], k, k + [T, 0]]); k = k[np.r_[True, np.diff(k[:, 0]) > 1e-6]]
    f = PchipInterpolator(k[:, 0], k[:, 1]); return lambda t: float(f(np.clip(t, k[0, 0], k[-1, 0])))


def gait(phase, T, v, duty, reach, lift, fold, toe=38):
    """Foot path for a loop: dead straight at ground speed in stance, folded and swung through in between. reach = touchdown ahead of home."""
    st = duty * T / FPS * v; per = T / FPS * v
    def f(t):
        q = ((t / T - phase) % 1)
        if q < duty: u = q / duty; e = sstep(.55, 1, u); return dict(y=-reach + per * q, z=0, m=-6 + 6 * sstep(0, .3, u) + 40 * e, t=0)
        u = (q - duty) / (1 - duty); a, b = -reach + st, -reach; tn = per * (1 - duty) * .75; h = (2 * u ** 3 - 3 * u ** 2 + 1) * a + (u ** 3 - 2 * u ** 2 + u) * tn + (-2 * u ** 3 + 3 * u ** 2) * b + (u ** 3 - u ** 2) * tn
        z = lift * np.sin(np.pi * u ** .8) ** 1.25; return dict(y=h, z=z, m=34 * (1 - sstep(0, .55, u)) + fold * np.sin(np.pi * u ** .85) ** 1.3 - 6 * sstep(.6, 1, u), t=toe * np.sin(np.pi * min(u / .62, 1)) - 16 * np.sin(np.pi * sstep(.55, 1, u)))
    return f


class Clip:
    def __init__(s, frames, loop=False, speed=0, **ch): T = frames; s.T, s.loop, s.v = T, loop, speed; s.ch = {k: (x if callable(x) else curve(x, T, loop)) for k, x in {**{k: [(0, b)] for k, b in BASE.items()}, **ch}.items()}; s.feet = [None] * 4; s.k = [dict(x=[(0, 0)], y=[(0, 0)], z=[(0, 0)], m=[(0, 0)], t=[(0, 0)], lay=[(0, 0)], yaw=[(0, 0)]) for _ in range(4)]; s.strike = []; s.ground = False; s.zone = None
    def step(s, i, a, b, dy, dx=0, lift=.07, fold=50, toe=30):
        """Plant -> swing -> plant, in world space: the paw only moves between frames a and b. dy, dx = new offset from home, forward and left."""
        k = s.k[i]; y0, x0 = k['y'][-1][1], k['x'][-1][1]; L = b - a; k['y'] += [(a, y0), (a + L * .15, y0 + (-dy - y0) * .06), (b - L * .12, -dy - (-dy - y0) * .03), (b, -dy)]; k['x'] += [(a, x0), (b, dx)]; k['z'] += [(a, 0), (a + L * .45, lift), (b, 0)]; k['m'] += [(a - 2, 0), (a + L * .12, fold * .55), (a + L * .42, fold), (b - L * .1, -8), (b + 2, 0)]; k['t'] += [(a, 0), (a + L * .35, toe), (b - L * .2, -12), (b, 0)]; return s
    def key(s, i, **kw):
        for c, v in kw.items(): s.k[i][c] = [q for q in s.k[i][c] if q[0] < v[0][0]] + list(v)
        return s
    def solve(s):
        S = Solver(); F = [{c: curve(v, s.T) for c, v in k.items()} for k in s.k]; out = []; log = []
        def at(t):
            c = {k: f(t) for k, f in s.ch.items()}; ft = []
            for i, f in enumerate(FEET):
                d = s.feet[i](t) if s.feet[i] else {k: q(t) for k, q in F[i].items()}; h = HOME[f]; ft.append({**d, 'x': h[0] + d.get('x', 0), 'y': h[1] + d['y'] + c['g']})
            return c, ft
        pre = range(-3 * s.T, 0) if s.loop else [0] * 45
        for t in list(pre) + list(range(s.T + 1)):
            c, ft = at(t); Q, p = S.pose(c, ft, c['g'] + s.v * t / FPS)
            if s.ground and t >= 0:
                lo = lbs(GV, GW, Q, p)[:, 2].min()
                if lo < 0: c['z'] -= lo; st = S.st; Q, p = S.pose(c, ft, c['g'])
            out.append((Q, p, c['g'], ft)); log += [(t, *b) for b in S.bad] if t >= 0 else []; S.bad = []
        out = out[len(pre):]; s.bad = log; s.Q, s.p = np.array([o[0] for o in out]), np.array([o[1] for o in out]); s.g = np.array([o[2] for o in out]); s.ft = [o[3] for o in out]; return s


def sines(T, base, *w): return lambda t: base + sum(a * np.sin(2 * np.pi * (n * t / T + ph)) for a, n, ph in w)
def clips():
    C = {}; b = BASE; s_ = sines
    # Idle: two slow breaths, weight drifting between the forelegs, one long look to each side
    c = Clip(120, True, br=s_(120, .006, (.013, 2, 0)), z=s_(120, -.035, (.005, 2, .05)), x=s_(120, 0, (.014, 1, .1)), P=s_(120, .5, (.7, 2, .1)), F=s_(120, 5, (1.6, 2, .03)), R=s_(120, 0, (1.3, 1, .1)), Y=s_(120, 0, (1.2, 1, .3)), sc=s_(120, 0, (.004, 2, 0)),
             ny=[(0, 0), (14, 1), (26, 20), (44, 22), (52, 20), (64, -16), (72, -20), (94, -21), (108, -2)], hy=[(0, 0), (16, 0), (24, 14), (46, 16), (60, -12), (92, -13), (106, 0)], hr=[(0, 0), (24, 5), (30, 7), (46, 4), (62, -5), (74, -11), (92, -9), (108, 0)], hp=[(0, 14), (24, 10), (44, 8), (56, 17), (70, 9), (92, 8), (108, 15)], n1=[(0, -8), (30, -11), (56, -6), (76, -13), (92, -12), (108, -8)],
             jaw=s_(120, -16, (2.2, 2, .1)), ear=[(0, 0), (22, 0), (25, 22), (40, 20), (46, 4), (66, 0), (69, 24), (88, 20), (96, 0)], earR=[(0, 0), (30, 0), (32, -22), (35, 0), (78, 0), (80, 18), (84, 0)], tp=s_(120, -3, (3, 1, .2)), ty=s_(120, 0, (9, 1, .0), (3, 2, .3))); C['Idle'] = c
    # Wander: four-beat prowl, head low and level, shoulder blades rolling
    T, v = 40, .62; c = Clip(T, True, v, z=s_(T, -.055, (.007, 2, .20)), x=s_(T, 0, (.013, 1, .55)), P=s_(T, 1.5, (1.0, 2, .1)), F=s_(T, 6, (1.8, 2, .35)), R=s_(T, 0, (2.4, 1, .57)), T=s_(T, 0, (4.5, 1, .30)), B=s_(T, 0, (6.5, 1, .05)), Y=s_(T, 0, (2.2, 1, .3)), n1=s_(T, 8, (2.0, 2, .5)), n2=s_(T, 3, (1.5, 2, .45)), hp=s_(T, 9, (1.8, 2, .3)), ny=s_(T, 0, (4, 1, .55)), hy=s_(T, 0, (-3, 1, .55)), hr=s_(T, 0, (1.5, 1, .1)), jaw=s_(T, -14, (2, 2, 0)), ear=s_(T, 3, (3, 2, .2)), tp=s_(T, 2, (3, 2, .2)), ty=s_(T, 0, (11, 1, .2)), br=s_(T, .004, (.007, 1, 0)))
    for i, ph in enumerate((.25, .75, 0, .5)): c.feet[i] = gait(ph, T, v, .66, .29 if i < 2 else .20, .085 if i < 2 else .065, 62 if i < 2 else 40)
    C['Wander'] = c
    # Alert: caught mid-breath; the head snaps up and overshoots, then nothing moves except the breath
    C['Alert'] = Clip(30, n1=[(0, -8), (2, -5), (6, -30), (9, -26), (30, -27)], n2=[(0, -6), (2, -3), (6, -26), (9, -21), (30, -22)], hp=[(0, 14), (3, 20), (6, 0), (10, 7), (30, 6)], ny=[(0, 0), (3, -6), (7, 3), (30, 0)], hr=[(0, 0), (9, 0), (15, -7), (30, -8)], z=[(0, -.035), (3, -.055), (7, -.012), (10, -.022), (30, -.026)], P=[(0, .5), (3, 2), (7, -4), (11, -3), (30, -3)], F=[(0, 5), (3, 9), (7, 0), (30, 1)], y=[(0, 0), (3, -.01), (7, .03), (11, .022), (30, .025)], jaw=[(0, -16), (3, -20), (30, -20.5)], ear=[(0, 0), (4, 34), (30, 30)], tp=[(0, -3), (6, 16), (12, 12), (30, 13)], br=[(0, .006), (6, -.008), (22, -.008), (30, .006)])
    # Chase: rotary gallop, 15 frames, two suspensions, spine whips from bunched to stretched
    T, v = 15, 5.6; c = Clip(T, True, v, z=s_(T, -.055, (.034, 2, .555)), P=s_(T, 0, (7.0, 1, .33)), F=s_(T, 6, (25, 1, .37), (4, 2, .1)), y=s_(T, 0, (.03, 1, .1)), R=s_(T, 0, (2.5, 1, .1)), n1=s_(T, 6, (8, 1, .87)), n2=s_(T, -2, (6, 1, .82)), hp=s_(T, 10, (4, 1, .75)), jaw=s_(T, -4, (5, 1, .1)), ear=lambda t: -10, tp=s_(T, 26, (12, 1, .1)), tc=s_(T, 6, (8, 1, .85)), ty=s_(T, 0, (4, 1, .3)), br=s_(T, .0, (.008, 1, .4)), stiff=lambda t: 1.5)
    for i, ph in enumerate((.44, .55, 0, .09)): c.feet[i] = gait(ph, T, v, .20, .36 if i < 2 else .42, .20 if i < 2 else .17, 95 if i < 2 else 55, 50)
    C['Chase'] = c
    # Lunge: sinks and coils by f26, a false twitch at f34, sits there far too long, goes at f47
    c = Clip(104, g=[(0, 0), (46, 0), (48.5, .30), (57.5, 2.02), (62, 2.32), (68, 2.42), (104, 2.42)], y=[(0, 0), (8, -.02), (26, .115), (33, .12), (35, .10), (38, .125), (46, .14), (49, -.10), (54, -.10), (59, -.06), (64, -.115), (74, -.05), (88, -.03), (104, 0)],
             z=[(0, -.035), (6, -.02), (26, -.165), (33, -.17), (35, -.155), (38, -.18), (45.5, -.19), (48, -.06), (52, .10), (56, .02), (59, -.115), (62, -.175), (68, -.15), (76, -.155), (92, -.05), (104, -.035)], P=[(0, .5), (8, -2), (26, 7), (34, 7.5), (45, 9), (48, -15), (52, -7), (57, 13), (61, 9), (66, 3), (80, 4), (104, .5)], F=[(0, 5), (26, 20), (34, 17), (38, 22), (45.5, 26), (49, -17), (53, -19), (58, 12), (61, 26), (67, 13), (80, 11), (104, 5)],
             n1=[(0, -8), (26, 2), (45, 4), (49, 5), (53, -2), (57, 13), (62, 18), (70, 9), (82, 9), (104, -8)], n2=[(0, -6), (26, -12), (45, -16), (49, 5), (53, 3), (57, 10), (63, 12), (82, 6), (104, -6)], hp=[(0, 14), (26, 7), (45, 5), (49, 2), (53, 0), (56, 14), (60, 24), (70, 18), (84, 17), (104, 14)], ny=[(0, 0), (30, 3), (45, 0), (56, 0), (62, 9), (72, -5), (84, -4), (104, 0)], hr=[(0, 0), (28, 9), (45, 12), (50, 2), (56, -7), (62, -14), (72, 4), (104, 0)],
             jaw=[(0, -16), (20, -18), (30, -10), (45, -14), (49, 13), (54, 16), (56, -21), (62, -21), (68, -8), (84, -10), (104, -16)], ear=[(0, 0), (20, -24), (60, -24), (90, 0)], tp=[(0, -3), (26, 4), (45, 14), (49, -6), (54, 32), (60, 38), (68, 8), (104, -3)], ty=[(0, 0), (26, 8), (32, -10), (38, 10), (44, -8), (50, 0), (104, 0)], sc=[(0, 0), (26, .03), (45, .035), (49, 0), (60, .035), (70, .025), (104, 0)], br=[(0, .006), (26, -.004), (40, .012), (46, -.008), (60, 0), (68, .018), (74, -.006), (80, .016), (87, -.004), (95, .012), (104, .006)], x=[(0, 0), (30, 0), (32, .004), (34, -.004), (45, 0), (62, .02), (76, -.012), (104, 0)], R=[(0, 0), (52, 0), (60, 5), (68, -3), (80, 0), (104, 0)])
    for i, (a, b) in enumerate(((47, 57), (46.5, 58), (48, 60.5), (48, 62))): c.step(i, a, b, 2.42 + (.10 if i == 0 else .02 if i == 1 else -.03 if i == 2 else .04), 0, .24 if i < 2 else .17, 80 if i < 2 else 45)
    c.key(0, m=[(46, 0), (48, 70), (51, 55), (54, 8), (57, -10), (60, 0)], z=[(47, 0), (50, .27), (53.5, .30), (57, 0)], t=[(47, 0), (50, 40), (54, -30), (57, 0)]).key(1, m=[(45.5, 0), (48, 75), (51, 60), (55, 5), (58, -10), (61, 0)], z=[(46.5, 0), (50, .25), (54, .26), (58, 0)], t=[(46.5, 0), (50, 45), (55, -30), (58, 0)])
    c.step(0, 84, 93, 2.42, 0, .05).step(1, 77, 86, 2.42, 0, .05).step(3, 90, 99, 2.42, 0, .04).step(2, 95, 103, 2.42, 0, .04); c.strike = [('head', 'jaw', 47, 60)]; c.zone = 'line'; C['Attack_Lunge'] = c
    # Bite, then the shoulder goes in behind it
    c = Clip(74, g=[(0, 0), (13, 0), (17, .34), (28, .40), (33, .43), (37, .84), (41, .90), (74, .90)], y=[(0, 0), (12, .10), (14, .10), (17.5, -.13), (22, -.09), (31, .07), (33, .06), (37, -.12), (42, -.07), (56, -.04), (74, 0)], z=[(0, -.035), (12, -.075), (17, -.06), (24, -.08), (32, -.135), (36.5, -.085), (41, -.10), (52, -.095), (74, -.035)],
             P=[(0, .5), (12, -5), (17, 4), (24, 1), (32, 6), (36.5, -7), (42, 3), (54, 2), (74, .5)], F=[(0, 5), (12, 15), (17, -8), (24, 6), (32, 18), (36.5, -8), (43, 10), (74, 5)], n1=[(0, -8), (12, -28), (14, -28), (17, 6), (22, -2), (32, 10), (36, 2), (44, 4), (74, -8)], n2=[(0, -6), (12, -32), (14, -31), (17, 8), (22, -2), (32, 12), (36, 2), (74, -6)], hp=[(0, 14), (12, -6), (14.5, -10), (17.5, 20), (23, 14), (32, 32), (37, 14), (46, 20), (74, 14)],
             ny=[(0, 0), (12, -15), (14, -14), (17.5, 7), (23, 4), (32, 34), (37, 26), (44, -6), (56, 0), (74, 0)], hr=[(0, 0), (12, 14), (17.5, -12), (24, -4), (32, 12), (37, 4), (74, 0)], hy=[(0, 0), (32, 8), (38, 5), (48, 0)], jaw=[(0, -16), (9, -10), (14.5, 18), (16, 16), (17.6, -21), (26, -20.5), (36, -14), (46, -8), (60, -12), (74, -16)], Y=[(0, 0), (12, -5), (17, 2), (24, 0), (32, 12), (37, -13), (44, -7), (60, 0)], B=[(0, 0), (12, -8), (17, 4), (32, 18), (37, -16), (46, -4), (60, 0)], R=[(0, 0), (12, 4), (17, -3), (32, -13), (36.5, 11), (43, 4), (60, 0)], x=[(0, 0), (12, .025), (17, -.01), (32, .055), (37, -.06), (45, -.02), (62, 0)],
             ear=[(0, 0), (8, -24), (52, -22), (70, 0)], tp=[(0, -3), (12, 14), (17, 20), (24, 4), (37, 22), (48, 0), (74, -3)], ty=[(0, 0), (12, 14), (17, -8), (32, -22), (37, 24), (46, 0)], sc=[(0, 0), (32, .035), (37, 0), (46, .02), (74, 0)], br=[(0, .006), (12, .014), (17, -.008), (32, .012), (38, -.008), (48, .016), (56, -.004), (65, .012), (74, .006)])
    c.step(0, 12.5, 17, .42, .01, .06).step(3, 14.5, 20, .42, 0, .05).step(2, 19, 25, .34, 0, .04).step(1, 32.5, 37, .98, -.05, .09).step(0, 34.5, 40, .94, 0, .06).step(2, 33, 38.5, .86, 0, .05).step(3, 35, 42, .92, 0, .05).step(1, 58, 66, .90, 0, .04); c.strike = [('head', 'jaw', 13, 19), ('shoulder', 'upperarm.R', 32, 39)]; c.zone = 'arc'; C['Attack_Bite'] = c
    # Tail flick: looks back over the shoulder, winds the hips away, cracks the tail shards round behind it
    c = Clip(60, ny=[(0, 0), (12, 30), (18, 34), (24, 14), (34, -6), (60, 0)], hy=[(0, 0), (12, 26), (18, 28), (25, 6), (60, 0)], hp=[(0, 14), (14, 6), (24, 16), (60, 14)], hr=[(0, 0), (12, -12), (24, 6), (60, 0)], n1=[(0, -8), (14, -10), (24, 2), (60, -8)], Y=[(0, 0), (15, 7), (18, 7.5), (23, -8), (29, -5), (60, 0)], B=[(0, 0), (15, 26), (18, 28), (22.5, -34), (28, -24), (38, -8), (60, 0)], R=[(0, 0), (16, 5), (23, -7), (34, 0)], x=[(0, 0), (16, -.03), (23, .035), (36, .01), (60, 0)], y=[(0, 0), (16, -.05), (23, .03), (34, .01), (60, 0)], z=[(0, -.035), (16, -.085), (22, -.03), (28, -.075), (42, -.06), (60, -.035)], P=[(0, .5), (16, -3), (22, 6), (30, 1), (60, .5)], F=[(0, 5), (16, 12), (23, 0), (32, 8), (60, 5)],
             tp=[(0, -3), (14, 30), (18, 36), (22, 24), (30, 20), (44, 2), (60, -3)], tc=[(0, 0), (15, 16), (18.5, 14), (21, -4), (30, 4), (60, 0)], ty=[(0, 0), (14, 34), (18.5, 40), (20.5, -10), (22.5, -46), (28, -36), (36, 10), (46, -4), (60, 0)], ear=[(0, 0), (8, -18), (34, -14), (50, 0)], jaw=[(0, -16), (14, -19), (22, -4), (32, -12), (60, -16)], sc=[(0, 0), (16, .02), (30, .01), (60, 0)])
    c.step(3, 7, 13, -.03, .06, .05).step(2, 18.5, 23.5, .02, .07, .06).step(3, 24, 29, 0, 0, .05).step(2, 38, 45, 0, 0, .04); c.strike = [('tail', 'tail4', 18, 26)]; c.zone = 'radial'; C['Attack_TailFlick'] = c
    # Hit: struck on the front right, head thrown, catches itself with a step
    c = Clip(20, g=[(0, 0), (4, -.05), (20, -.05)], y=[(0, 0), (2, .055), (6, .045), (20, 0)], x=[(0, 0), (2, .045), (9, .02), (20, 0)], z=[(0, -.035), (2.5, -.01), (6, -.095), (12, -.05), (20, -.035)], P=[(0, .5), (2, -8), (6, 5), (12, 1), (20, .5)], F=[(0, 5), (2, 16), (7, 8), (20, 5)], R=[(0, 0), (2, 8), (7, -3), (20, 0)], T=[(0, 0), (2, 8), (8, 0), (20, 0)], B=[(0, 0), (2, 14), (8, -3), (20, 0)], n1=[(0, -8), (2, -26), (7, 2), (13, -9), (20, -8)], n2=[(0, -6), (2, -24), (7, 3), (20, -6)], ny=[(0, 0), (2, 26), (7, 12), (14, -3), (20, 0)], hr=[(0, 0), (2, 20), (8, -7), (20, 0)], hp=[(0, 14), (2, -10), (7, 24), (20, 14)], jaw=[(0, -16), (2, 10), (8, -12), (20, -16)], ear=[(0, 0), (2, -26), (12, -14), (20, 0)], tp=[(0, -3), (3, -22), (10, -8), (20, -3)], stiff=[(0, 1.6)])
    c.step(0, 3, 8, -.05, .03, .05).step(1, 6, 11, -.05, 0, .04).step(3, 9, 14, -.05, 0, .03).step(0, 12, 17, -.05, 0, .03).step(2, 13, 18, -.05, 0, .03); C['Hit'] = c
    # Stagger: posture breaks; forelegs fold, muzzle hits the floor, sways there, drags itself up
    c = Clip(84, z=[(0, -.035), (3, .005), (10, -.13), (15, -.20), (19, -.175), (24, -.195), (44, -.185), (54, -.20), (66, -.08), (74, -.045), (84, -.035)], P=[(0, .5), (3, -13), (10, 9), (15, 19), (19, 15), (24, 17), (46, 16), (54, 18), (64, 3), (72, -3), (84, .5)], F=[(0, 5), (3, 18), (12, 12), (24, 9), (54, 14), (66, 3), (84, 5)], y=[(0, 0), (3, .08), (14, -.03), (54, -.01), (66, .03), (84, 0)], x=[(0, 0), (3, .04), (10, -.04), (18, .015), (30, .03), (42, -.02), (56, 0), (84, 0)], R=[(0, 0), (3, 12), (10, -9), (18, 5), (31, 7), (43, -5), (56, 0), (70, -3), (84, 0)], Y=[(0, 0), (4, 6), (14, -4), (60, 0)],
             n1=[(0, -8), (3, -34), (11, 8), (16, 0), (54, 2), (62, 10), (72, -14), (84, -8)], n2=[(0, -6), (3, -28), (11, 10), (16, 0), (46, 3), (54, 5), (72, -10), (84, -6)], hp=[(0, 14), (3, -26), (12, 40), (17, 24), (30, 28), (44, 24), (56, 34), (68, 8), (84, 14)], hr=[(0, 0), (3, 24), (11, -16), (19, -9), (32, 15), (45, -11), (58, 0), (62, 16), (66, -16), (70, 9), (76, 0)], ny=[(0, 0), (3, 22), (11, -14), (22, -8), (33, 14), (46, -12), (58, 0), (62, 14), (66, -14), (70, 7), (76, 0)], jaw=[(0, -16), (3, 14), (12, -18), (22, -2), (44, -5), (58, -14), (66, -4), (84, -16)], ear=[(0, 0), (3, -30), (56, -24), (74, 6), (84, 0)], tp=[(0, -3), (4, 20), (12, -24), (56, -20), (72, 4), (84, -3)], br=[(0, .006), (12, -.008), (24, .02), (32, -.006), (40, .02), (48, -.006), (58, .016), (84, .006)], sc=[(0, 0), (15, .05), (54, .045), (70, 0)])
    c.step(0, 2, 8, -.02, .05, .10).step(1, 1.5, 9, .07, -.05, .08).step(0, 11, 15, .08, .05, .04).step(3, 6, 12, -.02, -.03, .05).step(2, 9, 14, .03, .04, .05).step(1, 56, 62, 0, 0, .06).step(0, 61, 67, 0, 0, .06).step(3, 68, 74, 0, 0, .04).step(2, 72, 78, 0, 0, .04); c.ground = True; C['Stagger'] = c
    # Death: rears from the blow, tries to stand, forelegs go, tips onto its left side, head last
    c = Clip(100, z=[(0, -.035), (4, .02), (12, -.06), (20, -.03), (31, -.20), (36, -.22), (46, -.50), (49, -.60), (100, -.61)], P=[(0, .5), (4, -14), (12, 5), (20, -2), (31, 15), (38, 9), (48, 0), (100, 0)], F=[(0, 5), (4, 16), (12, 8), (31, 14), (48, 6), (56, 14), (74, 11), (100, 10)], y=[(0, 0), (4, .07), (14, .02), (31, -.03), (100, -.02)], x=[(0, 0), (4, .03), (12, -.04), (20, -.01), (31, .02), (47, .24), (52, .25), (100, .25)], R=[(0, 0), (4, 8), (12, -8), (20, 3), (31, 8), (36, 16), (46, 76), (48.5, 88), (52, 82), (57, 85), (100, 85)], T=[(0, 0), (31, 6), (44, -14), (52, 4), (100, 0)], Y=[(0, 0), (31, 4), (48, 9), (100, 9)],
             n1=[(0, -8), (4, -32), (12, 6), (20, -12), (31, 10), (42, -6), (52, 6), (62, 4), (100, 6)], n2=[(0, -6), (4, -28), (12, 6), (20, -10), (31, 12), (42, -8), (52, 6), (100, 6)], ny=[(0, 0), (4, 14), (12, -10), (22, 6), (31, 0), (44, -26), (52, -14), (100, -12)], hp=[(0, 14), (4, -28), (12, 28), (20, -4), (31, 36), (42, 6), (53, 16), (60, 13), (100, 14)], hr=[(0, 0), (4, 14), (12, -14), (22, 8), (31, 0), (42, 22), (52, 74), (56, 68), (62, 72), (100, 72)], jaw=[(0, -16), (4, 14), (12, -14), (20, 8), (31, -10), (48, 6), (53, -6), (62, 3), (78, 5), (100, -2)], ear=[(0, 0), (4, -28), (48, -30), (70, -8), (100, -14)], tp=[(0, -3), (4, 24), (14, -14), (31, -10), (46, 12), (54, -12), (100, -12)], ty=[(0, 0), (31, 0), (46, 14), (54, -4), (100, -6)], br=[(0, .006), (31, -.004), (50, -.012), (60, .014), (72, -.010), (82, .006), (94, -.013), (100, -.013)], stiff=[(0, 1)])
    c.step(0, 2, 9, -.03, .05, .12).step(1, 2.5, 13, .05, -.05, .07).step(3, 12, 17, -.03, -.02, .05).step(0, 17, 22, .08, .05, .05)
    lay = [(33, 0), (47, 1), (100, 1)]
    for i, (x, y, z, m, t) in enumerate(((-.26, -.14, .10, 62, 45), (-.44, .02, .27, 48, 40), (-.34, -.04, .08, 25, 40), (-.46, .10, .24, 20, 35))):
        s0 = 30 + i % 2 * 1.5 + (i > 1) * 3; k = c.k[i]; e = lambda q: k[q][-1][1]; low = .035 if i % 2 == 0 else .13
        c.key(i, x=[(s0, e('x')), (41, x * .35), (47, x * .85), (52, x), (56, x * .97), (100, x * .97)], y=[(s0, e('y')), (52, y), (100, y)], z=[(s0, 0), (42, z * .55), (47, z * .9), (52, low), (55, low + .02), (60, low), (100, low)], m=[(s0, 0), (40, m), (54, m * .7), (100, m * .75)], t=[(s0, 0), (42, t), (58, t * .8), (100, t * .9)], lay=lay)
    c.ground = True; C['Death'] = c
    return C


def anim(only=''):
    global GV, GW, DOWN
    z = np.load(TMP + '/rig.npz'); V, W = z['V'], z['W']; nf = int(sum(c[0] for c in COUNTS.values())); toes = {f: (W[:nf, IX[('foretoes.' if f[0] == 'F' else 'hindtoes.') + SIDE[f[1]]]] > .9) for f in FEET}
    Q, p = Solver().pose(BASE, [dict(x=HOME[f][0], y=HOME[f][1], z=0, m=0, t=0) for f in FEET])                                                # calibrate the pads to the floor
    for f in FEET: DOWN[f] -= lbs(V[:nf][toes[f]], W[:nf][toes[f]], Q, p)[:, 2].min()
    r = np.random.default_rng(0); notoe = np.flatnonzero(~np.any(list(toes.values()), 0)); g = notoe[r.permutation(len(notoe))[:1500]]; GV, GW = V[g], W[g]; out = {}; meta = {}; keep = TMP + '/clips.npz'
    if only and os.path.exists(keep): out = dict(np.load(keep)); meta = json.load(open(TMP + '/clips.json'))
    for n, c in clips().items():
        if only and n not in only.split(','): continue
        c.solve(); pad = []; lowest = (9, 0)
        for i, f in enumerate(FEET):
            it = IX[('foretoes.' if f[0] == 'F' else 'hindtoes.') + SIDE[f[1]]]; q0 = Q[it].T @ (D(HOME[f][0], HOME[f][1], 0) - p[it]); w = np.array([c.p[k][it] + c.Q[k][it] @ q0 for k in range(c.T + 1)]); w[:, 1] -= c.g + c.v * np.arange(c.T + 1) / FPS; on = np.array([k[i]['z'] < 1e-6 for k in c.ft]); both = on[1:] & on[:-1]
            if both.any(): pad.append(np.linalg.norm(np.diff(w, axis=0)[both], axis=1).max())
        for k in range(0, c.T + 1, 4): lowest = min(lowest, (round(float(lbs(GV, GW, c.Q[k], c.p[k])[:, 2].min()) * 100, 1), k))
        dA = np.array([np.degrees(np.arccos(np.clip((np.einsum('bji,bji->b', c.Q[k], c.Q[k + 1]) - 1) / 2, -1, 1))) for k in range(c.T)]); dq = dA.max(); wh = [(NAME[b], int(dA[:, b].argmax()), int(dA[:, b].max())) for b in np.argsort(-dA.max(0))[:4]]; loop = np.abs(c.p[0] - c.p[-1]).max(); m = dict(frames=c.T, loop=c.loop, speed=c.v, slip=max(pad) if pad else 0, short=max([b[1] for b in c.bad], default=0), hits=[]); wd = lambda b: np.array([c.p[k][IX[b]] + c.Q[k][IX[b]] @ (TIP[IX[b]] - HEAD[IX[b]]) for k in range(c.T + 1)]) - np.outer(c.g, D(0, 1, 0))
        for what, b, a, e in c.strike:                                                     # hit window = frames in which the striking point moves faster than 45% of its peak
            w = wd(b); sp = np.r_[0, np.linalg.norm(np.diff(w, axis=0), axis=1)] * FPS; pk = a + int(sp[a:e + 1].argmax()); i = j = pk; th = .45 * sp[pk]
            while i - 1 >= a and sp[i - 1] > th: i -= 1
            while j + 1 <= e and sp[j + 1] > th: j += 1
            m['hits'].append(dict(part=what, window=[round((i - 1) / FPS, 3), round(j / FPS, 3)], peak_speed=round(float(sp[pk]), 1), forward=round(float(-w[i:j + 1, 1].min()), 2), back=round(float(w[i:j + 1, 1].max()), 2), side=round(float(np.abs(w[i:j + 1, 0]).max()), 2), z=[round(float(x), 2) for x in (w[i:j + 1, 2].min(), w[i:j + 1, 2].max())]))
        m['zone'] = c.zone; m['root'] = [round(float(x), 4) for x in c.g] if np.ptp(c.g) > 1e-6 else None; meta[n] = m; out[n + '_Q'], out[n + '_p'] = c.Q, c.p
        print(f"{n:17s} {c.T / FPS:.2f}s slip {m['slip'] * 1000:.2f}mm short {c.bad[:9]} lowest(cm,f) {lowest} maxturn {wh} loopgap {loop * 1000 if c.loop else 0:.2f}mm", [(h['part'], h['window'], h['peak_speed'], h['forward'], h['back']) for h in m['hits']], flush=True)
    np.savez(keep, **out); json.dump(meta, open(TMP + '/clips.json', 'w'))


# ---------------------------------------------------------------- looking at it
def fur_material(name='Vesk_Fur', path=None):
    import bpy
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N['Principled BSDF']; i = N.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(path or DST + '/T_Vesk_Fur.png', check_existing=True); c = N.new('ShaderNodeMath'); c.operation = 'GREATER_THAN'; c.inputs[1].default_value = .35; L.new(i.outputs[1], c.inputs[0]); L.new(c.outputs[0], b.inputs['Alpha']); L.new(i.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .62; return m


def body_material():
    import bpy
    m = game_material('Vesk', {k: f'{OUT}/Vesk_{f}.png' for k, f in MAPS}, EMI)
    for n in m.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and 'BaseColor' in n.image.filepath: n.image = bpy.data.images.load(DST + '/T_Vesk_BaseColor.png')
    return m


def mesh_object(V, z, mats, name='Vesk'):
    o = uv_object(name, V, z['F'], z['UV'].reshape(-1, 2))
    for m in mats: o.data.materials.append(m)
    k = np.zeros(len(z['F']), np.int32); k[int(z['nf']):] = 1; o.data.polygons.foreach_set('material_index', k); return o


def sheet(spec, path, az='-60', w='1500', cols='6'):
    """Every requested frame is a posed copy in one scene, so a whole sheet is a single render."""
    import bpy
    reset(); z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz') if spec != 'bind' else None; jobs = [(None, 0)] if spec == 'bind' else [(s.split(':')[0], int(f)) for s in spec.split('/') for f in s.split(':')[1].split(',')]; M = [body_material(), fur_material()]; a = np.radians(float(az)); cols = min(int(cols), len(jobs)); rows = -(-len(jobs) // cols); rgt = D(np.cos(a), np.sin(a), 0); vw = D(-np.sin(a), np.cos(a), 0); sx, sy = 1.75, 1.45
    for i, (n, f) in enumerate(jobs):
        V = z['V'] if n is None else lbs(z['V'], z['W'], cl[n + '_Q'][f], cl[n + '_p'][f]); r, c = divmod(i, cols); off = rgt * ((c - (cols - 1) / 2) * sx); up = D(0, 0, -r * sy); mesh_object(V + off + up, z, M); g = add_mesh('g', np.array([rgt * x * .84 + vw * y * .5 + off + up for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), np.array([[0, 1, 2], [0, 2, 3]])); g.data.materials.append(material('fl', clay=True))
    ctr = D(0, 0, .45 - (rows - 1) * sy / 2); cam = camera(ctr - vw * 12 + D(0, 0, 1.2), ctr, 50); cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(cols * sx, rows * sy * 1.0 * 1); cam.data.clip_end = 50; world((.55, .62, .72), (.22, .2, .2), 1.1); l = light('SUN', ctr - vw * 5 + rgt * -3 + D(0, 0, 6), ctr, 3.2, (1, .95, .9), .2)
    W_ = int(w); render(path, W_, int(W_ * rows * sy / (cols * sx)), 10)
# ---------------------------------------------------------------- export
YUP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)                                   # Blender (x, y, z) -> (x, z, -y): the hound faces +Z in Unity
def rest_rolls(eb):
    from mathutils import Vector
    for n in NAME: eb[n].align_roll(Vector(YUP @ (D(0, 0, 1) if abs(unit(TIP[IX[n]] - HEAD[IX[n]])[2]) < .8 else D(0, 1, 0))))


def export():
    import bpy
    from mathutils import Matrix, Vector
    reset(); S = bpy.context.scene; S.render.fps = FPS; S.unit_settings.system = 'METRIC'; z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz'); meta = json.load(open(TMP + '/clips.json')); names = list(clips()); turn = Matrix.Rotation(np.pi / 2, 4, 'X')
    a = bpy.data.armatures.new('VeskRig'); arm = bpy.data.objects.new('VeskRig', a); S.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for i, n in enumerate(NAME): e = a.edit_bones.new(n); e.head, e.tail = Vector(YUP @ HEAD[i]), Vector(YUP @ TIP[i]); e.parent = a.edit_bones[NAME[PAR[i]]] if PAR[i] >= 0 else None; e.use_connect = False
    rest_rolls(a.edit_bones); bpy.ops.object.mode_set(mode='OBJECT'); mats = [bpy.data.materials.new('M_Vesk_Body'), bpy.data.materials.new('M_Vesk_Fur')]
    o = mesh_object(z['V'] @ YUP.T, z, mats); m = o.data; nb = len(z['V']) - len(z['FN']); vn = np.array([v.normal for v in m.vertices]); vn[nb:] = z['FN'] @ YUP.T; m.normals_split_custom_set_from_vertices(vn.tolist())
    for i, n in enumerate(NAME):
        g = o.vertex_groups.new(name=n)
        for w in np.unique(z['W'][:, i].round(4)):
            if w > 0: g.add(np.flatnonzero(z['W'][:, i].round(4) == w).tolist(), float(w), 'REPLACE')
    o.parent = arm; o.modifiers.new('rig', 'ARMATURE').object = arm; arm.matrix_world = turn                                      # +90 about X here cancels the axis conversion: every node leaves with zero rotation
    B0 = np.array([a.bones[n].matrix_local for n in NAME]); C4 = np.eye(4); C4[:3, :3] = YUP; Z0 = np.linalg.inv(C4) @ B0; ad = arm.animation_data_create(); t0 = 1
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    for n in names:
        Q, p = cl[n + '_Q'], cl[n + '_p']; T = len(Q); M = np.tile(np.eye(4), (T, NB, 1, 1)); M[:, :, :3, :3] = Q; M[:, :, :3, 3] = p - np.einsum('tbij,bj->tbi', Q, HEAD); M = M @ Z0[None]; act = bpy.data.actions.new(n); act.use_fake_user = True; ad.action = act
        for i, b in enumerate(NAME):
            j = PAR[i]; loc = np.linalg.inv(np.linalg.inv(Z0[j]) @ Z0[i])[None] @ np.linalg.inv(M[:, j]) @ M[:, i] if j >= 0 else np.linalg.inv(Z0[i])[None] @ M[:, i]; q = np.array([Matrix(x[:3, :3]).to_quaternion() for x in loc])
            for k in range(1, T): q[k] *= np.sign(q[k] @ q[k - 1]) or 1
            for path, val in (('location', loc[:, :3, 3]), ('rotation_quaternion', q)):
                for c in range(val.shape[1]): f = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=c, group_name=b); f.keyframe_points.add(T); f.keyframe_points.foreach_set('co', np.stack([np.arange(T, dtype=float), val[:, c]], 1).ravel()); f.keyframe_points.foreach_set('interpolation', [1] * T); f.update()
        slot = ad.action_slot; ad.action = None; tr = ad.nla_tracks.new(); tr.name = n; st = tr.strips.new(n, t0, act); st.name = n
        if slot: st.action_slot = slot
        t0 += T + 10
    S.frame_start, S.frame_end = 1, t0; os.makedirs(DST, exist_ok=True)
    for x in S.objects: x.select_set(x in (arm, o))
    bpy.ops.export_scene.fbx(filepath=DST + '/Vesk.fbx', use_selection=True, object_types={'MESH', 'ARMATURE'}, axis_forward='-Z', axis_up='Y', global_scale=1, apply_scale_options='FBX_SCALE_ALL', bake_space_transform=False, mesh_smooth_type='OFF', use_tspace=False, add_leaf_bones=False, use_armature_deform_only=True, bake_anim=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0, path_mode='STRIP')
    out = {}
    for n in names:
        m = meta[n]; c = dict(length=round(m['frames'] / FPS, 3), loop=m['loop'], hits=[h['window'] for h in m['hits']])
        if m['zone']: far = max(h['back'] if m['zone'] == 'radial' else h['forward'] for h in m['hits']); c.update(zone=m['zone'], range=round(far, 2), hit_details=[{k: h[k] for k in ('part', 'peak_speed', 'forward', 'back', 'side', 'z')} for h in m['hits']])
        if m['speed']: c['ground_speed'] = m['speed']
        if m['root']: r = m['root']; c['root_motion_forward'] = dict(total=r[-1], fps=FPS, metres=r)
        out[n] = c
    note = dict(units='seconds and metres; range is measured from the origin at the start of the clip', hits='a hit window is the span in which the striking point moves faster than 45% of its peak speed, measured on the exported keys', root_motion_forward='clips are in place: move the monster forward by this curve (one value per frame) and planted paws stay put', ground_speed='move at exactly this speed (scale the clip speed with it) and planted paws stay put')
    json.dump(dict(notes=note, fps=FPS, clips=out), open(DST + '/README_timings.json', 'w'), indent=1)
    info = dict(id='vesk', name='Vesk, the Shardling Hound', level=2, height_m=.9, note='All numbers under stats, speeds and attacks.damage are untested starting points, not balanced values.', personality='Patient and loyal. It stares, circles, and never barks.', backstory='A Bureau tracking dog left behind when its handler died in the first Gate. It still wears the collar and still guards the spot.', weapon='Mask-fangs and shard-claws', routine='Walks the same circle around an old pack, then lies down beside it.', fight='Circles, delayed lunge (it waits longer than expected), bite into a shoulder check, tail-shard flick.',
                stats=dict(untested=True, maxHealth=170, posture=55, defense=6, attributes=dict(strength=7, agility=11, vitality=6, intelligence=2, perception=12), aggroRadius=9, leashRadius=22, xp=45), speeds=dict(untested=True, wander=meta['Wander']['speed'], chase=meta['Chase']['speed'], turnDegPerSec=260),
                attacks=[dict(clip='Attack_Lunge', damage=26, postureDamage=22, cooldown=4.5, untested=True), dict(clip='Attack_Bite', damage=[14, 18], postureDamage=[8, 20], cooldown=2.6, untested=True), dict(clip='Attack_TailFlick', damage=16, postureDamage=10, cooldown=3.2, use='player behind', untested=True)],
                loot=[dict(id='hounds_fang', name="Hound's Fang", type='dagger', effect='bleed'), dict(id='handlers_tag', name="Handler's Tag", type='story', effect='+1 Perception')], materials=dict(M_Vesk_Body=['T_Vesk_BaseColor', 'T_Vesk_Normal', 'T_Vesk_MetallicSmoothness', 'T_Vesk_Emission', 'T_Vesk_AO'], M_Vesk_Fur=['T_Vesk_Fur'], fur='alpha test at 0.35, render both faces, smoothness about 0.35', emission_strength=EMI))
    json.dump(info, open(DST + '/Vesk.json', 'w'), indent=1); print('  written', DST, round(os.path.getsize(DST + '/Vesk.fbx') / 1e6, 2), 'MB')


def load_fbx():
    import bpy
    reset(); bpy.context.scene.render.fps = FPS; bpy.ops.import_scene.fbx(filepath=DST + '/Vesk.fbx'); arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); o = next(o for o in bpy.data.objects if o.type == 'MESH'); return arm, o


def play(arm, name):
    import bpy
    act = next(a for a in bpy.data.actions if a.name.split('|')[-1] == name or f'|{name}' in a.name); ad = arm.animation_data or arm.animation_data_create()
    for t in ad.nla_tracks: t.mute = True
    ad.action = act
    if act.slots: ad.action_slot = act.slots[0]
    return act


def verify():
    import bpy
    arm, o = load_fbx(); m = o.data; z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz'); tris = sum(len(p.vertices) - 2 for p in m.polygons); inf = max(sum(g.weight > 1e-4 for g in v.groups) for v in m.vertices); tot = [sum(g.weight for g in v.groups) for v in m.vertices]
    print('  tris', tris, 'verts', len(m.vertices), 'bones', len(arm.data.bones), 'materials', [x.name for x in m.materials], 'max influences', inf, 'weight sums', round(min(tot), 3), round(max(tot), 3)); print('  nodes', [(x.name, [round(np.degrees(r), 2) for r in x.matrix_world.to_euler()], [round(s, 4) for s in x.matrix_world.to_scale()]) for x in (arm, o)], '(90 about X is the importer going back to Z up)')
    raw = open(DST + '/Vesk.fbx', 'rb').read(); import re; print('  takes in file', sorted(set(x.decode() for x in re.findall(rb'([A-Za-z_|0-9]+)\x00\x01AnimStack', raw))))
    for n in clips():
        act = play(arm, n); f0, f1 = act.frame_range; err = 0; low = 9; T = len(cl[n + '_Q']) - 1
        for k in sorted({0, T // 3, T // 2, T}):
            bpy.context.scene.frame_set(int(round(f0)) + k); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); P = np.empty(len(m.vertices) * 3, F32); e.data.vertices.foreach_get('co', P); M = np.array(e.matrix_world); P = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; R = lbs(z['V'], z['W'], cl[n + '_Q'][k], cl[n + '_p'][k]); err = max(err, np.linalg.norm(P - R, axis=1).max()); low = min(low, P[:int(sum(c[0] for c in COUNTS.values())), 2].min())
            if n == 'Idle' and k == 0: hd = np.array(arm.matrix_world @ arm.pose.bones['head'].tail); print('  muzzle at', hd.round(2), 'faces -Y in Blender = +Z in Unity:', bool(hd[1] < -.6))
        print(f'  {n:17s} {(f1 - f0) / FPS:.3f}s  max vertex error against the solver {err * 1000:.2f}mm  lowest vertex {low * 100:.1f}cm')


# ---------------------------------------------------------------- previews, rendered from the exported FBX
MOVIE = [('Idle', 0, 75), ('Wander', 0, 80), ('Alert', 0, 30), ('Attack_Lunge', 0, 104), ('Attack_Bite', 0, 74), ('Death', 0, 95)]
def stage(arm, o):
    import bpy
    o.data.materials.clear(); o.data.materials.append(body_material()); o.data.materials.append(fur_material()); world((.42, .50, .62), (.10, .09, .09), .75); fl = material('floor', clay=True); g = add_mesh('floor', np.array([[-30, -30, 0], [30, -30, 0], [30, 30, 0], [-30, 30, 0]], float), np.array([[0, 1, 2], [0, 2, 3]])); m = bpy.data.materials.new('fl'); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; v = N.new('ShaderNodeTexVoronoi'); v.feature = 'DISTANCE_TO_EDGE'; v.inputs['Scale'].default_value = 1.7; c = N.new('ShaderNodeTexCoord'); L.new(c.outputs['Object'], v.inputs['Vector']); r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (.02, .022, .026, 1); r.color_ramp.elements[1].color = (.13, .14, .16, 1); r.color_ramp.elements[1].position = .06; L.new(v.outputs[0], r.inputs[0]); L.new(r.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .55; g.data.materials.append(m)


def movie(a='0', b='9999'):
    """Renders frames a..b of the reel; finished frames are skipped, so it can be run in pieces."""
    import bpy
    d = TMP + '/reel'; os.makedirs(d, exist_ok=True); arm, o = load_fbx(); stage(arm, o); S = bpy.context.scene; meta = json.load(open(TMP + '/clips.json')); cam = camera((0, -1, 1), (0, 0, 0), 42); rig = [(light('AREA', (-2.4, -2.6, 2.6), (0, 0, .5), 190, (1, .93, .86), 1.2), D(-2.4, -2.6, 2.6)), (light('AREA', (2.2, 2.0, 2.4), (0, 0, .6), 260, (.62, .8, 1), .9), D(2.2, 2.0, 2.4)), (light('AREA', (-1.5, 2.6, 1.6), (0, 0, .5), 90, (.75, .85, 1), .9), D(-1.5, 2.6, 1.6))]
    S.render.use_persistent_data = True; S.cycles.transparent_max_bounces = 6; S.cycles.max_bounces = 2; from mathutils import Vector; i = 0; t1 = time.time(); cur = None; ty = 0
    S.render.resolution_x, S.render.resolution_y = 800, 450; S.cycles.samples = 8; S.cycles.use_denoising = True; S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.render.image_settings.file_format = 'PNG'
    for n, f0, f1 in MOVIE:
        T = meta[n]['frames']; root = meta[n]['root']; v = meta[n]['speed']
        for f in range(f0, f1):
            i += 1; path = f'{d}/{i:04d}.png'
            if not int(a) <= i <= int(b) or os.path.exists(path): continue
            if time.time() - t1 > 265: return print('  stopped at', i)
            if cur != n: act = play(arm, n); cur = n
            g = (root[f] if root else 0) + v * f / FPS; S.frame_set(int(round(act.frame_range[0])) + (f % T if meta[n]['loop'] else f)); arm.location = (0, -g, 0); follow = g if v else np.interp(f, np.arange(T + 1), np.convolve(np.pad(root, 9, 'edge'), np.ones(19) / 19, 'valid')) if root else 0; az = np.radians({'Idle': -38, 'Wander': -62, 'Alert': -38, 'Attack_Lunge': -58, 'Attack_Bite': -52, 'Death': -128}[n] + (f - f0) * .10); c = D(0, -follow - .06, .43 if n != 'Death' else .36); r = 3.3 if n in ('Attack_Lunge', 'Attack_Bite') else 2.9; loc = c + D(np.sin(az) * r, -np.cos(az) * r, .42 if n != 'Death' else .75); cam.location = loc; cam.rotation_euler = (Vector(c) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
            for l, off in rig: l.location = off * D(np.sign(-off[0] * np.sin(az)) if False else 1, 1, 1) + D(0, -follow, 0)
            S.render.filepath = path; bpy.ops.render.render(write_still=True)
    print('  reel complete', i)


def encode():
    import subprocess
    lab = []; t = 0
    for n, a, b in MOVIE: lab.append(f"drawtext=text='{n}':x=20:y=h-38:fontsize=22:fontcolor=white@0.8:enable='between(n,{t},{t + b - a - 1})'"); t += b - a
    base = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', TMP + '/reel/%04d.png']; end = ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', RENDERS + '/Vesk_moves.mp4']
    if subprocess.run(base + ['-vf', ','.join(lab)] + end).returncode: print('  no drawtext, plain video'); subprocess.run(base + end, check=True)


def still():
    """Vesk_game.png again: same camera, light and floor as the first one, with fur."""
    import bpy
    lookdev(['floor']); z = np.load(TMP + '/rig.npz'); mesh_object(z['V'], z, [body_material(), fur_material()]); loc, tgt, lens, fs, (w, h) = CAMS['hero']; camera(loc, tgt, lens, fs); render(TMP + '/r_game.png', w, h, 48); grade(TMP + '/r_game.png', TMP + '/game.png', fog=.6); import shutil; shutil.copy(TMP + '/game.png', RENDERS + '/Vesk_game.png')



if __name__ == '__main__':
    t0 = time.time(); cmd, a = sys.argv[1], sys.argv[2:]; os.makedirs(TMP, exist_ok=True); globals()[cmd](*a); print(cmd, round(time.time() - t0, 1), 's')
