"""Skrag, the Lamp Thief: skeleton, skin weights, animation clips, FBX export, checks. Same pipeline as hound_rig.py.
  skrag_rig.py build | anim [Clip,..] | export | verify | sheet Clip:f,f../Clip:f.. out.png [azimuth] [width] [cols]
Caches in $SKRAG_TMP (/tmp/sk): rig.npz, clips.npz. Maths in Blender space (Z up, faces -Y, metres, scaled by K); the FBX is written Y up."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skrag import *
import hound_rig as hr
from hound import MAPS
from hound_rig import D, unit, FPS, Rx, Ry, Rz, E, frame, between, lbs, curve, sines, smooth_weights, YUP
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); DST = os.path.join(HERE, '../../Assets/_Project/Art/Skrag'); K = 1.145; G = 1.6      # K = scale the clips are authored in; G = game scale on top of it, applied to mesh, bones, translations, speeds and hits on the way out (gravity is divided by it)
COUNTS = dict(head=(1590, 2999), body=(1655, 3299), hood=(260, 520), drapes=(499, 1149), crystal=(204, 417), wraps=(156, 439), leather=(150, 300), rope=(208, 440), metal=(635, 1450), wood=(74, 160), teeth=(206, 380), claws=(146, 220), eyes=(54, 100), ember=(19, 30))
hq = lambda *v: (A(*HO) + np.asarray(HR, float) @ D(*v) * HS).astype(float); HRT = np.asarray(HR, float); f8 = lambda v: np.asarray(v, float)

# ---------------------------------------------------------------- skeleton, built on the crouch of the mesh (sculpt units, scaled at the end)
SIDE = {-1: 'R', 1: 'L'}; JOINTS.clear(); CLAWS = []; body(Field(), CLAWS); FJ = {-1: JOINTS[-24:-12], 1: JOINTS[-12:]}                       # 4 fingers x 3 joints
HANDS = {-1: (D(.02, -1, .02), f8(HAFT), 1), 1: (D(-.12, -.85, -.42), D(-.75, -.1, .6), -1)}; THUMB = {-1: ((.034, .034, -.022), (.040, .062, -.040), (.030, .088, -.046)), 1: ((.042, .036, -.016), (.066, .058, -.028), (.078, .084, -.044))}
HF = {}
for s, (d, x, sg) in HANDS.items(): d = unit(d); x = unit(x - d * (x @ d)); HF[s] = (d, x, np.cross(x, d) * sg)
fj = lambda s, k: np.mean([f8(FJ[s][i * 3 + k][0]) for i in range(4)], 0); fw = {-1: unit((-.22, -1, 0)), 1: unit((.42, -1, 0))}; BALL = {s: D(LG[s][2][0], LG[s][2][1], .022) + fw[s] * .118 for s in (-1, 1)}
BONES = [('root', None, D(0, 0, 0), D(0, -.2, 0)), ('pelvis', 'root', D(.004, .10, .455), D(.004, .10, .37)), ('spine1', 'pelvis', D(.004, .10, .475), D(.004, .085, .565)), ('spine2', 'spine1', D(.004, .085, .565), D(0, .045, .655)), ('spine3', 'spine2', D(0, .045, .655), D(0, -.045, .765)), ('neck', 'spine3', D(0, -.045, .765), D(0, -.135, .815)), ('head', 'neck', D(0, -.135, .815), hq(0, -1.1, 0)), ('jaw', 'head', hq(0, .10, -.36), hq(0, -.85, -.85))]
for s in (1, -1):
    n = '.' + SIDE[s]; o, R = ear_frame(s); e = lambda u: hq(*(f8(o) + f8(R)[:, 0] * u)); S_, E_, W_ = map(lambda v: D(*v), SH[s]); H_, K_, N_ = map(lambda v: D(*v), LG[s]); d, x, nn = HF[s]; T0, T1, T2 = (W_ + x * a + d * b + nn * c for a, b, c in THUMB[s])
    BONES += [('ear' + n, 'head', e(.05), e(.70)), ('eartip' + n, 'ear' + n, e(.70), e(1.35)), ('clavicle' + n, 'spine3', D(s * .035, -.045, .755), S_), ('upperarm' + n, 'clavicle' + n, S_, E_), ('forearm' + n, 'upperarm' + n, E_, W_), ('hand' + n, 'forearm' + n, W_, W_ + d * .072), ('fingers1' + n, 'hand' + n, fj(s, 0), fj(s, 1)), ('fingers2' + n, 'fingers1' + n, fj(s, 1), fj(s, 2)), ('thumb' + n, 'hand' + n, T0, T2),
              ('thigh' + n, 'pelvis', H_, K_), ('shin' + n, 'thigh' + n, K_, N_), ('foot' + n, 'shin' + n, N_, BALL[s]), ('toes' + n, 'foot' + n, BALL[s], BALL[s] + fw[s] * .07), ('cape' + n, 'clavicle' + n, D(s * .13, -.03, .775), D(s * .225, -.03, .64))]
BONES += [('cape.B', 'spine3', D(0, .06, .765), D(0, .185, .60)), ('cape.F', 'spine3', D(-.02, -.10, .755), D(-.03, -.17, .63)), ('loinF1', 'pelvis', D(.012, -.03, .49), D(.012, -.06, .38)), ('loinF2', 'loinF1', D(.012, -.06, .38), D(.02, -.07, .27)), ('loinB1', 'pelvis', D(.012, .19, .49), D(.012, .20, .37)), ('loinB2', 'loinB1', D(.012, .20, .37), D(.0, .20, .245)),
          ('weapon', 'hand.R', f8(GRIP), f8(HTOP)), ('chain', 'weapon', f8(HANG), f8(HANG) - D(0, 0, .09)), ('lantern', 'chain', f8(HANG) - D(0, 0, .09), f8(HANG) - D(0, 0, .215))]
NAME = [b[0] for b in BONES]; IX = {n: i for i, n in enumerate(NAME)}; PAR = [IX[b[1]] if b[1] else -1 for b in BONES]; HEAD0 = np.array([b[2] for b in BONES]); TIP0 = np.array([b[3] for b in BONES]); NB = len(BONES); LIFT = D(0, 0, .013); up = lambda v: K * f8(v) + LIFT; HEAD, TIP = up(HEAD0), up(TIP0); HEAD[0], TIP[0] = 0, D(0, -.2, 0); assert NB <= 45
for k, v in dict(NAME=NAME, IX=IX, PAR=PAR, HEAD=HEAD, TIP=TIP, NB=NB).items(): setattr(hr, k, v)                                                                                                # the borrowed helpers read these
HOOKPT = up(HTOP + HUP * .066 + HOUT * .158); LMID = up(f8(HANG) - D(0, 0, .15))


def seg(P, a, b): e = b - a; t = np.clip((P - a) @ e / (e @ e), 0, 1); return np.linalg.norm(P - a - t[:, None] * e, axis=1)


def flesh_weights(V, F):
    rad, dd = [], []
    def put(n, d): rad.append(IX[n]); dd.append(d)
    B = lambda n: (HEAD0[IX[n]], TIP0[IX[n]])
    put('pelvis', seg(V, D(.004, .10, .36), D(.004, .10, .465)) / .10); put('spine1', seg(V, D(.004, .08, .49), D(.004, .07, .555)) / .092); put('spine2', seg(V, D(0, .06, .585), D(0, .035, .645)) / .118); put('spine3', seg(V, D(0, .03, .67), D(0, -.03, .75)) / .125); put('neck', seg(V, D(0, -.07, .785), D(0, -.13, .815)) / .055)
    for s in (-1, 1):
        n = '.' + SIDE[s]; far = 9 * (V[:, 0] * s < -.02)
        for b, r in (('clavicle', .040), ('upperarm', .031), ('forearm', .023), ('thigh', .050), ('shin', .028), ('foot', .030), ('toes', .022)): put(b + n, seg(V, *B(b + n)) / r + far)
        d, x, nn = HF[s]; W = D(*SH[s][2]); put('hand' + n, np.minimum(seg(V, W, W + d * .062), seg(V, W + d * .03 + x * .018, W + d * .06 - x * .018)) / .022 + far); put('thumb' + n, seg(V, *B('thumb' + n)) / .012 + far)
        J = [[f8(FJ[s][i * 3 + k][0]) for k in range(3)] for i in range(4)]; tips = [2 * j[2] - j[1] for j in J]
        put('fingers1' + n, np.min([seg(V, j[0] + (j[1] - j[0]) * .15, j[1]) for j in J], 0) / .0115 + far); put('fingers2' + n, np.min([np.minimum(seg(V, j[1], j[2]), seg(V, j[2], t)) for j, t in zip(J, tips)], 0) / .0110 + far)
    d = np.array(dd); W = np.zeros((len(V), NB)); W[np.arange(len(V)), np.array(rad)[d.argmin(0)]] = 1
    near = np.min([sstep(.13, .05, np.linalg.norm(V - f8(HEAD0[IX[b]]), axis=1)) for b in ('fingers1.L', 'fingers1.R', 'toes.L', 'toes.R')], 0) if 0 else np.max([sstep(.14, .06, np.linalg.norm(V - f8(HEAD0[IX[b]]), axis=1)) for b in ('fingers1.L', 'fingers1.R', 'toes.L', 'toes.R')], 0)
    limb = np.max([sstep(.10, .05, seg(V, *B(b + n))) for b in ('forearm', 'shin') for n in ('.L', '.R')], 0); return smooth_weights(V, F, W, .040 - .016 * limb * (1 - near) - .029 * near)


def head_mix(V, W, far=2.6):
    q = (V - f8(HO)) @ HRT / HS; W = W.copy(); H = np.zeros((len(V), NB)); c = D(0, .10, -.36); a = -(q[:, 1] - c[1]); m = f8(mouth_z(q[:, 0])); line = c[2] + (m - c[2]) * np.clip(a / .85, 0, 1.3)
    jw = sstep(.05, -.07, q[:, 2] - line) * sstep(.10, .42, a) * (np.abs(q[:, 0]) < .8); H[:, IX['jaw']] = jw; H[:, IX['head']] = 1 - jw; t = sstep(-1.05, -.35, (q[:, 2] - .55 * q[:, 1])) * sstep(1.55, .9, q[:, 1]) * (V[:, 1] < -.05); t = np.maximum(t, (q[:, 1] < -.15) & (q[:, 2] > -1.35)); W = W * (1 - t)[:, None] + H * t[:, None]
    for s in (-1, 1):
        o, R = ear_frame(s); u = (q - f8(o)) @ f8(R)[:, 0]; side = (q[:, 0] * s > .55) & (np.linalg.norm(q, axis=1) > .80) & (np.linalg.norm(q, axis=1) < far) & (q[:, 2] > -.75); w1 = sstep(.06, .36, u) * side; w2 = sstep(.40, 1.25, u) * side
        W *= (1 - w1)[:, None]; W[:, IX['ear.' + SIDE[s]]] += w1 * (1 - w2); W[:, IX['eartip.' + SIDE[s]]] += w1 * w2
    return W


def top4(W): W = np.maximum(W, 0); W[W < .02] = 0; k = np.argsort(-W, 1)[:, :4]; X = np.zeros_like(W); np.put_along_axis(X, k, np.take_along_axis(W, k, 1), 1); return X / X.sum(1, keepdims=True)


def skin(V, F):
    """V in sculpt units. Every part gets its own rule; hard parts move as one piece."""
    o = np.cumsum([0] + [c[0] for c in COUNTS.values()]); fo = np.cumsum([0] + [c[1] for c in COUNTS.values()]); S = {p: slice(o[i], o[i + 1]) for i, p in enumerate(COUNTS)}; Fp = {p: F[fo[i]:fo[i + 1]] - o[i] for i, p in enumerate(COUNTS)}; W = np.zeros((len(V), NB))
    def comps(p): v = V[S[p]]; f = Fp[p]; n, l = connected_components(coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(len(v),) * 2), directed=False); return v, l, n
    b = V[S['body']]; wb = flesh_weights(b, Fp['body']); wB = head_mix(b, wb); W[S['body']] = wB; h = V[S['head']]; tb = cKDTree(b); wH = head_mix(h, wb[tb.query(h, 4)[1]].mean(1), 9); W[S['head']] = wH; allv, allw = np.vstack([b, h]), np.vstack([wB, wH]); ta = cKDTree(allv)
    def near(v, k): d, i = ta.query(v, k); w = 1 / (d + .006) ** 2; return (allw[i] * w[..., None]).sum(1) / w.sum(1)[:, None]
    for p, k in (('wraps', 3), ('leather', 10), ('rope', 12)): d, i = tb.query(V[S[p]], k); W[S[p]] = wB[i].mean(1)
    for p in ('rope', 'leather'): w = W[S[p]]; [w.__setitem__((slice(None), IX[a + x]), 0) for a in ('thigh', 'upperarm', 'clavicle') for x in ('.L', '.R')]; w[w.sum(1) < 1e-3, IX['pelvis']] = 1; W[S[p]] = w / w.sum(1, keepdims=True)
    W[S['eyes'], IX['head']] = 1; W[S['ember'], IX['lantern']] = 1; W[S['wood'], IX['weapon']] = 1; W[S['crystal'], IX['clavicle.L']] = 1
    v, l, n = comps('teeth'); low = 0
    for i in range(n):                                                                       # the lower teeth are rooted below the lip line
        m = l == i; jaw = ((v[m] - f8(HO)) @ HRT / HS)[:, 2].min() < -.73; low += jaw; W[S['teeth'].start + np.flatnonzero(m), IX['jaw' if jaw else 'head']] = 1
    v, l, n = comps('claws')
    for i in range(n): c = v[l == i].mean(0); W[S['claws'].start + np.flatnonzero(l == i), min((seg(c[None], *(p + (TIP0[IX[b + x]] - HEAD0[IX[b + x]]) * e for p, e in ((HEAD0[IX[b + x]], .3), (HEAD0[IX[b + x]], 1.6))))[0], IX[b + x]) for b in ('fingers2', 'thumb', 'toes') for x in ('.L', '.R'))[1]] = 1
    v, l, n = comps('metal'); rr = np.linalg.norm((v - f8(HANG))[:, :2], axis=1); dz = HANG[2] - v[:, 2]; lamp = (rr < .046) & (dz > .012) & (dz < .26); gun = seg(v, f8(GRIP), f8(HTOP + HUP * .1)) < .24; idx = np.arange(len(v)) + S['metal'].start
    for i in range(n):
        m = l == i
        if gun[m].all(): L = lamp & m; W[idx[L & (dz < .088)], IX['chain']] = 1; W[idx[L & (dz >= .088)], IX['lantern']] = 1; W[idx[m & ~lamp], IX['weapon']] = 1
        else: W[idx[m]] = near(v[m], 6).mean(0)
    v = V[S['hood']]; bk = sstep(-.06, .10, v[:, 1]); W[S['hood'], IX['spine3']] = .62 + .38 * bk; W[S['hood'], IX['neck']] = .38 * (1 - bk)
    # cloth: held by the body at the top, by its own bones towards the hem
    v = V[S['drapes']]; w = np.zeros((len(v), NB)); wn = near(v, 10); man = v[:, 2] > .52; x, y = v[:, 0], v[:, 1] + .04; r = np.hypot(x, y); g = sstep(.075, .20, r); an = np.arctan2(y, x); base = wn.copy(); base[:, [IX['head'], IX['jaw'], IX['neck']]] *= .3; base[:, IX['spine3']] += .25; base /= base.sum(1, keepdims=True)
    lob = lambda c, wd: np.exp(-(((an - c + np.pi) % (2 * np.pi) - np.pi) / wd) ** 2); cb, cf, cr, cl = lob(np.pi / 2, .75), lob(-np.pi / 2, .6), lob(np.pi, .7), lob(0, .7); cs = cb + cf + cr + cl + 1e-6; free = g * .72
    w += base * (1 - free)[:, None]
    for n_, c in (('cape.B', cb), ('cape.F', cf), ('cape.R', cr), ('cape.L', cl)): w[:, IX[n_]] += free * c / cs
    dn = (.49 - v[:, 2]).clip(0); a1, a2 = sstep(0, .06, dn), sstep(.08, .16, dn); lo = np.zeros_like(w); fr = v[:, 1] < .07; side = np.clip(v[:, 0] / .085, -1, 1); th = .30 * a1 * np.abs(side) * sstep(.26, .10, dn)
    for n_, m in (('loinF', fr), ('loinB', ~fr)): lo[m, IX[n_ + '1']] = (a1 * (1 - a2))[m]; lo[m, IX[n_ + '2']] = (a1 * a2)[m]
    lo[:, IX['pelvis']] = 1 - a1; lo *= (1 - th)[:, None]; lo[:, IX['thigh.L']] += th * (side > 0); lo[:, IX['thigh.R']] += th * (side < 0); w[~man] = lo[~man]; W[S['drapes']] = w; print('  lower teeth', low); return top4(W), S


def build():
    import bpy
    from PIL import Image
    reset(); bpy.ops.import_scene.fbx(filepath=OUT + '/Skrag.fbx'); o = next(x for x in bpy.data.objects if x.type == 'MESH'); m = o.data; M = np.array(o.matrix_world); V = np.array([v.co for v in m.vertices]) @ M[:3, :3].T + M[:3, 3]; F = np.array([p.vertices[:] for p in m.polygons]); UV = np.array([l.uv for l in m.uv_layers[0].data]).reshape(-1, 3, 2)
    assert len(V) == sum(c[0] for c in COUNTS.values()) and len(F) == sum(c[1] for c in COUNTS.values()), (len(V), len(F)); W, S = skin(V, F); crown = V[S['head']][np.abs(V[S['head']][:, 0]) < .1][:, 2].max()
    np.savez(TMP + '/rig.npz', V=up(V), F=F, UV=UV, W=W); print('  tris', len(F), 'bones', NB, 'max influences', (W > 0).sum(1).max(), 'crown', round(crown * K, 3), 'top of all', round(V[:, 2].max() * K, 3), 'lowest', round(V[:, 2].min() * K, 3))
    os.makedirs(DST, exist_ok=True); src = lambda n: Image.open(f'{OUT}/Skrag_{n}.png').convert('RGB')
    for n in ('BaseColor', 'Normal', 'Emission'): src(n).save(f'{DST}/T_Skrag_{n}.png')
    q = np.asarray(src('ORM')); Image.fromarray(np.dstack([q[..., 2]] * 3 + [255 - q[..., 1]])).save(f'{DST}/T_Skrag_MetallicSmoothness.png'); Image.fromarray(q[..., 0]).save(f'{DST}/T_Skrag_AO.png')


# ---------------------------------------------------------------- pose solver
rod = lambda ax, a: Rot.from_rotvec(unit(ax) * np.radians(a)).as_matrix()
def part(q, k): return Rot.from_rotvec(Rot.from_matrix(q).as_rotvec() * k).as_matrix()
def mixr(a, b, k): return a if k <= 0 else b if k >= 1 else a @ part(a.T @ b, k)
H = lambda n: HEAD[IX[n]]
FEET = [1, -1]; HOME = {s: D(BALL[s][0], BALL[s][1], 0) * K for s in FEET}; FY = {s: np.degrees(np.arctan2(fw[s][0], -fw[s][1])) for s in FEET}
BASE = dict(x=0, y=0, z=0, P=0, Y=0, R=0, F=0, B=0, T=0, np=0, ny=0, hp=0, hy=0, hr=0, jaw=0, ear=0, earR=0, sh=0, rx=0, ry=0, rz=0, wp=0, wy=0, wr=0, ws=0, rel=0, lx=0, ly=0, lz=0, lp=0, lw=0, lr=0, lel=0, fl=0, fr=0, lg=0, drag=3, W=0, A1=0, A2=0, A3=.8, W1=0, W2=0, W3=0, two=0, pin=0, tug=0, LW=0, L1=0, L2=0, L3=.8, L4=0, L5=0, L6=0, gz=0, wd=0, dx=0, dy=0, dz=0, dp=0, dw=0, dr=0, ds=0, g=0)
def hinge(a, b, c): u = unit(c - a); w = (b - a) - u * ((b - a) @ u); return unit(w)
REST = {(k, s): hinge(*(H(n + '.' + SIDE[s]) for n in c)) for k, c in (('arm', ('upperarm', 'forearm', 'hand')), ('leg', ('thigh', 'shin', 'foot'))) for s in FEET}
WRIST = 62; BUTT = up(GRIP - HAFT * .29); STEEL = [up(q) for q in (GRIP - HAFT * .29, HTOP + HUP * .10 + HOUT * .06, HTOP + HUP * .094 + HOUT * .112, HTOP + HUP * .066 + HOUT * .165, HTOP + HUP * .018 + HOUT * .192, HTOP - HUP * .034 + HOUT * .19, HTOP - HUP * .072 + HOUT * .176)]


# world-space arm control (W, LW): A1 yaw, A2 pitch, A3 extension of the arm from the shoulder; W1 yaw, W2 pitch, W3 roll of the haft. Zero = haft forward, hook down; W2 -90 = haft up, hook forward; W3 -90 = hook leads a sweep to his left
f3 = lambda a, b: np.stack([a, b, np.cross(a, b)], 1); HO_ = unit(f8(HOUT) - f8(HAFT) * (f8(HOUT) @ f8(HAFT))); CAN = f3(D(0, -1, 0), D(0, 0, -1)) @ f3(unit(HAFT), HO_).T; CANL = f3(D(0, -1, 0), D(-1, 0, 0)) @ f3(*HF[1][:2]).T
ARM = sum(np.linalg.norm(H(b + '.R') - H(a + '.R')) for a, b in (('upperarm', 'forearm'), ('forearm', 'hand'))); OFF = (H('weapon') - H('hand.R')); OFF = D(*(OFF @ v for v in HF[-1])); polar = lambda y, p, e: E(p, y) @ D(0, -1, 0) * e * ARM
def clampr(q, a): v = Rot.from_matrix(q).as_rotvec(); m = np.degrees(np.linalg.norm(v)); return q if m <= a else Rot.from_rotvec(v * a / m).as_matrix()


class Solver:
    def __init__(s): s.st = {}; s.log = []; s.pinned = None; s.butt = False
    def spring(s, k, t, w, z, n=6):
        t = f8(t); dt = 1 / FPS
        if k not in s.st: s.st[k] = [t.copy(), np.zeros_like(t), t.copy()]
        x, v, old = s.st[k]; h = dt / n
        for i in range(n): g = old + (t - old) * (i + 1) / n; v = v + h * (w * w * (g - x) - 2 * z * w * (v - .6 * (t - old) / dt)); x = x + h * v
        s.st[k] = [x, v, t.copy()]; return x
    def two(s, Q, p, names, q_root, target, pole, tag):
        """Two-bone IK; returns the reached end point."""
        a, b, c = (IX[n] for n in names); root = p[a]; L1, L2 = np.linalg.norm(HEAD[b] - HEAD[a]), np.linalg.norm(HEAD[c] - HEAD[b]); v = target - root; dist = np.linalg.norm(v); u = v / dist; lim = .997 * (L1 + L2)
        if dist > lim + .001: s.log.append((tag, round((dist - lim) * 100, 1)))
        dist = np.clip(dist, abs(L1 - L2) + .06, lim); w = unit(pole - u * (pole @ u)); co = (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist); e = root + (u * co + w * np.sqrt(max(0, 1 - co * co))) * L1; end = root + u * dist; n1 = np.cross(w, u); u0 = unit(HEAD[c] - HEAD[a]); w0 = hinge(HEAD[a], HEAD[b], HEAD[c]); n0 = np.cross(w0, u0)
        Q[a] = frame(e - root, n1) @ frame(HEAD[b] - HEAD[a], n0).T; Q[b] = frame(end - e, n1) @ frame(HEAD[c] - HEAD[b], n0).T; p[b], p[c] = e, end; return end
    def pose(s, c, feet, world=0):
        Q = np.tile(np.eye(3), (NB, 1, 1)); p = HEAD.copy(); W = D(0, -world, 0)
        def child(n, q): i = IX[n]; j = PAR[i]; Q[i] = q; p[i] = p[j] + Q[j] @ (HEAD[i] - HEAD[j])
        def swing(n, qt, w, z, lim=60, tw=1):                                                  # the bone tip chases its target on a spring, in world space
            b = IX[n]; child(n, qt); t = TIP[b] - HEAD[b]; L = np.linalg.norm(t); d0 = unit(qt @ t); x = s.spring(n, p[b] + qt @ t + W, w, z) - W; d = unit(x - p[b]); a = np.degrees(np.arccos(np.clip(d @ d0, -1, 1)))
            if a > lim: d = unit(d0 * np.sin(np.radians(a - lim)) + d * np.sin(np.radians(lim)))
            Q[b] = between(d0, d) @ qt; s.st[n][0] = p[b] + d * L + W; return d
        i = IX['pelvis']; Q[i] = E(c['P'], c['Y'], c['R']); p[i] = HEAD[i] + D(c['x'], c['y'], c['z']); cum = Q[i]
        for n, f in (('spine1', .28), ('spine2', .36), ('spine3', .36)): cum = E(c['P'] + c['F'] * (f + (.28 if n != 'spine1' else 0) + (.36 if n == 'spine3' else 0)), c['Y'] + c['B'] * dict(spine1=.28, spine2=.64, spine3=1)[n], c['R'] + c['T'] * dict(spine1=.28, spine2=.64, spine3=1)[n]); child(n, cum)
        q3 = Q[IX['spine3']]; cp, cy, cr = c['P'] + c['F'], c['Y'] + c['B'], c['R'] + c['T']; gz = c['gz']; a = s.spring('nk', (c['np'] + (.55 - .2 * gz) * cp, .45 * c['ny'] + (.7 - .25 * gz) * cy, (.6 - .3 * gz) * cr), 34, .65); child('neck', E(*a)); a = s.spring('hd', (c['hp'] + .15 * (1 - gz) * cp, c['ny'] + c['hy'] + .3 * (1 - gz) * cy, c['hr'] + .3 * (1 - gz) * cr), 30, .55); qh = E(*a); child('head', qh); child('jaw', qh @ HRT @ Rx(c['jaw']) @ HRT.T)
        for sg in FEET: n = '.' + SIDE[sg]; e = c['ear'] + (c['earR'] if sg < 0 else 0); child('ear' + n, qh); swing('ear' + n, qh @ Rz(-sg * e * .7) @ Ry(-sg * e), 30, .45, 22); swing('eartip' + n, Q[IX['ear' + n]], 20, .38, 20)
        # arms: hand targets live in the chest frame, so the torso carries them
        def arm(sg, tgt, qh_, el, tag):
            n = '.' + SIDE[sg]; cl = IX['clavicle' + n]; S0 = p[IX['spine3']] + q3 @ (H('upperarm' + n) - H('spine3')); r0 = q3 @ (H('hand' + n) - H('upperarm' + n)); child('clavicle' + n, part(between(r0, tgt - S0), .22) @ q3 @ Ry(-sg * c['sh'])); child('upperarm' + n, q3); root = p[IX['upperarm' + n]]; u = unit(tgt - root); pole = rod(u, el) @ (part(between(r0, tgt - S0), .8) @ q3 @ REST['arm', sg])
            end = s.two(Q, p, [b + n for b in ('upperarm', 'forearm', 'hand')], q3, tgt, pole, tag); fa, ha = IX['forearm' + n], IX['hand' + n]; rel = Rot.from_matrix(Q[fa].T @ qh_).as_rotvec(); an = np.degrees(np.linalg.norm(rel)); ax = unit(HEAD[ha] - HEAD[fa]); q = Rot.from_rotvec(rel).as_quat(); tw = 2 * np.degrees(np.arctan2(q[:3] @ ax, q[3])); t0 = s.st.get('tw' + tag, 0); tw = t0 + (tw - t0 + 180) % 360 - 180; tw = tw if abs(tw) < 300 else (tw + 180) % 360 - 180; s.st['tw' + tag] = tw; bend = rod(ax, tw).T; sw = Rot.from_matrix(Q[fa].T @ qh_ @ bend).as_rotvec(); sa = np.degrees(np.linalg.norm(sw))
            if sa > WRIST: s.log.append((tag + 'wrist', round(sa - WRIST))); sw = sw * WRIST / sa
            Q[ha] = Q[fa] @ Rot.from_rotvec(sw).as_matrix() @ rod(ax, tw); Q[fa] = Q[fa] @ rod(ax, tw * .55); s.tw = max(getattr(s, 'tw', 0), abs(tw)); return n
        def fingers(n, sg, k): d, x, nn = HF[sg]; ax = np.cross(nn, d); qh_ = Q[IX['hand' + n]]; child('fingers1' + n, qh_ @ rod(ax, k)); child('fingers2' + n, qh_ @ rod(ax, 2 * k)); child('thumb' + n, qh_ @ rod(ax, .5 * k))
        tgt = lambda n, o: p[IX['spine3']] + q3 @ (H(n) + o - H('spine3'))
        w = IX['weapon']; ng = len(s.log)
        sh_ = lambda n: p[IX['spine3']] + q3 @ (H('upperarm' + n) - H('spine3')); m_ = c['W']
        if c['pin'] > 0 and s.pinned is None:                                                  # the hook bites the floor here and stays exactly there while the body works on it
            q = E(-80 if s.butt else 50, c['W1'], c['W3']) @ CAN; s.pt = BUTT if s.butt else HOOKPT; o = sh_('.R') + polar(c['A1'], c['A2'], c['A3']) + q @ (H('weapon') - H('hand.R')); o[2] += (.012 if s.butt else -.045) - (o + q @ (s.pt - H('weapon')))[2]; s.pinned = (q, o + W)
        for k in range(45):                                                                    # the haft rides up instead of going through the floor
            del s.log[ng:]; ht, hq_ = tgt('hand.R', D(c['rx'], c['ry'], c['rz'] + .006 * k)), q3 @ E(c['wp'] - 1.5 * k, c['wy'], c['wr']) @ rod(HAFT, c['ws'])
            if m_ > 0: qn = E(c['W2'] - 1.5 * k, c['W1'], c['W3']) @ CAN; ht = ht * (1 - m_) + (sh_('.R') + polar(c['A1'], c['A2'], c['A3']) + D(0, 0, .004 * k)) * m_; hq_ = mixr(hq_, qn, m_)
            if c['pin'] > 0: tp = s.pinned[1] - W + s.pinned[0] @ (s.pt - H('weapon')); qn = Rz(c['W1']) @ Rx(c['tug']) @ Rz(-c['W1']) @ s.pinned[0]; pw = tp - qn @ (s.pt - H('weapon')); ht = ht * (1 - c['pin']) + (pw - qn @ (H('weapon') - H('hand.R'))) * c['pin']; hq_ = mixr(hq_, qn, c['pin'])
            n = arm(-1, ht, hq_, c['rel'], 'R'); qh_ = Q[IX['hand.R']]; child('weapon', qh_ @ part(clampr(qh_.T @ hq_, 35), max(m_, c['pin'])))
            if c['wd'] > .5 or c['pin'] > .97 or min((p[w] + Q[w] @ (q - HEAD[w]))[2] for q in STEEL) > .022: break
        fingers(n, -1, c['fr'])
        if c['pin'] > 0: Q[w] = mixr(Q[w], qn, c['pin']); p[w] = p[w] * (1 - c['pin']) + pw * c['pin']
        if c['wd'] > 0: Q[w] = mixr(Q[w], E(c['dp'], c['dw'], c['dr']) @ rod(HAFT, c['ds']), c['wd']); p[w] = p[w] * (1 - c['wd']) + (D(c['dx'], c['dy'], c['dz'])) * c['wd']
        s.lamp(Q, p, W, child, c)
        b = IX['hand.L']; t = tgt('hand.L', D(c['lx'], c['ly'], c['lz'])); lm = p[IX['lantern']] + Q[IX['lantern']] @ (LMID - H('lantern')); t = t + (lm + q3 @ D(.075, .05, -.035) - t) * c['lg']; ql = q3 @ E(c['lp'], c['lw'], c['lr'])
        if c['LW'] > 0: t = t * (1 - c['LW']) + (sh_('.L') + polar(c['L1'], c['L2'], c['L3'])) * c['LW']; ql = mixr(ql, E(c['L5'], c['L4'], c['L6']) @ CANL, c['LW'])
        if c['two'] > 0: hf = Q[w] @ unit(HAFT); gp = p[w] - hf * .165; d_ = unit(gp - sh_('.L')); d_ = unit(d_ - hf * (d_ @ hf)); o_ = s.st.get('d2', d_); o_ = unit(o_ - hf * (o_ @ hf)); d_ = part(between(o_, d_), min(1, 26 / max(np.degrees(np.arccos(np.clip(o_ @ d_, -1, 1))), 1e-3))) @ o_; s.st['d2'] = d_; q2 = f3(d_, hf) @ f3(*HF[1][:2]).T; t = t * (1 - c['two']) + (gp - q2 @ (HF[1][0] * OFF[0] + HF[1][2] * OFF[2])) * c['two']; ql = mixr(ql, q2, c['two'])
        ng = len(s.log); f1, f2 = IX['fingers1.L'], IX['fingers2.L']
        for k in range(60):                                                                    # the free hand rests on the floor, never in it
            del s.log[ng:]; n = arm(1, t + D(0, 0, .005 * k), ql, c['lel'], 'L'); fingers(n, 1, c['fl'])
            if min(p[f1][2] - .022, (p[f2] + Q[f2] @ (TIP[f2] - HEAD[f2]) * 1.9)[2] - .010, p[IX['hand.L']][2] - .03) > 0: break
        for sg, ft in zip(FEET, feet): s.leg(sg, ft, Q, p, child, c)
        # cloth
        for n, w_, z, gr in (('cape.B', 15, .42, .45), ('cape.F', 15, .42, .5), ('cape.L', 16, .45, .3), ('cape.R', 14, .40, .3)):
            j = PAR[IX[n]]; q = Q[j]
            if n in ('cape.L', 'cape.R'): q = part(Q[IX['upperarm' + n[4:]]] @ q.T, .42) @ q
            d = TIP[IX[n]] - HEAD[IX[n]]; swing(n, between(q @ d, unit(q @ d) * (1 - gr) + unit(d) * gr) @ q, w_, z, 32)
        th = [np.degrees(np.arctan2(-(q @ d)[1], -(q @ d)[2])) - np.degrees(np.arctan2(-d[1], -d[2])) for q, d in ((Q[IX['thigh.' + a]], TIP[IX['thigh.' + a]] - H('thigh.' + a)) for a in 'LR')]; up, bk = max(max(th), 0) * .8, min(min(th) + 25, 0) * .5; qp = Q[IX['pelvis']]
        for n, a, lim in (('loinF', -up, 35), ('loinB', -bk + .3 * up * 0, 40)):
            def floor(b):                                                                      # cloth that reaches the ground folds along it, backwards when he lies on his front
                dd = Q[b] @ (TIP[b] - HEAD[b]); L = np.linalg.norm(dd); prone = sstep(6, 24, c['P']); lo_ = .03 + .02 * prone
                if p[b][2] + dd[2] < lo_: zz = np.clip(lo_ - p[b][2], -L * .98, L * .6); hh = unit(np.r_[dd[:2] * (1 - prone) * .5 + D(0, 1 if n == 'loinB' else 2 * prone - 1) * .05, 0]) * np.sqrt(L * L - zz * zz); Q[b] = between(dd, D(hh[0], hh[1], zz)) @ Q[b]
            d = TIP[IX[n + '1']] - H(n + '1'); q = Rz(c['Y']) @ Rx(a + .35 * c['P']) @ Ry(.4 * c['R']); swing(n + '1', q, 17, .42, lim); floor(IX[n + '1']); q = Q[IX[n + '1']]; d = TIP[IX[n + '2']] - H(n + '2'); q = between(q @ d, unit(q @ d) * .55 + D(0, 0, -.45)) @ q; swing(n + '2', q, 13, .36, 40); floor(IX[n + '2'])
        return Q, p
    def lamp(s, Q, p, W, child, c, below=lambda o, m: o if o[2] <= m else np.r_[o[:2] / max(np.linalg.norm(o[:2]), 1e-6) * np.sqrt(max(0, 1 - m * m)), m]):
        """A real pendulum: mass on a chain, gravity, light air drag; kept off the haft, the hook tip and the floor."""
        w = IX['weapon']; hang = p[w] + Q[w] @ (H('chain') - H('weapon')) + W; L = H('chain')[2] - LMID[2]; at = lambda q: p[w] + Q[w] @ (up(q) - H('weapon')) + W; segs = [(at(GRIP - HAFT * .25), at(HTOP)), (at(HTOP + HUP * -.034 + HOUT * .19), at(HTOP + HUP * .03 + HOUT * .18))]
        if 'lamp' not in s.st: s.st['lamp'] = [hang - D(0, 0, L), D(0, 0, 0), hang, segs]
        x, v, h0, sg0 = s.st['lamp']; N = 24; dt = 1 / FPS / N; drag = c['drag'] + 14 * c['lg']; off = x - h0
        for i in range(N):
            k = (i + 1) / N; h = h0 + (hang - h0) * k; v = v + (D(0, 0, -9.8 / G) - drag * v) * dt; y = x + v * dt
            for _ in range(2):
                y = h + unit(y - h) * L
                for (a, b), (a0, b0) in zip(segs, sg0): a, b = a0 + (a - a0) * k, b0 + (b - b0) * k; e = b - a; t = np.clip((y - a) @ e / (e @ e), 0, 1); o = y - a - e * t; r = np.linalg.norm(o); y = y + o / max(r, 1e-6) * max(0, .056 - r)
                if y[2] < min(.075, h[2] + .3 * L): y[2] = min(.075, h[2] + .3 * L); y[:2] = x[:2] + (y[:2] - x[:2]) * .8
            o = unit(y - h); o0 = unit(off); an = np.degrees(np.arccos(np.clip(o @ o0, -1, 1))); mx = 32 / N                          # never faster than 32 degrees a frame: readable, and safe for key interpolation
            if an > mx: o = Rot.from_rotvec(unit(np.cross(o0, o) + 1e-12) * np.radians(mx)).as_matrix() @ o0
            o = below(o, float(np.clip((.075 - h[2]) / L, -.55, .3)))
            y = h + o * L; off = o * L; v = (y - x) / dt; x = y
        s.st['lamp'] = [x, v, hang, segs]; d = unit(x - hang); child('chain', between(D(0, 0, -1), d)); x2 = s.spring('lamp2', d, 26, .32); x2 = unit(d + np.clip(unit(x2) - d, -.35, .35)); child('lantern', between(D(0, 0, -1), below(x2, float(np.clip((.075 - hang[2]) / L, -.55, .3)))))
    def leg(s, sg, t, Q, p, child, c):
        n = '.' + SIDE[sg]; child('thigh' + n, Q[IX['pelvis']]); root = p[IX['thigh' + n]]; ball = D(t['x'], t['y'], t['z']); G = lambda h, yaw=t['yaw']: Rz(yaw + FY[sg]) @ Rx(h) @ Rz(-FY[sg]); B0 = HOME[sg]; N0 = H('foot' + n); L = .996 * sum(np.linalg.norm(HEAD[IX[b + n]] - HEAD[IX[a + n]]) for a, b in (('thigh', 'shin'), ('shin', 'foot'))); ank = lambda h: ball + G(h) @ (N0 - B0); h = t['h']
        while np.linalg.norm(ank(h) - root) > L and h < 75: h += .5                              # the heel comes up by itself when the leg runs out of length
        pole = part(Rz(t['yaw'] * .5 + c['Y'] * .5), 1) @ (Q[IX['pelvis']] @ Rz(-c['Y'])) @ REST['leg', sg] if t.get('lay', 0) == 0 else Q[IX['pelvis']] @ REST['leg', sg]
        s.two(Q, p, [b + n for b in ('thigh', 'shin', 'foot')], None, ank(h), pole, 'foot' + n); qf = G(h); qs = Q[IX['shin' + n]] @ Rx(t.get('lay', 0) * 62); Q[IX['foot' + n]] = mixr(qf, qs, t.get('lay', 0)); child('toes' + n, mixr(G(0) @ Rz(FY[sg]) @ Rx(t['t'] if t['z'] > 1e-6 else min(t['t'], 0)) @ Rz(-FY[sg]), qs, t.get('lay', 0)))


# ---------------------------------------------------------------- clips
def gait(phase, T, v, duty, reach, lift, x=0, yaw=0, heel=42):
    st = duty * T / FPS * v; per = T / FPS * v
    def f(t):
        q = (t / T - phase) % 1
        if q < duty: u = q / duty; return dict(x=x, y=-reach + per * q, z=0, h=heel * sstep(.55, 1, u), t=0, yaw=yaw)
        u = (q - duty) / (1 - duty); a, b = -reach + st, -reach; tn = per * (1 - duty) * .75; y = (2 * u ** 3 - 3 * u ** 2 + 1) * a + (u ** 3 - 2 * u ** 2 + u) * tn + (-2 * u ** 3 + 3 * u ** 2) * b + (u ** 3 - u ** 2) * tn
        return dict(x=x, y=y, z=lift * np.sin(np.pi * u ** .85) ** 1.2, h=heel * (1 - sstep(.1, .75, u)) - 12 * np.sin(np.pi * sstep(.55, 1, u)), t=18 * np.sin(np.pi * min(1, u / .6)) - 14 * np.sin(np.pi * sstep(.5, 1, u)), yaw=yaw)
    return f


class Clip:
    def __init__(s, frames, loop=False, speed=0, **ch): T = s.T = frames; s.loop, s.v = loop, speed; s.ch = {k: (x if callable(x) else curve(x, T, loop)) for k, x in {**{k: [(0, b)] for k, b in BASE.items()}, **ch}.items()}; s.feet = [None, None]; s.k = [{q: [(0, 0)] for q in ('x', 'y', 'z', 'h', 't', 'lay', 'yaw')} for _ in FEET]; s.strike = []; s.ground = False; s.zone = None
    def step(s, i, a, b, dy, dx=0, lift=.07, yaw=None, heel=28):
        k = s.k[i]; y0, x0, w0 = k['y'][-1][1], k['x'][-1][1], k['yaw'][-1][1]; L = b - a; k['y'] += [(a, y0), (a + L * .15, y0 + (-dy - y0) * .06), (b - L * .12, -dy - (-dy - y0) * .03), (b, -dy)]; k['x'] += [(a, x0), (b, dx)]; k['z'] += [(a, 0), (a + L * .45, lift), (b, 0)]; k['h'] += [(a - 2, k['h'][-1][1]), (a + L * .15, heel), (a + L * .5, heel * .4), (b - L * .12, -9), (b + 1.5, 0)]; k['t'] += [(a, 0), (a + L * .3, 15), (b - L * .2, -12), (b, 0)]; k['yaw'] += [(a, w0), (b, w0 if yaw is None else yaw)]; return s
    def key(s, i, **kw):
        for c, v in kw.items(): s.k[i][c] = [q for q in s.k[i][c] if q[0] < v[0][0]] + list(v)
        return s
    def solve(s):
        S = Solver(); S.butt = getattr(s, 'butt', False); F = [{c: curve(v, s.T) for c, v in k.items()} for k in s.k]; out = []; log = {}
        pre = list(range(-s.T * max(3, -(-150 // s.T)), 0)) if s.loop else [0] * 60
        for t in pre + list(range(s.T + 1)):
            c = {k: f(t) for k, f in s.ch.items()}; ft = []
            for i, sg in enumerate(FEET): d = dict(s.feet[i](t)) if s.feet[i] else {k: q(t) for k, q in F[i].items()}; d['x'] += HOME[sg][0]; d['y'] += HOME[sg][1] + c['g']; ft.append(d)
            keep = {k: v if np.isscalar(v) else [np.copy(x) if not isinstance(x, list) else x for x in v] for k, v in S.st.items()}; wd = c['g'] + s.v * t / FPS; Q, p = S.pose(c, ft, wd)
            if s.ground and t >= 0:
                k = min(max(t - 40, 0) / 8, 1) if s.ground == 'lie' else 0; lo = min(lbs(GV, GW, Q, p)[:, 2].min(), lbs(AV, AW, Q, p)[:, 2].min() + .08 * (1 - k)) - .001 + .035 * k
                if lo < 0: c['z'] -= lo; S.st = keep; Q, p = S.pose(c, ft, wd)
            out.append((Q, p, c['g'], ft))
            for a, b in S.log if t >= 0 else []: log[a] = max(log.get(a, (0, 0)), (b, t))
            S.log = []
        out = out[len(pre):]; s.bad = log; s.Q, s.p, s.g = (np.array([o[i] for o in out]) for i in range(3)); s.ft = [o[3] for o in out]; return s


# the fighting stance every combat clip starts and ends in: left foot forward, both hands on the hook, haft from left hip past the right shoulder
GD = dict(W=1, two=1, gz=1, z=.030, F=0, P=1, Y=-14, B=-12, A1=12, A2=42, A3=.76, W1=-59, W2=-56, W3=-50, jaw=6, ear=-14, sh=4, hp=-2); IDLE = dict(z=-.008, F=2, sh=2, jaw=1)
LAG = {**dict.fromkeys(('P', 'Y', 'R', 'x', 'y', 'z'), -.6), **dict.fromkeys(('A1', 'A2', 'A3'), .4), **dict.fromkeys(('W1', 'W2', 'W3'), 1), **dict.fromkeys(('L1', 'L2', 'L3', 'L4', 'L5', 'jaw', 'ear'), .8)}
def seq(T, poses, WD=False, **ch):
    """Pose to pose: [(frame, changes to the pose before)]; a dict built on GD resets to the stance. Hips lead, then chest, arm, haft."""
    P = []; cur = {**dict(LW=0, L1=30, L2=30, L3=.75), **poses[0][1]}
    for f, d in poses: cur = {**BASE, **{k: cur[k] for k in ('L1', 'L2', 'L3', 'L4', 'L5', 'L6', 'A1', 'A2', 'A3', 'W1', 'W2', 'W3') if k in cur}, **d} if all(d.get(k) == GD[k] for k in ('W', 'A1', 'W1', 'W3')) or d is IDLE else {**cur, **d}; P.append((f, cur))
    if poses[0][1] is IDLE: P[0] = (0, {**P[0][1], **{k: GD[k] for k in ('A1', 'A2', 'A3', 'W1', 'W2', 'W3')}})
    keys = {k: [(f + (LAG.get(k, 0) if 0 < f < T else 0), p.get(k, BASE[k])) for f, p in P] for k in BASE}; return Clip(T, **{**{k: v for k, v in keys.items() if len({x for _, x in v}) > 1 or v[0][1] != BASE[k]}, **ch})
def stand(c, T=None, g=0): return c.key(0, y=[(0, -.10)], x=[(0, .02)]).key(1, y=[(0, .08)], x=[(0, -.03)])


def clips():
    C = {}; s_ = sines
    # Idle: hunched breathing; the eyes never settle; one check that the lamp is still lit (from f 78)
    C['Idle'] = Clip(150, True, z=s_(150, -.008, (.008, 3, .05)), x=s_(150, 0, (.012, 1, .1)), F=s_(150, 2, (3.2, 3, .0)), R=s_(150, 0, (1.6, 1, .15)), B=[(0, 0), (24, 5), (52, 4), (62, -6), (86, -12), (112, -10), (126, 1)], sh=s_(150, 2, (3.5, 3, .2)),
        ny=[(0, 0), (12, 0), (16, 30), (34, 32), (37, 22), (50, 24), (55, -20), (68, -24), (74, -34), (106, -32), (112, 4), (124, 8), (136, 2)], hy=[(0, 0), (12, 0), (16, 8), (34, 6), (55, -6), (74, -12), (106, -10), (112, 0)], hp=[(0, 0), (12, 2), (17, -4), (36, 4), (52, 6), (58, -2), (74, -10), (106, -8), (113, 8), (128, 2)], hr=[(0, 0), (16, -7), (34, -5), (38, 6), (55, 4), (74, -8), (106, -5), (113, 6), (130, 0)],
        jaw=s_(150, 1, (2.5, 3, .2)), ear=[(0, 0), (11, 0), (15, 16), (30, 8), (50, 4), (54, 18), (70, 6), (106, -4), (111, 18), (126, 2)], earR=[(0, 0), (40, 0), (42, -20), (45, 0), (90, 0), (92, 18), (96, 0)],
        rx=[(0, 0), (70, 0), (84, .03), (106, .03), (122, 0)], rz=[(0, 0), (70, 0), (84, .05), (106, .045), (122, -.012), (134, 0)], ry=s_(150, 0, (.008, 3, .1)), wp=s_(150, 0, (1.5, 3, .1)), wr=[(0, 0), (58, 0), (66, 6), (74, -3), (110, 4), (120, -5), (134, 0)], wy=[(0, 0), (70, 0), (84, 14), (106, 12), (124, 0)],
        lx=[(0, 0), (20, .01), (70, 0), (86, -.10), (106, -.09), (124, 0)], ly=[(0, 0), (70, 0), (86, -.05), (106, -.05), (124, 0)], lz=[(0, 0), (30, .012), (70, 0), (86, .17), (96, .15), (106, .16), (124, 0)], fl=[(0, 0), (8, 14), (12, -4), (20, 12), (26, 0), (86, -14), (100, 6), (124, 0)], lp=s_(150, 0, (3, 3, .3)))
    # Wander: a heavy, menacing limp. The left leg is sore: short stance, the body drops on to the right and is hauled up again; hook low and ready, eyes ahead
    T, v = 44, .50; hop = [(0, -.050), (8, -.080), (17, -.040), (24, -.018), (30, -.026), (38, -.036)]
    c = Clip(T, True, v, z=hop, x=s_(T, -.022, (.042, 1, .40)), P=s_(T, 5, (2.5, 2, .1)), F=s_(T, 8, (3, 1, .15)), R=s_(T, 0, (6, 1, .92)), T=s_(T, 0, (-9, 1, .92)), Y=s_(T, 0, (8, 1, .80)), B=s_(T, 0, (-14, 1, .78)), np=s_(T, -6, (2, 2, .3)), hp=s_(T, -2, (3.5, 1, .25)), ny=[(0, 0), (11, -6), (18, -16), (28, -14), (35, 10), (42, 4)], hr=s_(T, 0, (4, 1, .1)), jaw=s_(T, 5, (4, 1, 0)), ear=s_(T, -14, (5, 1, .4)), sh=s_(T, 5, (4, 1, .0)), W=[(0, 1)],
        A1=s_(T, -28, (7, 1, .74)), A2=s_(T, 58, (5, 1, .5)), A3=[(0, .86)], W1=s_(T, -34, (8, 1, .70)), W2=s_(T, -24, (7, 1, .45)), W3=[(0, -20)], LW=[(0, 1)], L1=s_(T, 40, (16, 1, .25)), L2=s_(T, 62, (6, 1, .5)), L3=[(0, .80)], L4=s_(T, 14, (10, 1, .2)), L5=[(0, 40)], L6=[(0, 60)], fl=s_(T, 10, (8, 1, .1)))
    c.feet[1] = gait(0, T, v, .70, .23, .060, .0, 4); c.feet[0] = gait(.56, T, v, .56, .17, .045, .01, -10, 30); C['Wander'] = c
    # Rummage: squats over his pile; picks a piece up, holds it to the lamp, tucks it in his belt; twice he is sure he heard something
    c = Clip(180, True, z=s_(180, -.205, (.005, 4, 0)), y=s_(180, .045, (.006, 2, .1)), x=[(0, 0), (40, -.012), (66, .01), (120, .015), (150, 0)], P=lambda t: 8, F=[(0, 20), (14, 24), (22, 20), (30, 25), (42, 14), (62, 13), (74, 20), (86, 14), (92, 6), (116, 6), (126, 21), (140, 25), (152, 20), (166, 24)], B=[(0, -4), (14, -10), (30, -14), (42, -5), (62, -4), (74, 6), (86, 2), (92, 30), (116, 32), (124, -4), (140, -12), (158, -8)], R=s_(180, 0, (1.2, 2, .2)),
        np=[(0, 0), (86, 0), (92, -14), (116, -14), (124, 0)], ny=[(0, -4), (14, -10), (30, -14), (42, -24), (62, -22), (70, 8), (84, 0), (87, 6), (92, 62), (112, 58), (116, 64), (123, -8), (150, -10), (154, -36), (164, -34), (169, -6)], hp=[(0, 14), (14, 20), (30, 22), (42, 0), (62, -2), (72, 20), (86, 12), (92, -8), (116, -6), (124, 18), (150, 20), (154, -4), (164, -2), (170, 16)], hr=[(0, 0), (30, 4), (42, -12), (52, 10), (62, 8), (74, 0), (92, -8), (106, 5), (116, -4), (126, 0), (154, 7), (166, 0)], jaw=s_(180, 3, (3, 6, 0), (2, 5, .3)), ear=[(0, -4), (84, -4), (88, 26), (112, 20), (126, -4), (150, -4), (153, 22), (166, 0)], earR=[(0, 0), (54, 0), (56, 16), (60, 0)],
        rx=[(0, -.03)], ry=[(0, -.02), (90, -.02), (96, .02), (116, .02), (126, -.02)], rz=[(0, .05), (42, .02), (62, .02), (92, 0), (116, 0), (126, .05)], wp=[(0, -26), (42, -20), (62, -20), (92, -13), (116, -13), (126, -28)], wy=[(0, 4), (30, 12), (62, 4), (92, -24), (116, -26), (126, 6)], wr=lambda t: 6,
        lx=[(0, -.17), (8, -.10), (16, -.20), (24, -.12), (31, -.21), (42, -.27), (62, -.26), (72, -.10), (80, -.06), (92, -.10), (116, -.12), (126, -.14), (134, -.22), (142, -.11), (150, -.20), (166, -.12)], ly=[(0, -.13), (8, -.17), (16, -.14), (24, -.19), (31, -.16), (42, -.19), (62, -.18), (72, -.02), (80, .02), (92, -.06), (116, -.06), (126, -.13), (134, -.17), (142, -.13), (150, -.17), (166, -.16)], lz=[(0, -.05), (8, -.10), (12, -.06), (16, -.11), (24, -.10), (31, -.11), (42, .24), (52, .27), (62, .25), (72, .03), (80, .0), (92, .10), (116, .11), (126, -.05), (134, -.11), (138, -.06), (142, -.11), (150, -.10), (166, -.11)],
        lp=[(0, 10), (31, 16), (42, -50), (52, -42), (62, -48), (74, 8), (92, -20), (116, -20), (128, 12)], lr=[(0, 0), (42, -10), (47, 30), (55, -30), (62, 0)], fl=[(0, 0), (8, 22), (12, -6), (16, 20), (22, -8), (28, -10), (32, 28), (62, 26), (76, 28), (82, -8), (92, 24), (116, 26), (128, -8), (134, 22), (138, -6), (144, 20), (150, -6), (160, 22), (170, -4)])
    c.key(0, x=[(0, .01)], y=[(0, -.07)], h=[(0, 6)], yaw=[(0, 14)]).key(1, x=[(0, -.045)], y=[(0, .035)], h=[(0, 40)], yaw=[(0, -20)]); C['Rummage'] = c
    # Chase: a heavy, lumbering run: he falls from foot to foot, chest forward, and the hook drags along the floor behind him
    T, v = 22, 3.5 / G; c = Clip(T, True, v, z=s_(T, -.050, (.034, 2, .36)), x=s_(T, 0, (.030, 1, .22)), y=lambda t: -.02, P=s_(T, 10, (3, 2, .2)), F=s_(T, 13, (4, 2, .38)), Y=s_(T, 0, (15, 1, .02)), B=s_(T, -8, (-26, 1, .0)), R=s_(T, 0, (7, 1, .27)), T=s_(T, 0, (-10, 1, .27)), np=lambda t: -14, hp=s_(T, -4, (4, 2, .5)), gz=lambda t: .8, hr=s_(T, 0, (6, 1, .1)), jaw=s_(T, 14, (8, 1, .0)), ear=s_(T, -22, (5, 2, .3)), sh=s_(T, 6, (5, 2, .1)),
        W=lambda t: 1, A1=s_(T, -138, (9, 1, .52)), A2=s_(T, 50, (7, 1, .3)), A3=lambda t: .95, W1=s_(T, -158, (9, 1, .42)), W2=s_(T, 34, (4, 2, .2)), W3=lambda t: 12, LW=lambda t: 1, L1=s_(T, 40, (46, 1, .0)), L2=s_(T, 42, (24, 1, .50)), L3=s_(T, .72, (.1, 1, .5)), L4=s_(T, 0, (20, 1, 0)), L5=s_(T, -10, (34, 1, .5)), fl=s_(T, 6, (18, 1, .1)), drag=lambda t: 6)
    c.feet[1] = gait(0, T, v, .36, .30, .12, .02, 6, 52); c.feet[0] = gait(.5, T, v, .36, .30, .12, -.075, -16, 52); C['Chase'] = c
    # CombatIdle: squared up behind the hook, both hands on it; weight rolls from foot to foot, eyes never leave the player
    n = lambda b, a, k, ph: s_(80, GD.get(b, 0), (a, k, ph))
    c = Clip(80, True, **{**{k: [(0, v)] for k, v in GD.items()}, **dict(x=n('x', .030, 1, 0), z=n('z', -.014, 2, .05), y=n('y', .012, 2, .3), R=n('R', 3, 1, .02), T=n('T', -3.5, 1, .05), Y=n('Y', 4, 1, .1), B=n('B', -5, 1, .16), F=n('F', 2.2, 2, .1), P=n('P', 1.2, 2, .0), sh=n('sh', 3, 2, .2), A1=n('A1', 5, 1, .1), A2=n('A2', 4, 2, .15), W1=n('W1', 9, 1, .22), W2=n('W2', 5, 2, .3), hr=n('hr', 5, 1, .55), hp=n('hp', 2, 2, .2), jaw=n('jaw', 4, 2, .25), ear=n('ear', 4, 1, .4))}); C['CombatIdle'] = stand(c)
    # Alert: a start, the lamp snatched in to his chest; he sees what it is, and squares up to it
    c = seq(42, [(0, IDLE), (4, dict(z=.045, y=.05, P=-9, F=-10, B=-14, sh=20, hp=-12, jaw=16, ear=34, W=.5, gz=.5, L2=20, LW=.6)), (9, dict(z=-.055, y=.06, F=10, B=-26, sh=16, hp=0, hr=9, jaw=6, ear=22, W=1, gz=1, two=.6)), (17, dict(z=-.06, F=11, B=-28, hr=-8, ear=26, two=1)), (25, dict(GD, z=.045, F=-7, y=-.02, hp=-6, jaw=24, ear=-24, sh=8)), (32, dict(GD, z=.005, F=3, jaw=18, ear=-20)), (42, GD)]); c.step(1, 3, 9, -.10, -.03, .06).step(0, 24, 29, .10, .02, .06); C['Alert'] = c
    # BackStep: loads the front leg, one low heavy hop, lands wide and sinks into it with the hook still between you
    c = seq(22, [(0, GD), (4, dict(z=-.085, F=9, P=6, y=-.03, sh=8)), (8, dict(z=.02, F=-2, P=-6, y=.02, W2=-66)), (12, dict(z=-.03, F=2, P=-4)), (15, dict(z=-.115, F=14, P=7, W2=-44, hp=-6, jaw=12)), (19, dict(z=.004, F=1, P=3)), (22, GD)], g=[(0, 0), (4, 0), (6, -.16), (11, -.66), (14, -.80), (16, -.812), (22, -.812)]); stand(c, 0).step(1, 3.5, 12, -.892, -.03, .09, None, 36).step(0, 5, 14, -.712, .02, .10, None, 30); C['BackStep'] = c
    # HookSweep: a short dip the wrong way, then hips and shoulders wind right round until the hook stands out behind his shoulder; one flat cut at chest height
    c = seq(100, [(0, GD), (5, dict(Y=2, B=8, x=.03, z=.0, A1=22, two=.5)), (11, dict(two=0, Y=-24, B=-26, x=-.02, A1=-62, A2=14, A3=.86, W1=-88, W2=-40, W3=-80, LW=1, L1=10, L2=20, L3=.72, L4=-40, L5=-30, L6=-20, fl=-8)), (20, dict(Y=-38, B=-44, T=5, R=-3, x=-.045, y=.05, z=-.03, F=0, A1=-112, A2=2, A3=.92, W1=-140, W2=-30, W3=-90, L1=14, L2=8, L3=.80, jaw=10, sh=6)), (33, dict(Y=-42, B=-48, A1=-116, A2=-2, W1=-150, W2=-34, jaw=22, z=-.045)),
        (35, dict(Y=-14, B=-22, x=-.01, y=-.02, A1=-84, A2=0, A3=.98, W1=-112, W2=-8, jaw=30)), (37, dict(Y=18, B=16, T=-4, y=-.05, x=.03, z=-.05, A1=-14, A2=-4, A3=.86, W1=-22, W2=-8, L1=60, L2=30, L3=.8, L4=70)), (39, dict(Y=34, B=36, A1=44, A2=5, A3=.93, W1=50, W2=0, x=.05)), (42, dict(Y=40, B=44, T=-7, z=-.085, F=10, A1=62, A2=26, A3=.86, W1=92, W2=16, L1=96, L2=44, L3=.85, L4=100, L6=40, jaw=14)), (48, dict(Y=36, B=38, F=13, z=-.10, A2=38, W1=100, W2=26, sh=10)), (60, dict(F=9, z=-.085, A2=41, W2=30, sh=2)), (70, dict(F=13, z=-.095, sh=10, jaw=18)), (80, dict(Y=33, B=34, F=8, z=-.08, sh=3, jaw=10)), (91, dict(GD, z=.0, F=3)), (100, GD)], g=[(0, 0), (11, -.03), (32, -.04), (35, .06), (38, .18), (42, .22), (100, .22)], WD=True)
    stand(c, 0).step(1, 8, 16, -.20, -.07, .05).step(0, 31.5, 36, .36, .0, .07).step(1, 37, 42, .10, -.05, .04).step(1, 82, 89, .14, -.03, .04).step(0, 90, 96, .32, .02, .03); c.strike = [('Wickhook', 'weapon', 33, 42)]; c.zone = 'arc'; C['Attack_HookSweep'] = c
    # Hack: chop from his right, a quick one back from the left, then he stands there with the third one raised until you have moved
    up1 = dict(two=0, Y=-22, B=-26, F=-9, P=-3, z=.035, y=.03, A1=-52, A2=-58, A3=.80, W1=-30, W2=-128, W3=-16, LW=1, L1=18, L2=12, L3=.78, L4=-20, L5=-20, L6=-20, jaw=16); hold = dict(two=0, LW=1, L1=70, L2=56, L3=.85, L4=50, L5=30, L6=20)
    c = seq(136, [(0, GD), (6, dict(z=-.03, F=5, A2=52)), (15, up1), (24, dict(up1, F=-12, W2=-136, A2=-62, B=-30)), (26, dict(Y=-2, B=2, F=2, y=-.03, A1=-22, A2=-18, A3=.96, W1=-14, W2=-40, jaw=28)), (28, dict(hold, Y=10, B=16, F=11, z=-.045, A1=12, A2=26, A3=.97, W1=10, W2=30, W3=-10)), (30, dict(Y=13, B=20, F=13, z=-.06, A1=26, A2=44, A3=.90, W1=26, W2=44)),
        (38, dict(Y=22, B=30, F=-3, P=0, z=.0, y=.0, A1=52, A2=-34, A3=.80, W1=60, W2=-104, W3=16, L1=100, L2=40, jaw=12)), (41, dict(Y=24, B=32, F=-5, A2=-40, W2=-112)), (43, dict(Y=4, B=2, F=3, y=-.03, A1=14, A2=-12, A3=.96, W1=24, W2=-34, jaw=28)), (45, dict(Y=-10, B=-14, F=11, z=-.045, A1=-28, A2=24, A3=.98, W1=-16, W2=28, W3=10)), (47, dict(Y=-13, B=-18, F=13, z=-.06, A1=-44, A2=44, A3=.92, W1=-34, W2=44)),
        (58, dict(up1, z=.03, F=-8, P=-4, Y=-14, B=-14, A1=-30, A2=-66, W1=-12, W2=-130, W3=0)), (66, dict(z=.05, F=-13, y=.05, A1=-26, A2=-72, W2=-146, jaw=8)), (78, dict(z=.055, F=-14, W2=-150, jaw=20, sh=8)), (80, dict(Y=2, B=2, F=0, P=2, y=-.03, z=.01, A1=-12, A2=-30, A3=.95, W1=-6, W2=-52, jaw=32)), (82, dict(hold, Y=8, B=10, F=12, P=6, z=-.07, y=-.06, A1=4, A2=20, A3=.99, W1=2, W2=26)), (84, dict(F=22, P=9, z=-.12, A1=8, A2=50, A3=.95, W1=4, W2=54)),
        (92, dict(F=17, z=-.105, A2=52, W2=50, sh=10)), (102, dict(F=21, z=-.115, sh=2, jaw=20)), (112, dict(F=16, z=-.10, sh=10, jaw=10)), (118, dict(F=15, z=-.095, sh=4)), (128, dict(GD, z=.0, F=3)), (136, GD)], g=[(0, 0), (22, 0), (25, .05), (28, .12), (40, .13), (45, .22), (76, .23), (79, .32), (83, .46), (136, .46)], WD=True)
    stand(c, 0).step(0, 22.5, 27, .24, .02, .06).step(1, 40, 45, .16, -.05, .05).step(0, 76.5, 82, .62, .0, .09).step(1, 84, 90, .38, -.03, .04).step(0, 128, 133, .56, .02, .02); c.strike = [('Wickhook', 'weapon', a, b) for a, b in ((24, 31), (41, 48), (78, 85))]; c.zone = 'line'; C['Attack_Hack'] = c
    # OverheadSlam: both hands, the hook goes up over his head and stays there too long; one step and it comes through your head into the floor. It sticks: two tugs, the third frees it
    c = seq(128, [(0, GD), (6, dict(z=-.07, F=9, P=4, W2=-30, A2=58)), (18, dict(Y=-4, B=-3, F=-10, P=-5, z=.05, y=.05, x=0, A1=8, A2=-62, A3=.80, W1=-4, W2=-112, W3=0, sh=8, jaw=10)), (24, dict(F=-14, z=.062, A2=-68, W2=-128, jaw=16)), (39, dict(F=-16, P=-6, z=.068, y=.06, A2=-71, W2=-136, jaw=30, sh=14)), (41, dict(F=-6, P=0, y=-.02, z=.045, A2=-46, A3=.90, W2=-76)), (43, dict(F=10, P=6, y=-.06, z=-.03, A1=12, A2=2, A3=.97, W2=8, jaw=34)), (45, dict(Y=0, B=0, F=10, P=4, z=-.07, y=-.08, A1=14, A2=46, A3=.94, W2=58, hp=-6)),
        (50, dict(F=11, z=-.085, gz=1, sh=12, jaw=18)), (58, dict(F=9, z=-.08, jaw=8, hp=0)), (64, dict(F=9, P=3, y=-.05, z=-.085, sh=16, jaw=26, hr=8, hp=0)), (69, dict(F=11, P=5, y=-.05, z=-.09, sh=4, jaw=8, hr=0)), (75, dict(F=9, P=3, y=-.06, z=-.09, B=-4, sh=18, jaw=28, hr=-9)), (80, dict(F=11, P=5, y=-.05, z=-.09, B=0, sh=6, jaw=10)), (84, dict(F=11, y=-.06, z=-.09, sh=14, jaw=26)), (90, dict(F=8, P=-2, y=.09, z=-.09, B=-14, Y=-10, A2=34, A3=.80, W2=22, sh=16, jaw=30, hr=0)), (95, dict(F=-6, P=-6, y=.10, z=-.02, B=-22, Y=-16, A2=20, W2=-34, sh=8, jaw=12)), (100, dict(GD, z=-.05, F=9, P=6, W2=-40)), (110, dict(GD, z=.0, F=1)), (128, GD)], g=[(0, 0), (39, -.02), (41, .10), (44, .38), (46, .42), (87, .42), (95, .30), (128, .30)], WD=True,
        pin=[(0, 0), (43.9, 0), (45, 1), (84, 1), (87, 0)], tug=[(0, 0), (58, 0), (64, 6), (69, 0), (75, 8), (80, 0), (84, 10), (87, 10), (90, 0)])
    stand(c, 0).step(0, 39, 44, .60, .04, .09).step(1, 45, 50, .22, -.05, .03).step(0, 88, 94, .40, .02, .05).step(1, 95, 101, .22, -.03, .04); c.strike = [('Wickhook', 'weapon', 39, 46)]; c.zone = 'line'; C['Attack_OverheadSlam'] = c
    # AshThrow: eyes on you all the way down, a fistful off the floor, flung across your face; hops back behind the hook
    c = seq(92, [(0, GD), (6, dict(two=0, LW=1, L1=20, L2=60, L3=.85, L4=0, L5=50, L6=0, W=1, A1=-24, A2=30, W1=-40, W2=-60, W3=-20, fl=-20)), (15, dict(z=-.20, F=27, P=11, B=-20, y=.05, L1=6, L2=80, L3=.99, hp=-6)), (20, dict(z=-.205, L1=-12, L2=74, fl=30, jaw=8)), (27, dict(z=.02, F=-9, P=-5, Y=14, B=36, y=.05, L1=112, L2=-26, L3=.80, L4=130, L5=-60, L6=0, A1=-14, jaw=14)), (32, dict(F=-10, B=40, z=.03, L1=118, L2=-30, jaw=26)), (34, dict(F=2, P=3, Y=0, B=4, y=-.05, L1=52, L2=-10, L3=.97, L4=50, L5=-10, fl=20)), (36, dict(F=8, Y=-8, B=-26, z=-.03, L1=-16, L2=8, L3=.95, L4=-30, L5=10, fl=-32)), (40, dict(F=11, B=-34, z=-.09, L1=-42, L2=26, L3=.85, L4=-60)), (44, dict(F=8, P=2, z=-.10, B=-24, L1=-20, L2=40)),
        (50, dict(GD, F=-2, P=-5, z=.02, two=.4, LW=.5, fl=0)), (56, dict(GD, F=14, P=7, z=-.115)), (63, dict(GD, z=-.02, F=1, jaw=18)), (72, dict(GD, z=.0, F=4, jaw=8, sh=9)), (92, GD)], g=[(0, 0), (32, 0), (36, .04), (44, .0), (47, -.14), (53, -.68), (56, -.80), (92, -.812)], WD=True)
    stand(c, 0).step(1, 45, 53, -.892, -.03, .09, None, 36).step(0, 46.5, 55, -.712, .02, .10, None, 30).key(1, h=[(0, 0), (6, 0), (14, 26), (21, 26), (27, 0), (43, 0), (46.2, 36), (49, 14), (52, -9), (54.5, 0)]); c.strike = [('ash (left hand)', 'fingers2.L', 32, 39)]; c.zone = 'arc'; C['Attack_AshThrow'] = c
    # Hit: the head goes first, the body folds after it, the hook is thrown wide; two steps to catch himself
    c = seq(26, [(0, GD), (2, dict(two=0, gz=.2, LW=1, P=-13, F=-15, Y=14, B=26, T=9, y=.06, z=.02, sh=20, np=-16, hp=-30, ny=26, hr=20, jaw=34, ear=30, A1=-66, A2=6, A3=.88, W1=-74, W2=-46, L1=60, L2=-6, L3=.85, L4=60, L5=-40, fl=-28)), (4, dict(P=-14, F=-17, B=30, hp=-34, A1=-80, W1=-98, W2=-30)), (9, dict(P=4, F=22, Y=6, B=8, T=-4, y=.05, z=-.10, np=6, hp=22, ny=6, hr=-10, jaw=12, ear=-30, A1=-60, A2=34, W1=-70, W2=-14, L1=24, L2=30, L3=.62, fl=14)), (14, dict(F=16, z=-.08, hp=8, gz=.8, ny=0)), (20, dict(GD, z=-.01, F=5, jaw=10)), (26, GD)], g=[(0, 0), (2, -.06), (5, -.19), (9, -.24), (26, -.24)], WD=True)
    stand(c, 0).step(1, 1.5, 6, -.40, -.06, .06).step(0, 6, 11, -.12, .03, .05).step(1, 14, 19, -.32, -.03, .04).step(0, 20, 24, -.14, .02, .02); C['Hit'] = c
    # Stagger: posture gone, but he stays up: both knees give, he reels round the hook he leans on, head loose
    c = Clip(86, z=[(0, -.008), (3, .02), (9, -.05), (15, -.09), (20, -.05), (28, -.075), (36, -.045), (44, -.085), (52, -.05), (60, -.09), (74, -.03), (86, -.008)], y=[(0, 0), (3, .08), (10, .10), (16, .05), (24, .06), (56, .05), (72, .02), (86, 0)], x=[(0, 0), (4, .03), (10, -.03), (18, -.05), (32, .06), (46, -.06), (60, .02), (86, 0)], P=[(0, 0), (3, -15), (9, -8), (16, 0), (24, -3), (56, 0), (64, 4), (86, 0)], F=[(0, 2), (3, -16), (9, 6), (16, 16), (21, 8), (30, 13), (38, 7), (46, 14), (54, 8), (62, 12), (72, 8), (86, 2)], B=[(0, 0), (3, 20), (10, -16), (18, -6), (34, -11), (50, -4), (66, -12), (86, 0)], T=[(0, 0), (3, 10), (10, -10), (18, 6), (34, -5), (50, 5), (66, 0), (86, 0)], sh=[(0, 2), (3, 18), (16, 0), (30, 10), (40, 0), (50, 10), (60, 2), (86, 2)],
        np=[(0, 0), (3, -20), (16, 12), (24, 6), (54, 8), (62, -6), (86, 0)], hp=[(0, 0), (3, -28), (10, 0), (17, 16), (23, 4), (32, 13), (39, 4), (47, 14), (54, 6), (60, 0), (86, 0)], ny=[(0, 0), (3, 20), (10, -14), (22, 16), (34, -20), (47, 18), (54, 0), (58, 18), (61, -18), (64, 14), (67, -8), (72, 0), (86, 0)], hr=[(0, 0), (3, 18), (11, -16), (20, 18), (33, -24), (47, 22), (54, 0), (59, -10), (63, 10), (70, 0), (86, 0)], jaw=[(0, 1), (3, 26), (12, 8), (24, 14), (30, 20), (40, 12), (50, 20), (60, 8), (86, 1)], A1=[(0, -26)], A2=[(0, 40)], A3=[(0, .7)], W1=[(0, -10)], W3=[(0, 60)], pin=[(0, 0), (9, 0), (14, 1), (66, 1), (76, 0)], tug=[(0, 0), (16, 0), (32, 9), (46, -9), (60, 3), (76, 0)],
        ear=[(0, 0), (3, 30), (12, -30), (54, -26), (62, 10), (70, 0), (86, 0)],
        rx=[(0, 0), (3, -.12), (10, -.04), (17, .02), (56, .02), (86, 0)], ry=[(0, 0), (3, .04), (10, -.02), (17, -.06), (56, -.06), (86, 0)], rz=[(0, 0), (3, .16), (10, .16), (17, .20), (24, .14), (30, .17), (40, .14), (50, .17), (60, .10), (74, 0), (86, 0)], wp=[(0, 0), (3, -24), (10, -10), (17, -46), (24, -34), (30, -40), (40, -34), (50, -40), (62, -34), (74, -8), (86, 0)], lx=[(0, 0), (3, .14), (9, .06), (17, -.05), (56, -.05), (86, 0)], ly=[(0, 0), (3, -.10), (9, -.18), (17, -.05), (24, -.07), (56, -.07), (70, -.05), (86, 0)], lz=[(0, 0), (3, .30), (9, .20), (17, .06), (24, .03), (56, .04), (86, 0)], fl=[(0, 0), (3, -30), (12, -20), (20, 10), (56, 14), (86, 0)])
    c.step(1, 2, 8, -.16, .0, .07).step(0, 4, 10, .02, .03, .04).step(0, 22, 29, -.04, .10, .05).step(1, 36, 43, -.14, -.08, .05).step(1, 68, 76, 0, 0, .05).step(0, 77, 83, 0, 0, .03); c.ground = c.butt = True; C['Stagger'] = c
    # Death: the hook leaves his hand; he goes down reaching for the light, and does not quite get there
    c = Clip(120, z=[(0, -.008), (3, .02), (10, -.08), (20, -.10), (28, -.20), (36, -.24), (44, -.35), (49, -.42), (120, -.425)], y=[(0, 0), (3, .08), (10, .10), (20, .08), (28, .06), (38, .02), (48, -.06), (56, -.08), (120, -.08)], x=[(0, 0), (4, .03), (12, -.03), (24, .02), (48, .03), (120, .03)], P=[(0, 0), (3, -15), (10, -10), (20, -2), (28, 6), (36, 20), (46, 50), (49, 62), (53, 56), (120, 59)], F=[(0, 2), (3, -18), (10, 14), (20, 22), (28, 20), (36, 14), (45, 6), (49, 18), (54, 10), (76, 4), (92, 18), (120, 20)], B=[(0, 0), (3, 22), (12, -14), (22, -8), (36, -14), (50, -10), (78, -14), (120, -8)], R=[(0, 0), (12, -4), (48, 0), (120, 0)], T=[(0, 0), (3, 10), (12, -10), (24, 4), (48, 0), (120, 0)], sh=[(0, 2), (3, 20), (20, 6), (40, 12), (78, 14), (92, 0), (120, 0)],
        np=[(0, 0), (3, -20), (12, 6), (24, -6), (40, -30), (49, -36), (54, -50), (78, -52), (90, -28), (120, -28)], hp=[(0, 0), (3, -28), (12, 10), (22, 0), (38, 8), (48, 22), (54, 8), (78, 2), (88, 40), (91, 34), (95, 38), (120, 38)], ny=[(0, 0), (3, 18), (14, -10), (22, -12), (36, -8), (54, -6), (78, -6), (90, 14), (120, 16)], hr=[(0, 0), (3, 14), (14, -10), (30, 6), (54, -4), (78, -8), (90, 22), (120, 24)], jaw=[(0, 1), (3, 26), (14, 8), (24, 18), (48, 24), (54, 10), (66, 20), (78, 14), (90, 10), (120, 8)], ear=[(0, 0), (3, 30), (14, -20), (24, 16), (46, 10), (78, 14), (92, -26), (120, -30)],
        rx=[(0, 0), (3, -.14), (12, -.06), (28, -.02), (44, -.10), (60, -.14), (120, -.14)], ry=[(0, 0), (3, .02), (12, -.06), (28, -.10), (44, .04), (52, .11), (120, .11)], rz=[(0, 0), (3, .22), (12, .14), (28, .02), (44, .06), (52, .10), (120, .10)], W=[(0, 0), (32, 0), (46, 1), (120, 1)], A1=[(0, -40)], A2=[(0, 25), (46, 12), (120, 9)], A3=[(0, .86)], W1=[(0, 70)], W2=[(0, 0)], W3=[(0, 163)], LW=[(0, 0), (80, 0), (90, 1), (120, 1)], L1=[(0, 24)], L2=[(0, 12)], L3=[(0, .9)], L4=[(0, 8)], L5=[(0, 0)], L6=[(0, 0)], rel=[(0, 0), (36, 0), (50, 75), (120, 75)], lel=[(0, 0), (30, 0), (50, 80), (120, 80)], fr=[(0, 0), (9, 0), (13, -34), (30, -20), (60, -16), (120, -14)],
        wd=[(0, 0), (10, 0), (14, 1), (120, 1)], dx=[(0, -.34), (10, -.42), (18, -.40), (27, -.20), (30, -.19), (120, -.19)], dy=[(0, -.30), (10, -.30), (18, -.46), (27, -.70), (30, -.73), (120, -.73)], dz=[(0, .60), (10, .70), (14, .66), (20, .44), (27, .035), (29, .06), (31, .032), (120, .032)], dp=[(0, 0), (10, 0), (18, 36), (27, 84), (29, 78), (31, 84), (120, 84)], dw=[(0, 0), (10, 0), (27, 8), (32, 15), (120, 15)], ds=[(0, 0), (12, 0), (27, -19.3), (120, -19.3)], dr=[(0, 0), (120, 0)],
        lx=[(0, 0), (3, .14), (12, -.02), (26, -.10), (38, -.10), (49, -.12), (66, -.12), (78, -.13), (88, -.10), (120, -.10)], ly=[(0, 0), (3, -.10), (12, -.14), (26, -.24), (38, -.22), (49, -.16), (64, -.18), (78, -.24), (90, -.19), (120, -.19)], lz=[(0, 0), (3, .30), (12, .18), (26, .16), (38, .32), (49, .42), (64, .45), (78, .50), (90, .42), (120, .42)], lp=[(0, 0), (12, -20), (26, -30), (38, -70), (50, -88), (78, -88), (120, -76)], fl=[(0, 0), (3, -30), (14, -10), (26, -30), (50, -10), (58, 16), (66, -14), (72, 14), (79, -32), (89, 12), (120, 8)])
    c.step(1, 2, 8, -.10, .0, .07).step(0, 5, 11, -.03, .02, .04).key(1, h=[(8, 0), (26, 48), (32, 50)]).key(0, h=[(14, 0), (28, 44), (34, 50)])
    for i, (x, y, a) in enumerate(((.0, .66, 34), (.05, .73, 31))): k = c.k[i]; e = lambda q: k[q][-1][1]; c.key(i, x=[(a, e('x')), (52, x), (120, x)], y=[(a, e('y')), (50, y - .02), (56, y), (120, y)], z=[(a, 0), (a + 2, .02), (39, .10), (46, .09), (53, (-.035, -.005)[i]), (120, (-.035, -.005)[i])], h=[(a, e('h')), (46, 20), (53, 0), (120, 0)], lay=[(a, 0), (47, 1), (120, 1)], t=[(a, 0), (120, 0)])
    c.ground = 'lie'; C['Death'] = c; return C


def hits_of(ws, what, a, e):
    """ws: tracks of the striking points in game metres; the first one gives the window, all of them the extents."""
    w = ws[0]; sp = np.r_[0, np.linalg.norm(np.diff(w, axis=0), axis=1)] * FPS; i = j = a + int(sp[a:e + 1].argmax()); pk = sp[i]; th = .45 * pk; X = np.array(ws)
    while i - 1 >= a and sp[i - 1] > th: i -= 1
    while j + 1 <= e and sp[j + 1] > th: j += 1
    X = X[:, i:j + 1]; r = lambda x, n=2: round(float(x), n); return dict(part=what, window=[r((i - 1) / FPS, 3), r(j / FPS, 3)], peak_speed=r(pk, 1), forward=r(-X[..., 1].min()), back=r(X[..., 1].max()), side=r(np.abs(X[..., 0]).max()), z=[r(max(X[..., 2].min(), 0)), r(X[..., 2].max())])


def anim(only=''):
    global GV, GW, AV, AW
    z = np.load(TMP + '/rig.npz'); V, W = z['V'], z['W']; o = np.cumsum([0] + [c[0] for c in COUNTS.values()]); names = list(COUNTS); flesh = np.concatenate([np.arange(o[names.index(p)], o[names.index(p) + 1]) for p in ('head', 'body')]); foot = W[:, [IX[b + n] for b in ('foot', 'toes') for n in ('.L', '.R')]].sum(1) > .3; g = np.random.default_rng(0).permutation(flesh[~foot[flesh]])[:1400]; GV, GW = V[g], W[g]; cloth = np.zeros(len(V), bool); cloth[o[names.index('drapes')]:o[names.index('drapes') + 1]] = True; steel = W[:, [IX['weapon'], IX['chain'], IX['lantern']]].sum(1) > .5; a = np.flatnonzero(~steel & ~cloth); AV, AW = V[a], W[a]; keep = TMP + '/clips.npz'; out, meta = {}, {}
    if only and os.path.exists(keep): out = dict(np.load(keep)); meta = json.load(open(TMP + '/clips.json'))
    for n, c in clips().items():
        if only and n not in only.split(','): continue
        c.solve(); pad = [0]; lows = [(9, 0), (9, 0)]
        for i, sg in enumerate(FEET):
            b = IX['foot.' + SIDE[sg]]; w = np.array([c.p[k][b] + c.Q[k][b] @ (HOME[sg] - HEAD[b]) for k in range(c.T + 1)]); w[:, 1] -= c.g + c.v * np.arange(c.T + 1) / FPS; on = np.array([k[i]['z'] < 1e-6 and k[i].get('lay', 0) == 0 for k in c.ft]); both = on[1:] & on[:-1]
            if both.any(): pad.append(np.linalg.norm(np.diff(w, axis=0)[both], axis=1).max())
        for k in range(0, c.T + 1, 2): P = lbs(V, W, c.Q[k], c.p[k])[:, 2]; lows = [min(l, (round(float(np.where(m, P, 9).min()) * 100, 1), k, NAME[W[np.where(m, P, 9).argmin()].argmax()])) for l, m in zip(lows, (~steel, steel))]
        dA = np.array([np.degrees(np.arccos(np.clip((np.einsum('bji,bji->b', c.Q[k], c.Q[k + 1]) - 1) / 2, -1, 1))) for k in range(c.T)]); wh = [(NAME[b], int(dA[:, b].argmax()), int(dA[:, b].max())) for b in np.argsort(-dA.max(0))[:3]]; gap = np.abs(c.p[0] - c.p[-1]).max(); m = dict(frames=c.T, loop=c.loop, speed=round(c.v * G, 3), slip=float(max(pad)), hits=[], zone=c.zone, root=[round(float(x) * G, 4) for x in c.g] if np.ptp(c.g) > 1e-6 else None)
        for what, b, a, e in c.strike: j = IX[b]; m['hits'].append(hits_of([G * np.array([c.p[k][j] + c.Q[k][j] @ (pt - HEAD[j]) - D(0, c.g[k], 0) for k in range(c.T + 1)]) for pt in ([HOOKPT, *STEEL[1:]] if b == 'weapon' else [TIP[j]])], what, a, e))
        meta[n] = m; out[n + '_Q'], out[n + '_p'] = c.Q, c.p; print(f"{n:17s}{c.T / FPS:.2f}s slip {m['slip'] * 1000:.2f}mm low body/weapon {lows} turn {wh}" + (f' loopgap {gap * 1000:.2f}mm' if c.loop else ''), 'LIMITS', c.bad, [(h['window'], h['peak_speed'], h['forward'], h['side'], h['z']) for h in m['hits']], flush=True)
    np.savez(keep, **out); json.dump(meta, open(TMP + '/clips.json', 'w'))


def sheet(spec, path, az='-30', w='1500', cols='6'):
    import bpy
    reset(); z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz') if spec != 'bind' else None; jobs = [(None, 0)] if spec == 'bind' else [(s.split(':')[0], int(f)) for s in spec.split('/') for f in s.split(':')[1].split(',')]; M = game_material('Skrag', {k: f'{OUT}/Skrag_{f}.png' for k, f in MAPS}, EMI); a = np.radians(float(az)); cols = min(int(cols), len(jobs)); rows = -(-len(jobs) // cols); rgt = D(np.cos(a), np.sin(a), 0); vw = D(-np.sin(a), np.cos(a), 0); sx, sy = 1.55, 1.45
    for i, (n, f) in enumerate(jobs):
        V = z['V'] if n is None else lbs(z['V'], z['W'], cl[n + '_Q'][f], cl[n + '_p'][f]); r, c = divmod(i, cols); off = rgt * ((c - (cols - 1) / 2) * sx) + D(0, 0, -r * sy); o = uv_object('s', V + off, z['F'], z['UV'].reshape(-1, 2)); o.data.materials.append(M); g = add_mesh('g', np.array([rgt * x * .74 + vw * y * .5 + off for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), np.array([[0, 1, 2], [0, 2, 3]])); g.data.materials.append(material('fl', clay=True))
    ctr = D(0, 0, .58 - (rows - 1) * sy / 2); cam = camera(ctr - vw * 12 + D(0, 0, 1.2), ctr, 50); cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(cols * sx, rows * sy); cam.data.clip_end = 50; world((.55, .62, .72), (.22, .2, .2), 1.1); light('SUN', ctr - vw * 5 + rgt * -3 + D(0, 0, 6), ctr, 3.2, (1, .95, .9), .2); W_ = int(w); render(path, W_, int(W_ * rows * sy / (cols * sx)), 10)


# ---------------------------------------------------------------- export, from hound_rig.py
def rest_rolls(eb):
    from mathutils import Vector
    for n in NAME: eb[n].align_roll(Vector(YUP @ (D(0, 0, 1) if abs(unit(TIP[IX[n]] - HEAD[IX[n]])[2]) < .8 else D(0, 1, 0))))


def export():
    import bpy
    from mathutils import Matrix, Vector
    reset(); S = bpy.context.scene; S.render.fps = FPS; S.unit_settings.system = 'METRIC'; z = np.load(TMP + '/rig.npz'); cl = np.load(TMP + '/clips.npz'); meta = json.load(open(TMP + '/clips.json')); names = list(clips()); turn = Matrix.Rotation(np.pi / 2, 4, 'X')
    a = bpy.data.armatures.new('SkragRig'); arm = bpy.data.objects.new('SkragRig', a); S.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for i, n in enumerate(NAME): e = a.edit_bones.new(n); e.head, e.tail = Vector(YUP @ HEAD[i] * G), Vector(YUP @ TIP[i] * G); e.parent = a.edit_bones[NAME[PAR[i]]] if PAR[i] >= 0 else None; e.use_connect = False
    rest_rolls(a.edit_bones); bpy.ops.object.mode_set(mode='OBJECT'); o = uv_object('Skrag', z['V'] @ YUP.T * G, z['F'], z['UV'].reshape(-1, 2)); m = o.data; m.materials.append(bpy.data.materials.new('M_Skrag_Body')); m.polygons.foreach_set('use_smooth', [True] * len(m.polygons))
    for i, n in enumerate(NAME):
        g = o.vertex_groups.new(name=n)
        for w in np.unique(z['W'][:, i].round(4)):
            if w > 0: g.add(np.flatnonzero(z['W'][:, i].round(4) == w).tolist(), float(w), 'REPLACE')
    o.parent = arm; o.modifiers.new('rig', 'ARMATURE').object = arm; arm.matrix_world = turn                                      # +90 about X here cancels the axis conversion: every node leaves with zero rotation
    B0 = np.array([a.bones[n].matrix_local for n in NAME]); C4 = np.eye(4); C4[:3, :3] = YUP; Z0 = np.linalg.inv(C4) @ B0; ad = arm.animation_data_create(); t0 = 1
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    for n in names:
        Q, p = cl[n + '_Q'], cl[n + '_p']; T = len(Q); M = np.tile(np.eye(4), (T, NB, 1, 1)); M[:, :, :3, :3] = Q; M[:, :, :3, 3] = G * (p - np.einsum('tbij,bj->tbi', Q, HEAD)); M = M @ Z0[None]; act = bpy.data.actions.new(n); act.use_fake_user = True; ad.action = act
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
    bpy.ops.export_scene.fbx(filepath=DST + '/Skrag.fbx', use_selection=True, object_types={'MESH', 'ARMATURE'}, axis_forward='-Z', axis_up='Y', global_scale=1, apply_scale_options='FBX_SCALE_ALL', bake_space_transform=False, mesh_smooth_type='OFF', use_tspace=False, add_leaf_bones=False, use_armature_deform_only=True, bake_anim=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0, path_mode='STRIP')
    zc = z["V"]; HEIGHT = round(float(zc[z["W"][:, IX["head"]] > .5][:, 2].max()) * G, 2); out = {}
    for n in names:
        m = meta[n]; c = dict(length=round(m['frames'] / FPS, 3), loop=m['loop'], hits=[h['window'] for h in m['hits']])
        if m['zone']: far = max(h['back'] if m['zone'] == 'radial' else h['forward'] for h in m['hits']); c.update(zone=m['zone'], range=round(far, 2), hit_details=[{k: h[k] for k in ('part', 'peak_speed', 'forward', 'back', 'side', 'z')} for h in m['hits']], stop_at=dict(Attack_HookSweep=2.0, Attack_Hack=2.2, Attack_OverheadSlam=2.4, Attack_AshThrow=1.8)[n])
        if m['speed']: c['ground_speed'] = m['speed']
        if m['root']: r = m['root']; c['root_motion_forward'] = dict(total=r[-1], fps=FPS, metres=r)
        out[n] = c
    note = dict(units='seconds and metres; range is measured from the origin at the start of the clip', hits='a hit window is the span in which the striking point moves faster than 45% of its peak speed, measured on the exported keys', root_motion_forward='clips are in place: move the monster forward by this curve (one value per frame) and planted feet stay put', ground_speed='move at exactly this speed (scale the clip speed with it) and planted feet stay put')
    json.dump(dict(notes=note, fps=FPS, clips=out), open(DST + '/README_timings.json', 'w'), indent=1)
    info = dict(id='skrag', name='Skrag, the Lamp Thief', level=1, height_m=HEIGHT, note='All numbers under stats, speeds and attacks.damage are untested starting points, not balanced values.', personality='Greedy and cowardly, but cornered he is a brute. Proud of his collection; mutters while he sorts it.', backstory='His clan lit the mines before the shards came. The lamps went out and the clan followed the dark down. Skrag stole the last lamp and has been afraid to let it go out ever since.', weapon="Wickhook, a miner's hook with a caged ember lamp on the end", routine='Squats by a rubble pile, sorting loot, and looks over his shoulder.', fight='Squares up at hook length. Winds right round into one flat sweep; chops twice and holds the third back; raises the hook over his head and buries it in the floor. Punish him while it is stuck, or after the sweep. Pressed close, he throws ash and hops away.',
                stats=dict(untested=True, maxHealth=90, posture=35, defense=3, attributes=dict(strength=5, agility=8, vitality=4, intelligence=5, perception=8), aggroRadius=7, leashRadius=18, xp=20), speeds=dict(untested=True, wander=meta['Wander']['speed'], chase=meta['Chase']['speed'], turnDegPerSec=200),
                attacks=[dict(clip='Attack_HookSweep', damage=20, postureDamage=18, cooldown=5, stop_at=2.4, untested=True), dict(clip='Attack_Hack', damage=[9, 9, 15], postureDamage=[6, 6, 14], cooldown=4, stop_at=2.2, untested=True), dict(clip='Attack_OverheadSlam', damage=30, postureDamage=30, cooldown=8, stop_at=2.4, use='slow; the hook stays in the floor from 1.5 s to 2.8 s', untested=True), dict(clip='Attack_AshThrow', damage=4, postureDamage=0, cooldown=7, stop_at=1.8, use='player close and pressing; the ash leaves the hand inside the hit window', untested=True)],
                loot=[dict(id='wickhook', name='Wickhook', type='weapon', effect='slow, long reach'), dict(id='goblin_buckle', name='Goblin Buckle', type='material', effect='sell or upgrade'), dict(id='recovery_potion', name='Recovery Potion', type='consumable', chance=.25)], materials=dict(M_Skrag_Body=['T_Skrag_BaseColor', 'T_Skrag_Normal', 'T_Skrag_MetallicSmoothness', 'T_Skrag_Emission', 'T_Skrag_AO'], emission_strength=EMI), bones=dict(weapon='weapon', lamp_light='lantern', left_hand='hand.L'))
    info['stop_at_note'] = 'stop_at = metres between his origin and the player when the clip starts; combat clips start and end in the CombatIdle pose'; json.dump(info, open(DST + '/Skrag.json', 'w'), indent=1); print('  written', DST, round(os.path.getsize(DST + '/Skrag.fbx') / 1e6, 2), 'MB')


def load_fbx():
    import bpy
    reset(); bpy.context.scene.render.fps = FPS; bpy.ops.import_scene.fbx(filepath=DST + '/Skrag.fbx'); arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); o = next(o for o in bpy.data.objects if o.type == 'MESH'); return arm, o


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
    raw = open(DST + '/Skrag.fbx', 'rb').read(); import re; print('  takes in file', sorted(set(x.decode() for x in re.findall(rb'([A-Za-z_|0-9]+)\x00\x01AnimStack', raw))))
    for n in clips():
        act = play(arm, n); f0, f1 = act.frame_range; err = 0; low = 9; T = len(cl[n + '_Q']) - 1
        for k in sorted({0, T // 5, T // 3, T // 2, T * 3 // 4, T}):
            bpy.context.scene.frame_set(int(round(f0)) + k); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); P = np.empty(len(m.vertices) * 3, F32); e.data.vertices.foreach_get('co', P); M = np.array(e.matrix_world); P = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; R = G * lbs(z['V'], z['W'], cl[n + '_Q'][k], cl[n + '_p'][k]); err = max(err, np.linalg.norm(P - R, axis=1).max()); low = min(low, P[:, 2].min())
            if n == 'Idle' and k == 0: hd = np.array(arm.matrix_world @ arm.pose.bones['head'].tail); print('  nose at', hd.round(2), 'faces -Y in Blender = +Z in Unity:', bool(hd[1] < -.2))
        print(f'  {n:17s} {(f1 - f0) / FPS:.3f}s  max vertex error against the solver {err * 1000:.2f}mm  lowest vertex {low * 100:.1f}cm')


if __name__ == '__main__': os.makedirs(TMP, exist_ok=True); globals()[sys.argv[1]](*sys.argv[2:])
