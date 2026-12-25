"""Skrag, the Lamp Thief. Usage: python skrag.py build flesh,small,cloth,gear,floor | clay body all | render hero|face|game | bake"""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monster_kit import *

TMP = os.environ.get('SKRAG_TMP', '/tmp/sk'); Q = float(os.environ.get('Q', 1))          # Q = voxel size multiplier
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Skrag')
HO, HS = (0.0, -0.215, 0.845), .114                                                       # head origin and scale
HR = euler(z=-13) @ euler(y=7) @ euler(x=-7)
HAFT = norm(A(-.20, -.10, 1)); GRIP = A(-.302, -.274, .558)                               # weapon axis and hand position
EYE, ER = (.37, -.60, .05), .205
mouth_z = lambda x: -.62 + .17 * x * x
mouth_h = lambda x: .105 * np.maximum(1 - (x / .58) ** 2, -1) + .030 * np.exp(-((x - .27) / .10) ** 2)


def ear_outline(torn):
    P = [(-.1, -.20), (.1, -.42), (.35, -.55), (.62, -.53), (.86, -.45), (1.0, -.40), (.93, -.27), (1.04, -.26), (1.12, -.35), (1.35, -.27), (1.62, -.13), (1.95, .02), (2.3, .12),
         (1.9, .20), (1.5, .30), (1.26, .43), (1.17, .33), (1.10, .56), (.9, .62), (.6, .62), (.3, .50), (0, .30), (-.1, .1)]
    if torn: P = P[:9] + [(1.22, -.30), (1.20, -.12), (1.33, -.12), (1.45, -.18), (1.60, -.06), (1.50, .06), (1.66, .14), (1.60, .26), (1.45, .28), (1.36, .42), (1.26, .44)] + P[16:]
    return polygon2d(spline(np.array(P), 3, True))


def ear_frame(side):
    u = norm(A(side * .86, .40, .20 if side < 0 else .30)); R = np.stack([u, np.cross(np.cross(u, A(0, .25, 1)), u), u * 0], 1); R[:, 1] = norm(R[:, 1])
    R[:, 2] = np.cross(R[:, 0], R[:, 1]) * side; return A(side * .74, .12, .10), R        # local w points to the back of the ear


ear_curve = lambda u, v: -.85 * v * v + .13 * u * u - .10 * np.exp(-((v - .16 - .1 * u) / .09) ** 2) * sstep(.1, .5, u) * sstep(1.5, .9, u)


def ear(torn):
    poly = ear_outline(torn)
    def f(p):
        u, v, w = p[..., 0], p[..., 1], p[..., 2]; v = v + .15 * u * u
        d = poly(u, v); w = w - ear_curve(u, v); a = np.arctan2(v, u + .45)
        t = .017 + .007 * np.cos(a * 26 + np.sin(u * 5)) * sstep(.3, .7, u) + .045 * np.exp(-((d + .055) / .042) ** 2) * sstep(2.0, .3, u) + .06 * sstep(.4, 0, u)
        a, b = d + .02, np.abs(w) - t; h = np.maximum(.05 - np.abs(a - b), 0) / .05
        return (np.maximum(a, b) + h * h * .0125) * .7
    return f


def head(f):
    f.frame(HO, HR, HS, True)
    f.add(ell((0, .25, .32), (.84, .98, .70)))
    f.add(ell((0, -.25, -.10), (.60, .58, .72)), .2)
    f.add(ell((0, -.48, -.52), (.58, .44, .34)), .2)                                      # muzzle
    f.add(tube([(0, -.70, -1.0), (.30, -.58, -.94), (.60, -.10, -.62), (.70, .12, -.25)], [.17, .15, .15, .13]), .16)     # jaw
    f.add(ell((0, -.88, -1.0), (.17, .15, .16)), .16)
    f.add(tube([(.50, -.56, -.13), (.74, -.26, -.10), (.86, .10, .02)], [.17, .11, .08]), .12)                              # cheekbone
    f.add(tube([(.62, -.22, -.12), (.66, -.12, -.6)], [.10, .13]), .12)                                                      # masseter
    f.add(tube([(.08, -.82, .15), (.30, -.82, .30), (.56, -.66, .45), (.78, -.30, .40)], [.13, .15, .125, .06]), .10)       # brow
    f.sub(ell((.68, -.50, -.46), (.16, .16, .22)), .20)                                   # hollow cheek
    f.sub(ell(EYE, (.23, .30, .20)), .14)
    f.add(tube([(0, -.66, .30), (0, -.90, .10), (0, -1.14, -.04), (0, -1.31, -.22), (0, -1.30, -.42)], [.12, .115, .14, .135, .07], 6), .09)     # hooked nose
    f.add(ell((.155, -1.03, -.30), (.105, .17, .115)), .05)
    f.add(tube([(.06, -1.26, -.38), (.05, -1.08, -.42), (.12, -.95, -.40)], [.05, .035, .04]), .04)
    f.sub(ell((.105, -1.08, -.42), (.045, .085, .085), euler(x=25)), .03)
    f.add(tube([(.17, -.92, -.22), (.38, -.86, -.36), (.56, -.62, -.52), (.56, -.46, -.72)], [.05, .085, .08, .04]), .09)  # nasolabial fold
    # eyelids: a shell round the eyeball with an almond opening
    f.add(ell(EYE, (.245, .245, .245)), .05)
    f.add(tube([(.16, -.80, .09), (.30, -.86, .20), (.48, -.80, .23), (.60, -.62, .19)], [.05, .07, .065, .04]), .05)
    f.add(tube([(.20, -.79, -.06), (.36, -.82, -.15), (.54, -.72, -.10), (.62, -.58, .02)], [.03, .045, .045, .03]), .06)
    c, s = np.cos(np.radians(21)), np.sin(np.radians(21))
    def almond(p):
        u = (p[..., 0] - .375) * c + (p[..., 2] - .055) * s; v = -(p[..., 0] - .375) * s + (p[..., 2] - .055) * c
        up = np.hypot(u + .03, v + .262) - .305; lo = np.hypot(u, v - .19) - .262
        return np.maximum(np.maximum(up, lo), p[..., 1] + .5)
    f.sub(almond, .02); f.sub(ell(EYE, (ER,) * 3), .008)
    # mouth
    def slit(p):
        x = np.abs(p[..., 0]); return np.maximum((np.abs(p[..., 2] - mouth_z(x)) - mouth_h(x)) * .75, p[..., 1] + .30)
    f.sub(slit, .05); f.sub(ell((0, -.42, -.60), (.44, .44, .20)), .03)
    X = np.array([0, .14, .28, .42, .52, .58]); y = -.90 + .80 * X**2 + .5 * X**4
    f.add(tube(np.column_stack([X, y - .01, mouth_z(X) + mouth_h(X) + .025]), [.036, .042, .044, .036, .032, .026]), .045)
    f.add(tube(np.column_stack([X, y - .05, mouth_z(X) - mouth_h(X) - .035]), [.045, .048, .046, .040, .035, .028]), .045)
    f.add(tube(np.column_stack([X[:5] * .92, y[:5] + .13, mouth_z(X[:5]) + mouth_h(X[:5]) + .07]), .06), .02)                 # gums
    f.add(tube(np.column_stack([X[:5] * .92, y[:5] + .10, mouth_z(X[:5]) - mouth_h(X[:5]) - .06]), .065), .02)
    f.add(ell((0, -.45, -.76), (.22, .36, .07)), .03)                                                                       # tongue
    for side in (1, -1):
        f.frame(HO, HR, HS); o, R = ear_frame(side)
        f.add(ell(o + R[:, 0] * .06, (.20, .16, .26)), .12)
        f.frame(np.asarray(HO) + HR @ o * HS, HR @ R, HS)
        f.add(ear(side < 0), .05)
        f.sub(ell((.12, .02, -.13), (.16, .11, .13)), .08); f.add(ell((-.02, -.12, -.14), (.05, .09, .06)), .05)          # ear canal and tragus


def limb(f, a, b, fwd):
    """Muscle placer in a limb frame: t along the bone, s sideways, d towards fwd."""
    a, b = A(*a), A(*b); R = axes(b - a, fwd)
    def m(rows, k=.012): f.add(tube([a + (b - a) * t + R[:, 0] * s + R[:, 1] * d for t, s, d, _ in rows], [r[3] for r in rows]), k)
    return m


JOINTS = []


def finger(f, p, d, n, L, r, curl, claws):
    """Three phalanges bending from direction d away from the dorsal normal n."""
    pts, rad, a = [p], [r * 1.05], 0
    for l, c in zip(L, curl):
        a += np.radians(c); t = d * np.cos(a) - n * np.sin(a); up = n * np.cos(a) + d * np.sin(a)
        JOINTS.append((pts[-1] + up * r, np.cross(t, up), t, r)); q = pts[-1] + t * l; f.add(ell((pts[-1] + up * r * .22), (r * 1.17,) * 3), r * .7)
        f.add(tube([pts[-1], (pts[-1] + q) / 2 - up * r * .12, q], [rad[-1], r * .88, r * .98]), r * .5)
        pts.append(q); rad.append(r * .98); r *= .93
    f.add(ell(q + t * r * .2, (r * 1.02,) * 3), r * .5)
    b = q + up * r * .45; claws.append(([b - t * r * .7, b + t * r * .9, q + t * r * 2.4 + up * r * .1, q + t * r * 3.7 - up * r * .9], [r * .62, r * .66, r * .42, r * .05], up))


def hand(f, w, d, x, side, curls, spread, thumb, claws):
    """w wrist, d finger direction, x thumb-side axis. thumb = offsets of its 4 joints in (x, d, n)."""
    d = norm(A(*d)); x = norm(A(*x) - d * (A(*x) @ d)); n = np.cross(x, d) * side; w = A(*w); f.frame()
    at = lambda i, j, k: w + x * i + d * j + n * k
    f.add(tube([at(0, -.02, 0), at(0, .012, .002)], [.0165, .017], squash=(n, .8)), .01)
    M = [(.027, .070), (.009, .076), (-.009, .073), (-.026, .064)]
    for (i, j), c, s, l in zip(M, curls, spread, (.95, 1.08, 1.0, .82)):
        f.add(tube([at(i * .45, .008, .002), at(i * .8, j * .6, .004), at(i, j, .001)], [.012, .0115, .0115]), .010)
        f.add(tube([at(i * .4, .0, .013), at(i * .85, j * .6, .0165), at(i, j, .0135)], [.0022, .0024, .003]), .005)         # extensor tendon
        finger(f, at(i, j, 0), norm(d + x * s), n, np.array([.041, .030, .021]) * l, .0102, c, claws)
    f.add(ell(at(-.020, .03, -.012), (.013, .028, .012), np.stack([x, d, n], 1)), .012)
    T = [at(*o) for o in thumb]; f.add(tube([at(.012, .012, -.004), (at(.012, .012, -.008) + T[0]) / 2, T[0]], [.015, .0165, .013]), .014)
    f.add(tube(T[:3], [.0125, .0105, .0100]), .007); f.add(ell(T[1], (.0135,) * 3), .008)
    t = norm(T[2] - T[1]); up = norm(T[3] - t * (T[3] @ t) - (T[2] - t * (T[2] @ t))); b = T[2] + up * .005
    f.add(ell(T[2] + t * .002, (.0106,) * 3), .005); claws.append(([b - t * .006, b + t * .010, T[2] + t * .026, T[2] + t * .038 - up * .010], [.0066, .0068, .004, .0005], up))


SH = {-1: ((-.160, -.065, .745), (-.305, .030, .575), (-.312, -.200, .545)), 1: ((.168, -.050, .757), (.298, .055, .565), (.272, -.130, .435))}
LG = {-1: ((-.070, .085, .425), (-.132, -.115, .268), (-.102, .050, .072)), 1: ((.086, .080, .425), (.200, -.105, .270), (.205, .050, .070))}
TO, TR = A(0, .045, .655), axes((-.02, -.215, .22), (0, 1, .8))


def body(f, claws):
    # torso, in a frame leaning forward with the spine
    f.frame(TO, TR)
    f.add(ell((0, 0, .015), (.122, .090, .145)), .02)
    f.add(ell((0, .025, .095), (.125, .062, .070)), .05)
    f.frame()
    f.add(tube([(0, .095, .575), (.008, .095, .50), (.012, .085, .44)], [.080, .088, .088], squash=((0, 1, 0), .80)), .04)
    f.add(ell((.006, .024, .518), (.080, .056, .074)), .055)                                                                  # small pot belly
    f.add(ell((-.055, .125, .425), (.062, .062, .068)), .03); f.add(ell((.070, .125, .425), (.062, .062, .068)), .03)
    f.frame(TO, TR, 1, True)
    f.add(tube([(.012, -.075, .125), (.07, -.055, .118), (.13, -.035, .130), (.165, -.012, .128)], [.012, .0095, .0095, .013]), .012)             # clavicle
    f.add(tube([(.02, -.088, .07), (.075, -.082, .065), (.135, -.035, .10)], [.026, .030, .022], squash=((0, 1, 0), .7)), .018)                    # pectoral
    f.add(tube([(.05, .085, .13), (.115, .062, .10), (.095, .098, .03), (.055, .10, -.03)], [.018, .018, .015, .010]), .016)                         # scapula
    f.add(tube([(.02, .03, .19), (.08, .02, .165), (.150, .015, .14)], [.034, .028, .02]), .03)                                                        # trapezius
    f.add(tube([(.135, .02, .08), (.125, .045, 0), (.075, .075, -.11)], [.026, .028, .016]), .025)                                                    # latissimus
    f.add(tube([(.018, .098, .16), (.021, .108, .05), (.022, .085, -.08), (.024, .075, -.16)], [.014, .015, .017, .018]), .014)                       # erectors
    for i in range(7):                                                                                                                                  # ribs
        z = .085 - i * .031; a = np.radians(np.linspace(105, 12 + i * 5, 6)); s = np.sqrt(max(1 - ((z - .015) / .150) ** 2, .1))
        f.add(tube(np.column_stack([np.sin(a) * .124 * s, -np.cos(a) * .092 * s, z + .012 - .045 * sstep(105, 20, np.degrees(a))]), [.004, .007, .0075, .007, .0065, .004]), .008)
    f.sub(ell((0, -.105, -.115), (.055, .035, .05)), .05)
    f.frame()
    for i in range(12):                                                                                                                                 # vertebrae
        q = TO + TR @ A(0, .112 - .3 * (.0035 * (i - 5)) ** 2 * 10 - .02 * max(i - 6, 0) / 5 - .012 * max(2 - i, 0), .195 - i * .031); f.add(ell(q, (.0075, .010, .009)), .010)
    # neck
    f.add(tube([(0, -.02, .772), (0, -.085, .802), (0, -.14, .825)], [.062, .052, .058]), .035)
    for s in (1, -1): f.add(tube([(s * .012, -.125, .735), (s * .030, -.150, .775), (s * .062, -.155, .820)], [.007, .011, .010]), .010)
    f.add(ell((0, -.166, .775), (.015, .014, .017)), .012)
    for s in (-1, 1):
        S, E, W = SH[s]; U = limb(f, S, E, (0, -1, .2))
        U([(-.02, 0, 0, .037), (.25, 0, 0, .029), (.7, 0, 0, .022), (1, 0, 0, .025)], .03)
        U([(-.13, 0, .012, .030), (.10, -s * .0, .030, .024), (.42, 0, .018, .010)], .014)                                    # deltoid, front and side heads
        U([(-.13, 0, -.008, .032), (.12, 0, -.022, .025), (.42, 0, -.012, .010)], .014)
        U([(.22, 0, .016, .014), (.52, 0, .024, .0235), (.78, 0, .016, .014), (.98, 0, .014, .007)], .008)                   # biceps
        U([(.15, .008, -.018, .016), (.45, .008, -.024, .020), (.72, .004, -.020, .013), (1, 0, -.018, .011)], .006)         # triceps
        U([(.2, -.012, -.014, .013), (.5, -.014, -.017, .017), (.75, -.006, -.018, .010)], .008)
        f.add(ell(A(*E) + (A(*E) - (A(*S) + A(*W)) / 2) * .13, (.0175,) * 3), .012)                                             # olecranon
        for o in (-1, 1): f.add(ell(A(*E) + A(.024 * o, 0, .004), (.013,) * 3), .012)
        L = limb(f, E, W, (0, .3, 1))
        L([(0, 0, 0, .022), (.35, 0, 0, .019), (.75, 0, 0, .0155), (1, 0, 0, .0150)], .015)
        L([(-.10, .016, .014, .010), (.18, .020, .010, .0165), (.45, .013, .006, .012), (.8, .008, .002, .006)], .006)       # brachioradialis
        L([(-.02, -.014, .012, .010), (.22, -.018, .010, .0165), (.5, -.012, .006, .011), (.9, -.006, .004, .005)], .008)
        L([(.02, 0, -.014, .012), (.28, .002, -.016, .0165), (.6, 0, -.010, .009), (1, 0, -.010, .005)], .008)
        L([(.05, 0, .017, .008), (.3, .002, .019, .011), (.7, 0, .012, .006), (.98, 0, .011, .004)], .007)
        f.add(ell(A(*W) + axes(A(*W) - A(*E), (0, .3, 1)) @ A(.011, .008, -.004), (.0085,) * 3), .008)
        H, K, N = LG[s]; T = limb(f, H, K, (0, -1, .5))
        T([(-.08, 0, 0, .058), (.3, 0, 0, .040), (.8, 0, 0, .028), (1, 0, 0, .030)], .03)
        T([(.05, s * .022, .018, .020), (.4, s * .026, .018, .029), (.75, s * .018, .014, .019), (.95, s * .012, .012, .008)], .009)
        T([(.3, -s * .018, .012, .016), (.65, -s * .022, .014, .025), (.85, -s * .018, .014, .017), (.98, -s * .010, .012, .008)], .009)
        T([(.02, 0, .034, .018), (.4, 0, .036, .021), (.8, 0, .024, .010), (1, 0, .022, .008)], .009)
        T([(.0, s * .012, -.034, .026), (.45, s * .014, -.032, .023), (.85, s * .018, -.022, .009), (1.05, s * .018, -.012, .007)], .010)
        T([(.0, -s * .016, -.030, .026), (.45, -s * .014, -.030, .021), (.85, -s * .016, -.022, .009), (1.05, -s * .016, -.012, .007)], .010)
        f.add(ell(A(*K) + A(0, -.020, .010), (.021, .014, .024)), .010); f.add(ell(A(*K) + A(0, -.022, -.026), (.011, .010, .014)), .012)
        C = limb(f, K, N, (0, -1, 0))
        C([(0, 0, 0, .029), (.3, 0, 0, .024), (.8, 0, 0, .0165), (1, 0, 0, .019)], .015)
        C([(.08, 0, .020, .009), (.5, 0, .014, .009), (.95, -s * .004, .010, .007)], .010)                                      # shin blade
        C([(.0, s * .012, -.020, .011), (.25, s * .014, -.028, .021), (.5, s * .008, -.022, .011), (.95, 0, -.026, .006), (1.1, 0, -.030, .011)], .010)
        C([(.0, -s * .012, -.018, .012), (.3, -s * .016, -.027, .022), (.55, -s * .008, -.020, .010), (.9, 0, -.024, .005)], .010)
        C([(.12, s * .020, .008, .008), (.35, s * .019, .009, .012), (.7, s * .010, .010, .006)], .008)
        for o, z in ((1, 0), (-1, .008)): f.add(ell(A(*N) + A(o * .019, .004, .002 + z), (.0085, .011, .012)), .009)
        # foot
        fw = norm(A(-.22 if s < 0 else .42, -1, 0)); rt = A(-fw[1], fw[0], 0) * -s; N = A(*N); g = lambda i, j, z: A(N[0], N[1], 0) + rt * i * 1.2 + fw * j * 1.2 + A(0, 0, z * 1.1)      # rt points inwards
        f.add(tube([g(0, -.040, .026), g(0, -.012, .036)], [.024, .024]), .02)
        f.add(tube([g(0, 0, .055), g(.002, .05, .040), g(.0, .10, .022)], [.025, .024, .018], squash=((0, 0, 1), .9)), .025)
        f.add(tube([g(-.018, -.02, .016), g(-.026, .06, .015), g(-.030, .105, .015)], [.016, .017, .015]), .018)
        for i, (a, l, r) in enumerate([(.026, .050, .0150), (.004, .056, .0125), (-.016, .050, .0118), (-.034, .040, .0110)]):
            b = g(a * .85, .100 - .006 * i, .021); t = norm(fw + rt * a * 5)
            f.add(tube([g(a * .4, .035, .042), g(a * .7, .075, .034)], [.003, .0035]), .006)
            finger(f, b, t, A(0, 0, 1), np.array([.54, .38, .26]) * l, r * 1.12, (-14, 28, 14), claws)
        f.sub(lambda p: p[..., 2] - .003, .006)
    # hands: right grips the haft, left is a grasping claw
    hand(f, SH[-1][2], (.02, -1, .02), HAFT, 1, [(52, 72, 48), (54, 74, 48), (56, 74, 48), (58, 74, 46)], (0, 0, 0, 0),
         [(.034, .034, -.022), (.040, .062, -.040), (.030, .088, -.046), (.05, .088, -.046)], claws)
    hand(f, SH[1][2], (-.12, -.85, -.42), (-.75, -.1, .6), -1, [(-12, 38, 34), (2, 44, 38), (14, 48, 40), (22, 52, 42)], (.16, .04, -.08, -.22),
         [(.042, .036, -.016), (.066, .058, -.028), (.078, .084, -.044), (.10, .10, -.02)], claws)


CRY = A(.188, -.045, .755)
def crystal_field():
    f = Field(); g = np.random.default_rng(5)
    rows = [((.0, .05, .0), (.055, .10, .245), .038), ((.04, .03, -.02), (.150, .05, .165), .033), ((.05, -.01, -.02), (.165, -.035, .075), .029), ((.02, -.04, -.01), (.085, -.105, .095), .023), ((.06, .0, -.06), (.140, -.04, -.03), .020),
            ((-.02, .07, .0), (-.04, .14, .16), .027), ((.04, -.045, -.05), (.085, -.105, -.005), .015), ((.0, -.05, .01), (.005, -.095, .07), .014), ((.05, .06, -.04), (.13, .12, .04), .024)]
    for i, (a, b, r) in enumerate(rows): f.add(shard(CRY + A(*a) - norm(A(*b) - A(*a)) * .02, CRY + A(*b), r, 20 + i, 5 + i % 3), .004)
    return f


def flesh_field():
    f = Field(); claws = []; body(f, claws); head(f); return f, claws


IN_HEAD = lambda V: (lambda q: q[:, 2] + 1.3 - .8 * (q[:, 1] + 1))((V - A(*HO)) @ HR / HS)      # > 0 on the finer head mesh
rng = np.random.default_rng(11)


def wrinkle_lines(f):
    """Crease and vein polylines in world space, authored on the face in head units and cast on to the surface."""
    def face(lines):
        O = []
        for l in lines:
            for s in (1, -1):
                q = spline(np.array(l, float) + rng.normal(0, .008, (len(l), 2)), 3); O.append(np.column_stack([q[:, 0] * s, np.full(len(q), -1.6), q[:, 1]]))
        o = A(*HO) + np.vstack(O) @ HR.T * HS; hit = f.raycast(o, np.tile(HR @ A(0, 1, 0), (len(o), 1)), 30)
        d = HR @ A(0, .0012, 0); side = HR @ A(.0012, 0, 0); vert = HR @ A(0, 0, .0012); g = np.stack([f(hit + e) - f(hit - e) for e in (side, d, vert)], 1); hit[norm(g)[:, 1] > -.45] = 9
        ok = lambda l: l[((l - A(*HO)) @ HR)[:, 1] < .2 * HS]                                       # drop rays that missed the face
        return [l for l in map(ok, np.split(hit, np.cumsum([len(q) for q in O])[:-1])) if len(l) > 3]
    top = lambda x: mouth_z(x) + mouth_h(x); bot = lambda x: mouth_z(x) - mouth_h(x)
    deep = face([[(.03, .40), (.05, .27), (.10, .13)], [(.10, .46), (.13, .33)], [(.22, -.15), (.38, -.25), (.58, -.13)], [(.21, .15), (.36, .235), (.60, .22)], [(.17, -.24), (.33, -.33), (.52, -.50), (.62, -.68)],
                 [(.70, -.10), (.72, -.35), (.66, -.62)], [(0, -.86), (.13, -.88), (.24, -.98)]]
                + [[(0, .48 + i * .10), (.22, .45 + i * .11), (.48, .56 + i * .09)] for i in range(4)])
    fine = face([[(.0, .10 - i * .055), (.09, .115 - i * .06)] for i in range(5)] + [[(.62, .12 + .02 * i), (.74, .24 - .10 * i), (.84, .32 - .17 * i)] for i in range(5)]
                + [[(.26, -.20 - .055 * i), (.40, -.27 - .055 * i), (.60, -.17 - .06 * i)] for i in range(3)] + [[(x, top(x) + .0), (x * 1.04 + .01, top(x) + rng.uniform(.08, .2))] for x in np.linspace(.03, .5, 9) + rng.normal(0, .02, 9)]
                + [[(x, bot(x) - .0), (x * 1.02, bot(x) - .15)] for x in np.linspace(.05, .5, 8) + rng.normal(0, .02, 8)] + [[(.60 + .05 * i, -.28), (.62 + .05 * i, -.5), (.55 + .06 * i, -.78)] for i in range(4)]
                + [[(.15 + .1 * i, .40), (.18 + .1 * i, .53), (.16 + .12 * i, .66)] for i in range(4)])
    for p, x, t, r in JOINTS:
        for o in (-.35, 0, .4): fine.append([p + t * r * o - x * r * .9, p + t * r * o * 1.3, p + t * r * o + x * r * .9])
    for s in (-1, 1):
        for a, b, w in ((SH[s][0], SH[s][1], .97), (LG[s][0], LG[s][1], .98), (SH[s][1], SH[s][2], .95)):
            a, b = A(*a), A(*b); R = axes(b - a)
            for t in (w - .05, w, w + .05):
                n = rng.uniform(0, 6.28); fine.append([a + (b - a) * (t + .012 * np.sin(k)) + (R[:, 0] * np.cos(k) + R[:, 1] * np.sin(k)) * .05 for k in np.linspace(n, n + 4, 8)])
    for z in (.485, .53, .562): deep.append([A(x, -.2, z + .25 * x * x + rng.normal(0, .002)) for x in np.linspace(-.07, .08, 6)])
    veins = []
    for s in (-1, 1):
        for a, b, m in ((SH[s][0], SH[s][1], 4), (SH[s][1], SH[s][2], 8), (LG[s][0], LG[s][1], 4), (LG[s][1], LG[s][2], 6)):
            a, b = A(*a), A(*b); R = axes(b - a)
            for _ in range(m):
                t = np.linspace(rng.uniform(0, .35), rng.uniform(.6, 1.05), 9); k = rng.uniform(0, 6.28) + np.cumsum(rng.normal(0, .28, 9))
                veins.append(a + np.outer(t, b - a) + (np.outer(np.cos(k), R[:, 0]) + np.outer(np.sin(k), R[:, 1])) * .035)
        o, R = ear_frame(s)
        for v0 in np.linspace(-.3, .36, 9):
            u = np.linspace(.2, rng.uniform(1.0, 1.6), 8); v = v0 * (.35 + u * .8) * np.clip(1.7 - u * .7, .4, 1) + np.cumsum(rng.normal(0, .025, 8)); q = np.column_stack([u, v - .15 * u * u, ear_curve(u, v)])
            veins.append(A(*HO) + (o + q @ R.T) @ HR.T * HS)
    veins += face([[(.60, .50), (.66, .62), (.60, .75), (.68, .85)], [(.70, .35), (.76, .48), (.72, .6)]])
    return deep, fine, veins


def build_flesh():
    f, claws = flesh_field(); lo, hi = (-.45, -.42, -.01), (.45, .30, 1.12); global rng
    np.savez(TMP + '/claws.npz', P=np.array([c[0] for c in claws]), R=np.array([c[1] for c in claws]), U=np.array([c[2] for c in claws]))
    deep, fine, veins = wrinkle_lines(f); print('lines', round(time.time() - t0)); g = np.random.default_rng(4); warts = None
    for name, h in (('body', .0014), ('head', .0009)):
        s = f.mesh(lo, hi, h * Q); s = s.keep(IN_HEAD(s.V) > -.02 if name == 'head' else IN_HEAD(s.V) < .02); s.relax(1); V = s.V.copy(); print('meshed', len(V), round(time.time() - t0), flush=True)
        if warts is None:
            warts = np.vstack([g.uniform((-.3, -.3, .1), (.3, .2, .8), (260, 3)), A(*HO) + g.normal(0, 1, (170, 3)) * HS * (1.0, 1.0, .9)]); wr = g.uniform(.0012, .0032, len(warts)); wh = wr * g.uniform(.3, .7, len(warts))
            T = cKDTree(f.mesh(lo, hi, .003).V); warts = T.data[T.query(warts)[1]]
        c1, c2, cid = voronoi(V + noise(V, 30)[:, None] * .004, .0034, 1); vein = s.strokes(veins, .0014, 1, 0)
        d = s.strokes(deep, .0021, -.0030) + s.strokes(fine, .0011, -.0013) + vein * .0011 + s.dabs(warts, wr, wh) * (IN_HEAD(V) * 0 + 1)
        d += .0011 * noise(V, 38, 2) + .00045 * noise(V * (1, 1, .45), 190, 2) + .00035 * sstep(0, .0012, c2 - c1)
        # skin turning to obsidian plates round the left shoulder
        r = np.linalg.norm((V - CRY) * (1, 1, .85), axis=1) + .030 * noise(V, 20, 2); m = sstep(.122, .095, r); far = sstep(.185, .10, r)
        W = V + np.stack([noise(V + 9 * i, 45) for i in range(3)], 1) * .006; a1, a2, aid = voronoi(W, .026, 3); crack = np.exp(-((a2 - a1) / .0013) ** 2) * far
        b1, b2, bid = voronoi(W, .011, 8); tilt = np.random.default_rng(1).normal(0, 1, (aid.max() + 1, 3)); ph = (V * tilt[aid]).sum(1); ph -= np.bincount(aid, ph)[aid] / np.maximum(np.bincount(aid), 1)[aid]
        d = d * (1 - m) + m * (.004 + ph * .28 - .0012 * np.exp(-((b2 - b1) / .0011) ** 2)) - crack * .0032
        s.push(d); N = s.normals(); c0, c1_ = s.cavity(); ao = s.ao(f)
        print('sculpted', round(time.time() - t0), flush=True)
        # ---- painting
        n1, n2, n3 = noise(V, 9, 3), noise(V + 5, 26, 3), noise(V + 9, 120, 2); q = (V - A(*HO)) @ HR / HS; hd = name == 'head'
        col = mix(srgb(104, 112, 86), srgb(66, 82, 74), sstep(-.35, .45, n1)); col = mix(col, srgb(146, 134, 96), .55 * sstep(.05, .7, n2))
        under = sstep(.2, -.8, N[:, 2]) * .4 + (sstep(.09, .03, np.linalg.norm(V[:, None] - np.stack([SH[1][2], SH[-1][2]]).astype(F32) - A(0, -.05, -.02), axis=2).min(1))) * .35; col = mix(col, srgb(150, 132, 104), np.clip(under, 0, .6))
        red = s.dabs(np.array([j[0] for j in JOINTS]), .011, .55)
        if hd:
            red = np.maximum.reduce([red, .45 * np.exp(-(np.linalg.norm(q - A(0, -1.25, -.25), axis=1) / .28) ** 2), .8 * np.exp(-(np.linalg.norm(np.abs(q) * (1, 0, 0) + q * (0, 1, 1) - A(.37, -.75, -.02), axis=1) / .24) ** 2),
                     .38 * np.exp(-(np.abs(q[:, 2] - mouth_z(np.abs(q[:, 0]))) - mouth_h(np.abs(q[:, 0])) - .03).clip(0) ** 2 / .003) * (np.abs(q[:, 0]) < .6) * (q[:, 1] < -.25), .28 * sstep(.95, 1.5, np.abs(q[:, 0]))])
        col = mix(col, srgb(122, 58, 56), np.clip(red * (1 + .5 * n2), 0, .85)); col = mix(col, srgb(58, 74, 84), .55 * vein)
        spots = sstep(.012, .007, voronoi(V + noise(V, 60)[:, None] * .006, .026, 6)[0] + .004 * noise(V, 200)) * sstep(.0, .5, N[:, 2] + .3 + n1); col = mix(col, srgb(44, 46, 38), .6 * spots)
        col = col * (1 + .28 * n3)[:, None] * (.55 + .45 * sstep(0, .25, V[:, 2]))[:, None]                                        # grime towards the feet
        cav = np.clip(-c0 * 1.1, 0, 1) * .75 + np.clip(-c1_, 0, 1) * .5; col = mix(col, col * srgb(120, 70, 62) * 1.2, np.clip(cav, 0, .95)); col = mix(col, col * 1.45 + .01, np.clip(c0, 0, 1) * .5)
        rough = .52 + .12 * n2 + .22 * np.clip(cav, 0, 1) - .10 * np.clip(c0, 0, 1); emi = np.zeros((len(V), 3))
        if hd:
            mouth = (np.abs(q[:, 2] - mouth_z(np.abs(q[:, 0]))) < mouth_h(np.abs(q[:, 0])) + .06) & (q[:, 1] > -.86 + .8 * q[:, 0] ** 2) & (np.abs(q[:, 0]) < .5) & (q[:, 1] < .3)
            col[mouth] = srgb(96, 34, 36) * (1 + .3 * n2[mouth])[:, None]; rough[mouth] = .22; rough -= .12 * np.exp(-(np.linalg.norm(q - A(0, -1.25, -.25), axis=1) / .3) ** 2)
            thin = sstep(1.0, 1.5, np.abs(q[:, 0])) * sstep(-.2, .3, q[:, 2]); emi += (thin * (.6 + .6 * n2) * (1 - .75 * vein))[:, None] * srgb(190, 62, 34) * .05
        ob = srgb(20, 22, 27) * (1 + .8 * n2 + .5 * np.clip(c0, 0, 1) * 3)[:, None]; col = mix(col, np.clip(ob, .002, 1), m); rough = rough * (1 - m) + m * (.24 + .15 * n2 + .2 * np.clip(c0, 0, 1))
        live = np.clip(crack * 1.3 - .25, 0, 1) * sstep(-.2, .45, noise(V, 16, 2)); emi += (live ** 1.5)[:, None] * srgb(50, 200, 255) * 2.6
        col = mix(col, srgb(24, 40, 46), .6 * far * (1 - m)); save_part(f'{TMP}/{name}.npz', s, col, np.column_stack([ao, np.clip(rough, .12, 1), m * 0]), emi)
        print(name, len(V))


def simple(s, field, base, alt, dirt, rough, metal=0, wear=None, grain=(1, 1, 1), sc=30):
    """Paint for hard parts: two-tone noise, dirty creases, worn edges."""
    n, m = noise(s.V * grain, sc, 3), noise(s.V + 3, sc * 4, 2); c0, c1 = s.cavity((.0015, .005)); ao = s.ao(field, .025); e = np.clip(c0 * 1.5 + .5 * m * (c0 > .1), 0, 1); cav = np.clip(-c0 - c1 * .6, 0, 1)
    col = mix(mix(srgb(*base), srgb(*alt), sstep(-.3, .5, n)), srgb(*dirt), np.clip(cav + (1 - ao) * .7, 0, 1) * .9) * (1 + .25 * m)[:, None]; r = rough + .15 * m + .2 * cav; mt = np.full(len(n), float(metal))
    if wear: col = mix(col, srgb(*wear), e); r = r - .25 * e
    if metal: mt = metal * (1 - .8 * np.clip(cav, 0, 1))
    return np.clip(col, 0, 1), np.column_stack([ao, np.clip(r, .1, 1), mt])


def bits(name, f, lo, hi, h, *a, **k):
    s = f.mesh(lo, hi, h * Q); s.relax(1); save_part(f'{TMP}/{name}.npz', s, *simple(s, f, *a, **k)); print(name, len(s.V)); return s


def build_small():
    """Eyes, teeth, claws."""
    out = []
    for side in (1, -1):
        c = A(*HO) + HR @ A(EYE[0] * side, EYE[1], EYE[2]) * HS; gaze = euler(z=-6 - 5 * side, x=-4); s, q = revolve(c, HR @ gaze, ER * HS * .985)
        r = np.hypot(q[:, 0], q[:, 2]); a = np.arctan2(q[:, 2], q[:, 0]); front = q[:, 1] < 0; s.V += (s.V - c) * (.10 * np.clip(1 - (r / .62) ** 2, 0, 1) * front)[:, None]
        iris = sstep(.60, .54, r) * front; slit = sstep(.012, -.012, np.abs(q[:, 0]) - .085 * np.sqrt(np.clip(1 - (q[:, 2] / .50) ** 2, 0, 1))) * iris; ray = .55 + .45 * noise(np.column_stack([np.cos(a) * 3, np.sin(a) * 3, r * 1.2]), 3, 2)
        col = mix(np.tile(srgb(150, 132, 92), (len(r), 1)), srgb(110, 30, 24), np.clip(.9 * noise(np.column_stack([np.cos(a) * 6, np.sin(a) * 6, r]), 2, 2) + sstep(.6, 1, r) * .5, 0, 1)); col = mix(col, srgb(16, 60, 74), iris) * (1 - slit)[:, None] * (1 - .7 * np.exp(-((r - .6) / .05) ** 2))[:, None]
        e = (iris * (1 - slit) * np.clip(ray, 0, 1.4) * (.35 + 1.3 * np.exp(-((r - .22) / .16) ** 2)))[:, None] * srgb(60, 205, 255) * 1.7; out.append((s, col, np.tile([1, .06, 0], (len(r), 1)), e))
    n = len(out[0][0].V); save_part(TMP + '/eyes.npz', Sculpt(np.vstack([o[0].V for o in out]), np.vstack([out[0][0].F, out[1][0].F + n])), *[np.vstack([o[i] for o in out]) for i in (1, 2, 3)])
    f = Field().frame(HO, HR, HS); g = np.random.default_rng(8)
    for up, xs in ((1, [-.45, -.36, -.26, -.17, -.07, .03, .13, .23, .33, .43]), (-1, [-.47, -.39, -.30, -.19, -.09, .10, .19, .29, .38, .47])):
        for x in xs:
            if (up, x) == (-1, -.09): continue                                                                                   # a missing tooth
            big = np.exp(-((abs(x) - (.30 if up < 0 else .25)) / .055) ** 2); L = (.13 + .13 * big if up > 0 else .14 + .20 * big) * g.uniform(.85, 1.1); r = .042 + .016 * big
            y = -.86 + .80 * x * x + (.055 if up > 0 else .015); z = mouth_z(x) + up * (mouth_h(x) + .05); j = g.normal(0, .014, 3); d = -up
            f.add(tube([(x, y + .04, z), (x + j[0], y - .01, z + d * L * .5), (x * (1 - .06 * d) + j[1], y + (.035 if up > 0 else -.015), z + d * L)], [r, r * .85, .008], squash=((0, 1, 0), .8)), .012)
    c = A(*HO); s = bits('teeth', f, c - .13, c + .1, .0006, (214, 196, 150), (176, 146, 96), (70, 44, 30), .28, sc=60)
    f = Field(); z = np.load(TMP + '/claws.npz')
    for P, R, U in zip(z['P'], z['R'], z['U']): f.add(tube(P, R, 5, squash=(U, .75)), .0005)
    bits('claws', f, (-.42, -.42, -.02), (.42, .1, .7), .0009, (62, 54, 44), (28, 25, 24), (18, 14, 12), .32, wear=(140, 124, 96), sc=80)
    f = crystal_field(); s = f.mesh((.05, -.20, .62), (.42, .16, 1.08), .0011 * Q); V = s.V.copy(); a1, a2, i = voronoi(V + noise(V, 40)[:, None] * .008, .021, 2, (1, 1, .6)); crack = np.exp(-((a2 - a1) / .0009) ** 2) * sstep(-.15, .25, noise(V, 28, 2))
    s.push(noise(V, 45, 2) * .0016 - crack * .0022 - .0012 * np.abs(noise(V * (1, 1, .5), 110, 2))); c0, c1 = s.cavity((.0015, .004)); n = noise(V, 50, 3); r = np.linalg.norm(V - CRY, axis=1)
    col = np.clip(srgb(18, 21, 27) * (1 + 1.0 * n)[:, None], .001, 1); col = mix(col, srgb(92, 122, 138), np.clip(c0 * 1.3, 0, 1) * .8)
    e = ((np.clip(crack * 1.3 - .2, 0, 1) ** 1.5) * 2.6 + .015 * sstep(.085, .03, r))[:, None] * srgb(70, 215, 255); save_part(TMP + '/crystal.npz', s, col, np.column_stack([s.ao(f), .16 + .2 * np.clip(n, 0, 1) + .2 * np.clip(c0, 0, 1), n * 0]), e); print('crystal', len(V))


def cloth_paint(s, field, base, alt, sc=22):
    c, o = simple(s, field, base, alt, (12, 11, 10), .88, sc=sc); st = sstep(.15, .6, noise(s.V + 7, 14, 3)); c = mix(c, c * .45, st); return c * (.6 + .4 * sstep(.1, .5, s.V[:, 2]))[:, None], o


def build_cloth():
    """Rag hood and cowl (sculpted), cape and loincloth (cloth simulation), bandages."""
    f = Field(); body_f, _ = flesh_field()
    hem = lambda a, b: 1 + .05 * np.sin(3 * a + b) + .03 * np.sin(7 * a + 2 * b); f.frame()
    a = np.linspace(0, 2 * np.pi, 22, endpoint=False)
    for i, (rx, ry, dz, r) in enumerate([(.082, .090, .012, .019), (.098, .104, -.008, .021), (.112, .112, -.030, .020), (.122, .116, -.052, .016)]):
        q = np.column_stack([rx * hem(a, i) * np.cos(a), -.052 + ry * hem(a, i + 2) * np.sin(a), .782 + dz + .042 * np.sin(a) + .010 * np.sin(2 * a + i * 2)]); f.add(tube(q, r * (1 + .25 * np.sin(3 * a + i * 1.7)), 3, True, ((0, .35, 1), .75)), .012)
    s = f.mesh((-.32, -.42, .60), (.32, .16, .95), .0011 * Q); s.relax(2); V = s.V.copy(); an = np.arctan2(V[:, 0], -.05 - V[:, 1])
    s.push(.0022 * np.sin(V[:, 2] * 330 + an * 5 + 6 * noise(V, 18, 2)) * sstep(.84, .80, V[:, 2]) + .0016 * noise(V * (1, 1, 1.6), 60, 3)); save_part(TMP + '/hood.npz', s, *cloth_paint(s, f, (118, 88, 68), (86, 68, 58))); print('hood', len(s.V))

    def sheet(P, hole):
        n, m = P.shape[:2]; i = np.arange(n * m).reshape(n, m); Fq = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1); Fq = Fq[~hole].reshape(-1, 4)
        u, j = np.unique(Fq, return_inverse=True); return P.reshape(-1, 3)[u], j.reshape(-1, 4), np.flatnonzero(u < m)
    g = np.random.default_rng(2)
    def torn(n, m, base, amp):                                                                # ragged hem: each column is cut at its own length, with a few long tears
        L = base + amp * np.convolve(g.normal(0, 1, m + 8), np.ones(4) / 2, 'same')[4:-4]; L = np.where(g.random(m) < .13, L * g.uniform(.45, .8, m), L); return np.arange(n)[:, None] > L * n
    r = np.linspace(.105, .41, 44)[:, None]; an = np.linspace(np.radians(62), np.radians(335), 150)[None]                                     # angle 0 = his left, where the crystal broke through
    cx = np.stack([r * np.cos(an), -.045 + r * np.sin(an) * .95, .795 + .045 * np.sin(an) + .050 * sstep(.1, .19, r) - .1 * (r - .19).clip(0) + .012 * np.sin(an * 11) * (r - .1) / .2], -1)
    cut = torn(43, 149, .82, .05); front = np.exp(-((np.degrees(an[0, :-1]) - 270) / 45) ** 2); cut |= np.arange(43)[:, None] > 43 * (1 - .38 * front)
    sheets = [sheet(cx, cut)]
    # hood: arches from neck to neck, swept from the brim to a sewn, drooping back seam; the ears come through slits
    v = np.linspace(0, 1, 70)[:, None]; u = np.linspace(-1, 1, 120)[None]; th = u * 2.45; wx = 1.17 * (1 - v ** 5) + .02; top = 1.28 + .12 * np.sin(v * 3) - .75 * v ** 4; y = -.80 + 2.25 * v - .25 * np.abs(u) ** 3 * (1 - v)
    Hx = wx * np.sin(th) * (1 - .25 * sstep(.75, 1, np.abs(u))); Hz = .12 + np.where(np.cos(th) > 0, (top - .12) * np.cos(th), 1.32 * np.cos(th)); HP = np.stack([Hx, y + 0 * u + .06 * np.sin(u * 9) * (1 - v), Hz], -1)
    hq = (HP[:-1, :-1] + HP[1:, 1:]) / 2; slit = np.zeros((69, 119), bool)
    for sd in (1, -1): o, R = ear_frame(sd); e = (hq - o) @ R; slit |= (np.hypot(e[..., 1] / .60, e[..., 2] / .40) < 1) & (e[..., 0] > -.2)
    fray = np.arange(69)[:, None] < np.where(g.random(119) < .1, 5, 1.2 + g.random(119) * 1.6)[None]; hv, hf, _ = sheet((A(*HO) + HP @ HR.T * HS).astype(F32), slit | fray); hu = np.linalg.norm(hv[:, None] - np.stack([(A(*HO) + HP[:, i] @ HR.T * HS) for i in (0, -1)]).reshape(1, -1, 3), axis=2).min(1)
    sheets.append((hv, hf, np.flatnonzero(hu < 1e-5)))
    for yy, z0, L, wd in ((-1, .462, .31, .105), (1, .466, .27, .105)):
        x = np.linspace(-1, 1, 46); hit = body_f.raycast(np.column_stack([x * wd * .8 + .012, np.full(46, yy * .3 + .08), np.full(46, z0)]), np.tile(A(0, -yy, 0), (46, 1))); t = np.linspace(0, 1, 56)[:, None]
        P = np.stack([.012 + (hit[None, :, 0] - .012) * (1.05 + .25 * t), hit[None, :, 1] + yy * (.016 + .05 * t + .004 * np.sin(x * 17)), np.repeat(z0 - t * L, 46, 1)], -1); sheets.append(sheet(P, torn(55, 45, .84, .06)))
    col = body_f.mesh((-.45, -.42, -.01), (.45, .30, 1.0), .004); s = drape(sheets, col); V = s.V.copy(); s.push(.0009 * noise(V, 70, 3))
    f2 = body_f; save_part(TMP + '/drapes.npz', s, *cloth_paint(s, f2, (116, 84, 64), (82, 64, 55))); print('drapes', len(s.V))

    f = Field()
    for a, b, t0_, t1, r in ((SH[1][1], SH[1][2], .42, .92, .05), (LG[-1][1], LG[-1][2], .30, .86, .06), (LG[1][1], LG[1][2], .45, .88, .06), (SH[-1][1], SH[-1][2], .55, .93, .05)):
        a, b = A(*a), A(*b); R = axes(b - a); L = np.linalg.norm(b - a)
        def wrap(p, a=a, b=b, R=R, L=L, t0_=t0_, t1=t1, r=r):
            sh = p.shape[:-1]; P = p.reshape(-1, 3); q = (P - a) @ R; an = np.arctan2(q[:, 1], q[:, 0]); d = np.linalg.norm(q[:, :2], axis=1); n = noise(P, 40, 2); near = d < r + .03; o = np.full(len(P), 9., F32); o[near] = body_f(P[near]) if near.any() else 0
            k = q[:, 2] / .017 + an / 6.283 + .25 * np.sin(an * 2 + 1) + .25 * n; saw = k - np.floor(k); o = np.abs(o - .0022 - .0036 * saw ** 1.5) - .0017
            return np.where(near, np.maximum.reduce([o * .6, (t0_ * L + .008 * n - q[:, 2]), (q[:, 2] - t1 * L - .008 * n)]), np.maximum(d - r, 0)).reshape(sh)
        f.add(wrap, .0005)
    s = f.mesh((-.42, -.42, 0), (.42, .25, .72), .0012 * Q); s.relax(1); V = s.V.copy(); s.push(.0007 * noise(V, 150, 2)); save_part(TMP + '/wraps.npz', s, *cloth_paint(s, f, (112, 96, 74), (80, 66, 52), 35)); print('wraps', len(s.V))


def frame_at(field, o, d):
    """Surface point and frame (columns: right, up, normal) hit by a ray."""
    p = field.raycast(o, d)[0]; e = np.eye(3) * .004; n = norm(field(p + e) - field(p - e)); R = axes(n, (0, 0, 1)); return p, R


def buckle(f, p, R, w, h, r):
    x = np.array([-w, w, w, -w]); y = np.array([-h, -h, h, h]); c = np.vstack([[a * .82, b] for a, b in zip(x, y)] + [[a, b * .7] for a, b in zip(x, y)])[[0, 1, 5, 6, 2, 3, 7, 4]]
    P = p + R[:, 2] * .004 + c[:, :1] * R[:, 0] + c[:, 1:] * R[:, 1]; f.add(tube(P, r, 2, True, (R[:, 2], .7)), .002)
    f.add(tube([p + R[:, 1] * -h + R[:, 2] * .004, p + R[:, 1] * h + R[:, 2] * .004], r * .8), .002); f.add(tube([p + R[:, 2] * .005, p + R[:, 0] * w * .6 + R[:, 2] * .0085, p + R[:, 0] * w * 1.1 + R[:, 2] * .006], [r * .7, r * .6, r * .35]), .002)


HUP = HAFT; HOUT = norm(A(-1, -.35, 0) - HAFT * (A(-1, -.35, 0) @ HAFT)); HTOP = GRIP + HAFT * .345; HANG = HTOP + HUP * .085 + HOUT * .085; LAMP = HANG - A(0, 0, .100)


def build_gear():
    """Belts, rope, stolen buckles, pouch and Wickhook."""
    bf, _ = flesh_field(); leather, metal, rope = Field(), Field(), Field()
    def strap(o, n, w, ax, r):
        o, n, ax = A(*o), norm(A(*n)), A(*ax)
        def g(p):
            sh = p.shape[:-1]; P = p.reshape(-1, 3); h = (P - o) @ n; c = np.linalg.norm((P - ax) - np.outer((P - ax) @ n, n), axis=1) - r; near = (np.abs(h) < w + .04) & (c < .03); d = np.maximum(np.maximum(np.abs(h) - w, c), .01); 
            if near.any(): d[near] = np.maximum.reduce([(np.abs(bf(P[near]) - .0062) - .0022) * .8, np.abs(h[near]) - w - .0012 * noise(P[near], 60), c[near]])
            return d.reshape(sh)
        return g
    leather.add(strap((0, 0, .492), (.10, .12, 1), .0125, (.01, .075, .5), .135), .001)
    nb = norm(A(.72, .10, .69)); leather.add(strap((.0, 0, .625), nb, .0095, (0, .03, .63), .175), .001)
    for a in (-1.95, -1.25, -.2): p, R = frame_at(bf, A(.01, .075, .492 - .06 * np.cos(a) * .1) + A(np.cos(a), np.sin(a), 0) * .2, (-np.cos(a), -np.sin(a), 0)); p = p + R[:, 2] * .006; buckle(metal, p, R, .019 + .004 * (a < -1.5), .018, .0036)
    for x in (-.045, .055):
        z = .625 - (nb[0] * x + nb[1] * -.05) / nb[2]; p, R = frame_at(bf, (x, -.35, z), (0, 1, 0)); t = norm(np.cross(nb, R[:, 2])); buckle(metal, p + R[:, 2] * .006, np.stack([t, np.cross(R[:, 2], t), R[:, 2]], 1), .016, .015, .0032)
    # pouch on his left hip
    p, R = frame_at(bf, (.3, .02, .455), (-1, .1, 0)); q = p + R[:, 2] * .020; leather.add(ell(q, (.034, .038, .021), R), .001); leather.add(ell(q + R[:, 1] * .014 + R[:, 2] * .005, (.037, .026, .021), R), .003); leather.sub(tube([q + R[:, 1] * -.010 + R[:, 0] * a + R[:, 2] * .024 for a in (-.04, 0, .04)], .0022), .003)
    metal.add(ell(q + R[:, 2] * .0255 - R[:, 1] * .006, (.0075, .0075, .004), R), .001)
    # rope belt: three strands, twice round, and a knot with hanging ends
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False); D = np.column_stack([np.cos(a), np.sin(a), a * 0])
    for z0, tl in ((.468, .10), (.482, -.05)):
        O = np.column_stack([.01 + D[:, 0] * .25, .08 + D[:, 1] * .25, z0 + tl * D[:, 0] * .12 + .004 * np.sin(3 * a)]); H = bf.raycast(O, -D); H = H + D * .011
        for k in range(3): w = a * 34 + k * 2.094; rope.add(tube(H + D * (np.cos(w) * .0042)[:, None] + np.outer(np.sin(w) * .0042, A(0, 0, 1)), .0043, 2, True), .0008)
    K, KR = frame_at(bf, (-.045, -.3, .474), (0, 1, 0)); K = K + KR[:, 2] * .016; rope.add(tube([K + KR @ A(*v) for v in ((-.014, -.006, 0), (0, .013, .006), (.014, -.004, 0), (.002, -.012, .008), (-.010, .008, .009))], .0062, 5), .002)
    for sx, L in ((-.012, .125), (.012, .085)):
        t = np.linspace(0, 1, 26); P = K + np.outer(t, KR @ A(sx, 0, 0) * 1.5 + A(0, -.012, -L)) + np.outer(np.sin(t * 5 + sx * 90) * .004, A(1, 0, 0))
        for k in range(3): w = t * L * 330 + k * 2.094; rope.add(tube(P + np.column_stack([np.cos(w), np.sin(w), w * 0]) * .0036, .0038, 2), .0008)
        for k in range(9): v = rng.normal(0, .009, 3) * (1, 1, .3); rope.add(tube([P[-1], P[-1] + v * .6 + A(0, 0, -.012), P[-1] + v + A(0, 0, -.026)], [.0018, .0013, .0006]), .001)
    B = (-.25, -.30, .20), (.25, .25, .80); bits('leather', leather, *B, .0011, (58, 38, 26), (36, 26, 20), (12, 9, 7), .62, wear=(120, 88, 60), sc=45); bits('rope', rope, *B, .0009, (128, 104, 68), (92, 74, 50), (26, 20, 14), .85, sc=60)
    # ear rings
    for sd, u, v in ((1, .62, -.36), (1, .82, -.34), (-1, .55, -.36)):
        o, R = ear_frame(sd); c = A(*HO) + HR @ (o + R @ A(u, v - .15 * u * u, ear_curve(u, v))) * HS; r = .014; t = np.linspace(0, 6.283, 14, endpoint=False); X, Z = HR @ R[:, 2], A(0, 0, 1)
        metal.add(tube(c - Z * r * .8 + np.outer(np.cos(t) * r, Z) + np.outer(np.sin(t) * r, X), .0023, 2, True), .0005)
    # Wickhook
    at = lambda u, o, s=0: HTOP + HUP * u + HOUT * o + np.cross(HUP, HOUT) * s; SD = np.cross(HUP, HOUT); wood = Field()
    wood.add(tube([GRIP + HAFT * t + HOUT * .004 * np.sin(t * 13) for t in np.linspace(-.29, .345, 9)], [.0125, .0118, .0112, .0112, .0115, .012, .0118, .0118, .0125], 4), .001)
    t = np.linspace(0, 1, 90); w = t * 6.283 * 9; P = GRIP + np.outer(t * .15 - .075, HAFT) + (np.outer(np.cos(w), HOUT) + np.outer(np.sin(w), SD)) * .0118; wood.add(tube(P, .0042, 2, squash=(HAFT, 1.9)), .0015)
    metal.add(tube([at(-.075, 0), at(-.03, 0), at(.02, .003), at(.045, .012)], [.0145, .0152, .0165, .012]), .004)
    for u in (-.072, -.028, .010): metal.add(tube([at(u, 0), at(u + .007, 0)], .0178), .002)
    hk = [(.02, .000, .0125), (.062, .020, .0125), (.092, .062, .013), (.094, .112, .0145), (.066, .158, .0150), (.018, .186, .0125), (-.034, .190, .0075), (-.072, .176, .0008)]
    metal.add(tube([at(u, o) for u, o, _ in hk], [r for *_, r in hk], 6, squash=(SD, .42)), .006)
    metal.add(tube([at(.045, .005), at(.060, -.030), at(.050, -.062), at(.022, -.074)], [.010, .009, .006, .0008], 5, squash=(SD, .6)), .006)                                       # back spike
    for j in range(7):                                                                                                                                                                           # chain
        c = HANG - A(0, 0, .0145 * j); X = HOUT if j % 2 else SD; tt = np.linspace(0, 6.283, 10, endpoint=False); metal.add(tube(c + np.outer(np.cos(tt) * .0105, A(0, 0, 1)) + np.outer(np.sin(tt) * .0062, X), .0021, 2, True), .0004)
    C = LAMP + A(0, 0, .010); LM = lambda x, y, z: C + A(x, y, z); ring = np.linspace(0, 6.283, 16, endpoint=False)
    for q in ((.012, .000, .004, .007), (.000, -.018, .009, .031), (-.018, -.0225, .034, .034), (-.100, -.106, .034, .034), (-.106, -.118, .024, .010), (-.118, -.126, .006, .003)): metal.add(frustum(LM(0, 0, q[0]), LM(0, 0, q[1]), q[2], q[3]), .0015)
    for k in range(7): an = k * 6.283 / 7 + .2; metal.add(tube([LM(np.cos(an) * r, np.sin(an) * r, z) for r, z in ((.028, -.020), (.036, -.044), (.036, -.078), (.028, -.102))], .0029, 4), .002)
    for z, r in ((-.044, .0355), (-.078, .0355)): metal.add(tube([LM(np.cos(x) * r, np.sin(x) * r, z) for x in ring], .0024, 2, True), .002)
    s = metal.mesh((-.62, -.50, .35), (.42, .25, 1.12), .0010 * Q); s.relax(1); V = s.V.copy(); s.push(-.0007 * np.abs(noise(V, 75, 2)) - .0009 * sstep(.45, .8, noise(V, 40, 2))); c, o = simple(s, metal, (74, 74, 78), (52, 50, 52), (52, 34, 24), .42, .95, (190, 186, 176), sc=50); hot = np.exp(-(np.linalg.norm(V - LM(0, 0, -.06), axis=1) / .034) ** 2); save_part(TMP + '/metal.npz', s, c, o, hot[:, None] * srgb(255, 90, 20) * .25); print('metal', len(V))
    s = wood.mesh((-.45, -.36, .20), (-.15, -.10, .95), .0009 * Q); s.relax(1); V = s.V.copy(); q = (V - GRIP) @ axes(HAFT); s.push(.0007 * noise(q * (1, 1, .07), 260, 2)); c, o = simple(s, wood, (82, 58, 38), (50, 36, 26), (14, 10, 8), .6, 0, (130, 100, 68), sc=40); wr = np.abs(q[:, 2]) < .078; c[wr] *= srgb(170, 130, 120); save_part(TMP + '/wood.npz', s, c, o); print('wood', len(V))
    f = Field(); 
    for k in range(6): f.add(ell(LM(*(rng.normal(0, .008, 2)), -.090 + k * .008), tuple(rng.uniform(.011, .018, 3) * (1.15 - k * .09))), .004)
    s = f.mesh(C - .06 + A(0, 0, -.06), C + .06, .001 * Q); V = s.V.copy(); a1, a2, _ = voronoi(V, .008); k = np.exp(-((a2 - a1) / .0022) ** 2); s.push(.002 * noise(V, 120, 2) - k * .001); h = np.clip(.18 + k + .5 * noise(V, 90, 2), 0, 1.4); save_part(TMP + '/ember.npz', s, np.tile(srgb(30, 18, 14), (len(V), 1)), np.tile([1, .8, 0], (len(V), 1)), h[:, None] * srgb(255, 104, 28) * 14)


def build_floor():
    """Broken flagstones, only for the renders."""
    n = 700; g = np.linspace(-1.6, 1.6, n); x, y = np.meshgrid(g, g + .5, indexing='ij'); P = np.column_stack([x.ravel(), y.ravel(), x.ravel() * 0]).astype(F32); i = np.arange(n * n).reshape(n, n); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    s = Sculpt(P.copy(), np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]).astype(np.int32)); W = P + np.stack([noise(P, 7), noise(P + 4, 7), P[:, 2]], 1) * .03; W[:, 2] = .1; a1, a2, cid = voronoi(W, .30, 4)
    h = np.random.default_rng(3).uniform(-.012, 0, cid.max() + 1)[cid]; gap = sstep(.030, .004, a2 - a1); s.V[:, 2] = h - .022 * gap + .006 * noise(P, 9, 4) - .007; n1 = noise(P, 5, 4)
    near = np.linalg.norm(P[:, None, :2] - np.array([[-.115, 0], [.23, 0]]), axis=2).min(1); s.V[:, 2] -= (s.V[:, 2] + .002).clip(0) * sstep(.16, .08, near)
    col = mix(srgb(58, 60, 64), srgb(34, 36, 40), sstep(-.3, .4, n1)) * (1 - .75 * gap)[:, None]; save_part(TMP + '/floor.npz', s, col, np.column_stack([gap * 0 + 1, .30 + .35 * sstep(-.4, .3, noise(P, 3, 3)), gap * 0]))


def lookdev(parts):
    """Materials, dungeon light and parts. The lamp and the shard really light the scene."""
    S = reset(); cloth = material('cloth', bump=(('weave', 620, .0004), ('noise', 900, .0003)), spec=.2)
    M = dict(body=material('skin', .28, (('cells', 900, .00022), ('noise', 420, .0004)), coat=.05), eyes=material('eye', coat=1), teeth=material('tooth', .15, coat=.5), claws=material('claw', bump=(('noise', 500, .0002),)), crystal=material('crystal', coat=.4, spec=.7),
             hood=cloth, leather=material('leather', bump=(('cells', 700, .0003),)), rope=material('rope', bump=(('noise', 1200, .0004),), spec=.2), metal=material('metal', aniso=.45, bump=(('noise', 350, .0002),)), wood=material('wood'), floor=material('floor', bump=(('noise', 60, .003),)))
    M.update(head=M['body'], drapes=cloth, wraps=cloth, ember=M['wood'], game=material('game'))
    for p in parts: load_part(f'{TMP}/{p}.npz', M[p], p)
    world((.10, .14, .19), (.012, .012, .015), .55); c = (0, -.05, .65)
    light('AREA', (-1.0, -1.9, 1.9), c, 46, (1, .88, .76), .6); light('AREA', (1.5, 1.3, 1.5), c, 85, (.50, .75, 1), .5); light('AREA', (-1.5, 1.5, 1.7), c, 70, (.62, .80, 1), .5); light('AREA', (1.6, -1.6, .5), c, 9, (.35, .6, .85), 1.2)
    light('POINT', LAMP + A(0, 0, -.045), c, 2.6, (1, .42, .12), .018); light('POINT', CRY + A(.10, -.17, .06), c, .55, (.2, .8, 1), .05); return S


CAMS = {'hero': ((-.85, -2.75, .62), (-.075, -.05, .515), 80, 5, (1080, 1350)), 'face': ((-.34, -1.08, .86), (-.035, -.24, .845), 80, 5, (1080, 1080)), 'back': ((1.5, 2.3, .95), (-.03, 0, .53), 72, None, (1080, 1350)), 'arm': ((.75, -1.1, .85), (.2, -.05, .66), 70, None, (1080, 1080)), 'hand': ((-.62, -1.1, .72), (-.30, -.25, .56), 105, None, (1080, 1080))}
PARTS = 'body,head,eyes,teeth,claws,crystal,hood,drapes,wraps,leather,rope,metal,wood,ember'


if __name__ == '__main__':
    os.makedirs(TMP, exist_ok=True); cmd = sys.argv[1]; t0 = time.time()
    if cmd == 'build':
        for p in sys.argv[2].split(','): globals()['build_' + p](); print(p, round(time.time() - t0, 1), 's')
    if cmd == 'clay':
        reset(); m = material('clay', clay=True)
        for p in (sys.argv[3] if sys.argv[3] != 'all' else PARTS).split(','): load_part(f'{TMP}/{p}.npz', m, p)
        world((.5, .55, .6), (.12, .11, .1), .5); light('AREA', (-1.2, -1.6, 1.9), (0, 0, .6), 45, (1, .95, .9), .5); light('AREA', (1.3, 1.0, 1.5), (0, 0, .7), 60, (.7, .85, 1), .5)
        H = np.asarray(HO)
        cam = {'body': ((-.75, -2.7, .75), (-.03, -.05, .54), 75), 'back': ((1.5, 2.2, 1.0), (0, 0, .54), 75), 'side': ((-2.8, -.3, .7), (0, -.05, .54), 75), 'face': ((-.33, -1.0, .90), tuple(H + (0, -.03, -.0)), 62), 'hands': ((-.2, -1.2, .7), (0, -.15, .5), 60)}[sys.argv[2]]
        camera(*cam); render(f'{TMP}/clay_{sys.argv[2]}.png', *((600, 600) if sys.argv[2] == 'face' else (520, 640)), 20); print(round(time.time() - t0, 1), 's')
    if cmd == 'render':
        view, scale, spp = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); lookdev((PARTS + ',floor').split(',')); loc, tgt, lens, fs, (w, h) = CAMS[view]; camera(loc, tgt, lens, fs)
        render(f'{TMP}/r_{view}.png', int(w * scale), int(h * scale), spp); grade(f'{TMP}/r_{view}.png', f'{TMP}/{view}.png', fog=.6 if view in ('hero', 'back') else 0); print(round(time.time() - t0, 1), 's')
