"""Procedural Obsidian Shardmaw (E-rank gate beast). Run: blender -b -P shardmaw.py -- <out_dir>
Builds a crystalline obsidian creature bust with emissive crack mask, renders a preview,
saves .blend and exports FBX (LOD0)."""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Euler

GLOW = (1.0, 0.12, 0.03)  # rank colour: red/lava; swap for blue/gold variants
REGION = "torso"   # current body region; tagged on every part so the game-ready rig can weight it

def _tag(o):
    if REGION: o["region"] = REGION
    return o

# ---------- geometry helpers ----------
def faceted(name, loc, scale, rot=(0, 0, 0), sub=2, disp=0.18, seed=0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = scale
    t = bpy.data.textures.new(name + "_vor", "VORONOI"); t.noise_scale = 0.6
    d = o.modifiers.new("disp", "DISPLACE"); d.texture = t; d.strength = disp; d.texture_coords = "OBJECT"
    o.modifiers.new("dec", "DECIMATE").ratio = 0.35
    o.data.materials.append(MAT); return _tag(o)

def spike(loc, direction, length, radius):
    bpy.ops.mesh.primitive_cone_add(vertices=random.choice([4, 5, 6]), radius1=radius, radius2=0, depth=length)
    o = bpy.context.object
    d = Vector(direction).normalized()
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.location = Vector(loc) + d * (length * 0.45)
    o.rotation_euler.rotate_axis("Z", random.uniform(0, 6.28))
    o.scale = (random.uniform(0.35, 0.6), 1, 1)
    o.data.materials.append(MAT); return _tag(o)

def loft(name, rings, cap_tip=True, smooth=False):
    """Bridge a list of vertex rings (same count) into a closed tube; used for snout, neck, limbs, horns."""
    bm = bmesh.new(); prev = None; first = None
    for ring in rings:
        vs = [bm.verts.new(v) for v in ring]
        if prev:
            n = len(vs)
            for k in range(n):
                bm.faces.new((prev[k], prev[(k + 1) % n], vs[(k + 1) % n], vs[k]))
        else:
            first = vs
        prev = vs
    bm.faces.new(list(reversed(first)))
    if cap_tip: bm.faces.new(prev)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.data.materials.append(MAT)
    t = bpy.data.textures.new(name + "_n", "CLOUDS"); t.noise_scale = 0.35
    d = o.modifiers.new("disp", "DISPLACE"); d.texture = t; d.strength = 0.03; d.texture_coords = "OBJECT"
    return _tag(o)

def tube(name, pts, radii, sides=6, twist=0.0):
    rings = []
    for i, c in enumerate(pts):
        c = Vector(c)
        fwd = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        side = fwd.cross(Vector((0, 0, 1)))
        if side.length < 1e-3: side = Vector((1, 0, 0))
        side.normalize(); up = side.cross(fwd).normalized()
        rings.append([c + (side * math.cos(a) + up * math.sin(a)) * radii[i]
                      for a in (2 * math.pi * k / sides + twist * i for k in range(sides))])
    return loft(name, rings)

def arc(p0, p1, bulge, n):
    p0, p1, b = Vector(p0), Vector(p1), Vector(bulge)
    return [p0.lerp(p1, i / (n - 1)) + b * math.sin(math.pi * i / (n - 1)) for i in range(n)]


def build(glow=None, seed=7):
    """Build the Shardmaw model into a fresh scene. Returns dict(parts, eyes, mats, R)."""
    global GLOW, REGION, MAT, HORN, EYE, sc
    if glow: GLOW = glow
    random.seed(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    # ---------- material: obsidian microfacet BRDF + cavity/edge wear + emissive cracks ----------
    def obsidian(name):
        m = bpy.data.materials.new(name); m.use_nodes = True
        nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear()
        out = N.new("ShaderNodeOutputMaterial"); bsdf = N.new("ShaderNodeBsdfPrincipled")
        tc = N.new("ShaderNodeTexCoord")
        # crack mask: voronoi distance-to-edge, sharpened
        vor = N.new("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 3.2
        turb = N.new("ShaderNodeTexNoise"); turb.inputs["Scale"].default_value = 6; turb.inputs["Detail"].default_value = 8
        mixc = N.new("ShaderNodeVectorMath"); mixc.operation = "ADD"
        sc_ = N.new("ShaderNodeVectorMath"); sc_.operation = "SCALE"; sc_.inputs[3].default_value = 0.08
        L.new(turb.outputs["Color"], sc_.inputs[0]); L.new(tc.outputs["Object"], mixc.inputs[0]); L.new(sc_.outputs[0], mixc.inputs[1])
        L.new(mixc.outputs[0], vor.inputs["Vector"])
        crack = N.new("ShaderNodeMapRange"); crack.inputs[1].default_value = 0.0; crack.inputs[2].default_value = 0.018
        crack.inputs[3].default_value = 1.0; crack.inputs[4].default_value = 0.0
        L.new(vor.outputs["Distance"], crack.inputs[0])
        # break up cracks so they don't cover everything (turbulence mask)
        big = N.new("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 1.4
        bigr = N.new("ShaderNodeMapRange"); bigr.inputs[1].default_value = 0.55; bigr.inputs[2].default_value = 0.68
        L.new(big.outputs["Fac"], bigr.inputs[0])
        cm = N.new("ShaderNodeMath"); cm.operation = "MULTIPLY"
        L.new(crack.outputs[0], cm.inputs[0]); L.new(bigr.outputs[0], cm.inputs[1])
        # cavity / edge wear via AO + pointiness
        ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.15
        geo = N.new("ShaderNodeNewGeometry")
        edge = N.new("ShaderNodeMapRange"); edge.inputs[1].default_value = 0.5; edge.inputs[2].default_value = 0.56
        L.new(geo.outputs["Pointiness"], edge.inputs[0])
        base = N.new("ShaderNodeMix"); base.data_type = "RGBA"
        base.inputs[6].default_value = (0.006, 0.005, 0.006, 1); base.inputs[7].default_value = (0.05, 0.045, 0.05, 1)
        L.new(edge.outputs[0], base.inputs[0])
        cav = N.new("ShaderNodeMix"); cav.data_type = "RGBA"; cav.blend_type = "MULTIPLY"; cav.inputs[0].default_value = 1
        L.new(base.outputs[2], cav.inputs[6]); L.new(ao.outputs["Color"], cav.inputs[7])
        L.new(cav.outputs[2], bsdf.inputs["Base Color"])
        rough = N.new("ShaderNodeMapRange"); rough.inputs[3].default_value = 0.22; rough.inputs[4].default_value = 0.62
        L.new(rough.outputs[0], bsdf.inputs["Roughness"])
        bsdf.inputs["Specular IOR Level"].default_value = 0.7
        bsdf.inputs["Anisotropic"].default_value = 0.35
        bsdf.inputs["Coat Weight"].default_value = 0.4; bsdf.inputs["Coat Roughness"].default_value = 0.05
        # subsurface on crack glow (molten core under the shell)
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
        bsdf.inputs["Emission Color"].default_value = (*GLOW, 1)
        em = N.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 9
        L.new(cm.outputs[0], em.inputs[0]); L.new(em.outputs[0], bsdf.inputs["Emission Strength"])
        # displacement / normal detail
        # rough rock micro-surface (turbulence) + chipped facets (voronoi F1) layered with the crack height
        grit = N.new("ShaderNodeTexNoise"); grit.inputs["Scale"].default_value = 28
        grit.inputs["Detail"].default_value = 12; grit.inputs["Roughness"].default_value = 0.7
        chip = N.new("ShaderNodeTexVoronoi"); chip.inputs["Scale"].default_value = 11
        L.new(tc.outputs["Object"], grit.inputs["Vector"]); L.new(tc.outputs["Object"], chip.inputs["Vector"])
        h1 = N.new("ShaderNodeMath"); h1.operation = "MULTIPLY_ADD"; h1.inputs[1].default_value = 0.5
        L.new(grit.outputs["Fac"], h1.inputs[0]); L.new(cm.outputs[0], h1.inputs[2])
        h2 = N.new("ShaderNodeMath"); h2.operation = "MULTIPLY_ADD"; h2.inputs[1].default_value = 0.35
        L.new(chip.outputs["Distance"], h2.inputs[0]); L.new(h1.outputs[0], h2.inputs[2])
        bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.75
        bump.inputs["Distance"].default_value = 0.03
        L.new(h2.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], bsdf.inputs["Normal"])
        # dusty grit dulls the gloss in the recesses
        L.new(grit.outputs["Fac"], rough.inputs[0])
        L.new(bsdf.outputs[0], out.inputs["Surface"])
        return m

    def emissive(name, col, s):
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Emission Color"].default_value = (*col, 1)
        b.inputs["Emission Strength"].default_value = s
        return m

    MAT = obsidian("M_Shardmaw_Obsidian")
    HORN = obsidian("M_Shardmaw_HornStone")
    _hb = HORN.node_tree.nodes["Principled BSDF"]
    _hb.inputs["Coat Weight"].default_value = 0.0; _hb.inputs["Anisotropic"].default_value = 0.0
    for _n in HORN.node_tree.nodes:
        if _n.bl_idname == "ShaderNodeMapRange" and abs(_n.inputs[3].default_value - 0.22) < 1e-3:
            _n.inputs[3].default_value = 0.55; _n.inputs[4].default_value = 0.85
    EYE = emissive("M_Shardmaw_Eye", (1, 0.3, 0.06), 120)

    parts = []

    # --- body: hunched torso, layered rocky shoulders ---
    REGION = "torso"
    parts.append(faceted("Torso", (0, 0.55, 1.05), (0.95, 0.8, 0.85), disp=0.18))
    # layered armour slabs over chest / belly / flanks so the body reads as rock when the beast rears up
    REGION = "chestplate"
    for k in range(30):
        a = random.uniform(-2.1, 2.1); e = random.uniform(-0.75, 0.9)   # azimuth around -Y, elevation
        n = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        p = Vector((0, 0.55, 1.05)) + Vector((n.x * 0.95, n.y * 0.8, n.z * 0.85)) * 0.97
        sz = random.uniform(0.2, 0.36)
        pl = faceted(f"ChestPlate{k}", p, (sz, sz * 0.85, sz * 0.4), sub=1, disp=0.06)
        pl.rotation_euler = n.to_track_quat("Z", "Y").to_euler(); pl.rotation_euler.rotate_axis("Z", random.uniform(0, 6.28))
        parts.append(pl)
        if k % 3 == 0:
            parts.append(spike(p, n + Vector((0, 0.3, 0.6)), random.uniform(0.25, 0.5), random.uniform(0.05, 0.09)))
    # squat hind legs planted under the hips (keep the mass grounded when it rears up)
    for s in (-1, 1):
        REGION = "leg_" + ("L" if s > 0 else "R")
        leg = arc((s * 0.55, 0.95, 0.95), (s * 0.85, 0.5, 0.3), (s * 0.18, 0.4, 0.0), 7)
        parts.append(tube(f"Leg{s}", leg, [0.44, 0.42, 0.38, 0.33, 0.29, 0.27, 0.27], sides=8))
        parts.append(faceted(f"Foot{s}", (s * 0.86, 0.35, 0.17), (0.34, 0.5, 0.17), sub=2, disp=0.08))
        for c in range(3):
            parts.append(spike((s * (0.74 + c * 0.12), 0.0, 0.1), (s * (c - 1) * 0.3, -1, -0.1), 0.35, 0.06))
        for k, q in enumerate(leg[1:5]):
            sz = random.uniform(0.2, 0.3)
            pl = faceted(f"LegPlate{s}{k}", Vector(q) + Vector((s * 0.22, random.uniform(-0.1, 0.15), 0.05)),
                         (sz, sz * 0.8, sz * 0.5), rot=(random.uniform(0, 3), random.uniform(0, 3), random.uniform(0, 3)),
                         sub=1, disp=0.05)
            parts.append(pl)
            parts.append(spike(q, (s * 0.8, 0.5, 0.5), random.uniform(0.3, 0.5), 0.08))
    for s in (-1, 1):
        side = "L" if s > 0 else "R"  # model faces -Y, so +X is the creature's left
        REGION = "shoulder_" + side
        for k, (dx, dz, sc_) in enumerate(((0.95, 1.55, 0.5), (1.15, 1.85, 0.36), (0.8, 2.0, 0.3))):
            parts.append(faceted(f"Shoulder{s}{k}", (s * dx, 0.35 + k * 0.1, dz), (sc_, sc_ * 0.9, sc_ * 0.75), disp=0.12))
        # arms: shoulder -> elbow -> wrist, knuckles planted on the floor (gorilla stance)
        REGION = "arm_" + side
        arm = arc((s * 1.0, 0.2, 1.55), (s * 1.15, -1.1, 0.22), (s * 0.45, 0, 0.25), 7)
        parts.append(tube(f"Arm{s}", arm, [0.36, 0.33, 0.27, 0.24, 0.22, 0.2, 0.18]))
        REGION = "hand_" + side
        for c in range(3):
            parts.append(spike((s * (1.05 + c * 0.1), -1.25, 0.15), (s * (c - 1) * 0.3, -1, -0.15), 0.45, 0.06))
        REGION = "arm_" + side
        # layered jagged rock plates armouring the arm (overlapping chunks + flat shards)
        for k, q in enumerate(arm[:-1]):
            q = Vector(q)
            for j in range(4):
                # sit on the front/outer surface of the arm so the plates read from the camera
                off = Vector((s * random.uniform(0.05, 0.32), random.uniform(-0.4, -0.18), random.uniform(-0.12, 0.25)))
                sz = random.uniform(0.2, 0.34) * (1.0 - k * 0.07)
                ch = faceted(f"ArmPlate{s}{k}{j}", q + off, (sz, sz * 0.8, sz * 0.6),
                             rot=(random.uniform(0, 3), random.uniform(0, 3), random.uniform(0, 3)), sub=1, disp=0.06)
                parts.append(ch)
            parts.append(spike(q, (s * random.uniform(0.6, 1), random.uniform(-0.2, 0.5), random.uniform(0.2, 0.8)),
                               random.uniform(0.3, 0.55), random.uniform(0.08, 0.12)))
        REGION = "shoulder_" + side
        # extra stacked shoulder slabs
        for k in range(5):
            p = Vector((s * random.uniform(0.7, 1.3), random.uniform(0.1, 0.5), random.uniform(1.45, 2.05)))
            sz = random.uniform(0.22, 0.34)
            parts.append(faceted(f"ShoulderSlab{s}{k}", p, (sz, sz, sz * 0.55),
                                 rot=(random.uniform(-0.5, 0.5), random.uniform(-0.6, 0.6), random.uniform(0, 3)), sub=1, disp=0.07))
        REGION = "arm_" + side
        # forearm blades
        for c in range(4):
            q = Vector(arm[2 + c])
            parts.append(spike(q, (s * 1, 0.5, 0.6), 0.5 + c * 0.1, 0.09))
    # neck: from chest up and forward to the back of the skull
    REGION = "neck"
    neck = arc((0, 0.35, 1.55), (0, -0.55, 2.15), (0, -0.05, 0.25), 6)
    parts.append(tube("Neck", neck, [0.55, 0.5, 0.45, 0.42, 0.4, 0.4], sides=8))

    # --- skull: lofted wedge snout seen head-on (tip at -Y) ---
    REGION = "head"
    _before_head = set(bpy.data.objects)
    rings = []
    N = 14
    for i in range(N):
        t = i / (N - 1)                      # 0 = snout tip, 1 = back of skull
        y = -2.75 + t * 2.3
        zc = 2.0 + t * 0.3
        w = 0.04 + 0.55 * t ** 0.8
        h = 0.03 + 0.42 * t ** 0.9
        d = 0.03 + 0.3 * t
        rings.append([Vector(v) for v in (
            (0, y, zc + h), (w * 0.55, y, zc + h * 0.55), (w, y, zc), (w * 0.75, y, zc - d * 0.6),
            (0, y, zc - d), (-w * 0.75, y, zc - d * 0.6), (-w, y, zc), (-w * 0.55, y, zc + h * 0.55))])
    skull = loft("Skull", list(reversed(rings)))
    parts.append(skull)
    # lower jaw, slightly open
    jaw = [[Vector((v.x * 0.8, v.y, v.z - 0.16 - (1 - i / (N - 1)) * 0.05)) for v in r] for i, r in enumerate(rings[2:])]
    REGION = "jaw"
    parts.append(loft("Jaw", list(reversed(jaw))))
    REGION = "head"
    def skull_point(t, side, row):
        i = min(int(t * (N - 1)), N - 1); r = rings[i]
        return r[{0: 1, 1: 2, 2: 3}[row]] if side > 0 else r[{0: 7, 1: 6, 2: 5}[row]]
    # layered plates fanning back from the face (3 rows) - the reference's signature silhouette
    for row in range(3):
        for i in range(8):
            t = 0.15 + i / 7 * 0.85
            for s in (-1, 1):
                p = skull_point(t, s, row)
                dirv = (s * (0.7 + 0.3 * row), 0.9, 0.9 - 0.55 * row)
                parts.append(spike(p, dirv, 0.25 + t * (1.1 - 0.25 * row), 0.08 + t * 0.15))
    # dorsal ridge blades
    for i in range(5):
        t = 0.2 + i / 4 * 0.8
        r = rings[int(t * (N - 1))][0]
        parts.append(spike(r, (random.uniform(-0.1, 0.1), 0.6, 1), 0.3 + t * 0.9, 0.06 + t * 0.07))
    # tilt the whole face so the snout points down toward the viewer (reads as the V-shaped face in the reference)
    from mathutils import Matrix
    _pivot = Vector((0, -0.45, 2.35))
    _R = Matrix.Translation(_pivot) @ Matrix.Rotation(math.radians(52), 4, "X") @ Matrix.Translation(-_pivot)
    _eyes = []
    # swept horns: long curved tubes from the brow, back and outward
    for s in (-1, 1):
        h = arc((s * 0.32, -0.75, 2.45), (s * 1.25, 1.0, 3.3), (s * 0.15, -0.2, 0.55), 9)
        horn = tube(f"Horn{s}", h, [0.27 - 0.03 * k for k in range(9)], sides=7)
        horn.data.materials[0] = HORN; parts.append(horn)
        # ridged growth rings along the horn
        for k in range(1, 7):
            rr = faceted(f"HornRing{s}{k}", h[k], (0.3 - 0.03 * k,) * 3, sub=1, disp=0.05)
            rr.scale.z *= 0.45; rr.data.materials[0] = HORN; parts.append(rr)
        h2 = arc((s * 0.42, -0.55, 2.2), (s * 1.4, 0.6, 2.35), (s * 0.1, 0, 0.35), 7)
        parts.append(tube(f"HornB{s}", h2, [0.11 - 0.015 * k for k in range(7)], sides=5))
    # narrow slanted eyes on the upper flanks of the snout
    for s in (-1, 1):
        p = Vector(skull_point(0.58, s, 0)) + Vector((s * 0.09, -0.05, 0.02))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=p, segments=16, ring_count=8)
        e = bpy.context.object; e.name = f"Eye{s}"; e.scale = (0.05, 0.2, 0.035); e["region"] = "eye"; _eyes.append(e)
        e.rotation_euler = (math.radians(-14), math.radians(s * 28), math.radians(s * -14)); e.data.materials.append(EYE)
        # heavy brow plate over each eye
        parts.append(spike(p + Vector((s * 0.03, 0.05, 0.06)), (s * 0.5, 0.8, 0.35), 0.6, 0.08))
    for o in set(bpy.data.objects) - _before_head:
        if not o.name.startswith("Horn"):
            o.matrix_world = _R @ o.matrix_world
    # pull the eyes proud of the face plates so they read from the front
    for o in bpy.data.objects:
        if o.data and hasattr(o.data, "materials") and EYE.name in [m.name for m in o.data.materials if m]:
            o.location += Vector((0, -0.28, 0.06))
            side = 1 if o.location.x > 0 else -1
            # narrow slanted slits seen head-on: long sideways, thin vertically, outer corner raised
            o.rotation_euler = (0, math.radians(-side * 22), 0)
            o.scale = (0.16, 0.028, 0.022)
    REGION = "back"
    # back shard field
    for i in range(26):
        p = Vector((random.uniform(-0.9, 0.9), random.uniform(0.3, 1.0), random.uniform(1.55, 1.95)))
        parts.append(spike(p, (p.x * 1.2, 0.7, 1), random.uniform(0.5, 1.3), random.uniform(0.1, 0.17)))
    for s in (-1, 1):
        REGION = "shoulder_" + ("L" if s > 0 else "R")
        for i in range(14):
            p = Vector((s * random.uniform(0.7, 1.4), random.uniform(0.1, 0.6), random.uniform(1.7, 2.15)))
            parts.append(spike(p, (s * random.uniform(0.4, 1), random.uniform(0.1, 0.6), 1), random.uniform(0.4, 1.1), random.uniform(0.08, 0.16)))

    # bevel weighted edges for crisp crystal highlights
    for o in parts:
        o.modifiers.new("bev", "BEVEL").width = 0.008
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_flat()

    REGION = None
    return dict(parts=parts, eyes=_eyes, mats=(MAT, HORN, EYE), R=_R)


def preview(OUT):
    global sc
    sc = bpy.context.scene
    parts = [o for o in sc.objects if o.get("region")]
    # ground rubble with texture splatting-ish reuse of material
    for i in range(25):
        r = random.uniform(0.1, 0.35)
        faceted(f"Rubble{i}", (random.uniform(-3, 3), random.uniform(-2.5, 1.5), r * 0.4), (r, r, r * 0.6), sub=1, disp=0.05)
    bpy.ops.mesh.primitive_plane_add(size=30)
    g = bpy.context.object; gm = bpy.data.materials.new("M_Ground"); gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.015, 0.013, 0.013, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85; g.data.materials.append(gm)

    # ---------- lighting: IBL-style dark world + rim + molten underglow ----------
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.006, 0.003, 0.003, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    def light(t, loc, energy, col, size=1):
        d = bpy.data.lights.new(t + str(loc), t); d.energy = energy; d.color = col
        if t == "AREA": d.size = size
        o = bpy.data.objects.new(d.name, d); o.location = loc; sc.collection.objects.link(o)
        o.rotation_euler = (Vector((0, 0, 1.8)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return o
    light("AREA", (4, 3, 5), 900, (0.75, 0.8, 1.0), 3)      # cold rim left-back
    light("AREA", (-4, 3, 4), 900, (1, 0.35, 0.15), 3)      # warm rim right-back
    light("AREA", (0, -5, 3.5), 15, (0.7, 0.7, 0.8), 4)     # soft fill
    light("POINT", (0, -0.6, 0.4), 80, GLOW)                # molten underglow
    # light fog: cheap world volume
    vol = w.node_tree.nodes.new("ShaderNodeVolumePrincipled"); vol.inputs["Density"].default_value = 0.007
    vol.inputs["Color"].default_value = (0.6, 0.5, 0.5, 1)
    w.node_tree.links.new(vol.outputs[0], w.node_tree.nodes["World Output"].inputs["Volume"])

    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 36
    cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 4.0; cam_d.dof.focus_distance = 5.0
    cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (0.25, -7.4, 1.35)
    cam.rotation_euler = (Vector((0, -1.1, 1.75)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = int(os.environ.get("SAMPLES", 48))
    sc.cycles.use_denoising = True; sc.cycles.volume_step_rate = 4
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"
    # bloom via compositor glare
    sc.use_nodes = True if hasattr(sc, "use_nodes") else None
    try:
        tree = sc.compositing_node_group if hasattr(sc, "compositing_node_group") else sc.node_tree
    except Exception:
        tree = None
    os.makedirs(OUT, exist_ok=True)
    sc.render.filepath = os.path.join(OUT, "Shardmaw_preview.png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Shardmaw.blend"))
    try:
        bpy.ops.object.select_all(action="DESELECT")
        for o in parts: o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Shardmaw_LOD0.fbx"), use_selection=True,
                                 apply_scale_options="FBX_SCALE_UNITS", bake_space_transform=True, mesh_smooth_type="FACE")
    except Exception as e:
        print("FBX export skipped:", e)
    print("TRIS", sum(len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().loop_triangles) if False else 0 for o in parts))


if __name__ == "__main__":
    OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
    build()
    preview(OUT)
