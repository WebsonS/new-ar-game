"""Cinderjaw Whelp, the young drake. Usage: python whelp.py build body,head,plates,mouth,claws,wings,ridge,floor | clay hero,face parts | render hero .5 24 | bake"""
import os, sys, time
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '1')
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monster_kit import *
from hound import blade, limb, rock                                                       # importing hound also corrects the winding of Field.mesh

TMP = os.environ.get('WHELP_TMP', '/tmp/wh'); Q = float(os.environ.get('Q', 1)); CLAY = 'CLAY' in os.environ; t0 = time.time()
LO, HI = (-.42, -.78, -.03), (.44, .62, .74); Z = A(0, 0, 1)
# ---- joints in metres, muzzle to -Y, feet at z=0, side -1 is nearest the camera (constants for the rig)
SPINE = A((0, .25, .325), (0, .14, .365), (0, .02, .390), (0, -.10, .400), (-.003, -.19, .415), (-.016, -.27, .450), (-.034, -.335, .490))     # pelvis .. neck
TAIL = A((0, .25, .325), (.022, .335, .255), (.012, .425, .175), (-.055, .495, .110), (-.150, .515, .078), (-.235, .475, .075), (-.275, .420, .082))
FORE = {-1: ((-.110, -.165, .330), (-.205, -.095, .225), (-.205, -.250, .150)), 1: ((.110, -.165, .320), (.215, -.085, .205), (.225, -.205, .070))}   # shoulder, elbow, wrist
HIND = {-1: ((-.080, .195, .300), (-.190, .085, .210), (-.180, .235, .090), (-.190, .150, .026)), 1: ((.080, .205, .300), (.190, .110, .200), (.180, .275, .090), (.195, .195, .026))}   # hip, knee, ankle, ball
HO, HS = A(-.050, -.375, .520), .118; HR = euler(z=-6) @ euler(y=-10) @ euler(x=4)       # skull origin, scale of head units, rotation
JAWO, OPEN = A(0, -.02, -.34), 19; JO = HO + HR @ JAWO * HS; JR = HR @ euler(x=OPEN); JS = HS * 1.05   # jaw hinge, opening angle
WING = {s: dict(root=(s * .070, -.085, .425), elbow=(s * .136, .085, .492 + .008 * (s < 0)), wrist=(s * .162, -.125, .520 + .010 * (s < 0)),      # folded: fingers lie back along the flank
                tips=[(s * .185, .405, .500 + .02 * (s < 0)), (s * .208, .385, .405), (s * .220, .310, .335), (s * .214, .205, .315)]) for s in (-1, 1)}
GRIP, GR = A(-.212, -.345, .060), .058                                                    # rock under the raised hand (render only)
H = lambda p: HO + np.asarray(p, float) @ HR.T * HS
J = lambda p: JO + np.asarray(p, float) @ JR.T * JS
mir = lambda T, s: ([(x * s, y, z) for x, y, z, *_ in T], [t[3] for t in T])


def rbox(c, h, r, R=np.eye(3)):
    c, h = A(*c), A(*h) - r
    def f(p): q = np.abs((p - c) @ R) - h; return np.linalg.norm(q.clip(0), axis=-1) + np.minimum(q.max(-1), 0) - r
    return f


def digits(p, d, k=1.0, grip=False, toes=4):
    """Centre lines and radii of the digits, and their claws."""
    d = norm(A(*d)); x = norm(np.cross(d, Z)); n = np.cross(x, d); out, cl = [], []
    for i, a in enumerate((-40, -14, 12, 38, 112)[:toes + 1]):
        a = np.radians(a); L = (.92, 1.08, 1.05, .9, .72)[i] * k; e = d * np.cos(a) + x * np.sin(a); r = np.array([.0165, .0150, .0172, .0142, .0150, .0118]) * k * (1, 1.05, 1.02, .95, .95)[i]
        if grip:
            w = lambda t, o=0: GRIP + (GR + .013 + o) * (np.sin(np.radians(t)) * e + np.cos(np.radians(t)) * n); P = [w(t * (1 if i < 4 else .8)) for t in (6, 28, 50, 72, 94, 108)]; C = [w(t * (1 if i < 4 else .8), o) for t, o in ((102, .002), (116, .005), (131, .001), (143, -.010))]
        else:
            b = p + e * .014 * k; P = [b + e * u * L + n * w * k for u, w in ((0, .004), (.022, .016), (.042, .020), (.060, .010), (.076, .006), (.088, .002))]; C = [b + e * u * L + n * w * k for u, w in ((.082, .006), (.104, .012), (.124, .002), (.136, -.018))]
        out.append((P, r)); cl.append(C)
    return out, cl


def feet():
    for s in (-1, 1):
        yield digits(GRIP if s < 0 else A(.236, -.248, .020), (-.10, -1, 0) if s < 0 else (.45, -1, 0), 1.0, s < 0)
        yield digits(A(*HIND[s][3]) - (0, 0, .004), (s * .35, -1, 0), 1.0, False, 4)


def pouch(f, k=.03):
    f.add(tube([J((0, -1.55, -.52)), J((0, -1.05, -.72)), H((0, -.35, -1.42)), (-.026, -.300, .335), (-.004, -.225, .315)], [.034, .066, .084, .072, .040]), k)


def body(f):
    f.add(tube(SPINE, [.085, .095, .095, .095, .090, .078, .068]), .03)
    f.add(ell((0, -.095, .300), (.132, .172, .140), euler(x=-10)), .05); f.add(ell((0, .070, .270), (.132, .185, .118)), .06); f.add(ell((0, .200, .285), (.110, .120, .105)), .05)
    f.add(tube([(0, -.16, .37), (-.014, -.25, .405), (-.040, -.335, .455)], [.110, .088, .078]), .04); f.add(ell((0, -.200, .285), (.078, .075, .080)), .04)
    for s in (-1, 1):
        for y0, z0, y1, z1, r in ((-.17, .455, -.335, .535, .032), (-.17, .38, -.33, .46, .034)): f.add(tube([(s * .062, y0, z0), (s * .076 - .012, (y0 + y1) / 2, (z0 + z1) / 2), (s * .062 - .042, y1, z1)], [r, r * 1.1, r]), .015)
        for y in (-.205, -.250): x = -.02 * (y < -.22) - .03 * (y < -.28); f.add(tube([(s * .045 + x, y, .485 - .25 * (y + .2)), (s * .092 + x, y + .012, .425 - .25 * (y + .2)), (s * .080 + x, y + .008, .345 - .25 * (y + .2))], [.006, .013, .008]), .010)   # neck rolls
        S, E, C = [A(*p) for p in FORE[s]]; f.add(ell(S + A(s * .000, .015, .035), (.062, .085, .095), euler(x=20)), .035)                                         # shoulder mass
        f.add(tube([(s * .040, -.10, .485), (s * .098, -.125, .435), S + A(s * .032, .0, .0), S * .45 + E * .55 + A(s * .018, -.012, 0)], [.022, .042, .048, .022]), .015)     # deltoid
        f.add(tube([(s * .03, -.215, .270), (s * .085, -.205, .290), S * .5 + E * .5 + A(0, -.03, 0)], [.040, .048, .024]), .018)                                        # pectoral
        m = limb(f, S, E, (0, -1, 0), s); m([(0, 0, 0, .056), (.5, .004, .006, .050), (1, 0, 0, .036)], .02); m([(.05, .010, -.040, .030), (.5, .016, -.036, .038), (.95, .004, -.016, .022)], .010); m([(.2, .012, .030, .020), (.6, .014, .034, .029), (1.02, .006, .016, .016)], .008)
        f.add(ell(E + norm(E - S) * .010 + A(s * .008, .018, 0), (.019, .021, .019)), .010)
        for i in range(3): f.add(tube([E + A(-s * .034, -.024 - .010 * i, .014 - .018 * i), E + A(s * .004, -.040 - .010 * i, .010 - .012 * i), E + A(s * .034, -.026 - .011 * i, .012 - .006 * i)], [.004, .0085, .005]), .006)  # elbow folds
        m = limb(f, E, C, (0, 0, 1), s); m([(0, 0, 0, .034), (.25, .002, 0, .040), (.6, 0, 0, .031), (1, 0, 0, .025)], .012); m([(.0, .018, .010, .016), (.3, .024, .012, .023), (.75, .012, .012, .012), (1, .004, .010, .008)], .006); m([(.02, -.012, -.016, .016), (.35, -.014, -.022, .022), (.8, -.004, -.014, .010)], .006)
        # hind leg
        P, K, O, B = [A(*p) for p in HIND[s]]; f.add(ell((P + K) / 2 + A(-s * .006, .030, .010), (.066, .100, .085), euler(x=-18)), .035); m = limb(f, P, K, (0, -1, 1), s); m([(0, 0, 0, .075), (.55, .006, .004, .062), (1, 0, 0, .038)], .025); m([(.1, .016, .046, .030), (.55, .016, .040, .036), (1.0, .0, .012, .022)], .010)
        f.add(ell(K + norm(K - P) * .010, (.024, .024, .024)), .012); m = limb(f, K, O, (0, -1, 0), s); m([(0, 0, 0, .040), (.35, .004, .0, .042), (.75, 0, 0, .028), (1, 0, 0, .026)], .014); m([(.1, .012, -.024, .024), (.4, .012, -.028, .028), (.85, .002, -.016, .012)], .008); f.add(ell(O + A(0, .014, -.006), (.020, .022, .020)), .010)
        f.add(tube([O, O * .5 + B * .5 + A(0, 0, .010), B + A(0, 0, .006)], [.026, .027, .027]), .012)
        for i in range(3): f.add(tube([(s * .070, .115 + .03 * i, .370 - .02 * i), (s * .125, .075 + .028 * i, .315 - .012 * i), (s * .118, .060 + .025 * i, .245)], [.004, .011, .005]), .010)                             # hip folds
    for (D, _), w, bl in zip(feet(), (A(*FORE[-1][2]), A(*HIND[-1][2]), A(*FORE[1][2]), A(*HIND[1][2])), (GRIP + Z * (GR + .016), A(*HIND[-1][3]), A(.236, -.248, .022), A(*HIND[1][3]))):
        f.add(tube([w, (w + bl) / 2 + Z * .006, bl], [.026, .027, .026]), .012)
        for P, r in D: f.add(tube(P, r), .006); f.add(tube([w * .6 + bl * .4 + Z * .02, P[1] + Z * .008, P[2] + Z * .006], [.004, .006, .004]), .006)
    f.add(tube(TAIL, [.088, .066, .051, .041, .034, .031, .026]), .03)
    for i in range(5): t = .04 + .05 * i; c = spline(TAIL, 20)[int(t * 119)]; f.add(ell(c, (.074 - .07 * t, .012, .072 - .07 * t), euler(x=-45)), .012)


UP = [(0, -1.92, -.20, .055), (.15, -1.86, -.20, .060), (.265, -1.42, -.17, .060), (.355, -.98, -.20, .060), (.46, -.55, -.24, .060), (.54, -.22, -.34, .055)]
LOW = [(0, -2.10, -.06, .055), (.24, -2.02, -.05, .058), (.36, -1.52, -.06, .055), (.44, -1.0, -.07, .055), (.51, -.5, -.05, .055), (.55, -.18, -.02, .05)]
EC = A(.345, -.70, .165); ED = norm(A(.76, -.60, .16)); EA = norm(np.cross(np.cross(ED, A(.35, .8, .42)), ED)); ER = np.stack([EA, np.cross(ED, EA), ED], 1)


EK = 1.2                                                                                  # eye size


def head(f):
    f.frame(HO, HR, HS)
    f.add(ell((0, .02, .10), (.56, .62, .44)), .15); f.add(ell((0, -.90, .02), (.33, .90, .28)), .12); f.add(rbox((0, -1.50, -.03), (.200, .38, .15), .13), .10); f.add(tube([(0, -.2, .40), (0, -.9, .30), (0, -1.55, .16)], [.16, .12, .09]), .10)
    for s in (-1, 1):
        f.add(tube(*mir(UP, s)), .05); f.add(tube(*mir([(.30, -1.08, .02, .07), (.46, -.62, -.03, .12), (.60, -.15, .0, .16), (.60, .25, .02, .14)], s)), .06); f.add(tube(*mir([(.18, -1.12, .30, .07), (.36, -.86, .37, .10), (.50, -.45, .44, .12), (.52, .0, .42, .14)], s)), .06)
        f.add(tube(*mir([(.06, -1.76, .12, .06), (.15, -1.78, .10, .08), (.21, -1.64, .04, .06)], s)), .04); f.sub(tube(*mir([(.17, -1.94, .09, .04), (.19, -1.80, .11, .046), (.16, -1.62, .08, .03)], s)), .02)                     # nostril
        for i in range(4): f.add(tube(*mir([(.12 + .03 * i, -1.50 + .13 * i, .17, .02), (.21 + .032 * i, -1.46 + .13 * i, .08, .032), (.25 + .028 * i, -1.42 + .13 * i, -.05, .020)], s)), .03)                                # snarl folds
        f.add(ell((s * .61, .04, -.28), (.26, .42, .46), euler(x=-8)), .08); f.add(tube(*mir([(.60, -.10, .02, .10), (.66, .0, -.35, .15), (.60, .10, -.75, .13)], s)), .05); f.add(tube(*mir([(.58, .22, .05, .09), (.62, .30, -.35, .12), (.55, .28, -.72, .10)], s)), .05)   # masseter
        f.add(ell(EC * (s, 1, 1), (.215,) * 3), .05); M = np.diag([s, 1, 1]) @ ER; f.sub(ell(EC * (s, 1, 1) + M @ A(.0, -.02, .185), (.200, .066, .17), M), .012)
        lid = lambda P, r, k: f.add(tube([EC * (s, 1, 1) + M @ A(*p) for p in P], r), k)
        lid(((-.23, -.085, .10), (-.10, .035, .200), (.07, .078, .200), (.22, .075, .11)), [.026, .046, .050, .030], .016); lid(((-.23, -.090, .10), (-.05, -.118, .178), (.12, -.092, .172), (.22, .02, .11)), [.018, .028, .028, .020], .012)
        lid(((-.34, -.10, .10), (-.13, .110, .225), (.08, .165, .225), (.30, .19, .12)), [.045, .075, .085, .060], .030); lid(((-.18, -.19, .10), (0, -.215, .15), (.18, -.17, .13)), [.016, .024, .016], .02)
    f.sub(ell((0, -.95, -.36), (.32, .78, .20)), .05); f.add(tube([(0, -.1, -.35), (0, .3, -.45)], [.40, .45]), .15)
    f.frame(JO, JR, JS)
    for s in (-1, 1):
        f.add(tube(*mir([(.54, .05, -.10, .16), (.55, -.42, -.24, .20), (.49, -.98, -.29, .20), (.40, -1.48, -.27, .20), (.24, -1.80, -.24, .20)], s)), .05); f.add(tube(*mir(LOW, s)), .05)
        for i in range(5): f.add(tube(*mir([(.44 - .02 * i, -.42 - .24 * i, -.06, .02), (.60 - .035 * i, -.42 - .24 * i, -.22, .032), (.57 - .04 * i, -.36 - .24 * i, -.42, .02)], s)), .03)
        f.add(ell((s * .55, -.05, -.36), (.18, .32, .22)), .08)
    f.add(rbox((0, -1.70, -.36), (.43, .34, .24), .14), .08); f.add(tube([(0, -.7, -.36), (0, -1.6, -.42)], [.30, .28]), .10); f.sub(ell((0, -1.02, .02), (.33, .84, .17)), .05)
    f.frame()


def flesh_field(p=True):
    f = Field(); body(f); head(f)
    if p: pouch(f)
    return f


def plate_field():
    """Layered obsidian: head units on the skull and the jaw."""
    f = Field(); f.frame(HO, HR, HS); D = lambda P, w, t, u, k=.025: f.add(blade(P, w, t, u), k)
    for (a, b, c), w in ((((0, -1.72, .19), (0, -1.40, .36), (0, -1.02, .52)), .19), (((0, -1.34, .33), (0, -.94, .52), (0, -.44, .74)), .27), (((0, -.90, .46), (0, -.40, .68), (0, .22, .98)), .35), (((0, -.42, .58), (0, .20, .78), (0, .88, 1.12)), .42), (((0, .12, .54), (0, .70, .62), (0, 1.40, .84)), .40)): D([a, b, c], [w * .8, w, .02], [.06, .11, .012], (0, -.35, 1), .008)
    for s in (-1, 1):
        q = lambda P: [(x * s, y, z) for x, y, z in P]; b = 1 if s < 0 else .82
        D(q([(.22, -1.22, .23), (.42, -.96, .345), (.60, -.56, .455), (.78, -.06, .58), (1.02, .44 * b, .68)]), [.06, .125, .17, .17, .01], [.05, .085, .10, .09, .01], (s * .50, -.45, .74), .008)          # heavy brow, low at the nose
        D(q([(.26, -.92, .50), (.46, -.42, .66), (.68, .10, .76), (.90, .62 * b, .86), (1.02, 1.15 * b, 1.10)]), [.08, .20, .25, .17, .008], [.06, .10, .13, .10, .010], (s * .35, -.35, .85), .008)
        D(q([(.24, -.30, .66), (.40, .20, .84), (.56, .74, 1.02), (.62, 1.26, 1.32)]), [.14, .24, .17, .008], [.08, .12, .09, .01], (s * .3, -.4, .85), .008)
        D(q([(.50, -.12, .36), (.76, .32, .42), (.98, .82, .52), (1.08, 1.34, .72)]), [.15, .22, .15, .008], [.08, .12, .08, .01], (s * .7, -.4, .5), .008)
        D(q([(.48, -.50, .06), (.70, -.10, .10), (.90, .34, .14), (1.04, .82, .26)]), [.09, .18, .16, .01], [.05, .09, .07, .01], (s, -.4, .15), .008); D(q([(.60, -.02, -.20), (.84, .36, -.22), (1.00, .84, -.16)]), [.15, .19, .01], [.06, .09, .01], (s, -.35, 0), .008)
    f.frame(JO, JR, JS)
    for s in (-1, 1):
        q = lambda P: [(x * s, y, z) for x, y, z in P]
        D(q([(.24, -2.02, -.32), (.43, -1.62, -.34), (.54, -1.15, -.36), (.62, -.75, -.32)]), [.13, .17, .14, .01], [.05, .085, .06, .01], (s, -.25, -.1), .01); D(q([(.52, -1.02, -.36), (.64, -.60, -.38), (.74, -.18, -.38)]), [.12, .16, .01], [.05, .075, .01], (s, -.25, -.1), .01)
        D(q([(.60, -.42, -.40), (.74, .0, -.48), (.86, .42, -.52)]), [.13, .16, .01], [.06, .08, .01], (s, -.3, -.25), .01)
    P = [((0, -1, .10), 2.17), ((0, -.80, -.62), 2.00), ((0, -.12, -1), .89), ((0, .9, -.55), -1.02), ((0, .25, 1), -.62)] + [(n, d) for s in (-1, 1) for n, d in (((s, -.55, 0), 1.33), ((s, 0, -.12), .47), ((s * .8, -.3, -.75), 1.17), ((s * .35, -1, -.15), 2.21))]
    n = np.array([p[0] for p in P], F32); L = np.linalg.norm(n, axis=1); n, d = (n / L[:, None]).astype(F32), (np.array([p[1] for p in P]) / L).astype(F32); f.add(lambda p: (p @ n.T - d).max(-1), .02)                                                    # anvil block round the chin
    f.add(blade([(0, -2.0, -.42), (0, -2.24, -.46), (0, -2.44, -.36)], [.17, .11, .006], [.12, .08, .008], (0, 0, 1)), .02); f.frame(); return f


def ridge_field():
    """Obsidian growing out of the back, and the tail club."""
    f = Field(); g = np.random.default_rng(5); C = np.vstack([spline(SPINE[::-1], 12), spline(TAIL, 12)[1:]]); L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; root = []
    at = lambda t: np.array([np.interp(t, L_, C[:, i]) for i in range(3)])
    for t, h in ((.045, .036), (.095, .060), (.145, .090), (.205, .125), (.262, .092), (.318, .118), (.375, .080), (.430, .095), (.485, .060), (.535, .066), (.590, .044), (.640, .046), (.690, .032), (.735, .034), (.785, .026), (.835, .026)):
        c = at(t); T = norm(at(t + .02) - at(t - .02)); n = norm(Z - T * T[2]); r = np.interp(t, [0, .1, .3, .62, .75, .95, 1.2], [.066, .085, .093, .083, .060, .042, .030]); c = c + n * (r - .026); x = np.cross(T, n); root.append(c + n * .026)
        for j in range(3 if h > .05 else 2):
            s = 0 if j == 0 else (-1) ** j; k = 1 if j == 0 else g.uniform(.45, .7); d = norm(n + T * g.uniform(.35, .75) + x * (s * .55 + g.normal(0, .08))); e = norm(d + T * .8); l = h * k + .030; b = c + x * s * .020 + T * g.normal(0, .008); w = (.015 + .13 * h) * (1 if j == 0 else .8)
            f.add(blade([b, b + d * l * .5, b + d * l * .75 + e * l * .10, b + d * l * .84 + e * l * .28], [w, w * .95, w * .55, .001], [w * .62, w * .55, w * .34, .001], x if j == 0 else (g.normal(0, 1), .4, .3)), .002)
    e = A(*TAIL[-1]); T = norm(TAIL[-1] - TAIL[-2]); f.add(ell(e, (.040, .044, .036)), .004)
    for i in range(15):
        d = norm(g.normal(0, 1, 3) + T * .45 + Z * .25); l = g.uniform(.050, .082); w = g.uniform(.020, .030); p = np.cross(d, g.normal(0, 1, 3)); f.add(blade([e - d * .01, e + d * l * .6, e + d * l], [w, w * .85, .006], [w * .8, w * .62, .005], p), .002)
    return f, np.array(root)


# ---------------------------------------------------------------- scales
FLOW = [(H((0, -1.6, 0)), H((0, .4, .2))), (J((0, -1.9, -.3)), J((0, 0, -.4)))] + [(SPINE[i + 1], SPINE[i]) for i in range(6)] + [(TAIL[i], TAIL[i + 1]) for i in range(6)]
for _s in (-1, 1): FLOW += [(j[i], j[i + 1]) for j in (FORE[_s], HIND[_s]) for i in range(len(j) - 1)] + [((_s * .13, -.2, .30), (_s * .13, .2, .28))]
def flow(P, N):
    out = np.zeros_like(P); W = 0
    for a, b in FLOW:
        a, b = A(*a), A(*b); e = b - a; t = np.clip((P - a) @ e / (e @ e), 0, 1); w = np.exp(-(np.linalg.norm(P - a - t[:, None] * e, axis=1) / .03)); out += w[:, None] * norm(e); W = W + w
    out = out / np.maximum(W, 1e-9)[:, None] - A(0, 0, .15); return norm(out - N * (out * N).sum(1, keepdims=True)).astype(F32)


def seeds(V, size, least, seed=1):
    """Poisson samples of the surface with a varying spacing, evened out by a few Lloyd steps."""
    g = np.random.default_rng(seed); i = g.permutation(len(V))[:90000]; P, s = V[i], size[i]; nb = cKDTree(P).query_ball_point(P, s * .93, workers=-1); dead = np.zeros(len(P), bool); keep = []
    for k in range(len(P)):
        if not dead[k]: keep.append(k); dead[nb[k]] = True
    P = P[keep]; T = cKDTree(V)
    for _ in range(4): l = cKDTree(P).query(V[i])[1]; n = np.maximum(np.bincount(l, minlength=len(P)), 1); P = np.stack([np.bincount(l, V[i][:, a], len(P)) for a in range(3)], 1) / n[:, None]
    return T.query(P)[1]


def shingle(V, N, S, SN, SF, hw, hl, seed=2, k=9):
    """Overlapping shields: every scale rises towards its free rear edge, and the highest one wins. Returns height, edge mask, winner and its (u, v)."""
    g = np.random.default_rng(seed); T = cKDTree(S); X = np.cross(SF, SN); n = len(S); lift, tone = g.uniform(.7, 1.35, n), g.uniform(-1, 1, n); tilt = g.normal(0, .05, n); chip = noise(V, 130, 2) * .5 + noise(V + 7, 420, 1) * .5
    def work(ix):
        v, nv = V[ix], N[ix]; j = T.query(v, min(k, n))[1]; d = v[:, None] - S[j]; a, b = (d * X[j]).sum(-1) / hw[j], (d * SF[j]).sum(-1) / hl[j]
        r = ((np.abs(a) / (1 - .30 * np.clip(b, 0, 1) ** 2)) ** 2.3 + np.abs(b) ** 2.3) ** (1 / 2.3) + .16 * chip[ix][:, None] * (b > -.2); ins = sstep(1.0, .86, r) * ((nv[:, None] * SN[j]).sum(-1) > .1)
        h = hw[j] * lift[j] * (.13 + .15 * b + tilt[j] * a + .07 * np.exp(-(a / .13) ** 2) * sstep(-.9, .2, b) - .05 * a * a) * ins; w = h.argmax(1); q = np.arange(len(v)); return h[q, w], ins[q, w], j[q, w], a[q, w], b[q, w]
    R = pmap(work, np.array_split(np.arange(len(V)), max(len(V) // 40000, 1))); h, e, w, a, b = [np.concatenate(x) for x in zip(*R)]; return h, e, w, a, b, tone[w]


IN_HEAD = lambda V: (A(-.012, -.232, .40) - V) @ norm(A(.15, 1, -.10))                      # > 0 on the finer mesh of head, neck and pouch
def build_body(): build_flesh('body')
def build_head(): build_flesh('head')
def build_flesh(name):
    f = flesh_field(); h = (.0014 if name == 'body' else .0010) * Q; s = f.mesh(LO, HI, h) if name == 'body' else f.mesh((-.42, -.78, .15), (.20, -.15, .74), h); m = IN_HEAD(s.V)
    arm = np.minimum.reduce([np.linalg.norm(s.V - c, axis=1) - .17 for c in (GRIP, A(.236, -.248, .020))] + [cKDTree(spline(A(*FORE[k]), 10)).query(s.V)[0] - .062 for k in (-1, 1)]); m = np.where(s.V[:, 2] < .27, np.minimum(m, arm), m)
    s = s.keep(m > -.004 if name == 'head' else m < .004); s.relax(1); print('meshed', len(s.V), round(time.time() - t0), flush=True)
    if CLAY: return save_part(f'{TMP}/{name}.npz', s, s.V * 0 + .3, s.V * 0 + .5)
    globals()['skin'](name, f, s)


FIRE = lambda k: np.clip(k, 0, 1)[:, None] ** (1.0, 1.9, 3.6) * A(1, .52, .30) * (np.clip(k, 0, 1) * 7)[:, None]     # deep red to white-hot
def skin(name, f, s):
    hd = name == 'head'; V = s.V.copy(); N = s.normals(); F_ = flow(V, N); g = np.random.default_rng(4); Lin = lambda P, n=10: cKDTree(spline(np.asarray(P, float), n)[:, :3]).query(V, workers=-1)[0]
    qh, qj = ((V - HO) @ HR / HS), ((V - JO) @ JR / JS); u, uj = np.abs(qh[:, 0]), np.abs(qj[:, 0]); pf = Field(); pouch(pf); po = pf.many(V)
    pm = sstep(.024, .006, po) * sstep(-.42, -.62, qj[:, 2]) if hd else V[:, 0] * 0; pm = pm * sstep(-.12, .12, -(V - A(-.02, -.27, .33)) @ A(0, 1, .55) + .1) * (V[:, 2] > .2)
    lipd = np.minimum(Lin([H((x * k, y, z)) for k in (1,) for x, y, z, _ in UP[::-1]] + [H((-x, y, z)) for x, y, z, _ in UP[1:]]), Lin([J((x, y, z)) for x, y, z, _ in LOW[::-1]] + [J((-x, y, z)) for x, y, z, _ in LOW[1:]]))
    wu = np.interp(-qh[:, 1], [.22, .55, .98, 1.42, 1.86, 1.95], [.54, .46, .355, .265, .15, .0]); wl = np.interp(-qj[:, 1], [.18, .5, 1.0, 1.52, 2.02, 2.12], [.55, .51, .44, .36, .24, .0])
    inside = (u < wu - .01) & (qh[:, 2] < -.17) & (qh[:, 1] < -.12) & (uj < wl - .01) & (qj[:, 2] > -.25 + .0) & (qj[:, 1] > -2.08); wet = sstep(.0, .012, lipd - .0045) * inside if hd else V[:, 0] * 0
    eye = np.minimum(*[np.linalg.norm(V - H(EC * (k, 1, 1)), axis=1) for k in (-1, 1)]); joints = np.minimum.reduce([np.linalg.norm(V - A(*p), axis=1) for k in (-1, 1) for p in (FORE[k][1], FORE[k][2], HIND[k][1], HIND[k][2])])
    hands = np.minimum(np.linalg.norm(V - GRIP, axis=1), np.where(V[:, 2] < .055, 0, 9)); back = sstep(.10, .85, N[:, 2]) * sstep(.22, .34, V[:, 2]) * sstep(-.36, -.22, V[:, 1]); tl = cKDTree(spline(TAIL, 20)).query(V, workers=-1); tail = sstep(.075, .05, tl[0]) * sstep(.22, .30, V[:, 1])
    size = .0125 + .0085 * back + .0060 * tail * (.6 + .4 * N[:, 2]); size = np.where(joints < .045, np.minimum(size, .0062 + .10 * np.clip(joints - .02, 0, 1)), size); size = np.where(hands < .115, np.minimum(size, .0068), size)
    if hd: far = np.clip(-qh[:, 1], 0, 2); size = np.minimum(size, np.where(np.maximum(qh[:, 1], 0) < .35, .0102 - .0022 * far, 1)); size = np.minimum(size, .0040 + .16 * np.clip(eye - .020, 0, 1)); size = np.minimum(size, .0042 + .20 * np.clip(lipd - .006, 0, 1)); size = np.where(pm > .3, .0074, size)
    size = np.clip(size, .0040, .024) * (1 if Q < 1.5 else 1.3); i = seeds(V, size, 0); i = i[wet[i] < .3]; S, SN, SF, hw = V[i], N[i], F_[i], size[i]
    # belly scutes: one wide row, cast on to the underside
    ys = np.arange(-.215, .235, .0235); under = f.raycast(np.column_stack([ys * 0, ys, ys * 0 + .02]), np.tile((0, 0, 1.), (len(ys), 1)), 60); belly = sstep(.10, .065, np.abs(V[:, 0])) * sstep(-.15, -.55, N[:, 2]) * (V[:, 2] > .10) * (np.abs(V[:, 1]) < .24) * (joints > .05)
    keep = cKDTree(under).query(S)[0] * 0 + ((np.abs(S[:, 0]) < .078) & (SN[:, 2] < -.35) & (S[:, 2] > .10) & (np.abs(S[:, 1]) < .235)) < .5; S, SN, SF, hw = S[keep], SN[keep], SF[keep], hw[keep]
    h, e, w, a, b, tone = shingle(V, N, S, SN, SF, hw * .80, hw * 1.02); big = hw[w]
    if not hd: h2, e2, w2, a2, b2, t2 = shingle(V, N, under, np.tile(A(0, 0, -1), (len(ys), 1)), np.tile(A(0, 1, 0), (len(ys), 1)), np.full(len(ys), .088), np.full(len(ys), .021), 3, 5); h2 = h2 * .30; k = (h2 > h) & (belly > .2); h, e, a, b, tone = [np.where(k, y, x) for x, y in ((h, h2), (e, e2), (a, a2), (b, b2), (tone, t2))]
    fade = (1 - wet) * (1 - .45 * pm); h = h * fade; c1_, c2_, _ = voronoi(V + .004 * np.stack([noise(V + j, 60) for j in range(3)], 1), .021, 3); crack = np.exp(-((c2_ - c1_) / .0009) ** 2) * sstep(.1, .5, noise(V + 3, 16, 2)) * sstep(.010, .016, big) * e
    fine, veins, deep = [], [], []
    for k in (-1, 1):
        for Js, tb in ((FORE[k], ((0, 1), (1, 2))), (HIND[k], ((0, 1), (1, 2)))):
            for x, y in tb:
                x, y = A(*Js[x]), A(*Js[y]); R = axes(y - x)
                for q in (.80, .88, .96): k_ = g.uniform(0, 6.3) + np.linspace(0, 3.6, 9); deep.append(x + np.outer(q + .02 * np.sin(k_ * 2), y - x) + (np.outer(np.cos(k_), R[:, 0]) + np.outer(np.sin(k_), R[:, 1])) * .036)
        for q in range(5): y = -.185 - .024 * q; deep.append([(k * .03 - .02 * (q > 2), y, .50 + .012 * q), (k * .10 - .02 * (q > 2), y + .012, .43 + .012 * q), (k * .085 - .02 * (q > 2), y + .004, .36 + .010 * q)])
        for q in range(9): x = k * g.uniform(.15, .55); z = -1.35 + .13 * q; veins.append([J((k * .12, z, -.62)) + A(0, 0, 0), J((k * .36, z + .10 + g.normal(0, .05), -.80 + .02 * q)), J((k * .46, z + .30 + g.normal(0, .06), -.62)), J((k * .52, z + .42, -.46))])
        for q in range(7): z = -1.5 + .15 * q; fine.append([J((k * .46, z, -.50)), J((k * .44, z + .04, -.70)), J((k * .20, z + .02, -.98))])
        veins.append([J((k * .10, -1.6, -.66)), J((k * .22, -1.1, -.92)), H((k * .34, -.5, -1.65)), A(k * .03 - .02, -.27, .27)])
    dd = s.strokes(deep, .0036, -.0036) + (s.strokes(fine, .0030, -.0022) if hd else 0); vn = np.clip(s.strokes(veins, .0030, 1, 0), 0, 1) if hd else V[:, 0] * 0
    v1, v2, _ = voronoi(V + .006 * np.stack([noise(V + j, 45) for j in range(3)], 1), .026, 9); vn = np.maximum(vn, .75 * np.exp(-((v2 - v1) / .0028) ** 2) * (noise(V, 25) > -.2)) * pm; pal = np.sin(qh[:, 1] * 34 + 6 * u) * wet * (qj[:, 2] > .15)
    s.push(h * (1.22 - .22 * wet) + dd + .0012 * noise(V, 24, 2) + .00035 * noise(V, 240, 2) - .0011 * crack + .0016 * vn + .0010 * pal * sstep(0, .5, wet))
    print('pushed', len(S), 'scales', round(time.time() - t0), flush=True); N = s.normals(); c0, c1 = s.cavity((.0018, .006)); ao = s.ao(f, .05); n1, n2, n3 = noise(V, 9, 3), noise(V + 5, 34, 3), noise(V + 9, 190, 2)
    col = mix(srgb(35, 33, 36), srgb(74, 63, 57), sstep(-.45, .65, n1 + .60 * tone)); col = mix(col, srgb(88, 46, 32), .38 * sstep(.05, .5, noise(V + 21, 7, 3)) * (1 - back)); col = mix(col, srgb(20, 20, 24), back * .70); col = mix(col, srgb(112, 88, 70), np.maximum(belly * .75, .35 * sstep(-.1, -.8, N[:, 2]))); col = col * (1 + .42 * tone * e)[:, None]
    gap = np.clip(1 - e, 0, 1) * fade; col = mix(col, srgb(26, 16, 14), gap * .85); edge = np.clip(c0 * 1.3 + .4 * n3 * (c0 > 0), 0, 1); col = mix(col, srgb(142, 122, 104), edge * .62 * fade); cav = np.clip(-c0, 0, 1) * .75 + np.clip(-c1, 0, 1) * .45; col = mix(col, col * srgb(92, 66, 56), np.clip(cav, 0, .95)); col = col * (1 + .30 * n3 + .15 * n2)[:, None]; rough = .50 + .14 * n2 + .20 * gap + .10 * cav - .06 * tone
    emi = np.zeros((len(V), 3), F32); rg, root = ridge_field(); dr = rg.many(V); hot = sstep(.020, .004, dr + .010 * noise(V, 50, 2)) * sstep(.15, .5, noise(V + 1, 13, 2)); emi += FIRE(hot * np.clip(gap + np.clip(-c0, 0, 1) * .8, 0, 1) * .75 + .55 * crack * hot); col = mix(col, srgb(18, 15, 15), sstep(.012, .002, dr) * .8)
    if hd:
        col = mix(col, mix(srgb(74, 34, 26), srgb(38, 21, 19), sstep(-.4, .4, n2)) * (1 + .35 * tone)[:, None], pm * .92); ax = spline([J((0, -1.05, -.72)), H((0, -.35, -1.42)), A(-.026, -.300, .335)], 10)[:, :3]; mid = np.linalg.norm(V - ax[len(ax) // 2], axis=1)
        deep_ = np.exp(-(np.clip(mid - .062, 0, 1) / .050) ** 2) * (.65 + .35 * sstep(.4, -.8, N[:, 2])); rim = np.clip(gap + .6 * np.clip(-c0, 0, 1), 0, 1); glow = pm * (.05 + .62 * deep_) * (.26 + 1.05 * rim) * (1 + .45 * n2) * (1 - .92 * vn); col = mix(col, srgb(24, 9, 8), vn * .9); col = mix(col, srgb(128, 84, 60), pm * edge * .5); emi += FIRE(np.clip(glow, 0, .85)) * .62; rough = rough - .12 * pm
        gum = wet * sstep(.030, .012, lipd); throat = wet * sstep(-.85, -.05, qh[:, 1]); col = mix(col, mix(srgb(88, 34, 32), srgb(38, 16, 18), sstep(-.3, .4, n2)), wet * .96); col = mix(col, srgb(128, 58, 52), gum * .6); rough = rough * (1 - wet) + (.20 + .10 * n3) * wet; emi += FIRE(throat ** 2 * .62 * (1 + .6 * n2)) * .40
        lp = sstep(.0085, .0045, lipd) * (1 - wet); col = mix(col, srgb(30, 22, 21), lp * .75); rough -= .18 * lp; col = mix(col, srgb(17, 13, 13), sstep(.0300, .0235, eye) * .9)
    s_, col, orm = s, np.clip(col, 0, 1), np.column_stack([ao, np.clip(rough, .14, 1), ao * 0]); m = pm > .45 if hd else V[:, 0] > 9; tri = m[s.F].all(1)
    for n, k in ((name, ~tri), ('pouch', tri)):
        if k.any(): x, j = np.unique(s.F[k], return_inverse=True); save_part(f'{TMP}/{n}.npz', Sculpt(s.V[x], j.reshape(-1, 3).astype(np.int32)), col[x], orm[x], emi[x])
    os.makedirs(TMP + '/low', exist_ok=True); np.savez(f'{TMP}/low/{name}.npz', V=s.V, F=s.F); print(name, len(V), round(time.time() - t0), flush=True)


def stone_paint(s, field, glow, k=1.0):
    """Obsidian: near black, worn grey-brown edges, and lava in the cracks."""
    V = s.V; c0, c1 = s.cavity((.0014, .005)); n1, n2 = noise(V, 32, 3), noise(V * (1, .4, 1), 240, 2); ao = s.ao(field, .035); e = np.clip(c0 * 1.5 + .3 * n2 * (c0 > 0), 0, 1); col = mix(srgb(20, 19, 20), srgb(44, 40, 38), sstep(-.3, .6, n1)) * (1 + .5 * n2)[:, None]
    col = mix(col, srgb(120, 108, 98), e * .55); col = mix(col, srgb(6, 5, 5), np.clip(-c0 - .5 * c1, 0, 1) * .8); dust = sstep(.4, .95, s.normals()[:, 2]) * sstep(-.1, .5, n1); col = mix(col, srgb(70, 64, 58), dust * .25); r = .40 + .22 * n1 + .16 * n2 + .25 * dust + .1 * e
    return np.clip(col, 0, 1), np.column_stack([ao, np.clip(r, .24, .9), r * 0]), FIRE(np.clip(glow, 0, 1) * k)


def cracks(s, size, thr, seed, w=.0008):
    V = s.V; W = V + .005 * np.stack([noise(V + j, 55, 2) for j in range(3)], 1); a, b, _ = voronoi(W, size, seed); return np.exp(-((b - a) / w) ** 2) * sstep(thr, thr + .22, noise(V + seed, 15, 2))


def build_plates():
    f = plate_field(); s = f.mesh(HO - .36, HO + .36, .0011 * Q); d, _ = rock(s, HR, .050, .019, .0024, field=f, seed=3); ck = cracks(s, .042, .40, 5, .0006); s.push(d - .0020 * ck); save_part(TMP + '/plates.npz', s, *stone_paint(s, f, ck)); print('plates', len(s.V))
    f = Field()
    for k in (-1, 1): f.add(ell(H(EC * (k, 1, 1)), (.150 * EK * HS,) * 3), .0005)
    s = f.mesh(HO - .3, HO + .3, .0008 * Q); k = np.where(((s.V - HO) @ HR)[:, 0] < 0, -1, 1); q = ((s.V - HO) @ HR / HS * np.column_stack([k, k * 0 + 1, k * 0 + 1]) - EC) @ ER / (.150 * EK); q[:, 0] -= .02; q[:, 1] += .16; rr = np.hypot(q[:, 0], q[:, 1]); fib = noise(np.column_stack([np.arctan2(q[:, 1], q[:, 0]) * 7, rr * .8, k]), 3, 2)
    pup = sstep(.105, .070, np.abs(q[:, 0]) + .20 * np.abs(q[:, 1]) ** 2); iris = sstep(.74, .64, rr); limb = sstep(.46, .70, rr); inner = sstep(.42, .14, rr); fib = np.clip(.5 + .9 * fib, 0, 1); heat = iris * (1 - pup) * (1 - .88 * limb) * (.22 + .78 * fib)
    c = mix(mix(srgb(150, 52, 14), srgb(226, 150, 40), inner * .7 + .3 * fib), srgb(40, 12, 8), limb * .85); c = mix(mix(srgb(52, 22, 17), c, iris), srgb(2, 1, 1), pup); save_part(TMP + '/eyes.npz', s, c, np.column_stack([k * 0 + 1., k * 0 + .07, k * 0]), heat[:, None] * mix(A(1, .20, .02) + c * 0, A(1, .50, .08), inner) * 2.1)


def build_ridge():
    f, root = ridge_field(); s = f.mesh(LO, HI, .0014 * Q); d, _ = rock(s, euler(x=-20), .030, .013, .0024, field=f, seed=7); near = cKDTree(root).query(s.V)[0]; ck = cracks(s, .026, .26, 8, .0009) * sstep(.075, .02, near); s.push(d - .0018 * ck); save_part(TMP + '/ridge.npz', s, *stone_paint(s, f, ck)); print('ridge', len(s.V))


def build_claws():
    f = Field()
    for _, C in feet():
        for c in C: f.add(tube(c, [.0125, .0115, .0070, .0009], squash=(norm(np.cross(c[1] - c[0], c[3] - c[1]) + 1e-9), .74)), .002)
    s = f.mesh(LO, HI, .0011 * Q); d, _ = rock(s, np.eye(3), .012, .005, .0006); s.push(d); save_part(TMP + '/claws.npz', s, *stone_paint(s, f, d * 0))


def tooth_list():
    g = np.random.default_rng(11); T = []
    for s in (-1, 1):
        for y, l in ((-1.84, .15), (-1.72, .20), (-1.58, .30), (-1.40, .16), (-1.24, .22), (-1.08, .17), (-.92, .24), (-.76, .15), (-.60, .13)): T.append((H, (s * (np.interp(-y, [.6, .98, 1.42, 1.86], [.43, .345, .245, .12])), y, -.19), (s * .06, -.10, -1), l * g.uniform(.8, 1.15), .030 + .13 * l))
        for y, l in ((-2.03, .13), (-1.86, .34), (-1.68, .20), (-1.50, .26), (-1.32, .15), (-1.14, .22), (-.96, .16), (-.78, .18)): T.append((J, (s * (np.interp(-y, [.5, 1., 1.52, 1.9, 2.05], [.49, .42, .34, .25, .10])), y, -.05), (s * (.16 if l > .3 else .05), -.14, 1), l * g.uniform(.8, 1.15) * (1 if s < 0 or l < .3 else .62), .032 + .13 * l))
    return T


def build_mouth():
    f = Field(); g = np.random.default_rng(3); root = []
    for F_, b, d, l, r in tooth_list():
        b, d = A(*b), norm(A(*d) + g.normal(0, .09, 3)); k = A(0, .28, 0) * l; P = [b - d * .07, b + d * l * .4 - k * .2, b + d * l * .78 + k * .15, b + d * l + k]; f.add(tube([F_(p) for p in P], np.array([r, r * .84, r * .46, .006]) * HS), .0004); root.append(F_(b))
    s = f.mesh(HO - .34, HO + .32, .0007 * Q); s.relax(1); s.push(.0003 * noise(s.V * (1, 1, .3), 500, 2)); rt = cKDTree(np.array(root)).query(s.V)[0]; n = noise(s.V, 90, 2); c = np.zeros((len(n), 3)) + srgb(196, 180, 146); c = mix(c, srgb(84, 50, 30), sstep(.017, .003, rt) * .9) * (1 + .25 * n)[:, None]; save_part(TMP + '/teeth.npz', s, c, np.column_stack([n * 0 + 1, n * 0 + .24, n * 0]))
    T = np.array([(0, -.35, -.10), (0, -.75, -.08), (-.02, -1.15, -.03), (-.05, -1.50, .05), (-.08, -1.76, .16), (-.09, -1.92, .20)]); f = Field(); f.add(blade([J(p) for p in T], np.array([.24, .27, .26, .23, .16, .05]) * HS, np.array([.11, .11, .10, .08, .06, .03]) * HS, JR[:, 2], .003), .001)
    s = f.mesh(HO - .34, HO + .3, .0009 * Q); s.relax(3); l = spline(T, 5); c1, c2, _ = voronoi(s.V, .0026, 2); s.push(s.strokes([[J(p + A(0, 0, .09)) for p in l[::4]]], .0018, -.0026) + .0005 * sstep(0, .0009, c2 - c1) + .0010 * noise(s.V, 60, 2)); n = noise(s.V, 50, 3); q = (s.V - JO) @ JR / JS
    c = mix(srgb(112, 46, 44), srgb(56, 25, 28), sstep(-.3, .4, n)); save_part(TMP + '/tongue.npz', s, c, np.column_stack([n * 0 + 1, n * 0 + .16, n * 0]), FIRE(sstep(-.95, -.2, q[:, 1]) * .36) * .5)
    f = Field()
    for a, b, r in ((H((-.27, -1.35, -.33)), J((-.33, -1.42, .10)), .006), (H((-.35, -.85, -.35)), J((-.42, -.92, .10)), .005), (H((.10, -1.80, -.32)), J((.08, -1.80, .14)), .005), (J((-.28, -1.98, -.10)), J((-.28, -1.98, -.10)) - A(0, 0, .045), .008)): f.add(tube([a, (a + b) / 2, b], np.array([r * 1.8, r * .7, r * 1.6]) * HS), .0005)
    s = f.mesh(HO - .34, HO + .3, .0006); save_part(TMP + '/spit.npz', s, s.V * 0 + .8, s.V * 0 + (1, .05, 0))


def wing_curves(s):
    w = WING[s]; W_ = A(*w['wrist']); out = []
    for i, t in enumerate(w['tips']): t = A(*t); m = (W_ + t) / 2 + A(s * (.022 - .002 * i), 0, .036 - .014 * i); out.append(spline([W_, W_ * .62 + m * .38 + A(s * .010, 0, .012), m, t], 16))
    return out


def build_wings():
    f = Field(); Vs, Fs, n0, uvw, one = [], [], 0, [], []
    for s in (-1, 1):
        w = WING[s]; r, e, c = [A(*w[k]) for k in ('root', 'elbow', 'wrist')]; f.add(tube([r - A(s * .02, 0, .02), r, (r + e) / 2 + A(s * .006, 0, .008), e], [.030, .026, .021, .017]), .010); f.add(ell(e, (.019, .019, .019)), .008); f.add(tube([e, (e + c) / 2 + A(s * .008, 0, .006), c], [.017, .018, .013]), .008); f.add(ell(c, (.0165,) * 3), .008); f.add(tube([r + A(0, -.01, .012), (r + c) / 2 + A(0, -.012, .012), c], [.012, .0035, .006]), .02)
        f.add(tube([c, c + A(s * .012, -.030, .018), c + A(s * .014, -.052, .008), c + A(s * .012, -.062, -.012)], [.0095, .0085, .0055, .001]), .004); K = wing_curves(s)
        for k in K:
            L = np.linspace(0, 1, 7); P = k[(L * (len(k) - 1)).astype(int)]; f.add(tube(P, np.interp(L, [0, .5, 1], [.0092, .0066, .0022])), .004)
            for j in (2, 4): f.add(ell(P[j], (.0098 - .0008 * j,) * 3), .004)
        hip = spline([e, A(s * .125, .10, .400), A(s * .122, .165, .330)], 24); K = K + [hip[(np.linspace(0, 1, len(K[0])) * (len(hip) - 1)).astype(int)]]
        for a, b, i in zip(K, K[1:], range(9)):
            nu, nt = 150, 80; U, T = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nt), indexing='ij'); uu = U * (1 - .30 * (1 - np.abs(2 * T - 1) ** 1.7)); g = lambda C: np.stack([np.interp(uu, np.linspace(0, 1, len(C)), C[:, q]) for q in range(3)], -1); P = g(a) * (1 - T)[..., None] + g(b) * T[..., None]
            sag = np.sin(np.pi * T) * uu; P = P + sag[..., None] * A(-s * .020, .010, -.004) + (np.sin(T * 21 + 3 * uu) * sag * .0022)[..., None] * A(s, 0, .3); p = P.reshape(-1, 3).astype(F32); edge = (1 - U).ravel(); tear = noise(p + i, 30, 3) * .55 + noise(p + 3 * i, 9, 1) * .5
            ok = (tear < .20 + 1.25 * edge) & ~((noise(p + 11, 30, 2) > .46) & (edge < .82)); N = norm(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)) + 1e-12).reshape(-1, 3); idx = np.arange(nu * nt).reshape(nu, nt); q0, q1, q2, q3 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel(); F = np.vstack([np.stack([q0, q1, q2], 1), np.stack([q0, q2, q3], 1)]); F = F[ok[F].all(1)]
            if (N.mean(0) * A(s, 0, 0)).sum() < 0: F = F[:, ::-1]; N = -N
            E_ = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2); key = E_ @ (1, 1 << 32); rim = E_[~np.isin(key, E_[:, ::-1] @ (1, 1 << 32))]; m = len(p); th = .0004; one += [(p, F.copy())]; F = np.vstack([F, F[:, ::-1] + m, np.stack([rim[:, 1], rim[:, 0], rim[:, 0] + m], 1), np.stack([rim[:, 1], rim[:, 0] + m, rim[:, 1] + m], 1)])
            Vs += [p + N * th, p - N * th]; Fs.append(F + n0); n0 += 2 * m; uvw += [np.column_stack([uu.ravel(), T.ravel(), edge, tear, uu.ravel() * 0 + i])] * 2
    k = np.cumsum([0] + [len(a) for a, _ in one]); os.makedirs(TMP + '/low', exist_ok=True); np.savez(TMP + '/low/sheet.npz', V=np.vstack([a for a, _ in one]), F=np.vstack([b + i for (_, b), i in zip(one, k)]))      # single sheet for the game mesh
    s = Sculpt(np.vstack(Vs).astype(F32), np.vstack(Fs).astype(np.int32)); x = np.vstack(uvw); used = np.unique(s.F); q = np.zeros(len(s.V), bool); q[used] = True; s = s.keep(q); x = x[used]; V = s.V; u, t, i = x[:, 0], x[:, 1], x[:, 4]
    a1, a2, _ = voronoi(np.column_stack([u * 1.1 + .05 * noise(V, 40, 2), t * .55 + i + .04 * noise(V + 4, 40, 2), u * 0]), .17, 6); vein = np.exp(-((a2 - a1) / .012) ** 2) * (.4 + .6 * sstep(.5, .0, np.minimum(t, 1 - t))); n1, n2 = noise(V, 30, 3), noise(V + 2, 160, 2); b1, b2, _ = voronoi(np.column_stack([u * .9 + .03 * noise(V + 7, 60, 2), t * .4 + i, u * 0]), .055, 8); vein = np.maximum(vein, .6 * np.exp(-((b2 - b1) / .006) ** 2)); s.push(.0008 * vein + .0002 * n2)
    c = mix(srgb(64, 32, 27), srgb(32, 22, 22), sstep(-.3, .5, n1)); c = mix(c, srgb(15, 8, 8), vein * .85); c = mix(c, srgb(36, 26, 24), sstep(.10, .0, x[:, 2] - .10 * n1) * .8) * (1 + .3 * n2)[:, None]; save_part(TMP + '/membrane.npz', s, np.clip(c, 0, 1), np.column_stack([u * 0 + 1, .50 + .2 * n2, u * 0])); np.savez(TMP + '/membrane_x.npz', x=x)
    s = f.mesh(LO, (.44, .62, .80), .0012 * Q); s.relax(1); V = s.V.copy(); N = s.normals(); F_ = flow(V, N); ax = [spline([A(*WING[k][a]) for a in ('root', 'elbow')], 12) for k in (-1, 1)] + [spline([A(*WING[k][a]) for a in ('elbow', 'wrist')], 12) for k in (-1, 1)] + [k_[::3] for k in (-1, 1) for k_ in wing_curves(k)]; T = np.vstack([np.gradient(a, axis=0) for a in ax]); F_ = norm(T[cKDTree(np.vstack(ax)).query(V)[1]]).astype(F32); F_ = norm(F_ - N * (F_ * N).sum(1, keepdims=True))
    wr = np.minimum(*[np.linalg.norm(V - A(*WING[k]['wrist']), axis=1) for k in (-1, 1)]); sz = np.clip(.0085 - .03 * np.clip(V[:, 1] - .05, 0, 1), .0042, .01); j = seeds(V, sz, 0); h, e, w, a, b, tone = shingle(V, N, V[j], N[j], F_[j], sz[j] * .8, sz[j] * 1.05); s.push(h * .8); c0, c1 = s.cavity((.0015, .005)); n = noise(V, 20, 3)
    c = mix(srgb(44, 40, 40), srgb(82, 62, 50), sstep(-.4, .5, n + .4 * tone)); c = mix(c, srgb(150, 126, 104), np.clip(c0 * 1.3, 0, 1) * .5); c = mix(c, c * srgb(90, 60, 50), np.clip(-c0 * .9 - c1 * .4, 0, .95)); save_part(TMP + '/wings.npz', s, np.clip(c, 0, 1), np.column_stack([s.ao(f, .03), .52 + .12 * n, n * 0]))


def rounded(fn, c, r):
    """Bound a stone cut by random planes: some of them never close, and would run on as flat slabs."""
    def g(p): a, b = fn(p), np.linalg.norm((p - c) * (1, 1, 1.18), axis=-1) - r; h = np.clip(.5 + .5 * (a - b) / (.10 * r), 0, 1); return b + (a - b) * h + .10 * r * h * (1 - h)
    return g


def build_floor():
    """Render only: a mound of hot stones whose tops meet the feet, on cracked ground."""
    g = np.random.default_rng(21); f = Field(); C = []
    def stone(c, r, flat=0):
        n = norm(g.normal(0, 1, (13, 3))); d = r * g.uniform(.58, .98, 13)
        if flat: n = np.vstack([n, [(g.normal(0, .06), g.normal(0, .06), 1)]]); d = np.append(d, r * .72)
        n, d, c = norm(n).astype(F32), d.astype(F32), A(*c); f.add(lambda p: (lambda q: np.log(np.exp(np.clip((q - q.max(-1, keepdims=True)) * 260, -40, 0)).sum(-1)) / 260 + q.max(-1))((p - c) @ n.T - d), .001); f.ops[-1] = (rounded(f.ops[-1][0], c, r * 1.04), *f.ops[-1][1:]); C.append((*c, r))
    for p, r in ((A(*HIND[-1][3]) + (0, -.04, 0), .115), (A(*HIND[1][3]) + (.02, -.04, 0), .115), (A(.255, -.285, 0), .12), (A(-.12, -.30, -.03), .10)): stone(p - (0, 0, r * .72 + .004), r, 1)
    for _ in range(1500):
        a, R = g.uniform(0, 6.28), .62 * g.uniform(0, 1) ** .6; r = g.uniform(.035, .10) * (1.1 - .5 * R); top = -.02 - .16 * (R / .62) ** 2; c = (np.cos(a) * R * 1.05, np.sin(a) * R + .02, top - r * .55)
        if all(np.hypot(np.hypot(c[0] - x, c[1] - y), c[2] - z) > (r + q) * .78 for x, y, z, q in C): stone(c, r)
    s = f.mesh((-.8, -.8, -.24), (.8, .8, .02), .0032 * max(Q, 1)); T = np.array(C); d, _ = rock(s, np.eye(3), .055, .022, .004); ck = cracks(s, .07, .20, 12, .0016); s.push(d - .003 * ck); V = s.V; gap = sstep(-.012, -.075, V[:, 2] - np.interp(np.hypot(V[:, 0], V[:, 1]), [0, .62], [-.02, -.18])) * sstep(.62, .30, np.hypot(V[:, 0], V[:, 1]))
    c, o, e = stone_paint(s, f, np.maximum(ck * .8, gap * (.62 + .5 * noise(V, 20, 2)))); save_part(TMP + '/stones.npz', s, c * 1.25, o, e); print('stones', len(C), len(V))
    f = Field(); c = A(*GRIP); n = norm(g.normal(0, 1, (16, 3))).astype(F32); f.add(lambda p: np.maximum(((p - c) @ n.T).max(-1) - GR * .97, np.linalg.norm(p - c, axis=-1) - GR * 1.04), .001); s = f.mesh(GRIP - .09, GRIP + .09, .0012); d, _ = rock(s, np.eye(3), .03, .012, .003); ck = np.maximum(cracks(s, .030, -.35, 3, .0022), .30 * sstep(-.1, .5, noise(s.V, 30, 3))); s.push(d - .002 * ck); c, o, e = stone_paint(s, f, ck); save_part(TMP + '/ember.npz', s, c, o, e)
    n = 700; q = np.linspace(-2.2, 2.2, n); x, y = np.meshgrid(q, q + .5, indexing='ij'); P = np.column_stack([x.ravel(), y.ravel(), x.ravel() * 0]).astype(F32); i = np.arange(n * n).reshape(n, n); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); s = Sculpt(P.copy(), np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]).astype(np.int32))
    a1, a2, cid = voronoi(P + .1 + .03 * np.stack([noise(P, 7), noise(P + 4, 7), P[:, 2]], 1), .30, 4); gp = sstep(.030, .004, a2 - a1); s.V[:, 2] = -.185 + np.random.default_rng(3).uniform(-.012, 0, cid.max() + 1)[cid] - .02 * gp + .008 * noise(P, 9, 4); col = mix(srgb(56, 52, 50), srgb(30, 28, 28), sstep(-.3, .4, noise(P, 5, 4))) * (1 - .75 * gp)[:, None]; save_part(TMP + '/floor.npz', s, col, np.column_stack([gp * 0 + 1, .42 + .35 * sstep(-.4, .3, noise(P, 3, 3)), gp * 0]))


def lookmats():
    rk = material('rock', spec=.45, coat=.12, bump=(('noise', 1500, .0002),)); hide = material('hide', .06, (('noise', 900, .0003),), spec=.45); po = material('pouch', .55, (('noise', 700, .0003),), spec=.5, coat=.25); po.node_tree.nodes['Principled BSDF'].inputs['Subsurface Scale'].default_value = .012
    M = dict(body=hide, head=hide, wings=hide, pouch=po, plates=rk, ridge=rk, claws=rk, stones=rk, ember=rk, eyes=material('eye', coat=1), teeth=material('tooth', .15, coat=.6), tongue=material('tongue', .3, coat=.6), spit=material('spit'), membrane=material('membrane', .35, spec=.35), floor=material('floor', bump=(('noise', 60, .003),)))
    M['membrane'].node_tree.nodes['Principled BSDF'].inputs['Subsurface Scale'].default_value = .010; b = M['spit'].node_tree.nodes['Principled BSDF']; b.inputs['Transmission Weight'].default_value = 1; b.inputs['IOR'].default_value = 1.33; return M


def lookdev(parts):
    S = reset(); M = lookmats(); [load_part(f'{TMP}/{p}.npz', M[p], p) for p in parts]; c = (0, -.05, .32)
    world((.15, .14, .14), (.020, .013, .010), .6); light('AREA', (-1.75, -1.35, 1.45), (0, -.15, .32), 46, (1, .93, .86), .6); light('AREA', (1.0, 1.25, 1.35), c, 60, (.62, .78, 1), .45); light('AREA', (-1.2, 1.4, 1.25), c, 60, (.70, .82, 1), .45); light('AREA', (.9, -1.7, .35), c, 7, (1, .62, .38), .9)
    light('POINT', GRIP - (0, .03, 0), c, .5, (1, .30, .06), .05); light('POINT', J((0, -.55, .30)), c, .045, (1, .34, .08), .02); light('POINT', (-.05, -.10, .05), c, .8, (1, .30, .06), .08); return S


HC = tuple(H((0, -.75, -.25)))
PARTS = 'body,head,pouch,plates,eyes,teeth,tongue,spit,claws,wings,membrane,ridge,stones,ember,floor'
CAMS = {'hero': ((-1.75, -2.35, .62), (-.03, -.04, .285), 82, 5.6, (1350, 1080)), 'face': ((-1.22, -1.55, .50), HC, 100, 7, (1080, 1080)), 'side': ((-3.0, -.1, .6), (0, -.05, .3), 85, None, (1080, 760)), 'back': ((1.9, 2.2, 1.1), (0, .05, .3), 80, None, (1080, 860))}


BUDGET = dict(body=3300, head=2150, plates=1250, ridge=1100, eyes=80, teeth=620, tongue=90, claws=460, wings=900, membrane=960)       # the low head includes the pouch
GROUPS = [['body'], ['head'], ['plates', 'claws', 'wings'], ['eyes', 'teeth', 'ridge'], ['tongue', 'membrane']]
EMI = 5.0                                                                                 # emission strength to set in the engine
GROUND = -.0045                                                                           # the game mesh is lowered by this much against the joint constants above
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Whelp'); MAPS = (('base', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emission', 'Emission'))


def low_mesh():
    L = TMP + '/low'
    for p, f, a, b, h in (('plates', plate_field(), HO - .36, HO + .36, .0030), ('ridge', ridge_field()[0], LO, HI, .0030)): s = f.mesh(a, b, h); np.savez(f'{L}/{p}.npz', V=s.V, F=s.F)      # clean sources: the chipped ones are too tangled to collapse
    for p in BUDGET:
        if not os.path.exists(f'{L}/{p}.npz'): os.symlink(f'{TMP}/{p}.npz', f'{L}/{p}.npz')
    for p in {*BUDGET, 'pouch'}: outward(f'{TMP}/{p}.npz')
    for p in ('body', 'head', 'plates', 'ridge'): outward(f'{L}/{p}.npz')
    reset(); z = np.load(L + '/sheet.npz'); V, F = decimate(z['V'], z['F'], BUDGET['membrane'] // 2, voxel=0); N = Sculpt(V.astype(F32), F).normals(); n = len(V); np.savez(L + '/low_membrane.npz', V=np.vstack([V + N * .0006, V - N * .0006]).astype(F32), F=np.vstack([F, F[:, ::-1] + n]), t=BUDGET['membrane'])
    head = lambda V: np.clip(sstep(.075, .030, np.minimum(*[np.linalg.norm(V - H(EC * (k, 1, 1)), axis=1) for k in (-1, 1)])) + .25, 0, 1)
    low = game_mesh(L, BUDGET, dict(head=head), dict(head=1.8, plates=1.35, eyes=2.4, teeth=1.2, membrane=.8, tongue=.8)); np.savez(TMP + '/bake_low.npz', **{f'{p}_{i}': x for p, l in low.items() for i, x in enumerate(l)})


def bake(size=2048):
    import bpy
    z = np.load(TMP + '/bake_low.npz'); low = {p: [z[f'{p}_{i}'] for i in range(3)] for p in BUDGET}
    def high(ps): reset(); M = lookmats(); return [load_part(f'{TMP}/{p}.npz', M[p], p) for q in ps for p in ((q, 'pouch') if q == 'head' else (q,))]
    maps, used = bake_maps(low, GROUPS, high, size, emi_scale=EMI, cache=TMP); P = save_maps(maps, OUT, 'Whelp'); print(' atlas used', round(used, 3))
    for l in low.values(): l[0] = l[0] - (0, 0, GROUND)
    reset(); o = join_low(list(low.values()), 'Whelp'); o.data.materials.append(game_material('Whelp', P, EMI)); export_fbx([o], OUT + '/Whelp.fbx'); V = np.vstack([l[0] for l in low.values()]); print(' tris', len(o.data.polygons), 'verts', len(V), 'lo', V.min(0).round(4), 'hi', V.max(0).round(4), {p: round(float(l[0][:, 2].min()), 4) for p, l in low.items()})


if __name__ == '__main__':
    os.makedirs(TMP, exist_ok=True); cmd = sys.argv[1]
    if cmd == 'build':
        for p in sys.argv[2].split(','): globals()['build_' + p](); print(p, round(time.time() - t0, 1), 's', flush=True)
    if cmd == 'fields':
        for n, f, l, h, q in (('plates', plate_field(), HO - .36, HO + .36, .0016), ('ridge', ridge_field()[0], LO, HI, .0020)): s = f.mesh(l, h, q); save_part(f'{TMP}/{n}.npz', s, s.V * 0, s.V * 0 + .5)
        f = Field(); [f.add(tube(c, [.0125, .0115, .0070, .0010]), .002) for _, C in feet() for c in C]; s = f.mesh(LO, HI, .002); save_part(TMP + '/claws.npz', s, s.V * 0, s.V * 0 + .5)
    if cmd == 'clay':
        reset(); m, m2 = material('clay', clay=True), material('clay2', clay=True); m2.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.07, .075, .09, 1)
        for p in sys.argv[3].split(','): load_part(f'{TMP}/{p}.npz', m if p in 'body,head,pouch,membrane' else m2, p)
        world((.5, .55, .6), (.12, .11, .1), .5); light('AREA', (-2.0, -1.0, 1.7), (0, 0, .3), 50, (1, .95, .9), .4); light('AREA', (1.3, 1.2, 1.4), (0, 0, .4), 60, (.7, .85, 1), .5)
        for v in sys.argv[2].split(','): loc, tgt, lens, _, (w, h) = CAMS[v]; camera(loc, tgt, lens); render(f'{TMP}/clay_{v}.png', int(w * .5), int(h * .5), 12)
    if cmd == 'low': low_mesh()
    if cmd == 'bake': bake(int(sys.argv[2]) if len(sys.argv) > 2 else 2048)
    if cmd == 'render':
        view, scale, spp = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); loc, tgt, lens, fs, (w, h) = CAMS['hero' if view == 'game' else view]; lookdev(['stones', 'ember', 'floor'] if view == 'game' else [p for p in PARTS.split(',') if os.path.exists(f'{TMP}/{p}.npz')])
        if view == 'game':
            import bpy
            bpy.ops.import_scene.fbx(filepath=OUT + '/Whelp.fbx'); o = bpy.context.selected_objects[0]; o.location.z += GROUND; o.data.materials.clear(); o.data.materials.append(game_material('g', {k: f'{OUT}/Whelp_{f}.png' for k, f in MAPS}, EMI)); print(' imported', len(o.data.polygons), 'tris', tuple(round(x, 3) for x in o.dimensions), tuple(o.rotation_euler))
        camera(loc, tgt, lens, fs)
        render(f'{TMP}/r_{view}.png', int(w * scale), int(h * scale), spp); grade(f'{TMP}/r_{view}.png', f'{TMP}/{view}.png', tint=(92, 84, 80), fog=.45 if view != 'face' else .15)
    print(round(time.time() - t0, 1), 's')
