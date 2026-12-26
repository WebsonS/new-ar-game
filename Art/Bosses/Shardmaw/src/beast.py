"""Obsidian Shardmaw, high poly. python beast.py [coarseness] part ...   (Z up, faces -Y, feet on z=0)"""
import sys
from kit import *

# ---------------------------------------------------------------- head frame
HO, HS, HR = V(0, -1.34, 1.60), 1.40, rotx(10)                 # local = ((P-HO) @ HR) / HS ; +pitch looks down
JAW_O, JAW_A = V(0, .17, -.10), 20                             # hinge (head local) and opening
to_head = lambda P: F(((P - HO) @ HR) / HS)
from_head = lambda q: np.asarray(q) @ HR.T * HS + HO
to_jaw = lambda q: F((q - JAW_O) @ rotx(JAW_A) + JAW_O)
from_jaw = lambda q: (np.asarray(q) - JAW_O) @ rotx(JAW_A).T + JAW_O
mir = lambda P: np.concatenate([np.abs(P[:, :1]), P[:, 1:]], 1)


# ---------------------------------------------------------------- body masses
FING = [(-.62, .30), (-.20, .36), (.22, .35), (.66, .28)]      # finger yaw and reach


def digits(palm, reach=1., th=1.):
    """(finger tubes, claw tubes) for a planted paw; palm = x,y,z of the wrist side"""
    fi, cl = [], []
    for a, r in FING:
        d = V(np.sin(a), -np.cos(a), 0)
        r *= reach
        p = V(*palm) + V(np.sin(a) * .10, 0, 0) * th
        k = p + d * r * .45
        t = p + d * r * .88
        fi.append([(*(p + (0, 0, .02)), .085 * th), (*(k + (0, 0, .055 * th)), .078 * th), (*(t + (0, 0, -palm[2] + .054 * th)), .060 * th)])
        o = lambda s, z, q: (*((p + d * r * s)[:2]), z * th, q * th)
        cl.append([o(.80, .085, .050), o(1.03, .118, .044), o(1.24, .085, .026), o(1.36, .003, .006)])
    return fi, cl


FP, HP = (.98, -.93, .115), (.74, .84, .10)
FF, FC = digits(FP)
HF, HC = digits(HP, .85, .85)


def rell(P, c, r, ax, deg):
    a = np.radians(deg)
    i, j = [(1, 2), (0, 2), (0, 1)]['xyz'.index(ax)] if False else {'x': (1, 2), 'y': (2, 0), 'z': (0, 1)}[ax]
    R = np.eye(3)
    R[i, i] = R[j, j] = np.cos(a)
    R[i, j], R[j, i] = -np.sin(a), np.sin(a)
    return ell(F((P - F(c)) @ R), (0, 0, 0), r)


TAIL = [(0, 1.35, 1.12, .36), (.06, 1.85, .88, .28), (.38, 2.30, .52, .21), (.95, 2.50, .27, .165), (1.50, 2.25, .165, .125), (1.72, 1.72, .115, .085), (1.55, 1.30, .075, .045)]


def limbs(P):
    q = mir(P)
    # fore
    d = smin(ell(q, (.86, -.42, 1.50), (.35, .42, .46)), tube(q, [(.80, -.42, 1.50, .28), (1.00, -.20, 1.16, .23), (1.09, -.06, .90, .185)])[0], .12)
    d = smin(d, tube(q, [(.96, -.02, 1.35, .13), (1.10, .06, 1.08, .15), (1.12, .02, .90, .10)])[0], .06)            # triceps
    d = smin(d, tube(q, [(1.09, -.06, .92, .17), (1.09, -.28, .72, .245), (1.04, -.52, .48, .225), (.99, -.74, .24, .155)])[0], .06)
    d = smin(d, tube(q, [(1.17, -.10, .92, .10), (1.23, -.34, .70, .13), (1.14, -.62, .38, .08)])[0], .04)            # extensor
    d = smin(d, ell(q, (.98, -.88, .125), (.215, .235, .135)), .07)
    d = smin(d, tubes(q, FF, .03), .035)
    # hind
    h = smin(rell(q, (.56, .92, 1.00), (.27, .50, .40), 'x', 48), tube(q, [(.66, .66, .72, .21), (.71, .98, .47, .165), (.72, 1.20, .33, .105)])[0], .08)
    h = smin(h, tube(q, [(.72, 1.20, .33, .105), (.73, 1.04, .20, .115), (.74, .86, .12, .13)])[0], .05)
    h = smin(h, tubes(q, HF, .03), .03)
    return np.minimum(d, h)


def trunk(P):
    q = mir(P)
    d = ell(q, (0, -.12, 1.28), (.62, .92, .60))                                       # rib cage
    d = smin(d, ell(q, (0, -.22, 1.62), (.52, .62, .53)), .25)                         # hump
    d = smin(d, rell(q, (.50, -.22, 1.68), (.28, .52, .36), 'y', -25), .10)            # shoulder blades
    d = smin(d, ell(q, (.26, -.62, 1.20), (.34, .33, .44)), .16)                       # breast
    d = smin(d, ell(q, (0, .62, 1.10), (.45, .72, .43)), .20)                          # belly
    d = smin(d, rell(q, (.24, 1.12, 1.16), (.36, .50, .38), 'x', 10), .16)             # croup
    d = smin(d, tube(P, [(0, -.40, 1.62, .44), (0, -.80, 1.62, .39), (0, -1.10, 1.62, .30)])[0], .16)
    d = smin(d, tube(q, [(.55, -.35, 1.80, .20), (.36, -.70, 1.80, .19), (.20, -1.02, 1.78, .13)])[0], .06)           # neck cords
    return smin(d, tube(P, TAIL, n=40)[0], .12)


def flesh(P):
    return smin(trunk(P), limbs(P), .13)


# ---------------------------------------------------------------- skull
#        y      ridge        brow edge     cheek          lip            palate
SKULL = [(-.68, (0, -.066), (.026, -.078), (.044, -.105), (.038, -.130), (0, -.122)),
         (-.61, (0, -.020), (.046, -.040), (.074, -.088), (.064, -.128), (0, -.108)),
         (-.46, (0, .035), (.062, .000), (.105, -.070), (.090, -.135), (0, -.100)),
         (-.27, (0, .095), (.082, .045), (.140, -.060), (.128, -.135), (0, -.095)),
         (-.12, (0, .165), (.160, .120), (.225, -.030), (.185, -.140), (0, -.090)),
         (.05, (0, .225), (.225, .165), (.285, -.005), (.215, -.135), (0, -.090)),
         (.22, (0, .250), (.225, .180), (.275, .010), (.200, -.130), (0, -.120)),
         (.42, (0, .210), (.150, .150), (.180, .000), (.120, -.110), (0, -.120))]
JAW = [(-.635, (0, -.165), (.024, -.158), (.034, -.180), (.022, -.205), (0, -.212)),
       (-.56, (0, -.150), (.040, -.142), (.052, -.180), (.030, -.225), (0, -.240)),
       (-.38, (0, -.145), (.078, -.138), (.094, -.180), (.055, -.235), (0, -.250)),
       (-.15, (0, -.145), (.130, -.135), (.150, -.185), (.095, -.250), (0, -.265)),
       (.05, (0, -.135), (.180, -.120), (.205, -.170), (.130, -.250), (0, -.265)),
       (.22, (0, -.110), (.185, -.070), (.200, -.130), (.130, -.200), (0, -.210))]
EYE = V(.150, -.165, .058)
HORN = [(.165, .20, .15, .105), (.31, .30, .27, .098), (.44, .46, .40, .078), (.53, .68, .56, .052), (.53, .92, .74, .010)]
HORN2 = [(.235, .20, .06, .070), (.40, .31, .09, .058), (.54, .46, .15, .036), (.62, .64, .24, .006)]


def horn(q, pts, n=5, seed=0):
    d, t, a, r = tube(q, pts, ref=(0, 1, 0), n=28)
    return d + r * (.16 * np.abs(np.sin(a * n / 2 + 2.5 * t)) - .05) - r * .10 * np.maximum(np.sin(t * 34 + a), 0) ** 3 * (1 - t)


def skull0(q):
    """bare skull: loft, brow shelf, sockets, nostrils"""
    m = mir(q)
    d = smin(ploft(m, SKULL), tube(q, [(0, .20, .02, .19), (0, .42, .02, .20)])[0], .08)
    d = smin(d, tube(m, [(.075, -.30, .055, .022), (.150, -.165, .118, .036), (.235, -.02, .165, .040)])[0], .03)      # brow
    d = smin(d, tube(m, [(.120, -.30, -.045, .022), (.205, -.13, -.030, .034), (.270, .02, .010, .040)])[0], .03)     # cheekbone
    d = smax(d, -tube(m, SOCKET)[0], .012)
    d = smin(d, tube(m, [(.034, -.675, -.062, .008), (.056, -.630, -.044, .014), (.074, -.56, -.034, .008)])[0], .035)  # nostril rim
    return smax(d, -tube(m, [(.026, -.720, -.090, .010), (.044, -.670, -.072, .015), (.066, -.60, -.050, .005)])[0], .005)


SOCKET = [(.098, -.262, .010, .018), (.150, -.190, .042, .036), (.218, -.110, .078, .026)]
LID = [(.098, -.268, .020, .004), (.142, -.206, .043, .0185), (.208, -.140, .080, .005)]


def gaze(m):
    """opening in front of each eye, swept toward the viewer so that no scale covers it"""
    a = F([(.100, -.258, .018, .010), (.142, -.200, .043, .0205), (.212, -.128, .083, .008)])
    d = None
    for t in np.linspace(0, .16, 5):
        e = tube(m, a + F((.18 * t, -.95 * t, .10 * t, .05 * t)))[0]
        d = e if d is None else smin(d, e, .02)
    return d


# hand laid head scales, right side: position, tip direction, outward normal, half width, length, half thickness
SC = [((.070, -.40, .020), (.30, .9, .15), (.55, -.35, .80), .050, .130, .018),
      ((.095, -.29, .070), (.42, .85, .36), (.45, -.45, .80), .055, .150, .022),
      ((.140, -.20, .128), (.58, .75, .46), (.35, -.60, .75), .062, .235, .030),        # brow blade
      ((.215, -.04, .180), (.55, .70, .50), (.35, -.60, .70), .080, .240, .030),
      ((.105, -.43, -.055), (.32, .9, .10), (.85, -.40, .25), .042, .140, .018),
      ((.140, -.28, -.060), (.50, .85, .10), (.80, -.50, .15), .050, .165, .020),
      ((.215, -.12, -.035), (.62, .75, .12), (.70, -.65, .20), .060, .210, .026),
      ((.255, .00, -.075), (.82, .55, -.10), (.40, -.85, .10), .065, .235, .028),       # cheek blades
      ((.275, .03, .015), (.88, .45, .16), (.25, -.85, .35), .070, .290, .030),
      ((.265, .07, .100), (.78, .50, .42), (.20, -.80, .50), .070, .280, .030),
      ((.090, .13, .235), (.22, .70, .68), (.10, -.75, .65), .070, .250, .030),         # crown
      ((.100, -.10, .165), (.25, .85, .38), (.35, -.50, .80), .060, .190, .024),
      ((.110, .02, .215), (.25, .80, .50), (.25, -.60, .80), .065, .210, .026)]
RIDGE = [(-.60, .040, .105), (-.52, .046, .130), (-.42, .052, .150), (-.31, .058, .170), (-.19, .066, .200), (-.06, .074, .230), (.08, .080, .270), (.20, .085, .330)]


def head_plates():
    rng = np.random.default_rng(3)
    C, R, D = [], [], []

    def add(p, f, n, w, l, t, keel=.9):
        C.append(p); R.append(frame(V(*n)[None], V(*f)[None], [.05])[0])
        D.append((w, l, t, .35, rng.normal(0, .10), rng.uniform(.82, 1.05), keel))
    for s in (1, -1):
        for p, f, n, w, l, t in SC:
            j = lambda v, a: V(v[0] * s, *v[1:]) + rng.normal(0, a, 3)
            add(j(p, .006), j(f, .05), j(n, .05), w * rng.uniform(.9, 1.1), l * rng.uniform(.88, 1.12), t)
    ys, zs = [r[0] for r in SKULL], [r[1][1] for r in SKULL]
    for y, w, l in RIDGE:
        up = max(0, y + .15) * 2.2
        add((0, y, np.interp(y, ys, zs) - .004), (rng.normal(0, .02), 1, .28 + up), (0, -.35 - up, 1), w, l, w * .50, 1.5)
    big = tuple(map(F, (C, R, D)))

    def size(p):
        m = np.abs(p) * (1, 0, 0) + p * (0, 1, 1)
        s = np.interp(p[:, 1], [-.50, -.49, -.1, .2], [0, .066, .085, .110])
        s[tube(F(m), SOCKET)[0] < .022] = 0
        s[np.linalg.norm(m - (.05, -.61, -.05), axis=1) < .035] = 0
        s[(p[:, 2] < -.105) & (p[:, 1] < .1)] = 0
        return s
    flow = lambda p: np.stack([np.sign(p[:, 0]) * .45, np.full(len(p), .85), .25 + 0 * p[:, 0]], 1)
    small = grow(skull0, (-.4, -.75, -.3), (.4, .62, .4), size, flow, 5, .72, .014, .11, .13)
    return join(big), join(small)


def head_f():
    big, small = head_plates()
    base = lambda q: np.minimum(np.minimum(skull0(q), small(q)), big(q))
    sc = Cracks(base, [((-.085, .03, .26), (-.25, -.80, -.4), .30, .0060), ((-.190, -.17, .0), (.12, -.7, -.7), .26, .0060)], 4, .006, .16, .006)

    def f(P):
        q = to_head(P)
        w = warp(q, .005, 16)
        m = mir(q)
        eye = -gaze(m)
        nos = -tube(m, [(.026, -.730, -.090, .009), (.044, -.670, -.072, .0135), (.066, -.605, -.050, .004)])[0]
        d = smin(skull0(w), small(w), .004)
        d = smax(smin(d, big(w), .004), eye, .006)
        d = smax(d, nos, .004)
        d = smax(d, -box(q, (0, -.2, -.20), (.5, .53, .055)) - .0, .01) if False else d
        d = d + .75 * stone(q)
        c, r = sc(q)
        return HS * smax(d, -np.maximum(c, -9), .003)

    def attrs(v):
        q = to_head(v)
        c, r = sc(q)
        t = np.linalg.norm((q - F((0, .10, -.12))) / F((1, 1.5, .8)), axis=1)
        return dict(glow=step(.0020, -.0015, c), throat=step(.24, .04, t) * step(-.03, -.09, q[:, 2]))
    return f, attrs


def jaw_f():
    size = lambda p: np.where(p[:, 2] < -.165, np.interp(p[:, 1], [-.6, -.3, .1], [.030, .055, .080]), 0)
    base = lambda q: ploft(mir(q), JAW)
    flow = lambda p: np.stack([np.sign(p[:, 0]) * .3, np.full(len(p), 1.), 0 * p[:, 0] - .1], 1)
    small = join(grow(base, (-.3, -.7, -.35), (.3, .3, 0), size, flow, 8, .62, .012, .17, .17))
    chin = Shards([(s * x, y, z, s * .25, .75, -.55, r, l, .1) for s in (1, -1) for x, y, z, r, l in ((.028, -.50, -.225, .020, .10), (.062, -.34, -.235, .026, .13), (.100, -.16, -.245, .032, .16), (.150, .02, -.235, .040, .20))], 5)

    def f(P):
        q = to_jaw(to_head(P))
        w = warp(q, .005, 16)
        d = smin(np.minimum(base(w), small(w)), chin(w), .01)
        d = smin(d, tube(q, [(0, .05, -.155, .06), (0, -.25, -.150, .045), (0, -.40, -.165, .015)])[0], .02)         # tongue
        return HS * (d + .75 * stone(q, 1, 15))
    return f, lambda v: dict(throat=step(.26, .04, np.linalg.norm((to_head(v) - F((0, .10, -.12))) / F((1, 1.5, .8)), axis=1)))


def teeth(rows, zoff, sgn, seed):
    """one row of obsidian teeth along a lip; big fangs in front, uneven behind"""
    rng = np.random.default_rng(seed)
    y = np.array([r[0] for r in rows]); lx = PchipInterpolator(y, [r[zoff][0] for r in rows]); lz = PchipInterpolator(y, [r[zoff][1] for r in rows])
    out, a = [], -.672 if sgn < 0 else -.615
    i = 0
    while a < -.02:
        l = (.20 if i == 2 else .15 if i == 6 else (.12, .07)[i % 2] * rng.uniform(.8, 1.2)) * (1 if sgn < 0 else .85)
        r = .008 + l * .080
        for s in (1, -1):
            k = l * rng.uniform(.85, 1.12)
            x, z = lx(a) - .008, lz(a)
            b = .035 * step(-.57, -.63, a)                         # front roots sit behind the lip
            out.append([(s * (x - b * .4), a + b, z - sgn * (.02 + b * .3), r), (s * (x + .012), a - .014, z + sgn * k * .40, r * .66), (s * (x + .011), a - .008, z + sgn * k * .75, r * .30), (s * (x + .004), a + .006, z + sgn * k, .0012)])
        a += r * 1.9 + .013
        i += 1
    return out


def tubes_t(P, curves):
    """0..1 along the nearest curve"""
    best, t = np.full(len(P), 9, F), np.zeros(len(P), F)
    for c in curves:
        d, u = tube(P, c, n=16)[:2]
        t = np.where(d < best, u, t)
        best = np.minimum(best, d)
    return t


def horns_f():
    big, sm = lambda m: horn(m, HORN), lambda m: horn(m, HORN2, 5)
    cut = V(-.462, .765, .655)

    def f(P):
        q = to_head(P)
        m = mir(warp(q, .010, 9, 5))
        a = big(m)
        n = unit(V(-.1, .75, .65))
        a = np.where(q[:, 0] < 0, smax(a, (q - F(cut)) @ F(n) + 1.2 * facets(q, 1., 16, 4), .004), a)      # snapped tip
        return HS * (np.minimum(a, sm(m)) + 1.1 * stone(q * F((1, .7, .7)), 1, 25))
    return f, lambda v: {}


# ---------------------------------------------------------------- stone hide of the body
# |x|, y, z, scale length, direction the tips point
FLOW = np.array([
    (0, -.30, 2.15, .27, 0, 1, .1), (0, .30, 1.85, .23, 0, 1, -.2), (0, .9, 1.60, .20, 0, 1, 0), (0, 1.4, 1.45, .18, 0, 1, -.2),
    (.5, -.25, 2.02, .32, .3, 1, .1), (.95, -.5, 1.88, .36, .7, .5, -.3), (1.2, -.42, 1.5, .30, .2, .5, -.9), (.9, -.83, 1.5, .25, .35, 0, -1),
    (1.25, -.2, 1.15, .20, 0, .5, -.9), (.85, -.2, 1.1, .07, 0, .2, -1), (1.25, .05, .9, .11, 0, .7, .4), (1.08, -.36, 1.0, .055, 0, 0, -1),
    (1.32, -.35, .68, .25, .1, .7, .75), (1.05, -.65, .58, .20, 0, .5, .85), (.82, -.4, .6, .11, 0, .6, .7), (1.15, -.1, .6, .15, .1, .8, .6),
    (.98, -.93, .32, .09, 0, .7, .6), (1.0, -.60, .20, .08, 0, .7, .6), (.98, -1.02, .24, .12, 0, .9, .4), (.98, -1.2, .16, .085, 0, .9, .4),
    (0, -1.0, 1.10, .17, 0, -.1, -1), (.3, -.95, 1.2, .19, .45, 0, -1), (.6, -.75, 1.2, .10, .5, 0, -.8), (0, -1.0, 1.36, .07, 0, .3, -1), (.2, -.6, .8, .15, .2, .8, -.4),
    (.35, -.95, 1.65, .14, .4, 1, 0), (0, -.95, 1.98, .18, 0, 1, .2), (0, .3, .68, .15, 0, 1, 0), (.3, .25, .78, .16, .25, 1, 0), (0, .9, .75, .14, 0, 1, 0), (.25, .85, .80, .13, .2, 1, 0),
    (.6, .1, 1.25, .17, .1, 1, -.35), (.45, .6, 1.15, .13, 0, 1, -.4), (.75, .9, 1.2, .24, .1, .7, -.7), (.84, .8, .9, .21, 0, .6, -.8), (.75, .5, .7, .08, 0, .2, -1),
    (.5, .8, .8, .10, 0, .8, -.6), (.80, .9, .55, .13, 0, .9, .1), (.74, 1.27, .32, .08, 0, 1, .4), (.74, 1.0, .25, .085, 0, .8, .5), (.74, .8, .22, .10, 0, .9, .4)])


def field(p):
    """scale length and direction at p, blended from the table and the tail curve"""
    p = np.asarray(p, float)
    m = p * (1, 1, 1); m[:, 0] = np.abs(m[:, 0])
    d = ((m[:, None] - FLOW[None, :, :3]) ** 2).sum(-1)
    w = 1 / (d + .004) ** 3
    w /= w.sum(1, keepdims=True)
    s, fl = w @ FLOW[:, 3], w @ FLOW[:, 4:]
    fl[:, 0] *= np.sign(p[:, 0])
    c = spline(TAIL, 40)
    i = cKDTree(c[:, :3]).query(p)[1]
    tan = np.gradient(c[:, :3], axis=0)[i]
    k = step(1.35, 1.75, p[:, 1]) * (np.linalg.norm(p - c[i, :3], axis=1) < c[i, 3] + .15) + (p[:, 0] > 1.35) * (p[:, 1] > .8)
    k = np.clip(k, 0, 1)
    st = np.interp(i / 39, [0, .5, 1], [.20, .15, .06]) * np.where(p[:, 2] < c[i, 2] - .5 * c[i, 3], .4, 1)
    return s * (1 - k) + st * k, fl * (1 - k[:, None]) + unit(tan) * k[:, None]


def crystals():
    """crest, shoulder clusters, elbows, tail; all lean back"""
    rng = np.random.default_rng(12)
    rows = []

    def add(p, d, r, L, bend=.12):
        d = unit(V(*d) + rng.normal(0, .07, 3))
        p = on_skin(V(*p), d)
        rows.append((*(p - d * r * .8), *d, r * rng.uniform(.9, 1.1), L * rng.uniform(.88, 1.12), bend))
    on_skin = lambda p, d: next((p + d * t for t in np.linspace(0, 1.2, 160) if flesh(F((p + d * t)[None]))[0] > 0), p)
    for y, z, L, r in ((-.90, 1.6, .20, .050), (-.70, 1.7, .30, .065), (-.48, 1.7, .40, .085), (-.24, 1.7, .52, .105), (.02, 1.6, .46, .095), (.26, 1.5, .38, .085),
                       (.48, 1.4, .30, .070), (.70, 1.3, .33, .070), (.92, 1.3, .28, .065), (1.14, 1.2, .30, .060), (1.36, 1.1, .24, .055), (1.60, .95, .25, .050)):
        add((rng.normal(0, .02), y, z), (0, .80, .85), r, L)
        if L > .3:
            for s in (1, -1):
                add((s * r * 1.5, y + .09, z), (s * .35, .9, .75), r * .62, L * rng.uniform(.40, .62))
    for s, j in ((1, 1.), (-1, 1.12)):
        for p, d, r, L in (((.78, -.46, 1.6), (.38, .50, 1), .150, .72), ((.62, -.60, 1.6), (.12, .42, 1), .100, .42), ((1.00, -.36, 1.5), (.85, .55, .95), .125, .56), ((.82, -.12, 1.5), (.45, .9, .85), .110, .50),
                           ((1.04, -.62, 1.5), (.95, .25, .60), .080, .30), ((.56, -.26, 1.6), (.22, .7, 1), .085, .36),
                           ((1.08, -.10, .95), (.35, 1, .40), .090, .40), ((1.08, -.20, .85), (.65, .9, .30), .055, .22),
                           ((.60, 1.0, 1.1), (.55, .9, .6), .085, .32), ((.55, 1.18, 1.1), (.35, 1, .6), .060, .22), ((.72, 1.10, .40), (.25, 1, .45), .045, .17)):
            add((s * p[0], *p[1:]), (s * d[0], *d[1:]), r * j, L * j * 1.22)
    c = spline(TAIL, 40)
    for i in range(12, 40, 3):
        t, u = unit(c[min(i + 1, 39), :3] - c[i - 1, :3]), 1 - i / 48
        for a in (-.8, .8):
            side = np.cross(t, (0, 0, 1))
            add(c[i, :3], t * .9 + side * a + V(0, 0, .55), .050 * u + .012, .30 * u + .05)
    t = unit(c[-1, :3] - c[-2, :3])
    for a, z, L in ((0, .10, .34), (.55, .15, .24), (-.55, .15, .26)):
        rows.append((*(c[-1, :3] - t * .02), *(t + np.cross(t, (0, 0, 1)) * a + V(0, 0, z)), .036, L, 0))
    return Shards(rows, 6)


def slabs():
    """hand laid armour: shoulder slabs, forearm blades, breast keel"""
    rng = np.random.default_rng(9)
    C, R, D = [], [], []

    def add(p, f, w, l, t, lift=.16, keel=1.):
        lift, w, l = lift * .55, w * 1.18, l * 1.08
        n = grad(flesh, V(*p)[None], .05)[0]
        p = V(*p) - n * flesh(F(V(*p)[None]))[0]
        C.append(p + n * t * .4); R.append(frame(n[None], V(*f)[None] + rng.normal(0, .06, 3), [lift])[0])
        D.append((w * rng.uniform(.92, 1.08), l * rng.uniform(.92, 1.08), t, .40, rng.normal(0, .12), rng.uniform(.80, 1.), keel))
    for s in (1, -1):
        for p, f, w, l, t, lift in (((.72, -.80, 1.78), (.55, .55, .55), .21, .46, .060, .22), ((1.02, -.72, 1.68), (.75, .55, .10), .21, .44, .060, .20), ((1.12, -.74, 1.42), (.55, .55, -.40), .18, .38, .050, .20),
                                    ((.95, -.50, 1.95), (.60, .80, .20), .22, .44, .060, .24), ((1.22, -.45, 1.62), (.35, .9, -.25), .20, .42, .055, .24), ((.55, -.60, 1.98), (.25, .95, .25), .19, .42, .055, .20),
                                    ((.88, -.84, 1.40), (.35, .1, -1), .15, .32, .042, .14), ((1.28, -.34, 1.28), (.1, .6, -.8), .15, .32, .040, .18),
                                    ((1.12, -.70, .50), (.15, .6, .85), .12, .32, .036, .20), ((1.24, -.52, .56), (.25, .7, .75), .12, .34, .036, .24), ((1.22, -.34, .74), (.25, .85, .55), .13, .34, .036, .26), ((.96, -.72, .52), (-.1, .5, .9), .10, .28, .032, .16),
                                    ((.78, .72, 1.18), (.15, .8, -.5), .16, .36, .042, .18), ((.70, 1.05, 1.32), (.25, 1, -.15), .15, .34, .040, .18), ((.84, .62, .92), (.05, .7, -.7), .13, .30, .034, .16),
                                    ((.17, -.98, 1.22), (.35, .1, -1), .12, .32, .036, .12), ((.40, -.93, 1.16), (.55, .2, -.9), .13, .32, .036, .12), ((.16, -.92, .95), (.30, .5, -.9), .11, .28, .032, .12)):
            add((s * p[0], *p[1:]), (s * f[0], *f[1:]), w, l, t, lift)
    for z, y, w, l in ((1.32, -1.0, .075, .24), (1.14, -1.0, .095, .28), (.95, -.95, .10, .28), (.78, -.8, .09, .24)):
        add((0, y, z), (0, .15, -1), w, l, w * .55, .10, 1.5)
    for y, w, l in ((-.52, .15, .30), (-.30, .17, .32), (-.06, .18, .32), (.18, .18, .32), (.42, .17, .30), (.66, .15, .28), (.88, .13, .24)):      # belly scutes
        add((0, y, .70), (0, 1, 0), w, l, .045, .10, .8)
        for s in (1, -1):
            add((s * w * 1.55, y + .10, .74), (s * .25, 1, 0), w * .85, l * .95, .038, .12)
    return C, R, D


def body_f():
    big = join(slabs())

    def bare(p):                                                 # leathery hide stays open at the joints, the belly and the soles
        s = field(p)[0]
        return np.where(s > .068, s * 1.12 - .01, 0) * (p[:, 2] > .07)
    small = join(grow(lambda P: flesh(P), (-1.6, -1.45, .03), (2.1, 2.7, 2.4), bare, lambda p: field(p)[1], 21, .72, .03, .10, .12, .74))
    print(len(small.C), 'scales')
    cry = crystals()
    armour = lambda P: np.minimum(np.minimum(flesh(P), small(P)), big(P))
    seeds = []
    for s in (1, -1):
        for p, d, L, w in (((.62, -.80, 1.86), (.8, -.1, -.6), .62, .0095), ((1.02, -.66, 1.78), (.5, .5, -.7), .70, .0095), ((.80, -.86, 1.62), (.3, 0, -1), .50, .0075),
                           ((.45, -.55, 2.05), (.4, .9, 0), .55, .0085), ((1.20, -.30, 1.45), (.1, .1, -1), .45, .0070),
                           ((.95, -.80, 1.55), (.8, .1, -.5), .60, .0075), ((1.15, -.62, 1.30), (0, .1, -1), .60, .0070), ((.50, -.95, 1.40), (.9, 0, -.4), .45, .0060), ((.86, -.62, 1.90), (.5, .2, -.8), .60, .0085)):
            seeds.append(((s * p[0], *p[1:]), (s * d[0], *d[1:]), L * (1 if s > 0 else .85), w))
    seeds += [((.05, .15, 1.95), (.5, .8, -.4), .6, .008), ((-.2, .75, 1.6), (-.6, .5, -.4), .45, .007)]
    ck = Cracks(armour, seeds, 5, .010, .30, .008)

    def f(P):
        w = warp(P, .010, 9)
        d = np.minimum(flesh(P) + .004 * noise(P, 12, 3), 9)
        d = smin(d, small(w), .008)
        d = smin(d, big(w), .008)
        d0, gem = d, cry(warp(P, .004, 10, 4))
        d = smin(d, gem, .018)
        c, r = ck(P)
        d = smax(d + (1 - .75 * step(.01, 0, gem - d0)) * (1.5 * stone(P * F(.75), 1, 45) + .085 * voro(P, 4.2, 47)[:, 2]), -c, .005)
        return np.maximum(d, -P[:, 2])

    def attrs(v):
        c, r = ck(v)
        v[np.abs(v[:, 2]) < .004, 2] = 0                         # soles are dead flat on the floor
        s = field(v)[0] if len(v) < 4e5 else np.concatenate([field(x)[0] for x in np.array_split(v, len(v) // 200000)])
        cr = cry(v)
        return dict(glow=step(.0030, -.0025, c), hide=step(.105, .060, s) * step(-.002, .004, np.minimum(small(v), big(v))),
                    gem=step(.012, .002, cr - np.minimum(np.minimum(small(v), big(v)), 0)))
    return f, attrs


# ---------------------------------------------------------------- build
def parts(k):
    H = lambda lo, hi: (np.min(c := from_head(np.array(np.meshgrid(*zip(lo, hi))).reshape(3, -1).T), 0) - .02, np.max(c, 0) + .02)
    U, L = teeth(SKULL, 4, -1, 3), teeth(JAW, 2, 1, 5)
    eyes = lambda P: HS * tube(mir(to_head(P)), LID)[0]
    def hot(v):
        t = tube(mir(to_head(v)), LID)[1]
        return dict(hot=np.exp(-(t - .45) ** 2 / .022), slit=step(.006, .030, np.abs(t - .45)) * step(.02, .20, t) * step(1., .75, t))
    edge = lambda C, g: lambda v: dict(tip=step(.45, 1., np.array(tubes_t(g(v), C))))
    tt = lambda C, g: lambda P: HS * (tubes(g(P), C, .002) + .5 * stone(g(P), .8, 33))
    return dict(
        head=lambda: build('head', head_f()[0], *H((-.62, -.74, -.24), (.62, .62, .62)), .0028 * k, 'stone', HEADA),
        jaw=lambda: build('jaw', *[jaw_f()[0]], *H((-.32, -.74, -.52), (.32, .34, 0)), .0028 * k, 'stone', jaw_f()[1]),
        teeth=lambda: build('teeth', tt(U, to_head), *H((-.3, -.74, -.36), (.3, .1, 0)), .0022 * k, 'glass', edge(U, to_head)),
        teethj=lambda: build('teethj', tt(L, lambda P: to_jaw(to_head(P))), *H((-.3, -.74, -.45), (.3, .1, .05)), .0022 * k, 'glass', edge(L, lambda P: to_jaw(to_head(P)))),
        eyes=lambda: build('eyes', eyes, *H((-.3, -.35, -.1), (.3, 0, .2)), .003, 'eye', hot),
        body=lambda: build('body', *body_all[:1], (-1.62, -1.55, -.02), (2.14, 2.95, 2.75), .005 * k, 'stone', body_all[1]),
        claws=lambda: build('claws', lambda P: np.maximum(tubes(mir(P), FC + HC, .002) + .8 * stone(P, 1, 55), -P[:, 2]), (-1.6, -1.6, -.02), (1.6, 1.0, .3), .003 * k, 'glass', lambda v: v.__setitem__((v[:, 2] < .003, 2), 0) or {}),
        horns=lambda: build('horns', horns_f()[0], *H((-.65, .05, -.1), (.65, .95, .85)), .0032 * k, 'horn'))


if __name__ == '__main__':
    k = float(sys.argv[1])
    if 'block' in sys.argv:                                      # blockout
        def block(P):
            q = to_head(P)
            m = mir(q)
            d = np.minimum(flesh(P), HS * np.minimum(np.minimum(skull0(q), ploft(to_jaw(m), JAW)), np.minimum(horn(m, HORN), horn(m, HORN2))))
            return np.minimum(d, tubes(mir(P), FC + HC, .005))
        build('block', block, (-1.6, -2.5, -.05), (2.0, 2.9, 3.3), .02, 'clay')
    for n in sys.argv[2:]:
        if n == 'head':
            _f, HEADA = head_f()
            head_f = lambda: (_f, HEADA)
        if n == 'body':
            body_all = body_f()
        if n != 'block':
            parts(k)[n]()
