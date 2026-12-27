"""MONARK X AR - Dungeon Hall: the large sealed gate interior where the player wakes up and explores.

Headless (bpy 5.0.1):
  /tmp/bpyenv/bin/python dungeon_hall.py -- [stats] [render:wake] [render:overview]   procedural preview renders
  /tmp/bpyenv/bin/python dungeon_hall.py -- bake:FloorA,FloorB   bake listed groups (2048 PBR) -> PNGs in ASSET_DIR
  /tmp/bpyenv/bin/python dungeon_hall.py -- export               rebuild, load baked PNGs, export FBX + layout json + .blend
  /tmp/bpyenv/bin/python dungeon_hall.py -- renderblend wake overview   render the exported (baked) blend
Raw renders -> /tmp/dhall_renders/<view>_raw.png  (post: python3 arena_post.py in out)

Reuses the boss-chamber kit (arena.py): node-graph helper G, materials M_Stone / M_Obsidian / M_Metal / M_Crystal /
M_Coal, the arena M_Floor engraved seal (re-centred on the portal dais), block/lathe/rock/crystal builders, bake pipeline.

Axes: built in Blender Z-up, exported like Arena.fbx (axis_forward -Z, up Y) so that
  Unity (x, y, z) = (-bx, bz, -by).   Player start = Unity origin, facing Unity +Z (= Blender -Y).
"""
import sys, os, math, random, json, time, collections

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
REPO = "/home/user/new-ar-game"
HERE = os.path.join(REPO, "Art/Blender")
ASSET_DIR = os.path.join(REPO, "Assets/_Project/Art/DungeonHall")
RENDER_DIR = "/tmp/dhall_renders"
BLEND_OUT = os.path.join(HERE, "DungeonHall.blend")

import bpy
from mathutils import Vector, Matrix, Euler, noise

# ---------------------------------------------------------------- render an exported blend (no rebuild)
if ARGS and ARGS[0] == "renderblend":
    bpy.ops.wm.open_mainfile(filepath=BLEND_OUT)
    sc = bpy.context.scene
    sc.cycles.samples = int(os.environ.get("SAMPLES", 32))
    sc.render.resolution_percentage = int(os.environ.get("PCT", 100))
    os.makedirs(RENDER_DIR, exist_ok=True)
    for view in ARGS[1:]:
        sc.camera = bpy.data.objects["Cam_" + view]
        ceil = bpy.data.objects.get("DH_Ceiling")
        if ceil: ceil.visible_camera = view != "overview"
        for o in bpy.data.objects:
            if o.name.startswith("FogRoom"): o.hide_render = view == "overview"
        sc.view_settings.exposure = float(os.environ.get("EXPOSURE", 2.2 if view == "overview" else 0.0))
        sc.render.filepath = os.path.join(RENDER_DIR, f"{view}_baked_raw.png")
        t0 = time.time(); bpy.ops.render.render(write_still=True)
        print("RENDERED", sc.render.filepath, f"{time.time() - t0:.0f}s", flush=True)
    sys.exit(0)

# ---------------------------------------------------------------- pull in the arena kit (helpers + materials)
_src = open(os.path.join(HERE, "arena.py")).read()
_src = _src.split("# ============================================================ FLOOR")[0]
_saved_args = sys.argv
exec(compile(_src, "arena_kit", "exec"), globals())
ASSET_DIR = os.path.join(REPO, "Assets/_Project/Art/DungeonHall")   # arena kit rebinds it
RENDER_DIR = "/tmp/dhall_renders"
EMIT_S = collections.defaultdict(lambda: 3.0, EMIT_S)
EMIT_S.update({"M_HallFloor": 3.0, "M_Seal": 3.5, "M_Bone": 0.0})
random.seed(23)
pi = math.pi
Z = Vector((0, 0, 1))

# ============================================================ layout (Unity coordinates)
HW = 12.5                 # half width (Unity x)
Z0, Z1 = -5.5, 31.5       # back wall (behind player) / far wall (Unity z)
WALL_H, RISE = 6.2, 3.4   # vault springs at 6.2, apex 9.6
PORTAL = (0.0, 4.5)
LAIRS = [(-7.5, 14.0), (7.5, 20.0), (0.0, 24.5)]
LAIR_R = 2.0
PILLAR_X = 10.4
PILLAR_Z = [-1.0, 5.5, 12.0, 18.5, 25.0]
BROKEN_PILLARS = {(1, 2), (-1, 4)}         # (side sign in Unity x, index)
BROKEN_RIBS = {2: 1, 4: -1}                # rib index -> side whose half has fallen
BRAZIERS_U = [(-3.6, 1.6), (3.6, 1.6), (-3.6, 9.5), (3.6, 9.5), (-3.6, 17.0), (3.6, 17.0), (-4.6, 27.2), (4.6, 27.2)]
THRONE_Z = 30.3
STATUES_U = [(-7.4, 29.2), (7.4, 29.2)]


def U(ux, uy, uz):
    """Unity position -> Blender vector."""
    return Vector((-ux, -uz, uy))


def to_unity(v):
    return [round(-v.x, 3), round(v.z, 3), round(-v.y, 3)]


def vault_z(ux):
    t = min(1.0, abs(ux) / (HW + 0.05))
    return WALL_H + RISE * math.sqrt(max(0.0, 1 - t * t))


# keep-out discs (Unity xz, radius) for clutter
KEEP = [((0.0, 0.0), 1.8), ((0.0, 1.6), 1.6), (PORTAL, 3.0)] + [(c, LAIR_R + 0.25) for c in LAIRS]


def clear_at(ux, uz, pad=0.0):
    if abs(ux) > HW - 0.25 or uz < Z0 + 0.25 or uz > Z1 - 0.25: return False
    return all(math.hypot(ux - c[0], uz - c[1]) > r + pad for c, r in KEEP)


# ============================================================ extra materials
def mat_hall_floor():
    g = G("M_HallFloor"); P = g.P
    Rm, Gs, Bw = g.attr()[:3]                              # R moss/wall-grime, G lair scorch, B aisle wear
    _f, wc = g.noise(P, 0.9, 3)
    Pj = g.vm("ADD", P, g.vm("SCALE", g.vm("SUBTRACT", wc, (0.5, 0.5, 0.5)), k=0.07))
    x, y, _ = g.sep(Pj)[:3]
    RW, SL = 1.05, 1.45
    ry = g.m("DIVIDE", y, RW); ri = g.m("FLOOR", ry); fr = g.m("FRACT", ry)
    sx = g.m("DIVIDE", g.m("ADD", x, g.m("MULTIPLY", g.white(ri), SL)), SL)
    si = g.m("FLOOR", sx); fs = g.m("FRACT", sx)
    dr = g.m("MULTIPLY", g.m("MINIMUM", fr, g.m("SUBTRACT", 1, fr)), RW)
    da = g.m("MULTIPLY", g.m("MINIMUM", fs, g.m("SUBTRACT", 1, fs)), SL)
    dd = g.m("MINIMUM", dr, da)
    groove = g.mr(dd, 0.004, 0.026, 1, 0)
    bevel_h = g.mr(dd, 0.0, 0.06, 0, 1)
    rnd = g.white(g.m("ADD", g.m("MULTIPLY", ri, 17.31), g.m("MULTIPLY", si, 3.137)))
    # cracks; glowing subset, boosted around the portal dais and the throne (veins radiating out)
    _f, wc2 = g.noise(P, 2.2, 6, 0.6)
    Pw = g.vm("ADD", P, g.vm("SCALE", wc2, k=0.22))
    crack = g.m("MULTIPLY", g.mr(g.vor(Pw, 0.8, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.013, 1, 0),
                g.mr(g.noise(P, 0.35, 2)[0], 0.45, 0.53, 0, 1))
    crack2 = g.m("MULTIPLY", g.mr(g.vor(Pw, 2.6, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.008, 1, 0),
                 g.mr(g.noise(g.vm("ADD", P, (3, 1, 0)), 0.6, 2)[0], 0.52, 0.6, 0, 1))
    cracks = g.m("MAXIMUM", crack, crack2)
    pc = U(PORTAL[0], 0, PORTAL[1]); tc = U(0, 0, THRONE_Z)
    Px, Py, _pz = g.sep(P)[:3]
    Pxy = g.comb(Px, Py, 0)
    near_p = g.mr(g.vm("DISTANCE", Pxy, (pc.x, pc.y, 0)), 2.0, 6.5, 1, 0)
    near_t = g.mr(g.vm("DISTANCE", Pxy, (tc.x, tc.y, 0)), 2.0, 8.0, 1, 0)
    glow_sel = g.mr(g.noise(g.vm("ADD", P, (7, 2, 0)), 0.45, 2)[0], 0.58, 0.66, 0, 1)
    glow_sel = g.m("ADD", glow_sel, g.m("MAXIMUM", near_p, near_t), clamp=True)
    crack_glow = g.m("MULTIPLY", cracks, glow_sel)
    # lair scorch: charred stone with a few ember specks
    specks = g.mr(g.vor(P, 18, "F1").outputs["Distance"], 0.0, 0.05, 1, 0)
    specks = g.m("MULTIPLY", specks, g.mr(g.noise(g.vm("ADD", P, (2, 8, 0)), 3.0, 2)[0], 0.6, 0.66, 0, 1))
    emask = g.m("ADD", crack_glow, g.m("MULTIPLY", g.m("MULTIPLY", specks, Gs), 0.6), clamp=True)
    # splats
    fine, _ = g.noise(P, 7, 8, 0.62)
    stone = g.mix(rnd, (0.03, 0.028, 0.027), (0.085, 0.078, 0.07))
    stone = g.mix(1.0, stone, g.gray(g.m("ADD", 0.62, g.m("MULTIPLY", fine, 0.75))), "MULTIPLY")
    moss_m = g.m("MULTIPLY", g.m("ADD", g.m("MULTIPLY", groove, 0.7), g.m("MULTIPLY", Rm, 0.85), clamp=True),
                 g.mr(g.noise(P, 1.6, 6, 0.6)[0], 0.42, 0.6, 0, 1))
    base = g.mix(moss_m, stone, (0.016, 0.026, 0.011))
    ash_m = g.m("MULTIPLY", g.mr(g.noise(g.vm("ADD", P, (11, 3, 0)), 0.45, 6, 0.65)[0], 0.5, 0.64, 0, 0.8),
                g.m("SUBTRACT", 1, g.m("MULTIPLY", groove, 0.6)))
    base = g.mix(ash_m, base, (0.13, 0.122, 0.115))
    base = g.mix(g.m("MULTIPLY", groove, 0.75), base, (0.006, 0.006, 0.006))
    base = g.mix(g.m("MULTIPLY", cracks, 0.85), base, (0.004, 0.002, 0.002))
    char = g.m("MULTIPLY", Gs, g.mr(g.noise(P, 1.3, 5)[0], 0.3, 0.55, 0.55, 1.0))
    base = g.mix(char, base, (0.008, 0.006, 0.005))
    puddle = g.m("MULTIPLY", g.mr(g.noise(g.vm("ADD", P, (5, 9, 0)), 0.3, 3)[0], 0.61, 0.645, 0, 1),
                 g.m("SUBTRACT", 1, Gs))
    base = g.mix(g.m("MULTIPLY", puddle, 0.55), base, (0.0, 0.0, 0.0))
    rough = g.m("ADD", 0.7, g.m("MULTIPLY", fine, 0.2))
    rough = g.mixf(g.m("MAXIMUM", groove, moss_m), rough, 0.95)
    rough = g.mixf(g.m("MULTIPLY", Bw, 0.45), rough, 0.4)
    rough = g.mixf(puddle, rough, 0.05)
    chips = g.vor(P, 7, "F1").outputs["Distance"]
    h = g.m("ADD", g.m("MULTIPLY", rnd, 0.2), g.m("MULTIPLY", fine, 0.45))
    h = g.m("ADD", h, g.m("MULTIPLY", chips, 0.18))
    h = g.m("MULTIPLY", h, bevel_h)
    h = g.m("ADD", h, g.m("MULTIPLY", bevel_h, 0.6))
    h = g.m("SUBTRACT", h, g.m("MULTIPLY", cracks, 0.55))
    h = g.mixf(puddle, h, 0.55)
    return g.finish(base, rough, 0.0, emask, (*GLOW, 1), h, 0.65, 0.022)


def mat_bone():
    g = G("M_Bone"); P = g.P
    fine, _ = g.noise(P, 22, 8, 0.6)
    dirt = g.mr(g.noise(P, 5, 4)[0], 0.4, 0.65, 0, 1)
    base = g.mix(dirt, (0.36, 0.31, 0.24), (0.12, 0.09, 0.07))
    base = g.mix(1.0, base, g.gray(g.m("ADD", 0.7, g.m("MULTIPLY", fine, 0.5))), "MULTIPLY")
    base = g.mix(1.0, base, g.gray(g.mr(g.ao(0.12), 0, 1, 0.25, 1)), "MULTIPLY")
    return g.finish(base, g.m("ADD", 0.62, g.m("MULTIPLY", fine, 0.25)), 0.0, None, (0, 0, 0, 1),
                    g.m("MULTIPLY", fine, 0.4), 0.4, 0.004)


class GSeal(G):
    """arena M_Floor (engraved ring medallion) re-centred on the portal dais and scaled to its radius"""
    def __init__(s, name):
        super().__init__("M_Seal")
        c = U(PORTAL[0], 0, PORTAL[1])
        s.P = s.vm("SCALE", s.vm("SUBTRACT", s.P, (c.x, c.y, 0.3)), k=1.5)


M_HFLOOR, M_BONE = mat_hall_floor(), mat_bone()
_G = G; G = GSeal; M_SEAL = mat_floor(); G = _G

# ============================================================ groups / helpers
def finalize(name, bm, mat, group, col=None, smooth=False, low=None):
    """arena finalize, but low(face) may return a level: 0 normal texel density, 1 hidden (x0.06), 2 mostly hidden (x0.3)"""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    lay = bm.faces.layers.int.new("uvlow")
    if low:
        for f in bm.faces: f[lay] = int(low(f) or 0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    me.materials.append(mat)
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for k, v in enumerate(me.vertices):
        c = col(v.co, k) if callable(col) else (col or (0, 0, 0))
        ca.data[k].color = (c[0], c[1], c[2], 1)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    GROUPS[group].append(o); return o


GROUPS = {k: [] for k in ("FloorA", "FloorB", "WallsSide", "WallsEnd", "Ceiling", "Props", "Clutter", "Emissive")}
COLLIDERS = []          # (name, centre Vector (blender), size (sx,sy,sz), yaw rad about Z)
CORR_SRC = []


def corruption(co):
    c = 0.0
    for p, r in CORR_SRC:
        c = max(c, 1.0 - (co - p).length / r)
    return max(0.0, min(1.0, c))


def grime_col(rand, top=1.6):
    return lambda co, k: (rand, max(0.0, min(1.0, 1.05 - co.z / top)) + 0.25 * max(0, noise.noise(co * 1.3)), corruption(co))


def collider(name, centre, size, yaw=0.0):
    COLLIDERS.append((name, Vector(centre), tuple(size), yaw))


def merge(bm, other):
    tmp = bpy.data.meshes.new("tmp"); other.to_mesh(tmp); other.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)


def crystal_cluster(name, root0, out_dir, n, scale=1.0, spread=0.25, up=1.0, group="Emissive"):
    out_dir = Vector(out_dir).normalized() if Vector(out_dir).length > 0 else Vector((0, 0, 0))
    side = out_dir.cross(Z).normalized() if out_dir.length > 0 else Vector((1, 0, 0))
    for j in range(n):
        root = root0 + side * random.uniform(-spread, spread) + out_dir.cross(side).normalized() * random.uniform(-spread, spread) * 0.3
        root.z = max(root.z, root0.z)
        dirv = (out_dir * random.uniform(0.3, 0.9) + Z * random.uniform(0.6, 1.3) * up + side * random.uniform(-0.7, 0.7)).normalized()
        L = random.uniform(0.3, 0.85) * scale * (1.4 if j == 0 else 1)
        bm = crystal_bm(random.uniform(0.05, 0.1) * scale, L)
        q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
        place(bm, q)
        finalize(f"{name}_{j}", bm, M_CRYS, group, lambda co, k, o=root, L=L: (0, min(1, (o - co).length / L), 0))
    CORR_SRC.append((root0.copy(), 1.2 * scale + 0.4))


# ============================================================ FLOOR (two halves for texel density)
FLOOR_SPLIT = 13.0
def floor_part(name, z_a, z_b, group):
    bm = bmesh.new(); nx = 25; nz = int(round(z_b - z_a))
    vs = [[bm.verts.new(U(-HW - 0.3 + (2 * HW + 0.6) * i / nx, 0, z_a + (z_b - z_a) * j / nz)) for i in range(nx + 1)]
          for j in range(nz + 1)]
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    for f in bm.faces:
        if f.normal.z < 0: f.normal_flip()

    def fcol(co, k):
        ux, uz = -co.x, -co.y
        dw = min(HW - abs(ux), uz - Z0, Z1 - uz)
        moss = max(0.0, min(1.0, 1.0 - (dw - 0.6) / 2.4))
        sc_ = 0.0
        for (lx, lz) in LAIRS:
            d = math.hypot(ux - lx, uz - lz)
            sc_ = max(sc_, max(0.0, min(1.0, 1.0 - (d - 1.2) / 2.2)))
        wear = max(0.0, min(1.0, 1.0 - (abs(ux) - 1.2) / 1.6))
        return (moss, sc_, wear)
    finalize(name, bm, M_HFLOOR, group, fcol)


floor_part("FloorA", Z0 - 0.3, FLOOR_SPLIT, "FloorA")
floor_part("FloorB", FLOOR_SPLIT, Z1 + 0.3, "FloorB")

# corruption sources (obsidian creep on stone) - throne breach, wall clusters added below
CORR_SRC.append((U(0, 2.5, Z1), 6.5))

# ============================================================ WALLS (ashlar)
BACK_ARCH_W, BACK_ARCH_SPRING = 1.7, 2.7     # collapsed entrance arch in the back wall (Unity z = Z0)


def in_back_arch(s_off, z, pad=0.0):
    if abs(s_off) > BACK_ARCH_W + pad: return False
    if z < BACK_ARCH_SPRING: return True
    return s_off ** 2 + (z - BACK_ARCH_SPRING) ** 2 < (BACK_ARCH_W + pad) ** 2


def wall_run(tag, origin, t, n, L, skip=None, group="WallsEnd"):
    """origin: blender point on the inner wall face at s=0, t along the wall, n = inward normal."""
    z = 0.0; row = 0
    while z < WALL_H - 0.05:
        low = z < 3.4
        h = random.uniform(0.42, 0.62) if low else random.uniform(0.7, 0.95)
        h = min(h, WALL_H - z)
        if WALL_H - z - h < 0.25: h = WALL_H - z
        s = -random.uniform(0, 0.8)
        while s < L:
            Lb = random.uniform(0.8, 1.4) if low else random.uniform(1.4, 2.3)
            s0, s1 = max(s, 0.0), min(s + Lb, L)
            if s1 - s0 < 0.25: s += Lb; continue
            mid = (s0 + s1) / 2
            if skip and any(skip(ss, zz) for ss in (s0 + 0.05, mid, s1 - 0.05) for zz in (z + 0.03, z + h - 0.03)):
                s += Lb; continue
            if z > 0.8 and random.random() < 0.05:
                s += Lb; continue
            depth = random.uniform(0.24, 0.32)
            bm = block_bm(s1 - s0 - 0.04, depth, h - 0.04, chip=0.4 if low else 0.25, bevel=0.03 if low else 0.0,
                          jit=0.012)
            prot = random.uniform(-0.03, 0.07)
            c = origin + t * mid + Z * (z + h / 2) - n * (depth / 2 - prot)
            M = rmat(t, n, Z, c) @ Euler([random.uniform(-0.03, 0.03) for _ in range(3)]).to_matrix().to_4x4()
            place(bm, M); bm.normal_update()
            hidden = [f for f in bm.faces if f.normal.dot(-n) > 0.5 and (f.calc_center_median() - origin).dot(-n) > 0.15]
            bmesh.ops.delete(bm, geom=hidden, context="FACES")
            finalize(f"WB_{tag}_{row}_{int(s * 10)}", bm, M_STONE, group, grime_col(random.random()),
                     low=lambda f, n=n: 1 if f.normal.z < -0.7 else (2 if abs(f.normal.dot(n)) < 0.5 else 0))
            s += Lb
        z += h; row += 1


# side walls (Unity x = +HW is Blender x = -HW)
for sgn in (1, -1):
    ux = sgn * HW
    origin = U(ux, 0, Z0); t = (U(ux, 0, Z1) - origin).normalized(); n = Vector((sgn, 0, 0))   # inward (blender)
    wall_run("S%+d" % sgn, origin, t, n, Z1 - Z0, group="WallsSide")
# far wall (Unity z = Z1): inward = Unity -Z = Blender +Y
origin = U(HW, 0, Z1); wall_run("F", origin, (U(-HW, 0, Z1) - origin).normalized(), Vector((0, 1, 0)), 2 * HW,
                                skip=lambda s, z: abs(s - HW) < 2.6 and z < 5.2 + 0.3 * math.cos(s))
# back wall (Unity z = Z0): inward = Unity +Z = Blender -Y; collapsed arch centred
origin = U(-HW, 0, Z0); wall_run("B", origin, (U(HW, 0, Z0) - origin).normalized(), Vector((0, -1, 0)), 2 * HW,
                                 skip=lambda s, z: in_back_arch(s - HW, z, 0.3))

# backing shell (obsidian; guarantees closure, red veins show through missing blocks)
BK = 0.36
bm = bmesh.new()
corners = [U(-HW - BK, -0.1, Z0 - BK), U(HW + BK, -0.1, Z0 - BK), U(HW + BK, -0.1, Z1 + BK), U(-HW - BK, -0.1, Z1 + BK)]
for a_, b_ in zip(corners, corners[1:] + corners[:1]):
    ln = (b_ - a_).length; nseg = max(2, int(ln / 3))
    for k in range(nseg):
        p0 = a_.lerp(b_, k / nseg); p1 = a_.lerp(b_, (k + 1) / nseg)
        v = [bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(p1 + Z * (WALL_H + 0.4)), bm.verts.new(p0 + Z * (WALL_H + 0.4))]
        bm.faces.new(v)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
for f in bm.faces:       # face inward
    c = f.calc_center_median()
    if f.normal.dot(Vector((-c.x, -c.y - 13.0, 0))) < 0: f.normal_flip()
for v in bm.verts:
    v.co += Vector((noise.noise(v.co * 0.7) * 0.05, noise.noise(v.co * 0.7 + Vector((3, 0, 0))) * 0.05, 0))
bm.normal_update()
finalize("WallBacking", bm, M_OBS, "WallsEnd", low=lambda f: 2)

# cornice along the wall tops (hides the wall / vault junction)
for sgn in (1, -1):
    s = Z0
    while s < Z1 - 0.1:
        ln = min(random.uniform(1.6, 2.4), Z1 - s)
        bm = block_bm(0.7, ln - 0.03, 0.32, chip=0.4, bevel=0.03)
        place(bm, Matrix.Translation(U(sgn * (HW - 0.12), WALL_H + 0.12, s + ln / 2)))
        finalize(f"Cornice_{sgn}_{int(s * 10)}", bm, M_STONE, "WallsSide", (random.random(), 0.15, 0))
        s += ln
for uz in (Z0, Z1):
    s = -HW
    while s < HW - 0.1:
        ln = min(random.uniform(1.6, 2.4), HW - s)
        bm = block_bm(ln - 0.03, 0.7, 0.32, chip=0.4, bevel=0.03)
        place(bm, Matrix.Translation(U(s + ln / 2, WALL_H + 0.12, uz + (0.12 if uz == Z0 else -0.12))))
        finalize(f"CorniceE_{int(uz)}_{int(s * 10)}", bm, M_STONE, "WallsEnd", (random.random(), 0.15, 0))
        s += ln

for sgn in (1, -1):
    collider(f"COL_Wall_{'R' if sgn > 0 else 'L'}", U(sgn * (HW + 0.5), 4.0, (Z0 + Z1) / 2), (1.0, Z1 - Z0 + 2, 8.0))
collider("COL_Wall_Far", U(0, 4.0, Z1 + 0.5), (2 * HW + 2, 1.0, 8.0))
collider("COL_Wall_Back", U(0, 4.0, Z0 - 0.5), (2 * HW + 2, 1.0, 8.0))

# ============================================================ BACK WALL: collapsed entrance (the way in is sealed)
dB = Vector((0, -1, 0)); tB = Vector((-1, 0, 0))     # inward, along (Unity +x)
cB = U(0, 0, Z0)
for side in (-1, 1):
    zz = 0.0
    while zz < BACK_ARCH_SPRING - 0.05:
        hh = min(random.uniform(0.45, 0.6), BACK_ARCH_SPRING - zz)
        bm = block_bm(0.5, 0.75, hh - 0.025, chip=0.3)
        place(bm, rmat(tB, dB, Z, cB + tB * side * (BACK_ARCH_W + 0.25) + Z * (zz + hh / 2) + dB * 0.05))
        finalize(f"BJamb_{side}_{int(zz * 10)}", bm, M_STONE, "WallsEnd", grime_col(random.random()))
        zz += hh
NV = 13
for k in range(NV):
    al = pi * (k + 0.5) / NV
    if k in (3, 4): continue                    # two voussoirs fell out
    rdir = tB * math.cos(al) + Z * math.sin(al); tdir = -tB * math.sin(al) + Z * math.cos(al)
    bm = block_bm(pi * (BACK_ARCH_W + 0.25) / NV - 0.03, 0.78, 0.5, chip=0.3)
    place(bm, rmat(tdir, dB, rdir, cB + Z * BACK_ARCH_SPRING + rdir * (BACK_ARCH_W + 0.25) + dB * 0.05))
    finalize(f"BVous_{k}", bm, M_STONE, "WallsEnd", (random.random(), 0.1, 0))
bm = block_bm(4.2, 0.2, 4.8, chip=0)
place(bm, Matrix.Translation(cB - dB * 0.45 + Z * 2.3)); finalize("BArchPlate", bm, M_OBS, "WallsEnd")
for j in range(26):                              # rubble plug filling the arch, spilling forward
    fill = j < 16
    rad = random.uniform(0.3, 0.6) if fill else random.uniform(0.15, 0.35)
    s_ = random.uniform(-BACK_ARCH_W + 0.2, BACK_ARCH_W - 0.2) if fill else random.uniform(-2.4, 2.4)
    zz = random.uniform(0.1, BACK_ARCH_SPRING + 1.0) if fill else rad * 0.4
    if fill and not in_back_arch(s_, zz): zz = random.uniform(0.1, BACK_ARCH_SPRING)
    dd = random.uniform(-0.2, 0.25) if fill else random.uniform(0.4, 1.3)
    bm = rock_bm(rad, sub=1, disp=0.3, squash=(1, 1, random.uniform(0.6, 1.0)), seed=j * 0.9)
    place(bm, Matrix.Translation(cB + tB * s_ + dB * dd + Z * zz) @ Euler([random.uniform(0, 3) for _ in range(3)]).to_matrix().to_4x4())
    finalize(f"BRubble_{j}", bm, M_STONE if random.random() < 0.7 else M_OBS, "Clutter", grime_col(random.random()))
collider("COL_BackRubble", U(0, 1.0, Z0 + 0.7), (5.2, 1.4, 2.0))
crystal_cluster("BCrys", cB + tB * 1.1 + dB * 0.3 + Z * 2.9, dB, 4, 1.0)

# ============================================================ VAULT (barrel, elliptical) + end lunettes
NJ, NL = 32, 20
bm = bmesh.new(); grid = []
for i in range(NL + 1):
    uz = Z0 - 0.7 + (Z1 - Z0 + 1.4) * i / NL
    row = []
    for j in range(NJ + 1):
        ph = pi * j / NJ
        ux = (HW + 0.7) * math.cos(ph); uy = WALL_H - 0.3 + (RISE + 0.3) * math.sin(ph)
        row.append(bm.verts.new(U(ux, uy, uz)))
    grid.append(row)
for i in range(NL):
    for j in range(NJ):
        bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
for f in bm.faces:
    c = f.calc_center_median()
    if f.normal.dot(Vector((-c.x, 0, WALL_H - 1.0 - c.z))) < 0: f.normal_flip()     # face down / inward
for v in bm.verts:
    v.co += Vector((0, 0, 1)) * 0.0 + (Vector((v.co.x, 0, v.co.z - WALL_H)).normalized() * 0.12 * noise.noise(v.co * 0.6))
bm.normal_update()
bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.3)
finalize("VaultShell", bm, M_STONE, "Ceiling", lambda co, k: (0.3 + 0.4 * noise.noise(co * 1.2) ** 2, 0.2, corruption(co)),
         smooth=True, low=lambda f: f.normal.dot(Vector((f.calc_center_median().x, 0, f.calc_center_median().z - WALL_H + 1.0))) > 0)

for uz, inward in ((Z0, Vector((0, -1, 0))), (Z1, Vector((0, 1, 0)))):
    bm = bmesh.new()
    pts = [U((HW + 0.8) * math.cos(pi * j / 24), WALL_H - 0.4 + (RISE + 0.5) * math.sin(pi * j / 24), uz) for j in range(25)]
    vs = [bm.verts.new(p - inward * 0.3) for p in pts]
    f = bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    for f in bm.faces:
        if f.normal.dot(inward) < 0: f.normal_flip()
    bm.normal_update()
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.4)
    finalize(f"Lunette_{int(uz)}", bm, M_STONE, "Ceiling", lambda co, k: (0.5, 0.2, corruption(co)),
             low=lambda f, inward=inward: f.normal.dot(inward) < -0.5)

# ============================================================ PILLARS + transverse rib arches
CAP_Z = 7.6
for pi_, pz in enumerate(PILLAR_Z):
    for sgn in (1, -1):
        base = U(sgn * PILLAR_X, 0, pz)
        broken = (sgn, pi_) in BROKEN_PILLARS
        bm = block_bm(1.35, 1.35, 0.45, chip=0.4)
        place(bm, Matrix.Translation(base + Z * 0.225)); finalize(f"Plinth_{pi_}_{sgn}", bm, M_STONE, "Props", grime_col(random.random()))
        top = CAP_Z if not broken else random.uniform(2.2, 3.2)
        prof = [(0.6, 0.45), (0.55, 0.55), (0.48, 0.65)]
        for j in range(1, 9):
            zz = 0.65 + (top - 0.65) * j / 8
            prof.append((0.47 * (1 - 0.05 * (zz / CAP_Z)), zz))
        if broken:
            bm = lathe(prof, 8, cap_bottom=True, cap_top=True, phase=pi / 8)
            cv = [f for f in bm.faces if len(f.verts) == 8 and f.calc_center_median().z > top - 0.3]
            if cv: bmesh.ops.poke(bm, faces=cv)
            for v in bm.verts:
                if v.co.z > top - 0.05: v.co.z += random.uniform(-0.35, 0.2)
        else:
            prof += [(0.5, CAP_Z + 0.08), (0.6, CAP_Z + 0.2)]
            bm = lathe(prof, 8, cap_bottom=True, cap_top=True, phase=pi / 8)
        for v in bm.verts: v.co += Vector([random.uniform(-0.01, 0.01) for _ in range(3)])
        place(bm, Matrix.Translation(base)); finalize(f"Shaft_{pi_}_{sgn}", bm, M_STONE, "Props", grime_col(random.random(), 2.5))
        collider(f"COL_Pillar_{pi_}_{'R' if sgn > 0 else 'L'}", base + Z * (top / 2 + 0.2), (1.3, 1.3, top + 0.4))
        if not broken:
            bm = block_bm(1.45, 1.45, 0.4, chip=0.3)
            place(bm, Matrix.Translation(base + Z * (CAP_Z + 0.4))); finalize(f"Abacus_{pi_}_{sgn}", bm, M_STONE, "Props", (random.random(), 0.1, 0))
        else:      # fallen drums + chunks toward the wall
            for j in range(3):
                ln = random.uniform(0.7, 1.1)
                bm = lathe([(0.47, -ln / 2), (0.47, ln / 2)], 8, cap_bottom=True, cap_top=True)
                for v in bm.verts: v.co += Vector([random.uniform(-0.03, 0.03) for _ in range(3)])
                ux_, uz_ = sgn * random.uniform(8.6, 9.6) - sgn * j * 0.2, pz + (j - 1) * 1.25 + random.uniform(-0.2, 0.2)
                tt = Vector((random.uniform(-0.4, 0.4), 1, random.uniform(-0.1, 0.1))).normalized()
                q = tt.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = U(ux_, 0.42, uz_)
                place(bm, q); finalize(f"Drum_{pi_}_{sgn}_{j}", bm, M_STONE, "Clutter", grime_col(random.random()))
                collider(f"COL_Drum_{pi_}_{'R' if sgn > 0 else 'L'}_{j}", U(ux_, 0.45, uz_), (1.0, 1.2, 0.9))

    # rib arch spanning pillar to pillar, hugging the vault
    broken_side = BROKEN_RIBS.get(pi_)
    nb = 22
    rx = PILLAR_X
    vz_at = vault_z(rx)
    def rib_pt(t_):          # t_ 0..1 from Unity -x to +x
        ux = -rx + 2 * rx * t_
        return U(ux, CAP_Z + 0.6 + (vault_z(ux) - 0.35 - CAP_Z - 0.6) * math.sin(pi * t_) ** 0.55, pz)
    for j in range(nb):
        t0_, t1_ = j / nb, (j + 1) / nb
        if broken_side is not None:
            tm = (t0_ + t1_) / 2
            if (broken_side > 0 and tm > 0.42) or (broken_side < 0 and tm < 0.58): continue
        c0, c1 = rib_pt(t0_), rib_pt(t1_)
        along = c1 - c0
        bm = block_bm(along.length - 0.03, 0.5, 0.55, chip=0.3, bevel=0.025)
        side = Vector((0, 1, 0))
        place(bm, rmat(along, side, None, (c0 + c1) / 2))
        finalize(f"Rib_{pi_}_{j}", bm, M_STONE, "Ceiling", (random.random(), 0.15, corruption((c0 + c1) / 2)))
    if broken_side is not None:
        # fallen voussoirs scattered under the missing half, kept off the lairs and the aisle
        n_ok = 0; tries = 0
        while n_ok < 7 and tries < 200:
            tries += 1
            ux_ = broken_side * random.uniform(4.0, 9.0); uz_ = pz + random.uniform(-1.8, 1.8)
            if not clear_at(ux_, uz_, 0.6): continue
            bm = block_bm(random.uniform(0.6, 0.9), 0.5, 0.55, chip=0.8, bevel=0.025)
            yaw = random.uniform(0, pi)
            place(bm, Matrix.Translation(U(ux_, 0.25, uz_)) @ Euler((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), yaw)).to_matrix().to_4x4())
            finalize(f"FallenV_{pi_}_{n_ok}", bm, M_STONE, "Clutter", grime_col(random.random()))
            if n_ok < 4: collider(f"COL_FallenV_{pi_}_{n_ok}", U(ux_, 0.3, uz_), (0.9, 0.9, 0.6), yaw)
            n_ok += 1
        # obsidian growth hanging from the broken end
        tb = 0.42 if broken_side > 0 else 0.58
        root = rib_pt(tb)
        for j in range(6):
            dirv = Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), -1)).normalized()
            L = random.uniform(0.5, 1.5)
            if j % 2 == 0:
                bm = crystal_bm(random.uniform(0.06, 0.1), L * 0.8); mat, grp = M_CRYS, "Emissive"
            else:
                bm = lathe([(random.uniform(0.1, 0.18), 0), (0, L)], 5, phase=random.random()); mat, grp = M_OBS, "Ceiling"
            q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.2), -0.1))
            place(bm, q)
            finalize(f"RibGrowth_{pi_}_{j}", bm, mat, grp, lambda co, k, o=q.translation.copy(), L=L: (0, min(1, (o - co).length / L), 0))
        CORR_SRC.append((root, 2.5))

# ============================================================ PORTAL DAIS + dormant stone ring (VFX goes in Unity)
pc = U(PORTAL[0], 0, PORTAL[1])
bm = lathe([(2.75, 0.0), (2.75, 0.15), (2.45, 0.15), (2.45, 0.3), (2.2, 0.3), (0.0, 0.3)], 32, cap_bottom=False)
place(bm, Matrix.Translation(pc))
finalize("DaisSteps", bm, M_STONE, "Props", lambda co, k: (0.6, 0.3, 0.0))
bm = bmesh.new(); rings = [0.0, 0.5, 1.0, 1.5, 1.9, 2.21]
cv = bm.verts.new(pc + Z * 0.305); prev = None
for rad in rings[1:]:
    ring = [bm.verts.new(pc + Vector((rad * math.cos(2 * pi * k / 40), rad * math.sin(2 * pi * k / 40), 0.305))) for k in range(40)]
    for k in range(40):
        if prev is None: bm.faces.new((cv, ring[k], ring[(k + 1) % 40]))
        else: bm.faces.new((prev[k], ring[k], ring[(k + 1) % 40], prev[(k + 1) % 40]))
    prev = ring
for f in bm.faces:
    if f.normal.z < 0: f.normal_flip()
finalize("DaisSeal", bm, M_SEAL, "Props")
# ring: voussoirs in the plane facing the player (Unity -Z / Blender +Y)
RING_C = pc + Z * 2.0; RING_IN, RING_OUT = 1.35, 1.82
tX = Vector((1, 0, 0)); dY = Vector((0, 1, 0))
NR = 22
for k in range(NR):
    a0 = 2 * pi * k / NR; a1 = 2 * pi * (k + 1) / NR; am = (a0 + a1) / 2
    rdir = tX * math.cos(am) + Z * math.sin(am); tdir = -tX * math.sin(am) + Z * math.cos(am)
    wdt = 2 * (RING_IN + RING_OUT) / 2 * math.sin(pi / NR) * 2 - 0.04
    key = abs(adiff(am, pi / 2)) < 0.2
    bm = block_bm(wdt, 0.7 if not key else 0.85, RING_OUT - RING_IN + (0.15 if key else 0), chip=0.25, bevel=0.03)
    for v in bm.verts:     # wedge the block: narrower on the inside
        if v.co.z < 0: v.co.x *= RING_IN / ((RING_IN + RING_OUT) / 2)
        else: v.co.x *= RING_OUT / ((RING_IN + RING_OUT) / 2)
    place(bm, rmat(tdir, dY, rdir, RING_C + rdir * (RING_IN + RING_OUT) / 2))
    finalize(f"PortalVous_{k}", bm, M_STONE, "Props", (random.random(), 0.2, 0.22 if k % 4 else 0.6))
# obsidian inner band with glowing rune cracks
bm = lathe([(RING_IN + 0.02, -0.3), (RING_IN + 0.02, 0.3)], 40, cap_bottom=False)
for f in bm.faces: f.normal_flip()
bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.08)
place(bm, Matrix.Translation(RING_C) @ Matrix.Rotation(pi / 2, 4, "X"))
finalize("PortalBand", bm, M_OBS, "Props")
for side in (-1, 1):       # flanking obelisks with crystal crowns
    p = pc + tX * side * 2.95 + dY * 0.2
    bm = lathe([(0.42, 0.0), (0.42, 0.3), (0.32, 0.4), (0.26, 3.2), (0.0, 3.9)], 4, phase=pi / 4)
    place(bm, Matrix.Translation(p)); finalize(f"Obelisk_{side}", bm, M_STONE, "Props", grime_col(random.random(), 3.5))
    crystal_cluster(f"ObCrys_{side}", p + Z * 0.05, Vector((side, 0.3, 0)), 4, 0.9)
    collider(f"COL_Obelisk_{'R' if side < 0 else 'L'}", p + Z * 1.9, (0.85, 0.85, 3.9))
for side in (-1, 1):
    collider(f"COL_PortalRing_{'R' if side < 0 else 'L'}", RING_C + tX * side * 1.95 - Z * 1.0, (0.65, 0.85, 2.6))
for k, a in enumerate((0.6, 2.5, 3.9, 5.4)):
    p = pc + Vector((2.35 * math.cos(a), 2.35 * math.sin(a), 0.28))
    crystal_cluster(f"DaisCrys_{k}", p, Vector((math.cos(a), math.sin(a), 0)), 3, 0.6)

# ============================================================ THRONE + statues + breach at the far end
tz = U(0, 0, THRONE_Z)
for k, (w, d, zc) in enumerate(((8.4, 4.0, 29.5), (6.4, 3.0, 30.0), (4.4, 2.2, 30.4))):
    bm = block_bm(w, d, 0.3, chip=0.5, bevel=0.035)
    place(bm, Matrix.Translation(U(0, 0.15 + 0.3 * k, zc))); finalize(f"ThroneStep_{k}", bm, M_STONE, "Props", grime_col(random.random()))
collider("COL_ThroneDais", U(0, 0.45, 29.5), (8.4, 4.0, 0.9))
seat_top = 0.9 + 0.7
for nm, sz, off in (("Seat", (1.9, 1.3, 0.7), (0, 0.9 + 0.35, THRONE_Z - 0.15)), ("Back", (2.2, 0.45, 4.4), (0, 0.9 + 2.2, THRONE_Z + 0.55)),
                    ("ArmL", (0.4, 1.4, 1.2), (-1.15, 0.9 + 0.6, THRONE_Z - 0.1)), ("ArmR", (0.4, 1.4, 1.2), (1.15, 0.9 + 0.6, THRONE_Z - 0.1))):
    bm = block_bm(*sz, chip=0.5, bevel=0.03)
    place(bm, Matrix.Translation(U(*off))); finalize(f"Throne{nm}", bm, M_OBS if nm == "Back" else M_STONE, "Props", grime_col(random.random(), 3))
collider("COL_Throne", U(0, 2.5, THRONE_Z + 0.2), (2.6, 1.8, 5.0))
for k in range(7):          # spiked crown on the throne back
    a = pi * (k + 0.5) / 7
    dirv = Vector((math.cos(a) * 0.9, 0.05, math.sin(a))).normalized()
    L = 1.6 if k == 3 else random.uniform(0.7, 1.2)
    bm = lathe([(0.16, 0), (0.1, L * 0.5), (0, L)], 4, phase=random.random())
    q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = U(0, 5.2, THRONE_Z + 0.55) + Vector((dirv.x * 0.5, 0, -0.2))
    place(bm, q); finalize(f"ThroneSpike_{k}", bm, M_OBS, "Props")
# breach behind the throne: obsidian mass + crystals bursting through the far wall
fw = U(0, 0, Z1)
for j in range(9):
    ux = random.uniform(-3.2, 3.2); uy = random.uniform(0.3, 5.5); rad = random.uniform(0.6, 1.1)
    bm = rock_bm(rad, sub=2, disp=0.28, squash=(1, 0.6, random.uniform(0.8, 1.3)), seed=j * 1.7)
    place(bm, Matrix.Translation(U(ux, uy, Z1 - 0.05)) @ Euler([random.uniform(0, 3) for _ in range(3)]).to_matrix().to_4x4())
    finalize(f"BreachRock_{j}", bm, M_OBS, "WallsEnd")
for j in range(5):
    ux = (j - 2) * 1.3 + random.uniform(-0.3, 0.3); lean = Vector((-ux * 0.12, 0.35, 1)).normalized()
    L = random.uniform(2.4, 4.0) if j != 2 else 5.0
    root = U(ux, random.uniform(0.6, 2.5), Z1 - 0.2)
    bm = lathe([(0.32, 0), (0.25, L * 0.55), (0, L)], 5, phase=random.random())
    for v in bm.verts: v.co.x *= 0.6
    q = lean.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
    place(bm, q); finalize(f"HeroShard_{j}", bm, M_OBS, "WallsEnd")
for j, (ux, uy) in enumerate(((-2.6, 1.0), (2.4, 1.4), (-1.5, 4.2), (1.7, 3.6), (0.0, 6.4), (-3.4, 5.6), (3.3, 0.4))):
    crystal_cluster(f"BreachCrys_{j}", U(ux, uy, Z1 - 0.3), Vector((0, 1, 0)), 5, 1.6)
# hooded guardian statues
for k, (ux, uz) in enumerate(STATUES_U):
    p = U(ux, 0, uz)
    bm = block_bm(2.4, 2.4, 1.1, chip=0.5, bevel=0.04)
    place(bm, Matrix.Translation(p + Z * 0.55)); finalize(f"StatuePed_{k}", bm, M_STONE, "Props", grime_col(random.random(), 2))
    prof = [(0.95, 1.1), (0.9, 1.3), (0.7, 2.4), (0.62, 3.2), (0.82, 4.4), (0.78, 4.7), (0.42, 4.95), (0.5, 5.25), (0.46, 5.6),
            (0.3, 5.9), (0.0, 6.05)]
    bm = lathe(prof, 12, cap_bottom=True, phase=random.random())
    for v in bm.verts:        # flatten the robe front-back, slight lean forward, crude folds
        v.co.y *= 0.78
        a_ = math.atan2(v.co.y, v.co.x)
        if v.co.z < 4.4: v.co.xy *= 1 + 0.05 * math.sin(a_ * 6)
    place(bm, Matrix.Translation(p)); finalize(f"StatueBody_{k}", bm, M_STONE, "Props", grime_col(random.random(), 4))
    # hood opening: dark obsidian face plane + two ember eyes
    bm = rock_bm(0.3, sub=1, disp=0.1, squash=(1.0, 0.5, 1.15), seed=k)
    place(bm, Matrix.Translation(p + Vector((0, 0.34, 5.32)))); finalize(f"StatueFace_{k}", bm, M_OBS, "Props")
    for e in (-1, 1):
        bm = rock_bm(0.035, sub=1, disp=0.05, seed=e)
        place(bm, Matrix.Translation(p + Vector((e * 0.1, 0.48, 5.38)))); finalize(f"StatueEye_{k}_{e}", bm, M_COAL, "Emissive", (0, 0, 1))
    # great sword held point-down in front
    bm = block_bm(0.32, 0.08, 3.4, chip=0.2, bevel=0.01)
    for v in bm.verts:
        if v.co.z < -1.5: v.co.x *= 0.15
    place(bm, Matrix.Translation(p + Vector((0, 0.9, 1.1 + 1.7)))); finalize(f"StatueBlade_{k}", bm, M_METAL, "Props", (0.5, 0.3, 0))
    bm = block_bm(1.2, 0.16, 0.16, chip=0.2, bevel=0.01)
    place(bm, Matrix.Translation(p + Vector((0, 0.9, 4.55)))); finalize(f"StatueGuard_{k}", bm, M_METAL, "Props", (0.5, 0.3, 0))
    bm = lathe([(0.07, 0), (0.07, 0.55), (0.12, 0.6), (0.0, 0.75)], 6)
    place(bm, Matrix.Translation(p + Vector((0, 0.9, 4.63)))); finalize(f"StatueHilt_{k}", bm, M_METAL, "Props", (0.5, 0.3, 0))
    collider(f"COL_Statue_{k}", p + Z * 1.0, (2.4, 2.4, 2.0))

# ============================================================ BRAZIERS
LIGHTS_U = []          # for json + preview lights
for k, (ux, uz) in enumerate(BRAZIERS_U):
    base = U(ux, 0, uz); S = 1.35
    prof = [(0.2, 0.0), (0.2, 0.05), (0.12, 0.09), (0.065, 0.16), (0.05, 0.7), (0.08, 0.76), (0.09, 0.8),
            (0.26, 0.9), (0.3, 1.0), (0.27, 1.02), (0.2, 0.95), (0.0, 0.93)]
    bm = lathe([(r * S, z * S) for r, z in prof], 12, cap_bottom=True)
    for i_ in range(4):
        th = 2 * pi * i_ / 4 + pi / 4
        sp = lathe([(0.03 * S, 0), (0, 0.24 * S)], 4)
        dirv = Vector((math.cos(th) * 0.5, math.sin(th) * 0.5, 1)).normalized()
        q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = (0.27 * S * math.cos(th), 0.27 * S * math.sin(th), 0.98 * S)
        place(sp, q); merge(bm, sp)
    place(bm, Matrix.Translation(base)); finalize(f"Brazier_{k}", bm, M_METAL, "Props", (0.5, 0.3, 0))
    for j in range(9):
        rr = random.uniform(0.0, 0.17 * S); th = random.uniform(0, 2 * pi)
        bm = rock_bm(random.uniform(0.05, 0.085), sub=1, disp=0.3, seed=j)
        place(bm, Matrix.Translation(base + polar(rr, th, 0.96 * S + random.uniform(0, 0.04))))
        finalize(f"Coal_{k}_{j}", bm, M_COAL, "Emissive", (0, 0, 1))
    collider(f"COL_Brazier_{k}", base + Z * 0.7, (0.6, 0.6, 1.4))
    LIGHTS_U.append(("Brazier_%d" % k, base + Z * 1.75, (1.0, 0.42, 0.15), 7.0, 2.2))

# ============================================================ CRYSTAL CLUSTERS along walls and pillar feet
WALL_CRYS = [(-HW + 0.2, 0.0, 2.5), (HW - 0.2, 0.0, 8.5), (-HW + 0.2, 0.0, 21.5), (HW - 0.2, 0.0, 27.5), (-HW + 0.2, 3.6, 9.0),
             (HW - 0.2, 4.2, 15.0), (-HW + 0.2, 2.8, 28.0), (HW - 0.2, 0.0, -3.5), (-HW + 0.2, 0.0, -2.8)]
for ci, (ux, uy, uz) in enumerate(WALL_CRYS):
    n_in = Vector((1 if ux > 0 else -1, 0, 0))       # Unity +x wall -> blender -x... inward (blender) = sign
    crystal_cluster(f"WCrys_{ci}", U(ux, uy, uz), n_in, 6, 1.5 if uy == 0 else 1.1, 0.35, 1.0 if uy == 0 else 0.3)
    LIGHTS_U.append((f"Crystal_{ci}", U(ux - math.copysign(1.0, ux), uy + 0.6, uz), (1.0, 0.08, 0.03), 4.0, 1.2))
for (sgn, pi_) in [(-1, 0), (1, 1), (1, 3), (-1, 2)]:
    p = U(sgn * PILLAR_X, 0, PILLAR_Z[pi_])
    crystal_cluster(f"PCrys_{sgn}_{pi_}", p + Vector((sgn * 0.8, 0, 0)), Vector((sgn, random.uniform(-0.5, 0.5), 0)), 4, 1.1)
# small clusters near the lairs (the things that live here are drawn to them)
for li, (lx, lz) in enumerate(LAIRS):
    a = random.uniform(0, 2 * pi)
    p = U(lx + 3.5 * math.cos(a), 0, lz + 3.5 * math.sin(a))
    if clear_at(-p.x, -p.y, 0.3):
        crystal_cluster(f"LCrys_{li}", p, Vector((math.cos(a), math.sin(a), 0)), 4, 0.9)

# ============================================================ LAIRS: clear 4 m circle ringed by bones and rubble
def long_bone(L, r):
    bm = lathe([(r * 1.6, 0), (r * 1.9, 0.04 * L / 0.5), (r, 0.12 * L), (r * 0.85, 0.5 * L), (r, 0.88 * L), (r * 1.9, 0.96 * L), (r * 1.5, L)],
               6, cap_bottom=True, cap_top=True)
    bmesh.ops.translate(bm, vec=(0, 0, -L / 2), verts=bm.verts); return bm


def skull(s):
    bm = rock_bm(0.11 * s, sub=2, disp=0.06, squash=(0.85, 1.15, 0.9), seed=random.random() * 9)
    jaw = rock_bm(0.06 * s, sub=1, disp=0.1, squash=(0.9, 1.2, 0.6), seed=1)
    bmesh.ops.translate(jaw, vec=(0, 0.09 * s, -0.08 * s), verts=jaw.verts); merge(bm, jaw)
    for e in (-1, 1):       # horns on the larger beast skulls
        if s > 1.6:
            h = lathe([(0.03 * s, 0), (0.0, 0.25 * s)], 5)
            q = Vector((e * 0.8, -0.4, 0.6)).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            q.translation = (e * 0.06 * s, -0.02 * s, 0.06 * s); place(h, q); merge(bm, h)
    return bm


def ribcage(s):
    bm = bmesh.new()
    for i in range(5):
        y = (i - 2) * 0.09 * s; rr = 0.22 * s * (1 - abs(i - 2) * 0.12)
        pts = [Vector((rr * math.cos(a), y, rr * math.sin(a) * 1.1)) for a in [pi * 0.05 + pi * 0.9 * k / 8 for k in range(9)]]
        for side in (1,):
            for a_, b_ in zip(pts, pts[1:]):
                seg = lathe([(0.016 * s, 0), (0.016 * s, (b_ - a_).length)], 4, cap_bottom=False)
                q = (b_ - a_).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = a_
                place(seg, q); merge(bm, seg)
    spine = lathe([(0.03 * s, -0.3 * s), (0.03 * s, 0.3 * s)], 5)
    place(spine, Matrix.Rotation(pi / 2, 4, "X") @ Matrix.Translation((0, 0, 0))); merge(bm, spine)
    return bm


for li, (lx, lz) in enumerate(LAIRS):
    nb = 0; tries = 0
    target = 22 + li * 6
    while nb < target and tries < 600:
        tries += 1
        a = random.uniform(0, 2 * pi); rr = random.uniform(LAIR_R + 0.35, LAIR_R + 1.6)
        ux, uz = lx + rr * math.cos(a), lz + rr * math.sin(a)
        if abs(ux) > HW - 0.6 or uz > Z1 - 0.6: continue
        if any(math.hypot(ux - sg * PILLAR_X, uz - pz) < 1.1 for sg in (1, -1) for pz in PILLAR_Z): continue
        if math.hypot(ux - PORTAL[0], uz - PORTAL[1]) < 3.2: continue
        if any(math.hypot(ux - c[0], uz - c[1]) < LAIR_R + 0.3 for c in LAIRS): continue
        kind = random.random(); s = 1.0 + 0.5 * li
        yaw = random.uniform(0, 2 * pi)
        if kind < 0.4:
            bm = long_bone(random.uniform(0.35, 0.8) * s, 0.025 * s)
            M = Matrix.Translation(U(ux, 0.05 * s, uz)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pi / 2 + random.uniform(-0.15, 0.15), 4, "X")
            mat = M_BONE
        elif kind < 0.55:
            bm = skull(s * random.uniform(0.9, 1.4)); M = Matrix.Translation(U(ux, 0.08 * s, uz)) @ Euler((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), yaw)).to_matrix().to_4x4()
            mat = M_BONE
        elif kind < 0.65 and li > 0:
            bm = ribcage(s); M = Matrix.Translation(U(ux, 0.02, uz)) @ Euler((random.uniform(-0.3, 0.3), random.uniform(1.2, 1.6), yaw)).to_matrix().to_4x4()
            mat = M_BONE
        else:
            sz = random.uniform(0.12, 0.35)
            if random.random() < 0.5:
                bm = block_bm(sz * 2.2, sz * 1.6, sz * 1.2, chip=0.8, bevel=0.012); mat = M_STONE
                M = Matrix.Translation(U(ux, sz * 0.45, uz)) @ Euler((random.uniform(-.4, .4), random.uniform(-.4, .4), yaw)).to_matrix().to_4x4()
            else:
                bm = rock_bm(sz, sub=1, disp=0.3, squash=(1, 1, 0.6), seed=nb * 0.7 + li)
                mat = M_OBS if random.random() < 0.35 else M_STONE
                M = Matrix.Translation(U(ux, sz * 0.3, uz)) @ Matrix.Rotation(yaw, 4, "Z")
        place(bm, M)
        if any(math.hypot(-v.co.x - lx, -v.co.y - lz) < LAIR_R for v in bm.verts):
            bm.free(); continue
        finalize(f"Lair{li}_{nb}", bm, mat, "Clutter", grime_col(random.random(), 0.5) if mat == M_STONE else (0.5, 0.5, 0))
        nb += 1
    # stake / marker: broken spears jammed into the ground at the lair edge
    for j in range(3):
        a = random.uniform(0, 2 * pi); rr = LAIR_R + random.uniform(0.4, 0.9)
        ux, uz = lx + rr * math.cos(a), lz + rr * math.sin(a)
        if abs(ux) > HW - 0.6: continue
        bm = lathe([(0.025, -0.2), (0.025, random.uniform(0.8, 1.4))], 5, cap_bottom=True, cap_top=True)
        q = Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), 1)).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        q.translation = U(ux, 0, uz); place(bm, q); finalize(f"Spear{li}_{j}", bm, M_METAL, "Clutter", (0.5, 0.3, 0))

# ============================================================ RUBBLE clusters near walls / pillar feet
placed = 0; tries = 0
while placed < 90 and tries < 4000:
    tries += 1
    along_wall = random.random() < 0.75
    if along_wall:
        w = random.random()
        if w < 0.8:
            sgn = random.choice((1, -1)); ux = sgn * (HW - random.uniform(0.25, 1.4)); uz = random.uniform(Z0 + 0.6, Z1 - 4.5)
        else:
            ux = random.uniform(-HW + 0.5, HW - 0.5); uz = Z0 + random.uniform(0.3, 1.0)
            if abs(ux) < 3.2: continue
    else:
        sgn = random.choice((1, -1)); pz = random.choice(PILLAR_Z)
        a = random.uniform(0, 2 * pi); rr = random.uniform(0.85, 1.6)
        ux, uz = sgn * PILLAR_X + rr * math.cos(a), pz + rr * math.sin(a)
    if not clear_at(ux, uz, 0.3): continue
    big = random.random() < 0.35
    sz = random.uniform(0.15, 0.36) if big else random.uniform(0.05, 0.12)
    if big and random.random() < 0.5:
        bm = block_bm(sz * 2.2, sz * 1.6, sz * 1.2, chip=0.8, bevel=0.012); mat = M_STONE
        M = Matrix.Translation(U(ux, sz * 0.45, uz)) @ Euler((random.uniform(-.4, .4), random.uniform(-.4, .4), random.uniform(0, 6))).to_matrix().to_4x4()
    else:
        bm = rock_bm(sz, sub=1, disp=0.3, squash=(1, 1, 0.6), seed=placed * 0.7)
        mat = M_OBS if random.random() < 0.3 else M_STONE
        M = Matrix.Translation(U(ux, sz * 0.3, uz)) @ Euler((0, 0, random.uniform(0, 6))).to_matrix().to_4x4()
    place(bm, M)
    finalize(f"Rubble_{placed}", bm, mat, "Clutter", grime_col(random.random(), 0.6))
    placed += 1

# ============================================================ CHAINS hanging from the vault
def chain(pts, name, pitch=0.13):
    out = []; dist = 0.0; target = 0.0
    for a_, b_ in zip(pts, pts[1:]):
        l_ = (b_ - a_).length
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
        R0, r0, segA, segB = 0.06, 0.017, 6, 3
        ring = []
        for ia in range(segA):
            th = 2 * pi * ia / segA
            cc = p + tdir * math.cos(th) * R0 * 1.4 + side * math.sin(th) * R0
            outw = (tdir * math.cos(th) + side * math.sin(th)).normalized()
            ring.append([bm.verts.new(cc + outw * math.cos(2 * pi * ib / segB) * r0 + nrm * math.sin(2 * pi * ib / segB) * r0)
                         for ib in range(segB)])
        for ia in range(segA):
            A, B = ring[ia], ring[(ia + 1) % segA]
            for ib in range(segB):
                bm.faces.new((A[ib], A[(ib + 1) % segB], B[(ib + 1) % segB], B[ib]))
    finalize(name, bm, M_METAL, "Ceiling", (0.5, 0.3, 0), smooth=True)


for k, (ux, uz, L) in enumerate([(-4.5, 8.5, 3.2), (5.0, 7.0, 2.4), (-2.8, 15.5, 3.6), (3.5, 21.5, 2.8), (-5.5, 26.5, 2.2), (1.6, 11.0, 2.0)]):
    top = U(ux, vault_z(ux) - 0.1, uz)
    sway = Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), 0))
    chain([top, top + sway * 0.5 - Z * L * 0.5, top + sway - Z * L], f"Chain_{k}")
for k, (sgn, za, zb, sag) in enumerate([(1, 5.5, 12.0, 1.2), (-1, 12.0, 18.5, 1.0), (1, 18.5, 25.0, 1.3), (-1, -1.0, 5.5, 0.9)]):
    p1 = U(sgn * PILLAR_X, CAP_Z + 0.3, za) + Vector((0, -0.6, 0)); p2 = U(sgn * PILLAR_X, CAP_Z + 0.3, zb) + Vector((0, 0.6, 0))
    if (sgn, PILLAR_Z.index(za)) in BROKEN_PILLARS or (sgn, PILLAR_Z.index(zb)) in BROKEN_PILLARS: continue
    pts = [p1.lerp(p2, f) - Z * sag * 4 * f * (1 - f) for f in [i / 24 for i in range(25)]]
    chain(pts, f"Swag_{k}")

# stalactites / obsidian growths creeping over the vault crown
for j in range(18):
    ux = random.uniform(-6, 6); uz = random.uniform(Z0 + 2, Z1 - 1)
    root = U(ux, vault_z(ux) - 0.15, uz)
    L = random.uniform(0.4, 1.3)
    dirv = Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), -1)).normalized()
    if j % 3 == 0:
        bm = crystal_bm(random.uniform(0.05, 0.09), L * 0.8); mat, grp = M_CRYS, "Emissive"
    else:
        bm = lathe([(random.uniform(0.08, 0.16), 0), (0, L)], 5, phase=random.random()); mat, grp = M_OBS, "Ceiling"
    q = dirv.to_track_quat("Z", "Y").to_matrix().to_4x4(); q.translation = root
    place(bm, q)
    finalize(f"Stalac_{j}", bm, mat, grp, lambda co, k, o=root, L=L: (0, min(1, (o - co).length / L), 0))


# ============================================================ validation + stats
def tri_count(objs):
    n = 0
    for o in objs:
        o.data.calc_loop_triangles(); n += len(o.data.loop_triangles)
    return n


bad = []
for gname, objs in GROUPS.items():
    if gname.startswith("Floor"): continue
    for o in objs:
        for v in o.data.vertices:
            if v.co.z < 2.0 and math.hypot(v.co.x, v.co.y) < 1.4:
                bad.append(o.name); break
            if v.co.z < 1.5 and any(math.hypot(-v.co.x - c[0], -v.co.y - c[1]) < LAIR_R - 0.05 for c in LAIRS):
                bad.append(o.name); break
print("START/LAIR CLEARANCE VIOLATIONS:", bad)
for gname, objs in GROUPS.items():
    print(f"GROUP {gname}: {len(objs)} objs, {tri_count(objs)} tris")
print("TOTAL TRIS:", sum(tri_count(o) for o in GROUPS.values()), flush=True)

# ============================================================ lights, markers, fog, cameras
LIGHTS = []; MARKERS = []


def light(kind, name, loc, energy, col, size=0.1, rot=None):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = col
    if kind == "AREA": d.size = size[0]; d.shape = "RECTANGLE"; d.size_y = size[1]
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    if rot is not None: o.rotation_euler = rot
    LIGHTS.append(o); return o


def marker(name, loc):
    e = bpy.data.objects.new(name, None); e.location = loc; e.empty_display_size = 0.3
    sc.collection.objects.link(e); MARKERS.append(e); return e


LIGHTS_U += [("PortalDais", pc + Z * 1.2, (1.0, 0.12, 0.05), 6.0, 1.5),
             ("ThroneBreach", U(0, 3.0, Z1 - 2.0), (1.0, 0.07, 0.03), 14.0, 3.0)]
PREVIEW_W = {"Brazier": 380, "Crystal": 90, "PortalDais": 70, "ThroneBreach": 700}
for nm, loc, col, rng, inten in LIGHTS_U:
    light("POINT", "L_" + nm, loc, PREVIEW_W[nm.split("_")[0]], col, 0.15)
    marker("Light_" + nm, loc)
light("POINT", "L_ThroneFill", U(0, 6.0, Z1 - 5.0), 160, (1.0, 0.12, 0.05), 1.0)
for k, uz in enumerate((0.0, 10.0, 20.0, 28.0)):             # cool bounce stand-ins (Unity: ambient / light probes)
    light("AREA", f"L_Ambient_{k}", U(0, 8.8, uz), 170, (0.55, 0.62, 0.85), (14.0, 8.0))
marker("PlayerStart", U(0, 0, 0)); marker("PortalCentre", RING_C)
for li, (lx, lz) in enumerate(LAIRS): marker(f"Lair_{li}", U(lx, 0, lz))
marker("Throne", U(0, 0.9, THRONE_Z))


def fog(name, size, centre, dens, col):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = dens; v.inputs["Color"].default_value = (*col, 1)
    v.inputs["Anisotropy"].default_value = 0.4
    nt.links.new(v.outputs[0], o_.inputs["Volume"]); me.materials.append(m)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = centre; return o


FOG = [fog("FogRoom", (2 * HW - 0.4, Z1 - Z0 - 0.4, 9.0), U(0, 4.55, (Z0 + Z1) / 2), float(os.environ.get("FOGD", 0.006)), (0.6, 0.6, 0.66)),
       fog("FogGround", (2 * HW - 0.4, Z1 - Z0 - 0.4, 0.5), U(0, 0.25, (Z0 + Z1) / 2), 0.09, (0.55, 0.55, 0.58))]

w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.0, 0.0, 0.0, 1)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = int(os.environ.get("SAMPLES", 32))
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 1; sc.cycles.transmission_bounces = 1; sc.cycles.volume_bounces = 0
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.cycles.volume_step_rate = 4.0
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.resolution_percentage = int(os.environ.get("PCT", 100))
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"
sc.view_settings.exposure = float(os.environ.get("EXPOSURE", 0.0))


def camera(name, loc, target, lens):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_start = 0.05; cd.clip_end = 200
    c = bpy.data.objects.new(name, cd); sc.collection.objects.link(c); c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return c


CAMS = {
    "wake": camera("Cam_wake", U(0, 1.6, 0.0), U(0, 2.7, 12.0), 18),
    "overview": camera("Cam_overview", U(-15.0, 40.0, -9.0), U(0, 0, 13.5), 24),
}


def render(view, ceiling_objs):
    os.makedirs(RENDER_DIR, exist_ok=True)
    sc.camera = CAMS[view]
    for o in ceiling_objs: o.visible_camera = view != "overview"
    FOG[0].hide_render = view == "overview"
    sc.view_settings.exposure = float(os.environ.get("EXPOSURE", 1.3 if view == "overview" else 0.0))
    sc.render.filepath = os.path.join(RENDER_DIR, f"{view}_raw.png")
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("RENDERED", sc.render.filepath, f"{time.time() - t0:.0f}s", flush=True)


# ============================================================ join + UV (deterministic, shared by bake / export)
def prepare():
    for f_ in FOG: f_.hide_render = True
    joined = {}
    for gname, objs in GROUPS.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1: bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; o.name = o.data.name = f"DH_{gname}"
        joined[gname] = o
        if gname.startswith("Floor"):
            uv = o.data.uv_layers.new(name="UVMap")
            xs = [v.co.x for v in o.data.vertices]; ys = [v.co.y for v in o.data.vertices]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            for li, loop in enumerate(o.data.loops):
                co = o.data.vertices[loop.vertex_index].co
                uv.data[li].uv = ((co.x - x0) / (x1 - x0), (co.y - y0) / (y1 - y0))
        else:
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
            sc.tool_settings.use_uv_select_sync = True
            me = o.data; bmE = bmesh.from_edit_mesh(me); lay = bmE.faces.layers.int.get("uvlow")
            for f in bmE.faces: f.select = bool(lay and f[lay])
            has_low = any(f.select for f in bmE.faces); bmesh.update_edit_mesh(me)
            if has_low:
                bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.0)
                bmE = bmesh.from_edit_mesh(me); uvl = bmE.loops.layers.uv.active; lay = bmE.faces.layers.int.get("uvlow")
                for f in bmE.faces:
                    if f.select:
                        k_ = 0.06 if f[lay] == 1 else 0.3
                        for l_ in f.loops: l_[uvl].uv *= k_
                bmesh.update_edit_mesh(me)
                bpy.ops.mesh.select_all(action="INVERT")
            else:
                bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.0)
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.pack_islands(margin=0.002, rotate=True, scale=True, shape_method=os.environ.get("PACK_SHAPE", "AABB"), margin_method="FRACTION")
            bpy.ops.object.mode_set(mode="OBJECT")
        me = o.data; uvd = me.uv_layers["UVMap"].data; lowa = me.attributes.get("uvlow")
        a3 = auv = 0.0; tot_uv = 0.0
        for p_ in me.polygons:
            pts = [uvd[li].uv for li in p_.loop_indices]
            tot_uv += abs(sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y for i in range(len(pts)))) / 2
            if lowa and lowa.data[p_.index].value: continue
            a3 += p_.area
            pts = [uvd[li].uv for li in p_.loop_indices]
            auv += abs(sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y for i in range(len(pts)))) / 2
        print(f"TEXEL {gname}: {math.sqrt(auv / max(a3, 1e-6)) * res_of(gname):.0f} px/m over {a3:.1f} m2, uv fill {tot_uv:.2f}", flush=True)
        if gname != "Emissive":
            me.uv_layers.new(name="UVDetail"); me.uv_layers.active = me.uv_layers["UVDetail"]
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.cube_project(cube_size=1.0, correct_aspect=False, clip_to_bounds=False, scale_to_bounds=False)
            bpy.ops.object.mode_set(mode="OBJECT")
            me.uv_layers.active = me.uv_layers["UVMap"]; me.uv_layers["UVMap"].active_render = True
    return joined


def res_of(gname):
    return int(os.environ.get("DH_TEX", 2048)) // (2 if gname == "Emissive" else 1)


def tex_path(gname, tag):
    return os.path.join(ASSET_DIR, f"T_DungeonHall_{gname}_{tag}.png")


def bake_group(gname, o):
    import numpy as np
    res = res_of(gname); imgs = {}
    for l_ in LIGHTS: l_.hide_render = True
    sc.render.bake.margin = 6; sc.world.light_settings.distance = 0.4

    def img(tag, noncolor, alpha=False):
        im = bpy.data.images.new(f"T_DungeonHall_{gname}_{tag}", res, res, alpha=alpha, float_buffer=False)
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
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    for tag, key, nc in (("BaseColor", "base", False), ("Rough", "rough", True), ("Metal", "metal", True), ("Emission", "emit", False)):
        set_target(img(tag, nc)); emit_trick(key); sc.cycles.samples = 2 if tag != "BaseColor" else 4
        bpy.ops.object.bake(type="EMIT"); print("baked", gname, tag, time.strftime("%X"), flush=True)
    for m in mats:
        nt = m.node_tree; N_ = nt.nodes
        if "nrm" in CH[m.name]: continue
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
        aon = N_.new("ShaderNodeAmbientOcclusion"); aon.samples = 12; aon.inputs["Distance"].default_value = 0.6
        CH[m.name]["nrm"] = cmb.outputs[0]; CH[m.name]["ao"] = aon.outputs["AO"]
    for tag, key in (("Normal", "nrm"), ("AO", "ao")):
        set_target(img(tag, True)); emit_trick(key); sc.cycles.samples = 2 if tag == "Normal" else 6
        bpy.ops.object.bake(type="EMIT"); print("baked", gname, tag, time.strftime("%X"), flush=True)
    for m in mats:
        nt = m.node_tree; outn = [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"][0]
        bsdf = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"][0]
        nt.links.new(bsdf.outputs[0], outn.inputs["Surface"])
    rgh = np.empty(res * res * 4, np.float32); imgs["Rough"].pixels.foreach_get(rgh)
    met = np.empty(res * res * 4, np.float32); imgs["Metal"].pixels.foreach_get(met)
    ms = bpy.data.images.new(f"T_DungeonHall_{gname}_MetallicSmoothness", res, res, alpha=True)
    ms.colorspace_settings.name = "Non-Color"
    px = met.copy(); px[3::4] = 1.0 - rgh[0::4]; ms.pixels.foreach_set(px); imgs["MetallicSmoothness"] = ms
    os.makedirs(ASSET_DIR, exist_ok=True)
    for tag in ("BaseColor", "Normal", "Emission", "AO", "MetallicSmoothness"):
        im = imgs[tag]; im.filepath_raw = tex_path(gname, tag); im.file_format = "PNG"; im.save()
    print("GROUP BAKED", gname, time.strftime("%X"), flush=True)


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
    for tag, arr, nc, d in (("Normal", nrm, True, ASSET_DIR), ("Albedo", np.stack([alb, alb, alb, np.ones_like(h)], -1), False, ASSET_DIR),
                            ("Height", np.stack([hh, hh, hh, np.ones_like(h)], -1), True, RENDER_DIR)):
        p = os.path.join(d, f"T_DungeonHall_Detail_{tag}.png")
        if os.path.exists(p):
            im = bpy.data.images.load(p)
        else:
            im = bpy.data.images.new(f"T_DungeonHall_Detail_{tag}", n, n)
            im.pixels.foreach_set(arr.astype(np.float32).ravel())
            im.filepath_raw = p; im.file_format = "PNG"; im.save()
        if nc: im.colorspace_settings.name = "Non-Color"
        out[tag] = im
    return out


EMIT_UNITY = {"FloorA": 5, "FloorB": 5, "WallsSide": 8, "WallsEnd": 8, "Ceiling": 8, "Props": 6, "Clutter": 6, "Emissive": 9}


def baked_material(gname, o, detail):
    imgs = {}
    for tag in ("BaseColor", "Normal", "Emission", "AO", "MetallicSmoothness"):
        im = bpy.data.images.load(tex_path(gname, tag))
        if tag in ("Normal", "AO", "MetallicSmoothness"): im.colorspace_settings.name = "Non-Color"
        imgs[tag] = im
    bm_ = bpy.data.materials.new(f"M_DungeonHall_{gname}"); bm_.use_nodes = True; nt = bm_.node_tree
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
    if gname != "Emissive":
        uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UVDetail"
        dh = nt.nodes.new("ShaderNodeTexImage"); dh.image = detail["Height"]; nt.links.new(uvn.outputs[0], dh.inputs[0])
        da = nt.nodes.new("ShaderNodeTexImage"); da.image = detail["Albedo"]; nt.links.new(uvn.outputs[0], da.inputs[0])
        bp_ = nt.nodes.new("ShaderNodeBump"); bp_.inputs["Strength"].default_value = 0.35; bp_.inputs["Distance"].default_value = 0.004
        nt.links.new(dh.outputs[0], bp_.inputs["Height"]); nt.links.new(nm.outputs[0], bp_.inputs["Normal"])
        nt.links.new(bp_.outputs[0], b.inputs["Normal"])
        d2 = nt.nodes.new("ShaderNodeMix"); d2.data_type = "RGBA"; d2.blend_type = "MULTIPLY"; d2.inputs[0].default_value = 1
        dsc = nt.nodes.new("ShaderNodeVectorMath"); dsc.operation = "SCALE"; dsc.inputs[3].default_value = 2.0
        nt.links.new(da.outputs[0], dsc.inputs[0])
        nt.links.new(mul.outputs[2], d2.inputs[6]); nt.links.new(dsc.outputs[0], d2.inputs[7])
        nt.links.new(d2.outputs[2], b.inputs["Base Color"])
    b.inputs["Emission Strength"].default_value = EMIT_UNITY[gname]
    for p in o.data.polygons: p.material_index = 0
    o.data.materials.clear(); o.data.materials.append(bm_)


def build_colliders():
    objs = []
    for name, c, size, yaw in COLLIDERS:
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
        o.location = c; o.rotation_euler = (0, 0, yaw); o.hide_render = True; o.display_type = "WIRE"
        objs.append(o)
    return objs


def export(joined):
    detail = make_detail()
    for gname, o in joined.items(): baked_material(gname, o, detail)
    cols = build_colliders()
    for l_ in LIGHTS: l_.hide_render = False
    bpy.ops.object.select_all(action="DESELECT")
    for o in list(joined.values()) + cols + MARKERS: o.select_set(True)
    fbx = os.path.join(ASSET_DIR, "DungeonHall.fbx")
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"MESH", "EMPTY"},
                             apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, path_mode="STRIP", use_tspace=True,
                             add_leaf_bones=False)
    print("EXPORTED", fbx, flush=True)
    tris = {}
    for gname, o in joined.items():
        o.data.calc_loop_triangles(); tris[o.name] = len(o.data.loop_triangles)
    layout = {
        "units": "metres, Unity world axes (Y up, +Z forward); FBX imported at scale 1 with the hall origin at (0,0,0)",
        "playerStart": {"position": [0, 0, 0], "forward": [0, 0, 1], "eyeHeight": 1.6},
        "portal": {"centre": to_unity(RING_C), "ringInnerRadius": RING_IN, "facing": [0, 0, -1],
                   "daisCentre": to_unity(pc), "daisTopY": 0.3, "daisRadius": 2.75},
        "lairs": [{"id": i, "centre": [lx, 0, lz], "clearRadius": LAIR_R, "tier": i + 1} for i, (lx, lz) in enumerate(LAIRS)],
        "throne": {"position": to_unity(U(0, 0.9, THRONE_Z)), "daisTopY": 0.9},
        "bounds": {"min": [-HW, 0, Z0], "max": [HW, WALL_H + RISE, Z1], "walkable": {"min": [-HW + 0.6, 0, Z0 + 0.6], "max": [HW - 0.6, 0, Z1 - 0.6]},
                   "floorY": 0, "wallHeight": WALL_H, "vaultApexY": WALL_H + RISE},
        "colliders": [{"name": n, "centre": to_unity(c), "size": [size[0], size[2], size[1]], "yawDeg": round(-math.degrees(yaw), 2)}
                      for n, c, size, yaw in COLLIDERS],
        "lights": [{"name": "Light_" + n, "position": to_unity(loc), "color": list(col), "range": rng, "intensity": inten}
                   for n, loc, col, rng, inten in LIGHTS_U],
        "meshes": tris, "totalTris": sum(tris.values()),
        "materials": {g: {"textures": [f"T_DungeonHall_{g}_{t}.png" for t in ("BaseColor", "Normal", "MetallicSmoothness", "Emission", "AO")],
                          "emissionIntensity": EMIT_UNITY[g], "detail": g != "Emissive"} for g in joined},
        "detailMaps": {"normal": "T_DungeonHall_Detail_Normal.png", "albedo": "T_DungeonHall_Detail_Albedo.png", "uvSet": 1, "tilingPerMetre": 1},
        "fog": {"color": [0.05, 0.035, 0.035], "mode": "ExponentialSquared", "density": 0.045},
        "ambient": [0.09, 0.1, 0.14],
        "notes": "COL_* meshes are box colliders: add MeshCollider/BoxCollider and disable their renderers. Light_* empties mark light spots."
    }
    with open(os.path.join(ASSET_DIR, "DungeonHall_layout.json"), "w") as fh:
        json.dump(layout, fh, indent=1)
    print("LAYOUT written; TRIS", tris, "TOTAL", sum(tris.values()), flush=True)
    for f_ in FOG: f_.hide_render = False
    sc.cycles.samples = int(os.environ.get("SAMPLES", 32))
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("SAVED", BLEND_OUT, flush=True)


ceiling_objs = list(GROUPS["Ceiling"])
for act in ARGS:
    if act.startswith("bake:") or act == "export":
        J = prepare()
        if act == "export":
            export(J)
        else:
            for gname in act.split(":")[1].split(","):
                bake_group(gname, J[gname])
        break
    elif act.startswith("render:"):
        render(act.split(":")[1], ceiling_objs)
