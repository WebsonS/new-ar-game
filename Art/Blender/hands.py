"""First-person hands: bare fingers, dark fingerless leather gloves, long-coat sleeves. Sculpt, bake and game mesh of the RIGHT arm.
Usage: python hands.py            (hands_rig.py mirrors it, adds the bones and the clips)

Hand space, metres: wrist at the origin, fingers -Y, back of the hand +Z, thumb +X, forearm +Y."""
import os, sys
import numpy as np
from monster_kit import *
from weapons import chunk, cracks, facets, hard, ring, shard, CYAN

TMP = '/tmp/hn'; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../Assets/_Project/Art/Hands'); EMI = 6.0; SIZE = 2048
FINGERS = ('index', 'middle', 'ring', 'little')
MCP = [(.0285, -.0920, .0060), (.0070, -.0965, .0085), (-.0140, -.0905, .0060), (-.0325, -.0800, .0000)]
BONE = [(.045, .027, .0235), (.049, .031, .0245), (.046, .029, .0240), (.036, .0215, .0215)]; RAD = [.0099, .0102, .0096, .0084]
SPLAY, FLEX = (7, 1, -5, -13), (10, 16, 9)                                                    # rest pose: slightly open, slightly bent
THUMB = [A(.022, -.022, -.010), A(.0475, -.0560, -.0200), A(.0640, -.0860, -.0255), A(.0745, -.1120, -.0275)]; TR = (.0150, .0118, .0106, .0088)


def chain(i):
    """Joints of finger i (knuckle .. tip) and its sideways axis."""
    s = np.radians(SPLAY[i]); d = A(np.sin(s), -np.cos(s), 0); x = np.cross(d, (0, 0, 1)); P = [A(*MCP[i])]; a = 0
    for l, f in zip(BONE[i], FLEX): a += np.radians(f); P.append(P[-1] + l * (d * np.cos(a) - A(0, 0, 1) * np.sin(a)))
    return P, -x                                                                              # +x: towards the thumb


JO = {n: chain(i) for i, n in enumerate(FINGERS)}
TX = norm(np.cross(THUMB[2] - THUMB[1], A(.55, .25, .8))); JO['thumb'] = (THUMB, -TX)                      # the nail of the thumb faces up and outwards
def dorsal(P, k, x): d = norm(P[k + 1] - P[k]); return norm(np.cross(x, d) * np.sign(np.cross(x, d)[2] or 1))


def hand_field():
    f = Field()
    for i, n in enumerate(FINGERS):
        P, x = JO[n]; r = RAD[i]; up = [dorsal(P, k, x) for k in range(3)]
        f.add(tube([P[0] + A(0, .018, -.003), P[0], mix(P[0], P[1], .45), P[1]], [r * 1.12, r * 1.10, r * .98, r * .97], 4), .008)
        f.add(tube([P[1], mix(P[1], P[2], .5), P[2]], [r * .97, r * .89, r * .88], 4), .003)
        t = norm(P[3] - P[2]); f.add(tube([P[2], mix(P[2], P[3], .45) - up[2] * .0006, P[3] - t * r * .66], [r * .88, r * .84, r * .68], 4), .003)
        for k, s in ((1, 1.0), (2, .84)): f.add(ell(P[k] + up[k] * r * .14 * s, A(r * .92, r * 1.02, r * .86) * s), .005)                               # joints are a little wider and higher
        for k in (0, 1): f.add(ell(mix(P[k], P[k + 1], .52) - up[k] * r * .30, (r * .84, r * (1.35, .95)[k], r * .78), axes(up[k], P[k + 1] - P[k])), .005)      # pads
    P, x = JO['thumb']; up = [dorsal(P, k, x) for k in range(3)]
    f.add(tube([P[0], mix(P[0], P[1], .5), P[1]], [.0165, .0150, .0124], 4), .012); f.add(tube([P[1], mix(P[1], P[2], .5), P[2]], [.0122, .0106, .0108], 4), .004)
    f.add(tube([P[2], mix(P[2], P[3], .45), P[3] - norm(P[3] - P[2]) * .0070], [.0108, .0104, .0074], 4), .003); f.add(ell(P[2] + up[1] * .002, (.0108, .0108, .0094)), .004); f.add(ell(P[1] + up[1] * .002, (.0128, .0132, .0110)), .005)
    # palm: metacarpals, web, ball of the thumb, heel
    for i in range(4): m = A(*MCP[i]); f.add(tube([(m[0] * .50, -.008, .002), (m[0] * .82, -.050, m[2] * .8 + .001), m + A(0, .004, -.002)], [.0145, .0140, .0122], 4), .012); f.add(ell(m + A(0, .001, .0038), (.0084, .0098, .0080)), .006)
    f.add(ell((-.002, -.055, -.006), (.036, .044, .0125)), .012); f.add(ell((.021, -.040, -.0135), (.0165, .031, .0135), euler(0, 0, -28)), .010); f.add(ell((-.025, -.040, -.0110), (.0125, .034, .0125), euler(0, 0, 6)), .010)
    f.add(ell((.040, -.066, -.010), (.013, .017, .0070), euler(0, 20, -35)), .012)
    f.add(tube([(0, -.012, 0), (0, .020, 0), (0, .070, .001)], [.0265, .0262, .0290], 4, squash=((0, 0, 1), .74)), .014); f.add(ell((-.020, .014, .010), (.0075, .0080, .0070)), .008)
    for i in range(4): m = A(*MCP[i]); f.add(tube([m + A(0, .012, .0115), (m[0] * .74, -.050, m[2] * .6 + .0128), (m[0] * .35, -.014, .0135)], [.0022, .0020, .0010], 4), .006)     # tendons
    return f


def nails():
    f = Field()
    for n, r in zip((*FINGERS, 'thumb'), (*RAD, .0118)):
        P, x = JO[n]; d = norm(P[3] - P[2]); u = dorsal(P, 2, x); L = np.linalg.norm(P[3] - P[2]); w = r * (.62 if n != 'thumb' else .70); R = np.stack([x, d, np.cross(x, d)], 1); u = R[:, 2] * np.sign(R[:, 2] @ u); R[:, 2] = u
        c = P[3] - d * (r * .66 + L * .06) - d * L * .02
        f.frame(c, R); q = r * .79
        shell = lambda p, q=q, w=w, l=L * .235: np.maximum(np.maximum(np.abs(np.hypot(p[..., 0], p[..., 2] + q * .10) - q * .97) - .00042, ((np.abs(p[..., 0]) / w) ** 3 + (np.abs(p[..., 1] - l * .15) / l) ** 3) ** (1 / 3) * w - w), -p[..., 2])
        f.add(shell, .0002); f.frame()
    return f


# ---------------------------------------------------------------- where the glove is
def hem(V):
    """Signed distance (m) along the finger to the edge of the glove: positive on leather."""
    best, out = np.full(len(V), 9., F32), np.full(len(V), .03, F32)
    for n in JO:
        P, _ = JO[n]; d = np.min([seg(V, P[k], P[k + 1]) for k in range(3)], 0); a, b = (P[0], P[1]) if n != 'thumb' else (P[1], P[2]); t = norm(b - a); e = a + (b - a) * (.60 if n != 'thumb' else .42); m = d < best; best = np.where(m, d, best); out = np.where(m, (e - V) @ t, out)
    return out
def seg(P, a, b): e = b - a; t = np.clip((P - a) @ e / (e @ e), 0, 1); return np.linalg.norm(P - a - t[:, None] * e, axis=1)


def seams():
    L = []
    for i in range(3): a, b = A(*MCP[i]), A(*MCP[i + 1]); m = (a + b) / 2; L.append([m + A(0, .010, .02), (m[0] * .86, -.062, .025), (m[0] * .72, -.038, .025)])
    L += [[(.040, -.080, .012), (.033, -.055, .013), (.027, -.025, .013), (.024, .002, .010)], [(-.043, -.074, .004), (-.040, -.045, .004), (-.031, -.012, .004), (-.027, .004, .004)], [(.052, -.052, -.004), (.040, -.034, .004), (.030, -.014, .006)],
          [(.034, -.080, -.03), (.006, -.074, -.03), (-.020, -.064, -.03), (-.034, -.052, -.03)], [(.016, -.072, -.03), (.004, -.050, -.03), (.006, -.022, -.03), (.010, -.002, -.03)]]
    return L


def stitches(s, lines, gap=.0032):
    from scipy.spatial import cKDTree
    T = cKDTree(s.V); N = s.normals(); out = []
    for l in lines:
        q = spline(l, 30); q = s.V[T.query(q)[1]]; L = np.append(0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1)))
        for o in (-.0016, .0016):
            at = np.arange(gap / 2, L[-1], gap); p = np.stack([np.interp(at, L, q[:, k]) for k in range(3)], 1); t = norm(np.gradient(p, axis=0)); n = N[T.query(p)[1]]; out.append(p + np.cross(n, t) * o); out.append(out[-1] + t * .0008); out.append(out[-2] - t * .0008)
    return np.vstack(out).astype(F32)


def build_hand():
    f = hand_field(); s = f.mesh((-.06, -.215, -.055), (.095, .06, .04), .00055); s.F = s.F[:, ::-1].copy(); s.relax(1); h = hem(s.V) + .0006 * noise(s.V, 160); g = sstep(-.0002, .0004, h); N0 = s.normals(); L = []; P0 = s.V.copy()
    # skin: knuckle folds on top, flexion creases below, tendons and fine lines
    for n in JO:
        P, x = JO[n]; r = RAD[FINGERS.index(n)] if n in FINGERS else .0112
        for k in ((1, 2) if n != 'thumb' else (2,)):
            t = norm(norm(P[k] - P[k - 1]) + norm(P[k + 1] - P[k])); u = dorsal(P, k, x); w = r * (.72 if k == 1 else .60)
            for o, b, c in ((-.0036, -.0010, .8), (-.0014, -.0005, 1), (.0009, .0006, 1), (.0031, .0012, .8)): L.append((([P[k] + t * (o + b) + x * w * c + u * r * .8, P[k] + t * o + u * r * 1.1, P[k] + t * (o + b) - x * w * c + u * r * .8]), 1))
            for o in (-.0007, .0012): L.append(([P[k] + t * o + x * r * .85 - u * r * .4, P[k] + t * o - u * r, P[k] + t * o - x * r * .85 - u * r * .4], 1.5))
    top = s.strokes([l for l, k in L if k == 1], .00060, .00042, .45); low = s.strokes([l for l, k in L if k != 1], .00055, .00050, .3)
    fine = -.00010 * np.exp(-((lambda a, b, c: b - a)(*voronoi(s.V, .0016, 2)) / .00022) ** 2)
    s.push((1 - g) * (top * -1 if top.max() > -top.min() else top) + (1 - g) * (low * -1 if low.max() > -low.min() else low) + (1 - g) * fine)
    # leather: thickness, rolled hem, padded knuckles, seams with stitches, wrinkles where the hand bends
    lea = s.V * 1; pad = sum(np.exp(-(np.linalg.norm((s.V - A(*m) - A(0, .002, .010)) * A(1, .85, 1), axis=1) / .0085) ** 4) for m in MCP); pad = pad * sstep(.2, .6, N0[:, 2])
    ridge = np.exp(-((h - .0016) / .0009) ** 2); SM = seams(); sm = s.strokes(SM, .00075, .0011, .55, taper=False); sm = -np.abs(sm) * np.sign(1) * (sm < 0) + sm * (sm > 0) if sm.min() < -sm.max() else -sm
    W = s.V + np.stack([noise(s.V + 7 * i, 60, 2) for i in range(3)], 1) * .004; wr = np.sin(W[:, 1] * 900) * sstep(-.022, -.002, s.V[:, 1]) * .00035 + .0005 * noise(s.V * A(.5, 1.6, .8), 130, 2); grain = .00008 * noise(s.V, 1400)
    st = stitches(s, SM); s.push(g * (.0016 + .0009 * ridge + .0022 * pad + sm + wr + grain)); th = s.dabs(st, .00050, 1.0) * g; s.push(.00055 * th)
    # paint
    c0, c1 = s.cavity((.0010, .0035)); ao = s.ao(f, .02); n1, n2, n3 = noise(s.V, 40, 3), noise(s.V, 160, 2), noise(s.V, 700, 2); cav = np.clip(-c0 * .9 - c1 * .4, 0, 1); edge = np.clip(c0 * 1.3, 0, 1); red = np.zeros(len(s.V), F32)
    for n in JO:
        P, x = JO[n]; r = .010
        for k, a in ((1, .8), (2, .55)): u = dorsal(P, min(k, 2), x); red += a * np.exp(-(np.linalg.norm(P0 - P[k] - u * r * .8, axis=1) / (r * .75)) ** 2)
        red += .65 * np.exp(-(np.linalg.norm(P0 - P[3], axis=1) / .010) ** 2)
    skin = mix(srgb(206, 164, 138), srgb(182, 136, 110), sstep(-.5, .6, n1)) * (1 + .10 * n2 + .05 * n3)[:, None]; skin = mix(skin, srgb(186, 98, 80), np.clip(red, 0, 1) * .50); skin = mix(skin, srgb(112, 52, 38), np.clip(cav * 1.1, 0, 1) * .75)
    dirt = sstep(.25, .75, noise(s.V + 5, 60, 3)); skin = mix(skin, srgb(84, 62, 50), dirt * .35); skin = mix(skin, skin * srgb(255, 150, 128) * 1.1, (1 - ao) * .8)
    le = mix(srgb(40, 36, 37), srgb(26, 24, 26), sstep(-.4, .5, n1)) * (1 + .22 * n2 + .12 * n3)[:, None]; le = mix(le, srgb(96, 84, 76), np.clip(edge * .8 + .35 * pad * sstep(0, .5, n2), 0, 1) * .55); le = mix(le, srgb(7, 6, 7), np.clip(cav, 0, 1) * .8); le = mix(le, srgb(132, 122, 108), np.clip(th * 1.2, 0, 1) * .8)
    col = mix(skin, le, g); r = mix((.52 + .10 * n2 + .12 * cav - .06 * red)[:, None], (.58 + .12 * n1 + .1 * n2 + .1 * cav - .14 * edge)[:, None], g)[:, 0]
    save_part(f'{TMP}/hand.npz', s, np.clip(col, 0, 1), np.column_stack([ao, np.clip(r, .32, 1), r * 0])); print('hand', len(s.V))
    k = nails(); q = k.mesh((-.06, -.215, -.055), (.095, -.06, .04), .0004); q.F = q.F[:, ::-1].copy(); q.relax(1); tip = np.min([np.linalg.norm(q.V - JO[n][0][3], axis=1) for n in JO], 0); n = noise(q.V, 300, 2)
    c = mix(srgb(222, 178, 160), srgb(232, 214, 198), sstep(.0052, .0035, tip)) * (1 + .08 * n)[:, None]; save_part(f'{TMP}/nails.npz', q, c, np.column_stack([np.clip(q.ao(f, .004) * 1.4, .3, 1), .40 + .1 * n, n * 0]))


def build_gear():
    f = Field(); w = euler(90)                                                                 # wrist strap with a steel buckle, obsidian inlay on the back of the hand
    band = lambda y, r, t, h: (lambda p: np.maximum(np.abs(np.hypot(p[..., 0], p[..., 2] / .76) - r) * .8 - t, np.abs(p[..., 1] - y) - h))
    f.add(band(.0035, .0300, .0013, .0075), .0008); f.add(lambda p: np.maximum(np.maximum(np.abs(np.hypot(p[..., 0], p[..., 2] / .76) - .0322) * .8 - .0011, np.abs(p[..., 1] - .0035) - .0062), np.maximum(-p[..., 2], np.abs(p[..., 0] + .010) - .016)), .0006)
    s = f.mesh((-.045, -.012, -.035), (.045, .02, .035), .0006); s.F = s.F[:, ::-1].copy(); s.relax(1); s.push(.0003 * noise(s.V, 200, 3)); e = np.abs(np.abs(s.V[:, 1] - .0035) - .0056); st = np.exp(-(e / .0005) ** 2) * (np.sin(np.arctan2(s.V[:, 2] / .76, s.V[:, 0]) * 62) > -.2); s.push(.0004 * st)
    c, o, m = hard(s, f, (58, 44, 36), (38, 30, 27), (8, 6, 6), .6, wear=(112, 90, 72), sc=40); save_part(f'{TMP}/strap.npz', s, mix(c, srgb(140, 126, 106), st * .8), o); print('strap', len(s.V))
    b = Field(); c = A(.008, .0035, .0252); R = euler(0, 14); rect = lambda p, a, h, r: np.linalg.norm(np.maximum(np.abs(p[..., :2]) - A(a - r, h - r), 0), axis=-1) - r
    b.frame(c, R); b.add(lambda p: np.hypot(np.maximum(np.abs(rect(p, .0085, .0105, .003)) - .0006, 0), p[..., 2]) - .0011); b.add(tube([(-.0085, 0, .0008), (0, 0, .0020), (.0088, 0, .0012)], .0009, 2), .0005); b.frame()
    for x in (-.012, -.018): b.add(ell((x, .0035, np.sqrt(max(.0335**2 - x * x, 0)) * .76 + .0002), (.0016, .0016, .0011)), .0002)
    s = b.mesh((-.03, -.012, .01), (.025, .02, .035), .0004); s.F = s.F[:, ::-1].copy(); s.relax(1); s.push(.0002 * noise(s.V, 260, 3)); save_part(f'{TMP}/steel.npz', s, *hard(s, b, (92, 94, 100), (66, 64, 64), (20, 16, 14), .42, .9, (186, 190, 198), 80)); print('steel', len(s.V))
    q = Field(); q.frame((-.0035, -.050, .0225), axes((-.02, .05, 1), (0, 1, 0))); q.add(chunk((.0155, .0190, .0042), 41, 10), .0004); q.frame()
    s = q.mesh((-.03, -.075, .005), (.03, -.015, .035), .00045); s.F = s.F[:, ::-1].copy(); s.relax(1); s.push(facets(s, .008, .0005, 2)); c, o, _ = hard(s, q, (24, 26, 32), (42, 46, 56), (6, 6, 8), .42, wear=(150, 168, 188), sc=60); k = cracks(s.V, .013, .0007, 3) * sstep(-.3, .1, noise(s.V, 60)); save_part(f'{TMP}/inlay.npz', s, mix(c, srgb(8, 20, 28), k * .8), o, k[:, None] * 4 * CYAN); print('inlay', len(s.V))


def build_sleeve():
    y0, y1 = .024, .34; f = Field(); ax = lambda y: A(0, y, .001)
    f.add(tube([ax(y0 + .004), ax(.075), ax(.14), ax(.22), ax(y1)], [.0435, .0440, .0455, .0520, .0600], 5, squash=((0, 0, 1), .88)), .002); f.sub(tube([ax(-.02), ax(y0 + .022)], [.0395, .0385], 1, squash=((0, 0, 1), .86)), .002)
    f.add(tube([ax(.030), ax(.092)], [.0462, .0466], 2, squash=((0, 0, 1), .88)), .001); f.sub(tube([ax(-.02), ax(y0 + .022)], [.0398, .0388], 1, squash=((0, 0, 1), .86)), .001); f.clip(lambda p: y0 - p[..., 1], .003); f.clip(lambda p: p[..., 1] - y1, .003)
    s = f.mesh((-.075, .01, -.065), (.075, .35, .065), .0009); s.F = s.F[:, ::-1].copy(); s.relax(1); V0 = s.V.copy(); y = s.V[:, 1]; an = np.arctan2(s.V[:, 2], s.V[:, 0]); N = s.normals(); out = sstep(-.2, .3, (N * norm(s.V * A(1, 0, 1))).sum(1)); up = sstep(.098, .125, y)
    fold = (np.sin(y * 150 + 2.2 * np.sin(an + .6) + 4 * noise(s.V, 13, 2)) * .55 + np.sin(y * 260 + 3 * np.sin(an * 2) + 5 * noise(s.V + 4, 18)) * .3); fold = np.sign(fold) * np.abs(fold) ** 1.25
    seam = np.exp(-((np.abs(((an - 2.45 + np.pi) % (2 * np.pi)) - np.pi) * .046) / .0010) ** 2); s2 = np.exp(-((y - .0875) / .0010) ** 2) + np.exp(-((y - .0340) / .0010) ** 2); dash = (np.sin(an * 74) > -.1) * (np.exp(-((y - .0845) / .0006) ** 2) + np.exp(-((y - .0365) / .0006) ** 2)) * out
    s.push(out * (up * fold * .0052 + (1 - up) * .0010 * noise(s.V, 40, 2) - .0010 * seam - .0007 * s2 + .0005 * dash) + .00012 * np.sin(s.V[:, 0] * 2600 + y * 2600) * out)
    c0, c1 = s.cavity((.0016, .006)); ao = np.clip(s.ao(f, .02) - .25 * np.clip(-c1, 0, 1), 0, 1); ao = np.where((y < .05) & (np.hypot(V0[:, 0], V0[:, 2] / .88) < .041), ao * .35, ao); n1, n2 = noise(s.V, 14, 3), noise(s.V * A(1, 1, 1), 600, 2)
    col = mix(srgb(37, 37, 42), srgb(27, 27, 32), sstep(-.4, .5, n1)) * (1 + .22 * n2)[:, None]; col = mix(col, srgb(70, 68, 70), np.clip(c0 * .9 + c1 * .5, 0, 1) * .55); col = mix(col, srgb(6, 6, 8), np.clip(-c0 - .6 * c1, 0, 1) * .75); col = mix(col, srgb(92, 86, 80), dash * .7); col = mix(col, srgb(74, 68, 62), sstep(.35, .8, noise(s.V + 3, 22, 3)) * .22)
    save_part(f'{TMP}/sleeve.npz', s, np.clip(col, 0, 1), np.column_stack([ao, np.clip(.80 + .12 * n1, .6, 1), n1 * 0])); print('sleeve', len(s.V))


BUDGET = dict(hand=3100, nails=110, strap=190, steel=230, inlay=90, sleeve=780)
BUMP = dict(hand=(('cells', 1900, .00010), ('noise', 900, .00010)), strap=(('cells', 1300, .0002),), sleeve=(('noise', 1600, .0002),))
def detail(V): return .22 * sstep(-.055, -.09, V[:, 1])                                    # fingers and knuckles get most of the triangles


def bake():
    from PIL import Image
    low = game_mesh(TMP, BUDGET, dict(hand=detail), dict(hand=1.5, nails=1.9, strap=1.1, steel=1.6, inlay=1.6, sleeve=.62), margin=.002)
    def high(ps): reset(); return [load_part(f'{TMP}/{p}.npz', material(p, bump=BUMP.get(p, ())), p) for p in ps]
    maps, used = bake_maps(low, [[p] for p in BUDGET], high, SIZE, cage=.0025, emi_scale=EMI)
    enc = lambda x: np.where(x < .0031308, x * 12.92, 1.055 * np.clip(x, 1e-6, 1) ** (1 / 2.4) - .055); orm = np.clip(maps['orm'], 0, 1); save = lambda a, k: Image.fromarray((np.clip(a[::-1], 0, 1) * 255 + .5).astype(np.uint8)).save(f'{OUT}/T_Hands_{k}.png')
    save(enc(np.clip(maps['base'], 0, 1) * (.50 + .50 * orm[..., :1])), 'BaseColor'); save(maps['normal'], 'Normal'); save(enc(np.clip(maps['emission'], 0, 1)), 'Emission'); save(np.dstack([orm[..., 2]] * 3 + [np.minimum(1 - orm[..., 1], .55)]), 'MetallicSmoothness')
    np.savez(f'{TMP}/game.npz', **{f'{p}_{i}': x for p, l in low.items() for i, x in enumerate(l)}); print('tris per arm', sum(len(l[1]) for l in low.values()), 'atlas', round(used, 2))


if __name__ == '__main__':
    os.makedirs(TMP, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    for n in sys.argv[1:] or ['build_hand', 'build_gear', 'build_sleeve', 'bake']: globals()[n]()
