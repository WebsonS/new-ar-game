"""Cinderjaw Whelp: skeleton, skin weights, animation clips, FBX export, checks. Same pipeline as hound_rig.py.
  whelp_rig.py build | anim [Clip,..] | export | verify | sheet Clip:f,f../Clip:f.. out.png [azimuth] [width] [cols]
Caches in $WHELP_TMP (/tmp/wh): rig.npz, clips.npz. Maths in Blender space (Z up, faces -Y, metres); the FBX is written Y up."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from whelp import *
import hound_rig as hr
from hound_rig import D, unit, FPS, Rx, Ry, Rz, E, frame, between, lbs, curve, sines, smooth_weights, top4, YUP, gait
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); DST = os.path.join(HERE, '../../Assets/_Project/Art/Whelp'); f8 = lambda v: np.asarray(v, float); UPV = D(0, 0, -GROUND); G_ = lambda v: f8(v) + UPV
COUNTS = dict(body=(1673, 3300), head=(1065, 2150), plates=(596, 1250), ridge=(517, 1100), eyes=(44, 80), teeth=(374, 620), tongue=(47, 90), claws=(270, 460), wings=(450, 900), membrane=(948, 960))   # vertices, tris in Whelp.fbx (tris checked in total)
SIDE = {-1: 'R', 1: 'L'}; HRT = f8(HR); hp_ = lambda *v: G_(f8(HO) + HRT @ D(*v) * HS); jp_ = lambda *v: G_(f8(JO) + f8(JR) @ D(*v) * JS)

# ---------------------------------------------------------------- skeleton (the right hand is unrolled from its rock, see flatten)
PALM = {('F', 1): G_((.236, -.248, .020)), ('F', -1): G_((-.212, -.345, .127)), ('H', 1): G_(HIND[1][3]) - D(0, 0, .004), ('H', -1): G_(HIND[-1][3]) - D(0, 0, .004)}
TOEDIR = {('F', 1): unit((.45, -1, 0)), ('F', -1): unit((-.25, -1, 0)), ('H', 1): unit((.35, -1, 0)), ('H', -1): unit((-.35, -1, 0))}; BALL = {f: PALM[f] + TOEDIR[f] * .02 for f in PALM}
S_ = [D(0, .14, .365), D(0, .06, .382), D(0, -.02, .392), D(0, -.125, .405), D(-.012, -.25, .44), D(-.040, -.335, .50)]; S_ = [G_(p) for p in S_]; TL = [G_(p) for p in TAIL]
BONES = [('root', None, D(0, 0, 0), D(0, -.2, 0)), ('pelvis', 'root', S_[0], TL[0]), ('spine1', 'pelvis', S_[0], S_[1]), ('spine2', 'spine1', S_[1], S_[2]), ('spine3', 'spine2', S_[2], S_[3]), ('neck1', 'spine3', S_[3], S_[4]), ('neck2', 'neck1', S_[4], S_[5]), ('head', 'neck2', S_[5], hp_(0, -2.0, -.2)), ('jaw', 'head', G_(JO), jp_(0, -2.1, -.05)), ('pouch', 'head', hp_(0, -.45, -.75), hp_(0, -.55, -1.75))]
BONES += [(f'tail{i + 1}', f'tail{i}' if i else 'pelvis', TL[i], TL[i + 1 if i < 4 else 6]) for i in range(5)]
for s in (1, -1):
    n = '.' + SIDE[s]; S, El, C = [G_(p) for p in FORE[s]]; P, K_, O, _ = [G_(p) for p in HIND[s]]; w = {k: G_(v) for k, v in WING[s].items() if k != 'tips'}; tips = [G_(t) for t in WING[s]['tips']]
    BONES += [('scapula' + n, 'spine3', G_((s * .035, -.09, .40)), S), ('upperarm' + n, 'scapula' + n, S, El), ('forearm' + n, 'upperarm' + n, El, C), ('hand' + n, 'forearm' + n, C, BALL['F', s]), ('fingers' + n, 'hand' + n, BALL['F', s], BALL['F', s] + TOEDIR['F', s] * .07),
              ('thigh' + n, 'pelvis', P, K_), ('shin' + n, 'thigh' + n, K_, O), ('foot' + n, 'shin' + n, O, BALL['H', s]), ('toes' + n, 'foot' + n, BALL['H', s], BALL['H', s] + TOEDIR['H', s] * .07),
              ('wingarm' + n, 'spine3', w['root'], w['elbow']), ('wingfore' + n, 'wingarm' + n, w['elbow'], w['wrist']), ('wingtipA' + n, 'wingfore' + n, w['wrist'], (tips[0] + tips[1]) / 2), ('wingtipB' + n, 'wingfore' + n, w['wrist'], (tips[2] + tips[3]) / 2)]
NAME = [b[0] for b in BONES]; IX = {n: i for i, n in enumerate(NAME)}; PAR = [IX[b[1]] if b[1] else -1 for b in BONES]; HEAD = np.array([b[2] for b in BONES]); TIP = np.array([b[3] for b in BONES]); NB = len(BONES); assert NB <= 45
for k, v in dict(NAME=NAME, IX=IX, PAR=PAR, HEAD=HEAD, TIP=TIP, NB=NB).items(): setattr(hr, k, v)                            # the borrowed helpers read these
seg = hr.seg; hq = lambda V: (V - UPV - f8(HO)) @ HRT / HS


def flatten(V):
    """The right hand was sculpted around a rock: carry each finger from its curled centre line to a flat one, so it can stand on the floor."""
    g = digits(GRIP, (-.10, -1, 0), 1.0, True); t = digits(PALM['F', -1] - UPV, TOEDIR['F', -1], 1.0, False); u = np.linspace(0, 1, 60); dd, pp = [], []; V = V.copy(); m = np.flatnonzero((V[:, 0] < -.10) & (V[:, 1] < -.24) & (V[:, 2] < .20)); v = V[m]
    res = lambda P, C: spline(np.vstack([np.vstack(P)[:5], np.vstack(C)]), 20)[(u * 160).astype(int)].astype(float) + UPV
    for i in range(5):
        a, b = res(g[0][i][0], g[1][i]), res(t[0][i][0], t[1][i]); pl = unit(np.cross(a[30] - a[0], a[-1] - a[0])); Ta, Tb = np.gradient(a, axis=0), np.gradient(b, axis=0); sb = np.cross(D(0, 0, 1), unit(b[30] - b[0])); sb = sb * np.sign(sb @ pl)
        d, k = cKDTree(a).query(v); fr = lambda T, x: np.stack([T / np.linalg.norm(T, axis=1)[:, None], np.tile(x, (len(T), 1)), np.cross(T / np.linalg.norm(T, axis=1)[:, None], x)], 2); A_, B_ = fr(Ta, pl), fr(Tb, sb); R = np.einsum('kij,klj->kil', B_, A_)
        pp.append(b[k] + np.einsum('kij,kj->ki', R[k], v - a[k])); dd.append(d)
    w = np.exp(-((np.array(dd) - np.min(dd, 0)) / .005) ** 2); w /= w.sum(0); q = (np.array(pp) * w[..., None]).sum(0); k = sstep(.050, .032, np.min(dd, 0))[:, None]; V[m] = v + (q - v) * k; return V


POUCH = [[jp_(0, -1.55, -.52), jp_(0, -1.05, -.72), hp_(0, -.35, -1.42), G_((-.026, -.300, .335)), G_((-.004, -.225, .315))], [.034, .066, .084, .072, .040]]
def flesh_weights(V, F, nb):
    """Body and head together: hard labels, then diffusion over the surface. nb = vertices of the body mesh."""
    rad, dd = [], []; B = lambda n: (HEAD[IX[n]], TIP[IX[n]]); q = hq(V)
    def put(n, d): rad.append(IX[n]); dd.append(d)
    dz = D(0, 0, -.07)
    for n, a, b, r in (('pelvis', D(0, .17, .30), D(0, .25, .30), .10), ('spine1', D(0, .06, .29), D(0, .13, .29), .125), ('spine2', D(0, -.01, .29), D(0, .05, .29), .13), ('spine3', D(0, -.15, .31), D(0, -.03, .31), .13), ('neck1', *B('neck1'), .085), ('neck2', *B('neck2'), .08)): put(n, seg(V, a, b) / r + 9 * (V[:, 2] < .125))
    for i in range(1, 6): put(f'tail{i}', seg(V, *B(f'tail{i}')) / (.075, .058, .048, .038, .034)[i - 1] + (.25 if i == 1 else 0))
    for s in (-1, 1):
        n = '.' + SIDE[s]; far = 9 * (V[:, 0] * s < .0)
        for b, r in (('scapula', .058), ('upperarm', .052), ('forearm', .036), ('hand', .032), ('fingers', .036), ('thigh', .072), ('shin', .042), ('foot', .032), ('toes', .036)): put(b + n, seg(V, *B(b + n)) / r + far)
    d = np.array(dd); lab = np.array(rad)[d.argmin(0)]; ang = np.degrees(np.arctan2(-(q[:, 2] + .34), -(q[:, 1] + .02))); h = np.arange(len(V)) >= nb
    neckish = np.isin(lab, [IX['neck1'], IX['neck2'], IX['spine3'], IX['scapula.L'], IX['scapula.R']]) | h; lab[neckish & (q[:, 1] < .40) & (q[:, 2] > -1.0 + .35 * q[:, 1])] = IX['head']; lab[h & (q[:, 1] < -.22) & (ang > 9) & (ang < 88)] = IX['jaw']
    P = [f8(p) for p in POUCH[0]]; r = POUCH[1]; t = np.array([(seg(V, a, b) - (ra + rb) / 2) for a, b, ra, rb in zip(P, P[1:], r, r[1:])]).min(0); po = h & (t < .012) & (V[:, 2] < hp_(0, 0, -1.0)[2]) & (q[:, 2] < -.95) & (q[:, 1] > -1.65); jw = (V - G_(JO)) @ f8(JR) / JS; po &= ~((jw[:, 2] > -.42) & (q[:, 1] < -.5)); lab[po] = IX['pouch']
    W = np.zeros((len(V), NB)); W[np.arange(len(V)), lab] = 1; tb = cKDTree(V[:nb]); dn, j = tb.query(V[nb:]); c = np.flatnonzero(dn < .014); X = np.stack([c + nb, j[c], j[c]], 1); F2 = np.vstack([F, X])                              # stitch the hidden seam
    low = np.max([sstep(.10, .05, seg(V, *B(b + n))) for b in ('forearm', 'hand', 'fingers', 'shin', 'foot', 'toes') for n in ('.L', '.R')], 0) * (V[:, 2] < .25); foot = np.max([sstep(.09, .05, np.linalg.norm(V - BALL[f], axis=1)) for f in BALL], 0); tl = sstep(.30, .38, V[:, 1]); sig = .052 - .030 * np.maximum(low, tl) - .006 * foot - .028 * (h & (q[:, 1] < .0) & ~po & (ang < 40)) - .006 * po
    W = smooth_weights(V, F2, W, sig); dn, j = tb.query(V[nb:], 3); k = sstep(.016, .004, dn[:, 0])[:, None]; w = 1 / (dn + .002) ** 2; W[nb:] = W[nb:] * (1 - k) + k * (W[j] * w[..., None]).sum(1) / w.sum(1)[:, None]; return W, po


def refine_pouch(V, F, UV, size=.027):
    """The game mesh has a dozen vertices under the throat: split its long edges, rounded over the vertex normals, so the pouch can swell and hang."""
    a, b = COUNTS['body'][0], COUNTS['body'][0] + COUNTS['head'][0]; keep = (F[:, 0] < a) | (F[:, 0] >= b); f, uv = F[~keep].tolist(), UV[~keep].tolist(); X = [v for v in V[a:b]]; f = [[i - a for i in t] for t in f]
    def inside(m): q = hq(m[None])[0]; j = (m - G_(JO)) @ f8(JR) / JS; return q[2] < -.95 and -1.75 < q[1] < 1.6 and m[1] < -.20 and not (j[2] > -.42 and q[1] < -.5)
    for _ in range(9):
        P = np.array(X); T = np.array(f); fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); N = np.zeros_like(P); [np.add.at(N, T[:, k], fn) for k in range(3)]; N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12; E_ = {}
        for i, t in enumerate(f):
            for k in range(3): E_.setdefault(tuple(sorted((t[k], t[(k + 1) % 3]))), []).append(i)
        used = set(); n0 = len(f)
        for (i, j), ts in sorted(E_.items(), key=lambda e: -np.linalg.norm(P[e[0][0]] - P[e[0][1]])):
            m = (P[i] + P[j]) / 2
            if np.linalg.norm(P[i] - P[j]) < size: break
            if used & set(ts) or not inside(m): continue
            m = m - .55 * .5 * (N[i] * ((m - P[i]) @ N[i]) + N[j] * ((m - P[j]) @ N[j])); X.append(m); new = len(X) - 1; used |= set(ts)
            for t in ts:
                k = next(k for k in range(3) if {f[t][k], f[t][(k + 1) % 3]} == {i, j}); A_, B_, C_ = (f[t][(k + d) % 3] for d in range(3)); ua, ub, uc = (np.array(uv[t][(k + d) % 3]) for d in range(3)); um = (ua + ub) / 2; f[t], uv[t] = [A_, new, C_], [ua.tolist(), um.tolist(), uc.tolist()]; f.append([new, B_, C_]); uv.append([um.tolist(), ub.tolist(), uc.tolist()])
        if len(f) == n0: break
    d = len(X) - (b - a); G = F.copy(); G[G >= b] += d; i = np.flatnonzero(~keep); lo, hi = i[0], i[-1] + 1; COUNTS['head'] = (len(X), len(f)); return np.vstack([V[:a], X, V[b:]]), np.vstack([G[:lo], np.array(f) + a, G[hi:]]), np.concatenate([UV[:lo], uv, UV[hi:]])


def skin(V, F):
    o = np.cumsum([0] + [c[0] for c in COUNTS.values()]); S = {p: slice(o[i], o[i + 1]) for i, p in enumerate(COUNTS)}; Fp = {p: F[(F[:, 0] >= s.start) & (F[:, 0] < s.stop)] - s.start for p, s in S.items()}; W = np.zeros((len(V), NB)); nb = COUNTS['body'][0]; fl = slice(0, S['head'].stop); W[fl], po = flesh_weights(V[fl], F[F[:, 0] < S['head'].stop], nb)
    def comps(p): v = V[S[p]]; f = Fp[p]; n, l = connected_components(coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(len(v),) * 2), directed=False); return v, l, n
    W[S['eyes'], IX['head']] = 1; W[S['tongue'], IX['jaw']] = 1; v, l, n = comps('plates')
    for i in range(n): W[S['plates'].start + np.flatnonzero(l == i), IX['jaw' if hq(v[l == i].mean(0)[None])[0, 2] < -.8 else 'head']] = 1
    v, l, n = comps('teeth'); tj, th = cKDTree(V[nb:S['head'].stop][W[nb:S['head'].stop, IX['jaw']] > .6]), cKDTree(V[nb:S['head'].stop][W[nb:S['head'].stop, IX['head']] > .6]); low = 0
    for i in range(n):
        m = l == i; a, b = np.sort(tj.query(v[m])[0])[:4].mean(), np.sort(th.query(v[m])[0])[:4].mean(); low += a < b; W[S['teeth'].start + np.flatnonzero(m), IX['jaw' if a < b else 'head']] = 1
    print('  teeth', n, 'lower', low); v, l, n = comps('claws')
    for i in range(n): c = v[l == i].mean(0); W[S['claws'].start + np.flatnonzero(l == i), min((np.linalg.norm(c - BALL[f]), IX[('fingers.' if f[0] == 'F' else 'toes.') + SIDE[f[1]]]) for f in BALL)[1]] = 1
    v, l, n = comps('ridge'); sp = ('spine1', 'spine2', 'spine3', 'neck1', 'neck2', 'pelvis', 'tail1', 'tail2', 'tail3', 'tail4', 'tail5')
    for i in range(n):
        m = np.flatnonzero(l == i); base = v[m] - np.outer((v[m, 2] - .42).clip(0), D(0, .75, 0))
        if len(m) > 200:                                                                 # the fused crest over the shoulders bends a little instead of tearing
            y = base[:, 1]; a, b = sstep(-.10, -.20, y), sstep(-.215, -.30, y); w = np.zeros((len(m), NB)); c = sstep(-.05, .03, y); w[:, IX['spine3']] = (1 - a) * (1 - c); w[:, IX['spine2']] = (1 - a) * c; w[:, IX['neck1']] = a * (1 - b); w[:, IX['neck2']] = a * b; W[S['ridge'].start + m] = w
        else: c = v[m].mean(0); W[S['ridge'].start + m, IX[min((seg(c[None], HEAD[IX[b]], TIP[IX[b]])[0], b) for b in sp)[1]]] = 1
    for p in ('wings', 'membrane'):
        for s in (-1, 1):
            n = '.' + SIDE[s]; m = np.flatnonzero(V[S[p], 0] * s > 0); v = V[S[p]][m]; K = [f8(k) + UPV for k in wing_curves(s)]; dist = np.array([cKDTree(k).query(v)[0] for k in K]); wr, el, ro = (HEAD[IX[b + n]] for b in ('wingtipA', 'wingfore', 'wingarm')); fo = seg(v, el, wr); ar = seg(v, ro, el); hip = cKDTree(f8(spline([A(*WING[s]['elbow']), A(s * .125, .10, .400), A(s * .122, .165, .330)], 24)) + UPV).query(v)[0]
            w = np.zeros((len(m), NB)); e = 1 / (dist + .004) ** 2; hw = 1 / (hip + .004) ** 2 * (p == 'membrane'); fi = np.stack([e[0] + .5 * 0 * e[1], e[1], e[2], e[3]]); a_, b_ = fi[0] + fi[1], fi[2] + fi[3]; bone = np.minimum(fo, ar) if p == 'wings' else 9 + 0 * fo; tot = a_ + b_ + hw
            near = sstep(.005, .045, np.linalg.norm(v - wr, axis=1)) if p == 'wings' else sstep(.0, .035, np.linalg.norm(v - wr, axis=1)); arm = (bone < dist.min(0) * .9) | (np.linalg.norm(v - wr, axis=1) < .012)
            if p == 'wings': near = near * ~arm; a_, b_ = (dist[:2].min(0) <= dist[2:].min(0)).astype(float), (dist[:2].min(0) > dist[2:].min(0)).astype(float); tot = 1; hw = 0 * a_
            w[:, IX['wingtipA' + n]] = near * a_ / tot; w[:, IX['wingtipB' + n]] = near * b_ / tot; w[:, IX['wingarm' + n]] += near * hw / tot; k = sstep(-.018, .018, ar - fo) * sstep(.0, .05, np.linalg.norm(v - el, axis=1) + .03 * (ar > fo)); k = np.where(fo < ar, np.maximum(k, .5), np.minimum(k, .5)); w[:, IX['wingfore' + n]] += (1 - near) * k; w[:, IX['wingarm' + n]] += (1 - near) * (1 - k); W[S[p].start + m] = w
    return top4(W), S, po


def unweld_wings(V, F, UV, W, S):
    """Folded, the fingers were sculpted touching the arm: drop the few triangles that bridge them away from the wrist, so the wing can open."""
    k = W.argmax(1); g = np.zeros(len(NAME), int)
    for i, n in enumerate(NAME): g[i] = 1 if n.startswith(('wingarm', 'wingfore')) else 2 if 'wingtipA' in n else 3 if 'wingtipB' in n else 0
    far = np.min([np.linalg.norm(V - H_('wingtipA' + n), axis=1) for n in ('.L', '.R')], 0) > .034; w = (F[:, 0] >= S['wings'].start) & (F[:, 0] < S['wings'].stop); q = g[k][F]; cut = w & (q.min(1) != q.max(1)) & (far[F].sum(1) >= 2); print('  bridging wing triangles dropped', cut.sum()); return F[~cut], UV[~cut]


PATCH = (((1206, 1570), 72, (66, 124)), ((1422, 945), 42, (-68, 41)), ((1330, 1098), 32, (22, -64)))      # texture pixels: centre, radius, where to copy from
def mend(im, tone=False):
    """The bake missed three spots on the sides of the pouch and filled them with flat rays: copy the skin next to them (for normals only the grain)."""
    from scipy.ndimage import gaussian_filter as blur
    a = np.asarray(im).astype(float); out = a.copy(); yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    for (cx, cy), r, (dx, dy) in PATCH:
        b = (slice(cy - 2 * r, cy + 2 * r), slice(cx - 2 * r, cx + 2 * r)); d = np.hypot(xx[b] - cx, yy[b] - cy); m = sstep(r, r * .82, d)[..., None]; free = (d > r).astype(float); src = a[b[0].start + dy:b[0].stop + dy, b[1].start + dx:b[1].stop + dx]; g = lambda q, k: np.stack([blur(q[..., i], k) for i in range(3)], 2)
        low = g(a[b] * free[..., None], r * .45) / blur(free, r * .45)[..., None].clip(1e-4); out[b] = a[b] * (1 - m) + (low + src - g(src, r * .3) if tone else src) * m
    return Image_(np.clip(out, 0, 255).astype(np.uint8))
def Image_(a):
    from PIL import Image
    return Image.fromarray(a)


def build():
    import bpy
    from PIL import Image
    reset(); bpy.ops.import_scene.fbx(filepath=OUT + '/Whelp.fbx'); o = next(x for x in bpy.data.objects if x.type == 'MESH'); m = o.data; M = np.array(o.matrix_world); V = np.array([v.co for v in m.vertices]) @ M[:3, :3].T + M[:3, 3]; F = np.array([p.vertices[:] for p in m.polygons]); UV = np.array([l.uv for l in m.uv_layers[0].data]).reshape(-1, 3, 2)
    assert len(V) == sum(c[0] for c in COUNTS.values()), len(V); V = flatten(V); V, F, UV = refine_pouch(V, F, UV); W, S, po = skin(V, F); F, UV = unweld_wings(V, F, UV, W, S); pv = np.zeros(len(V), bool); pv[:len(po)] = po; np.savez(TMP + '/rig.npz', V=V, F=F, UV=UV, W=W); print('  tris', len(F), 'bones', NB, 'max influences', (W > 0).sum(1).max(), 'pouch verts', po.sum(), {b: int((W[:, i] > .5).sum()) for b, i in IX.items()})
    os.makedirs(DST, exist_ok=True); src = lambda n: mend(Image.open(f'{OUT}/Whelp_{n}.png').convert('RGB'), n == 'Normal')
    for n in ('BaseColor', 'Normal', 'Emission'): src(n).save(f'{DST}/T_Whelp_{n}.png')
    q = np.asarray(src('ORM')); Image.fromarray(np.dstack([q[..., 2]] * 3 + [255 - q[..., 1]])).save(f'{DST}/T_Whelp_MetallicSmoothness.png'); Image.fromarray(q[..., 0]).save(f'{DST}/T_Whelp_AO.png')


# ---------------------------------------------------------------- pose solver
H_ = lambda n: HEAD[IX[n]]; C0 = H_('spine3').copy(); FEET = [('F', 1), ('F', -1), ('H', 1), ('H', -1)]; HOME = {('F', 1): D(.225, -.275, 0), ('F', -1): D(-.225, -.275, 0), ('H', 1): D(.198, .18, 0), ('H', -1): D(-.198, .18, 0)}; M0 = {'F': unit((0, -.066, -.048)), 'H': unit((0, -.099, -.068))}; BZ = {f: .024 for f in FEET}
BASE = dict(x=0, y=0, z=0, P=0, F=0, Y=0, B=0, R=0, T=0, n1=0, n2=0, ny=0, hp=6, hy=0, hr=0, jaw=12, hf=0, tp=0, tc=0, ty=0, ts=8, br=0, pu=.92, wf=.06, wfR=0, wu=0, wuR=0, fan=0, g=0, stiff=1, sc=0)
TPITCH = (-39, 2, 14, 16, 8); TFLOOR = (.09, .062, .052, .046, .055); FT = unit((0, 1, 0)); ZU = D(0, 0, 1); TREST = [frame(TIP[IX[f'tail{i + 1}']] - H_(f'tail{i + 1}'), ZU).T for i in range(5)]
MUZ = {'head': hp_(0, -1.95, -.30), 'jaw': jp_(0, -1.95, .05)}
hr.BASE = BASE; hr.FEET = FEET; hr.HOME = HOME


class Solver(hr.Solver):
    def pose(s, c, feet, world=0):
        Q = np.tile(np.eye(3), (NB, 1, 1)); p = HEAD.copy(); W = D(0, -world, 0)
        def child(n, q): i = IX[n]; j = PAR[i]; Q[i] = q; p[i] = p[j] + Q[j] @ (HEAD[i] - HEAD[j])
        q = [E(c['P'] + f * c['F'], c['Y'] + f * c['B'], c['R'] + f * c['T']) for f in (-.5, -.2, .15, .5)]; i1, i2, i3, ip = (IX[n] for n in ('spine1', 'spine2', 'spine3', 'pelvis')); Q[ip], Q[i1], Q[i2], Q[i3] = q; p[i3] = C0 + D(c['x'], c['y'], c['z'])
        p[i2] = p[i3] - q[2] @ (HEAD[i3] - HEAD[i2]); p[i1] = p[i2] - q[1] @ (HEAD[i2] - HEAD[i1]); p[ip] = p[i1]; Q[i2] = q[2] * (1 + 1.6 * c['br'])                               # the rib bone swells with the breath
        cp, cy, cr = c['P'] + .5 * c['F'], c['Y'] + .5 * c['B'], c['R'] + .5 * c['T']; k = c['stiff']; a1 = s.spring('n1', (c['n1'] + .6 * cp, .45 * c['ny'] + cy, .8 * cr), 36 * k, .62).copy(); a2 = s.spring('n2', (c['n2'] + .3 * cp, .8 * c['ny'] + cy, .5 * cr), 32 * k, .56).copy(); a3 = s.spring('hd', (c['hp'] + .1 * cp, c['ny'] + c['hy'] + cy, c['hr'] + .25 * cr), 30 * k, .5)
        def neck(d): child('neck1', E(a1[0] - d, a1[1], a1[2]) @ Rz(3)); child('neck2', E(a2[0] - d, a2[1], a2[2]) @ Rz(10)); qh = E(*a3) @ HRT.T; child('head', qh); child('jaw', qh @ HRT @ Rx(c['jaw'] - OPEN) @ HRT.T); return min((HV[b] @ Q[IX[b]][2]).min() + p[IX[b]][2] for b in HV)
        lo = neck(0); want = 0 if lo < 0 else lo * (1 - c['hf'])
        if abs(lo - want) > 5e-4:                                                          # keep the skull and jaw on top of the floor by bending the neck
            a, b = (0, 75) if lo < want else (-70, 0)
            for _ in range(11):
                m = (a + b) / 2; a, b = (m, b) if neck(m) < want else (a, m)
        kq = c['pu']; b = IX['pouch']; pj = lambda n: p[IX[n]] + Q[IX[n]] @ (HEAD[b] - HEAD[IX[n]]); base = .4 * pj('jaw') + .2 * pj('head') + .4 * pj('neck2'); d0 = TIP[b] - HEAD[b]; L = np.linalg.norm(d0); qp = E(a2[0] * .5 + a3[0] * .5 - 6, a3[1] * .6 + a2[1] * .4, 0); t = p0 = base + qp @ d0
        x = s.spring('pouch', t + W, 24, .30) - W; x = t + np.clip(x - t, -.045, .045); Q[b] = between(qp @ d0, x - base) @ qp * kq; p[b] = base; lo = (PV @ Q[b][2]).min() + base[2]; p[b] = base + D(0, 0, max(0, .004 - lo))
        yaw, pit = c['ty'], c['tp']; Rp = E(.5 * (c['P'] - .5 * c['F']), c['Y'] - .5 * c['B'], .3 * c['R'])
        for i in range(5):
            n = f'tail{i + 1}'; b = IX[n]; yaw += (c['tc'] + c['ts'] * (1, .5, -1.5, -1.5, 1)[i]) * (.4, .8, 1, 1.1, 1.1)[i]; pit += TPITCH[i] + (0, .25, .2, .1, .1)[i] * c['tp']; qt = Rp @ Rz(yaw) @ Rx(pit) @ frame(FT, ZU) @ TREST[i]; child(n, qt); tip = TIP[b] - HEAD[b]; L = np.linalg.norm(tip)
            x = s.spring(n, p[b] + qt @ tip + W, (32, 26, 22, 19, 17)[i], (.6, .5, .44, .38, .36)[i]) - W; x[2] = max(x[2], TFLOOR[i]); x = p[b] + unit(x - p[b]) * L; Q[b] = between(qt @ tip, x - p[b]) @ qt; s.st[n][0] = x + W
        for sg in (1, -1):
            n = '.' + SIDE[sg]; f = c['wf'] + (c['wfR'] if sg < 0 else 0); f, u = s.spring('wf' + n, (f, c['wu'] + (c['wuR'] if sg < 0 else 0)), 26, .38); up, op = 42 * f + u, f; child('wingarm' + n, Q[i3] @ Ry(-sg * up) @ Rz(-sg * 48 * op)); child('wingfore' + n, Q[IX['wingarm' + n]] @ Rz(sg * 88 * op) @ Rx(-10 * op))
            for t_, g1 in (('wingtipA', 52), ('wingtipB', 78)):
                b = IX[t_ + n]; child(t_ + n, Q[IX['wingfore' + n]] @ Rz(-sg * (g1 * op + c['fan'] * (g1 - 60) / 10))); tip = TIP[b] - HEAD[b]; t = p[b] + Q[b] @ tip; x = s.spring(t_ + n, t + W, 24, .34) - W; x = t + np.clip(x - t, -.10, .10); x[2] = max(x[2], .02 if t_ == 'wingtipA' else .06); Q[b] = between(Q[b] @ tip, x - p[b]) @ Q[b]
        for f, ft in zip(FEET, feet): s.leg(f, ft, Q, p, child, c)
        return Q, p
    def leg(s, f, t, Q, p, child, c):
        k, sd = f; n = '.' + SIDE[sd]; fore = k == 'F'; a, b, m, toe = ('upperarm', 'forearm', 'hand', 'fingers') if fore else ('thigh', 'shin', 'foot', 'toes'); ia, ib, im, it = (IX[v + n] for v in (a, b, m, toe)); Qb = Q[IX['spine3' if fore else 'pelvis']]; G = Rz(t.get('yaw', 0) + sd * (18 if fore else 19)); T_ = t['t']; Rt = G @ Rx(T_) @ Ry(sd * t.get('lay', 0))
        ball = D(t['x'], t['y'], t['z'] + max(0, .085 * np.sin(np.radians(T_)))) + ZU * BZ[f]; Lm = np.linalg.norm(HEAD[it] - HEAD[im]); L1, L2 = np.linalg.norm(HEAD[ib] - HEAD[ia]), np.linalg.norm(HEAD[im] - HEAD[ib]); md = lambda e: G @ Rx(e) @ M0[k]
        if fore:
            sc = IX['scapula' + n]; child('scapula' + n, Qb); v = Qb.T @ (ball - md(t['m']) * Lm - p[sc]); Q[sc] = Qb @ Rz(sd * np.clip(-(v[1] + .12) * 90, -16, 16)) @ Rx(np.clip(60 * (v[1] + .12), -14, 14)); p[sc] += Qb @ D(0, 0, c['sc'])
        child(a + n, Q[IX['scapula' + n]] if fore else Qb); root = p[ia]; R_ = lambda e: np.linalg.norm(ball - md(e) * Lm - root); m0 = t['m']; lim = .99 * (L1 + L2)
        if R_(m0) > lim:                                                                   # the heel lifts by itself when the leg runs out of length
            for e in range(1, 90):
                if R_(m0 + e) <= lim: lo = m0 + e - 1; m0 = lo + (R_(lo) - lim) / max(R_(lo) - R_(lo + 1), 1e-9); break
                if e < 25 and R_(m0 - e) <= lim: lo = m0 - e + 1; m0 = lo - (R_(lo) - lim) / max(R_(lo) - R_(lo - 1), 1e-9); break
        dm = md(m0); v = ball - dm * Lm - root; dist = np.linalg.norm(v); u = v / dist; sh = dist - .9995 * (L1 + L2); s.bad += [(round(100 * sh, 1), n[1] + k)] if sh > .001 and t['z'] < 1e-6 else []; dist = np.clip(dist, abs(L1 - L2) * 1.05 + .03, .9995 * (L1 + L2)); ca = root + u * dist; near = dist > np.linalg.norm(v) + 1e-6 or ca[2] < .036
        if near: ca[2] = max(ca[2], .036); u = unit(ca - root); dist = np.linalg.norm(ca - root); dm = unit(ball - ca)
        pole = Rz(c['Y']) @ (D(sd * .5, 1, .12) if fore else D(sd * .50, -1, .12)); w = unit(pole - u * (pole @ u)); co = (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist); e = root + (u * co + w * np.sqrt(max(0, 1 - co * co))) * L1
        if e[2] < .040: e = e + ZU * (.040 - e[2]); e = root + unit(e - root) * L1
        n0 = np.cross(HEAD[ib] - HEAD[ia], HEAD[im] - HEAD[ib]); n1 = np.cross(e - root, ca - e); p[ib], p[im], p[it] = e, ca, ball if near else ca + dm * Lm; Q[ia] = frame(e - root, n1) @ frame(HEAD[ib] - HEAD[ia], n0).T; Q[ib] = frame(ca - e, n1) @ frame(HEAD[im] - HEAD[ib], n0).T; dt, up = Rt @ D(0, -1, 0), Rt @ ZU
        sx = np.cross(dt, up); r0 = unit(HEAD[it] - HEAD[im]); Q[im] = frame(dm, G @ D(-1, 0, 0)) @ frame(r0, np.cross(TOEDIR[f], ZU)).T; Q[it] = frame(dt, sx) @ frame(TOEDIR[f], np.cross(TOEDIR[f], ZU)).T


def setup():
    """Vertex sets the solver tests against the floor."""
    global HV, PV, TV, TW, V_, W_; z = np.load(TMP + '/rig.npz'); V_, W_ = z['V'], z['W']; nb = COUNTS['body'][0]; HV = {b: (V_ - HEAD[IX[b]])[W_[:, IX[b]] > .55] for b in ('head', 'jaw')}; PV = (V_ - HEAD[IX['pouch']])[W_[:, IX['pouch']] > .75]; t = np.flatnonzero(W_[:nb][:, [IX[b] for b in ('pelvis', 'spine1', 'spine2', 'spine3')]].sum(1) > .75); TV, TW = V_[t], W_[t]
    Q, p = Solver().pose(BASE, [dict(x=HOME[f][0], y=HOME[f][1], z=0, m=0, t=0) for f in FEET])
    for f in FEET: w = W_[:, IX[('fingers.' if f[0] == 'F' else 'toes.') + SIDE[f[1]]]] > .9; BZ[f] -= lbs(V_[w], W_[w], Q, p)[:, 2].min()
def torso_low(Q, p): z = lbs(TV, TW, Q, p)[:, 2]; k = int(.04 * len(z)); return np.partition(z, k)[k]                      # height of the belly as a surface: 4% of the torso may press into the floor


class Clip(hr.Clip):
    def turn(s, i, a, b, psi, lift=.06, r=0, fwd=0, fold=22, toe=22):
        """A step to home turned by psi degrees about the chest, r = metres further out."""
        h = HOME[FEET[i]]; c = D(0, C0[1], 0); v = h - c; q = c + Rz(psi) @ (v * (1 + r / np.linalg.norm(v))); s.step(i, a, b, -(q[1] - h[1]) + fwd, q[0] - h[0], lift, fold, toe); k = s.k[i]; k['yaw'] += [(a, k['yaw'][-1][1]), (b, psi)]; return s
    def solve(s):
        S = Solver(); F = [{c: curve(v, s.T) for c, v in k.items()} for k in s.k]; out = []; log = []; T = s.T
        def at(t):
            c = {k: f(t) for k, f in s.ch.items()}; ft = []
            for i, f in enumerate(FEET): d = s.feet[i](t) if s.feet[i] else {k: q(t) for k, q in F[i].items()}; h = HOME[f]; ft.append({**d, 'x': h[0] + d.get('x', 0), 'y': h[1] + d['y'] + c['g']})
            return c, ft
        pre = range(-3 * T, 0) if s.loop else [0] * 45
        for t in list(pre) + list(range(T + 1)):
            c, ft = at(t); keep = {k: [x.copy() for x in v] for k, v in S.st.items()}; Q, p = S.pose(c, ft, c['g'] + s.v * t / FPS)
            if s.ground and t >= 0:
                k = s.rest(t); lo = torso_low(Q, p); dz = -lo if lo < 0 else -lo * k
                if abs(dz) > 1e-4: c['z'] += dz; S.st = keep; Q, p = S.pose(c, ft, c['g'])
            out.append((Q, p, c['g'], ft, c['pu'])); log += [(t, *b) for b in S.bad] if t >= 0 else []; S.bad = []
        out = out[len(pre):]; s.bad = log; s.Q, s.p, s.g = (np.array([o[i] for o in out]) for i in range(3)); s.ft = [o[3] for o in out]; s.pu = [round(float(o[4]), 3) for o in out]; return s


def clips():
    C = {}; s_ = sines; W = lambda i, x: [(a * 1., b) for a, b in x]
    # Idle: two heavy breaths, the pouch filling after the ribs, weight rolling over the shoulders, one wing twitch and one look each way
    T = 120; C['Idle'] = Clip(T, True, br=s_(T, .025, (.030, 2, 0)), pu=s_(T, .93, (.085, 2, -.12)), z=s_(T, -.012, (.008, 2, .02)), x=s_(T, 0, (.014, 1, .1)), P=s_(T, 0, (1.4, 2, .1)), F=s_(T, 0, (2.4, 2, .05)), R=s_(T, 0, (2, 1, .1)), Y=s_(T, 0, (1.5, 1, .3)),
        n1=s_(T, -2, (3, 2, .15)), hp=[(0, 6), (20, 3), (44, 2), (58, 11), (72, 4), (92, 3), (108, 9)], ny=[(0, 0), (14, 1), (24, 18), (44, 20), (52, 17), (64, -14), (72, -18), (94, -19), (108, -2)], hr=[(0, 0), (24, 5), (30, 8), (46, 4), (62, -5), (74, -11), (92, -9), (108, 0)], jaw=s_(T, 15, (5, 2, .3)), tp=s_(T, 0, (3, 1, .2)), ty=s_(T, 0, (12, 1, .0), (5, 2, .3)), tc=s_(T, 0, (9, 1, -.12)), wf=[(0, .06), (34, .06), (37, .30), (40, .10), (43, .24), (47, .06), (100, .10)], wfR=[(0, 0), (78, 0), (81, .28), (85, 0)], wu=s_(T, 0, (3, 2, -.05)))
    # Wander: a swaggering waddle, hips and head swinging against each other, chin up
    T, v = 42, .34; c = Clip(T, True, v, z=s_(T, -.006, (.010, 2, .2)), x=s_(T, 0, (.026, 1, .55)), P=s_(T, -3, (1.4, 2, .1)), R=s_(T, 0, (6, 1, .57)), T=s_(T, 0, (6, 1, .3)), B=s_(T, 0, (17, 1, .05)), Y=s_(T, 0, (5, 1, .3)), n1=s_(T, -9, (3, 2, .5)), n2=s_(T, -5, (2, 2, .45)), hp=s_(T, 1, (3, 2, .3)), ny=s_(T, 0, (-9, 1, .30)), hr=s_(T, 0, (7, 1, .15)), jaw=s_(T, 14, (4, 2, 0)), tp=s_(T, 8, (4, 2, .2)), ty=s_(T, 0, (20, 1, .2)), tc=s_(T, 0, (13, 1, .05)), br=s_(T, .02, (.02, 1, 0)), pu=s_(T, .94, (.05, 2, .1)), wf=s_(T, .12, (.05, 2, .35)))
    for i, ph in enumerate((.25, .75, 0, .5)): c.feet[i] = gait(ph, T, v, .66, .125 if i < 2 else .16, .055, 30, 26)
    C['Wander'] = c
    # Gnaw: chest down, one hand pinning the rock, jaw grinding; a sideways wrench, then a swallow that rolls through the pouch
    T = 104; j = [(0, 6)] + [q for a, o in ((6, 24), (15, 20), (24, 26), (35, 18), (42, 30), (78, 22), (87, 26), (96, 18)) for q in ((a, 5), (a + 4, o), (a + 7, 4))]
    c = Clip(T, True, z=s_(T, -.055, (.006, 4, .1)), y=[(0, -.03), (44, -.035), (52, .0), (60, .01), (72, -.02)], P=[(0, 13), (44, 14), (52, 9), (60, 4), (74, 11)], F=s_(T, 6, (2, 2, 0)), R=[(0, 0), (12, 3), (30, -3), (46, 6), (51, -7), (56, 3), (80, 2)], n1=[(0, 20), (44, 24), (53, 12), (60, -14), (68, -12), (76, 16)], n2=[(0, 14), (44, 16), (53, 8), (60, -12), (68, -8), (76, 12)], hp=[(0, 26), (15, 22), (30, 28), (44, 30), (53, 18), (60, -8), (68, -4), (76, 22), (90, 27)], hf=[(0, 1), (46, 1), (54, 0), (72, 0), (78, 1)],
        hr=[(0, 14), (15, 20), (30, 10), (43, 24), (48, -16), (52, 8), (60, 0), (74, -6), (88, -15), (98, 2)], ny=[(0, -5), (30, -8), (43, -12), (48, 12), (53, -4), (60, 0), (80, 2), (92, 4)], jaw=j, pu=[(0, .90), (56, .90), (62, .86), (66, 1.16), (72, 1.0), (84, .9)], br=s_(T, .02, (.02, 2, 0)), tp=s_(T, 14, (7, 2, .2)), ty=s_(T, 0, (16, 2, 0)), tc=s_(T, 4, (12, 2, -.1)), wf=[(0, .08), (43, .1), (48, .38), (54, .1), (62, .22), (70, .06)])
    c.k[1].update(y=[(0, -.045)], x=[(0, .085)], yaw=[(0, 12)]); c.k[0].update(y=[(0, .02)], x=[(0, .02)]); C['Gnaw'] = c
    # Alert: flinches down, then the head snaps round and overshoots, the wings bang open, the pouch lights
    C['Alert'] = Clip(34, n1=[(0, 2), (3, 14), (7, -26), (10, -19), (34, -20)], n2=[(0, 0), (3, 8), (7, -20), (10, -14), (34, -15)], hp=[(0, 6), (3, 22), (7, -6), (11, 5), (34, 3)], ny=[(0, 26), (3, 34), (7, -7), (10, 3), (34, 0)], hr=[(0, 4), (4, 12), (8, -9), (13, 0), (34, 0)], z=[(0, -.012), (3, -.05), (7, .022), (11, .008), (34, .010)], P=[(0, 0), (3, 5), (7, -10), (11, -7), (34, -7)], F=[(0, 0), (3, 8), (7, -8), (12, -4), (34, -4)], y=[(0, 0), (3, .02), (7, -.02), (34, -.01)], jaw=[(0, 14), (3, 6), (8, 34), (12, 24), (22, 27), (34, 20)], wf=[(0, .06), (3, .0), (8, .95), (34, .80)], tp=[(0, 0), (3, -6), (8, 28), (13, 18), (34, 20)], ty=[(0, 6), (4, 14), (9, -14), (14, 5), (34, 0)], pu=[(0, .92), (4, .84), (12, 1.12), (24, 1.02), (34, 1.08)], br=[(0, .02), (9, .06), (34, .04)])
    # Chase: a heavy bounding scramble; the hips slew, the head stays on its target, the wings row
    T, v = 14, 2.9; c = Clip(T, True, v, z=s_(T, .006, (.026, 1, .02), (.008, 2, .3)), P=s_(T, 2, (7.5, 1, .33)), F=s_(T, 2, (20, 1, .37)), y=s_(T, 0, (.022, 1, .1)), R=s_(T, 0, (5, 1, .12)), B=s_(T, 0, (9, 1, .55)), x=s_(T, 0, (.010, 1, .4)), n1=s_(T, -8, (9, 1, .87)), n2=s_(T, -6, (6, 1, .82)), hp=s_(T, 5, (5, 1, .75)), hr=s_(T, 0, (4, 1, .5)), jaw=s_(T, 24, (9, 1, .1)), tp=s_(T, 24, (13, 1, .1)), tc=s_(T, 0, (13, 1, .6)), ty=s_(T, 0, (12, 1, .35)), br=s_(T, .03, (.03, 1, .4)), pu=s_(T, .96, (.06, 1, .3)), wf=s_(T, .42, (.24, 1, .15)), stiff=lambda t: 1.5)
    for i, ph in enumerate((.46, .60, 0, .13)): c.feet[i] = gait(ph, T, v, .27, .165 if i < 2 else .22, .085, 40 if i < 2 else 34, 42)
    C['Chase'] = c
    # Jaw slam: rocks back, rears, a false twitch at f36, hangs there until f53, four frames down; the jaw sticks, then he drags it free
    c = Clip(112, g=[(0, 0), (50, 0), (53, .05), (57, .36), (60, .38), (112, .38)], y=[(0, 0), (6, -.025), (22, .085), (30, .10), (36, .09), (39, .105), (52, .12), (54.5, .03), (57, -.07), (60, -.055), (78, -.04), (112, 0)], z=[(0, -.012), (7, -.05), (22, .06), (30, .085), (36, .07), (39, .09), (52, .105), (54.5, .07), (57, -.085), (59, -.10), (62, -.07), (66, -.08), (82, -.07), (94, -.02), (112, -.012)], P=[(0, 0), (7, 8), (22, -36), (30, -43), (36, -37), (39, -44), (52, -49), (54.5, -20), (57, 15), (59.5, 18), (63, 11), (80, 11), (94, 0), (112, 0)], F=[(0, 0), (7, 8), (22, -10), (39, -14), (52, -18), (55, 6), (58, 18), (64, 8), (82, 8), (112, 0)],
        n1=[(0, -2), (7, 14), (22, -14), (36, -8), (39, -18), (52, -24), (55, 14), (57.5, 34), (64, 26), (82, 24), (96, -8), (112, -2)], n2=[(0, 0), (22, -14), (36, -8), (52, -24), (55, 12), (57.5, 30), (64, 22), (82, 20), (96, -4), (112, 0)], hp=[(0, 6), (7, 20), (22, -14), (30, -20), (36, -8), (39, -22), (52, -30), (54.5, -12), (57, 28), (60, 34), (64, 26), (74, 30), (80, 22), (84, 34), (90, 4), (112, 6)], hf=[(0, 0), (55, 0), (57, 1), (83, 1), (88, 0)], hr=[(0, 0), (22, 5), (39, 8), (52, 10), (57, -3), (66, 2), (72, 8), (76, -8), (80, 9), (84, -9), (90, 0), (95, 12), (98, -12), (101, 8), (106, 0)], ny=[(0, 0), (90, 0), (95, 10), (98, -10), (101, 6), (106, 0)],
        jaw=[(0, 14), (7, 6), (22, 34), (36, 26), (39, 40), (52, 48), (56, 44), (57.5, 30), (59, 4), (82, 5), (88, 28), (98, 12), (112, 14)], wf=[(0, .06), (7, .0), (20, .80), (36, .65), (40, .95), (52, 1.05), (57, .25), (61, .7), (72, .35), (95, .12), (112, .06)], tp=[(0, 0), (7, 8), (22, -4), (52, 6), (56, 26), (60, 40), (66, 14), (76, 4), (112, 0)], ty=[(0, 0), (30, 12), (39, -10), (46, 10), (52, 0), (72, 5), (80, -10), (88, 8), (112, 0)], pu=[(0, .92), (24, 1.06), (52, 1.16), (57, .84), (62, 1.02), (76, .9), (84, 1.04), (112, .92)], br=[(0, .02), (30, .06), (52, .07), (58, -.02), (66, .05), (74, -.01), (84, .05), (112, .02)], x=[(0, 0), (22, .012), (52, .016), (57, 0), (112, 0)], R=[(0, 0), (30, 4), (52, 6), (57, -2), (76, 2), (84, -3), (112, 0)])
    for i, a in ((0, 8), (1, 10)): c.key(i, z=[(a, 0), (a + 8, .13), (22, .24), (36, .22), (39, .26), (52, .30), (54.5, .20), (57, 0)], y=[(a, 0), (22, .02), (52, .03), (54.5, -.20), (57, -.42 + .03 * i)], x=[(a, 0), (22, (-.05, .05)[i]), (52, (-.05, .05)[i]), (57, (.03, -.03)[i])], t=[(a, 0), (a + 5, 30), (22, 44), (52, 30), (55, -20), (57, 0)], m=[(a - 2, 0), (a + 4, 24), (22, 10), (52, -4), (57, 0)])
    c.step(2, 52, 57, .36, .02, .05).step(3, 53, 59, .33, -.02, .05).step(1, 86, 92, .38, 0, .05).step(0, 91, 97, .38, 0, .05).step(3, 97, 103, .38, 0, .04).step(2, 102, 108, .38, 0, .04); c.strike = [('jaw', 'jaw', 52, 59)]; c.zone = 'line'; C['Attack_JawSlam'] = c
    # Tail sweep: looks over its shoulder, winds the hips the wrong way, then the hips throw the club round
    c = Clip(96, Y=[(0, 0), (8, 5), (20, -26), (28, -31), (31, -22), (34, 30), (37, 72), (41, 84), (47, 76), (62, 74), (70, 42), (77, 40), (86, 0), (96, 0)], B=[(0, 0), (20, 22), (28, 26), (31, 2), (34, -30), (38, -18), (43, 10), (50, 2), (96, 0)], R=[(0, 0), (20, -7), (28, -9), (34, 13), (39, 9), (45, -4), (54, 0), (96, 0)], z=[(0, -.012), (8, -.02), (20, -.055), (28, -.065), (33, -.03), (38, -.045), (50, -.035), (66, -.02), (96, -.012)], P=[(0, 0), (20, 6), (28, 8), (34, 3), (40, -3), (50, 2), (96, 0)],
        ny=[(0, 0), (8, 6), (18, -40), (28, -46), (34, -58), (42, -62), (60, -52), (70, -30), (80, -16), (90, 4), (96, 0)], hp=[(0, 6), (18, 12), (28, 14), (36, 4), (46, 8), (60, 2), (96, 6)], hr=[(0, 0), (20, 10), (28, 14), (36, -10), (44, 0), (56, 6), (96, 0)], n1=[(0, -2), (28, 6), (36, -4), (60, -8), (96, -2)], jaw=[(0, 14), (20, 8), (28, 5), (34, 34), (42, 22), (58, 18), (96, 14)], ty=[(0, 0), (8, 8), (20, -34), (28, -44), (31, -46), (34, -16), (37, 26), (41, 38), (46, 26), (56, 8), (70, -8), (84, 6), (96, 0)], tc=[(0, 0), (20, -14), (28, -20), (32, -26), (35, -10), (38, 12), (42, 22), (48, 12), (60, 2), (96, 0)], tp=[(0, 0), (20, 12), (28, 18), (33, 20), (37, 16), (44, 10), (56, 4), (96, 0)], wf=[(0, .06), (22, .30), (28, .36), (35, .85), (42, .6), (56, .2), (96, .06)], pu=[(0, .92), (28, 1.05), (37, .86), (50, 1.0), (96, .92)], br=[(0, .02), (28, .05), (38, -.01), (50, .05), (64, .0), (78, .04), (96, .02)], ts=[(0, 8), (20, 0), (56, 0), (80, 8)])
    for a in ((2, 9, 15, -26, .05), (3, 13, 19, -26, .05), (0, 7, 13, -20, .05), (1, 11, 17, -20, .05), (2, 28, 32.5, 20, .05), (1, 28.5, 33, 24, .05), (0, 31, 36, 76, .07), (3, 31, 36, 76, .07), (2, 33.5, 39, 76, .06), (1, 34, 39.5, 76, .06), (2, 62, 68, 40, .05), (1, 63, 69, 40, .05), (3, 67, 73, 40, .05), (0, 68, 74, 40, .05), (2, 75, 81, 0, .05), (1, 76, 82, 0, .05), (3, 80, 86, 0, .05), (0, 81, 87, 0, .05)): c.turn(a[0], a[1], a[2], a[3], a[4])
    c.strike = [('tail club', 'tail5', 28, 44)]; c.zone = 'radial'; C['Attack_TailSweep'] = c
    # Ember cough: one long breath in, held a beat too long, then three jerks (the third late and biggest), then he hacks up nothing
    K = (56, 68, 88); T = 136; hit = lambda pre, base, amp, back, f=(1, .85, 1.25): [q for k, a in zip(K, f) for q in ((k - 3, base + pre * a), (k, base + amp * a), (k + 3, base + amp * a * .7), (k + 7, base + back * a))]
    c = Clip(T, pu=[(0, .92), (10, .80), (20, .98), (40, 1.38), (50, 1.50), (53, 1.54), (57, 1.26), (62, 1.32), (65, 1.36), (69, 1.10), (76, 1.12), (82, 1.24), (85, 1.27), (89, .82), (98, .80), (108, .94), (111, .78), (120, .94), (T, .92)], br=[(0, .02), (10, -.03), (45, .10), (53, .11), (57, .05), (65, .07), (69, .03), (84, .06), (89, -.04), (104, .04), (111, -.03), (T, .02)],
        P=[(0, 0), (10, 5), (44, -13)] + hit(-4, -7, 15, 0) + [(108, 5), (111, 9), (T, 0)], F=[(0, 0), (10, 7), (44, -13)] + hit(-4, -5, 16, 0) + [(111, 12), (T, 0)], y=[(0, 0), (10, .01), (44, .055)] + hit(.02, .025, -.075, .0) + [(100, .0), (T, 0)], z=[(0, -.012), (10, -.035), (44, .018)] + hit(.012, 0, -.045, 0) + [(98, -.03), (111, -.05), (T, -.012)],
        n1=[(0, -2), (10, 12), (44, -26)] + hit(-6, -16, 28, 0) + [(98, 12), (108, 6), (111, 20), (120, 6), (T, -2)], n2=[(0, 0), (10, 8), (44, -22)] + hit(-6, -12, 22, 0) + [(98, 10), (111, 14), (T, 0)], hp=[(0, 6), (10, 20), (30, 2), (44, -14), (50, -12)] + hit(-4, -5, 15, 2) + [(98, 26), (107, 14), (111, 32), (120, 16), (T, 6)], jaw=[(0, 14), (10, 12), (20, 26), (40, 20), (50, 5), (54, 5), (56, 44), (60, 38), (65, 12), (68, 44), (72, 34), (80, 22), (86, 6), (88, 54), (93, 44), (100, 18), (108, 8), (111, 32), (116, 14), (T, 14)], hr=[(0, 0), (24, -5), (44, 4), (47, 6), (49, 2), (51, 6), (53, 3), (56, -5), (68, 5), (88, -4), (98, 6), (111, -10), (118, 5), (T, 0)], ny=[(0, 0), (52, 0), (56, 3), (68, -4), (88, 2), (T, 0)],
        wf=[(0, .06), (10, .0), (44, .65), (53, .80), (56, .35), (62, .7), (68, .32), (78, .55), (85, .75), (88, .2), (94, .5), (110, .10), (T, .06)], tp=[(0, 0), (44, 14), (53, 18)] + hit(3, 10, -14, 10) + [(104, -4), (T, 0)], ty=[(0, 0), (24, 10), (44, -10), (56, 4), (68, -6), (88, 5), (110, -6), (T, 0)])
    c.step(0, 6, 13, -.03, .025, .04).step(1, 12, 19, -.03, -.025, .04).step(1, 116, 122, 0, 0, .04).step(0, 122, 128, 0, 0, .04); c.coughs = K; c.zone = 'cone'; C['Attack_EmberCough'] = c
    # Hit: the head is knocked aside, everything clamps shut; he glares back up from under his brow
    c = Clip(30, y=[(0, 0), (3, .05), (9, .04), (30, 0)], x=[(0, 0), (3, .018), (12, .01), (30, 0)], z=[(0, -.012), (3, -.02), (8, -.045), (18, -.04), (30, -.012)], P=[(0, 0), (3, -7), (8, 4), (18, 4), (30, 0)], R=[(0, 0), (3, 9), (9, -2), (30, 0)], F=[(0, 0), (3, 10), (9, 6), (30, 0)], n1=[(0, -2), (3, -16), (8, 12), (18, 14), (30, -2)], n2=[(0, 0), (3, -10), (8, 10), (30, 0)], hp=[(0, 6), (3, -12), (8, 24), (17, 20), (30, 6)], ny=[(0, 0), (3, 26), (8, 22), (15, 24), (20, 4), (30, 0)], hr=[(0, 0), (3, 22), (8, 6), (16, 12), (30, 0)], jaw=[(0, 14), (3, 34), (8, 4), (20, 6), (30, 14)], wf=[(0, .06), (3, .4), (9, -.06), (22, -.04), (30, .06)], tp=[(0, 0), (4, 14), (12, -8), (30, 0)], ty=[(0, 0), (4, -16), (14, 12), (30, 0)], pu=[(0, .92), (3, 1.1), (9, .8), (20, .88), (30, .92)], br=[(0, .02), (4, -.03), (20, .03), (30, .02)], stiff=[(0, 1.3)])
    c.step(1, 2, 8, -.05, -.01, .04).step(0, 4, 10, -.03, .01, .04).step(0, 17, 23, 0, 0, .03).step(1, 21, 27, 0, 0, .03); C['Hit'] = c
    # Stagger: struck in the full pouch. Chokes twice, the arms go, chest and chin hit the floor; lies there wheezing with the throat bare, then sulks upright
    T = 144; c = Clip(T, z=[(0, -.012), (3, .03), (8, -.02), (13, .01), (18, -.04), (24, -.17), (118, -.17), (128, -.05), (136, -.02), (T, -.012)], y=[(0, 0), (3, .07), (9, .05), (13, .06), (20, .0), (26, -.05), (110, -.05), (128, .01), (T, 0)], P=[(0, 0), (3, -20), (8, -6), (12, -14), (18, 4), (23, 12), (26, 4), (30, 1), (110, 1), (122, -7), (134, 2), (T, 0)], F=[(0, 0), (3, -8), (8, 14), (12, 0), (18, 12), (24, 0), (28, -7), (36, -3), (110, -2), (122, -8), (T, 0)], R=[(0, 0), (3, 7), (9, -8), (13, 5), (24, -6), (30, 7), (110, 6), (122, -3), (T, 0)], Y=[(0, 0), (9, 5), (13, -4), (26, 5), (110, 5), (T, 0)],
        n1=[(0, -2), (3, -30), (8, 14), (12, -20), (19, 10), (25, 8), (31, 14), (110, 12), (124, -4), (134, 8), (T, -2)], n2=[(0, 0), (3, -24), (8, 10), (12, -16), (25, 6), (31, 12), (110, 10), (124, -4), (T, 0)], hp=[(0, 6), (3, -26), (8, 30), (12, -10), (18, 22), (27, -6), (31, 10), (36, 5), (54, -4), (60, 6), (80, -4), (86, 6), (110, 3), (118, 20), (126, 0), (134, 16), (T, 6)], hf=[(0, 0), (26, 0), (30, 1), (34, .8), (37, 1), (52, 1), (56, .55), (60, 1), (78, 1), (82, .6), (86, 1), (108, 1), (116, 0)], ny=[(0, 0), (3, 12), (8, -14), (13, 12), (24, -6), (34, -22), (56, -18), (84, -24), (108, -20), (120, 12), (124, -12), (128, 9), (134, 0), (T, 0)], hr=[(0, 0), (3, -8), (8, 16), (13, -14), (24, 6), (31, -26), (36, -20), (110, -22), (120, 14), (124, -14), (128, 8), (136, 0), (T, 0)],
        jaw=[(0, 14), (3, 48), (8, 20), (12, 50), (18, 30), (27, 40), (31, 14), (36, 22), (54, 32), (60, 18), (80, 33), (86, 18), (104, 24), (118, 8), (128, 20), (T, 14)], pu=[(0, .92), (2, 1.35), (5, .78), (9, 1.20), (12, .80), (17, 1.10), (26, .84), (44, .86), (54, 1.12), (60, .84), (70, .86), (80, 1.12), (86, .84), (104, 1.0), (120, .82), (134, 1.0), (T, .92)], br=[(0, .02), (3, -.04), (9, .05), (12, -.03), (28, -.02), (52, .06), (62, -.02), (78, .06), (88, -.02), (104, .05), (T, .02)], wf=[(0, .06), (3, .85), (9, .4), (13, .8), (24, .5), (30, .95), (38, .62), (56, .70), (62, .60), (106, .6), (120, .15), (T, .06)], wu=[(0, 0), (22, 0), (30, -50), (106, -46), (120, 0), (T, 0)], tp=[(0, 0), (4, 22), (13, 12), (26, 24), (34, -22), (108, -22), (122, 2), (T, 0)], ty=[(0, 0), (4, -14), (13, 14), (30, -8), (36, 14), (60, 18), (64, 10), (108, 14), (T, 0)], tc=[(0, 0), (36, 10), (108, 12), (T, 0)])
    c.step(0, 2, 8, -.05, .03, .06).step(1, 1, 10, .0, -.05, .07).step(3, 7, 13, -.05, -.05, .05).step(2, 11, 17, -.07, .05, .05).step(0, 18, 25, .09, .06, .05).step(1, 17, 24, -.03, -.07, .05).step(1, 108, 115, .01, 0, .04).step(0, 113, 120, .01, 0, .04).step(3, 123, 129, 0, 0, .04).step(2, 128, 134, 0, 0, .04).step(1, 131, 136, 0, 0, .03).step(0, 135, 140, 0, 0, .03)
    c.ground = True; c.rest = lambda t: float(sstep(22, 26, t) * sstep(112, 106, t)); C['Stagger'] = c
    # Death: a last rearing cough, two drunk steps, the arms give, chest, chin, tail and wings land one after another; the pouch empties twice
    T = 126; c = Clip(T, z=[(0, -.012), (4, .05), (11, -.03), (19, .0), (27, -.06), (33, -.17), (T, -.17)], y=[(0, 0), (4, .08), (12, .02), (20, .0), (32, -.04), (T, -.05)], x=[(0, 0), (4, .02), (12, -.05), (20, .045), (30, .03), (36, .045), (T, .05)], P=[(0, 0), (4, -26), (11, 6), (19, -3), (27, 9), (33, 12), (36, 4), (40, 1), (T, 0)], F=[(0, 0), (4, -12), (11, 14), (19, 0), (27, 14), (34, 0), (38, -7), (46, -2), (T, -2)], R=[(0, 0), (4, -8), (12, -12), (20, 12), (28, 5), (34, 14), (38, 9), (44, 20), (50, 25), (58, 22), (T, 23)], T=[(0, 0), (34, -5), (46, 6), (T, 7)], Y=[(0, 0), (12, -7), (20, 8), (34, 10), (T, 11)], B=[(0, 0), (34, 0), (50, 12), (T, 13)],
        n1=[(0, -2), (4, -34), (11, 14), (19, -14), (28, 6), (34, -8), (40, 14), (T, 14)], n2=[(0, 0), (4, -28), (11, 12), (19, -12), (34, -8), (40, 12), (T, 12)], hp=[(0, 6), (4, -34), (11, 32), (19, -8), (28, 20), (35, -14), (40, 8), (43, 1), (47, 6), (T, 6)], hf=[(0, 0), (35, 0), (40, 1), (43, .75), (47, 1), (T, 1)], ny=[(0, 0), (4, 10), (12, -20), (20, 20), (32, 8), (42, 20), (T, 24)], hr=[(0, 0), (4, 12), (12, -18), (20, 18), (34, 6), (40, 30), (44, 24), (54, 44), (T, 46)], jaw=[(0, 14), (4, 52), (11, 18), (19, 44), (30, 26), (36, 38), (40, 10), (44, 18), (62, 16), (72, 27), (82, 14), (92, 20), (106, 17), (T, 17)],
        pu=[(0, .92), (3, 1.3), (6, .85), (18, 1.15), (24, .85), (34, .95), (40, .78), (60, .80), (71, 1.06), (80, .74), (92, .84), (104, .64), (T, .60)], br=[(0, .02), (4, -.04), (18, .05), (34, -.03), (60, -.01), (71, .045), (81, -.02), (92, .015), (104, -.045), (T, -.045)], wf=[(0, .06), (4, 1.0), (12, .4), (20, .9), (30, .6), (36, .95), (44, .9), (60, .90), (T, .86)], wu=[(0, 0), (30, 6), (36, 10), (44, -26), (52, -36), (T, -40)], wuR=[(0, 0), (44, 0), (58, -34), (62, -30), (T, -38)], tp=[(0, 0), (4, 30), (13, 6), (24, 16), (36, 34), (46, -24), (T, -26)], ty=[(0, 0), (4, 12), (13, -18), (24, 16), (36, 4), (46, -14), (T, -18)], tc=[(0, 0), (36, 0), (50, -14), (T, -16)], ts=[(0, 8), (46, 4)], stiff=[(0, 1)])
    c.step(1, .5, 10, -.02, -.06, .09).step(0, 2, 7, -.05, .02, .08).step(2, 9, 15, -.03, .03, .05).step(0, 14, 20, .03, .08, .06).step(3, 18, 24, -.05, -.05, .05).step(1, 26, 34, .11, -.02, .05).step(0, 25, 33, -.10, .10, .05).step(3, 33, 41, -.10, -.07, .02, 10, 10).step(2, 34, 41, -.07, .09, .02, 10, 10); c.key(0, yaw=[(25, 0), (33, 34)]).key(3, yaw=[(33, 0), (41, -28)])
    c.ground = True; c.rest = lambda t: float(sstep(30, 34, t)); C['Death'] = c; return C


def hits_of(w, what, a, e):
    sp = np.r_[0, np.linalg.norm(np.diff(w, axis=0), axis=1)] * FPS; pk = i = j = a + int(sp[a:e + 1].argmax()); th = .45 * sp[pk]
    while i - 1 >= a and sp[i - 1] > th: i -= 1
    while j + 1 <= e and sp[j + 1] > th: j += 1
    r = lambda x, n=2: round(float(x), n); q = w[i:j + 1]; return dict(part=what, window=[r((i - 1) / FPS, 3), r(j / FPS, 3)], peak_speed=r(sp[pk], 1), forward=r(-q[:, 1].min()), back=r(q[:, 1].max()), side=r(np.abs(q[:, 0]).max()), z=[r(q[:, 2].min()), r(q[:, 2].max())])


def anim(only=''):
    setup(); keep = TMP + '/clips.npz'; out, meta = {}, {}
    if only and os.path.exists(keep): out = dict(np.load(keep)); meta = json.load(open(TMP + '/clips.json'))
    for n, c in clips().items():
        if only and n not in only.split(','): continue
        c.solve(); pad = [0]; low = (9, 0, ''); tor = []
        for i, f in enumerate(FEET):
            b = IX[('fingers.' if f[0] == 'F' else 'toes.') + SIDE[f[1]]]; w = c.p[:, b].copy(); w[:, 1] -= c.g + c.v * np.arange(c.T + 1) / FPS; on = np.array([k[i]['z'] < 1e-6 and k[i]['t'] < .01 for k in c.ft]); both = on[1:] & on[:-1]
            if both.any(): pad.append(np.linalg.norm(np.diff(w, axis=0)[both], axis=1).max())
        for k in range(0, c.T + 1, 2): P = lbs(V_, W_, c.Q[k], c.p[k])[:, 2]; low = min(low, (round(float(P.min()) * 100, 1), k, NAME[W_[P.argmin()].argmax()])); tor.append(round(100 * float(torso_low(c.Q[k], c.p[k])), 1))
        R = c.Q / np.cbrt(np.linalg.det(c.Q))[..., None, None]; dA = np.degrees(np.arccos(np.clip((np.einsum('tbji,tbji->tb', R[:-1], R[1:]) - 1) / 2, -1, 1))); wh = [(NAME[b], int(dA[:, b].argmax()), int(dA[:, b].max())) for b in np.argsort(-dA.max(0))[:4]]; gap = np.abs(c.p[0] - c.p[-1]).max(); m = dict(frames=c.T, loop=c.loop, speed=c.v, slip=float(max(pad)), hits=[], zone=c.zone, pouch=c.pu, root=[round(float(x), 4) for x in c.g] if np.ptp(c.g) > 1e-6 else None)
        pt = lambda b, P: np.array([c.p[k][IX[b]] + c.Q[k][IX[b]] @ (P - HEAD[IX[b]]) - D(0, c.g[k], 0) for k in range(c.T + 1)])
        for what, b, a, e in c.strike: m['hits'].append(hits_of(pt(b, TIP[IX[b]]), what, a, e))
        if hasattr(c, 'coughs'):
            w = (pt('head', MUZ['head']) + pt('jaw', MUZ['jaw'])) / 2; back = (pt('head', hp_(0, -.6, -.30)) + pt('jaw', jp_(0, -.6, .05))) / 2; m['muzzle'] = []
            for k in c.coughs: d = unit(w[k] - back[k]); m['muzzle'].append(dict(time=round(k / FPS, 3), forward=round(-w[k][1], 3), up=round(w[k][2], 3), left=round(w[k][0], 3), direction=dict(forward=round(-d[1], 3), up=round(d[2], 3), left=round(d[0], 3)))); m['hits'].append(hits_of(w, 'muzzle', k - 4, k + 4))
        meta[n] = m; out[n + '_Q'], out[n + '_p'] = c.Q, c.p; print(f"{n:18s}{c.T / FPS:.2f}s slip {m['slip'] * 1000:.2f}mm low {low} torso {tor[::8]} turn {wh}" + (f' loopgap {gap * 1000:.2f}mm' if c.loop else ''), 'SHORT', c.bad[:6], [(h['window'], h['peak_speed'], h['forward'], h['back'], h['side'], h['z']) for h in m['hits']], flush=True)
    np.savez(keep, **out); json.dump(meta, open(TMP + '/clips.json', 'w'))


def sheet(spec, path, az='-60', w='1400', cols='6'):
    import bpy
    reset(); z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz') if spec != 'bind' else None; jobs = [(None, 0)] if spec == 'bind' else [(s.split(':')[0], int(f)) for s in spec.split('/') for f in s.split(':')[1].split(',')]; M = game_material('Whelp', {k: f'{OUT}/Whelp_{f}.png' for k, f in MAPS}, 3); a = np.radians(float(az)); cols = min(int(cols), len(jobs)); rows = -(-len(jobs) // cols); rgt = D(np.cos(a), np.sin(a), 0); vw = D(-np.sin(a), np.cos(a), 0); sx, sy = 1.5, 1.05
    for i, (n, f) in enumerate(jobs):
        V = z['V'] if n is None else lbs(z['V'], z['W'], cl[n + '_Q'][f], cl[n + '_p'][f]); r, c = divmod(i, cols); off = rgt * ((c - (cols - 1) / 2) * sx) + D(0, 0, -r * sy); o = uv_object('s', V + off, z['F'], z['UV'].reshape(-1, 2)); o.data.materials.append(M); g = add_mesh('g', np.array([rgt * x * .74 + vw * y * .5 + off for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), np.array([[0, 1, 2], [0, 2, 3]])); g.data.materials.append(material('fl', clay=True))
    ctr = D(0, 0, .40 - (rows - 1) * sy / 2); cam = camera(ctr - vw * 12 + D(0, 0, 1.6), ctr, 50); cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(cols * sx, rows * sy); cam.data.clip_end = 50; world((.6, .65, .72), (.3, .28, .28), 1.8); light('SUN', ctr - vw * 5 + rgt * -3 + D(0, 0, 6), ctr, 5, (1, .95, .9), .2); W0 = int(w); render(path, W0, int(W0 * rows * sy / (cols * sx)), 10)


# ---------------------------------------------------------------- export, from hound_rig.py
def rest_rolls(eb):
    from mathutils import Vector
    for n in NAME: eb[n].align_roll(Vector(YUP @ (D(0, 0, 1) if abs(unit(TIP[IX[n]] - HEAD[IX[n]])[2]) < .8 else D(0, 1, 0))))


def export():
    import bpy
    from mathutils import Matrix, Vector
    reset(); S = bpy.context.scene; S.render.fps = FPS; S.unit_settings.system = 'METRIC'; z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz'); meta = json.load(open(TMP + '/clips.json')); names = list(clips()); turn = Matrix.Rotation(np.pi / 2, 4, 'X')
    a = bpy.data.armatures.new('WhelpRig'); arm = bpy.data.objects.new('WhelpRig', a); S.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for i, n in enumerate(NAME): e = a.edit_bones.new(n); e.head, e.tail = Vector(YUP @ HEAD[i]), Vector(YUP @ TIP[i]); e.parent = a.edit_bones[NAME[PAR[i]]] if PAR[i] >= 0 else None; e.use_connect = False
    rest_rolls(a.edit_bones); bpy.ops.object.mode_set(mode='OBJECT'); o = uv_object('Whelp', z['V'] @ YUP.T, z['F'], z['UV'].reshape(-1, 2)); m = o.data; m.materials.append(bpy.data.materials.new('M_Whelp_Body')); m.polygons.foreach_set('use_smooth', [True] * len(m.polygons))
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
            j = PAR[i]; loc = np.linalg.inv(np.linalg.inv(Z0[j]) @ Z0[i])[None] @ np.linalg.inv(M[:, j]) @ M[:, i] if j >= 0 else np.linalg.inv(Z0[i])[None] @ M[:, i]; sc = np.linalg.norm(loc[:, :3, :3], axis=1); q = np.array([Matrix(x[:3, :3] / z_).to_quaternion() for x, z_ in zip(loc, sc)])
            for k in range(1, T): q[k] *= np.sign(q[k] @ q[k - 1]) or 1
            for path, val in (('location', loc[:, :3, 3]), ('rotation_quaternion', q), ('scale', sc)):
                for c in range(val.shape[1]): f = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=c, group_name=b); f.keyframe_points.add(T); f.keyframe_points.foreach_set('co', np.stack([np.arange(T, dtype=float), val[:, c]], 1).ravel()); f.keyframe_points.foreach_set('interpolation', [1] * T); f.update()
        slot = ad.action_slot; ad.action = None; tr = ad.nla_tracks.new(); tr.name = n; st = tr.strips.new(n, t0, act); st.name = n
        if slot: st.action_slot = slot
        t0 += T + 10
    S.frame_start, S.frame_end = 1, t0; os.makedirs(DST, exist_ok=True)
    for x in S.objects: x.select_set(x in (arm, o))
    bpy.ops.export_scene.fbx(filepath=DST + '/Whelp.fbx', use_selection=True, object_types={'MESH', 'ARMATURE'}, axis_forward='-Z', axis_up='Y', global_scale=1, apply_scale_options='FBX_SCALE_ALL', bake_space_transform=False, mesh_smooth_type='OFF', use_tspace=False, add_leaf_bones=False, use_armature_deform_only=True, bake_anim=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0, path_mode='STRIP')
    out = {}
    for n in names:
        m = meta[n]; c = dict(length=round(m['frames'] / FPS, 3), loop=m['loop'], hits=[h['window'] for h in m['hits']])
        if m['zone']: far = max(max(h['back'], h['side']) if m['zone'] == 'radial' else h['forward'] for h in m['hits']); c.update(zone=m['zone'], range=round(far, 2), hit_details=[{k: h[k] for k in ('part', 'peak_speed', 'forward', 'back', 'side', 'z')} for h in m['hits']])
        if m['speed']: c['ground_speed'] = m['speed']
        if m['root']: r = m['root']; c['root_motion_forward'] = dict(total=r[-1], fps=FPS, metres=r)
        out[n] = c
    note = dict(units='seconds and metres; range is measured from the origin at the start of the clip', hits='a hit window is the span in which the striking point moves faster than 45% of its peak speed, measured on the exported keys', root_motion_forward='clips are in place: move the monster forward by this curve (one value per frame) and planted feet stay put', ground_speed='move at exactly this speed (scale the clip speed with it) and planted feet stay put')
    json.dump(dict(notes=note, fps=FPS, clips=out), open(DST + '/README_timings.json', 'w'), indent=1)
    note['muzzle'] = 'metres from the origin at each cough, in animal space (left = its own left); spawn the ember there, along direction'; note['pouch_swell'] = 'scale of the throat pouch, one value per frame; drive the emission of the throat with it so it glows before the cough'
    out['Attack_EmberCough'].update(range=.65, range_note='mouth only: the reach of the embers is up to the particle effect', muzzle=meta['Attack_EmberCough']['muzzle'], muzzle_bone='jaw', pouch_swell=dict(fps=FPS, scale=meta['Attack_EmberCough']['pouch'])); out['Stagger']['exposed'] = [.9, 3.6]; json.dump(dict(notes=note, fps=FPS, clips=out), open(DST + '/README_timings.json', 'w'), indent=1)
    info = dict(id='whelp', name='Cinderjaw Whelp', level=3, length_m=1.19, height_m=.69, note='All numbers under stats, speeds, weak_point, loot chances and attacks.damage are untested starting points, not balanced values.', personality='A bully that plays with its food, and sulks when hurt.', backstory='Hatched from an egg the Shardmaw abandoned. It eats hot stone, trying to grow big enough to be noticed.', weapon='Its anvil jaw and a short ember breath', routine='Gnaws glowing rocks, then sleeps on the warm pile.', fight='Jaw slam that hangs in the air too long, tail sweep at anyone behind it, ember cough (the throat glows first). Hitting the glowing throat staggers it.',
                stats=dict(untested=True, maxHealth=260, posture=80, defense=10, attributes=dict(strength=11, agility=6, vitality=10, intelligence=3, perception=7), aggroRadius=8, leashRadius=20, xp=70), speeds=dict(untested=True, wander=meta['Wander']['speed'], chase=meta['Chase']['speed'], turnDegPerSec=170),
                weak_point=dict(untested=True, bone='pouch', radius_m=.11, damageMultiplier=1.8, staggers=dict(clip='Stagger', during='Attack_EmberCough', window=[.9, 1.87], note='a hit on the full throat in this window plays Stagger')),
                attacks=[dict(clip='Attack_JawSlam', damage=34, postureDamage=30, cooldown=5, untested=True), dict(clip='Attack_TailSweep', damage=22, postureDamage=24, cooldown=4, use='player behind or beside', untested=True), dict(clip='Attack_EmberCough', damage=[10, 10, 18], postureDamage=[4, 4, 10], cooldown=8, effect='burn', untested=True)],
                loot=[dict(id='anvil_knuckles', name='Anvil Knuckles', type='gauntlets', effect='heavy punch'), dict(id='ember_gland', name='Ember Gland', type='material', effect='fire upgrade')], materials=dict(M_Whelp_Body=['T_Whelp_BaseColor', 'T_Whelp_Normal', 'T_Whelp_MetallicSmoothness', 'T_Whelp_Emission', 'T_Whelp_AO'], wings='render both faces', emission_strength=EMI), bones=dict(weak_point='pouch', muzzle='jaw', tail_club='tail5'))
    json.dump(info, open(DST + '/Whelp.json', 'w'), indent=1); print('  written', DST, round(os.path.getsize(DST + '/Whelp.fbx') / 1e6, 2), 'MB')


def load_fbx():
    import bpy
    reset(); bpy.context.scene.render.fps = FPS; bpy.ops.import_scene.fbx(filepath=DST + '/Whelp.fbx'); arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); o = next(o for o in bpy.data.objects if o.type == 'MESH'); return arm, o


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
    raw = open(DST + '/Whelp.fbx', 'rb').read(); import re; print('  takes in file', sorted(set(x.decode() for x in re.findall(rb'([A-Za-z_|0-9]+)\x00\x01AnimStack', raw))))
    for n in clips():
        act = play(arm, n); f0, f1 = act.frame_range; err = 0; low = 9; T = len(cl[n + '_Q']) - 1
        for k in sorted({0, T // 5, T // 3, T // 2, T * 3 // 4, T}):
            bpy.context.scene.frame_set(int(round(f0)) + k); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); P = np.empty(len(m.vertices) * 3, F32); e.data.vertices.foreach_get('co', P); M = np.array(e.matrix_world); P = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; R = lbs(z['V'], z['W'], cl[n + '_Q'][k], cl[n + '_p'][k]); err = max(err, np.linalg.norm(P - R, axis=1).max()); low = min(low, P[:, 2].min())
            if n == 'Idle' and k == 0: hd = np.array(arm.matrix_world @ arm.pose.bones['head'].tail); print('  nose at', hd.round(2), 'faces -Y in Blender = +Z in Unity:', bool(hd[1] < -.2))
        print(f'  {n:17s} {(f1 - f0) / FPS:.3f}s  max vertex error against the solver {err * 1000:.2f}mm  lowest vertex {low * 100:.1f}cm')


if __name__ == '__main__': os.makedirs(TMP, exist_ok=True); globals()[sys.argv[1]](*sys.argv[2:])
