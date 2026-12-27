"""Cinderhide, the magma bear. Usage: python cinderhide.py build body,small,tufts,shards,floor | clay view | render hero|face scale spp | bake
Sculpted at game size (metres, Z up, facing -Y) on four legs. Charcoal crust plates over molten cracks, ember fur clumps, obsidian claws."""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hall_kit import *

TMP = os.environ.get('CH_TMP', '/tmp/ch'); Q = float(os.environ.get('Q', 1)); OUT = os.path.join(HERE, 'Cinderhide')
LO, HI = (-.62, -1.72, -.02), (.62, 1.02, 1.62)
# joints (side s: x * s)
FORE = dict(S=(.30, -.55, 1.00), E=(.33, -.38, .57), W=(.30, -.58, .18), P=(.30, -.68, .065))
HIND = dict(H=(.25, .60, .93), K=(.30, .36, .54), A=(.28, .70, .19), P=(.28, .55, .06))
SPINE = [(0, .84, .97), (0, .62, 1.05), (0, .30, 1.10), (0, -.05, 1.18), (0, -.40, 1.32), (0, -.68, 1.25), (0, -.90, 1.17), (0, -1.08, 1.14)]
HO = A(0, -1.10, 1.13)
EYE = (.095, -1.246, 1.188); ER = .025
JAW_HINGE = (.125, -1.05, 1.055)
sx = lambda p, s: A(p[0] * s, p[1], p[2])
HK, HC = 1.22, A(0, -1.0, 1.12)                                                             # head is sculpted in these coordinates, then scaled about the neck
hs = lambda p: HC + (A(*p) - HC) * HK; hinv = lambda V: HC + (V - HC) / HK
IN_HEAD = lambda V: -.97 - V[:, 1] - .25 * (V[:, 2] - 1.15).clip(0)                         # > 0 on the finer head mesh


def leg(f, a, b, ra, rb, k=.06, n=4):
    f.add(tube([a, (A(*a) + A(*b)) / 2, b], [ra, (ra + rb) / 2 * 1.04, rb], n), k)


def paw(f, c, fwd, s, claws, big):
    """Broad pad with five toes; claws are collected for their own part."""
    c, fwd = A(*c), norm(A(*fwd)); rt = A(-fwd[1], fwd[0], 0) * s; L = .17 if big else .15
    f.add(ell(c + A(0, 0, .01), (.135, .17, .075), axes(A(0, 0, 1), fwd)), .05)
    for i, a in enumerate(np.linspace(-1, 1, 5)):
        base = c + fwd * (.12 - .025 * abs(a) ** 2) + rt * a * .095 * (1 if big else .9) + A(0, 0, .015); tip = base + fwd * .05 + rt * a * .02 - A(0, 0, .02)
        f.add(tube([base - fwd * .03, base, tip], [.04, .037, .03]), .025)
        Lc = (.12 if big else .075) * (1 - .15 * abs(a)); up = A(0, 0, 1)
        claws.append(([tip - fwd * .01 + up * .012, tip + fwd * Lc * .45 + up * .01, tip + fwd * Lc * .85 - up * .03, tip + fwd * Lc * 1.0 - up * .075], [.021, .019, .012, .002], up))


def body(f, claws):
    f.frame()
    f.add(ell((0, -.30, 1.00), (.40, .55, .40)), .02)                                         # rib cage
    f.add(ell((0, -.55, .86), (.33, .30, .34)), .16)                                          # deep chest
    f.add(ell((0, .14, .92), (.37, .46, .33)), .22)                                           # belly
    f.add(ell((0, .58, .97), (.33, .32, .33)), .20)                                           # rump
    f.add(ell((0, -.42, 1.25), (.27, .38, .18)), .18)                                         # shoulder hump
    f.add(tube([(0, -.52, 1.15), (0, -.78, 1.13), (0, -1.0, 1.11)], [.31, .26, .21]), .14)   # neck
    f.add(ell((0, .05, .70), (.27, .38, .12)), .2)                                            # sagging belly
    f.add(tube([(0, .80, .98), (0, .90, .93)], [.075, .04]), .06)                             # tail stub
    f.frame(mirror=True)
    S, E_, W, P = (A(*FORE[k]) for k in 'SEWP')
    f.add(ell(S + A(-.02, .02, .06), (.17, .25, .28), euler(x=-15)), .10)                     # shoulder mass
    leg(f, S, E_, .17, .13, .08); f.add(ell(E_ + A(0, .05, .02), (.10, .09, .10)), .05)      # upper arm, elbow
    leg(f, E_, W, .135, .095, .06); f.add(tube([E_ + A(.0, -.08, -.03), W + A(0, -.04, .10)], [.10, .065]), .07)    # forearm, front muscle
    f.add(ell(W + A(0, -.02, 0), (.10, .085, .09)), .05)
    H, K, Ah, Ph = (A(*HIND[k]) for k in 'HKAP')
    f.add(ell(A(.23, .64, .80), (.17, .24, .30)), .12)                                        # ham
    leg(f, H, K, .21, .14, .08); leg(f, K, Ah, .12, .08, .05); f.add(ell(Ah + A(0, .02, -.02), (.075, .07, .09)), .04)
    f.add(tube([Ah + A(0, .03, -.08), Ph + A(0, .02, .0)], [.07, .08]), .05)
    f.frame()
    for s in (1, -1):
        paw(f, sx(FORE['P'], s), (s * .12, -1, 0), s, claws, True); paw(f, sx(HIND['P'], s) + A(0, -.02, 0), (s * .1, -1, 0), s, claws, False)
    f.sub(lambda p: p[..., 2] - .0, .01)                                                     # flat on the floor


def head(f):
    f.frame(HC * (1 - HK), np.eye(3), HK, True)
    f.add(ell((0, -1.06, 1.18), (.20, .22, .17)), .02)                                        # cranium
    f.add(ell((.12, -1.12, 1.09), (.12, .14, .11)), .10)                                      # jowls
    f.add(tube([(0, -1.15, 1.13), (0, -1.28, 1.09), (0, -1.37, 1.065)], [.135, .118, .10], 5, squash=((0, 0, 1), .85)), .09)      # muzzle
    f.add(ell((0, -1.395, 1.08), (.088, .052, .056)), .03); f.sub(ell((.036, -1.443, 1.068), (.018, .012, .012)), .008)          # nose pad, nostrils
    f.add(tube([(.02, -1.26, 1.212), (.09, -1.255, 1.248), (.165, -1.17, 1.238)], [.032, .044, .03]), .04)       # brow ridge, angry V
    f.add(tube([(.0, -1.24, 1.21), (.0, -1.12, 1.29), (0, -.98, 1.32)], [.03, .05, .05]), .06)                      # sagittal crest
    f.add(tube([(.13, -1.15, 1.10), (.17, -1.02, 1.12)], [.06, .05]), .06)                   # cheekbone
    f.sub(ell(EYE, (.056, .046, .034), euler(y=-20)), .02)                                   # socket
    f.add(ell(EYE, (ER * 1.25,) * 3), .012)
    f.add(tube([(.06, -1.262, 1.21), (.095, -1.27, 1.224), (.13, -1.235, 1.212)], [.012, .014, .01]), .012)        # upper lid
    f.sub(ell(EYE, (ER * 1.02,) * 3), .004); ed = norm(A(.45, -1, .05)); f.sub(ell(A(*EYE) + ed * ER * 1.15, (ER * 1.25, ER * .9, ER * .78), axes(ed, (0, 0, 1))), .006)       # almond opening
    # snarl: wrinkled upper lip pulled up over the fangs
    f.add(tube([(.045, -1.35, 1.0), (.09, -1.29, 1.0), (.12, -1.20, 1.01), (.135, -1.11, 1.03)], [.032, .036, .033, .026]), .03)
    f.add(tube([(0, -1.375, 1.0), (.045, -1.35, .995)], [.03, .032]), .02)
    # lower jaw, hanging open
    f.add(tube([JAW_HINGE, (.11, -1.17, .955), (.06, -1.27, .89), (0, -1.30, .878)], [.07, .062, .055, .052]), .04)
    f.add(ell((0, -1.29, .866), (.06, .045, .036)), .03)
    f.add(tube([(.06, -1.23, .918), (.095, -1.13, .965), (.12, -1.06, .995)], [.021, .023, .02]), .02)              # lower lip
    f.sub(ell((0, -1.20, .965), (.10, .16, .05), euler(x=14)), .025)                         # mouth
    f.add(ell((0, -1.16, .925), (.065, .12, .022), euler(x=14)), .02)                           # tongue
    f.add(ell((.155, -1.0, 1.335), (.075, .045, .08), euler(y=-25)), .04)                         # ear
    f.sub(ell((.162, -1.03, 1.345), (.045, .03, .055), euler(y=-25)), .015)


def tuft_guides():
    """Ember fur coat: flat clumps sampled on the raw body surface over the neck, shoulders and back (Poisson spacing), plus a crest of
    flame-like clumps on the hump. Returns [(root, dir, length, radius)]; roots are already on the surface."""
    g = np.random.default_rng(5); z = np.load(TMP + '/raw_body.npz'); V = z['V']; N = Sculpt(V, z['F']).normals(); N = -N if (N[np.argmax(V[:, 2])][2] < 0) else N
    coat = (V[:, 2] > 1.02 - .25 * sstep(-.5, -.9, V[:, 1])) & (V[:, 1] < .35) | ((V[:, 1] < -.62) & (V[:, 2] > .80))
    coat &= ~((np.abs(V[:, 0]) > .30) & (V[:, 2] < 1.0)); i = np.flatnonzero(coat); i = i[g.permutation(len(i))]; T = []
    tree = None
    for k in i[:60000]:
        if not T or np.min(np.linalg.norm(V[T[-400:]] - V[k], axis=1)) > .05: T.append(k)
        if len(T) > 420: break
    T = np.array(T); p, n = V[T], N[T]
    d = flow_dir(p, n, [((0, -1.0, 1.2), (0, .8, 1.0)), ((.22, -.85, 1.2), (.34, -.5, .85)), ((-.22, -.85, 1.2), (-.34, -.5, .85))], .35, .3)
    R = [(p[j], norm(d[j] + n[j] * .35 + g.normal(0, .12, 3)), .13 * g.uniform(.7, 1.3) * (1.25 if p[j][1] < -.6 else 1), .026 * g.uniform(.8, 1.2)) for j in range(len(T))]
    for j in np.flatnonzero((np.abs(p[:, 0]) < .12) & (p[:, 1] > -.62) & (p[:, 1] < -.1)):
        R.append((p[j], norm(A(0, .55, 1) + g.normal(0, .15, 3)), .22 * g.uniform(.7, 1.2), .038))
    return R


def tufts_field(bf):
    f = Field(); out = []
    for q, d, L, r in tuft_guides():
        e = np.eye(3, dtype=F32) * .004; n = norm(np.array([bf(q[None] + e[i])[0] - bf(q[None] - e[i])[0] for i in range(3)])); dd = norm(d + n * .25)
        t = np.linspace(0, 1, 4)[:, None]; pts = q - n * .015 + dd * t * L - A(0, 0, 1) * (t ** 2) * L * .3 + n * (t ** 2.5) * L * .2
        f.add(tube(pts, [r, r * .95, r * .55, r * .06], 5, squash=(n, .55)), .02); out.append((q, dd, L))
    return f, out


def shard_list():
    """Obsidian crust spikes: row along the hump and spine, two broken horns over the brow, a few on the elbows."""
    g = np.random.default_rng(3); S = []
    for i, y in enumerate(np.linspace(-.62, .45, 13)):
        z = np.interp(y, [-.62, -.40, -.05, .3, .45], [1.36, 1.45, 1.31, 1.24, 1.20]); L = np.interp(y, [-.62, -.40, .45], [.16, .30, .08]) * g.uniform(.75, 1.1)
        for s in ((-1, 1) if i % 2 else (0,)):
            b = A(s * .05, y, z - .06); d = norm(A(s * .35 + g.normal(0, .08), .55, 1)); S.append((b, b + d * L, L * .17))
    for s in (-1, 1):
        b = hs((s * .085, -1.13, 1.27)); S.append((b, b + norm(A(s * .5, .7, .55)) * .15, .032))
        b = hs((s * .13, -1.06, 1.28)); S.append((b, b + norm(A(s * .7, .6, .3)) * .09, .024))
        b = sx(FORE['E'], s) + A(s * .08, .08, .03); S.append((b, b + norm(A(s * .6, .7, .1)) * .10, .028))
    return S


def flesh_field():
    f = Field(); claws = []; body(f, claws); head(f); return f, claws


def crust(s, V, N, scale, seed, lava_bias, amp=1.0, fw=.0035):
    """Charcoal plates over molten cracks. Returns displacement, crack line, plate id, ash edge, heat."""
    W = V + np.stack([noise(V + 9 * i, 11, 2) for i in range(3)], 1) * .018
    a1, a2, cid = voronoi(W, scale, seed); gap = a2 - a1; crack = np.exp(-(gap / max(.0075 * scale / .09, .0055)) ** 2)
    fine1, fine2, _ = voronoi(W * 1.0 + 3, scale * .35, seed + 1); fcrack = np.exp(-((fine2 - fine1) / fw) ** 2) * sstep(.1, .5, noise(V + 7, 9, 2))
    tilt = np.random.default_rng(seed).normal(0, 1, (cid.max() + 1, 3)); ph = (V * tilt[cid]).sum(1); ph -= np.bincount(cid, ph)[cid] / np.maximum(np.bincount(cid), 1)[cid]
    lift = np.random.default_rng(seed + 3).uniform(.4, 1, cid.max() + 1)[cid]
    lava = np.clip(sstep(-.15, .55, noise(V * (1, 1, 1.3), 3.2, 3) + lava_bias(V, N)), 0, 1)                     # turbulence: where the crust is open
    edge = sstep(.010, .002, gap) * (1 - crack)
    d = amp * .009 * lift * sstep(.0, .016, gap) + ph.clip(-.03, .03) * .12 - amp * .02 * crack * (.5 + .5 * lava) - amp * .003 * fcrack + .0016 * noise(V, 60, 2) + .0007 * noise(V, 180, 2)
    return d, crack, fcrack, cid, edge, lava


def lava_bias(V, N):
    """More glow underneath, on the chest, inner legs, throat and joints; mostly closed crust on top."""
    under = sstep(.2, -.6, N[:, 2]) * .45; chest = .35 * np.exp(-((V[:, 1] + .6) / .25) ** 2) * sstep(1.1, .7, V[:, 2])
    j = np.min([np.linalg.norm(V - sx(p, s), axis=1) for s in (-1, 1) for p in (FORE['E'], FORE['W'], HIND['K'], HIND['A'])], 0); return under + chest + .35 * sstep(.14, .05, j) - .45 * sstep(1.2, 1.35, V[:, 2]) - .42


def paint_crust(V, N, crack, fcrack, edge, lava, c0, c1, ao, fur):
    n1, n2, n3 = noise(V, 6, 3), noise(V + 5, 22, 3), noise(V + 9, 90, 2)
    col = mix(srgb(30, 27, 26), srgb(52, 47, 44), sstep(-.4, .5, n1)); col = mix(col, srgb(18, 17, 18), .5 * sstep(.1, .6, n2))      # charcoal
    ash = np.clip(edge * .8 + np.clip(c0, 0, 1) * .6, 0, 1) * sstep(-.2, .4, noise(V + 3, 30, 2) + .3); col = mix(col, srgb(118, 110, 102), ash * .55)        # edge wear: ash on plate rims
    glass = sstep(.35, .7, noise(V + 11, 14, 2)) * (1 - ash)                                                                    # obsidian patches (splat)
    heat = np.clip(crack * 1.8 - .2, 0, 1) * lava; hb = sstep(.02, .0, (1 - crack) * .02) * 0
    col = mix(col, srgb(96, 34, 14), np.clip(heat * .9 + fcrack * lava * .5, 0, 1)); col = mix(col, srgb(26, 22, 21), fur)
    cav = np.clip(-c0 * 1.2 - c1 * .5, 0, 1); col = mix(col, col * .45, cav * (1 - heat)) * (1 + .18 * n3)[:, None] * (.55 + .45 * sstep(0, .35, V[:, 2]))[:, None]
    rough = .78 + .1 * n2 - .45 * glass - .2 * ash * 0 + .1 * cav; rough = rough * (1 - heat) + .5 * heat; rough = rough * (1 - fur) + .62 * fur
    hot = (np.clip(crack * 1.5 - .35, 0, 1) ** 1.6) * lava; core = sstep(.6, .95, crack) * lava
    emi = hot[:, None] * srgb(255, 80, 16) * 1.5 + core[:, None] * srgb(255, 160, 50) * 1.2 + (fcrack * lava * .5)[:, None] * srgb(255, 70, 10) * .8
    emi += (sstep(.35, .9, lava) * .05 * (1 - fur) * (1 - crack))[:, None] * srgb(255, 60, 10)                                # dull heat under thin crust (subsurface glow)
    return col, np.column_stack([ao, np.clip(rough, .15, 1), 0 * ao]), emi


def build_body():
    f, claws = flesh_field(); np.savez(TMP + '/clawpts.npz', P=np.array([c[0] for c in claws]), R=np.array([c[1] for c in claws]), U=np.array([c[2] for c in claws]))
    for name, h in (('body', .0042), ('head', .0020)):
        raw = f'{TMP}/raw_{name}.npz'
        if not os.path.exists(raw):
            s = f.mesh(LO, HI, h * Q) if name == 'body' else f.mesh((-.38, -1.72, .72), (.38, -.88, 1.52), h * Q); s = s.keep(IN_HEAD(s.V) > -.03 if name == 'head' else IN_HEAD(s.V) < .03); s.relax(1); np.savez(raw, V=s.V, F=s.F)
    tf, tpts = tufts_field(f); roots = np.array([q for q, _, _ in tpts])
    for name, h in (('body', .0042), ('head', .0020)):
        if os.environ.get('ONLY', name) != name: continue
        z = np.load(f'{TMP}/raw_{name}.npz'); s = Sculpt(z['V'], z['F'])
        V = s.V.copy(); N = s.normals(); print('meshed', name, len(V), round(time.time() - t0), flush=True)
        hd = name == 'head'; Vh = hinv(V) if hd else V
        fur = sstep(.09, .03, cKDTree(roots).query(V)[0]); fur = np.maximum(fur, sstep(.07, .0, -IN_HEAD(V) - .02) * sstep(1.05, 1.15, V[:, 2]) * .0)
        scale = .062 - .022 * sstep(.6, .25, V[:, 2]) - .02 * hd
        d, crack, fcrack, cid, edge, lava = crust(s, V, N, .095 if not hd else .065, 7, lava_bias, 1 if not hd else .65, .004 if not hd else .0028)
        if hd:                                                                                    # face: smaller plates, no plates round the eyes, nose and lips
            soft = np.maximum.reduce([sstep(.07, .035, np.linalg.norm(Vh - sx(EYE, 1), axis=1)), sstep(.07, .035, np.linalg.norm(Vh - sx(EYE, -1), axis=1)), sstep(-1.26, -1.32, Vh[:, 1]), sstep(.06, .02, np.abs(Vh[:, 2] - .965)) * (Vh[:, 1] < -1.12) * (np.abs(Vh[:, 0]) < .14)])
            eyeball = np.minimum(np.linalg.norm(Vh - sx(EYE, 1), axis=1), np.linalg.norm(Vh - sx(EYE, -1), axis=1)); soft = np.maximum(soft, sstep(ER * 1.9, ER * 1.3, eyeball))
            d *= 1 - soft; crack *= 1 - soft; edge *= 1 - soft; d += soft * sstep(ER * 1.3, ER * 2.0, eyeball) * (.004 * noise(V * (1, 2.5, 1), 60, 2) + .0015 * noise(V, 200, 1) - .003 * np.clip(fcrack * 2, 0, 1))
        # grooming: combed fur strokes around the ember clumps (baked into the normal map in the game)
        gdir = flow_dir(V, N, [((0, -1.0, 1.2), (0, .8, 1.0)), ((.2, -.85, 1.2), (.32, -.6, .9)), ((-.2, -.85, 1.2), (-.32, -.6, .9))], .3, .3)
        comb = noise(V - gdir * (V * gdir).sum(1, keepdims=True) * .9, 160, 2) * .0018 + noise(V - gdir * (V * gdir).sum(1, keepdims=True) * .9, 60, 1) * .002
        d = d * (1 - fur) + fur * (comb + .006)
        # wrinkles of the snarl, brow furrows
        if hd:
            lines = [[(s * .03, -1.335, 1.04), (s * .07, -1.31, 1.05), (s * .105, -1.28, 1.04)] for s in (-1, 1)] + [[(s * .0, -1.23 - .03 * i, 1.175 - .012 * i), (s * .055, -1.23 - .03 * i, 1.17 - .012 * i), (s * .11, -1.22 - .028 * i, 1.13 - .01 * i)] for s in (-1, 1) for i in range(4)] + [[(s * .04, -1.21, 1.265), (s * .07, -1.17, 1.29), (s * .06, -1.12, 1.31)] for s in (-1, 1)]
            d += s.strokes([np.array([hs(q) for q in l]) for l in lines], .0075, -.0075)
        s.push(d); s.relax(1); N = s.normals(); c0, c1 = s.cavity((.004, .012)); ao = s.ao(f, .08)
        col, orm, emi = paint_crust(V, N, crack, fcrack, edge, lava, c0, c1, ao, fur)
        if hd:
            mouth = (np.abs(Vh[:, 2] - (.975 - .05 * sstep(-1.10, -1.33, Vh[:, 1]))) < .04) & (np.abs(Vh[:, 0]) < .105 + .02 * (Vh[:, 1] > -1.18)) & (Vh[:, 1] < -1.06) & (Vh[:, 1] > -1.355)
            col[mouth] = srgb(46, 10, 8); orm[mouth, 1] = .25; emi[mouth] = srgb(255, 92, 22) * 1.4 * (sstep(-1.24, -1.08, Vh[mouth, 1]) ** 2 + .03)[:, None] * (1 + .4 * noise(V[mouth], 40, 2))[:, None]          # magma throat
            nose = sstep(.065, .04, np.linalg.norm((Vh - A(0, -1.395, 1.08)) * (1, 1, 1.2), axis=1)); col = mix(col, srgb(14, 12, 12), nose); orm[:, 1] -= .45 * nose
        save_part(f'{TMP}/{name}.npz', s, np.clip(col, 0, 1), orm, emi); print(name, len(V), round(time.time() - t0), flush=True)


def build_small():
    """Eyes, teeth, claws."""
    out = []
    for side in (1, -1):
        c = hs(sx(EYE, side)); s, q = revolve(c, euler(z=side * 18), ER * HK, 48); r = np.hypot(q[:, 0], q[:, 2]); front = q[:, 1] < 0
        iris = sstep(.78, .70, r) * front; slit = sstep(.02, -.02, np.abs(q[:, 0]) - .10 * np.sqrt(np.clip(1 - (q[:, 2] / .62) ** 2, 0, 1))) * iris; a = np.arctan2(q[:, 2], q[:, 0])
        ray = .6 + .4 * noise(np.column_stack([np.cos(a) * 3, np.sin(a) * 3, r]), 3, 2)
        col = mix(np.tile(srgb(60, 14, 6), (len(r), 1)), srgb(255, 170, 40), iris) * (1 - slit)[:, None]
        e = (iris * (1 - slit) * ray * (.8 + 2.0 * sstep(.75, .1, r)))[:, None] * srgb(255, 140, 30) * 6 + ((1 - iris) * front * .3)[:, None] * srgb(255, 60, 10)
        out.append((s, col, np.tile([1, .05, 0], (len(r), 1)), e))
    n = len(out[0][0].V); save_part(TMP + '/eyes.npz', Sculpt(np.vstack([o[0].V for o in out]), np.vstack([out[0][0].F, out[1][0].F + n])), *[np.vstack([o[i] for o in out]) for i in (1, 2, 3)])
    f = Field().frame(HC * (1 - HK), np.eye(3), HK); g = np.random.default_rng(8)
    for s in (-1, 1):
        f.add(tube([(s * .058, -1.325, 1.0), (s * .062, -1.34, .955), (s * .056, -1.335, .905)], [.019, .016, .002]), .006)            # upper fangs
        f.add(tube([(s * .05, -1.275, .905), (s * .054, -1.29, .94), (s * .049, -1.295, .98)], [.016, .013, .002]), .006)           # lower fangs
        for i, y in enumerate(np.linspace(-1.29, -1.13, 5)):
            x = s * (.078 + .045 * (y + 1.29) / .16); L = .022 * g.uniform(.7, 1.1)
            f.add(tube([(x, y, 1.0 - .0), (x, y, .985 - L)], [.009, .002]), .004); f.add(tube([(x * .95, y + .01, .935), (x * .95, y + .01, .945 + L * .8)], [.008, .002]), .004)
        for x in (.013, .033): f.add(tube([(s * x, -1.365, .998), (s * x, -1.37, .975)], [.008, .003]), .003)
    s = f.mesh((-.2, -1.66, .80), (.2, -1.12, 1.06), .0009 * Q); s.relax(1); n1 = noise(s.V, 60, 2); c0, _ = s.cavity((.0015, .004)); Vh = hinv(s.V)
    col = mix(srgb(196, 176, 140), srgb(120, 90, 60), sstep(-.2, .6, n1)); tip = sstep(.95, .91, s.V[:, 2]) * 0; col = mix(col, srgb(30, 20, 16), np.clip(-c0, 0, 1) * .8 + sstep(.96, 1.0, Vh[:, 2]) * .5)
    save_part(TMP + '/teeth.npz', s, col, np.column_stack([s.ao(f, .01), .35 + .1 * n1, n1 * 0]), (Vh[:, 2] * 0)[:, None] * srgb(255, 90, 20))
    f = Field(); z = np.load(TMP + '/clawpts.npz')
    for P, R, U in zip(z['P'], z['R'], z['U']): f.add(tube(P, R, 5, squash=(U, .7)), .002)
    s = f.mesh((-.55, -.92, -.01), (.55, .55, .2), .0014 * Q); s.relax(1); n1 = noise(s.V, 40, 3); c0, _ = s.cavity((.002, .006))
    col = mix(srgb(14, 13, 15), srgb(34, 30, 30), sstep(-.3, .5, n1)); col = mix(col, srgb(110, 100, 96), np.clip(c0 * 1.5, 0, 1) * .6)
    save_part(TMP + '/claws.npz', s, col, np.column_stack([s.ao(f, .02), .18 + .2 * np.clip(c0, 0, 1) + .1 * n1, n1 * 0]))


def build_tufts():
    bf, _ = flesh_field(); f, tp = tufts_field(bf); s = f.mesh(LO, HI, .0028 * Q); s.relax(1); V = s.V.copy()
    roots = np.array([q for q, _, _ in tp]); dirs = np.array([d for _, d, _ in tp]); Ls = np.array([L for _, _, L in tp]); d, i = cKDTree(roots).query(V); t = np.clip(((V - roots[i]) * dirs[i]).sum(1) / Ls[i], 0, 1)
    N = s.normals(); gd = norm(dirs[i] - N * (dirs[i] * N).sum(1, keepdims=True)); along = V - gd * (V * gd).sum(1, keepdims=True)
    s.push(.0016 * noise(along, 260, 1) + .001 * noise(along, 520, 1) - .0008)                                                # strand grooves
    c0, _ = s.cavity((.002, .006)); n1 = noise(V, 30, 2); ember = sstep(.45, .95, t + .15 * n1)
    col = mix(srgb(22, 19, 18), srgb(70, 26, 12), sstep(.2, .7, t)); col = mix(col, srgb(255, 140, 50), ember * .6); col = mix(col, col * .5, np.clip(-c0, 0, 1))
    emi = (ember ** 1.5 * (.6 + .5 * n1))[:, None] * srgb(255, 96, 24) * 2.4
    save_part(TMP + '/tufts.npz', s, np.clip(col, 0, 1), np.column_stack([s.ao(bf, .03), .55 + .1 * n1, n1 * 0]), emi); print('tufts', len(V))


def build_shards():
    f = Field()
    for i, (a, b, r) in enumerate(shard_list()): h = shard(a, b, r, 30 + i, 5 + i % 2); f.add(lambda p, h=h, a=a, z=norm(b - a): np.maximum(h(p), -((p - a) @ z) - .03), .002)
    s = f.mesh((-.45, -1.25, .55), (.45, .65, 1.85), .0016 * Q); V = s.V.copy(); W = V + np.stack([noise(V + 9 * i, 30, 2) for i in range(3)], 1) * .01
    a1, a2, _ = voronoi(W, .045, 2); crack = np.exp(-((a2 - a1) / .0015) ** 2) * sstep(.0, .4, noise(V, 12, 2)); s.relax(1); s.push(-crack * .003 + .0005 * noise(V, 150))
    c0, _ = s.cavity((.002, .005)); n = noise(V, 40, 3); e = np.clip(c0 * 1.4 - .1, 0, 1); base = V[:, 2] - .0
    col = np.clip(srgb(12, 11, 13) * (1 + .6 * n)[:, None], .001, 1); col = mix(col, srgb(90, 84, 82), e * .6)
    bf, _ = flesh_field(); root = sstep(.06, .0, bf.many(V)); col = mix(col, srgb(110, 30, 10), root * .8)
    emi = (np.clip(crack * 1.4 - .2, 0, 1) ** 1.5)[:, None] * srgb(255, 90, 20) * 2.2 + (root ** 2)[:, None] * srgb(255, 80, 16) * 1.6
    save_part(TMP + '/shards.npz', s, col, np.column_stack([s.ao(f, .03), .12 + .15 * np.clip(n, 0, 1) + .3 * e, n * 0]), emi); print('shards', len(V))


def build_floor_(): build_floor(TMP)


PARTS = 'body,head,eyes,teeth,claws,tufts,shards'


def lookmats():
    crust = material('crust', .0, (('cells', 220, .0012), ('noise', 600, .0004)), coat=.08, spec=.45)
    M = dict(body=crust, head=crust, eyes=material('eye', coat=1), teeth=material('tooth', .15, coat=.4), claws=material('claw', coat=.6, spec=.7), tufts=material('fur', aniso=.6, spec=.35, bump=(('noise', 900, .0004),)),
             shards=material('obsidian', coat=.7, spec=.8), floor=material('floor', bump=(('noise', 40, .004),)))
    return M


def lookdev(parts):
    M = lookmats; glow = [(hs((0, -1.20, .95)), 1.2, (1, .4, .1)), (A(0, -.2, .45), 6, (1, .35, .08))]
    return stage(TMP, M, parts, c=(0, -.3, .9), k=2.0, glow=glow)


CAMS = {'hero': ((-2.6, -3.6, 1.25), (0, -.35, .78), 52, 6, (1350, 1080)), 'face': ((-.95, -2.75, 1.42), (0, -1.30, 1.12), 70, 3, (1080, 1080)), 'side': ((-4.4, -.4, 1.0), (0, -.3, .8), 50, None, (1350, 1080))}


if __name__ == '__main__':
    os.makedirs(TMP, exist_ok=True); cmd = sys.argv[1]; t0 = time.time()
    if cmd == 'build':
        for p in sys.argv[2].split(','): globals()['build_' + (p if p != 'floor' else 'floor_')](); print(p, round(time.time() - t0, 1), 's')
    if cmd == 'clay':
        reset(); m = material('clay', clay=True)
        for p in (sys.argv[3] if len(sys.argv) > 3 else PARTS).split(','):
            if os.path.exists(f'{TMP}/{p}.npz'): load_part(f'{TMP}/{p}.npz', m, p)
        world((.5, .55, .6), (.12, .11, .1), .5); light('AREA', (-2.4, -3.2, 3.8), (0, 0, .8), 180, (1, .95, .9), 1.0); light('AREA', (2.6, 2.0, 3.0), (0, 0, .9), 240, (.7, .85, 1), 1.0)
        loc, tgt, lens, fs, (w, h) = CAMS[sys.argv[2]]; camera(loc, tgt, lens); render(f'{TMP}/clay_{sys.argv[2]}.png', w // 2, h // 2, 16); print(round(time.time() - t0, 1), 's')
    if cmd == 'render':
        view, scale, spp = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); lookdev((PARTS + ',floor').split(',')); still(TMP, view, CAMS, scale, spp, f'{TMP}/{view}.png', fog=.6 if view == 'hero' else .0); print(round(time.time() - t0, 1), 's')


BUDGET = dict(body=7000, head=3000, tufts=5400, shards=1500, claws=1100, teeth=700, eyes=160)       # about 18 900 tris
GROUPS = [['body'], ['head'], ['tufts'], ['claws', 'shards', 'eyes'], ['teeth']]
EMI = 5.0                                                                                 # emission strength to set in the engine


def bake(size=2048):
    import bpy
    for p in BUDGET: outward(f'{TMP}/{p}.npz')
    keep = TMP + '/bake_low.npz'
    if not os.path.exists(keep): low = game_mesh(TMP, BUDGET, None, dict(head=1.8, eyes=2.0, teeth=1.4, tufts=.7, shards=.9, claws=1.0)); np.savez(keep, **{f'{p}_{i}': x for p, l in low.items() for i, x in enumerate(l)})
    z = np.load(keep); low = {p: [z[f'{p}_{i}'] for i in range(3)] for p in BUDGET}
    def high(ps): reset(); M = lookmats(); return [load_part(f'{TMP}/{p}.npz', M[p], p) for p in ps]
    maps, used = bake_maps(low, GROUPS, high, size, emi_scale=EMI, cache=TMP, ao_dist=.10); P = save_maps(maps, OUT, 'Cinderhide'); print('atlas used', round(used, 3))
    reset(); o = join_low(list(low.values()), 'Cinderhide'); o.data.materials.append(game_material('Cinderhide', P, EMI)); export_fbx([o], OUT + '/Cinderhide_static.fbx'); print('tris', len(o.data.polygons))


if __name__ == '__main__' and sys.argv[1] == 'bake': t0 = time.time(); bake(); print(round(time.time() - t0, 1), 's')
