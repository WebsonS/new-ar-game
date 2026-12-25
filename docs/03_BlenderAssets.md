# MONARK X AR — Blender Asset List and Pipeline

Art direction: **semi-realistic dark anime**. Realistic proportions and PBR materials, stylised faces, and strong emissive accents. Monsters share one design language: **obsidian / crystalline dragon-like forms with jagged shard spikes, glowing eyes and glowing cracks**. The crack and eye colour always matches the Gate rank colour (E pale cyan → CATACLYSM ultraviolet). Hero: young man with messy black hair, a long dark textured trench coat, black shirt and trousers, moody fog.

## 1. Budgets
| Asset class | LOD0 tris | LOD1 | LOD2 | Textures (PBR, ASTC) | Bones |
|---|---|---|---|---|---|
| Hero (Riven, cutscenes and mirror boss) | 15–20k | 8k | 3k | 2k body atlas (BaseColor, ORM, Normal, Emission) + 1k face + 1k hair (alpha-tested cards) | ≤ 75 (humanoid) + 40 face blendshapes |
| First-person arms / fists (gameplay) | 6k | – | – | 1k atlas | 30 |
| E/D-rank mob | 5–8k | 3k | 1.2k | 1k atlas (BaseColor, ORM, Normal, Emission mask) | ≤ 40 |
| C–A mob / elite | 8–12k | 5k | 2k | 2k atlas | ≤ 50 |
| Boss (S and up) | 25–35k | 15k | 6k | 2k × 2 (body + head) + 1k emission | ≤ 90 |
| Portal (per rank, shared mesh) | 3k | – | – | 1k emissive noise + flow map (shared), tinted by material | – |
| Weapons | 1.5–4k | 1k | – | 1k (trim sheet) | 0–4 |
| Props (crystals, debris, floor decals) | 200–1.5k | – | – | 512–1k trim sheet / decal atlas | – |
| VFX meshes (shards, slashes) | < 500 | – | – | 512 flipbooks | – |

Texel density: **10.24 px/cm** for hero and bosses (2k on about 2 m), **5.12 px/cm** for mobs and props. Shared **crystal trim sheet** (2k): obsidian faces, chipped edges and a crack strip.

## 2. Asset list (stage order)
| # | Asset | Stage | Notes |
|---|---|---|---|
| 1 | FP fists / forearms (sleeve of the trench coat) | Slice art pass | Jab L/R, block-raise, idle sway |
| 2 | Shardling (E) | Slice art pass | Crystal hound. Head modelled after the reference dragon head |
| 3 | Glasshorn Skitter (E) | Slice | Beetle with glass horn |
| 4 | Cinderjaw Whelp (E) | Slice | Squat lizard with a heavy jaw |
| 5 | Portal (rank-tinted) | Slice | Torn ring mesh + swirl card + shard debris |
| 6 | Obsidian Maw (E boss) | E-boss stage | Giant crystal head. Blue/red/gold variants come from the reference |
| 7 | Hero full body (Riven) | Story stage | Trench coat with cloth sim baked, or bones on the coat tails |
| 8 | System window frame | UI | 9-slice sprite, not 3D |
| 9 | D–CATACLYSM mob and boss sets | Per rank | Re-use the shard kit and swap the emission colour |
| 10 | Class weapons (5 × 3 tiers) | Class stage | Trim-sheet based |

## 3. Pipeline (game-art terminology)
1. **Blockout / greybox** in Blender at real scale (1 unit = 1 m, Apply Scale). Check silhouette in AR at 1.2 m distance.
2. **High-poly sculpt** (Dyntopo / Multires, about 2–6M tris): primary forms → secondary shard planes → tertiary chips, micro-fractures and pores. Use Trim Smooth/Flatten brushes for hard crystal facets. Use Cloth brush / Marvelous-style folds for the trench coat.
3. **Retopology** (Quad Remesher / RetopoFlow / manual with Shrinkwrap): clean edge loops at deformation zones (jaw, neck, shoulders, knees). Hard crystal shards stay as separate low-poly floating geometry (no deformation needed). Triangulate before export with a Triangulate modifier (beauty) so the bake and the engine agree.
4. **UV unwrap**: mark seams on hard edges (**hard edge = UV seam** rule for clean normal maps). Constant **texel density** (Texel Density Checker add-on). Pack with UVPackmaster, 8–16 px padding at 2k. Mirror symmetric halves only when there is no unique detail; offset the mirrored UVs 1 tile.
5. **Baking** (Blender Cycles or Marmoset Toolbag / Substance Painter): **cage** or ray distance, **tangent-space Normal (OpenGL Y+; Unity expects Y+)**, **AO**, **Curvature**, **Thickness**, **World Space Normal**, **Position**, **ID map** (material IDs: obsidian / crack / eye / spike). Bake low to high with matching smoothing groups. Fix skewing with support loops or a skew-fix pass.
6. **Texturing (PBR metal/rough)** in Substance Painter or Blender:
   - Obsidian base: BaseColor near-black (sRGB 15–25), Metallic 0, Roughness 0.15–0.35 with edge-wear variation from the curvature mask.
   - **Emissive crack mask** painted on cracks and eyes (white on black). Exported as Emission, with the colour applied in the shader so one texture serves every rank.
   - Pack **ORM** (R = AO, G = Roughness, B = Metallic) to save a sampler. Unity URP Lit uses the Metallic-Smoothness alpha; a custom Shader Graph reads ORM directly.
   - Use **trim sheets** for shard edges, weapons and props. Use **decals** for scratches and floor scorch.
7. **LODs**: LOD0 hand-made, LOD1/LOD2 via the Decimate modifier (Collapse, preserve UV seams) → Unity LODGroup (60% / 25% / 8%). Bosses always LOD0 in-fight.
8. **Rigging**: hero with **Rigify** (human meta-rig) → generate → export the DEF bones only → Unity **Humanoid** avatar. Monsters use a custom quadruped/serpent rig → Unity **Generic**. Coat tails: chain bones with Unity spring-bone / Magica Cloth.
9. **Weight painting**: normalise all, max **4 influences per vertex**, clean shoulder/hip with corrective weights. Crystal spikes are **rigid-bound (100% to one bone)** so they never bend.
10. **Shape keys (blendshapes)** for faces: blink L/R, brow up/down/angry, A-I-U-E-O visemes, smile, snarl, jaw-open (monster). Export as blendshapes for the intro "eyes open" cutscene and boss roars.
11. **Animation**: gameplay mobs **in-place** (code moves them; easier in AR where the floor is the room). Boss lunges and leaps use **root motion** (Apply Root Motion on). Bake actions with the NLA, one action per clip, and name them `Shardling_Attack_Windup` etc.
12. **FBX export for Unity**: Scale 1.0, *Apply Scalings: FBX Units Scale*, Forward −Z, Up Y, *Apply Transform* ON, Armature: *Add Leaf Bones* OFF, *Only Deform Bones* ON, Bake Animation ON (step 1, simplify 0), Mesh: *Smoothing: Face*, Tangent Space ON (or recalculate in Unity with MikkTSpace). One FBX per character plus `@clip` FBXs for animations.
13. **Unity import**: Model → Read/Write OFF, Mesh Compression Medium, Optimise Mesh ON; Rig → Humanoid / Generic; Materials → extract. Textures → ASTC 6×6, Normal as *Normal map*, ORM / Emission mask linear (sRGB OFF).
14. **Shader Graph (URP)**:
    - `SG_CrystalEmissive`: ORM + Normal + EmissionMask × RankColor × (pulse sine + telegraph boost) + **Fresnel** rim (power 3) for anime-style edge glow.
    - `SG_Dissolve`: noise texture + `_DissolveAmount` → Alpha Clip + emissive edge band (death effect; replaces the slice's scale-out).
    - `SG_Portal`: polar-coordinate swirl + flow map + depth fade + rank colour, two-sided, additive core.
    - Anime face: lit with **ramp shading** (2-step toon ramp) and a **face-normal hack** (normals transferred from a sphere via the Data Transfer modifier) for clean stylised shadows.

## 4. Animation list
| Owner | Clips |
|---|---|
| FP arms | Idle_Sway, Jab_L, Jab_R, Hook (crit), Block_Raise, Block_Hold, Block_Hit, Potion_Drink, Hurt, Skill_Swipe_{Up,Down,Left,Right} |
| Hero (3rd person / cutscene) | Wake_Up (bed → sit), Idle_Coat_Wind, Walk, Run, Dodge_L/R, Punch combo ×3, Level_Up_Pose, Class_Trial_Kneel, Victory |
| Shardling / mobs | Spawn_Emerge (from portal), Idle, Walk, Run, Attack_Windup, Attack_Strike, Attack_Recover, Hit_React_L/R, Stagger, Death (shatter) |
| Bosses | Intro_Roar, Phase_Transition, 3–4 telegraphed attacks (Windup / Strike / Recover each), Enrage, Death |
| Portal | Tear_Open, Loop, Collapse |
| UI | System window: Open, Typewriter cursor blink, Glitch (Class Trial) |

## 5. Sound list
| Category | Sounds |
|---|---|
| Intro | Breathing loop (slow → fast), heartbeat, muffled room tone, eye-open "whoosh", dream tower drone |
| System | Window open chime, typewriter blip, quest accept, level-up fanfare, unlock sting, warning klaxon (danger), glitch (trial) |
| Portal | Tear crack, sustained hum per rank (pitch rises with rank), collapse implosion |
| Player | Punch whoosh, punch impact (flesh-on-crystal), crit impact (glass shatter layer), block thud, damage grunt, footstep-free (the player moves in reality), potion uncork and gulp, low-HP heartbeat |
| Monsters | Crystal skitter footsteps, growl idle, telegraph rising screech, strike whoosh, hit crack, death shatter, boss roar per rank |
| Music | Ambient tension (scan), E-rank combat loop, boss loop per tier, victory sting, results calm loop |
| Mix | Spatial 3D audio on monsters and portal (HRTF on iOS / Resonance) so the player can locate flankers |
