"""Weapons dropped by the hall monsters, plus the gloved hand that holds them.
Usage: python weapons.py [Wickhook HoundsFang Emberjaw GripHand]   (all when none is named; Potion too)

Modelled upright: grip at the origin, striking end +Z, cutting side -Y. Exported for Unity with the
striking end +Z, the cutting side +Y and the same grip point, so hand and weapon share one parent."""
import json, os, sys
import numpy as np
from monster_kit import *

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../Assets/_Project/Art/Weapons'); TMP = '/tmp/wp'; SIZE = 1024; EMI = 6.0
EMBER, CYAN = srgb(255, 104, 22), srgb(50, 195, 255)
INFO = {
    'Wickhook': dict(name='Wickhook', monster='Skrag', damageBonus=4, description="Skrag's hook. The ember in the cage never goes out."),
    'HoundsFang': dict(name="Hound's Fang", monster='Vesk', damageBonus=6, description="A fang from Vesk's mask, still cold and still sharp."),
    'Emberjaw': dict(name='Emberjaw', monster='Whelp', damageBonus=9, description="Half a dragon's jaw. Heavy, hot and full of teeth."),
    'Cinderclaw': dict(name='Cinderclaw', monster='Cinderhide', type='claw gauntlet', damageBonus=8, effect='burn', description="Three of Cinderhide's claws set in a plate of its crust. They stay hot for days."),
}


# ---------------------------------------------------------------- shapes
def ribbon(pts, w):
    """Outline of a blade in the YZ plane from its centre line and half widths."""
    S = spline(np.column_stack([pts, w]), 8); c, w = S[:, :2], np.maximum(S[:, 2:], .0004); t = norm(np.gradient(c, axis=0)); n = np.column_stack([t[:, 1], -t[:, 0]])
    return np.vstack([c + n * w, (c - n * w)[::-1]])


def slab(P, t, bevel):
    """Flat blade: outline P, half thickness t, ground down to a sharp edge at the given slope."""
    g = polygon2d(P); k = np.hypot(1, bevel)
    return lambda p: (np.abs(p[..., 0]) - np.minimum(t, -g(p[..., 1], p[..., 2]) * bevel)) / k


def chunk(half, seed, n=9):
    """Broken plate: random half-spaces inside a flattened box."""
    g = np.random.default_rng(seed); N = norm(np.vstack([norm(g.normal(0, 1, (n, 3))), [(0, 0, 1), (0, 0, -1)]])).astype(F32); D = np.append(g.uniform(.8, 1.0, n), [.8, 1]).astype(F32); h = A(*half); L = 1 / np.linalg.norm(N / h, axis=1)
    return lambda p: np.maximum(((p / h @ N.T - D) * L).max(-1), (np.abs(p) - h).max(-1))


def helix(r, z0, z1, turns, wire):
    a = np.linspace(0, turns * 2 * np.pi, int(turns * 9)); return tube(np.column_stack([r * np.cos(a), r * np.sin(a), np.linspace(z0, z1, len(a))]), wire, 1)


def ring(c, r, wire, R=np.eye(3), n=14):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); return tube(A(*c) + np.column_stack([np.cos(a), np.sin(a), a * 0]) @ R.T * r, wire, 3, closed=True)


def grip(core=.0135, z0=-.062, z1=.060, wire=.0042):
    f = Field(); f.add(tube([(0, 0, z0), (0, 0, z1)], core, 1)); f.add(helix(core + .0012, z0 + .004, z1 - .004, (z1 - z0) / .0088, wire), .0015); return f


# ---------------------------------------------------------------- paint
def hard(s, field, base, alt, dirt, rough, metal=0., wear=None, sc=30, dist=.02):
    """Two-tone noise, dirty creases and worn edges."""
    n, m = noise(s.V, sc, 3), noise(s.V + 3, sc * 5, 2); c0, c1 = s.cavity((.0012, .004)); ao = s.ao(field, dist); e = np.clip(c0 * 1.5 + .5 * m * (c0 > .1), 0, 1); cav = np.clip(-c0 - c1 * .6, 0, 1)
    col = mix(mix(srgb(*base), srgb(*alt), sstep(-.3, .5, n)), srgb(*dirt), np.clip(cav + (1 - ao) * .7, 0, 1) * .9) * (1 + .25 * m)[:, None]; r = rough + .15 * m + .2 * cav
    if wear: col = mix(col, srgb(*wear), e); r = r - .2 * e
    return np.clip(col, 0, 1), np.column_stack([ao, np.clip(r, .3, 1), metal * (1 - .8 * cav)]), np.zeros((len(n), 3))


def cracks(V, size, width, seed, squash=(1, 1, 1)):
    W = V + np.stack([noise(V + 9 * i, 45, 2) for i in range(3)], 1) * size * .22; a, b, _ = voronoi(W, size, seed, squash); return np.exp(-((b - a) / width) ** 2)


def facets(s, size, amp, seed, stretch=(1, .6, .45)):
    """Chipped-glass planes."""
    a, b, c = voronoi(s.V, size, seed, stretch); g = np.random.default_rng(seed); n = np.maximum(np.bincount(c), 1); T = g.normal(0, 1, (len(n), 3)); ph = (s.V * T[c]).sum(1); ph -= (np.bincount(c, ph) / n)[c]
    return amp * np.clip(ph / size, -1, 1)


def wood(s, f): return hard(s, f, (74, 50, 32), (44, 29, 19), (12, 8, 6), .72, wear=(122, 90, 62), sc=60)
def cord(s, f): return hard(s, f, (92, 72, 50), (58, 43, 30), (14, 10, 7), .85, wear=(136, 112, 82), sc=70)
def hide(s, f): return hard(s, f, (38, 31, 30), (24, 20, 21), (6, 5, 5), .62, wear=(88, 72, 62), sc=60)
def iron(s, f): return hard(s, f, (74, 76, 82), (52, 47, 45), (18, 13, 11), .48, .85, (168, 172, 180), 45)
def bone(s, f): return hard(s, f, (206, 190, 160), (164, 140, 106), (52, 36, 26), .52, wear=(236, 226, 204), sc=35)


# ---------------------------------------------------------------- weapons: part -> (field, bounds, triangles, sculpt, paint)
def wickhook():
    haft = Field(); haft.add(tube([(.001, 0, -.135), (-.001, .002, -.03), (0, 0, .08), (.001, -.002, .18), (0, 0, .285)], [.0155, .0135, .0135, .0145, .0155]))
    wrap = grip()
    met = Field(); met.add(frustum((0, 0, -.150), (0, 0, -.118), .0175, .0195), .002); met.add(ring((0, -.002, -.163), .0125, .0032, euler(0, 90)), .002)
    met.add(frustum((0, 0, .235), (0, 0, .262), .0185, .0195), .002); met.add(frustum((0, 0, .272), (0, 0, .286), .030, .036), .003); met.add(frustum((0, 0, .388), (0, 0, .402), .036, .026), .003); met.add(frustum((0, 0, .400), (0, 0, .432), .024, .017), .004)
    for i in range(5):
        a = 2 * np.pi * (i + .5) / 5; d = A(np.cos(a), np.sin(a), 0); met.add(tube([d * .031 + A(0, 0, .28), d * .042 + A(0, 0, .305), d * .044 + A(0, 0, .337), d * .042 + A(0, 0, .368), d * .031 + A(0, 0, .394)], .0042), .003)
    met.add(ring((0, 0, .337), .0435, .0030), .002)
    hk = Field(); hk.add(slab(ribbon([(.012, .418), (.020, .468), (-.012, .522), (-.075, .545), (-.140, .520), (-.180, .455), (-.186, .385), (-.172, .335)], [.016, .021, .026, .028, .025, .019, .011, .0004]), .0085, .62)); hk.add(slab(ribbon([(.012, .492), (.062, .520), (.104, .512)], [.022, .013, .0004]), .0085, .62), .006)
    em = Field(); [em.add(shard(a, b, r, 60 + i, 6), .001) for i, (a, b, r) in enumerate([((0, 0, .286), (.002, -.002, .384), .025), ((.006, .008, .288), (.020, .014, .350), .015), ((-.006, -.006, .288), (-.020, -.012, .358), .015)])]
    def hot(s, f):
        c, o, e = iron(s, f); heat = sstep(.12, 0, s.V[:, 2] - .415); k = cracks(s.V, .034, .0011, 4, (1, 1, .6)) * (.25 + .75 * heat) * sstep(-.35, .15, noise(s.V, 18)); return mix(c, srgb(20, 10, 8), k * .8), o, (k[:, None] * 5 + heat[:, None] * .18) * EMBER
    def glow(s, f):
        c, o, e = hard(s, f, (120, 42, 14), (70, 20, 8), (24, 8, 5), .5); k = cracks(s.V, .016, .0016, 2); return c, o * A(1, 1, 0), (.55 + .5 * noise(s.V, 60, 2) + 4 * k)[:, None] * EMBER
    return dict(wood=(haft, ((-.02, -.02, -.14), (.02, .02, .30)), 80, lambda s: s.push(.0005 * noise(s.V * A(1, 1, .12), 420, 2)), wood),
                wrap=(wrap, ((-.022, -.022, -.07), (.022, .022, .07)), 130, None, cord),
                metal=(met, ((-.055, -.055, -.185), (.055, .055, .44)), 780, lambda s: s.push(.0004 * noise(s.V, 160, 3)), iron),
                hook=(hk, ((-.012, -.21, .32), (.012, .12, .58)), 330, lambda s: s.push(.0007 * noise(s.V, 90, 3) + facets(s, .02, .0007, 3)), hot),
                ember=(em, ((-.045, -.045, .28), (.045, .045, .39)), 120, None, glow))


def houndsfang():
    b = Field(); b.add(slab(ribbon([(.0, .060), (.008, .13), (.012, .22), (.004, .31), (-.020, .39), (-.058, .462)], [.027, .031, .030, .026, .018, .0004]), .0125, .55))
    b.sub(tube([(.0125, .010, .10), (.0145, .016, .20), (.0135, .010, .28), (.012, .002, .33)], [.003, .0045, .0035, .001]), .003); b.sub(tube([(-.0125, .010, .10), (-.0145, .016, .20), (-.0135, .010, .28), (-.012, .002, .33)], [.003, .0045, .0035, .001]), .003)
    for i, (y, z) in enumerate([(-.024, .125), (-.022, .175), (-.021, .225), (-.026, .275)]): b.sub(ell((0, y - .003, z), (.03, .007, .010), euler(25)), .002)
    g = Field(); g.add(ell((0, 0, .066), (.021, .036, .015)), .004)
    for y, k in ((-1, 1), (1, .8)): g.add(tube([(0, .012 * y, .064), (0, .045 * y * k, .062), (0, .072 * y * k, .080), (0, .080 * y * k, .112)], [.013, .0125, .009, .0006]), .008)
    g.add(tube([(0, 0, -.066), (0, .002, -.088), (0, -.006, -.112), (0, -.020, -.130)], [.0165, .0165, .010, .0008]), .004)
    m = Field(); m.add(frustum((0, 0, -.074), (0, 0, -.060), .0195, .0195), .002); m.add(frustum((0, 0, .045), (0, 0, .055), .0195, .0205), .002)
    for z in (-.067, .050):
        for a in np.arange(6) * np.pi / 3: m.add(ell((.0195 * np.cos(a), .0195 * np.sin(a), z), (.004, .004, .004)), .001)
    def glass(s, f):
        t = sstep(.10, .19, s.V[:, 2] + .025 * noise(s.V, 40, 2)); c0, o0, _ = bone(s, f); c1, o1, _ = hard(s, f, (22, 24, 30), (40, 44, 54), (6, 6, 8), .42, wear=(150, 178, 200), sc=30)
        k = cracks(s.V, .040, .0013, 5, (1, 1, .55)) * sstep(-.25, .2, noise(s.V + 1, 16)) * sstep(.08, .15, s.V[:, 2]); c = mix(c0, c1, t); return mix(c, srgb(8, 20, 28), k * .8), mix(o0, o1, t), k[:, None] * 5 * CYAN
    return dict(blade=(b, ((-.018, -.09, .03), (.018, .05, .47)), 560, lambda s: s.push(facets(s, .022, .0011, 8) * sstep(.10, .19, s.V[:, 2]) + .0004 * noise(s.V * A(1, 1, .2), 260, 2)), glass),
                bone=(g, ((-.03, -.09, -.14), (.03, .08, .125)), 460, lambda s: s.push(.0005 * noise(s.V, 130, 3)), bone),
                wrap=(grip(.0140), ((-.022, -.022, -.07), (.022, .022, .07)), 130, None, hide),
                metal=(m, ((-.026, -.026, -.08), (.026, .026, .06)), 200, None, iron))


JAW = [(.004, .062), (.024, .140), (.034, .250), (.024, .380), (-.008, .490), (-.058, .575)]; JW = [.021, .034, .041, .042, .036, .006]
def emberjaw():
    S = spline(np.column_stack([JAW, JW]), 20); L = np.append(0, np.cumsum(np.linalg.norm(np.diff(S[:, :2], axis=0), axis=1))); L /= L[-1]; at = lambda t: np.array([np.interp(t, L, S[:, i]) for i in range(3)])
    j = Field(); j.add(slab(ribbon(JAW, JW), .019, 1.1)); j.add(tube([(0, y + w * .55, z) for (y, z), w in zip(JAW[:-1], JW)], [.013, .018, .021, .019, .013]), .012)     # thick rounded back
    t = Field(); gum = []
    for i, u in enumerate((.17, .27, .37, .47, .57, .67, .77, .87)):
        y, z, w = at(u); d = np.array(at(u + .02) - at(u - .02))[:2]; d /= np.hypot(*d); n = np.array([-d[1], d[0]]); l = (.040, .050, .044, .060, .046, .062, .048, .040)[i]; x = .004 * (-1) ** i
        p = np.array([y, z]) + n * w * .62; q = p + n * (w * .4 + l * .6) + d * .004; e = p + n * (w * .4 + l) + d * .020; r = .0105 + .06 * (l - .04); t.add(tube([(x, *p), (x, *((p + q) / 2)), (x, *q), (x, *e)], [r, r, r * .72, .0006]), .001); gum.append((x, *(np.array([y, z]) + n * w * .92)))
    h = Field()
    for u, l, r in ((.24, .040, .011), (.42, .056, .013), (.60, .046, .011)):
        y, z, w = at(u); d = np.array(at(u + .02) - at(u - .02))[:2]; d /= np.hypot(*d); n = np.array([d[1], -d[0]]); p = np.array([y, z]) + n * w * .7; h.add(tube([(0, *p), (0, *(p + n * (.012 + l * .6) + d * .012)), (0, *(p + n * (.012 + l) + d * .042))], [r * 1.25, r, .0006]), .001)
    k = Field(); k.add(ell((0, 0, .066), (.022, .026, .017)), .004); k.add(ell((0, .003, -.078), (.022, .026, .020)), .004); k.add(ell((0, -.012, -.088), (.015, .014, .012)), .008)
    def molten(s, f):
        c, o, _ = hard(s, f, (52, 46, 46), (30, 27, 29), (10, 7, 7), .66, wear=(128, 112, 102), sc=30); g = np.min([np.linalg.norm((s.V - A(*q)) * A(.6, 1, 1), axis=1) for q in gum], 0)
        k = cracks(s.V, .036, .0015, 9, (1, 1, .8)) * sstep(-.3, .15, noise(s.V + 4, 15)); q = np.exp(-(g / .014) ** 2) * (.55 + .45 * noise(s.V, 90, 2)); return mix(c, srgb(30, 8, 4), np.clip(k + q, 0, 1) * .8), o, (k * 5 + q * 1.6)[:, None] * EMBER
    def scales(s):
        V = s.V; a, b, _ = voronoi(V, .017, 6, (1, 1.2, .8)); s.push(.0022 * sstep(0, .006, b - a) * sstep(-.022, .016, V[:, 1] - np.interp(V[:, 2], [p[1] for p in JAW], [p[0] for p in JAW])) + .0007 * noise(V, 110, 3) - .0012 * cracks(V, .036, .0018, 9, (1, 1, .8)))
    def horn(s, f): c, o, e = hard(s, f, (44, 38, 38), (26, 23, 25), (8, 6, 6), .5, wear=(150, 132, 118), sc=50); return c, o, e
    return dict(jaw=(j, ((-.035, -.10, .03), (.035, .10, .60)), 520, scales, molten),
                teeth=(t, ((-.03, -.18, .05), (.03, .08, .64)), 420, lambda s: s.push(.0004 * noise(s.V * A(1, .2, 1), 300, 2)), bone),
                horns=(h, ((-.03, -.06, .1), (.03, .16, .56)), 150, lambda s: s.push(.0004 * noise(s.V, 200, 2)), horn),
                knobs=(k, ((-.03, -.035, -.11), (.03, .035, .09)), 200, lambda s: s.push(.0010 * noise(s.V, 90, 3)), bone),
                wrap=(grip(.0140), ((-.022, -.022, -.07), (.022, .022, .07)), 130, None, hide))


def griphand():
    """Right hand in a fitted glove. The forearm comes from behind and below; the knuckles face the cutting side."""
    g = Field(); K, plates = [], Field()
    for i, z in enumerate((.034, .0115, -.011, -.032)):                                          # index .. little finger
        r = (.0108, .0112, .0106, .0094)[i]; o = (0, -.003, -.001, .004)[i]; m, p, d, t = A(-.043, .006 + o, z + .003), A(-.027, -.031 + o * .5, z), A(.017, -.0285 + o * .3, z - .002), A(.0285, -.002, z - .003)
        g.add(tube([m, p], [r * 1.18, r * 1.08], 1), .006); g.add(tube([p, d], [r * 1.06, r], 1), .003); g.add(tube([d, t, A(.021, .013, z - .003)], [r, r * .95, r * .8], 2), .003); K.append((m, p, d, r))
        n = norm((m + p) / 2 * A(1, 1, 0)); plates.frame((m + p) / 2 + n * r * .95, axes(n, p - m)); plates.add(chunk((r * 1.02, .021, .0062), 30 + i), .001); plates.frame()
    g.add(tube([(-.041, .010, .030), (-.043, .012, .008), (-.040, .014, -.026)], [.0135, .0145, .012], 3), .010)                      # knuckle ridge
    g.add(ell((-.030, .040, .002), (.017, .040, .042), euler(0, 0, -16)), .014); g.add(ell((.000, .040, .014), (.019, .024, .026)), .014); g.add(ell((-.012, .038, -.026), (.020, .026, .018)), .012)      # palm, thumb ball, heel
    g.add(tube([(.002, .046, .020), (.024, .031, .036), (.031, .004, .047), (.022, -.018, .051)], [.0155, .0135, .0120, .0095], 4), .007)                        # thumb across the index finger
    wr, el = A(-.020, .092, -.022), A(-.030, .30, -.125); ax = norm(el - wr); g.add(tube([(-.024, .058, -.004), wr, wr + ax * .06], [.028, .0262, .031], 4), .016)
    g.sub(tube([(0, 0, -.09), (0, 0, .09)], .0150, 1), .002)
    P = lambda t: wr + ax * t; R = axes(ax, (0, 0, 1))
    sl = Field(); sl.add(tube([P(.045), P(.075), P(.13), P(.24)], [.041, .043, .044, .052], 4))
    st = Field(); st.add(ring(P(.018), .0285, .0050, R, 18), .002); st.add(ring(P(.026), .0290, .0050, R, 18), .002); st.add(ring(P(.078), .0445, .0050, R, 18), .002); st.add(ring(P(.087), .0445, .0050, R, 18), .002)
    pt = plates; pt.frame((-.0445, .046, .004), axes((-1, .25, .1), (0, 0, 1))); pt.add(chunk((.027, .031, .0085), 41), .001); pt.frame()
    def creases(s):
        L = [];
        for m, p, d, r in K:
            for q, h in ((p, norm(p - m) + norm(d - p)), (d, A(0, -1, 0))): L.append([q + A(a, b, z) for a, b, z in ((-.012, -.004, r * .9), (-.010, -.012, 0), (-.012, -.004, -r * .9))])
        s.push(s.strokes(L, .0016, .0010)); s.push(.0006 * noise(s.V, 110, 3) - .0006 * sstep(.35, .6, noise(s.V * A(1, 1, .5), 240, 2)))
    def folds(s):
        t = (s.V - wr) @ ax; s.push(.0022 * np.sin(t * 190 + 5 * noise(s.V, 14, 2)) * sstep(.09, .13, t) + .0008 * noise(s.V, 30, 2))
    def plate(s, f): c, o, _ = hard(s, f, (30, 32, 38), (48, 52, 62), (7, 7, 9), .42, wear=(142, 158, 176), sc=60); k = cracks(s.V, .020, .0010, 3) * sstep(-.1, .25, noise(s.V, 40)); return c, o, k[:, None] * 2.5 * CYAN
    return dict(glove=(g, ((-.075, -.06, -.09), (.055, .18, .08)), 830, creases, lambda s, f: hard(s, f, (40, 35, 35), (30, 27, 28), (8, 7, 7), .62, sc=14)),
                plates=(pt, ((-.075, -.06, -.06), (.03, .09, .06)), 190, lambda s: s.push(facets(s, .010, .0006, 2)), plate),
                sleeve=(sl, ((-.10, .08, -.20), (.05, .36, .06)), 230, folds, lambda s, f: hard(s, f, (34, 35, 42), (25, 26, 32), (7, 7, 9), .88, sc=12)),
                straps=(st, ((-.09, .05, -.13), (.05, .22, .04)), 220, None, hide))


def potion():
    """Recovery potion: ember-red glass in an iron collar, open so it can be drunk. The hand closes round the body."""
    g = Field(); g.add(tube([(0, 0, -.034), (0, 0, .020)], .0250, 1), .001); g.add(tube([(0, 0, .030), (0, 0, .050), (0, 0, .078)], [.0170, .0105, .0100], 3), .016); g.clip(lambda p: -.050 - p[..., 2], .004); g.sub(tube([(0, 0, .062), (0, 0, .095)], .0070, 1), .001)
    m = Field(); m.add(frustum((0, 0, .070), (0, 0, .079), .0128, .0136), .001); m.add(ring((0, 0, .045), .0122, .0020), .001); m.add(frustum((0, 0, -.056), (0, 0, -.045), .0215, .0235), .002)
    for i in range(3): a = 2 * np.pi * i / 3 + .5; d = A(np.cos(a), np.sin(a), 0); m.add(tube([d * .0225 + A(0, 0, -.050), d * .0262 + A(0, 0, -.030), d * .0262 + A(0, 0, .012), d * .0215 + A(0, 0, .032), d * .0122 + A(0, 0, .046)], .0017, 4), .001)
    def glass(s, f):
        n = noise(s.V * A(1, 1, .5), 60, 3); fill = sstep(.036, .030, s.V[:, 2] + .002 * n); k = cracks(s.V, .016, .0013, 7) * fill; z = np.zeros(len(n))
        return mix(srgb(70, 48, 46) * (1 - .85 * (np.hypot(s.V[:, 0], s.V[:, 1]) < .0078) * (s.V[:, 2] > .06))[:, None], mix(srgb(120, 12, 14), srgb(190, 30, 18), sstep(-.3, .6, n)), fill), np.column_stack([z + 1, .38 + .06 * n, z]), ((.30 + .35 * sstep(-.2, .7, n)) * fill + 1.6 * k)[:, None] * srgb(255, 46, 26)
    return dict(glass=(g, ((-.032, -.032, -.058), (.032, .032, .092)), 560, lambda s: s.push(.0002 * noise(s.V, 90, 2)), glass),
                metal=(m, ((-.032, -.032, -.062), (.032, .032, .084)), 700, lambda s: s.push(.0002 * noise(s.V, 200, 3)), iron))


def cinderclaw():
    """Punch-claw: grip along Z, a crust knuckle plate above the fist, three hooked obsidian claws forward (+Z) curving to the cutting side (-Y)."""
    c = Field()
    for i, x in enumerate((-.032, 0, .032)):
        L = (.26, .30, .27)[i]; c.add(tube([(x, .006, .085), (x * 1.1, .004, .085 + L * .35), (x * 1.15, -.012, .085 + L * .72), (x * 1.1, -.048, .085 + L)], [.017, .015, .0095, .0006], 6, squash=((1, 0, 0), .62)), .003)
    pl = Field(); pl.frame((0, .004, .072)); pl.add(chunk((.062, .030, .026), 3, 11), .002)
    pl.frame((0, .0, .0)); pl.add(tube([(.0, .03, .075), (0, .052, .04), (0, .055, -.02), (0, .026, -.066)], [.012, .010, .009, .010], squash=((1, 0, 0), .55)), .004)        # knuckle bow
    k = Field(); k.add(ell((0, 0, -.074), (.019, .019, .016)), .004); k.add(ell((0, 0, -.092), (.011, .011, .011)), .004)
    def obsidian(s, f):
        c, o, _ = hard(s, f, (18, 16, 18), (34, 30, 32), (6, 5, 5), .35, wear=(120, 112, 110), sc=40); k_ = cracks(s.V, .034, .0011, 4, (1, 1, .6)) * sstep(.15, .45, noise(s.V + 2, 18)); root = sstep(.12, .09, s.V[:, 2])
        return mix(c, srgb(60, 14, 4), np.clip(k_ + root * .6, 0, 1)), o, (k_ * 4 + root ** 2 * 3)[:, None] * EMBER
    def crust(s, f):
        c, o, _ = hard(s, f, (40, 36, 34), (24, 22, 22), (8, 6, 6), .78, wear=(130, 120, 112), sc=35); k_ = cracks(s.V, .026, .0010, 7) * sstep(-.1, .3, noise(s.V + 5, 20)); return mix(c, srgb(70, 18, 6), k_), o, (k_ * 3)[:, None] * EMBER
    def gem(s, f): c, o, _ = hard(s, f, (60, 20, 8), (40, 10, 4), (10, 4, 2), .3, sc=40); return c, o, (1.5 + noise(s.V, 60, 2))[:, None] * EMBER * 1.5
    return dict(claws=(c, ((-.06, -.08, .06), (.06, .03, .40)), 620, lambda s: s.push(facets(s, .016, .0008, 5) * sstep(.12, .2, s.V[:, 2])), obsidian),
                plate=(pl, ((-.08, -.05, -.09), (.08, .09, .12)), 520, lambda s: s.push(.0008 * noise(s.V, 120, 3) - .0012 * cracks(s.V, .022, .0016, 7)), crust),
                wrap=(grip(.0140), ((-.022, -.022, -.07), (.022, .022, .07)), 130, None, hide), pommel=(k, ((-.025, -.025, -.11), (.025, .025, -.055)), 160, None, gem))


BUMP = dict(wood=(('noise', 700, .0002),), wrap=(('noise', 1400, .0003),), metal=(('noise', 700, .0002),), hook=(('noise', 700, .0002),), glove=(('cells', 1100, .0002),), sleeve=(('noise', 1500, .0002),), straps=(('cells', 1100, .0002),), jaw=(('noise', 900, .0003),))


def make(name):
    import bpy
    from PIL import Image
    tmp, out = f'{TMP}/{name}', f'{ROOT}/{name}'; os.makedirs(tmp, exist_ok=True); os.makedirs(out, exist_ok=True); parts = globals()[name.lower()](); budget = {}
    for p, (f, (lo, hi), tris, shape, paint) in parts.items():
        s = f.mesh(lo, hi, .0008); s.F = s.F[:, ::-1].copy(); s.relax(1)
        if shape: shape(s)
        save_part(f'{tmp}/{p}.npz', s, *paint(s, f)); budget[p] = tris
    low = game_mesh(tmp, budget, margin=.003)
    def high(ps): reset(); return [load_part(f'{tmp}/{p}.npz', material(p, bump=BUMP.get(p, ())), p) for p in ps]
    maps, used = bake_maps(low, [[p] for p in parts], high, SIZE, cage=.004, emi_scale=EMI, ao_dist=.03)
    enc = lambda x: np.where(x < .0031308, x * 12.92, 1.055 * np.clip(x, 1e-6, 1) ** (1 / 2.4) - .055); orm = np.clip(maps['orm'], 0, 1); save = lambda a, k: Image.fromarray((np.clip(a[::-1], 0, 1) * 255 + .5).astype(np.uint8)).save(f'{out}/T_{name}_{k}.png')
    save(enc(np.clip(maps['base'], 0, 1) * (.55 + .45 * orm[..., :1])), 'BaseColor'); save(maps['normal'], 'Normal'); save(enc(np.clip(maps['emission'], 0, 1)), 'Emission')
    save(np.dstack([orm[..., 2]] * 3 + [np.minimum(1 - orm[..., 1], .55)]), 'MetallicSmoothness')                       # smoother than this bleaches out close to the camera
    reset(); o = join_low([(l[0] * A(-1, 1, 1) @ np.array([[1, 0, 0], [0, 0, -1], [0, -1, 0]], F32), l[1], l[2]) for l in low.values()], name); o.data.materials.append(bpy.data.materials.new('M_' + name)); export_fbx([o], f'{out}/{name}.fbx')
    if name in INFO: json.dump(dict(id=name, **INFO[name]), open(f'{out}/{name}.json', 'w'), indent=2)
    V = np.vstack([l[0] for l in low.values()]); print(name, 'tris', len(o.data.polygons), 'atlas', round(used, 2), 'length', round(float(np.ptp(V[:, 2])), 3), 'reach', round(float(V[:, 2].max()), 3))


if __name__ == '__main__':
    for n in sys.argv[1:] or [*INFO, 'GripHand', 'Potion']: make(n)
