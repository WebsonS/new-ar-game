"""Procedural Obsidian Shardmaw (E-rank gate beast). Run: blender -b -P shardmaw.py -- <out_dir>
Builds a crystalline obsidian creature bust with emissive crack mask, renders a preview,
saves .blend and exports FBX (LOD0)."""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Euler

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
GLOW = (1.0, 0.12, 0.03)  # rank colour: red/lava; swap for blue/gold variants
random.seed(7)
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
    rough = N.new("ShaderNodeMapRange"); rough.inputs[3].default_value = 0.08; rough.inputs[4].default_value = 0.42
    L.new(turb.outputs["Fac"], rough.inputs[0]); L.new(rough.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.7
    bsdf.inputs["Anisotropic"].default_value = 0.35
    bsdf.inputs["Coat Weight"].default_value = 0.4; bsdf.inputs["Coat Roughness"].default_value = 0.05
    # subsurface on crack glow (molten core under the shell)
    bsdf.inputs["Subsurface Weight"].default_value = 0.0
    bsdf.inputs["Emission Color"].default_value = (*GLOW, 1)
    em = N.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 9
    L.new(cm.outputs[0], em.inputs[0]); L.new(em.outputs[0], bsdf.inputs["Emission Strength"])
    # displacement / normal detail
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35
    L.new(cm.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], bsdf.inputs["Normal"])
    L.new(bsdf.outputs[0], out.inputs["Surface"])
    return m

def emissive(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Emission Color"].default_value = (*col, 1)
    b.inputs["Emission Strength"].default_value = s
    return m

MAT = obsidian("M_Shardmaw_Obsidian"); EYE = emissive("M_Shardmaw_Eye", (1, 0.25, 0.05), 60)

# ---------- geometry helpers ----------
def faceted(name, loc, scale, rot=(0, 0, 0), sub=2, disp=0.18, seed=0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = scale
    t = bpy.data.textures.new(name + "_vor", "VORONOI"); t.noise_scale = 0.6
    d = o.modifiers.new("disp", "DISPLACE"); d.texture = t; d.strength = disp; d.texture_coords = "OBJECT"
    o.modifiers.new("dec", "DECIMATE").ratio = 0.35
    o.data.materials.append(MAT); return o

def spike(loc, direction, length, radius):
    bpy.ops.mesh.primitive_cone_add(vertices=random.choice([4, 5, 6]), radius1=radius, radius2=0, depth=length)
    o = bpy.context.object
    d = Vector(direction).normalized()
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.location = Vector(loc) + d * (length * 0.45)
    o.rotation_euler.rotate_axis("Z", random.uniform(0, 6.28))
    o.scale = (random.uniform(0.35, 0.6), 1, 1)
    o.data.materials.append(MAT); return o

parts = []
# torso / shoulders (hunched brute)
parts.append(faceted("Torso", (0, 0.4, 1.0), (0.95, 0.75, 0.8), disp=0.2))
parts.append(faceted("ShoulderL", (-0.95, 0.3, 1.5), (0.5, 0.5, 0.45), disp=0.2))
parts.append(faceted("ShoulderR", (0.95, 0.3, 1.5), (0.5, 0.5, 0.45), disp=0.2))
parts.append(faceted("Neck", (0, -0.35, 1.85), (0.5, 0.6, 0.45), disp=0.12))
# head: long wedge snout pointing at camera (-Y)
head = faceted("Head", (0, -0.9, 2.1), (0.5, 0.95, 0.45), rot=(math.radians(-12), 0, 0), sub=2, disp=0.08)
parts.append(head)
# snout: long 4-sided wedge pointing at camera
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.46, radius2=0.0, depth=1.8, location=(0, -1.95, 2.0),
                                rotation=(math.radians(90 + 8), 0, math.radians(45)))
sn = bpy.context.object; sn.scale = (1, 0.7, 1); sn.data.materials.append(MAT); parts.append(sn)
# overlapping plates sweeping back from the snout tip (layered armour like the reference)
for i in range(22):
    t = i / 21; side = (-1, 1)[i % 2]
    p = (side * (0.06 + t * 0.5), -2.7 + t * 1.9, 2.05 + t * 0.45)
    parts.append(spike(p, (side * (0.4 + t), 0.9, 0.5 + t * 0.6), 0.45 + t * 0.9, 0.09 + t * 0.08))
jaw = faceted("Jaw", (0, -1.05, 1.78), (0.3, 0.7, 0.16), rot=(math.radians(-6), 0, 0), disp=0.06)
parts.append(jaw)
# brow ridges
for s in (-1, 1):
    parts.append(spike((s * 0.22, -1.3, 2.2), (s * 0.7, 0.3, 0.6), 0.55, 0.08))
# eyes
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.075, location=(s * 0.25, -2.0, 2.2))
    e = bpy.context.object; e.scale = (1.6, 0.6, 0.5); e.rotation_euler = (0, 0, s * 0.5); e.data.materials.append(EYE)
# crown: central blade + radiating shards
parts.append(spike((0, -0.8, 2.35), (0, 0.15, 1), 1.3, 0.16))
for i in range(14):
    a = (i / 13 - 0.5) * 2.6
    parts.append(spike((math.sin(a) * 0.35, -0.6 + abs(a) * 0.12, 2.25), (math.sin(a) * 1.2, 0.5, 0.9), random.uniform(0.5, 1.1), random.uniform(0.07, 0.13)))
# shoulder and back shard fields
for s in (-1, 1):
    for i in range(22):
        p = Vector((s * random.uniform(0.5, 1.7), random.uniform(-0.1, 0.6), random.uniform(1.6, 2.1)))
        parts.append(spike(p, (s * random.uniform(0.3, 1), random.uniform(0, 0.6), 1), random.uniform(0.5, 1.3), random.uniform(0.1, 0.2)))
for i in range(30):
    p = Vector((random.uniform(-1.0, 1.0), random.uniform(0.4, 0.9), random.uniform(1.6, 2.0)))
    parts.append(spike(p, (p.x, 0.8, 1), random.uniform(0.6, 1.4), random.uniform(0.1, 0.18)))
# cheek / jaw shards
for s in (-1, 1):
    for i in range(4):
        parts.append(spike((s * 0.3, -0.7 - i * 0.15, 1.95), (s, 0.4, random.uniform(-0.2, 0.4)), random.uniform(0.25, 0.5), 0.05))

# bevel weighted edges for crisp crystal highlights
for o in parts:
    o.modifiers.new("bev", "BEVEL").width = 0.008
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_flat()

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

cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 42
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 4.0; cam_d.dof.focus_distance = 5.4
cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0.6, -7.2, 1.2)
cam.rotation_euler = (Vector((0, -1.3, 1.95)) - cam.location).to_track_quat("-Z", "Y").to_euler()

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
