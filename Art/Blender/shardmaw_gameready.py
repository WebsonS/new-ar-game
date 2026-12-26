"""Shardmaw -> game-ready animated boss (single skinned mesh, baked PBR maps, Souls-style clips, Unity FBX).

Run (headless bpy or Blender):
    python shardmaw_gameready.py -- [--skip-bake] [--qa] [--renders DIR] [--samples N]
    blender -b -P shardmaw_gameready.py -- ...

Pipeline
  1. shardmaw.build()                         procedural model (~200 tagged parts)
  2. apply modifiers, region weights           every part is skinned by its tagged region; tubes (torso/neck/arms) get
                                               smooth per-vertex falloff at joints, armour shards/spikes are rigid
  3. join -> one mesh, scale to ~2.6 m         tri budget <= 35k (decimate only if exceeded)
  4. smart UV + Cycles bakes (2048)            BaseColor, Normal (tangent, from the bump/turbulence detail), Roughness,
                                               MetallicSmoothness (A = 1-roughness, Unity URP), Emission (+ tintable
                                               EmissionMask), AO/cavity
  5. armature + IK-authored, FK-baked clips    exact clip names/lengths from README_timings.json, 30 fps, in place
  6. Unity FBX (-Z fwd / Y up, scale 1)        boss faces +Z, root node identity, one take per clip (NLA strips)
  7. Cycles previews of the rigged, baked asset
"""
import bpy, bmesh, math, os, sys, json, random, time
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shardmaw  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default=None):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
ASSET_DIR = os.path.join(REPO, "Assets", "_Project", "Art", "Shardmaw")
RENDER_DIR = arg("--renders", "/mnt/project-files/renders")
SKIP_BAKE = "--skip-bake" in ARGS
QA = "--qa" in ARGS
SAMPLES = int(arg("--samples", "32"))
TEX = int(arg("--tex", "2048"))
FPS = 30
TARGET_HEIGHT = 2.6       # metres, standing (hunched) incl. crown
TRI_BUDGET = 35000
GLOW = (1.0, 0.09, 0.02)  # E-rank red
os.makedirs(ASSET_DIR, exist_ok=True); os.makedirs(RENDER_DIR, exist_ok=True)
T0 = time.time()
def log(*a): print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)

# =====================================================================================================
# 1. model
# =====================================================================================================
built = shardmaw.build(glow=GLOW)
R = built["R"]
sc = bpy.context.scene
parts = [o for o in sc.objects if o.type == "MESH" and o.get("region")]
log("parts", len(parts))

# key landmark points in model units (before scaling) - shared with the rig
def arc(p0, p1, bulge, n):
    p0, p1, b = Vector(p0), Vector(p1), Vector(bulge)
    return [p0.lerp(p1, i / (n - 1)) + b * math.sin(math.pi * i / (n - 1)) for i in range(n)]
def arc_at(p0, p1, bulge, t):
    p0, p1, b = Vector(p0), Vector(p1), Vector(bulge)
    return p0.lerp(p1, t) + b * math.sin(math.pi * t)

BONES = {}  # name -> (head, tail, parent) in model units
def bone(name, h, t, parent):
    BONES[name] = (Vector(h), Vector(t), parent)
bone("root", (0, 0, 0), (0, 0.0, 0.5), None)
bone("hips", (0, 0.7, 0.8), (0, 0.6, 1.2), "root")
bone("spine", (0, 0.6, 1.2), (0, 0.45, 1.5), "hips")
bone("chest", (0, 0.45, 1.5), (0, 0.3, 1.78), "spine")
neck_pts = arc((0, 0.35, 1.55), (0, -0.55, 2.15), (0, -0.05, 0.25), 6)
bone("neck1", (0, 0.3, 1.78), neck_pts[3], "chest")
head_base = R @ Vector((0, -0.45, 2.3))
bone("neck2", neck_pts[3], head_base, "neck1")
snout = R @ Vector((0, -2.6, 2.05))
bone("head", head_base, head_base.lerp(snout, 0.55), "neck2")
jaw_hinge = R @ Vector((0, -0.5, 1.95))
jaw_tip = R @ Vector((0, -2.3, 1.9))
bone("jaw", jaw_hinge, jaw_hinge.lerp(jaw_tip, 0.6), "head")
for s, side in ((1, "L"), (-1, "R")):
    sh = Vector((s * 1.0, 0.2, 1.55)); wr_end = Vector((s * 1.15, -1.1, 0.22)); bul = Vector((s * 0.45, 0, 0.25))
    elbow = arc_at(sh, wr_end, bul, 0.5); wrist = arc_at(sh, wr_end, bul, 5 / 6)
    bone("clavicle_" + side, (s * 0.3, 0.38, 1.72), sh, "chest")
    bone("upperarm_" + side, sh, elbow, "clavicle_" + side)
    bone("forearm_" + side, elbow, wrist, "upperarm_" + side)
    bone("hand_" + side, wrist, (s * 1.13, -1.32, 0.12), "forearm_" + side)
    # helper (non-deform) bones used only to author the clips; their effect is baked into the FK curves on export
    bone("IK_hand_" + side, wrist, wrist + Vector((0, -0.3, 0)), "root")
    bone("IK_pole_" + side, elbow + Vector((s * 1.2, 0.6, 0.3)), elbow + Vector((s * 1.2, 0.6, 0.6)), "root")
DEFORM = [b for b in BONES if not b.startswith("IK_")]

REGION_BONES = {
    "torso": (["hips", "spine", "chest"], "vertex"),
    "neck": (["chest", "neck1", "neck2", "head"], "vertex"),
    "head": (["head"], "rigid"), "eye": (["head"], "rigid"), "jaw": (["jaw"], "rigid"),
    "back": (["spine", "chest"], "piece"),
    "chestplate": (["hips", "spine", "chest"], "piece"),
}
for side in "LR":
    REGION_BONES["shoulder_" + side] = (["chest", "clavicle_" + side, "upperarm_" + side], "piece")
    REGION_BONES["arm_" + side] = (["clavicle_" + side, "upperarm_" + side, "forearm_" + side, "hand_" + side], "vertex")
    REGION_BONES["armplate_" + side] = (["upperarm_" + side, "forearm_" + side, "hand_" + side], "piece")
    REGION_BONES["hand_" + side] = (["hand_" + side], "rigid")
    REGION_BONES["leg_" + side] = (["root", "hips"], "leg")

def seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (a + ab * t - p).length

def weights_at(p, bones, power=6.0):
    ws = []
    for b in bones:
        h, t, _ = BONES[b]
        d = max(seg_dist(p, h, t), 1e-4)
        ws.append(1.0 / d ** power)
    tot = sum(ws); ws = [w / tot for w in ws]
    pairs = sorted(zip(bones, ws), key=lambda x: -x[1])[:3]
    pairs = [(b, w) for b, w in pairs if w > 0.03]
    tot = sum(w for _, w in pairs)
    return [(b, w / tot) for b, w in pairs]

# =====================================================================================================
# 2. bake modifiers, assign region weights + vertex colour mask
# =====================================================================================================
dg = bpy.context.evaluated_depsgraph_get()
rng = random.Random(3)
for o in parts:
    region = o["region"]
    if region.startswith("arm_") and o.name not in ("Arm1", "Arm-1"):
        region = "armplate_" + region[-1]
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.transform(o.matrix_world)
    old = o.data; o.modifiers.clear(); o.data = me; o.matrix_world = Matrix.Identity(4)
    bpy.data.meshes.remove(old) if old.users == 0 else None
    bones, mode = REGION_BONES[region]
    vg = {b: o.vertex_groups.new(name=b) for b in bones}
    if mode == "leg":
        # feet stay planted (root), thighs ride the hips; smooth blend over the shin
        for v in me.vertices:
            w = max(0.0, min(1.0, (0.8 - v.co.z) / 0.55)); w = w * w * (3 - 2 * w)
            if w > 0.001: vg["root"].add([v.index], w, "REPLACE")
            if w < 0.999: vg["hips"].add([v.index], 1 - w, "REPLACE")
    elif mode == "vertex":
        for v in me.vertices:
            for b, w in weights_at(v.co, bones, 6.0):
                vg[b].add([v.index], w, "REPLACE")
    else:
        c = sum((v.co for v in me.vertices), Vector()) / max(len(me.vertices), 1)
        if mode == "piece":
            # a shard follows the bone it is mounted on; base of the piece (closest vertex to the bones) decides
            ws = weights_at(c, bones, 10.0)
        else:
            ws = [(bones[0], 1.0)]
        idx = [v.index for v in me.vertices]
        for b, w in ws:
            vg[b].add(idx, w, "REPLACE")
    # vertex colour mask (RGBA): R = per-shard random (pulse phase), G = 0..1 height, B = eye mask, A = 1
    col = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
    r = rng.random(); is_eye = 1.0 if region == "eye" else 0.0
    for i, v in enumerate(me.vertices):
        col.data[i].color = (r, max(0.0, min(1.0, v.co.z / 3.7)), is_eye, 1.0)
    for p in me.polygons:
        p.use_smooth = False

# =====================================================================================================
# 3. join, scale, tri budget
# =====================================================================================================
bpy.ops.object.select_all(action="DESELECT")
for o in parts: o.select_set(True)
body = [o for o in parts if o.name == "Torso"][0]
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
mesh_ob = bpy.context.object; mesh_ob.name = "Shardmaw_Mesh"; mesh_ob.data.name = "Shardmaw_Mesh"
zs = [v.co.z for v in mesh_ob.data.vertices]
zmin = min(zs)   # ground the lowest point (claws / feet) at z = 0
S = TARGET_HEIGHT / (max(zs) - zmin)
mesh_ob.data.transform(Matrix.Scale(S, 4) @ Matrix.Translation((0, 0, -zmin)))
for k, (h, t, p) in list(BONES.items()):
    BONES[k] = ((h - Vector((0, 0, zmin))) * S if k != "root" else h * S, (t - Vector((0, 0, zmin))) * S if k != "root" else t * S, p)
log(f"zmin {zmin:.3f}")
bm = bmesh.new(); bm.from_mesh(mesh_ob.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
bm.to_mesh(mesh_ob.data); bm.free()
mesh_ob.data.update()
def tri_count(me):
    me.calc_loop_triangles(); return len(me.loop_triangles)
tris = tri_count(mesh_ob.data)
if tris > TRI_BUDGET:
    d = mesh_ob.modifiers.new("dec", "DECIMATE"); d.ratio = TRI_BUDGET / tris * 0.98
    bpy.ops.object.modifier_apply(modifier="dec"); tris = tri_count(mesh_ob.data)
log(f"scale {S:.3f}  tris {tris}  verts {len(mesh_ob.data.vertices)}")
for o in list(sc.objects):
    if o.type == "MESH" and o != mesh_ob:
        bpy.data.objects.remove(o)

# blend shape: eyes narrow to a hairline slit (anger / tell before attacks)
eye_mask = mesh_ob.data.color_attributes["Col"]
mesh_ob.shape_key_add(name="Basis")
sk = mesh_ob.shape_key_add(name="EyesNarrow")
eye_vs = [v.index for v in mesh_ob.data.vertices if eye_mask.data[v.index].color[2] > 0.5]
for s in (-1, 1):
    side = [i for i in eye_vs if mesh_ob.data.vertices[i].co.x * s > 0]
    if not side: continue
    c = sum((mesh_ob.data.vertices[i].co for i in side), Vector()) / len(side)
    for i in side:
        co = mesh_ob.data.vertices[i].co
        sk.data[i].co = Vector((c.x + (co.x - c.x) * 1.08, co.y, c.z + (co.z - c.z) * 0.35))
log("eye verts", len(eye_vs))

# =====================================================================================================
# 4. UVs + bakes
# =====================================================================================================
MAT, HORN, EYE = built["mats"]

def retune_obsidian(m, horn=False):
    """Game-bake version of the procedural obsidian: object-space scale compensated for S, readable albedo
    (pure black reads as a hole on a phone), cavity from pointiness instead of AO (AO is baked separately),
    texture-splat between glassy obsidian and matte basalt via a turbulence mask."""
    nt = m.node_tree; N = nt.nodes; L = nt.links
    tc = [n for n in N if n.bl_idname == "ShaderNodeTexCoord"][0]
    scl = N.new("ShaderNodeVectorMath"); scl.operation = "SCALE"; scl.inputs[3].default_value = 1.0 / S
    for l in list(L):
        if l.from_node == tc and l.from_socket.name == "Object":
            to = l.to_socket; L.remove(l); L.new(scl.outputs[0], to)
    L.new(tc.outputs["Object"], scl.inputs[0])
    bsdf = N["Principled BSDF"]
    for n in N:
        if n.bl_idname == "ShaderNodeAmbientOcclusion":
            # replace AO multiply by a pointiness cavity mask
            for l in list(L):
                if l.from_node == n:
                    to = l.to_socket; L.remove(l)
                    geo = [g for g in N if g.bl_idname == "ShaderNodeNewGeometry"][0]
                    cav = N.new("ShaderNodeMapRange"); cav.inputs[1].default_value = 0.44; cav.inputs[2].default_value = 0.52
                    cav.inputs[3].default_value = 0.35; cav.inputs[4].default_value = 1.0
                    L.new(geo.outputs["Pointiness"], cav.inputs[0]); L.new(cav.outputs[0], to)
        if n.bl_idname == "ShaderNodeMix" and n.data_type == "RGBA" and n.blend_type == "MIX":
            # splat: glassy obsidian <-> grey basalt, edges worn lighter (edge wear)
            splat = N.new("ShaderNodeTexNoise"); splat.inputs["Scale"].default_value = 2.2
            splat.inputs["Detail"].default_value = 6
            L.new(scl.outputs[0], splat.inputs["Vector"])
            sr = N.new("ShaderNodeMapRange"); sr.inputs[1].default_value = 0.45; sr.inputs[2].default_value = 0.6
            L.new(splat.outputs["Fac"], sr.inputs[0])
            lo = N.new("ShaderNodeMix"); lo.data_type = "RGBA"
            lo.inputs[6].default_value = (0.018, 0.017, 0.02, 1); lo.inputs[7].default_value = (0.05, 0.045, 0.044, 1)
            L.new(sr.outputs[0], lo.inputs[0]); L.new(lo.outputs[2], n.inputs[6])
            n.inputs[7].default_value = (0.16, 0.15, 0.155, 1) if not horn else (0.2, 0.18, 0.17, 1)
        if n.bl_idname == "ShaderNodeMath" and n.operation == "MULTIPLY" and n.inputs[1].default_value == 9:
            n.inputs[1].default_value = 1.0  # emission mask 0..1 (HDR intensity applied in engine)
        if n.bl_idname == "ShaderNodeVectorMath" and n.operation == "SCALE" and abs(n.inputs[3].default_value - 0.08) < 1e-4:
            n.inputs[3].default_value = 0.14  # more jagged, turbulent veins
        if n.bl_idname == "ShaderNodeTexVoronoi" and n.feature == "DISTANCE_TO_EDGE":
            n.inputs["Scale"].default_value = 4.2
        if n.bl_idname == "ShaderNodeMapRange" and abs(n.inputs[2].default_value - 0.018) < 1e-4:
            n.inputs[2].default_value = 0.016  # vein width veins so they survive 2k texel density + mips
        if n.bl_idname == "ShaderNodeMapRange" and abs(n.inputs[1].default_value - 0.55) < 1e-4:
            n.inputs[1].default_value = 0.44; n.inputs[2].default_value = 0.6  # sparse vein clusters
    bsdf.inputs["Emission Color"].default_value = (*GLOW, 1)

retune_obsidian(MAT); retune_obsidian(HORN, horn=True)
EYE.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.0
EYE.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.12, 0.02, 1)
EYE.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1.0, 0.25, 0.05, 1)

bpy.ops.object.select_all(action="DESELECT"); mesh_ob.select_set(True); bpy.context.view_layer.objects.active = mesh_ob
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015, area_weight=0.0, scale_to_bounds=False)
bpy.ops.object.mode_set(mode="OBJECT")
log("uv done")

MAPS = {
    "BaseColor": ("sRGB", (0.02, 0.02, 0.02, 1)), "Normal": ("Non-Color", (0.5, 0.5, 1, 1)),
    "Roughness": ("Non-Color", (0.5, 0.5, 0.5, 1)), "Emission": ("sRGB", (0, 0, 0, 1)),
    "EmissionMask": ("Non-Color", (0, 0, 0, 1)), "AO": ("Non-Color", (1, 1, 1, 1)),
}
def png(name): return os.path.join(ASSET_DIR, f"Shardmaw_{name}.png")

images = {}
if not SKIP_BAKE or not all(os.path.exists(png(k)) for k in MAPS):
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.render.bake.margin = 6; sc.render.bake.use_clear = True
    mats = [m for m in mesh_ob.data.materials]
    def bake(name, btype, samples, **kw):
        cs, fill = MAPS[name]
        img = bpy.data.images.new("Shardmaw_" + name, TEX, TEX, alpha=False)
        img.colorspace_settings.name = cs; img.generated_color = fill
        for m in mats:
            n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = img; n.name = "BAKE"
            m.node_tree.nodes.active = n
        sc.cycles.samples = samples
        t = time.time(); bpy.ops.object.bake(type=btype, **kw)
        for m in mats:
            m.node_tree.nodes.remove(m.node_tree.nodes["BAKE"])
        img.filepath_raw = png(name); img.file_format = "PNG"; img.save()
        log(f"baked {name} ({time.time() - t:.0f}s)")
        return img
    images["BaseColor"] = bake("BaseColor", "DIFFUSE", 4, pass_filter={"COLOR"})
    images["Roughness"] = bake("Roughness", "ROUGHNESS", 4)
    images["Normal"] = bake("Normal", "NORMAL", 4, normal_space="TANGENT")
    images["Emission"] = bake("Emission", "EMIT", 4)
    # tintable mask: same bake with white glow, so gameplay can recolour per gate rank (red / blue / gold)
    for m in (MAT, HORN):
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, 1, 1, 1)
    eb = EYE.node_tree.nodes["Principled BSDF"]; eb.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    images["EmissionMask"] = bake("EmissionMask", "EMIT", 4)
    for m in (MAT, HORN):
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*GLOW, 1)
    sc.world = sc.world or bpy.data.worlds.new("W")
    images["AO"] = bake("AO", "AO", 24)
    # Unity URP: MetallicSmoothness (R = metallic 0, A = smoothness), AO baked into G as well for packed shaders
    rough = np.empty(TEX * TEX * 4, np.float32); images["Roughness"].pixels.foreach_get(rough)
    ao = np.empty(TEX * TEX * 4, np.float32); images["AO"].pixels.foreach_get(ao)
    rough = rough.reshape(TEX, TEX, 4); ao = ao.reshape(TEX, TEX, 4)
    ms = np.zeros_like(rough); ms[..., 0] = 0.0; ms[..., 1] = ao[..., 0]; ms[..., 2] = 0.0
    ms[..., 3] = 1.0 - rough[..., 0]
    msi = bpy.data.images.new("Shardmaw_MetallicSmoothness", TEX, TEX, alpha=True)
    msi.colorspace_settings.name = "Non-Color"; msi.pixels.foreach_set(ms.ravel())
    msi.alpha_mode = "STRAIGHT"
    msi.filepath_raw = png("MetallicSmoothness"); msi.file_format = "PNG"; msi.save()
else:
    for k in MAPS:
        images[k] = bpy.data.images.load(png(k)); images[k].colorspace_settings.name = MAPS[k][0]
    log("reused baked maps")

# final single game material (what the FBX references and what the previews render)
gm = bpy.data.materials.new("M_Shardmaw"); gm.use_nodes = True
N = gm.node_tree.nodes; Lk = gm.node_tree.links
bs = N["Principled BSDF"]
def tex(k, loc):
    n = N.new("ShaderNodeTexImage"); n.image = images[k]; n.location = loc; return n
bc = tex("BaseColor", (-600, 300)); ro = tex("Roughness", (-600, 0)); nm = tex("Normal", (-600, -300))
em = tex("Emission", (-600, -600)); aot = tex("AO", (-900, 300))
mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 0.85
Lk.new(bc.outputs[0], mul.inputs[6]); Lk.new(aot.outputs[0], mul.inputs[7]); Lk.new(mul.outputs[2], bs.inputs["Base Color"])
Lk.new(ro.outputs[0], bs.inputs["Roughness"])
nmap = N.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
Lk.new(nm.outputs[0], nmap.inputs["Color"]); Lk.new(nmap.outputs[0], bs.inputs["Normal"])
Lk.new(em.outputs[0], bs.inputs["Emission Color"])
# eyes burn hotter than the veins: vertex-colour B (eye mask) boosts emission (same trick works in a Unity shader graph)
vc = N.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
sep = N.new("ShaderNodeSeparateColor"); Lk.new(vc.outputs["Color"], sep.inputs[0])
eb_ = N.new("ShaderNodeMath"); eb_.operation = "MULTIPLY_ADD"; eb_.inputs[1].default_value = 40.0; eb_.inputs[2].default_value = 9.0
Lk.new(sep.outputs[2], eb_.inputs[0]); Lk.new(eb_.outputs[0], bs.inputs["Emission Strength"])
bs.inputs["Specular IOR Level"].default_value = 0.65
bs.inputs["Anisotropic"].default_value = 0.3            # brushed glassy streaks along facets
bs.inputs["Coat Weight"].default_value = 0.3; bs.inputs["Coat Roughness"].default_value = 0.08
# SSS: molten core bleeding under the shell along the veins
bs.inputs["Subsurface Weight"].default_value = 0.0
Lk.new(em.outputs[0], bs.inputs["Subsurface Weight"])
bs.inputs["Subsurface Radius"].default_value = (1.0, 0.2, 0.1); bs.inputs["Subsurface Scale"].default_value = 0.05
mesh_ob.data.materials.clear(); mesh_ob.data.materials.append(gm)
for p in mesh_ob.data.polygons: p.material_index = 0

# =====================================================================================================
# 5. armature
# =====================================================================================================
arm_data = bpy.data.armatures.new("Shardmaw_Rig")
arm_ob = bpy.data.objects.new("Shardmaw", arm_data); sc.collection.objects.link(arm_ob)
bpy.ops.object.select_all(action="DESELECT"); arm_ob.select_set(True); bpy.context.view_layer.objects.active = arm_ob
bpy.ops.object.mode_set(mode="EDIT")
for name, (h, t, p) in BONES.items():
    eb = arm_data.edit_bones.new(name); eb.head = h; eb.tail = t
    eb.roll = 0.0
    if p: eb.parent = arm_data.edit_bones[p]
    eb.use_deform = not name.startswith("IK_")
bpy.ops.object.mode_set(mode="OBJECT")
mesh_ob.parent = arm_ob
am = mesh_ob.modifiers.new("Armature", "ARMATURE"); am.object = arm_ob
am.use_deform_preserve_volume = True   # dual-quaternion skinning in Blender previews (Unity: linear, see README)
for pb in arm_ob.pose.bones:
    pb.rotation_mode = "QUATERNION"
# IK chains (upperarm + forearm) driven by helper bones; baked to FK on export
for side in "LR":
    c = arm_ob.pose.bones["forearm_" + side].constraints.new("IK")
    c.target = arm_ob; c.subtarget = "IK_hand_" + side
    c.pole_target = arm_ob; c.pole_subtarget = "IK_pole_" + side; c.chain_count = 2
    # find the pole angle that reproduces the rest pose exactly
    best = None
    rest_elbow = arm_ob.data.bones["forearm_" + side].head_local.copy()
    for a in range(-180, 181, 2):
        c.pole_angle = math.radians(a); bpy.context.view_layer.update()
        err = (arm_ob.pose.bones["forearm_" + side].head - rest_elbow).length
        if best is None or err < best[0]: best = (err, a)
    for a10 in range(best[1] * 10 - 25, best[1] * 10 + 26):
        c.pole_angle = math.radians(a10 / 10); bpy.context.view_layer.update()
        err = (arm_ob.pose.bones["forearm_" + side].head - rest_elbow).length
        if err < best[0]: best = (err, a10 / 10)
    c.pole_angle = math.radians(best[1])
    log(f"IK {side}: pole {best[1]:.1f} deg, rest error {best[0]*1000:.1f} mm")

# =====================================================================================================
# 6. animation authoring
#    pose = {bone: (rx, ry, rz) degrees about the *armature rest* axes (FK: carried by parents),
#            "hips_loc": metres, "ik_L"/"ik_R": wrist offset from rest (metres, armature space),
#            "pole_L"/"pole_R": pole offset}
#    Armature space: creature faces -Y. +X = creature's left. rx>0 pitches forward/down (head bows), rx<0 rears up.
#    rz>0 turns toward its right-front for left-facing yaw... (see mirror()).
# =====================================================================================================
REST_Q = {pb.name: pb.bone.matrix_local.to_quaternion() for pb in arm_ob.pose.bones}
REST_M3 = {pb.name: pb.bone.matrix_local.to_3x3() for pb in arm_ob.pose.bones}

def mirror(pose):
    out = {}
    for k, v in pose.items():
        if k.endswith("_L"): k2 = k[:-2] + "_R"
        elif k.endswith("_R"): k2 = k[:-2] + "_L"
        else: k2 = k
        if k.startswith(("ik_", "pole_")) or k == "hips_loc":
            out[k2] = (-v[0], v[1], v[2])
        else:
            out[k2] = (v[0], -v[1], -v[2])
    return out

def m(*a):  # metres helper from model units
    return tuple(x * S for x in a)

def apply_pose(pose):
    for pb in arm_ob.pose.bones:
        pb.rotation_quaternion = Quaternion(); pb.location = Vector()
    for k, v in pose.items():
        if k == "hips_loc":
            arm_ob.pose.bones["hips"].location = REST_M3["hips"].inverted() @ Vector(v)
        elif k.startswith("ik_"):
            b = "IK_hand_" + k[-1]; arm_ob.pose.bones[b].location = REST_M3[b].inverted() @ Vector(v)
        elif k.startswith("pole_"):
            b = "IK_pole_" + k[-1]; arm_ob.pose.bones[b].location = REST_M3[b].inverted() @ Vector(v)
        else:
            qa = Euler([math.radians(x) for x in v], "XYZ").to_quaternion()
            B = REST_Q[k]
            arm_ob.pose.bones[k].rotation_quaternion = B.inverted() @ qa @ B

ACTIONS = {}
def make_action(name, length, keys, loop=False):
    """keys: list of (time_s, pose_dict[, ease]) ease in {None,'in','out','linear'} applies to the segment after."""
    frames_total = int(round(length * FPS))
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm_ob.animation_data_create(); arm_ob.animation_data.action = act
    if loop:
        assert keys[-1][0] == length
    eases = {}
    for key in keys:
        t, pose = key[0], key[1]
        f = int(round(t * FPS))
        apply_pose(pose)
        for pb in arm_ob.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
            if pb.name == "hips" or pb.name.startswith("IK_"):
                pb.keyframe_insert("location", frame=f, group=pb.name)
        if len(key) > 2 and key[2]: eases[f] = key[2]
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "BEZIER"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
                        e = eases.get(int(round(kp.co.x)))
                        if e == "in":   # accelerate into the impact
                            kp.interpolation = "CUBIC"; kp.easing = "EASE_IN"
                        elif e == "out":
                            kp.interpolation = "CUBIC"; kp.easing = "EASE_OUT"
                        elif e == "linear":
                            kp.interpolation = "LINEAR"
                    if loop:
                        fc.modifiers.new("CYCLES")
                    fc.update()
    act.use_frame_range = True; act.frame_range = (0, frames_total)
    arm_ob.animation_data.action = None
    ACTIONS[name] = (act, length)
    return act

Z = {}
# ---------- reusable body poses ----------
def P(**kw):
    d = {}
    for k, v in kw.items():
        d[k] = v
    return d

# ---- Idle 2.0 loop: deep breath, shoulders heave, slow head sway; knuckles stay planted (IK) ----
inhale = P(hips_loc=m(0, 0.02, 0.05), spine=(-3, 0, 0), chest=(-4, 0, 0), clavicle_L=(0, 0, -4), clavicle_R=(0, 0, 4),
           neck1=(2, 0, 2), neck2=(1, 0, 2), head=(1, 3, 4), jaw=(3, 0, 0))
exhale = P(hips_loc=m(0, -0.02, -0.04), spine=(2, 0, 0), chest=(3, 0, 0), clavicle_L=(0, 0, 3), clavicle_R=(0, 0, -3),
           neck1=(-1, 0, -2), neck2=(-2, 0, -2), head=(-1, -3, -4), jaw=(0, 0, 0))
make_action("Idle", 2.0, [(0, exhale), (0.9, inhale), (1.15, inhale), (2.0, exhale)], loop=True)

# ---- Stalk 1.6 loop: heavy knuckle-walk in place. Right hand lifts & plants, then left; body rolls onto the planted arm
def stalk_pose(phase_side, lift):
    lead = "R" if phase_side == "R" else "L"; s = -1 if lead == "R" else 1
    p = P(hips_loc=m(s * -0.06, 0, -0.06 + 0.1 * lift), hips=(0, s * -3, s * 4), spine=(2, s * 2, s * -3),
          chest=(4, s * 3, s * -5), neck1=(-3, 0, s * 3), neck2=(-3, 0, s * 2), head=(2, s * -3, s * 2))
    p["ik_" + lead] = m(s * 0.05, -0.35 * lift + 0.1, 0.55 * lift)
    p["ik_" + ("L" if lead == "R" else "R")] = m(0, 0.15 * lift, 0)
    p["hand_" + lead] = (-25 * lift, 0, 0)
    return p
make_action("Stalk", 1.6, [
    (0.0, stalk_pose("R", 0.0)), (0.3, stalk_pose("R", 1.0)), (0.6, stalk_pose("R", 0.05), "in"),
    (0.8, stalk_pose("L", 0.0)), (1.1, stalk_pose("L", 1.0)), (1.4, stalk_pose("L", 0.05), "in"),
    (1.6, stalk_pose("R", 0.0))], loop=True)

# ---- Roar 2.5: gather low, rear up, jaw wide, violent head shake, settle ----
crouch = P(hips_loc=m(0, 0.1, -0.12), spine=(4, 0, 0), chest=(5, 0, 0), neck1=(5, 0, 0), neck2=(4, 0, 0),
           head=(5, 0, 0), clavicle_L=(0, 0, 6), clavicle_R=(0, 0, -6))
rear = P(hips_loc=m(0, 0.18, 0.2), hips=(-4, 0, 0), spine=(-7, 0, 0), chest=(-8, 0, 0), neck1=(-9, 0, 0),
         neck2=(-7, 0, 0), head=(-12, 0, 0), jaw=(38, 0, 0), clavicle_L=(0, 0, -12), clavicle_R=(0, 0, 12),
         ik_L=m(0.25, 0.25, 0.75), ik_R=m(-0.25, 0.25, 0.75), hand_L=(-30, 0, 0), hand_R=(-30, 0, 0))
def shake(a):
    p = dict(rear); p["head"] = (-12, a * 0.5, a); p["neck2"] = (-7, 0, a * 0.6); return p
make_action("Roar", 2.5, [
    (0.0, {}), (0.45, crouch), (0.7, crouch, "out"), (1.0, rear), (1.2, shake(16)), (1.38, shake(-16)),
    (1.55, shake(12)), (1.7, shake(-10)), (1.85, shake(4)), (2.1, dict(rear, jaw=(10, 0, 0))), (2.5, {})])

# ---- SwipeR 1.8: wind-up 0-0.9 (arm high & back, torso coils), hit 0.9-1.1 (wide horizontal sweep), recover ----
swipe_wind = P(hips_loc=m(0.05, 0.12, 0.05), hips=(0, 0, -4), spine=(-4, 0, -5), chest=(-6, 4, -8),
               clavicle_R=(0, -10, 8), ik_R=m(-0.55, 0.95, 1.55), pole_R=m(-0.4, 0.6, 1.2), hand_R=(-40, 0, 20),
               neck1=(0, 0, 6), neck2=(0, 0, 4), head=(4, 0, 8), jaw=(6, 0, 0), ik_L=m(0.05, -0.05, 0))
swipe_hold = dict(swipe_wind, chest=(-7, 5, -10), ik_R=m(-0.6, 1.0, 1.65))
swipe_mid = P(hips_loc=m(0, -0.05, -0.02), hips=(0, 0, 2), spine=(3, 0, 3), chest=(6, -2, 5), clavicle_R=(0, 0, -10),
              ik_R=m(0.6, -0.55, 0.85), pole_R=m(-0.3, 0.2, 0.9), hand_R=(-10, 0, -30), head=(6, 0, -4), jaw=(14, 0, 0))
swipe_hit = P(hips_loc=m(-0.05, -0.12, -0.06), hips=(0, 0, 5), spine=(6, 0, 6), chest=(10, -6, 12),
              clavicle_R=(0, 6, -18), ik_R=m(1.85, -0.1, 0.75), pole_R=m(0.3, 0.6, 1.0), hand_R=(10, 0, -40),
              neck1=(2, 0, -8), head=(8, 0, -10), jaw=(10, 0, 0), ik_L=m(0.1, 0.05, 0))
swipe_follow = dict(swipe_hit, chest=(12, -8, 15), ik_R=m(2.0, 0.2, 0.55), hips=(0, 0, 6))
SWR = [(0.0, {}), (0.35, dict(swipe_wind, ik_R=m(-0.3, 0.5, 0.9), chest=(-3, 2, -4))), (0.75, swipe_wind),
       (0.9, swipe_hold, "in"), (1.0, swipe_mid), (1.1, swipe_hit), (1.3, swipe_follow), (1.8, {})]
make_action("SwipeR", 1.8, SWR)
make_action("SwipeL", 1.8, [(k[0], mirror(k[1])) + tuple(k[2:]) for k in SWR])

# ---- Combo3 3.4: L hit 0.75-0.9, R hit 1.3-1.45, delayed overhead (raise + HOLD 1.45-2.3), smash 2.3-2.5 ----
mL = lambda p: mirror(p)
over_raise = P(hips_loc=m(0, 0.25, 0.3), hips=(-5, 0, 0), spine=(-7, 0, 0), chest=(-9, 0, 0), neck1=(-4, 0, 0),
               neck2=(-2, 0, 0), head=(-1, 0, 0), jaw=(20, 0, 0), clavicle_L=(0, 0, -14), clavicle_R=(0, 0, 14),
               ik_L=m(0.35, 0.9, 2.6), ik_R=m(-0.35, 0.9, 2.6), pole_L=m(0.9, 0.5, 1.6), pole_R=m(-0.9, 0.5, 1.6),
               hand_L=(-60, 0, 0), hand_R=(-60, 0, 0))
over_hold = dict(over_raise, hips_loc=m(0, 0.3, 0.34), chest=(-11, 0, 0), ik_L=m(0.4, 1.0, 2.75),
                 ik_R=m(-0.4, 1.0, 2.75), jaw=(28, 0, 0))
smash = P(hips_loc=m(0, -0.25, -0.3), hips=(6, 0, 0), spine=(7, 0, 0), chest=(9, 0, 0), neck1=(3, 0, 0),
          neck2=(2, 0, 0), head=(6, 0, 0), jaw=(4, 0, 0), clavicle_L=(0, 0, 8), clavicle_R=(0, 0, -8),
          ik_L=m(-0.35, -0.75, -0.05), ik_R=m(0.35, -0.75, -0.05), pole_L=m(0.4, 0.3, 0.6), pole_R=m(-0.4, 0.3, 0.6),
          hand_L=(20, 0, 0), hand_R=(20, 0, 0))
smash_settle = dict(smash, hips_loc=m(0, -0.2, -0.24), chest=(8, 0, 0), head=(9, 0, 0))
swl_wind, swl_hit, swl_follow = mL(swipe_wind), mL(swipe_hit), mL(swipe_follow)
make_action("Combo3", 3.4, [
    (0.0, {}), (0.55, swl_wind), (0.75, dict(swl_wind, ik_L=m(0.65, 1.05, 1.7)), "in"),
    (0.82, mL(swipe_mid)), (0.9, swl_hit), (1.0, swl_follow),
    (1.15, dict(swipe_wind, ik_R=m(-0.5, 0.8, 1.4))), (1.3, swipe_hold, "in"), (1.38, swipe_mid), (1.45, swipe_hit),
    (1.75, over_raise), (2.15, over_hold), (2.3, dict(over_hold, ik_L=m(0.45, 1.05, 2.85), ik_R=m(-0.45, 1.05, 2.85)), "in"),
    (2.5, smash), (2.75, smash_settle), (3.0, smash_settle), (3.4, {})])

# ---- Slam 3.0: both arms rise slowly 0-1.6 with a feint dip, slam 1.6-1.8, recover ----
slam_half = dict(over_raise, ik_L=m(0.2, 0.6, 1.5), ik_R=m(-0.2, 0.6, 1.5), hips_loc=m(0, 0.15, 0.15),
                 chest=(-5, 0, 0), spine=(-4, 0, 0))
feint = dict(over_raise, ik_L=m(0.25, 0.55, 1.9), ik_R=m(-0.25, 0.55, 1.9), hips_loc=m(0, 0.1, 0.12),
             chest=(-3, 0, 0), head=(3, 0, 0))
make_action("Slam", 3.0, [
    (0.0, {}), (0.6, slam_half), (0.95, over_raise), (1.15, feint), (1.45, over_hold),
    (1.6, dict(over_hold, ik_L=m(0.45, 1.1, 2.9), ik_R=m(-0.45, 1.1, 2.9)), "in"), (1.8, smash),
    (1.95, dict(smash, hips_loc=m(0, -0.28, -0.34))), (2.4, smash_settle), (3.0, {})])

# ---- Lunge 2.0: crouch/coil 0-0.8, lunge bite 0.8-1.1, recover ----
coil = P(hips_loc=m(0, 0.35, -0.22), hips=(6, 0, 0), spine=(4, 0, 0), chest=(2, 0, 0), neck1=(-6, 0, 0),
         neck2=(-10, 0, 0), head=(-14, 0, 0), jaw=(0, 0, 0), ik_L=m(0, 0.15, 0), ik_R=m(0, 0.15, 0),
         clavicle_L=(0, 0, 8), clavicle_R=(0, 0, -8))
coil_hold = dict(coil, hips_loc=m(0, 0.38, -0.25), jaw=(10, 0, 0))
bite_open = P(hips_loc=m(0, -0.45, 0.05), hips=(10, 0, 0), spine=(8, 0, 0), chest=(6, 0, 0), neck1=(-9, 0, 0),
              neck2=(-7, 0, 0), head=(-12, 0, 0), jaw=(45, 0, 0), ik_L=m(0, 0.35, 0), ik_R=m(0, 0.35, 0))
bite = dict(bite_open, hips_loc=m(0, -0.55, 0.0), head=(-4, 0, 0), jaw=(-2, 0, 0), neck2=(-3, 0, 0))
make_action("Lunge", 2.0, [(0.0, {}), (0.5, coil), (0.8, coil_hold, "in"), (0.97, bite_open), (1.1, bite),
                           (1.25, dict(bite, jaw=(8, 0, 0))), (1.5, dict(bite, hips_loc=m(0, -0.35, 0))), (2.0, {})])

# ---- ShardBurst 2.4: rear up 0-1.2 (crystals charging), burst 1.2-1.5 (thrust chest out, arms flung wide), recover ----
charge = dict(rear, jaw=(10, 0, 0), ik_L=m(0.5, 0.35, 0.9), ik_R=m(-0.5, 0.35, 0.9), hips_loc=m(0, 0.2, 0.25),
              head=(-6, 0, 0), neck1=(-5, 0, 0))
charge_hi = dict(charge, hips_loc=m(0, 0.24, 0.32), chest=(-11, 0, 0), spine=(-9, 0, 0))
burst = P(hips_loc=m(0, -0.05, 0.12), hips=(-2, 0, 0), spine=(-5, 0, 0), chest=(-6, 0, 0), neck1=(-10, 0, 0),
          neck2=(-6, 0, 0), head=(-14, 0, 0), jaw=(42, 0, 0), clavicle_L=(0, -14, -16), clavicle_R=(0, 14, 16),
          ik_L=m(1.1, 0.4, 1.4), ik_R=m(-1.1, 0.4, 1.4), pole_L=m(0.6, 0.4, 1.5), pole_R=m(-0.6, 0.4, 1.5),
          hand_L=(-20, 0, 30), hand_R=(-20, 0, -30))
make_action("ShardBurst", 2.4, [(0.0, {}), (0.3, crouch), (0.9, charge), (1.2, charge_hi, "in"), (1.32, burst),
                                (1.5, dict(burst, jaw=(30, 0, 0))), (1.85, dict(crouch, jaw=(6, 0, 0))), (2.4, {})])

# ---- Stagger 1.5: knocked back, head drops, dazed sway ----
knock = P(hips_loc=m(0.04, 0.3, 0.06), hips=(-4, 0, 3), spine=(-5, 0, 3), chest=(-7, 3, 4), neck1=(-6, 0, 4),
          neck2=(-4, 0, 4), head=(-10, 6, 8), jaw=(22, 0, 0), ik_L=m(0.1, 0.25, 0.2), ik_R=m(-0.05, 0.2, 0.1))
droop = P(hips_loc=m(0, 0.1, -0.16), hips=(3, 0, -2), spine=(4, 0, -3), chest=(5, -2, -4), neck1=(7, 0, -4),
          neck2=(6, 0, -5), head=(10, -6, -8), jaw=(14, 0, 0))
make_action("Stagger", 1.5, [(0.0, {}), (0.12, knock), (0.35, dict(knock, head=(-7, 4, 6))), (0.65, droop),
                             (0.9, dict(droop, head=(9, 6, 8), chest=(5, 2, 3))), (1.15, dict(droop, head=(7, -3, -4))),
                             (1.5, {})])

# ---- Death 3.0: shudder, knees give, collapse forward onto the face, final settle ----
d_shudder = dict(knock, jaw=(30, 0, 0))
d_sag = P(hips_loc=m(0, 0.05, -0.3), hips=(5, 0, 0), spine=(6, 0, 4), chest=(7, 0, 6), neck1=(6, 0, 0),
          neck2=(5, 0, 0), head=(8, -6, 8), jaw=(24, 0, 0), ik_L=m(0.2, 0.15, 0), ik_R=m(-0.1, 0.1, 0))
d_fall = P(hips_loc=m(0, -0.35, -0.5), hips=(14, 0, 4), spine=(10, 0, 6), chest=(8, 4, 8), neck1=(-12, 0, 0),
           neck2=(-12, 0, 0), head=(-26, -10, 10), jaw=(30, 0, 0), ik_L=m(0.55, 0.2, 0.0), ik_R=m(-0.65, 0.35, 0.05),
           clavicle_L=(0, 0, 10), clavicle_R=(0, 0, -10), hand_L=(30, 0, 20), hand_R=(30, 0, -20))
d_bounce = dict(d_fall, hips_loc=m(0, -0.37, -0.44), head=(-30, -10, 10))
d_rest = dict(d_fall, hips_loc=m(0, -0.38, -0.52), head=(-24, -12, 12), jaw=(36, 0, 0))
make_action("Death", 3.0, [(0.0, {}), (0.15, d_shudder), (0.45, dict(d_shudder, head=(-12, -8, -8))),
                           (1.0, d_sag), (1.35, dict(d_sag, hips_loc=m(0, 0.0, -0.36)), "in"), (1.8, d_fall),
                           (1.95, d_bounce), (2.2, d_rest), (3.0, d_rest)])
log("actions", list(ACTIONS))

# =====================================================================================================
# 7. timings json
# =====================================================================================================
TIMINGS = {
    "fps": FPS, "rig": "Generic", "root": "root", "facing": "+Z",
    "clips": {
        "Idle": {"length": 2.0, "loop": True},
        "Stalk": {"length": 1.6, "loop": True},
        "Roar": {"length": 2.5, "loop": False},
        "SwipeR": {"length": 1.8, "windup": [0.0, 0.9], "hits": [{"start": 0.9, "end": 1.1, "bone": "hand_R"}]},
        "SwipeL": {"length": 1.8, "windup": [0.0, 0.9], "hits": [{"start": 0.9, "end": 1.1, "bone": "hand_L"}]},
        "Combo3": {"length": 3.4, "hits": [{"start": 0.75, "end": 0.9, "bone": "hand_L"},
                                           {"start": 1.3, "end": 1.45, "bone": "hand_R"},
                                           {"start": 2.3, "end": 2.5, "bone": "both_hands", "hold": [1.45, 2.3]}]},
        "Slam": {"length": 3.0, "windup": [0.0, 1.6], "hits": [{"start": 1.6, "end": 1.8, "bone": "both_hands"}]},
        "Lunge": {"length": 2.0, "windup": [0.0, 0.8], "hits": [{"start": 0.8, "end": 1.1, "bone": "head"}]},
        "ShardBurst": {"length": 2.4, "windup": [0.0, 1.2], "hits": [{"start": 1.2, "end": 1.5, "bone": "chest", "radial": True}]},
        "Stagger": {"length": 1.5, "loop": False},
        "Death": {"length": 3.0, "loop": False},
    },
    "blendShapes": ["EyesNarrow"],
    "textures": {k: f"Shardmaw_{k}.png" for k in list(MAPS) + ["MetallicSmoothness"]},
}
for k, (_, L_) in ACTIONS.items():
    assert abs(TIMINGS["clips"][k]["length"] - L_) < 1e-6, k
with open(os.path.join(ASSET_DIR, "README_timings.json"), "w") as f:
    json.dump(TIMINGS, f, indent=2)

# =====================================================================================================
# helpers to pose a clip at time t (for previews / QA)
# =====================================================================================================
def show(clip, t):
    act, _ = ACTIONS[clip]
    ad = arm_ob.animation_data
    ad.action = act
    if act.slots: ad.action_slot = act.slots[0]
    sc.frame_set(int(round(t * FPS)))

# =====================================================================================================
# 8. QA contact sheets (workbench) - optional
# =====================================================================================================
def qa_sheets():
    # headless (no GPU/EGL): tiny Cycles renders with a clay override
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 3; sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 1
    sc.render.resolution_x, sc.render.resolution_y = 300, 300
    clay = bpy.data.materials.new("Clay"); clay.use_nodes = True
    clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.5, 0.48, 0.46, 1)
    bpy.context.view_layer.material_override = clay
    wq = bpy.data.worlds.new("WQA"); sc.world = wq; wq.use_nodes = True
    wq.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.37, 0.4, 1)
    sd = bpy.data.lights.new("QASun", "SUN"); sd.energy = 3; so = bpy.data.objects.new("QASun", sd)
    so.rotation_euler = (math.radians(40), 0, math.radians(30)); sc.collection.objects.link(so)
    cd = bpy.data.cameras.new("QACam"); cd.type = "ORTHO"; cd.ortho_scale = 5.2
    cam = bpy.data.objects.new("QACam", cd); sc.collection.objects.link(cam); sc.camera = cam
    views = {"front": ((0.6, -9, 1.6), (0, 0, 1.3)), "side": ((9, -0.5, 1.6), (0, -0.3, 1.3))}
    qa_dir = "/tmp/shardmaw_qa"; os.makedirs(qa_dir, exist_ok=True)
    for clip, (act, length) in ACTIONS.items():
        n = 7
        for vname, (loc, tgt) in views.items():
            cam.location = loc
            cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            for i in range(n):
                t = length * i / (n - 1)
                show(clip, t)
                sc.render.filepath = f"{qa_dir}/{clip}_{vname}_{i}_{t:.2f}.png"
                bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.material_override = None
    bpy.data.objects.remove(so); bpy.data.objects.remove(cam)
    log("qa done")

if QA:
    qa_sheets()
    arm_ob.animation_data.action = None

# =====================================================================================================
# 9. Unity FBX export
# =====================================================================================================
def export_fbx():
    ad = arm_ob.animation_data
    ad.action = None
    for clip, (act, length) in ACTIONS.items():
        tr = ad.nla_tracks.new(); tr.name = clip
        st = tr.strips.new(clip, 0, act)
        if act.slots: st.action_slot = act.slots[0]
        st.name = clip; st.action_frame_start = 0; st.action_frame_end = int(round(length * FPS))
        st.extrapolation = "NOTHING"
    ad.use_nla = True
    # Unity axis trick: bake -90X into the data, keep +90X on the objects -> FBX root nodes become identity,
    # data is Y-up and the creature (Blender -Y) faces +Z in Unity.
    rot = Matrix.Rotation(math.radians(-90), 4, "X")
    arm_ob.data.transform(rot); mesh_ob.data.transform(rot)
    arm_ob.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm_ob.select_set(True); mesh_ob.select_set(True); bpy.context.view_layer.objects.active = arm_ob
    path = os.path.join(ASSET_DIR, "Shardmaw.fbx")
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", global_scale=1.0,
        axis_forward="-Z", axis_up="Y", bake_space_transform=False,
        use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=True, colors_type="LINEAR",
        add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=True,
        armature_nodetype="NULL", bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=True,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0, path_mode="STRIP", embed_textures=False)
    log("exported", path, os.path.getsize(path) // 1024, "KB")
    return path

# =====================================================================================================
# 10. Cycles previews of the rigged, baked asset
# =====================================================================================================
def preview_scene():
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4; sc.cycles.volume_bounces = 0; sc.cycles.volume_step_rate = 10
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.resolution_percentage = int(arg("--pct", "100"))
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new("Wprev"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.004, 0.0015, 0.0015, 1); bg.inputs[1].default_value = 1
    # ground: wet dark basalt with rubble
    bpy.ops.mesh.primitive_plane_add(size=40); g = bpy.context.object; g.name = "Ground"
    gmat = bpy.data.materials.new("M_GroundPrev"); gmat.use_nodes = True
    gb = gmat.node_tree.nodes["Principled BSDF"]; gb.inputs["Base Color"].default_value = (0.008, 0.007, 0.007, 1)
    gb.inputs["Roughness"].default_value = 0.45
    gn = gmat.node_tree.nodes.new("ShaderNodeTexNoise"); gn.inputs["Scale"].default_value = 3
    gr = gmat.node_tree.nodes.new("ShaderNodeMapRange"); gr.inputs[3].default_value = 0.25; gr.inputs[4].default_value = 0.8
    gmat.node_tree.links.new(gn.outputs[0], gr.inputs[0]); gmat.node_tree.links.new(gr.outputs[0], gb.inputs["Roughness"])
    g.data.materials.append(gmat)
    rock = MAT.copy(); rock.name = "M_RubblePrev"
    rock.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
    for n in rock.node_tree.nodes:
        if n.bl_idname == "ShaderNodeMath" and n.operation == "MULTIPLY" and n.inputs[1].default_value == 1.0:
            for l in list(rock.node_tree.links):
                if l.from_node == n: rock.node_tree.links.remove(l)
    rnd = random.Random(11)
    for i in range(40):
        r = rnd.uniform(0.05, 0.28); a = rnd.uniform(0, 6.28); d = rnd.uniform(1.4, 4.5)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=(math.cos(a) * d, math.sin(a) * d * 0.8 - 0.5, r * 0.3))
        o = bpy.context.object; o.scale = (1, rnd.uniform(0.6, 1.4), rnd.uniform(0.4, 0.8))
        o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3)); o.data.materials.append(rock)
    # fog: a volume box (cheaper + more controllable than world volume), denser near the floor
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.5, 2.5)); fog = bpy.context.object; fog.name = "Fog"
    fog.scale = (22, 22, 5)
    fm = bpy.data.materials.new("M_Fog"); fm.use_nodes = True; fnt = fm.node_tree; fnt.nodes.clear()
    fo = fnt.nodes.new("ShaderNodeOutputMaterial"); vp = fnt.nodes.new("ShaderNodeVolumePrincipled")
    vp.inputs["Color"].default_value = (0.42, 0.38, 0.38, 1)
    gco = fnt.nodes.new("ShaderNodeTexCoord"); sep = fnt.nodes.new("ShaderNodeSeparateXYZ")
    fnt.links.new(gco.outputs["Generated"], sep.inputs[0])
    hn = fnt.nodes.new("ShaderNodeTexNoise"); hn.inputs["Scale"].default_value = 3.0; hn.inputs["Detail"].default_value = 3
    fnt.links.new(gco.outputs["Object"], hn.inputs["Vector"])
    hr = fnt.nodes.new("ShaderNodeMapRange"); hr.inputs[1].default_value = 0.0; hr.inputs[2].default_value = 0.45
    hr.inputs[3].default_value = 0.05; hr.inputs[4].default_value = 0.006
    fnt.links.new(sep.outputs["Z"], hr.inputs[0])
    mulf = fnt.nodes.new("ShaderNodeMath"); mulf.operation = "MULTIPLY"
    nr = fnt.nodes.new("ShaderNodeMapRange"); nr.inputs[1].default_value = 0.3; nr.inputs[2].default_value = 0.7
    nr.inputs[3].default_value = 0.35; nr.inputs[4].default_value = 1.6
    fnt.links.new(hn.outputs["Fac"], nr.inputs[0])
    fnt.links.new(hr.outputs[0], mulf.inputs[0]); fnt.links.new(nr.outputs[0], mulf.inputs[1])
    fnt.links.new(mulf.outputs[0], vp.inputs["Density"])
    fnt.links.new(vp.outputs[0], fo.inputs["Volume"]); fog.data.materials.append(fm)
    fog.visible_shadow = False

    def light(kind, loc, energy, col, size=1.0, target=(0, -0.3, 1.3), spot=None):
        d = bpy.data.lights.new(f"{kind}{loc}", kind); d.energy = energy; d.color = col
        if kind == "AREA": d.size = size
        if kind == "SPOT": d.spot_size = math.radians(spot or 40); d.spot_blend = 0.6
        if kind in ("POINT", "SPOT"): d.shadow_soft_size = size
        o = bpy.data.objects.new(d.name, d); o.location = loc; sc.collection.objects.link(o)
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o
    light("AREA", (3.2, 3.0, 3.6), 1400, (1.0, 0.16, 0.05), 2.5)        # red rim, back right
    light("AREA", (-3.4, 2.6, 3.2), 900, (0.55, 0.65, 1.0), 2.5)        # cold rim, back left
    light("SPOT", (0.6, -1.0, 6.5), 1500, (1.0, 0.85, 0.8), 0.3, target=(0, -0.4, 1.8), spot=22)  # top key on crown
    light("AREA", (-1.5, -6, 1.5), 40, (0.6, 0.6, 0.75), 5)             # faint fill
    light("POINT", (0, -1.2, 0.35), 60, GLOW, 0.4)                      # molten underglow
    light("SPOT", (0, 6, 1.2), 2500, (1.0, 0.2, 0.06), 0.5, target=(0, 0, 2.0), spot=70)   # backlight into the fog
    cam_d = bpy.data.cameras.new("PrevCam"); cam_d.lens = 40
    cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 5.6
    cam = bpy.data.objects.new("PrevCam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    return cam

def aim(cam, loc, tgt, lens=40):
    cam.location = loc; cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.focus_distance = (Vector(tgt) - Vector(loc)).length

def render(path):
    sc.render.filepath = path
    t = time.time(); bpy.ops.render.render(write_still=True); log("render", path, f"{time.time() - t:.0f}s")

def bloom(path):
    """cheap post bloom (no compositor dependency)"""
    try:
        img = bpy.data.images.load(path); w, h = img.size
        px = np.array(img.pixels[:]).reshape(h, w, 4)[..., :3]
        bright = np.clip(px - 0.55, 0, None) * 1.6
        acc = np.zeros_like(bright)
        for rad, wgt in ((3, 0.6), (9, 0.45), (25, 0.35)):
            b = bright.copy()
            for ax in (0, 1):
                k = np.exp(-0.5 * (np.arange(-2 * rad, 2 * rad + 1) / rad) ** 2); k /= k.sum()
                b = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), ax, b)
            acc += b * wgt
        out = np.clip(px + acc * np.array([1.0, 0.45, 0.3]), 0, 1)
        res = np.dstack([out, np.ones((h, w))]).astype(np.float32).ravel()
        img.pixels.foreach_set(res); img.filepath_raw = path; img.file_format = "PNG"; img.save()
    except Exception as e:
        log("bloom skipped", e)

if "--debug" in ARGS:  # dev hook: run an ad-hoc script with the rig/scene in memory
    exec(open(arg("--debug")).read())

if "--no-render" not in ARGS:
    cam = preview_scene()
    arm_ob.animation_data.action = None
    which = arg("--only", "idle,combo")
    if "idle" in which:
        show("Idle", 0.95)
        aim(cam, (1.0, -4.9, 0.8), (0.0, -0.5, 1.25), 38)
        p = os.path.join(RENDER_DIR, "Shardmaw_rigged_idle.png"); render(p); bloom(p)
    if "combo" in which:
        show("Combo3", 2.2)
        aim(cam, (-2.9, -5.2, 0.7), (0.0, -0.1, 1.6), 34)
        p = os.path.join(RENDER_DIR, "Shardmaw_attack_combo.png"); render(p); bloom(p)
    arm_ob.animation_data.action = None
    sc.frame_set(0)

if "--no-export" not in ARGS:
    for o in list(sc.objects):
        if o not in (arm_ob, mesh_ob) and o.type == "MESH":
            pass
    export_fbx()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Shardmaw_gameready.blend"))
log("done")
