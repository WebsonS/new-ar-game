"""MONARK X AR - Gate interior boss chamber ("the Sealed Gate").

Headless:  /tmp/bpyenv/bin/python arena.py -- [render:entrance] [render:overview] [render:up] [bake] [nobake-render]
  render:*  -> /tmp/arena_renders/<view>_raw.png   (post with arena_post.py)
  bake      -> joins groups, UVs, bakes 2048 PBR sets, exports Assets/_Project/Art/Arena/Arena.fbx
               (renders requested after 'bake' use the baked materials = what Unity gets)

Layout (Blender Z-up; exported to Unity Y-up, Blender +Y == Unity -Z):
  * floor disc flat at z=0, NOTHING but floor inside r <= 2.2 m (validated at build time)
  * ashlar wall ring inner face r = 3.2 m up to 3.05 m, solid obsidian backing shell behind it,
    elliptical vault + rib arches closed at the top (apex 4.6 m) with an obsidian growth plug
  * sealed rift archway at Blender +Y (Unity -Z, behind the player who faces +Z)
  * far wall (Unity +Z) is breached by a red-veined obsidian/crystal mass (boss focal point)
Mesh groups -> one baked texture set each: Floor, Walls, Ceiling, Props, Emissive.
"""
import bpy, bmesh, math, random, sys, os, time
from mathutils import Vector, Matrix, Euler, noise

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
REPO = "/home/user/new-ar-game"
ASSET_DIR = os.path.join(REPO, "Assets/_Project/Art/Arena")
RENDER_DIR = "/tmp/arena_renders"
TEX = int(os.environ.get("ARENA_TEX", 2048))
SAMPLES = int(os.environ.get("SAMPLES", 40))
random.seed(11)
pi = math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

R_CLEAR, R_WALL, WALL_H = 2.2, 3.2, 3.05
R_BACK = 3.45
ENT = pi / 2          # entrance direction (Blender +Y -> Unity -Z)
FAR = -pi / 2         # breach / boss focal wall
ENT_W, ENT_SPRING = 0.78, 1.75
GLOW = (1.0, 0.07, 0.015)
EMBER = (1.0, 0.3, 0.05)
EMIT_S = {"M_Floor": 3.0, "M_Stone": 3.0, "M_Obsidian": 4.0, "M_Metal": 0.0,
          "M_Crystal": 3.0, "M_Coal": 2.5, "M_Rift": 6.0}
CH = {}  # material name -> bake channel sockets


# ============================================================ node graph helper
class G:
    def __init__(s, name):
        s.mat = bpy.data.materials.new(name); s.mat.use_nodes = True
        s.nt = s.mat.node_tree; s.N = s.nt.nodes; s.L = s.nt.links; s.N.clear()
        s.out = s.N.new("ShaderNodeOutputMaterial"); s.bsdf = s.N.new("ShaderNodeBsdfPrincipled")
        s.L.new(s.bsdf.outputs[0], s.out.inputs["Surface"])
        s.geo = s.N.new("ShaderNodeNewGeometry"); s.P = s.geo.outputs["Position"]

    def i(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.L.new(v, sock)
        elif isinstance(v, (tuple, list)):
            n = len(sock.default_value); v = tuple(v)
            sock.default_value = v[:n] if len(v) >= n else v + (1.0,) * (n - len(v))
        else:
            sock.default_value = v

    def m(s, op, a, b=0.0, c=0.0, clamp=False):
        n = s.N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        s.i(n.inputs[0], a); s.i(n.inputs[1], b); s.i(n.inputs[2], c); return n.outputs[0]

    def vm(s, op, a, b=(0, 0, 0), k=1.0):
        n = s.N.new("ShaderNodeVectorMath"); n.operation = op
        s.i(n.inputs[0], a); s.i(n.inputs[1], b)
        if op == "SCALE": s.i(n.inputs[3], k)
        return n.outputs[1] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def noise(s, vec, scale, detail=4.0, rough=0.5, dist=0.0):
        n = s.N.new("ShaderNodeTexNoise")
        s.i(n.inputs["Vector"], vec); s.i(n.inputs["Scale"], scale); s.i(n.inputs["Detail"], detail)
        s.i(n.inputs["Roughness"], rough); s.i(n.inputs["Distortion"], dist)
        return n.outputs["Fac"], n.outputs["Color"]

    def vor(s, vec, scale, feat="F1", rnd=1.0):
        n = s.N.new("ShaderNodeTexVoronoi"); n.feature = feat
        s.i(n.inputs["Vector"], vec); s.i(n.inputs["Scale"], scale); s.i(n.inputs["Randomness"], rnd)
        return n

    def mr(s, v, a, b, c=0.0, d=1.0, smooth=True):
        n = s.N.new("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        n.clamp = True
        for k, x in enumerate((v, a, b, c, d)): s.i(n.inputs[k], x)
        return n.outputs[0]

    def mix(s, f, a, b, blend="MIX"):
        n = s.N.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = blend; n.clamp_result = False
        s.i(n.inputs[0], f); s.i(n.inputs[6], a); s.i(n.inputs[7], b); return n.outputs[2]

    def mixf(s, f, a, b):
        n = s.N.new("ShaderNodeMix"); n.data_type = "FLOAT"
        s.i(n.inputs[0], f); s.i(n.inputs[2], a); s.i(n.inputs[3], b); return n.outputs[0]

    def sep(s, v):
        n = s.N.new("ShaderNodeSeparateXYZ"); s.i(n.inputs[0], v); return n.outputs

    def comb(s, x, y, z):
        n = s.N.new("ShaderNodeCombineXYZ")
        for k, v in enumerate((x, y, z)): s.i(n.inputs[k], v)
        return n.outputs[0]

    def white(s, w):
        n = s.N.new("ShaderNodeTexWhiteNoise"); n.noise_dimensions = "1D"; s.i(n.inputs["W"], w)
        return n.outputs["Value"]

    def attr(s, name="Col"):
        n = s.N.new("ShaderNodeAttribute"); n.attribute_name = name
        return s.sep(n.outputs["Vector"])

    def edge(s, radius=0.02, lo=0.995, hi=0.85):
        b = s.N.new("ShaderNodeBevel"); b.samples = 8; s.i(b.inputs["Radius"], radius)
        d = s.vm("DOT_PRODUCT", b.outputs["Normal"], s.geo.outputs["Normal"])
        return s.mr(d, lo, hi, 0, 1)

    def ao(s, dist=0.25):
        n = s.N.new("ShaderNodeAmbientOcclusion"); n.samples = 8; s.i(n.inputs["Distance"], dist)
        return n.outputs["AO"]

    def gray(s, k):
        return s.comb(k, k, k)

    def finish(s, base, rough, metal, emit_mask, emit_col, height, strength=0.6, dist=0.03):
        emit = s.mix(1.0, (0, 0, 0, 1), emit_col, "MIX") if emit_mask is None else s.mix(emit_mask, (0, 0, 0, 1), emit_col)
        s.i(s.bsdf.inputs["Base Color"], base); s.i(s.bsdf.inputs["Roughness"], rough)
        s.i(s.bsdf.inputs["Metallic"], metal)
        s.i(s.bsdf.inputs["Emission Color"], emit)
        s.bsdf.inputs["Emission Strength"].default_value = EMIT_S[s.mat.name]
        if height is not None:
            bump = s.N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = dist
            s.i(bump.inputs["Height"], height); s.L.new(bump.outputs[0], s.bsdf.inputs["Normal"])
        CH[s.mat.name] = dict(base=base, rough=rough, metal=metal, emit=emit)
        return s.mat


# ============================================================ materials
def mat_floor():
    g = G("M_Floor"); P = g.P
    x, y, _ = g.sep(P)[:3]
    wob, _c = g.noise(P, 1.6, 3)
    r0 = g.vm("LENGTH", g.comb(x, y, 0))
    r = g.m("ADD", r0, g.m("MULTIPLY", g.m("SUBTRACT", wob, 0.5), 0.035))
    th = g.m("ARCTAN2", y, x)
    t = g.m("ADD", g.m("DIVIDE", th, 2 * pi), 0.5)
    RING0, RW = 0.72, 0.43
    rr = g.m("DIVIDE", g.m("SUBTRACT", r, RING0), RW)
    ri, fr = g.m("FLOOR", rr), g.m("FRACT", rr)
    rmid = g.m("ADD", g.m("MULTIPLY", g.m("ADD", ri, 0.5), RW), RING0)
    n = g.m("MAXIMUM", g.m("FLOOR", g.m("DIVIDE", g.m("MULTIPLY", rmid, 2 * pi), 0.62)), 6)
    ts = g.m("MULTIPLY", g.m("ADD", t, g.white(ri)), n)
    si, fs = g.m("MODULO", g.m("FLOOR", ts), n), g.m("FRACT", ts)
    dr = g.m("MULTIPLY", g.m("MINIMUM", fr, g.m("SUBTRACT", 1, fr)), RW)
    da = g.m("MULTIPLY", g.m("MINIMUM", fs, g.m("SUBTRACT", 1, fs)), g.m("DIVIDE", g.m("MULTIPLY", r, 2 * pi), n))
    inside = g.m("LESS_THAN", r, RING0)
    dd = g.mixf(inside, g.m("MINIMUM", dr, da), g.m("ABSOLUTE", g.m("SUBTRACT", r, RING0)))
    groove = g.mr(dd, 0.004, 0.026, 1, 0)
    bevel_h = g.mr(dd, 0.0, 0.05, 0, 1)
    sid = g.mixf(inside, g.m("ADD", g.m("MULTIPLY", ri, 17.31), g.m("MULTIPLY", si, 3.137)), 99.0)
    rnd = g.white(sid)
    # ---- engraved seal in the centre medallion
    u40 = g.m("FRACT", g.m("MULTIPLY", t, 40)); k40 = g.m("FLOOR", g.m("MULTIPLY", t, 40))
    r1, r2 = g.white(g.m("ADD", k40, 0.37)), g.white(g.m("ADD", k40, 7.71))
    v = g.m("DIVIDE", g.m("SUBTRACT", r0, 0.43), 0.08)
    band = g.m("MULTIPLY", g.mr(r0, 0.425, 0.435, 0, 1), g.mr(r0, 0.505, 0.515, 1, 0))
    bar = g.m("MULTIPLY", g.mr(g.m("ABSOLUTE", g.m("SUBTRACT", u40, 0.5)), 0.05, 0.09, 1, 0), g.m("LESS_THAN", r1, 0.8))
    diag = g.m("MULTIPLY", g.mr(g.m("ABSOLUTE", g.m("SUBTRACT", u40, v)), 0.05, 0.09, 1, 0), g.m("GREATER_THAN", r1, 0.45))
    hor = g.m("MULTIPLY", g.mr(g.m("ABSOLUTE", g.m("SUBTRACT", v, 0.5)), 0.07, 0.11, 1, 0), g.m("GREATER_THAN", r2, 0.5))
    glyph = g.m("MULTIPLY", g.m("MAXIMUM", g.m("MAXIMUM", bar, diag), hor), band)
    ring_a = g.mr(g.m("ABSOLUTE", g.m("SUBTRACT", r0, 0.40)), 0.004, 0.009, 1, 0)
    ring_b = g.mr(g.m("ABSOLUTE", g.m("SUBTRACT", r0, 0.545)), 0.004, 0.009, 1, 0)
    ring_c = g.mr(g.m("ABSOLUTE", g.m("SUBTRACT", r0, 0.17)), 0.003, 0.008, 1, 0)
    dth = g.m("MULTIPLY", g.m("SUBTRACT", g.m("FRACT", g.m("ADD", g.m("MULTIPLY", t, 8), 0.5)), 0.5), 2 * pi / 8)
    star = g.m("MULTIPLY", g.mr(g.m("ABSOLUTE", g.m("MULTIPLY", dth, r0)), 0.003, 0.008, 1, 0),
               g.m("MULTIPLY", g.mr(r0, 0.17, 0.19, 0, 1), g.mr(r0, 0.38, 0.40, 1, 0)))
    engr = g.m("MAXIMUM", g.m("MAXIMUM", glyph, star), g.m("MAXIMUM", ring_a, g.m("MAXIMUM", ring_b, ring_c)))
    # ---- cracks (turbulence-warped voronoi edges) with a glowing subset
    _f, wc = g.noise(P, 2.2, 6, 0.6)
    Pw = g.vm("ADD", P, g.vm("SCALE", wc, k=0.22))
    crack = g.m("MULTIPLY", g.mr(g.vor(Pw, 1.15, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.011, 1, 0),
                g.mr(g.noise(P, 0.55, 2)[0], 0.47, 0.55, 0, 1))
    crack2 = g.m("MULTIPLY", g.mr(g.vor(Pw, 3.4, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.007, 1, 0),
                 g.mr(g.noise(g.vm("ADD", P, (3, 1, 0)), 0.8, 2)[0], 0.53, 0.6, 0, 1))
    cracks = g.m("MAXIMUM", crack, crack2)
    glow_sel = g.mr(g.noise(g.vm("ADD", P, (7, 2, 0)), 0.7, 2)[0], 0.5, 0.58, 0, 1)
    crack_glow = g.m("MULTIPLY", cracks, glow_sel)
    emask = g.m("ADD", crack_glow, g.m("MULTIPLY", engr, 0.85), clamp=True)
    # ---- splat layers: stone / moss / ash / puddles
    fine, _ = g.noise(P, 7, 8, 0.62)
    stone = g.mix(rnd, (0.032, 0.029, 0.027), (0.085, 0.077, 0.069))
    stone = g.mix(1.0, stone, g.gray(g.m("ADD", 0.62, g.m("MULTIPLY", fine, 0.75))), "MULTIPLY")
    edge_r = g.mr(r0, 1.7, 3.1, 0.0, 0.75)
    moss_m = g.m("MULTIPLY", g.m("ADD", g.m("MULTIPLY", groove, 0.8), edge_r, clamp=True),
                 g.mr(g.noise(P, 2.4, 6, 0.6)[0], 0.44, 0.62, 0, 1))
    base = g.mix(moss_m, stone, (0.017, 0.026, 0.011))
    ash_m = g.m("MULTIPLY", g.mr(g.noise(g.vm("ADD", P, (11, 3, 0)), 0.75, 6, 0.65)[0], 0.5, 0.66, 0, 0.75),
                g.m("SUBTRACT", 1, g.m("MULTIPLY", groove, 0.6)))
    base = g.mix(ash_m, base, (0.13, 0.122, 0.115))
    base = g.mix(g.m("MULTIPLY", groove, 0.75), base, (0.006, 0.006, 0.006))
    base = g.mix(g.m("MULTIPLY", cracks, 0.85), base, (0.004, 0.002, 0.002))
    base = g.mix(g.m("MULTIPLY", engr, 0.6), base, (0.01, 0.004, 0.003))
    puddle = g.m("MULTIPLY", g.mr(g.noise(g.vm("ADD", P, (5, 9, 0)), 0.42, 3)[0], 0.6, 0.64, 0, 1),
                 g.m("MULTIPLY", g.m("SUBTRACT", 1, inside), g.mr(r0, 2.5, 2.9, 1, 0)))
    base = g.mix(g.m("MULTIPLY", puddle, 0.55), base, (0.0, 0.0, 0.0))
    rough = g.m("ADD", 0.68, g.m("MULTIPLY", fine, 0.2))
    rough = g.mixf(g.m("MAXIMUM", groove, moss_m), rough, 0.95)
    rough = g.mixf(g.m("MULTIPLY", g.mr(r0, 0.0, 1.8, 1, 0), 0.35), rough, 0.42)   # worn, polished centre
    rough = g.mixf(puddle, rough, 0.04)
    chips = g.vor(P, 9, "F1").outputs["Distance"]
    h = g.m("ADD", g.m("MULTIPLY", rnd, 0.18), g.m("MULTIPLY", fine, 0.45))
    h = g.m("ADD", h, g.m("MULTIPLY", chips, 0.18))
    h = g.m("MULTIPLY", h, bevel_h)
    h = g.m("ADD", h, g.m("MULTIPLY", bevel_h, 0.6))
    h = g.m("SUBTRACT", h, g.m("ADD", g.m("MULTIPLY", cracks, 0.5), g.m("MULTIPLY", engr, 0.55)))
    h = g.mixf(puddle, h, 0.55)
    return g.finish(base, rough, 0.0, emask, (*GLOW, 1), h, 0.65, 0.022)


def mat_stone():
    g = G("M_Stone"); P = g.P
    R, Gm, Bc = g.attr()[:3]
    fine, _ = g.noise(P, 9, 8, 0.62)
    big, _ = g.noise(P, 1.1, 4)
    tint = g.mix(g.m("POWER", R, 1.5), (0.022, 0.022, 0.025), (0.1, 0.097, 0.095))
    base = g.mix(1.0, tint, g.gray(g.m("ADD", 0.62, g.m("MULTIPLY", fine, 0.7))), "MULTIPLY")
    e = g.edge(0.025)
    base = g.mix(g.m("MULTIPLY", e, 0.55), base, (0.16, 0.155, 0.15))
    base = g.mix(1.0, base, g.gray(g.mr(g.ao(0.3), 0, 1, 0.3, 1)), "MULTIPLY")
    grime = g.m("MULTIPLY", Gm, g.mr(g.noise(P, 2.6, 6)[0], 0.38, 0.62, 0, 1))
    base = g.mix(grime, base, (0.018, 0.024, 0.013))
    soot = g.mr(big, 0.55, 0.7, 0, 0.7)
    base = g.mix(soot, base, (0.012, 0.011, 0.011))
    _f, wc = g.noise(P, 2.5, 5, 0.6)
    Pw = g.vm("ADD", P, g.vm("SCALE", wc, k=0.2))
    cr = g.mr(g.vor(Pw, 1.9, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.006, 1, 0)
    cr = g.m("MULTIPLY", cr, g.mr(g.noise(g.vm("ADD", P, (4, 4, 2)), 0.45, 2)[0], 0.62, 0.66, 0, 1))
    base = g.mix(cr, base, (0.004, 0.002, 0.002))
    corr = g.m("MULTIPLY", g.mr(g.m("ADD", Bc, g.m("MULTIPLY", g.m("SUBTRACT", g.noise(P, 1.8, 6)[0], 0.5), 1.2)), 0.45, 0.6, 0, 1), 1.0)
    ocr = g.mr(g.vor(Pw, 3.2, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.01, 1, 0)
    base = g.mix(corr, base, g.mix(ocr, (0.008, 0.007, 0.008), (0.02, 0.004, 0.003)))
    cr = g.m("MAXIMUM", g.m("MULTIPLY", cr, 0.12), g.m("MULTIPLY", g.m("MULTIPLY", ocr, corr), 0.6))
    chips = g.vor(P, 5.5, "F1").outputs["Distance"]
    strata, _ = g.noise(g.vm("MULTIPLY", P, (1, 1, 7)), 1.6, 3)
    h = g.m("ADD", g.m("MULTIPLY", fine, 0.45), g.m("MULTIPLY", chips, 0.3))
    h = g.m("ADD", h, g.m("MULTIPLY", strata, 0.25))
    h = g.m("SUBTRACT", h, g.m("MULTIPLY", cr, 0.6))
    rough = g.mixf(grime, g.m("ADD", 0.74, g.m("MULTIPLY", fine, 0.18)), 0.95)
    rough = g.mixf(corr, rough, 0.22)
    return g.finish(base, rough, 0.0, cr, (*GLOW, 1), h, 0.9, 0.03)


def mat_obsidian():
    g = G("M_Obsidian"); P = g.P
    _f, wc = g.noise(P, 6, 8)
    Pw = g.vm("ADD", P, g.vm("SCALE", wc, k=0.08))
    crack = g.mr(g.vor(Pw, 2.6, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.012, 1, 0)
    crack = g.m("MULTIPLY", crack, g.mr(g.noise(P, 1.1, 2)[0], 0.5, 0.6, 0, 1))
    e = g.edge(0.02, 0.995, 0.9)
    base = g.mix(e, (0.006, 0.005, 0.006), (0.075, 0.068, 0.072))
    base = g.mix(1.0, base, g.gray(g.mr(g.ao(0.25), 0, 1, 0.35, 1)), "MULTIPLY")
    grit, _ = g.noise(P, 26, 12, 0.7)
    chip = g.vor(P, 10, "F1").outputs["Distance"]
    h = g.m("ADD", g.m("MULTIPLY", grit, 0.5), g.m("MULTIPLY", chip, 0.35))
    h = g.m("ADD", h, crack)
    rough = g.mr(grit, 0.2, 0.8, 0.16, 0.55)
    return g.finish(base, rough, 0.0, crack, (*GLOW, 1), h, 0.7, 0.03)


def mat_metal():
    g = G("M_Metal"); P = g.P
    rust_m = g.mr(g.noise(P, 4.5, 8, 0.65)[0], 0.48, 0.66, 0, 1)
    fine, _ = g.noise(P, 30, 6)
    base = g.mix(rust_m, (0.045, 0.042, 0.04), (0.085, 0.04, 0.02))
    base = g.mix(g.m("MULTIPLY", g.edge(0.008), 0.6), base, (0.22, 0.2, 0.19))
    metal = g.mixf(rust_m, 0.9, 0.25)
    rough = g.mixf(rust_m, g.m("ADD", 0.42, g.m("MULTIPLY", fine, 0.2)), 0.85)
    h = g.m("ADD", g.m("MULTIPLY", rust_m, 0.5), g.m("MULTIPLY", fine, 0.3))
    return g.finish(base, rough, metal, None, (0, 0, 0, 1), h, 0.4, 0.01)


def mat_crystal():
    g = G("M_Crystal"); P = g.P
    _R, L, _B = g.attr()[:3]                     # G = 0 base -> 1 tip along each crystal
    e = g.edge(0.012, 0.995, 0.8)
    vein = g.mr(g.vor(P, 6, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.02, 1, 0)
    core = g.mr(L, 0.0, 0.5, 0.55, 0.0)
    em = g.m("ADD", g.m("MULTIPLY", e, 1.0), g.m("MULTIPLY", core, 0.6))
    em = g.m("ADD", em, g.m("MULTIPLY", vein, 0.6), clamp=True)
    em = g.m("ADD", em, 0.02, clamp=True)
    base = g.mix(em, (0.012, 0.006, 0.008), (0.3, 0.02, 0.015))
    h = g.m("MULTIPLY", g.noise(P, 14, 4)[0], 0.3)
    return g.finish(base, 0.12, 0.0, em, (*GLOW, 1), h, 0.2, 0.01)


def mat_coal():
    g = G("M_Coal"); P = g.P
    d = g.vor(P, 14, "DISTANCE_TO_EDGE").outputs["Distance"]
    hot = g.m("ADD", g.mr(d, 0.0, 0.06, 1.0, 0.15), g.m("MULTIPLY", g.noise(P, 8)[0], 0.3), clamp=True)
    base = g.mix(hot, (0.02, 0.012, 0.01), (0.6, 0.18, 0.04))
    return g.finish(base, 0.8, 0.0, hot, (*EMBER, 1), g.m("SUBTRACT", 1, hot), 0.6, 0.01)


def mat_rift():
    g = G("M_Rift"); P = g.P
    x, _y, z = g.sep(P)[:3]
    vy = g.m("DIVIDE", g.m("SUBTRACT", z, 1.25), 1.35)
    rr = g.vm("LENGTH", g.comb(g.m("DIVIDE", x, 0.8), vy, 0))
    ang = g.m("ADD", g.m("ARCTAN2", vy, x), g.m("MULTIPLY", rr, 4.5))
    sw = g.comb(g.m("MULTIPLY", g.m("COSINE", ang), rr), g.m("MULTIPLY", g.m("SINE", ang), rr), 0.3)
    f, _ = g.noise(sw, 2.6, 9, 0.62, 1.6)
    f2, _ = g.noise(g.vm("MULTIPLY", sw, (3, 3, 1)), 4.0, 6, 0.6, 0.5)
    inten = g.m("MULTIPLY", g.m("ADD", g.m("MULTIPLY", f, 1.1), g.m("MULTIPLY", f2, 0.4)),
                g.mr(rr, 0.0, 1.05, 1.25, 0.35))
    ramp = g.N.new("ShaderNodeValToRGB"); g.i(ramp.inputs[0], g.m("MULTIPLY", inten, 0.75))
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.22, (0.05, 0.0, 0.004, 1)
    el[1].position, el[1].color = 0.95, (1.0, 0.62, 0.38, 1)
    e2 = el.new(0.45); e2.color = (0.45, 0.01, 0.01, 1)
    e3 = el.new(0.68); e3.color = (1.0, 0.07, 0.02, 1)
    lat = g.mr(g.vor(g.comb(x, z, 0), 2.6, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.025, 1, 0)
    lat = g.m("MULTIPLY", lat, g.mr(rr, 0.15, 0.8, 0.25, 0.95))
    col = g.mix(g.m("MULTIPLY", lat, 0.9), ramp.outputs[0], (0.0, 0.0, 0.0))
    return g.finish(col, 0.3, 0.0, None, col, None)


M_FLOOR, M_STONE, M_OBS, M_METAL = mat_floor(), mat_stone(), mat_obsidian(), mat_metal()
M_CRYS, M_COAL, M_RIFT = mat_crystal(), mat_coal(), mat_rift()

# ============================================================ geometry helpers
GROUPS = {k: [] for k in ("Floor", "Walls", "Ceiling", "Props", "Emissive")}


def rmat(x, y, z, loc):
    """Matrix from (orthonormal-ish) axes; fixes handedness so normals stay outward."""
    x, y = Vector(x).normalized(), Vector(y).normalized()
    z = x.cross(y).normalized() if z is None else Vector(z).normalized()
    M = Matrix((x, y, z)).transposed()
    if M.determinant() < 0:
        M = Matrix((-x, y, z)).transposed()
    M = M.to_4x4(); M.translation = Vector(loc); return M


def finalize(name, bm, mat, group, col=None, smooth=False, low=None):
    """col: callable(world_co, local_index)->(r,g,b) or a constant tuple.
    low: callable(face)->bool marks faces the player never sees (exterior shell) -> tiny UV islands."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    lay = bm.faces.layers.int.new("uvlow")
    if low:
        for f in bm.faces: f[lay] = 1 if low(f) else 0
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    me.materials.append(mat)
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for k, v in enumerate(me.vertices):
        c = col(v.co, k) if callable(col) else (col or (0, 0, 0))
        ca.data[k].color = (c[0], c[1], c[2], 1)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    GROUPS[group].append(o); return o


def block_bm(sx, sy, sz, chip=0.3, bevel=0.022, jit=0.01):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    for _ in range(2):
        if random.random() < chip:
            c = Vector((random.choice((-1, 1)) * sx / 2, random.choice((-1, 1)) * sy / 2, random.choice((-1, 1)) * sz / 2))
            nrm = (Vector((c.x / sx, c.y / sy, c.z / sz)).normalized()
                   + Vector([random.uniform(-.35, .35) for _ in range(3)])).normalized()
            depth = random.uniform(0.05, 0.14) * min(sx, sy, sz) / 0.4
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=c - nrm * depth,
                                   plane_no=nrm, clear_outer=True)
            bnd = [e for e in bm.edges if e.is_boundary]
            if bnd: bmesh.ops.contextual_create(bm, geom=bnd)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
    for v in bm.verts:
        v.co += Vector([random.uniform(-jit, jit) for _ in range(3)])
    return bm


def lathe(profile, segs, cap_bottom=True, cap_top=False, phase=0.0):
    bm = bmesh.new(); rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * pi * k / segs + phase), r * math.sin(2 * pi * k / segs + phase), z))
                          for k in range(segs)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1: continue
        n = max(len(a), len(b))
        for k in range(n):
            if len(a) == 1:   bm.faces.new((a[0], b[k], b[(k + 1) % n]))
            elif len(b) == 1: bm.faces.new((a[k], a[(k + 1) % n], b[0]))
            else:             bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if cap_bottom and len(rings[0]) > 1: bm.faces.new(rings[0][::-1])
    if cap_top and len(rings[-1]) > 1: bm.faces.new(rings[-1])
    return bm


def rock_bm(r, sub=1, disp=0.25, squash=(1, 1, 1), seed=0.0):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    off = Vector((seed, seed * 1.7, seed * 0.3))
    for v in bm.verts:
        d = 1 + disp * noise.noise(v.co * (1.6 / r) + off) + random.uniform(-disp, disp) * 0.35
        v.co = Vector((v.co.x * squash[0], v.co.y * squash[1], v.co.z * squash[2])) * d
    return bm


def crystal_bm(w, L, segs=6):
    p = random.uniform(0, 1)
    return lathe([(w, 0), (w * random.uniform(0.95, 1.15), L * random.uniform(0.6, 0.78)), (0, L)], segs, phase=p)


def place(bm, M):
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts); return bm


def polar(r, a, z=0.0):
    return Vector((r * math.cos(a), r * math.sin(a), z))


def adiff(a, b):
    return (a - b + pi) % (2 * pi) - pi


def in_entrance(theta, z, pad=0.0):
    s = R_WALL * adiff(theta, ENT)
    if abs(s) > ENT_W + pad: return False
    if z < ENT_SPRING: return True
    return s * s + (z - ENT_SPRING) ** 2 < (ENT_W + pad) ** 2


def in_breach(theta, z):
    s = R_WALL * adiff(theta, FAR)
    return (s / 1.25) ** 2 + ((z - 0.9) / 1.55) ** 2 < 1.0 + 0.22 * math.sin(3.1 * s + 2.3 * z)


CORR_SRC = []   # (point, radius) sources of obsidian corruption creeping over stone


def corruption(co):
    a = math.atan2(co.y, co.x); s = R_WALL * abs(adiff(a, FAR))
    c = max(0.0, 1.0 - max(0.0, ((s / 2.1) ** 2 + ((co.z - 0.8) / 2.4) ** 2) ** 0.5 - 0.45) * 1.4)
    for p, r in CORR_SRC:
        c = max(c, 1.0 - (co - p).length / r)
    return max(0.0, min(1.0, c))


def grime_col(rand):
    return lambda co, k: (rand, max(0.0, min(1.0, 1.05 - co.z / 1.3)) + 0.25 * max(0, noise.noise(co * 1.3)), corruption(co))


# ============================================================ FLOOR
bm = bmesh.new()
segs, radii = 72, [0.18, 0.45, 0.75, 1.15, 1.6, 2.05, 2.5, 2.95, 3.35, 3.72]
c = bm.verts.new((0, 0, 0)); prev = None
for rad in radii:
    ring = [bm.verts.new((rad * math.cos(2 * pi * k / segs), rad * math.sin(2 * pi * k / segs), 0)) for k in range(segs)]
    for k in range(segs):
        if prev is None: bm.faces.new((c, ring[k], ring[(k + 1) % segs]))
        else: bm.faces.new((prev[k], ring[k], ring[(k + 1) % segs], prev[(k + 1) % segs]))
    prev = ring
for f in bm.faces:
    if f.normal.z < 0: f.normal_flip()
bm.normal_update()
finalize("Floor", bm, M_FLOOR, "Floor")

CLUSTERS = [(-8, 0.0, 6), (62, 0.0, 5), (118, 0.0, 5), (178, 0.0, 7), (212, 0.0, 4), (-60, 0.0, 4),
            (-122, 0.0, 4), (10, 2.3, 4), (195, 2.1, 4), (100, 2.6, 3), (-20, 2.7, 3)]
for adeg, zz, n in CLUSTERS:
    CORR_SRC.append((polar(3.2, math.radians(adeg), zz + 0.2), 0.55 + 0.08 * n))
# ============================================================ WALL RING (ashlar blocks)
C = 2 * pi * R_WALL
z = 0.0
row = 0
while z < WALL_H - 0.05:
    h = min(random.uniform(0.3, 0.56), WALL_H - z)
    if WALL_H - z - h < 0.2: h = WALL_H - z
    a0 = random.uniform(0, 2 * pi); s = 0.0
    while s < C - 0.05:
        Lb = random.uniform(0.55, 1.05)
        if C - s - Lb < 0.35: Lb = C - s
        ac = a0 + (s + Lb / 2) / R_WALL
        samples = [a0 + (s + f * Lb) / R_WALL for f in (0.0, 0.5, 1.0)]
        skip = any(in_entrance(a, zz, 0.32) for a in samples for zz in (z + 0.02, z + h - 0.02))
        skip = skip or in_breach(ac, z + h / 2)
        missing = (not skip) and z > 0.6 and random.random() < 0.07
        if not skip and not missing:
            depth = random.uniform(0.3, 0.42)
            bm = block_bm(Lb - 0.04, depth, h - 0.04, chip=0.45, bevel=0.03)
            rad = R_WALL + depth / 2 + random.uniform(-0.02, 0.08)
            d = polar(1, ac); t = Vector((-math.sin(ac), math.cos(ac), 0))
            M = rmat(t, d, (0, 0, 1), polar(rad, ac, z + h / 2)) @ Euler(
                [random.uniform(-0.05, 0.05) for _ in range(3)]).to_matrix().to_4x4()
            place(bm, M)
            bm.normal_update()
            hidden = [f for f in bm.faces if all(v.co.xy.length > R_BACK + 0.03 for v in f.verts)
                      or (f.calc_center_median().xy.length > R_BACK - 0.02 and f.normal.dot(d) > 0.6)]
            bmesh.ops.delete(bm, geom=hidden, context="FACES")
            finalize(f"WallBlock_{row}_{int(s * 10)}", bm, M_STONE, "Walls", grime_col(random.random()))
        s += Lb
    z += h; row += 1

# backing shell (obsidian rock, guarantees the ring is closed; red veins show through missing blocks)
bm = lathe([(R_BACK, -0.05), (R_BACK, 1.0), (R_BACK, 2.0), (R_BACK, 3.35)], 72, cap_bottom=False)
for v in bm.verts:
    v.co.xy *= 1 + 0.012 * noise.noise(v.co * 1.7)
dele = [f for f in bm.faces if in_entrance(math.atan2(f.calc_center_median().y, f.calc_center_median().x),
                                           f.calc_center_median().z, 0.22)]
bmesh.ops.delete(bm, geom=dele, context="FACES")
bm.normal_update()
bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-0.25)   # lathe normals face outward -> grow outward
finalize("WallBacking", bm, M_OBS, "Walls",
         low=lambda f: f.normal.dot(f.calc_center_median().xy.to_3d().normalized()) > -0.3)

# cornice ring at the springing of the vault
n_c = 34
for k in range(n_c):
    a = 2 * pi * k / n_c
    bm = block_bm(2 * pi * 3.3 / n_c - 0.03, 0.55, 0.22, chip=0.4)
    place(bm, rmat(Vector((-math.sin(a), math.cos(a), 0)), polar(1, a), (0, 0, 1), polar(3.32, a, WALL_H + 0.11)))
    finalize(f"Cornice_{k}", bm, M_STONE, "Walls", (random.random(), 0.15, 0))

# ============================================================ ENTRANCE ARCH + SEALED RIFT (+Y)
dE, tE, Z = polar(1, ENT), Vector((-math.sin(ENT), math.cos(ENT), 0)), Vector((0, 0, 1))


def epos(s, zz, dd): return dE * dd + tE * s + Z * zz


for side in (-1, 1):                                   # jambs
    zz = 0.0
    while zz < ENT_SPRING - 0.05:
        hh = min(random.uniform(0.4, 0.5), ENT_SPRING - zz)
        bm = block_bm(0.34, 0.72, hh - 0.025, chip=0.3)
        place(bm, rmat(tE, dE, Z, epos(side * (ENT_W + 0.17), zz + hh / 2, 3.4)))
        finalize(f"Jamb_{side}_{int(zz * 10)}", bm, M_STONE, "Walls", grime_col(random.random()))
        zz += hh
NV = 11
for k in range(NV):
    al = pi * (k + 0.5) / NV
    key = k == NV // 2
    rdir = tE * math.cos(al) + Z * math.sin(al); tdir = -tE * math.sin(al) + Z * math.cos(al)
    rad = ENT_W + (0.2 if key else 0.17)
    bm = block_bm(pi * (ENT_W + 0.17) / NV - 0.025, 0.72 + (0.1 if key else 0), 0.4 if key else 0.34, chip=0.25)
    c = epos(0, ENT_SPRING, 3.4 - (0.05 if key else 0)) + rdir * rad
    place(bm, rmat(tdir, dE, rdir, c))
    finalize(f"Voussoir_{k}", bm, M_STONE, "Walls", (random.random(), 0.1, 0))
# plate closing the tunnel behind the rift
bm = block_bm(2.6, 0.12, 3.0, chip=0)
place(bm, rmat(tE, dE, Z, epos(0, 1.4, 3.86)))
finalize("RiftBackPlate", bm, M_OBS, "Walls", low=lambda f: f.normal.dot(dE) > -0.5)
# rift membrane (arch shaped, recessed)
bm = bmesh.new()
outline = [(-ENT_W - 0.03, 0.0), (ENT_W + 0.03, 0.0)]
outline += [((ENT_W + 0.03) * math.cos(pi * k / 16), ENT_SPRING + (ENT_W + 0.03) * math.sin(pi * k / 16)) for k in range(17)]
vs = [bm.verts.new(epos(s_, z_, 3.66)) for s_, z_ in outline]
bm.faces.new(vs)
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
for f in bm.faces:
    if f.normal.dot(dE) > 0: f.normal_flip()
finalize("RiftMembrane", bm, M_RIFT, "Emissive")
# keystone crystal
for j in range(3):
    dirv = (-Z * 1.0 + dE * -0.6 + tE * random.uniform(-0.5, 0.5)).normalized()
    bm = crystal_bm(0.035, random.uniform(0.18, 0.3))
    q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = epos(0, ENT_SPRING + ENT_W + 0.02, 3.18)
    place(bm, q)
    finalize(f"KeyCrystal_{j}", bm, M_CRYS, "Emissive", lambda co, k, o=q.translation: (0, min(1, (o - co).length / 0.3), 0))

# ============================================================ PILLARS
PILLARS = []
BROKEN = {1, 4, 6}
for k in range(8):
    a = math.radians(22.5 + 45 * k)
    PILLARS.append((a, k not in BROKEN))
    base = polar(2.98, a)
    d = polar(1, a); t = Vector((-math.sin(a), math.cos(a), 0))
    bm = block_bm(0.62, 0.62, 0.24, chip=0.4)
    place(bm, rmat(t, d, Z, base + Z * 0.12)); finalize(f"Plinth_{k}", bm, M_STONE, "Props", grime_col(random.random()))
    top = 2.86 if k not in BROKEN else random.uniform(1.05, 1.9)
    prof = [(0.27, 0.24), (0.25, 0.3), (0.215, 0.36)]
    nz = 6
    for j in range(1, nz + 1):
        zz = 0.36 + (top - 0.36) * j / nz
        ent = 1 - 0.07 * ((zz - 0.36) / 2.5)
        prof.append((0.205 * ent, zz))
    if k in BROKEN:
        bm = lathe(prof, 8, cap_bottom=True, cap_top=True, phase=pi / 8)
        topv = [v for v in bm.verts if abs(v.co.z - top) < 1e-4]
        for v in topv: v.co.z += random.uniform(-0.18, 0.12)
        cv = [f for f in bm.faces if len(f.verts) == 8 and f.calc_center_median().z > top - 0.3]
        if cv: bmesh.ops.poke(bm, faces=cv)
        for v in bm.verts:
            if v.co.z > top - 0.25 and v.co.xy.length < 0.05: v.co.z += random.uniform(-0.12, 0.05)
    else:
        prof += [(0.24, 2.95), (0.29, 3.0)]
        bm = lathe(prof, 8, cap_bottom=True, cap_top=True, phase=pi / 8)
    for v in bm.verts:
        v.co += Vector([random.uniform(-0.008, 0.008) for _ in range(3)])
    place(bm, Matrix.Translation(base) @ Matrix.Rotation(a, 4, "Z"))
    finalize(f"Shaft_{k}", bm, M_STONE, "Props", grime_col(random.random()))
    if k not in BROKEN:
        bm = block_bm(0.66, 0.66, 0.16, chip=0.3)
        place(bm, rmat(t, d, Z, base + Z * 3.07)); finalize(f"Abacus_{k}", bm, M_STONE, "Props", (random.random(), 0.1, 0))
    else:   # fallen drums beside the broken pillar, lying tangentially, outside the clear radius
        for j in range(2):
            ln = random.uniform(0.4, 0.65)
            bm = lathe([(0.2, -ln / 2), (0.2, ln / 2)], 8, cap_bottom=True, cap_top=True)
            for v in bm.verts: v.co += Vector([random.uniform(-0.02, 0.02) for _ in range(3)])
            side = 1 if j == 0 else -1
            pos = polar(2.68 + random.uniform(0, 0.12), a + side * random.uniform(0.17, 0.26), 0.19)
            tt = Vector((-math.sin(a), math.cos(a), 0)) + d * random.uniform(-0.3, 0.3)
            M = rmat(Z.cross(tt), Z, tt, pos) if False else None
            q = tt.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = pos
            place(bm, q); finalize(f"Drum_{k}_{j}", bm, M_STONE, "Props", grime_col(random.random()))

# ============================================================ VAULT (Ceiling group)
def dome_z(rho): return 3.05 + 1.55 * math.sqrt(max(0.0, 1 - (rho / 3.55) ** 2))


prof = [(3.55 * math.cos(p), 3.05 + 1.55 * math.sin(p)) for p in [pi / 2 * j / 10 for j in range(10)]] + [(0, 4.6)]
prof = [(3.55, 2.9)] + prof
bm = lathe(prof, 48, cap_bottom=False)
for v in bm.verts:
    v.co += v.co.normalized() * 0.06 * noise.noise(v.co * 1.4) if v.co.length > 0 else Vector()
bm.normal_update()
bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-0.3)
finalize("VaultShell", bm, M_STONE, "Ceiling", lambda co, k: (0.3 + 0.4 * noise.noise(co * 2) ** 2, 0.25, 0), smooth=True,
         low=lambda f: f.normal.dot(f.calc_center_median() - Vector((0, 0, 3.0))) > 0)

RIB_END = 0.95
for a, ok in PILLARS:
    if not ok:      # stub corbel where a rib has fallen
        bm = block_bm(0.4, 0.5, 0.3, chip=0.6); d = polar(1, a)
        place(bm, rmat(Vector((-math.sin(a), math.cos(a), 0)), d, Z, polar(3.05, a, WALL_H + 0.38)))
        finalize(f"Corbel_{int(math.degrees(a))}", bm, M_STONE, "Ceiling", (random.random(), 0.2, 0))
        continue
    nb = 10
    psi_end = math.acos(RIB_END / 2.98)
    for j in range(nb):
        p0, p1 = psi_end * j / nb, psi_end * (j + 1) / nb
        def rp(p): return polar(2.98 * math.cos(p), a, 3.15 + 1.32 * math.sin(p))
        c0, c1 = rp(p0), rp(p1)
        along = (c1 - c0); ln = along.length
        side = Vector((-math.sin(a), math.cos(a), 0))
        bm = block_bm(0.26, ln - 0.02, 0.3, chip=0.25, bevel=0.018)
        nrm = along.normalized().cross(side)
        place(bm, rmat(side, along, None, (c0 + c1) / 2 + (nrm if nrm.z > 0 else -nrm) * 0.05))
        finalize(f"Rib_{int(math.degrees(a))}_{j}", bm, M_STONE, "Ceiling", (random.random(), 0.15, 0))
# oculus ring where the ribs meet
for k in range(14):
    a = 2 * pi * k / 14
    bm = block_bm(2 * pi * 1.0 / 14 - 0.03, 0.34, 0.32, chip=0.4)
    place(bm, rmat(Vector((-math.sin(a), math.cos(a), 0)), polar(1, a), Z, polar(1.0, a, 4.38)))
    finalize(f"Oculus_{k}", bm, M_STONE, "Ceiling", (random.random(), 0.2, 0))
# obsidian growth plugging the broken crown + stalactite shards
bm = rock_bm(1.0, sub=2, disp=0.22, squash=(1.05, 1.05, 0.42), seed=3.0)
place(bm, Matrix.Translation((0, 0, 4.42)))
finalize("CrownMass", bm, M_OBS, "Ceiling")
for j in range(16):
    a = random.uniform(0, 2 * pi); rr = random.uniform(0.0, 0.85)
    L = random.uniform(0.35, 1.0) * (1.15 - rr * 0.4)
    root = polar(rr, a, 4.3 - 0.15 * rr)
    dirv = Vector((math.cos(a) * rr * 0.5 + random.uniform(-0.2, 0.2), math.sin(a) * rr * 0.5 + random.uniform(-0.2, 0.2), -1)).normalized()
    if j % 3 == 0:
        bm = crystal_bm(random.uniform(0.04, 0.07), L * 0.8); mat = M_CRYS
    else:
        bm = lathe([(random.uniform(0.06, 0.13), 0), (0, L)], 5, phase=random.random()); mat = M_OBS
    q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
    place(bm, q)
    finalize(f"Stalactite_{j}", bm, mat, "Ceiling", lambda co, k, o=root, L=L: (0, min(1, (o - co).length / L), 0))

# ============================================================ CHAINS (metal, Ceiling group)
def chain(pts, name, pitch=0.07):
    # resample by arc length
    out = []; acc = 0.0; total = []
    for a_, b_ in zip(pts, pts[1:]): total.append((a_, b_, (b_ - a_).length))
    dist = 0.0; target = 0.0
    for a_, b_, l_ in total:
        while target <= dist + l_:
            f = (target - dist) / l_ if l_ > 0 else 0
            out.append((a_.lerp(b_, f), (b_ - a_).normalized())); target += pitch
        dist += l_
    bm = bmesh.new()
    for i_, (p, tdir) in enumerate(out):
        up = Vector((0, 0, 1)) if abs(tdir.z) < 0.9 else Vector((1, 0, 0))
        n1 = tdir.cross(up).normalized(); n2 = tdir.cross(n1).normalized()
        side = n1 if i_ % 2 == 0 else n2
        nrm = tdir.cross(side).normalized()
        R0, r0, segA, segB = 0.036, 0.01, 6, 4
        ring = []
        for ia in range(segA):
            th = 2 * pi * ia / segA
            cc = p + tdir * math.cos(th) * R0 * 1.45 + side * math.sin(th) * R0
            outw = (tdir * math.cos(th) * 1.0 + side * math.sin(th)).normalized()
            ring.append([bm.verts.new(cc + outw * math.cos(2 * pi * ib / segB) * r0 + nrm * math.sin(2 * pi * ib / segB) * r0)
                         for ib in range(segB)])
        for ia in range(segA):
            A, B = ring[ia], ring[(ia + 1) % segA]
            for ib in range(segB):
                bm.faces.new((A[ib], A[(ib + 1) % segB], B[(ib + 1) % segB], B[ib]))
    finalize(name, bm, M_METAL, "Ceiling", (0.5, 0.3, 0), smooth=True)


for k, (rho, adeg, L) in enumerate([(1.35, 205, 1.55), (1.9, 320, 1.25), (1.1, 35, 1.85), (2.3, 250, 0.95), (1.6, 120, 1.15)]):
    a = math.radians(adeg); top = polar(rho, a, dome_z(rho) - 0.12)
    sway = Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), 0))
    chain([top, top + sway * 0.5 - Z * L * 0.5, top + sway - Z * L], f"Chain_{k}")
for k, (a1, a2, sag) in enumerate([(5, 55, 0.75), (140, 192, 0.65), (262, 300, 0.55)]):
    p1 = polar(2.55, math.radians(a1), dome_z(2.55) - 0.12); p2 = polar(2.55, math.radians(a2), dome_z(2.55) - 0.12)
    pts = [p1.lerp(p2, f) - Z * sag * 4 * f * (1 - f) for f in [i / 24 for i in range(25)]]
    chain(pts, f"Swag_{k}")

# ============================================================ BREACH: obsidian mass bursting through the far wall
for j in range(7):
    a = FAR + random.uniform(-0.33, 0.33); zz = random.uniform(0.1, 2.2)
    rad = random.uniform(0.35, 0.65)
    rr = max(3.35, 2.4 + rad + 0.05 + (0.0 if zz > 2.4 else 0.15))
    bm = rock_bm(rad, sub=2, disp=0.28, squash=(1, 1, random.uniform(0.8, 1.3)), seed=j * 1.3)
    place(bm, Matrix.Translation(polar(rr, a, zz)) @ Euler([random.uniform(0, 3) for _ in range(3)]).to_matrix().to_4x4())
    finalize(f"BreachRock_{j}", bm, M_OBS, "Walls")


def safe_spike(root, dirv, L, minr=2.4, zclear=2.6):
    """shorten so the tip never enters the clear zone below head height"""
    for _ in range(20):
        tip = root + dirv * L
        if tip.z > zclear or tip.xy.length >= minr: return L
        L *= 0.88
    return L


for j in range(16):
    a = FAR + random.uniform(-0.38, 0.38); zz = random.uniform(0.0, 2.6) if j % 2 else random.uniform(0.0, 0.9)
    root = polar(3.25, a, zz)
    dirv = (polar(-1, a) * random.uniform(0.4, 0.9) + Z * random.uniform(0.3, 1.1) + polar(1, a + pi / 2) * random.uniform(-0.4, 0.4)).normalized()
    L = safe_spike(root, dirv, random.uniform(0.7, 1.7))
    if j % 2 == 0:
        bm = crystal_bm(random.uniform(0.07, 0.13), L); mat, grp = M_CRYS, "Emissive"
    else:
        bm = lathe([(random.uniform(0.1, 0.2), 0), (0, L)], 5, phase=random.random()); mat, grp = M_OBS, "Walls"
    q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
    place(bm, q)
    finalize(f"BreachShard_{j}", bm, mat, grp, lambda co, k, o=root, L=L: (0, min(1, (o - co).length / L), 0))

# hero shards: three dominant obsidian blades that give the breach a readable silhouette
for j, (da, zz, L, w, lean) in enumerate([(0.0, 0.0, 2.9, 0.3, 0.35), (-0.2, 0.2, 2.1, 0.22, 0.5), (0.22, 0.1, 2.3, 0.24, 0.45)]):
    a = FAR + da; root = polar(3.3, a, zz)
    dirv = (polar(-1, a) * lean + Z + polar(1, a + pi / 2) * da * 1.5).normalized()
    L = safe_spike(root, dirv, L)
    bm = lathe([(w, 0), (w * 0.8, L * 0.55), (0, L)], 5, phase=random.random())
    for v in bm.verts: v.co.x *= 0.6
    q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
    place(bm, q); finalize(f"HeroShard_{j}", bm, M_OBS, "Walls")

# ============================================================ BRAZIERS
BRAZIERS = [math.radians(d) for d in (28, 152, -38, -142)]
BR_R = 2.62
for k, a in enumerate(BRAZIERS):
    base = polar(BR_R, a)
    prof = [(0.2, 0.0), (0.2, 0.05), (0.12, 0.09), (0.065, 0.16), (0.05, 0.7), (0.08, 0.76), (0.09, 0.8),
            (0.26, 0.9), (0.3, 1.0), (0.27, 1.02), (0.2, 0.95), (0.0, 0.93)]
    bm = lathe(prof, 12, cap_bottom=True)
    for i_ in range(4):     # claw prongs on the rim
        th = 2 * pi * i_ / 4 + pi / 4
        sp = lathe([(0.03, 0), (0, 0.24)], 4)
        dirv = Vector((math.cos(th) * 0.5, math.sin(th) * 0.5, 1)).normalized()
        q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = (0.27 * math.cos(th), 0.27 * math.sin(th), 0.98)
        place(sp, q); tmp = bpy.data.meshes.new("tmp"); sp.to_mesh(tmp); sp.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    place(bm, Matrix.Translation(base))
    finalize(f"Brazier_{k}", bm, M_METAL, "Props", (0.5, 0.3, 0))
    for j in range(9):
        rr = random.uniform(0.0, 0.17); th = random.uniform(0, 2 * pi)
        bm = rock_bm(random.uniform(0.045, 0.075), sub=1, disp=0.3, seed=j)
        place(bm, Matrix.Translation(base + polar(rr, th, 0.96 + random.uniform(0, 0.04))))
        finalize(f"Coal_{k}_{j}", bm, M_COAL, "Emissive", (0, 0, 1))

# ============================================================ CRYSTAL CLUSTERS at the wall base / high on walls
for ci, (adeg, zz, n) in enumerate(CLUSTERS):
    a = math.radians(adeg)
    if any(abs(adiff(a, b)) < 0.18 for b in BRAZIERS): a += 0.22
    root0 = polar(3.18, a, zz)
    for j in range(n):
        root = root0 + polar(random.uniform(-0.14, 0.14), a + pi / 2) + Z * random.uniform(0, 0.15 if zz > 0 else 0.02)
        if zz > 0:
            dirv = (polar(-1, a) * random.uniform(0.5, 1.0) + Z * random.uniform(-0.6, 0.6) + polar(1, a + pi / 2) * random.uniform(-0.6, 0.6)).normalized()
        else:
            dirv = (polar(-1, a) * random.uniform(0.3, 0.8) + Z * random.uniform(0.5, 1.2) + polar(1, a + pi / 2) * random.uniform(-0.6, 0.6)).normalized()
        L = safe_spike(root, dirv, random.uniform(0.25, 0.75) * (1.3 if j == 0 else 1))
        bm = crystal_bm(random.uniform(0.04, 0.085), L)
        q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
        place(bm, q)
        finalize(f"Crystal_{ci}_{j}", bm, M_CRYS, "Emissive", lambda co, k, o=root, L=L: (0, min(1, (o - co).length / L), 0))

# ============================================================ RUBBLE (only 2.3 m < r)
placed = 0; tries = 0
while placed < 52 and tries < 2000:
    tries += 1
    a = random.uniform(0, 2 * pi)
    if abs(adiff(a, ENT)) < 0.2: continue
    if any(abs(adiff(a, b)) < 0.13 for b in BRAZIERS): continue
    big = random.random() < 0.35
    sz = random.uniform(0.12, 0.26) if big else random.uniform(0.04, 0.1)
    rr = random.uniform(2.35 + sz, 3.15)
    if big and random.random() < 0.5:
        bm = block_bm(sz * 2.2, sz * 1.6, sz * 1.2, chip=0.8, bevel=0.012); mat = M_STONE
        M = Matrix.Translation(polar(rr, a, sz * 0.45)) @ Euler((random.uniform(-.4, .4), random.uniform(-.4, .4), random.uniform(0, 6))).to_matrix().to_4x4()
    else:
        bm = rock_bm(sz, sub=1, disp=0.3, squash=(1, 1, 0.6), seed=placed * 0.7)
        mat = M_OBS if random.random() < 0.3 else M_STONE
        M = Matrix.Translation(polar(rr, a, sz * 0.3)) @ Euler((0, 0, random.uniform(0, 6))).to_matrix().to_4x4()
    place(bm, M)
    if min(v.co.xy.length for v in bm.verts) < R_CLEAR + 0.08:
        bm.free(); continue
    finalize(f"Rubble_{placed}", bm, mat, "Props", grime_col(random.random()))
    placed += 1

# ============================================================ validation: clear radius
bad = []
for gname, objs in GROUPS.items():
    if gname == "Floor": continue
    for o in objs:
        for v in o.data.vertices:
            if v.co.z < 2.3 and v.co.xy.length < R_CLEAR:
                bad.append(o.name); break
print("CLEAR-RADIUS VIOLATIONS:", bad)
fz = max(abs(v.co.z) for v in GROUPS["Floor"][0].data.vertices)
print("FLOOR max |z|:", fz)


def tri_count(objs):
    n = 0
    for o in objs:
        o.data.calc_loop_triangles(); n += len(o.data.loop_triangles)
    return n


for gname, objs in GROUPS.items():
    print(f"GROUP {gname}: {len(objs)} objs, {tri_count(objs)} tris")
print("TOTAL TRIS:", sum(tri_count(o) for o in GROUPS.values()))

# ============================================================ lights + markers
LIGHTS = []


def light(kind, name, loc, energy, col, size=0.1, rot=None):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = col
    if kind == "AREA": d.size = size[0]; d.shape = "RECTANGLE"; d.size_y = size[1]
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    if rot is not None: o.rotation_euler = rot
    LIGHTS.append(o); return o


MARKERS = []


def marker(name, loc):
    e = bpy.data.objects.new(name, None); e.location = loc; e.empty_display_size = 0.2
    sc.collection.objects.link(e); MARKERS.append(e)


for k, a in enumerate(BRAZIERS):
    p = polar(BR_R, a, 1.25)
    light("POINT", f"L_Brazier_{k}", p, 50, (1.0, 0.33, 0.08), 0.12)
    marker(f"Light_Brazier_{k}", p)
rift_c = epos(0, 1.3, 3.5)
light("AREA", "L_Rift", rift_c, 110, (1.0, 0.1, 0.05), (1.5, 2.4),
      rot=(dE * -1).to_track_quat("-Z", "Y").to_euler())
marker("Light_Rift", rift_c)
bp = polar(2.75, FAR, 1.2)
light("POINT", "L_Breach", bp, 70, (1.0, 0.07, 0.03), 0.4); marker("Light_Breach", bp)
light("POINT", "L_Crown", (0, 0, 3.75), 35, (1.0, 0.1, 0.04), 0.3); marker("Light_Crown", (0, 0, 3.75))
for ci, (adeg, zz, n) in enumerate(CLUSTERS[:7]):
    p = polar(2.85, math.radians(adeg), zz + 0.35)
    light("POINT", f"L_Crys_{ci}", p, 8, (1.0, 0.08, 0.03), 0.1)
light("AREA", "L_Ambient", (0, 0, 3.6), 110, (0.4, 0.5, 0.9), (4.0, 4.0))   # stands in for IBL bounce
marker("PlayerSpawn", polar(1.6, ENT)); marker("BossSpawn", polar(1.2, FAR))

# fog volumes (preview only - in Unity use URP fog + particle ground mist)
def fog(name, r, z0, z1, dens, col):
    bm = lathe([(r, z0), (r, z1)], 24, cap_bottom=True, cap_top=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = dens; v.inputs["Color"].default_value = (*col, 1)
    v.inputs["Anisotropy"].default_value = 0.35
    nt.links.new(v.outputs[0], o_.inputs["Volume"]); me.materials.append(m)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o


FOG = [fog("FogRoom", 3.15, 0.0, 4.4, 0.012, (0.62, 0.64, 0.7)),
       fog("FogGround", 3.15, 0.0, 0.3, 0.12, (0.55, 0.55, 0.58))]

# ============================================================ world / render settings
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.003, 0.002, 0.002, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 2; sc.cycles.transmission_bounces = 2; sc.cycles.volume_bounces = 0
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.resolution_percentage = int(os.environ.get("PCT", 100))
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"
sc.view_settings.exposure = float(os.environ.get("EXPOSURE", 0.0))


def camera(name, loc, target, lens):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_start = 0.05
    c = bpy.data.objects.new(name, cd); sc.collection.objects.link(c); c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return c


CAMS = {
    "entrance": camera("CamEntrance", polar(2.05, ENT, 1.5), polar(3.2, FAR, 1.2), 20),
    "overview": camera("CamOverview", Vector((3.4, 5.6, 7.6)), Vector((0.0, -0.5, 0.4)), 20),
    "up": camera("CamUp", polar(1.2, FAR, 1.4), Vector((0, 1.4, 4.0)), 16),
}


def render(view, objs_ceiling):
    os.makedirs(RENDER_DIR, exist_ok=True)
    sc.camera = CAMS[view]
    for o in objs_ceiling: o.visible_camera = view != "overview"
    for f_ in FOG: f_.hide_render = False
    sc.render.filepath = os.path.join(RENDER_DIR, f"{view}_raw.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", sc.render.filepath)


# ============================================================ tiling detail maps (periodic FFT noise)
def make_detail(n=1024):
    import numpy as np
    rng = np.random.default_rng(5)
    fx = np.fft.fftfreq(n)[:, None]; fy = np.fft.fftfreq(n)[None, :]; f = np.sqrt(fx ** 2 + fy ** 2); f[0, 0] = 1
    def fn(power, lo=0.0):
        ph = rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n)); amp = 1 / f ** power; amp[0, 0] = 0; amp[f < lo] = 0
        h = np.real(np.fft.ifft2(ph * amp)); return (h - h.mean()) / h.std()
    grain, fine = fn(1.7, 0.004), fn(0.9, 0.03)
    ridge = np.clip((1 - np.abs(fn(1.9, 0.004)) - 0.82) / 0.18, 0, 1) ** 2
    h = grain * 0.5 + fine * 0.3 - ridge * 1.4
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    k = 0.45 / np.std(np.hypot(dx, dy))
    nx, ny, nz = -dx * k, -dy * k, np.ones_like(h); ln = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    nrm = np.stack([nx / ln * 0.5 + 0.5, ny / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5, np.ones_like(h)], -1)
    alb = np.clip(0.5 + 0.07 * grain + 0.05 * fine - 0.22 * ridge, 0.15, 0.75)
    hh = (h - h.min()) / (h.max() - h.min())
    out = {}
    for tag, arr, nc in (("Normal", nrm, True), ("Albedo", np.stack([alb, alb, alb, np.ones_like(h)], -1), False),
                         ("Height", np.stack([hh, hh, hh, np.ones_like(h)], -1), True)):
        im = bpy.data.images.new(f"T_Arena_Detail_{tag}", n, n)
        if nc: im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(arr.astype(np.float32).ravel())
        im.filepath_raw = os.path.join(ASSET_DIR if tag != "Height" else RENDER_DIR, f"{im.name}.png")
        im.file_format = "PNG"; im.save(); out[tag] = im
    return out


# ============================================================ bake + export
def bake_all():

    for f_ in FOG: f_.hide_render = True
    for l_ in LIGHTS: l_.hide_render = True
    os.makedirs(ASSET_DIR, exist_ok=True); os.makedirs(RENDER_DIR, exist_ok=True)
    global DETAIL
    DETAIL = make_detail()
    joined = {}
    for gname, objs in GROUPS.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1: bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; o.name = o.data.name = f"Arena_{gname}"
        joined[gname] = o
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        if gname == "Floor":
            bpy.ops.object.mode_set(mode="OBJECT")
            uv = o.data.uv_layers.new(name="UVMap")
            for li, loop in enumerate(o.data.loops):
                co = o.data.vertices[loop.vertex_index].co
                uv.data[li].uv = (co.x / 7.5 + 0.5, co.y / 7.5 + 0.5)
        else:
            sc.tool_settings.use_uv_select_sync = True
            me = o.data; bmE = bmesh.from_edit_mesh(me); lay = bmE.faces.layers.int.get("uvlow")
            for f in bmE.faces: f.select = bool(lay and f[lay])
            has_low = any(f.select for f in bmE.faces); bmesh.update_edit_mesh(me)
            if has_low:
                bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.0)
                bmE = bmesh.from_edit_mesh(me); uvl = bmE.loops.layers.uv.active
                for f in bmE.faces:
                    if f.select:
                        for l_ in f.loops: l_[uvl].uv *= 0.08
                bmesh.update_edit_mesh(me)
                bpy.ops.mesh.select_all(action="INVERT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.0)
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.pack_islands(margin=0.002, rotate=True, scale=True)
            bpy.ops.object.mode_set(mode="OBJECT")
        # texel density report (visible faces only)
        me = o.data; uvd = me.uv_layers["UVMap"].data; lowa = me.attributes.get("uvlow")
        a3 = auv = 0.0
        for p_ in me.polygons:
            if lowa and lowa.data[p_.index].value: continue
            a3 += p_.area
            pts = [uvd[li].uv for li in p_.loop_indices]
            auv += abs(sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y for i in range(len(pts)))) / 2
        res_ = TEX if gname != "Emissive" else TEX // 2
        print(f"TEXEL {gname}: {math.sqrt(auv / max(a3, 1e-6)) * res_:.0f} px/m over {a3:.1f} m2", flush=True)
        # second UV set: 1 m box projection for tiling detail maps (Unity URP Lit Detail Inputs, UV1)
        if gname != "Emissive":
            me.uv_layers.new(name="UVDetail"); me.uv_layers.active = me.uv_layers["UVDetail"]
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.cube_project(cube_size=1.0, correct_aspect=False, clip_to_bounds=False, scale_to_bounds=False)
            bpy.ops.object.mode_set(mode="OBJECT")
            me.uv_layers.active = me.uv_layers["UVMap"]; me.uv_layers["UVMap"].active_render = True
        print("UV done", gname, flush=True)
    sc.render.bake.margin = 6
    sc.world.light_settings.distance = 0.4
    for gname, o in joined.items():
        res = TEX if gname != "Emissive" else TEX // 2
        imgs = {}
        def img(tag, noncolor, alpha=False):
            im = bpy.data.images.new(f"T_Arena_{gname}_{tag}", res, res, alpha=alpha, float_buffer=False)
            if noncolor: im.colorspace_settings.name = "Non-Color"
            imgs[tag] = im; return im
        mats = [s.material for s in o.material_slots]
        def set_target(im):
            for m in mats:
                n = m.node_tree.nodes.get("BAKE_TARGET") or m.node_tree.nodes.new("ShaderNodeTexImage")
                n.name = "BAKE_TARGET"; n.image = im; m.node_tree.nodes.active = n
        def emit_trick(key):
            for m in mats:
                nt = m.node_tree; em = nt.nodes.get("BAKE_EMIT") or nt.nodes.new("ShaderNodeEmission")
                em.name = "BAKE_EMIT"; em.inputs[1].default_value = 1.0
                src = CH[m.name][key]
                for l_ in list(em.inputs[0].links): nt.links.remove(l_)
                if isinstance(src, bpy.types.NodeSocket): nt.links.new(src, em.inputs[0])
                else:
                    v = float(src); em.inputs[0].default_value = (v, v, v, 1)
                outn = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
                nt.links.new(em.outputs[0], outn.inputs["Surface"])
        def restore():
            for m in mats:
                nt = m.node_tree; outn = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
                bsdf = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"][0]
                nt.links.new(bsdf.outputs[0], outn.inputs["Surface"])
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        for tag, key, nc in (("BaseColor", "base", False), ("Rough", "rough", True), ("Metal", "metal", True),
                             ("Emission", "emit", False)):
            set_target(img(tag, nc)); emit_trick(key); sc.cycles.samples = 4
            bpy.ops.object.bake(type="EMIT"); print("baked", gname, tag, time.strftime("%X"), flush=True)
        # tangent-space normal + AO via the same emission trick (much faster than Cycles' NORMAL/AO passes here)
        for m in mats:
            nt = m.node_tree; N_ = nt.nodes
            bsdf = [n for n in N_ if n.bl_idname == "ShaderNodeBsdfPrincipled"][0]
            geo = [n for n in N_ if n.bl_idname == "ShaderNodeNewGeometry"][0]
            nsrc = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].links else geo.outputs["Normal"]
            tg = N_.new("ShaderNodeTangent"); tg.direction_type = "UV_MAP"; tg.uv_map = "UVMap"
            def vmath(op, a, b):
                n = N_.new("ShaderNodeVectorMath"); n.operation = op
                nt.links.new(a, n.inputs[0]); nt.links.new(b, n.inputs[1]); return n
            Ng = geo.outputs["Normal"]
            bt = vmath("CROSS_PRODUCT", Ng, tg.outputs[0]).outputs[0]
            dots = [vmath("DOT_PRODUCT", nsrc, ax).outputs[1] for ax in (tg.outputs[0], bt, Ng)]
            cmb = N_.new("ShaderNodeCombineXYZ")
            for k_, d_ in enumerate(dots):
                mm = N_.new("ShaderNodeMath"); mm.operation = "MULTIPLY_ADD"; mm.inputs[1].default_value = 0.5
                mm.inputs[2].default_value = 0.5; nt.links.new(d_, mm.inputs[0]); nt.links.new(mm.outputs[0], cmb.inputs[k_])
            aon = N_.new("ShaderNodeAmbientOcclusion"); aon.samples = 16; aon.inputs["Distance"].default_value = 0.45
            CH[m.name]["nrm"] = cmb.outputs[0]; CH[m.name]["ao"] = aon.outputs["AO"]
        for tag, key in (("Normal", "nrm"), ("AO", "ao")):
            set_target(img(tag, True)); emit_trick(key); sc.cycles.samples = 4
            bpy.ops.object.bake(type="EMIT"); print("baked", gname, tag, time.strftime("%X"), flush=True)
        restore()
        # pack MetallicSmoothness (RGB = metallic, A = 1 - roughness)
        import numpy as np
        rgh = np.empty(res * res * 4, np.float32); imgs["Rough"].pixels.foreach_get(rgh)
        met = np.empty(res * res * 4, np.float32); imgs["Metal"].pixels.foreach_get(met)
        ms = bpy.data.images.new(f"T_Arena_{gname}_MetallicSmoothness", res, res, alpha=True)
        ms.colorspace_settings.name = "Non-Color"
        px = met.copy(); px[3::4] = 1.0 - rgh[0::4]; ms.pixels.foreach_set(px)
        imgs["MetallicSmoothness"] = ms
        for tag in ("BaseColor", "Normal", "Emission", "AO", "MetallicSmoothness"):
            im = imgs[tag]; im.filepath_raw = os.path.join(ASSET_DIR, f"{im.name}.png"); im.file_format = "PNG"; im.save()
        # single baked material per mesh
        bm_ = bpy.data.materials.new(f"M_Arena_{gname}"); bm_.use_nodes = True; nt = bm_.node_tree
        b = nt.nodes["Principled BSDF"]
        def tex(tag):
            n = nt.nodes.new("ShaderNodeTexImage"); n.image = imgs[tag]; return n
        bc, ao_ = tex("BaseColor"), tex("AO")
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1
        nt.links.new(bc.outputs[0], mul.inputs[6]); nt.links.new(ao_.outputs[0], mul.inputs[7])
        nt.links.new(mul.outputs[2], b.inputs["Base Color"])
        msn = tex("MetallicSmoothness"); sepc = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(msn.outputs[0], sepc.inputs[0]); nt.links.new(sepc.outputs[0], b.inputs["Metallic"])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1
        nt.links.new(msn.outputs[1], inv.inputs[1]); nt.links.new(inv.outputs[0], b.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeNormalMap"); nn = tex("Normal")
        nt.links.new(nn.outputs[0], nm.inputs[1]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
        em = tex("Emission"); nt.links.new(em.outputs[0], b.inputs["Emission Color"])
        if gname != "Emissive":       # preview the Unity detail-map layer (UV1, 1 tile per metre)
            uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UVDetail"
            dh = nt.nodes.new("ShaderNodeTexImage"); dh.image = DETAIL["Height"]; nt.links.new(uvn.outputs[0], dh.inputs[0])
            da = nt.nodes.new("ShaderNodeTexImage"); da.image = DETAIL["Albedo"]; nt.links.new(uvn.outputs[0], da.inputs[0])
            bp_ = nt.nodes.new("ShaderNodeBump"); bp_.inputs["Strength"].default_value = 0.35; bp_.inputs["Distance"].default_value = 0.004
            nt.links.new(dh.outputs[0], bp_.inputs["Height"]); nt.links.new(nm.outputs[0], bp_.inputs["Normal"])
            nt.links.new(bp_.outputs[0], b.inputs["Normal"])
            d2 = nt.nodes.new("ShaderNodeMix"); d2.data_type = "RGBA"; d2.blend_type = "MULTIPLY"; d2.inputs[0].default_value = 1
            dsc = nt.nodes.new("ShaderNodeVectorMath"); dsc.operation = "SCALE"; dsc.inputs[3].default_value = 2.0
            nt.links.new(da.outputs[0], dsc.inputs[0])
            nt.links.new(mul.outputs[2], d2.inputs[6]); nt.links.new(dsc.outputs[0], d2.inputs[7])
            nt.links.new(d2.outputs[2], b.inputs["Base Color"])
        b.inputs["Emission Strength"].default_value = {"Floor": 5, "Walls": 8, "Ceiling": 8, "Props": 6, "Emissive": 9}[gname]
        for p in o.data.polygons: p.material_index = 0
        o.data.materials.clear(); o.data.materials.append(bm_)
        print("GROUP BAKED", gname, flush=True)
    # export
    bpy.ops.object.select_all(action="DESELECT")
    for o in joined.values(): o.select_set(True)
    for e in MARKERS: e.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(ASSET_DIR, "Arena.fbx"), use_selection=True,
                             object_types={"MESH", "EMPTY"}, apply_scale_options="FBX_SCALE_ALL",
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, path_mode="STRIP",
                             use_tspace=True, add_leaf_bones=False)
    print("EXPORTED", os.path.join(ASSET_DIR, "Arena.fbx"))
    for gname, o in joined.items():
        o.data.calc_loop_triangles(); print(f"FINAL {o.name}: {len(o.data.loop_triangles)} tris")
    for l_ in LIGHTS: l_.hide_render = False
    return joined


ceiling_objs = list(GROUPS["Ceiling"])
for act in ARGS:
    if act == "bake":
        j = bake_all(); ceiling_objs = [j["Ceiling"]]
        sc.cycles.samples = SAMPLES
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(REPO, "Art/Blender/Arena.blend"))
    elif act.startswith("render:"):
        render(act.split(":")[1], ceiling_objs)
