"""High-poly sculpt of Hask and Lychgate. python model.py [part ...]  -> /tmp/bl/w/<part>.npz"""
import sys, time
import numpy as np
from sdf import *
from joints import *

PARTS = {}


def part(mat, bind, lo, hi, h=.0025):
    def deco(f):
        PARTS[f.__name__] = (f, mat, bind, lo, hi, h)
        return f
    return deco


def pt(p, r):
    return [*p, r]


def lerp(a, b, t):
    return a + (b - a) * t


def chew(P, a=.012, seed=3):
    return a * noise(P, 24, 3, seed=seed) + a * 2.6 * np.maximum(noise(P, 8, 2, seed=seed + 5) - .12, 0)


def hammer(P, a=1., seed=9):
    """dents, corrosion pits and scale for old iron plate"""
    pit = np.maximum(noise(P, 45, 3, seed=seed) - .25, 0) * .010 * step(-.1, .35, noise(P, 7, 2, seed=seed + 2))
    dent = np.maximum(.012 - voro(P, 11, seed)[:, 0], 0) * .35
    return a * (.0035 * noise(P, 9, 2, seed=seed + 1) + pit + dent + .0007 * noise(P, 120, 2, seed=seed + 4))


def sinew(P, t, a, amp=.006, n=3.2, twist=1.2, lng=3.5, seed=5):
    a = a + twist * t
    q = F(np.stack([np.cos(a) * n, np.sin(a) * n, t * lng], 1))
    s = noise(q, 1, 3, ridged=True, seed=seed)
    return -amp * s - amp * .35 * noise(q * F([3, 3, 1]), 1, 2, ridged=True, seed=seed + 1)


def on(form, pts, it=6):
    """project points onto form=0"""
    p = F(pts)
    for _ in range(it):
        e = 1e-3
        d = form(p)
        g = np.stack([form(p + F(np.eye(3)[i] * e)) - d for i in range(3)], 1) / e
        p = p - F(.9) * d[:, None] * g / np.maximum((g * g).sum(1, keepdims=True), .2)
    return p


def dots(P, pts, r):
    from scipy.spatial import cKDTree
    return F(cKDTree(pts).query(P, workers=-1)[0]) - r


def facets(P, amp, scale, seed=2, stretch=(1, 1, 1)):
    Q = P * F(stretch)
    return amp * voro(Q, scale, seed)[:, 2] + amp * .35 * voro(Q, scale * 2.7, seed + 7)[:, 2]


# ------------------------------------------------------------------ torso
RIBS = [(1.50, 0, .07, .13, .10, .10, 0), (1.62, 0, .08, .180, .130, .12, .03), (1.75, 0, .08, .215, .160, .14, .03),
        (1.90, 0, .065, .230, .170, .15, 0), (2.02, 0, .035, .205, .150, .15, 0), (2.12, 0, -.01, .14, .11, .12, 0), (2.20, 0, -.06, .09, .08, .09, 0)]
CUIR = [(1.56, 0, .07, .175, .145, .135, .14), (1.66, 0, .075, .205, .175, .155, .18), (1.80, 0, .07, .252, .215, .185, .19),
        (1.93, 0, .055, .275, .215, .200, .12), (2.05, 0, .025, .260, .185, .195, .04), (2.13, 0, -.02, .20, .145, .165, 0), (2.20, 0, -.06, .13, .11, .13, 0)]
grow = lambda rows, g: [(z, x, y, a + g, b + g, c + g, k) for z, x, y, a, b, c, k in rows]
CORE = V(.06, .015, 1.80)


def ribring(z0, drop, side, end, g=0., n=14):
    """one rib from the spine round to the breastbone, following the rib cage loft"""
    r = np.array(RIBS)
    out = []
    for u in np.linspace(0, end, n):
        a = np.pi * (1 - u)                             # pi = back, 0 = front
        z = z0 - drop * np.sin(u * np.pi * .62) + .03 * u ** 3
        cy, rx, rf, rb = (np.interp(z, r[:, 0], r[:, i]) for i in (2, 3, 4, 5))
        ry = rf if a < np.pi / 2 else rb
        out.append((side * (rx + g) * np.sin(a) * (.97 if u < .9 else 1), cy - (ry + g) * np.cos(a), z, lerp(.0135, .0105, u) + .004 * u ** 6))
    return out


@part('bone', 'chest,spine2', (-.24, -.17, 1.50), (.26, .26, 2.12), .002)
def ribs(P):
    rng = np.random.default_rng(4)
    d = None
    for i in range(8):
        z0 = 2.05 - i * .060
        for side, end in ((1, [.93, .95, .95, .62, .93, .90, .72, .55][i]), (-1, .9)):
            c = ribring(z0 + rng.normal(0, .004), .13 + .008 * i, side, end)
            e = tube(P, c, n=30)[0]
            d = e if d is None else smin(d, e, .006)
    st = tube(P, [(0, -.118, 2.04, .022), (.002, -.112, 1.92, .017), (0, -.092, 1.80, .02), (.004, -.062, 1.70, .010)])[0]
    d = smin(d, st, .02)
    return d + .0022 * noise(P, 38, 3) + .003 * np.maximum(noise(P, 90, 2) - .3, 0)


@part('flesh', 'spine', (-.27, -.20, 1.28), (.27, .28, 2.33), .0025)
def trunk(P):
    x, y, z = P.T
    a = np.arctan2(x, -(y - .05))
    # rib cage lining: thin wall, open on his left front
    lin = loft(P, grow(RIBS, -.022))
    q = F(np.stack([np.cos(a) * 3.2, np.sin(a) * 3.2, z * 3.2 + a * .8], 1))
    st = noise(q * F([1, 1, 3.2]), 1, 3, ridged=True, seed=8)
    wall = np.abs(lin) - .007 - .004 * st
    hole = ell(P, (.18, -.09, 1.80), (.21, .24, .19)) + .05 * noise(P * F([1, 1, .55]), 13, 3, seed=21) + .02 * noise(P, 40, 2, seed=5)
    wall = smax(wall, -hole, .012)
    wall = smax(wall, z - 2.10, .02)
    # gut: hanging sinew over the lumbar spine
    v = F(np.stack([np.cos(a) * 2.6, np.sin(a) * 2.6, z * 2.2], 1))
    cord = noise(v, 1, 3, ridged=True, seed=14)
    gut = loft(P, [(1.28, 0, .04, .11, .09, .10, 0), (1.38, 0, .04, .145, .100, .11, 0), (1.48, 0, .06, .105, .080, .09, 0), (1.57, 0, .08, .098, .078, .09, 0), (1.68, 0, .085, .135, .10, .115, 0)]) \
        - .010 * cord - .004 * noise(v * F([4, 4, 1]), 1, 2, ridged=True, seed=15) + .004
    gut = smax(gut, z - 1.70 - .03 * noise(P, 18, 2), .03)
    neck = tube(P, [(0, .04, 2.03, .090), (0, -.04, 2.12, .076), (0, -.12, 2.21, .066), (0, -.18, 2.31, .066)])
    nk = neck[0] + sinew(P, neck[1], neck[2], .009, 2.4, .4, 1.4)
    d = smin(smin(wall, gut, .025), nk, .03)
    # tendons strung across the open side
    rng = np.random.default_rng(12)
    ts = []
    for _ in range(15):
        z0 = rng.uniform(1.64, 1.96)
        u, w = rng.uniform(.35, .62), rng.uniform(.62, .95)
        p, q = np.array(ribring(z0 + .06, .1, 1, 1, -.008, 40))[int(u * 39)], np.array(ribring(z0 + rng.uniform(-.10, .10), .1, 1, 1, -.008, 40))[int(w * 39)]
        m = (p + q) / 2 + np.r_[rng.normal(0, .014, 2), -.022, 0]
        r = rng.uniform(.0025, .005)
        ts.append([(*p[:3], r * 2), (*m[:3], r), (*q[:3], r * 2)])
    d = smin(d, tubes(P, ts, .008), .012)
    spine = tube(P, [(0, .155, 1.36, .024), (0, .185, 1.55, .026), (0, .215, 1.75, .027), (0, .205, 1.92, .026), (0, .13, 2.08, .026), (0, .02, 2.18, .022)], (0, 1, 0), 30)
    knob = np.abs(((spine[1] * 15) % 1) - .5)
    d = smin(d, spine[0] - .010 * step(.15, .45, .5 - knob) * (1 + np.cos(spine[2])) + .002, .014)
    return d + .0012 * noise(P, 70, 2)


@part('ember', 'chest', (-.09, -.13, 1.60), (.20, .13, 2.00), .002)
def ember(P):
    d = ell(P, CORE, (.034, .034, .058)) + facets(P, .5, 22, 4)
    rng = np.random.default_rng(3)
    ts = []
    for i in range(9):
        a, b = rng.uniform(0, 6.28), rng.uniform(-1, 1)
        e = CORE + V(np.cos(a) * .10, np.sin(a) * .08, b * .13)
        m = lerp(CORE, e, .5) + rng.normal(0, .02, 3)
        ts.append([(*CORE, .018), (*m, .007), (*e, .002)])
    return smin(d, tubes(P, ts, .01), .02) + .003 * noise(P, 45, 2)


def cuirass_form(P, g=0.):
    return loft(P, grow(CUIR, g), 2.15) + hammer(P, 1., 31)


def opening(P):
    q = P + F(.028) * np.stack([noise(P, 7, 2, seed=i) for i in (64, 65, 66)], 1)
    d = smin(ell(q, (.235, -.12, 1.83), (.165, .24, .125)), ell(q, (.150, -.16, 1.69), (.095, .20, .105)), .03)
    d = d + facets(P, .9, 15, 6) + .016 * noise(P, 22, 3, seed=7)
    cr = voro(P, 8.5, 5)[:, 1] - .0035 * step(.085, .0, d)                   # splits running away from the hole
    return np.where(d < .085, np.minimum(d, np.maximum(cr, d - .085)), d)


@part('iron', 'chest,spine2', (-.31, -.26, 1.50), (.31, .27, 2.22))
def cuirass(P):
    x, y, z = P.T
    op = opening(P)
    form = cuirass_form(P) - .022 * np.exp(-np.maximum(op, 0) / .028) * (.6 + .8 * noise(P, 16, 2, seed=2))      # torn lip bends out
    neck = 2.105 + .04 * step(.0, .14, np.abs(x)) - .07 * step(.02, -.12, y) * step(.17, .0, np.abs(x))
    reg = np.maximum(z - neck, 1.60 - z + .05 * np.maximum(1 - np.abs(x) / .16, 0) * (y < .05))
    for s, c in ((1, J['armL']), (-1, J['armR'])):
        reg = smax(reg, -ell(P, c + V(s * .015, -.01, -.055), (.115, .15, .14)), .02)
    reg = reg + chew(P, .005)
    # raised central flutes on the front
    fl = np.exp(-((np.abs(x) - .035 - .20 * (z - 1.60)) / .0045) ** 2) * (y < .04) * step(1.62, 1.70, z)
    return smax(plate(form - .004 * fl, reg, .0035, .0035, .014), -op, .003)


def cuir_rivets():
    f = lambda P: loft(P, grow(CUIR, .003), 2.15)
    ps = [(sx * x, -.3, z) for sx in (-1, 1) for x, z in ((.13, 2.10), (.155, 2.075), (.175, 2.045))] + [(-.21 + .0 * i, -.12, 1.63 + .055 * i) for i in range(6)] + [(-.03 - .035 * i, -.2, 1.615 - .001 * i) for i in range(5)]
    return on(f, ps)


@part('iron', 'spine1,spine2', (-.27, -.24, 1.34), (.27, .25, 1.72))
def plackart(P):
    """three overlapping lames under the breastplate, the left halves are gone"""
    x, y, z = P.T
    d = np.full(len(P), 9, F)
    for i in range(3):
        rows = [(1.36, 0, .05, .185, .143, .14, .10), (1.50, 0, .065, .158, .130, .125, .13), (1.68, 0, .075, .198, .170, .15, .17)]
        form = loft(P, grow(rows, -.006 - .004 * (i % 2)), 2.15) + hammer(P, 1, 40 + i) - (1.60 - .062 * i - z) * .10
        top, bot = 1.645 - .062 * i, 1.565 - .062 * i
        dip = .035 * np.maximum(1 - np.abs(x) / .15, 0) * (y < .04)
        reg = np.maximum(z - top + dip, bot - z - dip)
        cut = [.10, .055, .13][i] + .035 * noise(P, 14, 3, seed=50 + i)
        reg = smax(reg + chew(P, .004, 60 + i), np.where(y < .06, x - cut, x - .16), .01)
        d = np.minimum(d, plate(form, reg, .003, .003, .010))
    return d


# ------------------------------------------------------------------ limbs
def limb(s, a, b, c, r):
    A, B, C = J[a + s], J[b + s], J[c + s]
    return [pt(A, r[0]), pt(lerp(A, B, .4), r[1]), pt(lerp(A, B, .85), r[2]), pt(B, r[3]), pt(lerp(B, C, .3), r[4]), pt(lerp(B, C, .75), r[5]), pt(C, r[6])]


ARM = (.068, .056, .043, .046, .053, .036, .031)
LEG = (.074, .070, .052, .058, .060, .036, .036)
out = lambda s: 1 if s == 'L' else -1


def arm_flesh(s):
    def f(P):
        d, t, a, r = tube(P, limb(s, 'arm', 'elbow', 'wrist', ARM), n=40)
        d = d + sinew(P, t, a, .011, 2.7, 3.0, 4, seed=17)
        w = tube(P, [pt(J['clavi' + s] + V(0, .03, 0), .05), pt(J['arm' + s] + V(0, 0, -.01), .075)])[0]
        return smin(d, w, .06) + .0012 * noise(P, 80, 2)
    return f


def leg_flesh(s):
    def f(P):
        d, t, a, r = tube(P, limb(s, 'leg', 'knee', 'ankle', LEG), n=40)
        return d + sinew(P, t, a, .012, 2.3, 1.6, 5, seed=27) + .0012 * noise(P, 80, 2)
    return f


def lames(P, d0, reg0, n, w, form, g=.005, seed=70):
    """n overlapping strips along coordinate d0, each tucked under the previous one"""
    d = np.full(len(P), 9, F)
    for i in range(n):
        reg = np.maximum(d0 - (i + 1) * w - .010, i * w - d0)
        reg = smax(reg + chew(P, .004, seed + i), reg0, .008)
        d = np.minimum(d, plate(form + g * i - (d0 - i * w) * .16, reg, .003, .003, .010))
    return d


def pauldron(s):
    S, E = J['arm' + s], J['elbow' + s]
    ax = unit(unit(E - S) + V(out(s) * .55, 0, .15))
    broken = s == 'R'

    def f(P):
        q = P - F(S + V(out(s) * .010, 0, .0))
        t = q @ F(ax)
        side = q[:, 1]
        body = ell(P, S + V(out(s) * .015, 0, -.035), (.192, .205, .185) if not broken else (.160, .180, .165))
        form = body + hammer(P, 1, 81 + broken) - .012 * np.exp(-(side / .010) ** 2) * step(-.10, .05, t)
        inner = -(q[:, 0] * out(s)) - .085 + .35 * np.maximum(q[:, 2], 0) - .015 * noise(P, 9, 2)
        cap = smax(np.maximum(t - .100 + .07 * np.abs(side) / .19, inner), -q[:, 2] - .045, .01)
        lm_t = t - .062 + .07 * np.abs(side) / .19
        reg0 = np.maximum(np.maximum(inner, np.abs(side) - .19), -q[:, 2] - .23)
        low = smin(body, tube(P, limb(s, 'arm', 'elbow', 'wrist', [r + .04 for r in ARM]))[0], .05) + hammer(P, 1, 90)
        if broken:       # a bite is missing from the front of this one
            bite = ell(P, S + V(-.045, -.125, .055), (.095, .11, .11)) + .035 * noise(P, 13, 3, seed=33) + facets(P, .5, 26)
            cap, reg0 = smax(cap, -bite, .004), smax(reg0, -bite, .004)
            form = form - .02 * np.exp(-np.maximum(bite, 0) / .02)
        d = np.minimum(plate(form - .010, cap + chew(P, .005, 71), .0038, .0045, .014), lames(P, lm_t, reg0, 4 - broken, .046, low - .022 * np.exp(-(side / .02) ** 2), .007, 72))
        if not broken:   # upright neck guard
            c = q - F([-.03, 0, 0])
            hp = np.abs(c[:, 0] - .25 * (c[:, 2] - .10) + .9 * side ** 2)
            r = np.maximum(np.maximum(.12 - c[:, 2], c[:, 2] - .262 + 3.2 * (side + .03) ** 2 + .45 * np.maximum(side, 0) + .012 * np.sin(side * 60)), np.abs(side) - .17)
            d = smin(d, plate(hp + hammer(P, .7, 5), r + chew(P, .007, 74), .0036, .004, .012), .012)
        return d
    return f


def vambrace(s):
    A, E, W = J['arm' + s], J['elbow' + s], J['wrist' + s]

    def f(P):
        ref = unit(V(out(s), .55, 0))
        d1, t1, a1, _ = tube(P, [pt(E, .064), pt(lerp(E, W, .25), .074), pt(lerp(E, W, .6), .060), pt(W, .050), pt(W + .06 * unit(W - E), .068)], ref)
        form = d1 - .012 - .010 * np.maximum(np.cos(a1), 0) ** 14 + hammer(P, .9, 101)
        reg = np.maximum(.17 - t1 + .10 * np.cos(a1), t1 - .985)
        reg = reg * .40
        gap = (np.abs(a1) - 2.55) * .05
        d = plate(form, smax(reg + chew(P, .005, 102), gap, .006), .0032, .0035, .010)
        for k in (.36, .72):                                   # straps
            st = np.abs(d1 - .0125) - .0035
            d = np.minimum(d, smax(smax(st, np.abs(t1 - k) * .40 - .010, .003), .10 - np.abs(a1) * .05, .003))
        # couter: cupped elbow with a hooked point
        o = unit(E - (A + W) / 2)
        q = P - F(E)
        c = ell(P, E + o * .010, (.080, .080, .088)) - .050 * np.maximum((q @ F(o)) / (np.linalg.norm(q, axis=1) + 1e-4), 0) ** 9 + hammer(P, .8, 103)
        cr = .012 - q @ F(o) + .10 * np.abs(q @ F(unit(W - A)))
        d = np.minimum(d, plate(c, cr + chew(P, .003, 104), .0034, .0035, .010))
        # rerebrace
        d2, t2, a2, _ = tube(P, [pt(A, .066), pt(lerp(A, E, .5), .062), pt(E, .052)], ref)
        rr = np.maximum(np.maximum(.42 - t2, t2 - .80) * .42, (np.abs(a2) - 2.1) * .05)
        return np.minimum(d, plate(d2 - .010 + hammer(P, .9, 105), rr + chew(P, .005, 106), .003, .003, .010))
    return f


def gauntlet(s):
    R, W = hand_frame(s), J['wrist' + s]

    def f(P):
        q = (P - F(W)) @ F(R) / F(HS)
        x, y, z = q.T
        # back of the hand: three lames over a leather palm
        form = ell(q, (0, -.022, .055), (.062, .042, .092)) + .5 * hammer(P, 1, 111)
        d = smax(ell(q, (0, -.010, .058), (.054, .026, .078)), -y - .034, .01)
        for i in range(3):
            reg = np.maximum(np.maximum(z - .050 - .036 * i, -.012 + .036 * i - z), -y - .016 + .012 * i)
            d = np.minimum(d, plate(form - .006 + .002 * i - (z - .036 * i) * .06, reg + chew(P, .003, 112 + i), .0025, .0025, .007))
        d = d * F(HS)
        for n in FING:
            pts, r = finger(n, s)
            for i in range(3):
                a, b = pts[i], pts[i + 1]
                core = tube(P, [pt(a, r * .80), pt(b, r * .72 if i < 2 else .003)], n=6)[0]
                bk = tube(P, [pt(lerp(a, b, -.06), r * 1.12), pt(lerp(a, b, .5), r * .98), pt(lerp(a, b, .93), r * 1.04 if i < 2 else r * .25)], R[:, 1], n=8)
                sh = bk[0] - .0035 * np.maximum(np.cos(bk[2]), 0) ** 6
                cover = np.maximum((np.abs(bk[2]) - 1.75) * r, np.maximum(-(P - F(a)) @ F(unit(b - a)) - .004, (P - F(b)) @ F(unit(b - a)) + .001))
                pl = smax(sh, cover, .003)
                d = np.minimum(d, smin(core, pl, .002) if i < 2 else smin(core, tube(P, [pt(a, r), pt(lerp(a, b, .6), r * .75), pt(b + (b - a) * .35 - R[:, 1] * .010, .0015)], n=8)[0], .003))
            d = smin(d, dots(P, F([pts[0] + R[:, 1] * .006]), r * 1.12), .004)
        return d + .0005 * noise(P, 110, 2)
    return f


def leg_plate(s):
    L, K, A = J['leg' + s], J['knee' + s], J['ankle' + s]

    def f(P):
        fw = V(out(s) * .25, -1, 0)
        d1, t1, a1, _ = tube(P, [pt(L, .088), pt(lerp(L, K, .35), .086), pt(lerp(L, K, .75), .068), pt(K, .062)], fw)
        r1 = np.maximum(np.maximum(.30 - t1, t1 - .93) * .62, (np.abs(a1) - 1.75) * .085)
        d = plate(d1 - .010 - .008 * np.maximum(np.cos(a1), 0) ** 16 + hammer(P, 1, 121), r1 + chew(P, .007, 122), .0034, .0035, .012)
        # greave with a shin keel
        calf = lerp(K, A, .32) + V(0, .018, 0)
        d2, t2, a2, _ = tube(P, [pt(K, .084), pt(calf, .078), pt(lerp(K, A, .72), .050), pt(A, .048), pt(A - V(0, 0, .06), .072)], fw)
        fr = np.maximum(np.cos(a2), 0)
        r2 = np.maximum(np.maximum(.16 - t2 - .06 * fr ** 4, t2 - .95) * .67, (np.abs(a2) - 2.7) * .065)
        d = np.minimum(d, plate(d2 - .010 - .026 * fr ** 16 + hammer(P, 1, 123), r2 + chew(P, .006, 124), .0034, .0035, .012))
        for k in (.42, .70):
            st = smax(np.abs(d2 - .0115) - .0032, np.abs(t2 - k) * .67 - .012, .003)
            d = np.minimum(d, smax(st, .15 - np.abs(a2) * .065, .003))
        # poleyn: cup, beak and two articulation lames
        q = P - F(K)
        fd = unit(V(out(s) * .15, -1, .05))
        c = ell(P, K + fd * .006, (.100, .098, .106))
        l = np.linalg.norm(q, axis=1) + 1e-4
        c = c - .040 * np.maximum(q @ F(fd) / l, 0) ** 12 + hammer(P, .9, 125)
        kr = .000 - q @ F(fd) + .012 + 3 * q[:, 2] ** 2
        d = np.minimum(d, plate(c, np.maximum(kr, np.abs(q[:, 2]) - .078) + chew(P, .003, 126), .0036, .004, .012))
        for sg in (1, -1):
            lm = np.maximum(np.abs(q[:, 2] - sg * .083) - .028, .004 - q @ F(fd))
            d = np.minimum(d, plate(tube(P, [pt(lerp(K, L, .3), .094), pt(K, .088), pt(lerp(K, A, .25), .090)], fw)[0] + hammer(P, .7, 127), lm + chew(P, .003, 128), .003, .003, .010))
        # fan on the outside of the knee
        fc = K + V(out(s) * .088, .010, 0)
        w = P - F(fc)
        fan = np.abs(w[:, 0] * out(s) - .25 * np.abs(w[:, 1]) + .010 * np.cos(np.arctan2(w[:, 2], w[:, 1]) * 9) * step(.02, .06, np.linalg.norm(w[:, 1:], axis=1)))
        return smin(d, plate(fan, np.linalg.norm(w[:, 1:] * F([.8, 1]), axis=1) - .058 + chew(P, .005, 129), .003, .003, .008), .006)
    return f


def sabaton(s):
    A, T, E = J['ankle' + s], J['toe' + s], J['toeend' + s]

    def f(P):
        x, y, z = P.T
        c = [pt(A + V(0, .055, -.080), .050), pt(A + V(0, 0, -.055), .064), pt(lerp(A, T, .55) - V(0, 0, .022), .068), pt(T + V(0, 0, .010), .062), pt(E + V(0, .0, -.004), .036), pt(E + V(0, -.035, -.012), .016)]
        d, t, a, r = tube(P, c, (0, 0, 1), 30)
        up = np.maximum(np.cos(a), 0)
        w = 7
        k = (t * w - .30 * np.abs(np.sin(a))) % 1
        d = d - .012 * up ** 10 - .0095 * k * step(.05, .2, t) + .7 * hammer(P, 1, 131)      # overlapping lames as a saw profile
        for i in (-1, 0, 1):                                                                   # iron talons
            b = E + V(i * .026 * 1., .035 + .012 * abs(i), .012)
            v = V(i * .30 + out(s) * .12, -1, 0)
            d = smin(d, tube(P, [pt(b, .021), pt(b + v * .050 + V(0, 0, .010), .017), pt(b + v * .095 - V(0, 0, .010), .009), pt(b + v * .125 - V(0, 0, .034), .002)])[0], .006)
        return smax(d, .004 - z, .012)
    return f


for s in 'LR':
    o = out(s)
    lo = lambda *p: tuple(np.min([J[k + s] for k in p], 0) - .16)
    hi = lambda *p: tuple(np.max([J[k + s] for k in p], 0) + .16)
    A, H = ('arm', 'elbow', 'wrist'), ('leg', 'knee', 'ankle')
    PARTS['armflesh' + s] = (arm_flesh(s), 'flesh', 'arm' + s, lo('clavi', *A), hi('clavi', *A), .0025)
    PARTS['legflesh' + s] = (leg_flesh(s), 'flesh', 'leg' + s, lo(*H), hi(*H), .003)
    PARTS['pauldron' + s] = (pauldron(s), 'iron', 'pauldron' + s, tuple(J['arm' + s] - V(.32, .28, .40)), tuple(J['arm' + s] + V(.34, .28, .34)), .0025)
    PARTS['vambrace' + s] = (vambrace(s), 'iron', 'armplate' + s, lo(*A), hi(*A), .0025)
    PARTS['gauntlet' + s] = (gauntlet(s), 'iron', 'hand' + s, tuple(J['wrist' + s] - V(.17, .21, .40)), tuple(J['wrist' + s] + V(.17, .17, .10)), .0018)
    PARTS['legplate' + s] = (leg_plate(s), 'iron', 'legplate' + s, lo(*H), hi(*H), .0025)
    PARTS['sabaton' + s] = (sabaton(s), 'iron', 'foot' + s, tuple(J['toe' + s] - V(.14, .30, .05)), tuple(J['ankle' + s] + V(.13, .15, .06)), .0025)


# ------------------------------------------------------------------ head
def headspace(P):
    return (P - F(HEAD_O)) @ F(HEAD_R)


HELM = [(-.27, 0, -.105, .026, .060, .060, .50), (-.21, 0, -.070, .066, .098, .085, .55), (-.13, 0, -.035, .096, .132, .120, .56), (-.04, 0, -.010, .118, .152, .142, .46), (.03, 0, 0, .125, .148, .155, .32),
        (.11, 0, .012, .118, .132, .158, .26), (.18, 0, .030, .096, .108, .138, .24), (.24, 0, .046, .060, .070, .096, .18), (.285, 0, .055, .022, .026, .040, .10)]
ANT_BASE = (V(.060, .030, .190), V(-.056, .035, .185))


def slit(q):
    """eye slit, slanting down to the middle, running into a crack on his left"""
    x, y, z = q.T
    ax = np.abs(x)
    c = z + .004 - .52 * ax + 1.7 * ax * ax
    d = np.maximum(np.maximum(np.abs(c) - .0125 * step(.004, .030, ax) * step(.125, .06, ax) - .0008, ax - .125), y + .015)
    cr = np.abs(x - .052 - .010 * np.sin(z * 75) - .012 * np.sin(z * 31 + 1)) - .0052 * step(-.19, -.03, z)
    cr = np.maximum(np.maximum(cr, y + .02), np.maximum(z - .03, -.20 - z))
    return np.minimum(d, cr)


@part('iron', 'head', (-.24, -.50, 2.02), (.24, .12, 2.76), .002)
def helm(P):
    q = headspace(P)
    x, y, z = q.T
    ax = np.abs(x)
    base = loft(q, HELM, 2.0)
    split = np.minimum(*[ell(q, b + V(0, -.005, .04), (.062, .070, .085)) for b in ANT_BASE])
    split = split + .030 * noise(q, 17, 3, seed=4) + facets(q, .6, 30, 9)
    crack = np.abs(x - .02 * np.sin(z * 22) - .012 * noise(q, 25, 2)) - .008 * step(.10, .20, z)
    split = np.minimum(split, np.maximum(crack, .06 - z))
    flare = .030 * np.exp(-np.maximum(split, 0) / .022) * (.5 + noise(q, 14, 2, seed=8))
    form = base + .8 * hammer(P, 1, 141) - flare
    # skull shell
    sl = slit(q)
    skull = plate(form, smax(smax(-.02 - z, -split, .004), .006 - sl, .004), .0038, .0025, .008, .003)
    # comb running over the crown
    skull = smin(skull, smax(smax(np.abs(x) - .0045, np.abs(form - .010) - .012, .003), np.maximum(-split, .05 - z), .004), .006)
    # neck guard at the back
    nape = np.maximum(np.maximum(z + .01, -.175 - z), .015 - y)
    skull = np.minimum(skull, plate(form - .010 - .30 * np.maximum(-z - .05, 0), nape + chew(P, .005, 142), .0035, .004, .012))
    # visor: pointed face plate over the skull, brow lip on top
    vf = form - .010 - .016 * step(.055, .015, np.abs(z - .024 - .52 * ax + 1.7 * ax * ax)) * step(.0, .015, z + .004 - .52 * ax + 1.7 * ax * ax)
    top = z - .062 - .45 * ax
    vr = np.maximum(np.maximum(top, y - .012 + .25 * np.abs(z + .02)), -.272 - z)
    vis = plate(vf, smax(vr + chew(P, .003, 143), -sl, .0025), .0042, .0035, .011, .003)
    # breath slots, tall ones on the right, rusted into one hole on the left
    for i in range(5):
        xs = -.020 - .017 * i
        h = np.maximum(np.abs(x - xs) - .0034, np.abs(z + .110 - .014 * i) - .040 + .004 * i)
        vis = smax(vis, -np.maximum(h, y + .02), .003)
    rot_ = smin(ell(q, (.052, -.10, -.142), (.040, .09, .030)), ell(q, (.082, -.08, -.105), (.020, .09, .026)), .02) + facets(q, .7, 42, 12) + .008 * noise(q, 45, 3, seed=12) - .013
    vis = smax(vis, -rot_, .003)
    # cheek hinge bosses
    for s in (1, -1):
        vis = smin(vis, np.maximum(np.linalg.norm(q[:, 1:] - F([.0, .045]), axis=1) - .020, np.abs(np.abs(x) - .143) - .010) if s > 0 else vis, .006)
    return np.minimum(skull, vis)


@part('void', 'head', (-.2, -.46, 2.06), (.2, .12, 2.70), .004)
def skullvoid(P):
    q = headspace(P)
    return smax(loft(q, grow(HELM, -.016), 2.0), -.070 - q[:, 2], .01)


@part('bone', 'head', (-.16, -.46, 2.06), (.16, .05, 2.42), .0015)
def jaw(P):
    """bared teeth behind the rusted cheek"""
    q = headspace(P)
    x, y, z = q.T
    base = loft(q, grow(HELM, -.024), 2.0)
    a = np.arctan2(x, -(y + .02))
    gum = np.maximum(base + .010, np.abs(z + .135) - .058)
    line = -.137 + .010 * np.cos(a * 2)
    k = (a * 8.5 + .5) % 1 - .5
    up = np.where(z > line, 1, -1)
    h = np.abs(z - line)
    ln = .027 + .008 * noise(F(np.stack([np.floor(a * 8.5 + .5), up, 0 * a], 1)), 1.7, 1)
    w = .47 * np.clip(.62 + h / .05, 0, 1)
    tooth = np.maximum(np.maximum((np.abs(k) - w) / 85 * 8, np.abs(base + .004 * (np.abs(k) * 2) ** 2) - .007), np.maximum(.0022 - h, h - ln))
    lip = smax(np.abs(base) - .010 - .004 * noise(q, 30, 3), np.maximum(ln - .004 - h, h - .055), .006)
    return np.minimum(smin(tooth, gum, .004), lip) + .0006 * noise(q, 120, 2)


@part('glow', 'head', (-.2, -.46, 2.12), (.2, .05, 2.56), .0018)
def eyes(P):
    q = headspace(P)
    x, y, z = q.T
    ax = np.abs(x)
    c = z + .004 - .52 * ax + 1.7 * ax * ax
    sh = np.abs(loft(q, grow(HELM, -.007), 2.0)) - .003
    e = smax(np.maximum(np.abs(c) - .0075, np.abs(ax - .055) - .036), y + .03, .004)
    return smax(sh, e, .003)


ANT = {
    'L': [[(.055, .015, .12, .040), (.085, .03, .24, .036), (.17, .07, .36, .031), (.30, .10, .45, .026), (.42, .07, .57, .021), (.47, .0, .72, .013), (.455, -.07, .86, .002)],
          [(.10, .035, .27, .028), (.13, -.05, .33, .021), (.14, -.13, .42, .012), (.12, -.17, .53, .002)],
          [(.22, .085, .40, .025), (.23, .06, .52, .019), (.20, .0, .64, .012), (.19, -.05, .75, .002)],
          [(.33, .10, .47, .022), (.45, .13, .49, .016), (.55, .10, .57, .009), (.60, .05, .67, .0015)],
          [(.43, .06, .59, .018), (.38, .08, .69, .012), (.355, .06, .80, .0015)],
          [(.16, .065, .35, .020), (.24, .12, .32, .012), (.31, .15, .345, .0015)]],
    'R': [[(-.052, .02, .12, .038), (-.08, .035, .23, .034), (-.16, .08, .33, .030), (-.28, .13, .39, .025), (-.41, .13, .47, .020), (-.51, .07, .58, .013), (-.545, .0, .70, .002)],
          [(-.10, .045, .26, .026), (-.115, -.04, .33, .019), (-.105, -.12, .43, .010), (-.08, -.15, .50, .0015)],
          [(-.24, .115, .37, .024), (-.25, .13, .47, .021), (-.235, .11, .555, .0175)],                      # snapped tine
          [(-.38, .13, .45, .019), (-.36, .15, .55, .013), (-.32, .12, .67, .0015)],
          [(-.45, .11, .52, .016), (-.56, .12, .53, .009), (-.64, .08, .59, .0015)]]}


@part('obsidian', 'head', (-.86, -.55, 2.42), (.82, .20, 3.42), .0025)
def antlers(P):
    q = headspace(P)
    d = None
    warp = (q - F([0, .02, .10])) * F([.93, .93, .88]) + F([0, 0, .10]) + F(.010) * np.stack([noise(q, 9, 2, seed=i) for i in (61, 62, 63)], 1)
    for cs in ANT.values():
        for c in cs:
            e, t, a, r = tube(warp, [(x, y, z, rr * 1.08) for x, y, z, rr in c], n=26)
            e = e - r * .22 * np.cos(a * 3 + t * 9) - r * .22 * noise(F(np.stack([np.cos(a) * 1.6, np.sin(a) * 1.6, t * 5], 1)), 1, 2, ridged=True)
            d = e if d is None else smin(d, e, .022)
    # shard clusters bursting out of the split helm
    rng = np.random.default_rng(8)
    for b in ANT_BASE:
        for i in range(9):
            v = unit(rng.normal(0, 1, 3) * V(1, 1, .5) + V(np.sign(b[0]) * .3, -.1, .75))
            l = rng.uniform(.05, .13)
            e = tube(q, [(*(b - v * .04), .024), (*(b + v * l * .4), .017), (*(b + v * l), .001)], n=5)[0]
            d = smin(d, e, .004)
    slim = .30 + .70 * step(.55, .18, q[:, 2])
    return d + slim * facets(q, .55, 22, 3, (1, 1, .40)) + .0008 * noise(q, 90, 2)


@part('obsidian', 'pauldronR', (-.66, -.30, 1.84), (-.18, .16, 2.38), .0025)
def shoulder_shards(P):
    """obsidian forcing its way out of the broken shoulder plate"""
    rng = np.random.default_rng(21)
    b = J['armR'] + V(-.030, -.045, .02)
    d = ell(P, b, (.060, .055, .055))
    for i in range(13):
        v = unit(rng.normal(0, .55, 3) + V(-.35, -.65, .8))
        l = rng.uniform(.09, .20)
        o = b + rng.normal(0, .018, 3)
        d = smin(d, tube(P, [pt(o, .026), pt(o + v * l * .5, .019), pt(o + v * l, .001)], n=5)[0], .004)
    return d + facets(P, .7, 26, 13)


# ------------------------------------------------------------------ cloth sculpted as solids
@part('cloth', 'cowl', (-.40, -.38, 1.90), (.40, .30, 2.40), .0025)
def cowl(P):
    """burial shroud wound round the neck and shoulders"""
    rng = np.random.default_rng(6)
    d = None
    q = P + F(.012) * np.stack([noise(P, 8, 2, seed=i) for i in (161, 162, 163)], 1)
    for i, (rx, ry, z, r, tl, tw) in enumerate(((.265, .200, 2.085, .058, .10, .02), (.235, .190, 2.125, .054, .16, -.03), (.200, .170, 2.165, .048, .22, .03), (.165, .150, 2.205, .040, .26, -.02))):
        th = np.linspace(0, 2 * np.pi, 19)
        c = [(rx * np.cos(a), -.005 - .030 * i + ry * np.sin(a), z + tl * ry * np.sin(a) * 1.4 + tw * np.cos(a) + rng.normal(0, .006), r * rng.uniform(.8, 1.15)) for a in th[:-1]]
        c = c + [c[0]]
        e, t, a, rr = tube(q, c, (0, 0, 1), 60)
        fold = noise(F(np.stack([np.cos(a) * 1.5, np.sin(a) * 1.5 + i * 3, t * 9], 1)), 1, 3, ridged=True, seed=170 + i)
        e = e - .013 * fold
        d = e if d is None else smin(d, e, .008)
    d = smax(d, 1.93 - P[:, 2], .02)
    return d + .0007 * noise(P, 130, 2)


@part('cloth', 'wraps', (-.26, -.20, 1.34), (.26, .24, 1.66), .0025)
def waistwrap(P):
    x, y, z = P.T
    a = np.arctan2(x, -(y - .045))
    form = loft(P, [(1.34, 0, .045, .168, .125, .13, 0), (1.44, 0, .055, .142, .112, .12, 0), (1.55, 0, .07, .122, .102, .115, 0), (1.66, 0, .08, .140, .112, .13, 0)])
    c = z * 21 + .55 * np.sin(a + .8) + 1.1 * noise(P, 6, 2, seed=5)
    k = c % 1
    form = form - .010 * k + .0025 * noise(F(np.stack([a * 1.2, z * 60, z * 0], 1)), 1, 3, ridged=True, seed=3)
    gone = noise(F(np.stack([a * 1.3, np.floor(c), z * 0], 1)), 1.7, 1, seed=77) - .16
    reg = smax(np.maximum(1.375 - z, z - 1.60), smin(gone * .12, .12 - x, .01), .004)
    return smax(np.abs(form) - .004, reg + chew(P, .005, 78), .003)


@part('leather', 'hips', (-.27, -.24, 1.24), (.27, .24, 1.48), .0025)
def belt(P):
    x, y, z = P.T
    a = np.arctan2(x, -(y - .035))
    form = loft(P, [(1.24, 0, .035, .215, .16, .17, 0), (1.38, 0, .045, .192, .146, .155, 0), (1.48, 0, .05, .17, .135, .145, 0)])
    d = 9
    for z0, tl, w in ((1.405, .02, .026), (1.362, -.05, .017)):
        r = np.abs(z - z0 - tl * np.sin(a)) - w
        d = np.minimum(d, plate(form - .004 * (w < .02) + .002 * noise(P, 25, 2), r + .002 * noise(P, 40, 2), .0045, .002, .006))
    bk = P - F([.012, -.112, 1.405])
    fr = np.maximum(np.abs(bk[:, 0]) - .036, np.abs(bk[:, 2]) - .042)
    d = np.minimum(d, smax(smax(fr, -fr - .010, .002), np.abs(bk[:, 1]) - .012, .003))
    d = np.minimum(d, smax(np.abs(bk[:, 0] + .004) - .0035, np.maximum(np.abs(bk[:, 2]) - .036, np.abs(bk[:, 1] + .008) - .006), .002))
    return d


@part('iron', 'hips', (-.37, -.30, 1.0), (.37, .32, 1.44))
def tassets(P):
    """hip plates: three lames each side, right one longer, left one torn"""
    x, y, z = P.T
    d = np.full(len(P), 9, F)
    a = np.arctan2(np.abs(x), -(y - .035))
    form = loft(P, [(1.02, 0, .03, .325, .235, .24, 0), (1.20, 0, .035, .262, .195, .20, 0), (1.36, 0, .04, .198, .150, .16, 0), (1.44, 0, .045, .18, .14, .15, 0)]) + hammer(P, 1, 151)
    for s, n, seed in ((1, 3, 1), (-1, 4, 2)):
        wid = np.maximum(.36 - a, a - 2.55) * .22
        e = lames(P, 1.385 - z - .035 * np.sin((a - .5) * 1.9), smax(wid, -s * x, .01), n, .066, form, .004, 152 + seed * 5)
        if s > 0:
            e = smax(e, -(ell(P, (.24, -.13, 1.20), (.07, .10, .07)) + .03 * noise(P, 16, 3)), .004)
        d = np.minimum(d, e)
    return d


@part('iron', 'hips', (-.34, -.32, .90), (.02, .02, 1.42), .002)
def keys(P):
    """the warden's gate keys on a ring at his right hip"""
    c = V(-.115, -.235, 1.235)
    q = P - F(c)
    d = np.sqrt((np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - .040) ** 2 + (q[:, 1] - .15 * q[:, 0]) ** 2) - .0045
    for i in range(4):          # chain up to the belt
        o = c + V(.004 * (i % 2), .012 * i + .004, .046 + .026 * i)
        w = P - F(o)
        u = w[:, 0] if i % 2 else w[:, 1]
        v = w[:, 1] if i % 2 else w[:, 0]
        zz = np.maximum(np.abs(w[:, 2]) - .008, 0)
        d = np.minimum(d, np.sqrt((np.sqrt(u * u + zz ** 2) - .008) ** 2 + v * v) - .0032)
    for ang, L, tw in ((-14, .19, .3), (4, .23, -.4), (19, .165, 1.0)):
        R = rot('y', ang) @ rot('z', np.degrees(tw))
        w = (P - F(c + V(0, .15 * np.sin(np.radians(-ang)) * .04, -.040))) @ F(R)
        x, y, z = w.T
        bow = np.sqrt((np.sqrt(x * x * .8 + (z + .022) ** 2) - .022) ** 2 + y * y) - .0055
        sh = np.maximum(np.sqrt(x * x + y * y) - .0062, np.maximum(z + .044, -L - z))
        col = np.maximum(np.sqrt(x * x + y * y) - .011, np.abs(z + .055) - .006)
        bit = np.maximum(np.maximum(np.abs(x - .021) - .019, np.abs(y) - .0035), np.abs(z + L - .024) - .022)
        bit = np.maximum(bit, -np.maximum(np.abs(z + L - .024) - .004, .018 - x))
        d = np.minimum(d, smin(smin(np.minimum(bow, bit), sh, .004), col, .003))
    return d + .0008 * noise(P, 60, 3)


@part('metalbits', 'rivets', (-.6, -.4, 1.2), (.6, .3, 2.75), .002)
def rivets(P):
    f = lambda q: loft(headspace(q), HELM, 2.) - .016
    hp = [HEAD_O + HEAD_R @ V(s * x, -.3 + .28 * (x > .11), z) for s in (1, -1) for x, z in ((.022, .062), (.055, .082), (.088, .098), (.116, .112), (.03, -.215), (.055, -.190), (.078, -.155))]
    return dots(P, np.vstack([on(f, hp), cuir_rivets()]), .0062)


# ------------------------------------------------------------------ Lychgate, in its own frame
@part('blade', 'weapon', (-.32, -.06, -.42), (.22, .06, 1.90), .0025)
def lychgate(P):
    x, y, z = P.T
    n1 = noise(P, 5, 3, seed=201)
    edge = -.205 - .05 * step(.4, 1.5, z) + .022 * np.sin(z * 3.1)                    # cutting side
    nick = .016 * np.maximum(noise(F(np.stack([z, z * 0, z * 0], 1)), 14, 3, seed=202), 0) + .03 * np.maximum(noise(F(np.stack([z, z * 0 + 4, z * 0], 1)), 5, 1, seed=203) - .55, 0)
    edge = edge + nick
    tip = 1.66 + .75 * (x + .0) * -.35 + .02 * noise(P, 20, 2) - z                     # slanted end
    u = x - edge
    th = .0165 * np.clip(u / .085, 0.05, 1) ** .8 + .002 * n1
    slab = np.maximum(np.maximum(np.abs(y) - th, -u), np.maximum(x - .118, np.maximum(.30 + .20 * np.maximum(-x, 0) - z, -tip)))
    slab = slab + .8 * hammer(P, 1, 205) + facets(P, .10, 14, 6)
    # daylight between the old gate bars near the grip
    for i, (a, b) in enumerate(((.42, .70), (.40, .80), (.44, .66))):
        xc = .082 - .066 * i
        sl = np.maximum(np.abs(x - xc + .033) - .017, np.maximum(a - z, z - b)) + .006 * noise(P, 25, 2, seed=i)
        slab = smax(slab, -sl, .006)
    d = slab
    ends = (1.80, 1.86, 1.74, 1.83)
    for i, e in enumerate(ends):                                                      # upright bars with spear finials
        xc = .100 - .066 * i
        bend = .012 * np.sin(z * 2.2 + i) * step(1.3, 1.9, z)
        X = x - xc - bend
        sq = np.maximum(np.abs(X * .85 + y * .5), np.abs(y * .85 - X * .5)) if i % 2 else np.maximum(np.abs(X), np.abs(y))
        w = .0215 * np.where(z > e - .14, np.clip((e - z) / .14, 0, 1) ** .8 * 1.30, 1)
        bar = np.maximum(sq - w, .33 - z)
        kn = ell(P, (xc + .012 * np.sin(e * 2.2 + i) * .6, 0, e - .155), (.028, .028, .013))
        d = smin(d, smin(bar + .4 * hammer(P, 1, 207), kn, .005), .006)
    for z0, tl in ((.36, 0), (.86, .10), (1.42, -.06)):                                # gate rails
        r = np.maximum(np.maximum(np.abs(z - z0 - tl * x) - .024, np.abs(y) - .0275), np.maximum(x - .128, -x - .150 - .05 * (z0 > .5)))
        d = smin(d, r + .5 * hammer(P, 1, 208), .005)
    riv = [(px, s * .0285, z0 + tl * px) for z0, tl in ((.36, 0), (.86, .10), (1.42, -.06)) for px in (.100, .034, -.032, -.098) for s in (1, -1)]
    d = smin(d, dots(P, F(riv), .0105), .003)
    for z0 in (.62, 1.20):                                                            # hinges still on the spine
        strap = np.maximum(np.maximum(np.abs(z - z0) - .021 - .02 * step(.0, .13, x) + .03 * step(.02, -.06, x), np.abs(y) - .030), np.maximum(x - .150, -.075 - x))
        kn = np.sqrt((x - .160) ** 2 + y * y)
        seg = np.abs(((z - z0) / .040) % 1 - .5) * .040
        barrel = np.maximum(kn - .023, np.abs(z - z0) - .064)
        barrel = smax(barrel, -(np.maximum(.0170 - kn * .75, seg * 0 + .0025 - (.020 - seg))), .002)
        pin = np.maximum(kn - .012, np.abs(z - z0) - .082)
        leaf = np.maximum(np.maximum(np.abs(y) - .006, np.abs(z - z0 - .04) - .020), np.abs(x - .195) - .028) + .01 * noise(P, 30, 2)   # torn other leaf
        d = np.minimum(d, smin(np.minimum(strap + .4 * hammer(P, 1, 209), leaf), np.minimum(barrel, pin), .004))
    # grip: bar wound with shroud, ring pull as pommel
    a = np.arctan2(y, x)
    rr = np.sqrt(x * x + y * y)
    wind = ((z * 24 + a / (2 * np.pi)) % 1)
    g = np.maximum(rr - .0205 - .005 * wind - .002 * noise(P, 50, 2), np.abs(z - .01) - .285)
    neck = smax(np.maximum(np.abs(x) - .030 - .35 * np.maximum(z - .28, 0), np.abs(y) - .022), np.abs(z - .33) - .05, .01)
    pom = np.maximum(rr - .031, np.abs(z + .285) - .020)
    ring = np.sqrt((np.sqrt(x * x + (z + .345) ** 2) - .045) ** 2 + y * y) - .0105
    ring = smin(ring, np.maximum(np.maximum(np.abs(x) - .014, np.abs(y) - .017), np.abs(z + .30) - .020), .006)
    return np.minimum(smin(smin(d, neck, .01), pom, .006), np.minimum(g, ring + .3 * hammer(P, 1, 210)))


def save(n, v, fc, mat, bind, **extra):
    """relax the stair steps, measure curvature at two widths, store"""
    from scipy.sparse import coo_matrix
    e = np.vstack([fc[:, [0, 1]], fc[:, [1, 2]], fc[:, [2, 0]]])
    A = coo_matrix((np.ones(len(e), F), (e[:, 0], e[:, 1])), (len(v),) * 2).tocsr()
    A = A + A.T
    A.data[:] = 1
    smooth = lambda x, k: x if k == 0 else smooth(A @ x / deg, k - 1)
    deg = np.asarray(A.sum(1), F)
    v = lerp(v, smooth(v, 1), F(.6))
    nr = np.zeros_like(v)
    fn = np.cross(v[fc[:, 1]] - v[fc[:, 0]], v[fc[:, 2]] - v[fc[:, 0]])
    for i in range(3):
        for k in range(3):
            nr[:, k] += np.bincount(fc[:, i], fn[:, k], len(v)).astype(F)
    nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-12
    curv = np.stack([((v - smooth(v, k)) * nr).sum(1) for k in (6, 40)], 1)      # fine and broad curvature, metres
    np.savez(f'/tmp/bl/w/{n}.npz', v=F(v), f=fc.astype(np.int32), curv=F(curv), mat=mat, bind=bind, **extra)


if __name__ == '__main__':
    todo = sys.argv[1:] or list(PARTS)
    for n in [p for p in PARTS if any(p.startswith(t) for t in todo)]:
        f, mat, bind, lo, hi, h = PARTS[n]
        t = time.time()
        v, fc = mesh(f, lo, hi, h)
        a, b, c = v[fc[:, 0]], v[fc[:, 1]], v[fc[:, 2]]
        if np.einsum('ij,ij->', a, np.cross(b, c)) < 0:
            fc = fc[:, ::-1]
        # drop floating crumbs
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        _, lab = connected_components(coo_matrix((np.ones(len(fc)), (fc[:, 0], fc[:, 1])), (len(v),) * 2), False)
        cnt = np.bincount(lab)
        keep = cnt[lab] > max(150, 0 if n in ('rivets',) else cnt.max() * .004) if n != 'rivets' else np.ones(len(v), bool)
        new = np.cumsum(keep) - 1
        fc = new[fc[keep[fc[:, 0]]]]
        save(n, v[keep], fc, mat, bind)
        print(f'{n:16s}{len(fc) // 1000:6d}k tris {time.time() - t:5.1f}s z {v[:, 2].min():.2f}..{v[:, 2].max():.2f}', flush=True)
