"""Vesk, the Shardling Hound. Usage: python hound.py build flesh,mask,mouth,claws,gear,fur,floor | clay side | render hero 1 64"""
import os, sys, time
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '1')         # the kit forks its own workers
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monster_kit import *

TMP = os.environ.get('HOUND_TMP', '/tmp/hd'); Q = float(os.environ.get('Q', 1)); CLAY = 'CLAY' in os.environ
HO, HS = A(-.100, -.675, .625), .124                                                      # head origin and scale; the muzzle points to -Y
HR = euler(z=-25) @ euler(y=-8) @ euler(x=12)
Z = A(0, 0, 1); LO, HI = (-.50, -1.0, -.02), (.34, 1.14, 1.12)
# joints per side (-1 is the side nearest the camera): withers, shoulder point, elbow, carpus, paw
FORE = {-1: ((-.052, -.235, .815), (-.098, -.415, .600), (-.112, -.285, .475), (-.128, -.500, .372), (-.130, -.512, .262)),
        1: ((.052, -.255, .800), (.098, -.405, .575), (.110, -.225, .455), (.112, -.300, .175), (.114, -.345, .070))}
# hip, stifle, hock, paw
HIND = {-1: ((-.068, .420, .700), (-.112, .285, .455), (-.110, .560, .290), (-.112, .500, .068)),
        1: ((.068, .430, .700), (.116, .335, .440), (.112, .665, .305), (.114, .640, .068))}
PAWS = [(FORE[-1][4], (-.05, -.55, -.80), (-.05, -.84, .50), 1.0, .3), (FORE[1][4], (.10, -1, 0), Z, 1.12, .0), (HIND[-1][3], (-.08, -1, 0), Z, 1.0, .0), (HIND[1][3], (.14, -1, 0), Z, 1.0, .0)]
SPINE = A((0, .52, .715), (0, .40, .775), (0, .22, .785), (0, .04, .765), (0, -.12, .780), (0, -.26, .805), (-.004, -.38, .785), (-.03, -.50, .737), (-.07, -.60, .697))
TAIL = A((0, .50, .705), (.005, .60, .655), (.02, .70, .555), (.045, .80, .455), (.06, .91, .400), (.05, 1.02, .405))


def outward(s):
    a, b, c = (s.V[s.F[:, i]].astype(float) for i in range(3)); return s if (np.cross(b - a, c - a) * a).sum() > 0 else Sculpt(s.V, s.F[:, ::-1].copy())


_mesh = Field.mesh
def mesh(f, lo, hi, h, **k):
    """Kit mesher with outward winding (push, cavity and ao rely on it) and without stray specks."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    s = _mesh(f, lo, hi, h, **k); n = len(s.V); l = connected_components(coo_matrix((np.ones(2 * len(s.F)), (s.F[:, [0, 1]].ravel(), s.F[:, [1, 2]].ravel())), (n, n)), False)[1]
    return outward(s.keep(np.bincount(l)[l] > 60))
Field.mesh = mesh


def blade(pts, w, t, up, box=0, n=3):
    """Swept blade with a ridged diamond section (or a rounded box): w = half widths, t = half thicknesses, up = thickness direction(s)."""
    m = len(pts); up = np.broadcast_to(np.asarray(up, float), (m, 3))
    S = spline(np.column_stack([pts, np.broadcast_to(w, m), np.broadcast_to(t, m), up]), n); P = S[:, :3].astype(F32); w, t = np.maximum(S[:, 3:5], 1e-3).T.astype(F32)
    T = norm(np.gradient(P, axis=0)); X = norm(np.cross(S[:, 5:], T)).astype(F32); N = np.cross(T, X).astype(F32)
    mid = (P.min(0) + P.max(0)) / 2; rad = np.linalg.norm(P - mid, axis=1).max() + max(w.max(), t.max())
    def f(p):
        far = np.linalg.norm(p - mid, axis=-1) - rad; near = far < .3 * rad                                    # cheap bound for distant points
        if not near.all():
            if near.any(): far[near] = f(p[near])
            return far
        best = np.full(p.shape[:-1], 1e6, F32); out = best.copy()
        for i in range(len(P) - 1):
            e = P[i + 1] - P[i]; L = np.linalg.norm(e); q = p - P[i]; h = (q @ e) / (L * L); c = np.clip(h, 0, 1); r = q - c[..., None] * e
            x = X[i] + c[..., None] * (X[i + 1] - X[i]); y = N[i] + c[..., None] * (N[i + 1] - N[i])
            a, b, D = np.abs((r * x).sum(-1)), np.abs((r * y).sum(-1)), (r * r).sum(-1); ww, tt = w[i] + c * (w[i + 1] - w[i]), t[i] + c * (t[i + 1] - t[i])
            d = np.hypot((a - ww + box).clip(0), (b - tt + box).clip(0)) - box + np.minimum(np.maximum(a - ww, b - tt) + box, 0) if box else (a * tt + b * ww - ww * tt) / np.hypot(ww, tt)
            ov = np.abs(h - c) * L; d = np.where(ov > 0, np.maximum(d, ov), d); k = D < best; best = np.where(k, D, best); out = np.where(k, d, out)
        return out * .85
    return f


def limb(f, a, b, fwd, side):
    """Muscle placer: rows of (t along the bone, outwards, forwards, radius)."""
    a, b = A(*a), A(*b); R = axes(b - a, fwd); o = side * np.sign(R[0, 0])
    def m(rows, k=.012): f.add(tube([a + (b - a) * t + R[:, 0] * s * o + R[:, 1] * d for t, s, d, _ in rows], [r[3] for r in rows]), k)
    return m


def paws(f, claws):
    for p, d, up, k, curl in PAWS:
        p, d = A(*p), norm(A(*d)); x = norm(np.cross(d, A(*up))); n = np.cross(x, d); g = lambda u, v, w: p + (x * u + d * v + n * w) * k
        f.add(ell(g(0, .012, -.018), (.034 * k, .036 * k, .026 * k), np.stack([x, d, n], 1)), .02)
        for u, v in ((-.033, -.012), (-.0125, .006), (.0125, .006), (.033, -.012)):
            y = u * 1.18
            f.add(tube([g(u * .55, -.01, .0), g(u * .95, .026 + v, .002), g(y, .046 + v, -.006 - curl * .01), g(y * 1.03, .066 + v, -.030 - curl * .015), g(y * 1.03, .078 + v, -.044 - curl * .02)], [.0125, .0138, .0150, .0135, .0125]), .0045)
            f.add(ell(g(y * 1.03, .066 + v, -.050 - curl * .02), (.0125 * k, .016 * k, .011 * k)), .004)                    # toe pad
            f.add(tube([g(u * .55, -.01, .012), g(u * .95, .026 + v, .0145), g(y, .046 + v, .007)], [.003, .0035, .002]), .006)   # tendon
            claws.append([g(y * 1.03, .074 + v, -.036 - curl * .02), g(y * 1.05, .093 + v, -.034 - curl * .03), g(y * 1.08, .110 + v, -.046 - curl * .04), g(y * 1.10, .118 + v, -.062 - curl * .05)])
        f.add(ell(g(0, .022, -.050), (.028 * k, .024 * k, .013 * k)), .006)


def body(f, claws):
    f.add(tube(SPINE, [.040, .046, .040, .044, .050, .062, .078, .080, .070]), .02)
    f.add(ell((0, -.215, .625), (.112, .235, .178), euler(x=-8)), .05); f.add(ell((0, .00, .655), (.098, .17, .125), euler(x=12)), .06); f.add(ell((0, -.35, .545), (.050, .085, .10), euler(x=-15)), .05)
    f.add(tube([(0, .02, .655), (0, .15, .705), (0, .28, .715), (0, .42, .700)], [.092, .060, .055, .062]), .05)
    f.add(tube([(0, -.30, .695), (-.012, -.42, .678), (-.045, -.53, .650), (-.09, -.63, .620)], [.125, .098, .083, .078]), .05)            # neck
    for s in (-1, 1):
        f.add(tube([(s * .045, -.40, .60), (s * .052 - .02, -.50, .630), (s * .055 - .075, -.62, .63)], [.030, .022, .024]), .018)         # brachiocephalic cord
        f.add(tube([(s * .04, -.24, .82), (s * .062 - .01, -.40, .765), (s * .055 - .05, -.54, .705)], [.030, .034, .028]), .02)
    f.add(tube([(-.004, -.42, .585), (-.05, -.53, .572), (-.095, -.62, .56)], [.022, .021, .024]), .02)                                    # windpipe
    ribs = []
    for s in (-1, 1):
        for i in range(11):                                                                                                                # ribs hug the surface
            y, z1 = -.33 + .043 * i, .47 + .0016 * i * i; t = np.linspace(0, 1, 9); z = .77 + (z1 - .77) * t; yy = y + .075 * np.sin(t * 2.2) - .02 * t
            h = f.raycast(np.column_stack([np.full(9, s * .3), yy, z]), np.tile((-s, 0, 0), (9, 1)), 40); h = h[np.abs(h[:, 0]) > .02]
            if len(h) > 4: ribs.append((h + (h - np.roll(h, 1, 0)) * 0 - A(s * .003, 0, 0), i))
    for h, i in ribs: f.add(tube(h, np.interp(np.linspace(0, 1, len(h)), [0, .3, .8, 1], [.006, .0095, .0095, .006])), .010)
    for y in np.arange(-.34, .50, .036):                                                                                                   # vertebrae
        j = np.interp(-y, -SPINE[:, 1], SPINE[:, 2]); r = np.interp(y, [-.4, -.26, 0, .5], [.075, .062, .044, .040]); f.add(ell((0, y, j + r - .002), (.009, .012, .013)), .012)
    for s in (-1, 1):
        f.sub(ell((s * .092, .245, .690), (.030, .070, .050)), .05)                                                                        # flank hollow
        f.add(tube([(s * .030, .27, .800), (s * .064, .325, .802), (s * .070, .385, .770)], [.012, .019, .014]), .018); f.add(ell((s * .040, .530, .715), (.020, .028, .022)), .02)
        # foreleg
        W, S, E, C, M = [A(*p) for p in FORE[s]]; m = limb(f, W, S, (0, -1, 0), s)
        m([(-.02, .010, .030, .014), (.3, .024, .036, .024), (.75, .020, .020, .026), (1.02, 0, 0, .027)], .02); m([(.02, .014, -.045, .014), (.4, .026, -.050, .024), (.8, .018, -.035, .020)], .02); m([(-.05, .020, -.008, .009), (.5, .044, -.006, .009), (.85, .040, -.002, .010)], .008)
        m = limb(f, S, E, (0, -1, 0), s); m([(0, .004, .0, .032), (.5, .008, .012, .030), (1, .0, .006, .025)], .02)
        T = W * .55 + S * .45 + A(0, .085, -.03); f.add(tube([T, (T + E) / 2 + A(s * .016, .022, .0), E + A(0, .024, .012)], [.030, .040, .017]), .018)     # triceps
        f.add(tube([T + A(s * .01, -.05, 0), (T + E) / 2 + A(s * .022, -.024, .0), E + A(s * .010, .002, .012)], [.022, .026, .015]), .008); f.add(ell(E + A(0, .024, .004), (.013, .015, .020)), .008)
        m = limb(f, E, C, (0, -1, .3), s); m([(-.02, .0, .0, .025), (.18, .004, .006, .030), (.45, .002, .002, .023), (.78, 0, 0, .0165), (1, 0, 0, .0195)], .012)
        m([(.02, .016, .010, .012), (.25, .020, .016, .013), (.55, .011, .013, .007), (1.0, .004, .015, .0045)], .005); m([(.02, .006, -.020, .012), (.3, .010, -.019, .012), (.6, .004, -.015, .006), (.96, .003, -.017, .006)], .005); m([(.05, -.014, .0, .012), (.35, -.012, -.004, .010), (.8, -.006, -.006, .005)], .006)
        f.add(ell(C - norm(C - E) * .002 + norm(np.cross(np.cross(C - E, A(0, -1, .3)), C - E)) * .004, (.021, .021, .019)), .008); b = C + norm(E - C) * .004 + A(0, .021, .002); f.add(ell(b, (.010, .010, .014)), .008)
        m = limb(f, C, M, (0, -1, .2), s); m([(0, 0, 0, .0185), (.5, 0, 0, .0170), (1, 0, 0, .0215)], .010)
        for u in (-.011, -.004, .004, .011): m([(.0, u * .8, .013, .004), (.5, u, .014, .0038), (1.05, u * 1.7, .017, .004)], .004)
        m([(.15, -.018, -.006, .008), (.45, -.022, -.004, .0075)], .005); d = norm(M - C); q = C + d * .055 + A(-s * .022, 0, 0); claws.append([q, q + d * .012 + A(0, -.006, 0), q + d * .022 + A(0, -.006, 0), q + d * .028])
        # hind leg
        H, K, O, M = [A(*p) for p in HIND[s]]; m = limb(f, H, K, (0, -1, 0), s); m([(-.25, .0, .0, .050), (.2, .010, .008, .054), (.65, .006, .010, .043), (1, 0, .004, .030)], .03)
        m([(-.12, .022, .035, .024), (.4, .022, .042, .027), (.95, .008, .022, .016)], .012); f.add(tube([(s * .045, .525, .705), (s * .088, .505, .600), K * .72 + O * .28 + A(s * .006, .025, .012)], [.028, .042, .016]), .022)
        f.add(tube([(s * .062, .480, .725), (s * .108, .440, .590), K + A(s * .006, .030, .0)], [.024, .031, .014]), .010); f.add(ell(K + A(0, -.014, .004), (.017, .015, .021)), .010)
        m = limb(f, K, O, (0, -1, -.5), s); m([(0, 0, 0, .029), (.2, 0, .002, .029), (.5, 0, .002, .020), (.85, 0, .002, .0145), (1, 0, 0, .018)], .015); m([(.05, .012, -.024, .018), (.28, .012, -.026, .022), (.5, .004, -.024, .010)], .012)
        m([(.08, .015, .014, .012), (.35, .012, .016, .011), (.7, .004, .012, .005), (1, .002, .016, .005)], .006); c = O + norm(O - K) * .020 + A(0, .010, .016)
        f.add(tube([K * .55 + O * .45 + A(0, .030, .008), K * .22 + O * .78 + A(0, .030, .020), c], [.009, .0058, .0085]), .005); f.add(tube([c, O + A(0, .010, -.02)], [.013, .012]), .010)                 # Achilles tendon and heel
        for u in (-.011, .011): f.add(ell(O + A(u * 1.3, -.004, 0), (.010, .013, .014)), .006)
        m = limb(f, O, M, (0, -1, 0), s); m([(0, 0, 0, .0180), (.5, 0, 0, .0150), (1, 0, 0, .0200)], .010); m([(-.05, 0, -.016, .010), (.5, 0, -.013, .006), (.95, 0, -.012, .007)], .005)
        for u in (-.009, 0, .009): m([(.05, u * .8, .013, .004), (.5, u, .012, .0036), (1.05, u * 1.9, .016, .004)], .004)
    f.add(tube(TAIL, [.030, .021, .017, .014, .011, .006]), .025); f.add(tube([(0, -.10, .465), (0, -.32, .455), (0, -.42, .50)], [.012, .016, .012]), .03); paws(f, claws)
    for i, t in enumerate(np.linspace(.08, .95, 14)): f.add(ell(spline(TAIL, 20)[int(t * 99)] + A(0, 0, .006), A(.7, 1.1, .7) * (.0195 * (1 - .62 * t))), .014)


JAW = [(.45, -.10, -.42, .15), (.37, -.55, -.80, .115), (.25, -1.05, -1.02, .10), (.13, -1.45, -1.13, .085), (0, -1.58, -1.15, .085)]
LIP = [(.05, -1.90, -.38, .055), (.20, -1.74, -.42, .075), (.29, -1.35, -.40, .075), (.35, -.95, -.38, .075), (.42, -.55, -.42, .08), (.46, -.30, -.55, .07)]
on = lambda T, s, dz=0, k=1, dr=0: ([(x * s * k, y, z + dz) for x, y, z, _ in T], [r + dr for *_, r in T])


def head(f):
    f.frame(HO, HR, HS)
    f.add(ell((0, .05, .05), (.56, .74, .52)), .2); f.add(tube([(0, -.45, -.02), (0, -1.1, -.12), (0, -1.72, -.20)], [.38, .25, .17]), .2); f.add(tube([(0, .3, -.1), (0, -.2, -.45)], [.45, .33]), .2)
    for s in (-1, 1):
        f.add(ell((s * .44, -.08, -.22), (.22, .42, .36)), .12); f.add(tube(*on(LIP, s)), .07); f.add(tube(*on(JAW, s)), .06); f.add(tube([(s * .43, -.36, -.42), (s * .40, -.48, -.60), (s * .38, -.55, -.76)], [.07, .045, .06]), .06)
        # torn ear, laid back
        f.add(blade([(s * .42, .20, .30), (s * .66, .42, .44), (s * .82, .86, .46), (s * .84, 1.34, .30)], [.20, .27, .22, .03], [.12, .055, .04, .02], (s * .5, -.35, .8), .02), .07)
        f.sub(blade([(s * .55, .30, .47), (s * .70, .50, .545), (s * .82, .84, .555), (s * .84, 1.2, .40)], [.09, .17, .13, .02], [.05, .06, .05, .02], (s * .5, -.35, .8), .02), .05)
    f.sub(ell((-.98, .98, .42), (.10, .09, .3)), .02); f.sub(ell((.95, .72, .42), (.12, .06, .3)), .02); f.sub(ell((-.66, 1.18, .42), (.08, .06, .3)), .02)
    f.add(tube([(0, -.1, -.80), (0, -.7, -1.04), (0, -1.3, -1.15)], [.26, .17, .09]), .12); f.sub(ell((0, -.62, -.66), (.27, .72, .17), euler(x=14)), .08)
    for s in (-1, 1): f.add(tube(*on(JAW[1:], s, .075, .93, -.045)), .03); f.add(tube(*on(LIP[:5], s, -.03, .84, -.02)), .03)        # gums
    f.frame()


def horn_rows():
    """Mask plates in head units: points, half widths, half thicknesses, outward direction."""
    R = [([(0, -2.12, -.62), (0, -1.98, -.22), (0, -1.45, .06), (0, -.80, .28), (0, -.15, .60), (0, .55, .78), (0, 1.25, .90)], [.03, .17, .25, .27, .30, .22, .02], [.05, .20, .20, .20, .20, .16, .03], (0, -.3, 1))]
    for s in (-1, 1):
        b = s < 0; q = lambda P: [(x * s, y, z) for x, y, z in P]
        R += [(q([(.04, -2.02, -.50), (.17, -1.70, -.27), (.30, -1.20, -.17), (.44, -.66, -.14), (.63, -.10, -.12), (.88, .42, -.06), (1.14, .86, .06)]), [.05, .19, .22, .25, .24, .16, .01], [.05, .12, .13, .14, .14, .10, .02], (s, -.25, .35)),
              (q([(.07, -1.42, .06), (.24, -1.00, .20), (.43, -.62, .32), (.62, -.10, .55), (.84, .55, .82), (1.02, 1.15, 1.16), (.98, 1.62, 1.74)] if b else [(.07, -1.42, .06), (.24, -1.00, .20), (.43, -.62, .32), (.62, -.10, .55), (.84, .52, .80), (1.0, .98, 1.10), (.97, 1.30, 1.50)]), [.05, .15, .22, .29, .26, .17, .01] if b else [.05, .15, .22, .29, .26, .16, .01], [.05, .12, .15, .19, .17, .11, .02] if b else [.05, .12, .15, .19, .17, .11, .02], (s * .45, -.55, .75)),
              (q([(.20, -.35, .48), (.34, .25, .82), (.44, .95, 1.02), (.42, 1.45, 1.42)]), [.18, .20, .13, .01], [.12, .14, .09, .02], (s * .4, -.3, 1)),
              (q([(.50, -.45, .20), (.80, .08, .36), (1.10, .50, .56), (1.38, .78, .86)]), [.15, .17, .11, .01], [.10, .12, .08, .02], (s * .8, -.6, .5)),
              (q([(.42, -.72, -.30), (.62, -.25, -.40), (.84, .20, -.42), (1.06, .62, -.34)]), [.09, .15, .11, .01], [.07, .10, .07, .02], (s, -.4, -.1)),
              (q([(.50, -.05, -.42), (.68, .30, -.60), (.80, .70, -.70)]), [.12, .11, .01], [.08, .07, .02], (s, -.3, -.3))]
        R += [(q([(x, y, z), (x + .10, y + .22, z + .12), (x + .17, y + .42, z + .30 * h)]), [.08, .07, .01], [.06, .05, .015], (s * .5, -.5, .7)) for x, y, z, h in ((.24, -.92, .28, 1.2), (.44, -.42, .50, 1.3), (.60, .0, .72, 1.1))]
    R += [([(0, y, z), (0, y + .20, z + .16 * h), (0, y + .44, z + .34 * h)], [.10, .08, .01], [.10, .07, .02], (0, -.8, .5)) for y, z, h in ((-1.25, .24, .5), (-.72, .46, .9), (-.15, .76, 1.4), (.45, .92, 1.3))]
    return R


EYE = A((.215, -1.03, -.015), (.330, -.80, .055), (.455, -.56, .165))                    # slit, inner to outer corner
def eye_line(f, s):
    """Slit axis cast on to the mask, and the direction it looks in."""
    d = HR @ norm(A(s * .62, -.78, .10)); o = HO + (EYE * (s, 1, 1)) @ HR.T * HS; return f.raycast(o + d * .15, np.tile(-d, (3, 1)), 60), d


def mask_field(slit=True):
    f = Field(); f.frame(HO, HR, HS); f.add(tube([(0, -1.75, -.13), (0, -1.0, .0), (0, -.35, .12), (0, .2, .25)], [.16, .34, .52, .46]), .05)
    for p, w, t, u in horn_rows(): f.add(blade(p, w, np.minimum(np.array(t) * 1.45, np.array(w) * 1.0), u), .03)
    f.sub(ell((0, -.9, -1.02), (.62, 1.6, .62)), .04)
    f.frame()
    if slit:
        cuts = [eye_line(f, s) for s in (-1, 1)]
        for h, d in cuts:
            for k, w in ((-.004, .85), (.002, 1.0), (.009, 1.35), (.017, 1.9)): f.sub(tube(h + d * k, np.array([.0016, .0056, .0020]) * w), .003)
    return f


def chunk(a, b, r, seed):
    """Kit shard, closed at the base."""
    f, z = shard(a, b, r, seed, 5), norm(b - a); return lambda p: np.maximum(f(p), -(p - a) @ z)


def ridge_field():
    """Shards along the spine: a leaning main blade per station with chunky side splinters and rubble at the root."""
    f = Field(); g = np.random.default_rng(12); C = spline(SPINE, 12)[:, :3]; roots = []
    for y, L in ((-.47, .060), (-.40, .125), (-.355, .075), (-.30, .175), (-.225, .235), (-.165, .130), (-.115, .175), (-.03, .070), (.015, .110), (.10, .055), (.15, .080), (.25, .042), (.30, .062), (.41, .034), (.45, .045)):
        c = C[np.abs(C[:, 1] - y).argmin()].copy(); r = np.interp(y, [-.5, -.4, -.26, 0, .5], [.072, .076, .062, .044, .040]); c[2] += r - .028; roots.append(c + A(0, 0, .03)); L2 = L * g.uniform(.9, 1.1)
        for j in range(3 if L > .06 else 2):
            k = 1 if j == 0 else g.uniform(.40, .78); s = 0 if j == 0 else (-1) ** j; b = c + A(s * .016 + g.normal(0, .003), g.normal(0, .008) + abs(s) * .012, 0); l = L2 * k + .03
            d = norm(A(s * .45 + g.normal(0, .14), .55 + g.normal(0, .22), 1)); e = norm(d + A(s * .1, .45, -.1)); w = (.0130 + .125 * L) * (1 if j == 0 else .75)
            f.add(blade([b, b + d * l * .5, b + d * l * .75 + e * l * .12, b + d * l * .82 + e * l * .32], [w, w * .92, w * .5, .001], [w * .85, w * .75, w * .42, .001], (1, .25 * s, 0) if j == 0 else (g.normal(0, 1), .3, .2)), .003)
        for _ in range(3):
            a = c + A(g.normal(0, .016), g.normal(0, .020), .014); f.add(chunk(a, a + norm(A(g.normal(0, .6), g.normal(.3, .4), 1)) * (.020 + .12 * L), .006 + .035 * L, int(g.integers(999))), .002)
    T = spline(TAIL, 10)[:, :3]
    for i, L in ((26, .022), (33, .030), (39, .040), (45, .050), (49, .055)):
        c = T[i]; b = c - A(0, 0, .004); roots.append(c + A(0, 0, .008)); d = norm(A(g.normal(0, .3), .7, .7)); f.add(blade([b, b + d * L * .5, b + d * L + A(0, .3 * L, 0)], [.010, .010, .001], [.007, .006, .001], (1, 0, 0)), .003)
    return f, np.array(roots)


def rock(s, R, big, small, amp, stretch=(1, .45, 1), seed=1, field=None):
    """Chipped-obsidian displacement: tilted fracture facets at two sizes, flaked steps and few deep splits."""
    V = s.V; q = V @ R; W = q + np.stack([noise(V + 9 * i, 40) for i in range(3)], 1) * big * .14; d = 0; E = []
    for size, k, sd in ((big, 1, seed), (small, .36, seed + 5)):
        a, b, c = voronoi(W, size, sd, stretch); g = np.random.default_rng(sd); n = np.maximum(np.bincount(c), 1); T = g.normal(0, 1, (len(n), 3)) * stretch; ph = (q * T[c]).sum(1); ph -= (np.bincount(c, ph) / n)[c]
        d = d + k * amp * (np.clip(ph / size * .75, -1, 1) + .35 * g.uniform(-1, 1, len(n))[c]); E.append(np.exp(-((b - a) / .0009) ** 2)); d = d - .00012 * k * E[-1]
    if field is not None: d = d * np.clip(-field.many(V - s.normals() * .009) / .007, .12, 1)                 # keep thin edges clean
    return d + .0004 * noise(q * (1, .25, 1), 120, 3) - .0007 * sstep(.2, .55, noise(q * (1, .16, 1), 170, 2)), E


def rock_paint(s, field, cracks, g=.8, ao=None):
    V = s.V; c0, c1 = s.cavity((.0016, .006)); n1, n2 = noise(V, 28, 3), noise(V * (1, .4, 1), 220, 2); ao = s.ao(field, .04); e = np.clip(c0 * 1.4 + .3 * n2 * (c0 > 0), 0, 1)
    col = mix(srgb(17, 18, 22), srgb(38, 40, 46), sstep(-.3, .6, n1)) * (1 + .5 * n2)[:, None]; col = mix(col, srgb(96, 102, 114), e * .5); col = mix(col, srgb(7, 7, 8), np.clip(-c0 - .5 * c1, 0, 1) * .8)
    dust = sstep(.4, .95, s.normals()[:, 2]) * sstep(-.1, .5, n1); col = mix(col, srgb(60, 59, 60), dust * .25); r = .47 + .22 * n1 + .16 * n2 + .25 * dust + .1 * e
    k = np.clip(cracks, 0, 1); emi = (k ** 1.6)[:, None] * srgb(50, 195, 255) * 6 * g; return np.clip(col, 0, 1), np.column_stack([ao, np.clip(r, .30, .9), r * 0]), emi


def facing(f, P, d): return f.raycast(np.asarray(P, F32) - A(*d) * .3, np.tile(d, (len(P), 1)), 60)


def build_mask():
    f = mask_field(); s = f.mesh(HO - .33, HO + .36, .0011 * Q); H = HO + A(*[0, 0, 0]); d, E = rock(s, HR, .038, .017, .0028, field=f); g = np.random.default_rng(2)
    L = []
    for l in ([(.43, -.52, .19), (.60, -.18, .30), (.70, .10, .28)], [(.22, -1.06, -.03), (.17, -1.36, -.06), (.20, -1.60, -.16)], [(.40, -.66, .02), (.47, -.40, -.12), (.62, -.15, -.10)], [(.66, .0, .62), (.72, .28, .78), (.80, .55, 1.0)]):
        for sd in (-1, 1): q = spline(np.array(l) * (sd, 1, 1), 5); q[1:-1] += g.normal(0, .016, (len(q) - 2, 3)); L.append(HO + q @ HR.T * HS)
    q = spline(A((.03, -.5, .55), (-.05, -.85, .42), (.04, -1.15, .27)), 5); L.append(HO + (q + g.normal(0, .015, q.shape)) @ HR.T * HS)
    ck = s.strokes(L, .0010, 1, 0); s.push(d - .0022 * ck); N = s.normals(); q = (s.V - HO) @ HR / HS; u = np.abs(q[:, 0]); t = spline(EYE, 10); D = cKDTree(t).query(np.column_stack([u, q[:, 1:]]))[0]
    col, orm, emi = rock_paint(s, f, ck * sstep(-.5, .3, noise(s.V, 30, 2)), 1); emi += (sstep(.16, .05, D) ** 2)[:, None] * srgb(40, 170, 240) * .5; save_part(TMP + '/mask.npz', s, col, orm, emi); print('mask', len(s.V))
    f0 = mask_field(False); f = Field()
    for sd in (-1, 1): h, dd = eye_line(f0, sd); f.add(tube(h - dd * .0065, [.0030, .0068, .0032]), .001)
    s = f.mesh(HO - .3, HO + .3, .0008 * Q); q = (s.V - HO) @ HR / HS; D, i = cKDTree(spline(EYE, 20)).query(np.column_stack([np.abs(q[:, 0]), q[:, 1:]])); t = i / 40 - .5
    pupil = sstep(.050, .015, np.abs(t)); c = srgb(38, 178, 255); emi = c * (3.4 * (1 - .96 * pupil) * (.55 + .45 * sstep(.5, .1, np.abs(t))))[:, None]; save_part(TMP + '/eyes.npz', s, emi * 0 + .02, np.column_stack([t * 0 + 1, t * 0 + .15, t * 0]), emi)


def build_ridge():
    f, roots = ridge_field(); s = f.mesh(LO, HI, .0013 * Q); d, E = rock(s, np.eye(3), .034, .016, .0030, (1, 1, .5), 3, f); g = np.random.default_rng(6); L = []
    for i in (2, 3, 4, 5, 7, 10):
        for sd in (-1, 1):
            q = roots[i] + A(sd * .05, 0, -.01) + np.cumsum(np.vstack([(0, 0, 0), g.normal((0, .008, .014), (.0, .008, .004), (6, 3))]), 0); L.append(q)
    ck = s.strokes(L, .0011, 1, 0); s.push(d - .002 * ck); root = sstep(.030, .004, cKDTree(roots).query(s.V)[0] * .7)
    col, orm, emi = rock_paint(s, f, ck * sstep(-.3, .3, noise(s.V, 30, 2))); save_part(TMP + '/ridge.npz', s, col, orm, emi); print('ridge', len(s.V))


rng = np.random.default_rng(11)
def crease_lines(f):
    H = lambda l: HO + np.asarray(l, float) @ HR.T * HS; deep, fine, veins, cords = [], [], [], []
    for s in (-1, 1):
        for i in range(6): fine.append(H([(s * (.30 + .02 * i), -1.45 + .19 * i, -.30), (s * (.36 + .02 * i), -1.40 + .19 * i, -.38), (s * (.37 + .02 * i), -1.38 + .19 * i, -.46)]))
        for i in range(5): deep.append(H([(s * (.50 - .035 * i), -.42 - .12 * i, -.46 - .05 * i), (s * (.48 - .035 * i), -.50 - .12 * i, -.68 - .05 * i), (s * (.36 - .03 * i), -.52 - .12 * i, -.95 - .05 * i)]))
        for J, seg in ((FORE[s], ((1, 2, 3), (2, 3, 7), (3, 4, 4))), (HIND[s], ((0, 1, 3), (1, 2, 7), (2, 3, 4)))):
            J = [A(*p) for p in J]
            for a, b, m in seg:
                a, b = J[a], J[b]; R = axes(b - a)
                for t in (.93, .98, 1.03) if m > 3 else (): k = rng.uniform(0, 6.3) + np.linspace(0, 3.2, 8); fine.append(a + np.outer(t + .012 * np.sin(k * 2), b - a) + (np.outer(np.cos(k), R[:, 0]) + np.outer(np.sin(k), R[:, 1])) * .03)
                for _ in range(m): t = np.linspace(rng.uniform(0, .3), rng.uniform(.6, 1.), 9); k = rng.uniform(0, 6.3) + np.cumsum(rng.normal(0, .25, 9)); veins.append(a + np.outer(t, b - a) + (np.outer(np.cos(k), R[:, 0]) + np.outer(np.sin(k), R[:, 1])) * .04)
        for i in range(5): x = rng.uniform(.0, .1); veins.append(np.column_stack([np.full(8, s * .11), np.linspace(-.12 + i * .06, .20 + i * .05, 8), .56 + .02 * i + .1 * np.linspace(0, 1, 8) + np.cumsum(rng.normal(0, .006, 8))]))
        for i in range(6): y = -.36 - .035 * i; deep.append([(s * .10 - .02, y, .70), (s * .10 - .025, y - .012, .64), (s * .05 - .03, y - .03, .585)])
        for i in range(4): deep.append([(s * .115, -.13 + i * .018, .70 - i * .05), (s * .12, -.10 + i * .02, .66 - i * .05), (s * .12, -.10 + i * .02, .61 - i * .05)])
    scars = [[(-.12, -.05, .72), (-.125, .02, .65), (-.12, .07, .585)], [(-.12, -.02, .73), (-.125, .045, .665), (-.12, .095, .60)], [(-.12, .02, .735), (-.12, .075, .68), (-.11, .12, .625)], [(-.12, .36, .66), (-.13, .40, .60), (-.13, .41, .54)], [(-.14, -.31, .68), (-.14, -.36, .62), (-.14, -.35, .57)]]
    return deep, fine, veins, [np.array(l) for l in scars]


FLOW = [(HO, SPINE[-2])] + [(SPINE[i + 1], SPINE[i]) for i in range(8)] + [(TAIL[i], TAIL[i + 1]) for i in range(5)] + [((s * .10, -.33, .62), (s * .10, .12, .60)) for s in (-1, 1)] + [((0, -.5, .62), (0, -.38, .46)), ((0, -.35, .46), (0, .2, .62))]
for _s in (-1, 1): FLOW += [(J[i], J[i + 1]) for J in (FORE[_s], HIND[_s]) for i in range(1 if J is FORE[_s] else 0, len(J) - 1)]
def flow(P, N):
    """Fur direction: blend of nearby bone directions, laid on the surface."""
    out = np.zeros_like(P); W = 0
    for a, b in FLOW:
        a, b = A(*a), A(*b); e = b - a; t = np.clip((P - a) @ e / (e @ e), 0, 1); w = np.exp(-(np.linalg.norm(P - a - t[:, None] * e, axis=1) / .035)); out += w[:, None] * norm(e); W = W + w
    out = out / np.maximum(W, 1e-9)[:, None] - A(0, 0, .25); return norm(out - N * (out * N).sum(1, keepdims=True))


IN_HEAD = lambda V: (lambda q: np.minimum(.55 - q[:, 1], q[:, 2] + 1.62))((V - HO) @ HR / HS)                                       # > 0 on the finer head mesh
def mange(V): return sstep(.16, .36, noise(V + 2, 7.5, 3)) * sstep(.95, .80, -V[:, 1] + .1 * noise(V, 20))


def build_body(): build_flesh('body')
def build_head(): build_flesh('head')
def build_flesh(only='body,head'):
    f = Field(); claws = []; body(f, claws); head(f); np.savez(TMP + '/claws_p.npz', P=np.array(claws)); mk, (rg, roots) = mask_field(), ridge_field(); deep, fine, veins, scars = crease_lines(f)
    for name, h in (('body', .0017), ('head', .0010)):
        if name not in only: continue
        s = f.mesh(LO, HI, h * Q) if name == 'body' else f.mesh(HO - .33, HO + .33, h * Q); m = IN_HEAD(s.V); s = s.keep(m > -.02 if name == 'head' else m < .02); s.relax(1); V = s.V.copy(); hd = name == 'head'; print('meshed', len(V), round(time.time() - t0), flush=True)
        q = (V - HO) @ HR / HS; dr = rg.many(V); dm = mk.many(V) if hd else dr * 0 + 1; lip = np.minimum(dr, dm); N = s.normals(); F_ = flow(V, N); tear = noise(V, 70, 2)
        vein = s.strokes(veins, .0016, 1, 0); sc = s.strokes(scars, .0030, 1, 0); d = s.strokes(deep, .0030, -.0032) + s.strokes(fine, .0013, -.0014) + vein * .0013 - sc * .0035 + s.strokes(scars, .0065, .0018, 0)
        d += .0011 * noise(V, 30, 2) + .0048 * np.exp(-((lip - .007 - .004 * tear) / .0042) ** 2) - .003 * sstep(.005, .0, lip)                                        # swollen torn rim round the crystal
        for k, a in ((260, .0004), (110, .0007)): d += a * noise(V - F_ * (V * F_).sum(1, keepdims=True) * .8, k, 2) * (0 if hd else 1)
        s.push(d); N = s.normals()
        if CLAY: save_part(f'{TMP}/{name}.npz', s, V * 0 + .3, V * 0 + .5); continue
        c0, c1 = s.cavity((.0025, .008)); ao = s.ao(f, .06); n1, n2, n3 = noise(V, 8, 3), noise(V + 5, 28, 3), noise(V + 9, 150, 2); bald = mange(V)
        col = mix(srgb(44, 43, 45), srgb(70, 68, 69), sstep(-.4, .5, n1)); col = mix(col, srgb(104, 86, 82), bald * (.52 + .3 * n2)); low = sstep(.30, .05, V[:, 2]); col = mix(col, srgb(44, 40, 40), low * .7)
        col = mix(col, srgb(54, 46, 54), .45 * vein); col = mix(col, srgb(150, 96, 88), sc * .7); wound = sstep(.017, .004, lip + .004 * tear); col = mix(col, srgb(104, 26, 24), wound * .85); col = mix(col, srgb(26, 12, 13), sstep(.006, .0, lip))
        cav = np.clip(-c0 * 1.1, 0, 1) * .8 + np.clip(-c1, 0, 1) * .5; col = mix(col, col * srgb(100, 74, 70), np.clip(cav, 0, .95)); col = mix(col, col * 1.5 + .01, np.clip(c0, 0, 1) * .5) * (1 + .3 * n3)[:, None]; rough = .60 + .1 * n2 + .1 * cav - .16 * wound
        if hd:
            u = np.abs(q[:, 0]); jt = lambda T, dz, k: cKDTree(spline(np.array(T) * (k, 1, 1, 1) + (0, 0, dz, 0), 20)[:, :3]).query(np.column_stack([u, q[:, 1:]]))[0]
            gum = np.maximum(sstep(.125, .085, jt(JAW[1:], .09, .90)), sstep(.125, .085, jt(LIP[:5], -.05, .80))); inside = (u < np.interp(-q[:, 1], [.3, 1, 1.8], [.36, .24, .10])) & (q[:, 1] < -.05) & (q[:, 2] < -.28) & (q[:, 2] > np.interp(-q[:, 1], [0, .55, 1.05, 1.6], [-.65, -.86, -1.05, -1.12]))
            wet = np.maximum(gum, inside * 1.); col = mix(col, mix(srgb(98, 46, 48), srgb(44, 22, 28), sstep(-.1, .35, n2)), wet * .95); rough = rough * (1 - wet) + .16 * wet; edge = sstep(.10, .05, np.minimum(jt(LIP, 0, 1), jt(JAW, 0, 1)) - .03) * (1 - wet); col = mix(col, srgb(26, 22, 24), edge * .8); rough -= .25 * edge
        emi = (np.exp(-((lip - .003) / .002) ** 2) * sstep(.25, .6, noise(V, 22, 2)))[:, None] * srgb(40, 170, 240) * .08
        save_part(f'{TMP}/{name}.npz', s, np.clip(col, 0, 1), np.column_stack([ao, np.clip(rough, .1, 1), ao * 0]), emi); print(name, len(V), round(time.time() - t0), flush=True)


def simple(s, field, base, alt, dirt, rough, metal=0, wear=None, grain=(1, 1, 1), sc=30):
    n, m = noise(s.V * grain, sc, 3), noise(s.V + 3, sc * 4, 2); c0, c1 = s.cavity((.0012, .004)); ao = s.ao(field, .02); e = np.clip(c0 * 1.5 + .5 * m * (c0 > .1), 0, 1); cav = np.clip(-c0 - c1 * .6, 0, 1)
    col = mix(mix(srgb(*base), srgb(*alt), sstep(-.3, .5, n)), srgb(*dirt), np.clip(cav + (1 - ao) * .7, 0, 1) * .9) * (1 + .25 * m)[:, None]; r = rough + .15 * m + .2 * cav
    if wear: col = mix(col, srgb(*wear), e); r = r - .2 * e
    return np.clip(col, 0, 1), np.column_stack([ao, np.clip(r, .1, 1), metal * (1 - .8 * cav)])


TEETH = []
for _s in (-1, 1):
    TEETH += [((_s * .235, -1.66, -.40), (_s * .03, -.10, -1), .44, .072), ((_s * .130, -1.40, -1.06), (_s * .02, -.22, 1), .31, .058)]
    TEETH += [((_s * x, y, -.42), (0, -.12, -1), l, .040) for x, y, l in ((.04, -1.86, .13), (.11, -1.83, .15), (.175, -1.77, .18))] + [((_s * x, y, -1.05), (0, -.25, 1), l, .032) for x, y, l in ((.03, -1.56, .11), (.085, -1.53, .12))]
    TEETH += [((_s * np.interp(-y, [.5, 1.35], [.345, .245]), y, -.41), (0, .1, -1), l, r) for y, l, r in ((-1.42, .13, .045), (-1.24, .17, .055), (-1.05, .20, .062), (-.84, .26, .078), (-.62, .18, .065))]
    TEETH += [((_s * np.interp(-y, [.55, 1.05, 1.3], [.335, .225, .17]), y, np.interp(-y, [.55, 1.05, 1.3], [-.72, -.945, -1.02])), (0, .12, 1), l, r) for y, l, r in ((-1.17, .13, .042), (-1.0, .17, .052), (-.82, .21, .064), (-.62, .20, .066))]


def build_mouth():
    f = Field(); f.frame(HO, HR, HS); g = np.random.default_rng(3)
    for b, d, l, r in TEETH:
        b, d = A(*b), norm(A(*d) + g.normal(0, .05, 3)); l *= g.uniform(.9, 1.1); k = A(0, .22, 0) * l if l > .3 else A(0, .1, 0) * l
        f.add(tube([b - d * .05, b + d * l * .45 - k * .1, b + d * l * .8 + k * .3, b + d * l + k], [r, r * .78, r * .40, .004]), .004)
    f.frame(); s = f.mesh(HO - .33, HO + .3, .0007 * Q); s.relax(1); q = (s.V - HO) @ HR / HS; root = np.clip(np.where(q[:, 2] > -.75 - .25 * sstep(-.7, -1.2, q[:, 1]) + .0, (q[:, 2] + .62) / .22, 0), 0, 1)
    s.push(.0003 * noise(s.V * (1, 1, .3), 500, 2)); c, o = np.zeros((len(q), 3)), np.zeros((len(q), 3)); c[:] = srgb(190, 180, 156); n = noise(s.V, 90, 2); rt = cKDTree(np.array([HO + A(*t[0]) @ HR.T * HS for t in TEETH])).query(s.V)[0]
    c = mix(c, srgb(104, 70, 44), sstep(.016, .002, rt) * .85) * (1 + .25 * n)[:, None]; o[:] = (1, .22, 0); save_part(TMP + '/teeth.npz', s, c, o)
    f = Field(); f.frame(HO, HR, HS); T = [(0, -.30, -.78), (0, -.70, -.84), (.02, -1.10, -.93), (.07, -1.42, -.98), (.13, -1.62, -1.10), (.16, -1.70, -1.26)]; f.add(blade(T, [.17, .19, .185, .165, .13, .05], [.07, .07, .06, .05, .04, .03], (0, 0, 1) if 0 else [(0, 0, 1)] * 3 + [(0, -.3, 1), (0, -.8, .7), (0, -1, .3)], .035), .01)
    f.frame(); s = f.mesh(HO - .33, HO + .3, .0008 * Q); s.relax(3); l = spline(np.array(T), 5); d = s.strokes([HO + l @ HR.T * HS + HR @ A(0, 0, .05) * HS], .0016, -.0022); c1, c2, _ = voronoi(s.V, .0022, 2); s.push(d + .0003 * sstep(0, .0008, c2 - c1) + .0008 * noise(s.V, 60, 2))
    n = noise(s.V, 50, 3); c = mix(srgb(116, 62, 66), srgb(72, 40, 48), sstep(-.3, .4, n)); save_part(TMP + '/tongue.npz', s, c, np.column_stack([n * 0 + 1, n * 0 + .2, n * 0]))
    # saliva strings
    f = Field(); f.frame(HO, HR, HS)
    for a, b, r in (((-.24, -1.60, -.80), (-.19, -1.36, -.98), .007), ((-.33, -.95, -.50), (-.27, -.98, -.96), .005), ((-.14, -1.60, -1.20), (-.15, -1.58, -1.62), .009), ((.20, -1.5, -.6), (.17, -1.4, -.95), .005)): a, b = A(*a), A(*b); f.add(tube([a, (a + b) / 2, b], [r * 1.6, r * .7, r * 1.7]), .004)
    f.frame(); s = f.mesh(HO - .33, HO + .3, .0006); save_part(TMP + '/spit.npz', s, s.V * 0 + .8, s.V * 0 + (1, .05, 0))


def build_claws():
    f = Field()
    for p in np.load(TMP + '/claws_p.npz')['P']: b = np.linalg.norm(p[-1] - p[0]) > .035; f.add(tube(p, [.0078, .0072, .0048, .0006] if b else [.005, .0045, .003, .0005], squash=(norm(np.cross(p[1] - p[0], p[3] - p[1]) + 1e-9), .72)), .002)
    s = f.mesh(LO, HI, .0009 * Q); d, _ = rock(s, np.eye(3), .012, .005, .0006); s.push(d); c, o, e = rock_paint(s, f, s.V[:, 0] * 0); save_part(TMP + '/claws.npz', s, c, o)


NA = norm(A(-.055, -.13, -.042)); NC = A(-.018, -.462, .661)                                  # collar axis and centre
def collar_ring(f, n=40):
    R = axes(NA, (0, 0, 1)); k = np.linspace(0, 2 * np.pi, n, endpoint=False); d = np.outer(np.cos(k), R[:, 0]) + np.outer(np.sin(k), R[:, 1]); o = NC + d * .19; h = f.raycast(o, -d, 60); r = ((h - NC) * d).sum(1); r = np.convolve(np.r_[r[-3:], r, r[:3]], np.ones(7) / 7, 'valid')
    return NC + d * (np.maximum(r, r.mean() * .85) + .006)[:, None] + NA * (.006 * np.sin(k * 2))[:, None], d


def build_gear():
    b = Field(); body(b, []); P, D = collar_ring(b); i = np.r_[0:len(P), 0, 1]; low = P[:, 2].argmin(); f = Field(); f.add(blade(P[i], .019, .0032, D[i], .002, 2), .001)
    g = np.random.default_rng(1); j = (low - 6) % len(P); f.add(blade(P[[j - 3, j - 2, j - 1, j]] + D[[j - 3, j - 2, j - 1, j]] * .006, [.018, .018, .018, .010], .003, D[[j - 3, j - 2, j - 1, j]], .002), .001)
    for a in range(4): f.sub(ell(P[g.integers(40)] + NA * .021 * g.choice([-1, 1]), (.006, .006, .004)), .003)
    s = f.mesh(LO, HI, .0009 * Q); s.relax(1); sti = s.strokes([np.vstack([P, P[:1]]) + NA * k + np.vstack([D, D[:1]]) * .004 for k in (-.0145, .0145)], .0011, -.0012, taper=False); s.push(sti + .0009 * noise(s.V, 90, 3) - .0012 * sstep(.25, .5, noise(s.V, 45, 2)))
    save_part(TMP + '/leather.npz', s, *simple(s, f, (48, 33, 25), (30, 22, 19), (10, 8, 7), .55, wear=(78, 58, 44), sc=40)); f = Field()
    for a in range(0, 40, 4):
        if a not in (low, (low + 1) % 40): f.add(ell(P[a] + D[a] * .003, (.0055,) * 3), .001)                                                   # studs
    B = P[(j + 2) % 40] + D[(j + 2) % 40] * .008; T = norm(P[(j + 3) % 40] - P[(j + 1) % 40]); c = [B + NA * x * .023 + T * y * .013 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f.add(tube([c[0], (c[0] + c[1]) / 2, c[1], (c[1] + c[2]) / 2, c[2], (c[2] + c[3]) / 2, c[3], (c[3] + c[0]) / 2], .0028, 4, True), .001); f.add(tube([B - T * .013, B + T * .016 + D[j] * .002], .002), .001)
    C = P[low] + D[low] * .008; r = lambda c, u, v, R, t: f.add(tube([c + (u * np.cos(k) + v * np.sin(k)) * R for k in np.linspace(0, 6.283, 13)[:-1]], t, 3, True), .001)
    r(C - Z * .008, norm(A(-1, -.5, 0)), Z, .011, .0019); fw = norm(A(-.62, -.76, .16)); x = norm(np.cross(Z, fw)); z = norm(np.cross(fw, x) + x * .10); x = np.cross(z, fw); r(C - Z * .024, fw, Z, .0075, .0015); o = C - Z * .030 - z * .030
    t = Field(); t.add(blade([o + z * .027, o + z * .021, o, o - z * .021, o - z * .027], [.012, .018, .0185, .018, .012], .0019, fw, .0012), .001); t.sub(tube([o + z * .0225 - fw * .01, o + z * .0225 + fw * .01], .0034), .001)
    s2 = t.mesh(LO, HI, .0003 * max(Q, 1)); from PIL import Image, ImageDraw, ImageFont
    im = Image.new('L', (370, 540), 0); dr = ImageDraw.Draw(im); ft = lambda n: ImageFont.load_default(n); dr.rounded_rectangle((26, 26, 344, 514), 60, outline=255, width=9)
    for y, tx, n in ((175, 'VESK', 118), (300, 'K-9', 112), (420, '07', 112)): dr.text((185, y), tx, 255, ft(n), 'mm', stroke_width=4)
    im = np.asarray(im) / 255.; q = s2.V - o; u, v = ((q @ x) / .037 + .5) * 370, (.5 - (q @ z) / .054) * 540; e = im[np.clip(v, 0, 539).astype(int), np.clip(u, 0, 369).astype(int)] * ((q @ fw) > .0008); s2.push(-.0008 * e + .0001 * noise(s2.V, 150, 3))
    s = f.mesh(LO, HI, .0008 * Q); a = simple(s, f, (120, 112, 100), (84, 66, 50), (24, 18, 14), .38, .9, (190, 184, 170), sc=60); b_ = simple(s2, t, (142, 134, 118), (98, 82, 62), (20, 15, 12), .42, .9, (150, 143, 128), sc=60); b_[0][e > .3] *= .10
    save_part(TMP + '/metal.npz', Sculpt(np.vstack([s.V, s2.V]), np.vstack([s.F, s2.F + len(s.V)])), np.vstack([a[0], b_[0]]), np.vstack([a[1], b_[1]]))


def strands(root, dirs, N, L, width, droop, col, g, clumps=None, pull=.6, K=5):
    """Real hair ribbons: tapered, bent, drawn together into clumps towards the tip."""
    n = len(root); t = np.linspace(0, 1, K)[None, :, None]; L = L[:, None, None]; bend = g.normal(0, .16, (n, 1, 3)); P = root[:, None] + (dirs[:, None] + bend * t) * t * L + A(0, 0, -1) * droop[:, None, None] * t * t * L
    if clumps is not None: i = cKDTree(root[clumps]).query(root)[1]; P = P + (P[clumps][i] - P) * (pull * t ** 1.3)
    X = norm(np.cross(dirs, N) + g.normal(0, .25, (n, 3)))[:, None]; w = (np.broadcast_to(width, n)[:, None, None] * (1 - t ** 1.6 * .93)); V = np.stack([P - X * w, P + X * w], 2).reshape(-1, 3)
    b = (np.arange(n)[:, None] * 2 * K + np.arange(K - 1) * 2).ravel(); F = np.vstack([np.stack([b, b + 1, b + 3], 1), np.stack([b, b + 3, b + 2], 1)]); T = np.broadcast_to(np.linspace(0, 1, K)[None, :, None], (n, K, 2)).ravel()
    C = np.repeat(col, 2 * K, 0) * (.45 + .85 * T)[:, None]; return V, F, C


def build_fur():
    g = np.random.default_rng(9); b, h = np.load(TMP + '/body.npz'), np.load(TMP + '/head.npz'); O, n0 = [], 0; rg, roots = ridge_field(); f = Field(); body(f, []); ring, D = collar_ring(f)
    V = np.vstack([b['V'], h['V']]); N = np.vstack([Sculpt(z['V'], z['F']).normals() for z in (b, h)]); j = np.r_[np.arange(len(b['V'])), len(b['V']) + g.permutation(len(h['V']))[:len(h['V']) // 3]]; q = (V - HO) @ HR / HS
    def emit(i, L, w, lift, droop, cl, pull, tone, K=5, extra=0):
        nonlocal n0
        if not len(i): return print('no hair here')
        i = i[rg.many(V[i]) > .004]; i = i[(np.abs((V[i] - NC) @ NA) > .021) | (V[i][:, 1] > -.3)]; p, n = V[i], N[i]; d = norm(flow(p, n) + n * lift + extra); m = len(i); c = np.outer(g.uniform(.6, 1.35, m), srgb(*tone)) * (1 + .35 * noise(p, 9, 3))[:, None]; gry = g.random(m) < .10; c[gry] = srgb(118, 112, 108) * .8
        v, F, C = strands(p - n * .001, d, n, L(p) * g.uniform(.6, 1.2, m) * np.where(p[:, 1] < -.25, 1 - .55 * sstep(-.022, .0, ax := (p - NC) @ NA) * sstep(.13, .07, ax), 1), w * g.uniform(.7, 1.3, m), np.full(m, droop), c, g, g.integers(0, m, max(m // cl, 1)), pull, K); O.append((v, F + n0, C)); n0 += len(v)
    pick = lambda n, dens: (lambda k: k[g.random(len(k)) < dens(V[k])])(g.choice(j, n))
    face = lambda P: (lambda q: ((q[:, 1] < -.25) & (q[:, 2] > -1.3)) | ((q[:, 1] < .3) & (q[:, 2] > -.3)))((P - HO) @ HR / HS)
    toes = lambda P: sstep(.0, .10, np.min([np.linalg.norm(P - A(*p[0]), axis=1) for p in PAWS], 0))
    coat = lambda P: (1 - .93 * mange(P)) * ~face(P); emit(pick(400000, coat), lambda P: (.012 + .007 * sstep(.45, .7, P[:, 2])) * (.45 + .55 * toes(P)), .00046, .13, .10, 12, .55, (66, 64, 65), 4)
    neck = lambda P: np.exp(-(((P[:, 1] + .43) / .15) ** 2)) * sstep(.42, .56, P[:, 2]) * ~face(P); nk = lambda P: neck(P) * (1 - .5 * mange(P)) * (np.abs(P[:, 0] + .02) < .2)
    emit(pick(850000, lambda P: nk(P) * .8), lambda P: .026 + .048 * neck(P), .00056, .34, .30, 46, .80, (58, 55, 56), 7)                                                       # scruff
    emit(pick(450000, lambda P: nk(P) * .8 * sstep(.68, .54, P[:, 2]) * (P[:, 1] < -.25)), lambda P: .062 + 0 * P[:, 0], .0006, .30, .60, 60, .85, (62, 59, 60), 7)               # chest
    emit(pick(420000, lambda P: sstep(.53, .60, P[:, 1]) * (1 - .6 * mange(P))), lambda P: .028 + .035 * sstep(.6, .9, P[:, 1]), .0005, .30, .55, 40, .85, (52, 50, 51), 7)      # tail
    emit(pick(160000, lambda P: sstep(.012, .0, np.abs(P[:, 0])) * (P[:, 2] > .7) * (P[:, 1] > -.3) * (P[:, 1] < .55) * .6), lambda P: .026 + 0 * P[:, 0], .0005, .6, .1, 30, .8, (40, 36, 36), 6)
    emit(pick(200000, lambda P: (lambda q: (q[:, 1] > .25) * (np.abs(q[:, 0]) < .62) * .4)((P - HO) @ HR / HS) * (P[:, 1] < -.5)), lambda P: .038 + 0 * P[:, 0], .0005, .28, .25, 40, .8, (52, 50, 51), 7)
    emit(pick(200000, lambda P: (lambda k: sstep(.085, .02, k))(np.min([np.linalg.norm(P - (A(*J[a]) * .5 + A(*J[c]) * .5 + A(0, .02, 0)), axis=1) for J in (FORE[-1], FORE[1]) for a, c in ((2, 3),)] + [np.linalg.norm(P - A(*J[2]) - A(0, .03, .0), axis=1) for J in FORE.values()], 0)) * (N[cKDTree(V).query(P)[1]][:, 1] > .2)), lambda P: .034 + 0 * P[:, 0], .0005, .5, .3, 30, .85, (54, 51, 52), 6)
    v, F, C = (np.vstack([o[k] for o in O]) for k in range(3)); np.savez(TMP + '/fur.npz', V=v.astype(F32), F=F.astype(np.int32), col=np.clip(C, 0, 1).astype(F32)); print('fur tris', len(F))


def build_floor():
    n = 760; g = np.linspace(-2.0, 2.0, n); x, y = np.meshgrid(g, g + .4, indexing='ij'); P = np.column_stack([x.ravel(), y.ravel(), x.ravel() * 0]).astype(F32); i = np.arange(n * n).reshape(n, n); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    s = Sculpt(P.copy(), np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]).astype(np.int32)); W = P + np.stack([noise(P, 7), noise(P + 4, 7), P[:, 2]], 1) * .03; W[:, 2] = .1; a1, a2, cid = voronoi(W, .34, 4)
    h = np.random.default_rng(3).uniform(-.012, 0, cid.max() + 1)[cid]; gap = sstep(.030, .004, a2 - a1); s.V[:, 2] = h - .022 * gap + .006 * noise(P, 9, 4) - .002; n1 = noise(P, 5, 4); near = np.linalg.norm(P[:, None, :2] - np.array([p[0][:2] for p in PAWS[1:]]) - A(0, -.05), axis=2).min(1); s.V[:, 2] -= (s.V[:, 2] + .002).clip(0) * sstep(.16, .08, near)
    col = mix(srgb(54, 56, 60), srgb(30, 32, 36), sstep(-.3, .4, n1)) * (1 - .75 * gap)[:, None]; save_part(TMP + '/floor.npz', s, col, np.column_stack([gap * 0 + 1, .34 + .35 * sstep(-.4, .3, noise(P, 3, 3)), gap * 0]))


def load_fur(mat):
    """Millions of ribbons, so everything goes in as flat arrays and roughness is a constant."""
    import bpy
    z = np.load(TMP + '/fur.npz'); V, F = z['V'], z['F']; me = bpy.data.meshes.new('fur'); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32)); me.update(calc_edges=True); a = me.attributes.new('col', 'BYTE_COLOR', 'POINT'); a.data.foreach_set('color', np.column_stack([z['col'], np.ones(len(V), F32)]).ravel())
    b = mat.node_tree.nodes['Principled BSDF']; [mat.node_tree.links.remove(l) for k in ('Roughness', 'Metallic', 'Emission Color') for l in list(b.inputs[k].links)]; b.inputs['Roughness'].default_value = .5; b.inputs['Emission Strength'].default_value = 0
    o = bpy.data.objects.new('fur', me); bpy.context.scene.collection.objects.link(o); o.data.materials.append(mat); return o


def lookmats():
    rk = material('rock', spec=.36, bump=(('noise', 1500, .00022),))
    M = dict(body=material('hide', .12, (('noise', 700, .0004), ('cells', 900, .0002)), spec=.35), mask=rk, ridge=rk, claws=rk, eyes=material('eye'), teeth=material('tooth', .15, coat=.6), tongue=material('tongue', .3, coat=.6), spit=material('spit'), leather=material('leather', bump=(('cells', 800, .0003),)), metal=material('metal', aniso=.4, bump=(('noise', 500, .0002),)), fur=material('fur', spec=.35, aniso=.5), floor=material('floor', bump=(('noise', 60, .003),)))
    M['head'] = M['body']; b = M['spit'].node_tree.nodes['Principled BSDF']; b.inputs['Transmission Weight'].default_value = 1; b.inputs['IOR'].default_value = 1.33; return M


def lookdev(parts):
    S = reset(); M = lookmats()
    for p in parts: load_fur(M[p]) if p == 'fur' else load_part(f'{TMP}/{p}.npz', M[p], p)
    world((.10, .14, .19), (.012, .012, .015), .6); c = (0, -.1, .6)
    light('AREA', (-1.9, -1.9, 1.7), (-.05, -.4, .55), 78, (1, .92, .84), .7); light('AREA', (1.35, 1.6, 1.7), c, 84, (.50, .74, 1), .5); light('AREA', (-1.3, 1.9, 1.7), c, 84, (.60, .80, 1), .5); light('AREA', (.9, -2.2, .5), c, 12, (.35, .6, .85), 1.2)
    for s in (-1, 1): p = HO + HR @ A(s * .52, -1.05, .03) * HS; light('POINT', p, p, .012, (.2, .75, 1), .01)
    return S


HC = tuple(HO + HR @ A(0, -.55, 0) * HS)
CAMS = {'hero': ((-2.05, -2.75, .62), (.0, -.02, .485), 80, 5.6, (1350, 1080)), 'face': ((-.80, -1.68, .60), HC, 82, 6.3, (1080, 1080)), 'side': ((-3.4, -.1, .7), (0, .05, .5), 70, None, (1080, 860)), 'back': ((2.0, 2.4, 1.1), (0, .05, .5), 66, None, (1080, 860))}
PARTS = 'body,head,mask,eyes,ridge,teeth,tongue,spit,claws,leather,metal,fur'


BUDGET = dict(body=4250, head=1100, mask=1800, ridge=1230, eyes=60, teeth=480, tongue=90, claws=360, leather=260, metal=300)
GROUPS = [['body'], ['head'], ['mask', 'claws', 'leather'], ['eyes', 'teeth', 'ridge', 'metal'], ['tongue']]
EMI = 5.0                                                                                 # emission strength to set in the engine
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Vesk'); MAPS = (('base', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emission', 'Emission'))


def bake(size=2048):
    import bpy
    keep = TMP + '/bake_low.npz'
    if not os.path.exists(keep):
        os.makedirs(TMP + '/low', exist_ok=True)                                              # clean sources for the low mesh; the chipped ridge is too tangled to collapse
        for p in BUDGET:
            if p not in ('ridge',) and not os.path.exists(f'{TMP}/low/{p}.npz'): os.symlink(f'{TMP}/{p}.npz', f'{TMP}/low/{p}.npz')
        s = ridge_field()[0].mesh(LO, HI, .0032); np.savez(TMP + '/low/ridge.npz', V=s.V, F=s.F)
        low = game_mesh(TMP + '/low', BUDGET, None, dict(head=1.8, mask=1.7, eyes=2.2, teeth=1.3, metal=1.6)); np.savez(keep, **{f'{p}_{i}': x for p, l in low.items() for i, x in enumerate(l)})
    z = np.load(keep); low = {p: [z[f'{p}_{i}'] for i in range(3)] for p in BUDGET}
    def high(ps): reset(); M = lookmats(); return [load_part(f'{TMP}/{p}.npz', M[p], p) for p in ps]
    maps, used = bake_maps(low, GROUPS, high, size, emi_scale=EMI, cache=TMP); P = save_maps(maps, OUT, 'Vesk'); print(' atlas used', round(used, 3))
    reset(); o = join_low(list(low.values()), 'Vesk'); o.data.materials.append(game_material('Vesk', P, EMI)); export_fbx([o], OUT + '/Vesk.fbx'); print(' tris', len(o.data.polygons))


if __name__ == '__main__':
    os.makedirs(TMP, exist_ok=True); cmd = sys.argv[1]; t0 = time.time()
    if cmd == 'build':
        for p in sys.argv[2].split(','): globals()['build_' + p](); print(p, round(time.time() - t0, 1), 's', flush=True)
    if cmd == 'clay':
        reset(); m = material('clay', clay=True); m2 = material('clay2', clay=True); m2.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.07, .075, .09, 1)
        for p in sys.argv[3].split(','): load_part(f'{TMP}/{p}.npz', m2 if p in 'eyes,mask,ridge,claws,leather,metal' else m, p)
        world((.5, .55, .6), (.12, .11, .1), .5); light('AREA', (-2.2, -1.2, 2.0), (0, 0, .5), 70, (1, .95, .9), .5); light('AREA', (1.3, 1.2, 1.6), (0, 0, .7), 80, (.7, .85, 1), .5)
        for v in sys.argv[2].split(','): loc, tgt, lens, _, (w, h) = CAMS[v]; camera(loc, tgt, lens); render(f'{TMP}/clay_{v}.png', int(w * .6), int(h * .6), 16)
        print(round(time.time() - t0, 1), 's')
    if cmd == 'bake': bake(int(sys.argv[2]) if len(sys.argv) > 2 else 2048); print(round(time.time() - t0, 1), 's')
    if cmd == 'render':
        view, scale, spp = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); game = view == 'game'; lookdev(['floor'] if game else (PARTS + ',floor').split(',')); loc, tgt, lens, fs, (w, h) = CAMS['hero' if game else view]
        if game:
            import bpy
            bpy.ops.import_scene.fbx(filepath=OUT + '/Vesk.fbx'); o = bpy.context.selected_objects[0]; o.data.materials.clear(); o.data.materials.append(game_material('g', {k: f'{OUT}/Vesk_{f}.png' for k, f in MAPS}, EMI))
        camera(loc, tgt, lens, fs)
        render(f'{TMP}/r_{view}.png', int(w * scale), int(h * scale), spp); grade(f'{TMP}/r_{view}.png', f'{TMP}/{view}.png', fog=.6 if view != 'face' else .3); print(round(time.time() - t0, 1), 's')
