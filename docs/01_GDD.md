# MONARK X — Game Design Document (v0.2)

> Status: design draft. Nothing in this document has been tested on a device. All names, characters, monsters, UI and story are original.

## 1. Pitch
A first-person mobile action RPG, played in landscape with touch controls (move stick, drag to look, ATTACK / BLOCK / DODGE / POTION buttons). There is no AR. You start as a nobody with bare fists. A voice that calls itself **the System** chooses you, and Gates start tearing open. Like training in the wild before a gym, you grow strong on the hall monsters and their weapons before you step into a boss Gate. Every fight, stat point and hidden trial pushes you up the ranks, from E to CATACLYSM, until you master every discipline.

| Pillar | Meaning in play |
|---|---|
| Train, then challenge | The hall is a training ground: monsters drop weapons, weapons merge into stronger ones, and the portal waits until you choose to enter. |
| Numbers you can feel | Every stat point changes something measurable: punch damage, cooldown, dodge distance, warning time. |
| Secrets in the System | The UI hides what you have not earned. Classes do not exist until the Class Trial reveals them. |
| Short sessions | 3–8 minute Gates, break reminders, progress saved whenever the app goes to the background. |

## 2. Story

### 2.1 Cast (original)
| Name | Role |
|---|---|
| **Riven Kade** (player avatar, 19) | Night-shift warehouse worker, messy black hair, long dark trench coat. A nobody who sleeps through his days. |
| **The System** | A floating blue-white window that speaks in short, cold sentences. It never explains where it comes from. Over time its text starts to glitch and show emotion. |
| **Ilsa Marrow** | Breach Bureau field officer. Shows up from Rank C onward, wants to recruit or contain Riven. |
| **The Hollow Choir** | A cult that worships the Gates and believes CATACLYSM is a rebirth. |
| **Vel'Zahrun, the Last Dawn** | The CATACLYSM entity. Its crystal-shard body is the source of every Gate monster. |

### 2.2 Arc
| Act | Ranks | Beat |
|---|---|---|
| I. Nobody | E–D | Riven wakes from a recurring dream of a black glass tower. A Gate opens in his room and the System forces a Survival Quest. He learns to fight with his fists. |
| II. Awakened | C–B | The Bureau notices him. The **Class Trial** comes as a "System error" Gate. He picks a path. Gates start opening for other people too. |
| III. Ascendant | A–S | The Hollow Choir wants Riven's System. The truth: the System is a shard of Vel'Zahrun that rebelled against it. |
| IV. Master of Everything | SS–SSS++ | Class **evolutions**. Riven absorbs disciplines from other classes, which becomes the endgame "Mastery" layer. |
| V. CATACLYSM | CATACLYSM | Riven enters the tower from his dream. Final fight in your own room, which has turned into the tower's heart. |

## 3. Scene-by-scene flow

### 3.1 Vertical slice (built in this stage)
**One wake-up inside a sealed dungeon hall → first run: tutorial (§4.1) → roam (stick), train on roaming monsters and collect their weapons → explore the cavern beyond the hall and walk into the Gate at its far end when ready → the boss realm (a big room; the boss lives at its far end) → boss → exit portal → back in the hall in front of a new portal, monsters one tier harder.**

| # | Scene / state | What happens | Player input | Exit condition |
|---|---|---|---|---|
| 1 | **Intro — the one wake-up** | The view fades in from black **inside the dungeon hall**, which is built while the screen is black. Heartbeat and breathing, one dream line, red light through closed lids, two heavy half-blinks, double vision, focus. There is no second faint. | none | about 9 s |
| 2 | **The System speaks** | "…You are awake." → "Player detected. You have been chosen." Returning players: "Welcome back". Every System message appears in one band low in the centre, between the stick and the action buttons, and never covers a bar or button (§4.2). | none | auto |
| 2b | **Tutorial** (first run only) | §4.1: move, look, punch, block, dodge, potion, then "Beat monsters. Get their weapons!". | as the card says | all 7 steps done |
| 3 | **Explore** (the dungeon) | The start hall (about 24 × 36 m) opens through its far wall onto a **cavern about 250 × 370 m** (§3.5, ≈100× the hall). The Gate, **18.4 m tall** (50× the old portal's face), stands at the cavern's far end; the player explores to find it and fights the monsters on the way only if they want. Lairs: 3 in the hall, 20 in the cavern. HUD: move stick, HP / stamina, minimap with the Gate and a gold route to it (§3.7), target bar while a monster fights you. | stick, look, buttons | walk into the portal |
| 4 | **Portal** | Crossing the portal's plane inside its rim → bright whiteout + rush of air. The hall is hidden and the **boss realm** is built: a second instance of the hall model, its cracks, lights and fog recoloured in the Gate's colour, no monsters, no portal. The player stands at its start. | walk | crossing |
| 5 | **Boss fight** | The boss (§3.2) lives in its **territory** (5 m circle) at the far end, 26 m away, idling, patrolling and roaring. It fights when the player comes within **8 m** or hits it (intro roar first). If the player retreats more than **14 m** from the territory it walks home and regains 3% HP/s. Stick / WASD work as in the hall (hall colliders). | stick, look, buttons | boss dies or HP 0 |
| 6 | **Rewards / LevelUp / Results** | XP, first-kill unlocks, level-up stat allocation, "GATE CLEARED", then an **exit portal** opens where the boss fell (at least 3 m from the player). | | walk into it |
| 7 | **Back in the hall** | Whiteout, the realm is gone and the player stands about 7 m in front of the Gate. After a clear: the next Gate (next `GateRankDefinition` in `GameContent`, cycling) tears open in the same place and every hall monster respawns **one tier harder (×1.35 HP and damage per cleared Gate)**. | | |

Failure paths: HP 0 against the boss → "You have fallen" → RETURN TO THE HALL (in front of the same portal) or RESET PROGRESS. HP 0 in the hall → GET UP (full heal at the hall start, monsters back in their lairs) or RESET PROGRESS.

### 3.2 Boss: Shardmaw (E-rank Gatekeeper)
A hunched giant of black glass, about 2.6 m tall, cracks glowing in the Gate's colour. Data: `BossDefinition` (`Boss_Shardmaw`, variant `Boss_AzureShardmaw`); the Gate (`GateRankDefinition.boss`) says which boss waits behind it.

| Stat | Shardmaw | Azure Shardmaw |
|---|---|---|
| HP | 380 | 608 |
| Attack (base) | 22 | 35 |
| Defense | 4 | 6 |
| Poise | 60 (regen 12/s after 1.5 s without a hit) | 96 |
| Stagger | 1.5 s | 1.5 s |
| XP | 100 | 180 |
| Move speed / turn | 0.75 m/s, 150°/s | same |

**Size.** Every boss is shown 3–3.5 m tall (`BodyScale.BossHeight` = model height × 1.2, clamped): Shardmaw 3.1 m, Hask 3.2 m. Attack ranges, zones, lunges and walk speed scale with it.

**Behaviour (Souls, no circling).** Striking range = its preferred 1.6–2.2 m × scale. Further than range + 1.5 m it runs at the player; inside that it walks; at striking range it **holds**, facing the player, for at least 0.5 s, then strikes; after every attack a 0.6–1.1 s **recovery** (the punish window), sometimes with a short step back; closer than half its minimum range it backs off. It never moves sideways or orbits. It turns at most **90°/s** (monsters 120°/s), and walks only once it roughly faces its target (turns on the spot first), so the player can get behind it. After 1–2 s of stalking (0.6× that in phase 2) it picks an attack usable at the current distance, by weight, **never the same attack twice in a row**. It turns to track the player during the wind-up and **stops turning 0.35 s before each hit** (plus the player's Perception bonus), so a late step to the side makes it miss. The hit lands if the player's body (`PlayerTarget.Position`) is inside the attack's zone, measured from where the boss stood when it committed, at any moment of the active window. There are **no invincibility frames**: punching in front of it during an active window gets you hit.

| Attack | Clip length | Active (s) | Damage × | Zone (boss space) | Range used | Weight | Answer |
|---|---|---|---|---|---|---|---|
| Swipe R | 1.8 | 0.9–1.1 | 1.0 | arc r 2.3 m, −15°…+110° (its right + front) | 0–2.1 m | 3 | step to its left, or back |
| Swipe L | 1.8 | 0.9–1.1 | 1.0 | arc r 2.3 m, −110°…+15° | 0–2.1 m | 3 | step to its right, or back |
| Slam | 3.0 | 1.6–1.8 | 1.4 | box 2.3 m long × 1.2 m wide in front | 0.8–2.2 m | 2 | step sideways; long recovery = punish |
| Lunge | 2.0 | 0.8–1.1 | 1.2 | line 3.0 m × 0.9 m; slides 1.6 m forward | 1.7–3.2 m | 2 | side step; it ends next to you = punish |
| Combo3 (phase 2) | 3.4 | 0.75–0.9 (L arc), 1.3–1.45 (R arc), **2.3–2.5 delayed smash** (box 2.3 × 1.3) | 0.7 / 0.7 / 1.3 | | 0–2.1 m | 3 | dodge left/right, then wait for the smash |
| Shard Burst (phase 2) | 2.4 | 1.2–1.5 | 1.5 | radial 2.8 m (whole fighting area) | 0–2.4 m | 2 | **cannot be stepped out of: hold block** (a block stops all of it) |
| Roar | 2.5 | — | — | — | intro and phase change | — | — |

- **Telegraph:** cracks brighten smoothly over the last 0.9 s before each hit, a faint red marker shows the zone on the floor (blue for a must-block attack), and a wind-up sound plays. No flashing.
- **Hyper-armour:** Slam from 1.0 s, Combo3 from 1.45 s, Shard Burst from 0.4 s, and during the Roar. Punches still deal damage but cannot break poise (it stays at 1 and breaks on the next hit after).
- **Phase 2** at 50% HP: it roars, moves and attacks 1.25× faster, stalks for less time, and adds Combo3 and Shard Burst.
- **Damage per hit** = Attack × Damage× × Gate attack multiplier, through the §6 formula. A level-1 player (100 HP, Defense 5) takes 21 from a Swipe, so **about 5 unanswered hits kill**.
- Standing still and tapping does not work: its preferred distance (1.6 m+) is outside punch reach (1.4 m), so the taps whiff while every attack lands.

### 3.3 Player combat numbers
| Rule | Value |
|---|---|
| Punch | Tap. Lands only if the boss is within **1.4 m** (flat) of your body and within **40°** of where you face. Costs **12 stamina**. Cooldown from AGI (0.7 s at AGI 5). |
| Punch vs staggered boss | Always a crit, **×2** (or your crit multiplier if higher). |
| Poise damage per punch | 10 + 0.4 × PhysicalPower (15.6 at STR 5, so 4 punches stagger a fresh Shardmaw). |
| Stamina | 100 max. Regenerates **25/s** after **0.6 s** without spending it. No regen while blocking. Empty = punches do nothing ("NO STAMINA"). |
| Block | Hold. Removes **80%** of a hit (**100%** of Shard Burst). Costs stamina = damage × 2 × (1 − Guard), where Guard is the Vitality block stat (45% at VIT 5 → a blocked Swipe costs 23). |
| Guard break | Not enough stamina for a blocked hit: stamina goes to 0, you take 50% of the hit and cannot block for 1.2 s. |
| Punch reach | Measured flat from the player to the target's **hurt box** (the model's footprint, measured at spawn, full height), not its centre. Lands when that is ≤ 1.4 m and the player faces any part of the body within 40° (or touches it). Height never matters. Hit: a spark on the body + damage number; miss: a grey puff in front of the fists. The crosshair turns red when a punch would land. |

### 3.4 Full game loop (after the slice)
`Home (System hub, 2D)` → `Gate board (pick a rank you have unlocked)` → `the hall: train, then walk through the Gate` → `Arena boss (higher ranks: a short elite fight first)` → `Rewards and Status` → `More Gates or Home`.
Daily "System Quests" (offline, push-ups or steps) give small XP.

### 3.5 The dungeon hall and its roaming monsters
**Hall.** `Art/DungeonHall/DungeonHall.fbx` (imported by MonarkX → Import Boss and Arena Art): origin = where the player stands on the floor, +Z = the way they face. `COL_*` meshes become MeshColliders with their renderers off; `T_<Set>_<Map>.png` sets become one URP material each; `DungeonHall_layout.json` gives the portal, lair centres, bounds, lights, fog and ambient. Without the art a procedural hall of the same size (walls, ceiling, pillar rows, rune circles at the lairs) is used. The hall is built around the player at the start; the camera (eye height 1.65 m) is the player.

**Movement.** Floating stick in the lower-left 45 % of the screen (the base appears under the thumb, radius 110 canvas px), dead zone, then speed proportional to the push up to 2.2 m/s; a full push (≥ 90 %) runs at 4 m/s, in the direction the camera faces. **DODGE** dashes 2.2 m in 0.25 s (ease-out) along the stick, or backward when the stick is idle: 20 stamina, invulnerable for the first 0.2 s, 0.6 s cooldown (`DashRules`); from 1.2 m a side dash clears a 2.3 m swipe arc. Every frame the move is swept as a 0.25 m capsule against the hall's colliders, so nothing walks through walls or pillars. **Look** = drag on the right side of the screen (0.15°/px at 400 dpi, scaled by the screen's dpi, pitch ±70°, `LookMath`); a touch that starts on a button never turns the camera. Laptop: WASD, right-mouse drag, Shift.

**Monsters (RPG discovery, nothing attacks automatically).** One monster per lair (`MonsterDefinition`, `GameContent.monsters`, cycled over the lairs).

| Rule | Value |
|---|---|
| Passive | Idles, sniffs (nose to the floor) and wanders to random points within **4 m** of its lair. Ignores the player. |
| Aggro | Only when the player comes within **4 m** (`aggroRadius`) or punches it, and only if it can take the hall's **aggro token**: one aggressive monster at a time, the others keep ignoring you. |
| Size | Scaled so the head or chest is at the player's eye level: at least **1.6 m** (`BodyScale.MonsterHeight`; Vesk 0.9 → 1.6, Whelp 0.69 → 1.6). Attack reach, zones and walk speed scale with it. |
| Fight | Alert roar (hyper-armour), then the boss's Souls rules (§3.2) through the shared `Combatant` component: straight approach, hold at striking range, telegraph (cracks brighten, floor marker, sound), stop turning before each hit, recovery, sometimes a step back; never circling; turn ≤ 120°/s. Poise and stagger, your stamina and block. |
| Leash | More than **10 m** from its lair, or the player more than 10 m away: it gives the token back, walks home and heals to full. |
| Death | XP (× tier), its weapon (§3.6) and loot dropped as glowing gems that float to you, codex entry unlocked on the first kill (BAG → BOOK), kills count toward the Inventory/Potion unlock. The lair refills after 45 s (§3.6). |
| Tier | After each cleared Gate: HP, damage and poise × **1.35** per clear (×1.35, ×1.82, ×2.46…), XP × the same. The name shows "Tier II", "Tier III"… |

**Shardling** (the first roamer, `Monster_Shardling`). Personality: curious, skittish and territorial; it sniffs at glowing runes, hoards broken glass and watches warily before it commits. Backstory: splinters that break off a Shardmaw when it forces its way through a Gate, each guarding the patch of floor where it fell, waiting to grow back into the giant it came from. Model: the Shardmaw model at 1.6 m with blue cracks until its own model lands (`Art/<Name>/<Name>.fbx` + `README_timings.json`, clips Idle, Wander, Alert, Chase, attacks, Hit, Stagger, Death; set `modelName`).

| Stat (tier I) | Value | | Attack | Active (s) | Zone | Range used |
|---|---|---|---|---|---|---|
| HP | 60 | | Swipe R / L | 0.9–1.1 of 1.8 | arc r 1.5 m, its side + front | 0–1.4 m |
| Attack | 9 (≈9 per hit at VIT 5) | | Lunge (slides 1.1 m) | 0.8–1.1 of 2.0 | line 2.2 × 0.7 m, ×1.2 | 1.3–2.4 m |
| Defense / Poise | 1 / 25 (2 punches stagger) | | | | | |
| Move / wander | 1.1 / 0.45 m/s, keeps 1.1–1.5 m | | | | | |
| XP | 25 | | Loot | Glass Shard Fragment ×1–2 (100%), Recovery Potion (12%) | | |

A model's `README_timings.json` (`{"clips":{"Clip":{"length":s,"hits":[[a,b]],"zone":"arc|box|line|radial","range":m,"blockOnly":bool}}}`) overrides the matching attack rows at spawn, and clips with hits that the table lacks become new attacks.

**The cavern (`CavernPlan`, `Cavern`).** The hall's far wall gets an 8 × 6 m doorway (the throne and its dais are cut away, rock jambs and a lintel frame it). Beyond it a seeded cavern (same every run), 250 m wide and 370 m deep: a winding 10 m path from the doorway to the Gate (7 bends, then 30 m straight onto it), 20 lairs in 7 m pockets 10–20 m beside the path, each joined to it by a clear spur; noise-shaped rock fields, spires and glowing crystal clusters everywhere else make ridges, dead ends and side pockets; a ring of 12–24 m rocks closes it. Crystals at every pocket and small ones along the path every 25 m are the only light besides the Gate's (no extra point lights). Monster types cycle over all lairs, so new `MonsterDefinition`s appear without code changes. Respawns land within 15 m of their own lair, never within 25 m of the Gate.

**Mobile budget.** Five shared procedural meshes (~40–90 tris each), statically batched per 40 m cell; a cell is drawn only while its centre is within 88 m (off past 96 m). Exp² fog 0.032 hides everything past ~60 m; camera far clip 90 m. Monsters farther than 45 m sleep (inactive, back on inside 45 m, off past 50 m). Colliders (capsules, boxes) stay on all the time so nothing walks through a sleeping cell.

**Never oblivious.** When a monster or boss starts an attack (or lands one) more than 30° off the view, the camera swings to it over 0.25 s and pitches halfway toward its chest (`FaceRules`), unless the player is dragging the look control at that moment; then a red arrow at the screen edge points at it instead. The same arrow shows for 2 s whenever the attacker is off screen.

### 3.6 Training: monster weapons, the bag and merging
Like training in the wild before a gym: the hall is where the player gets stronger, the portal is entered when they choose. The System says it once after the tutorial ("Train here. Enter the portal when ready."); the quest reads **TRAIN — Beat monsters, get weapons** with the portal as optional; the map always shows the Gate and the way to it (§3.7).

| Rule | Value |
|---|---|
| Drop | Every hall monster kill drops its weapon (`WeaponDefinition.dropChance`, 1.0 for now) as a glowing gem in the weapon's colour. Within 3.5 m it floats to the player; picked up: big "+1 Hound's Fang" card with a weapon picture. The first weapon goes straight into the hand. |
| Weapons | Data-driven (`WeaponDefinition`): Vesk → **Hound's Fang** (+4 power), Skrag → **Wickhook** (+5), Cinderjaw Whelp → **Anvil Knuckles** (+6), Shardling stand-in → **Glass Shiv** (+3). Names come from each monster's JSON loot; `Art/Weapons/<Name>/<Name>.json` (id, name, monster, damageBonus, description, color, dropChance) + `<Name>.fbx` + `T_<Name>_*` PNGs replace them on import. Model spec: grip pivot at the origin, blade along +Z, +Y knuckle side, real metres (scaled down to 0.6 m in first person). |
| Bag | One stack per weapon and star (`weapon:<id>:<tier>` in the inventory, saved with it; the held weapon is saved too). BAG button under the status block (bag picture; laptop **B**): one big tile per stack with picture, stars and "x3"; tap = hold it; first tile = bare fists; BOOK = potions and monster book. Opening it pauses the hall; in a boss fight the game keeps running. |
| Merge | **5** of the same weapon and star → 1 of the next star (`MergeRules.MergeCount`), 1 to 5 stars (`MaxTier` 4). Bonus = base × (1 + 0.6 × tier): Hound's Fang 4 → 6.4 → 8.8 → 11.2 → 13.6. A gold "!" on BAG when a merge is ready; the merged weapon goes into the hand if it is the strongest. |
| In hand | Held in the right first-person fist (imported model, else a glowing blade from primitives, brighter per star); every punch swings it; punch power + bonus, reach + 0.3 m. |
| Farming | An empty lair fills again after **45 s**, only while the player is more than **12 m** from it (`MonsterRules.ShouldRespawn`), at the current tier and under the one-at-a-time aggro rule. |

### 3.7 The dungeon map (works like a GTA radar, looks like the System)
The player should always know where the Gate is and how to get there; fighting on the way is their choice. `MapView` + `MapMath` / `FogGrid`. Replaces the old compass arrow (and its "found within 25 m" gating).

| Part | Rule |
|---|---|
| Look | Dark glass, thin cyan edge lines round rock and walls, the cavern path a lighter corridor, glowing crystal dots; **gold** = the Gate and the route. Terrain painted once per hall into a texture (2 px/m) from the `CavernPlan` (floor, path, spurs, pockets, solid rocks, crystals, the hall's far wall with its doorway); no camera, no per-frame texture writes. |
| Minimap | Round, 260 px, top-left under the status block (`ScreenLayout.Minimap`; the stick zone stops 10 px under it). **Heading-up**: the player arrow is fixed in the centre, the map turns with the view; shows 60 m round the player, eases out to 85 m while running. "N" on the rim = deeper into the dungeon. Distance under the arrow: "GATE 230 m". |
| Blips | Gate: gold ring, always shown; beyond the rim it sits on the rim with a pointer toward it. Red dots: monsters attacking you or within 25 m (`MapMath.EnemyMetres`). Lairs are not shown. |
| Route | GPS line in gold from the player onto the nearest point of the cavern path, along it to the Gate (`MapMath.Route`); from the hall it runs through the doorway. Rebuilt only after 2 m of movement. |
| Full map | Tap the minimap (laptop **M**; M / Esc / CLOSE / tap outside closes). Whole hall + cavern fitted to the screen, north-up, player arrow, Gate, route, legend; drag to pan, pinch or mouse wheel to zoom (1–5×). Pauses the game like GTA, **unless a monster is attacking or the boss is engaged**. |
| Fog of war | 4 m cells; everything within 20 m of where the player walked is revealed for good (saved in `SaveData.mapFog`). Unexplored ground is dark on the full map, but the Gate and its route always show. The minimap has no fog (a radar sees round you). |
| Boss realm | Its own map (the realm's floor, no fog): the boss is the red goal while it lives, then the gold EXIT portal; a straight line to it. |
| First run | After the tutorial the System says once: "Gold line = the way to the Gate. Tap the map to open it." |

## 4. Controls
Landscape only (left and right). There is no AR: the phone's movement does nothing. All controls are on-screen; the laptop keys mirror them.
| Touch | Laptop | Action | Notes |
|---|---|---|---|
| Move stick (floating, lower-left 45 % of the screen) | WASD | Walk / run through the hall and the boss realm | Dead zone, proportional to 2.2 m/s, full push runs at 4 m/s (§3.5) |
| Drag on the right side | Right (or left) mouse drag | Look | 0.15°/px at 400 dpi, scaled by dpi; pitch ±70°; touches that start on a button never look; multitouch |
| **ATTACK** (bottom-right corner, 240 px) | Left click | Punch / weapon attack; holding repeats | 1.4 m reach (+0.3 m with a weapon), 40° facing, 12 stamina, cooldown from AGI (§3.3) |
| **BLOCK** (left of ATTACK, 160 px) | Hold Space | Block while held | −80% damage (−100% vs Shard Burst), costs stamina per hit (§3.3) |
| **DODGE** (above BLOCK, 150 px) | Left Shift | Dash 2.2 m in 0.25 s along the stick, backward when idle | 20 stamina, 0.2 s invulnerable, 0.6 s cooldown; drops block |
| **POTION** (above ATTACK, shows the count) | F | Drink potion | 40% max HP, 3 s cooldown |
| **BAG** / **STATUS** (top right) | B | Weapons and merge / stats | |
| Minimap (top left) | M | Full dungeon map (§3.7) | Esc closes it too |

Buttons shrink and brighten while held and show a dark cooldown wedge. Skills (swipes) are gone from the slice; later skills get their own buttons.

### 4.1 Tutorial (first run; skipped on later runs)
For a six-year-old: one thing at a time, learned by doing it, in the hall's start area before any monster spawns. A big card at the top centre shows an animated icon drawn from UI shapes and **at most six words**, and a bobbing gold arrow points from the card at the real control (the button it names, or the stick / look area); that control pulses. The step waits until the player does it, then a big green check, then the next. Nothing can hurt the player. If a step takes over 25 s a small SKIP appears. The tutorial never tells the player to go to the portal.

| # | Card (touch / laptop) | Icon | Done when |
|---|---|---|---|
| 1 | "Move with the stick" / "Move: stick or WASD" | stick knob circling | reach a glowing spot 4 m ahead |
| 2 | "Drag the screen to look" / "Drag or right-click to look" | fingertip dragging | turned 120° in total |
| 3 | "Tap ATTACK!" / "Tap ATTACK or click!" | finger tapping, ring pops | 3 hits land on a training crystal 1.6 m ahead (dots show 1/3, 2/3) |
| 4 | "Hold BLOCK!" / "Hold BLOCK or Space!" | finger held, ring fills | blocking when a slow shard (1.8 m/s) from a crystal 4 m away arrives |
| 5 | "Tap DODGE at the red mark!" / "DODGE (Shift) at the red mark!" | dot hops out of a red circle | outside a 1 m red circle (drawn under you) when the slow slam lands 2.5 s later |
| 6 | "Drink a potion!" | red bottle | press the throbbing POTION (HP is set to 60% first). This unlocks potions and Skill Points |
| 7 | "Beat monsters. Get their weapons!" | — | 6 s, or 3 m walked |

### 4.2 Screen layout
All HUD positions come from `ScreenLayout` (CanvasScaler 1920×1080, match 0.5, inside the safe area) and are re-applied when the screen size changes. Landscape only.
- **Top-left:** level, HP, stamina, XP (470×200); the round minimap (260) 12 px under it: (24, 584) at 1920×1080, (24, 470) on a 2400×1080 phone (canvas 2147×966).
- **Top-centre:** boss / target bar (up to 860 wide), loot cards under it. The tutorial card uses the same space (those are hidden during the tutorial).
- **Top-right:** BAG (150×118) with STATUS to its left, the quest (430×150) under them, the debug POV button under the quest.
- **Centre:** crosshair; damage flashes above it; "BLOCKING" under it.
- **Centre-low:** System messages, one band between the stick and the buttons (up to 900 wide), grow to fit (font shrinks first) and let touches through.
- **Bottom-left:** move stick (zone = lower-left 45 % × 55 %, but never above 10 px under the minimap; rest position 70, 60).
- **Bottom-right:** ATTACK 240 (right 290, bottom 50), BLOCK 160 to its left, DODGE 150 above BLOCK, POTION 150×130 above ATTACK.
EditMode tests check that nothing overlaps at 1920×1080, 2400×1080 (20:9), a notched 20:9 and a 4:3 tablet, that messages and the tutorial card cover no HUD element, and that thumb targets are at least 120 px.

## 5. Stats (exact effects)
Base at Level 1: all five stats = 5. **+3 free stat points per level** (full heal on level-up).

| Stat | Formula (implemented in `StatCoefficients` / `DerivedStats`) | Value at 5 |
|---|---|---|
| **Strength** | PhysicalPower = 4 + 2·STR | 14 |
| **Agility** | AttackCooldown = max(0.25, 0.8 − 0.02·AGI) s; adds 0.5% crit per point. (DodgeDistance is unused since the boss rework.) | 0.70 s |
| **Vitality** | MaxHP = 50 + 10·VIT + 5·(Level−1); Defense = VIT; Guard (BlockReduction) = min(0.8, 0.4 + 0.01·VIT) lowers the stamina a blocked hit costs; out-of-combat HP regen 0.2·VIT/s (post-slice) | 100 HP / 5 / 45% |
| **Intelligence** | MaxMana = 20 + 8·INT; ManaRegen = 0.5 + 0.1·INT /s; SpellPower = 2·INT | 60 / 1.0/s / 10 |
| **Perception** | CritChance = min(0.6, 0.02 + 0.005·AGI + 0.01·PER); CritMultiplier = 1.5 + 0.01·PER; TelegraphBonus = min(0.3, 0.02·PER) s: the boss stops tracking you this much earlier before each hit | 9.5% / 1.55× / +0.10 s |

## 6. Damage formula
```
mitigation = 100 / (100 + max(0, defense))
damage     = max(1, round( attackPower × skillMultiplier × variance(0.9–1.1)
                           × mitigation × (crit ? critMultiplier : 1)
                           × (blocked ? 1 − blockReduction : 1) ))
```
- Player punch: attackPower = PhysicalPower, skillMultiplier = 1.0. Later weapons add flat power and a multiplier.
- Spells: attackPower = SpellPower + weapon magic, multiplier per skill.
- Boss attack: attackPower = BossDef.attack × hit damage multiplier × Rank.attackMultiplier. Target defense = player Defense. Blocking is applied after the formula (§3.3).
- Rank gap (post-slice): if Gate rank is more than 1 above the player's cleared rank, monsters get +25% damage. The danger warning says so.
- Example: punch at STR 5 against Shardmaw (def 4), no crit: 14 × 0.96 ≈ **13**; during a stagger ×2 ≈ **27**. Shardmaw Swipe (22) against VIT 5: 22 × 0.952 ≈ **21**, blocked **4**.

## 7. XP curve
`XpToNext(L) = round(80 · L^1.5 + 20 · L)`. Configured in the `XpCurve` ScriptableObject (a = 80, exponent = 1.5, b = 20).

| L→L+1 | XP | Cumulative | | L→L+1 | XP | Cumulative |
|---|---|---|---|---|---|---|
| 1 | 100 | 0 | | 11 | 3139 | 12514 |
| 2 | 266 | 100 | | 12 | 3566 | 15653 |
| 3 | 476 | 366 | | 13 | 4010 | 19219 |
| 4 | 720 | 842 | | 14 | 4471 | 23229 |
| 5 | 994 | 1562 | | 15 | 4948 | 27700 |
| 6 | 1296 | 2556 | | 16 | 5440 | 32648 |
| 7 | 1622 | 3852 | | 17 | 5947 | 38088 |
| 8 | 1970 | 5474 | | 18 | 6469 | 44035 |
| 9 | 2340 | 7444 | | 19 | 7006 | 50504 |
| 10 | 2730 | 9784 | | 20 | 7555 | 57510 |

Boss XP = baseXp × Rank.xpMultiplier. Shardmaw gives 100, exactly Level 2; Azure Shardmaw gives 180.
The level cap is 100. Ranks expect roughly: E 1–5, D 5–12, C 12–22, B 22–35, A 35–50, S 50–65, SS 65–78, SSS 78–88, SSS++ 88–96, CATACLYSM 96–100.

## 8. Progression and unlock schedule
| Trigger | Unlock (System text keeps future content hidden) |
|---|---|
| Start | Fists, HUD (HP, XP, Level, Quest), title "The Nameless" |
| First boss kill (or kill #2 of any kind) | Inventory, Recovery Potion ×1, Skill Points (+1, then +1 per level) |
| Level 2 | Stat allocation (+3 per level from here on) |
| First Gate cleared | Title "Gate Survivor". Gate board (D unlocked when Level ≥ 5) |
| Level 4 | Weapon slot: **Rusted Knuckle-Wraps** → **Ironbound Gauntlets** (fist line). Mana bar becomes visible |
| Level 6 | First generic skills (swipe): *Surge Step* (dash-strike), *Iron Breath* (heal over time) |
| Level 8 | Pick-up weapons: short blade, baton (generic) |
| **Level 10 + first C-rank Gate cleared** | **Class Trial** (surprise, see §11) |
| Level 25 / 50 / 75 | Ultimate / Evolution I / Evolution II |
| Level 90+ | Mastery: borrow one passive from every other class, so the hero becomes "master of everything" |

Titles give small passives (for example *Gate Survivor*: +2% max HP). You equip one at a time.

## 9. Gate ranks — level design, monsters, bosses
All Gates are designed for a cleared **2×2 m** area with the portal 2 m ahead. Enemies never need to path behind the player more than 1.5 m. Sessions are short, and boss Gates have a mid-fight "breather" where time stops and the System talks.

| Rank | Portal colour (emissive) | Danger warning (System) | Layout / design focus | Mobs (crystal-shard family) | Boss | Session | Mult HP/ATK/XP |
|---|---|---|---|---|---|---|---|
| **E** | Pale cyan `#7FE3FF` | "Low threat. Survival probable." | 1 Gate, walk through, boss realm, one boss: learn step, block, punish | (none in the slice) | **Shardmaw** (§3.2) — hunched black-glass giant. Swipes and slams are stepped out of, the shard burst is blocked, staggers are punished | 3–4 min | 1 / 1 / 1 |
| **D** | Verdant green `#3DFF8A` | "Moderate threat. Injury likely." | 2 waves, 2 mobs at once, first elite (glowing aura) | Thornback Crawler, Moss-Glass Stalker, Splinter Imp (ranged shard spit) | **Verdigris Matron** — spawns Imps. Kill the egg-crystals first | 4 min | 1.8 / 1.5 / 1.6 |
| **C** | Cobalt blue `#2F7BFF` (ice / lightning) | "Significant threat. Do not engage alone." | 2 portals (left and right). Spatial audio cues. Flanking | Frostfang Prowler, Volt Wisp (flying), Rimeshell Brute | **Stormcrown Drake** — blue crystalline dragon head with lightning cracks. Floor lines show the strike path, so step out of them | 5 min | 3.2 / 2.3 / 2.6 |
| **B** | Violet `#A35CFF` | "Severe threat. Survival not guaranteed." | Floor hazards (decal circles), casters behind melee | Hex Lantern (caster), Prism Knight, Gloom Moth | **The Faceted Warden** — reflects punches unless hit from the side (you walk around it) | 5–6 min | 5.5 / 3.5 / 4 |
| **A** | Amber `#FFB02E` | "Extreme threat. Bureau-level response required." | Verticality: flyers dive from above (look up). Mini-boss mid-Gate | Sunshard Harrier, Amber Golem, Cinder Acolyte | **Aurelion Pyre-Serpent** — gold-cracked serpent circling the room | 6 min | 9 / 5 / 6.5 |
| **S** | Lava red `#FF3B1F` | "Catastrophic threat. Evacuate surroundings." | Boss arena with 3 phases and a breather between phases | Magma Ravager, Ember Hound pack, Slag Priest | **Infernal Shard-Wyrm** — red lava-cracked obsidian dragon head (key art). Lava cracks spread on the floor and you stay off them | 7–8 min | 15 / 7.5 / 10 |
| **SS** | Blood crimson `#B0002A` | "Calamity class. Probability of death: high." | 3 portals, timed objectives (seal portals by holding block near them) | Crimson Reaver, Hemoshard Swarm, Choir Zealot (human) | **Hollow Choir Cantor** — human boss with crystal halo. Interrupt the chant with crits | 7 min | 24 / 11 / 15 |
| **SSS** | Royal gold `#FFD54A` | "Sovereign class. The System cannot calculate your survival." | "Corrupted room": crystal growth decals, room shrinks to 1.5×1.5 m safe zone | Gilded Colossus, Sovereign Hound, Crownless Knight | **The Gold-Eyed Sovereign** — gold-cracked dragon head with a crown of shards | 8 min | 38 / 16 / 22 |
| **SSS++** | Prismatic white (hue-cycling) | "ERROR. ERROR. Threat exceeds the scale." | Phases change element (red / blue / gold). Mirror of your class | Prism Revenant (all elements), Echo of Riven (your clone) | **Mirror Ascendant** — fights with your own build and skills | 8 min | 60 / 24 / 32 |
| **CATACLYSM** | Void black with ultraviolet `#7A00FF` rim | "CATACLYSM. There is no warning. There is only the end." | The whole room becomes the tower heart. Multi-phase with 2 breathers. Short 2D interludes | Dawnless Spawn, fragments of every earlier boss | **Vel'Zahrun, the Last Dawn** — colossal obsidian dragon whose cracks cycle through every rank colour | 3 × 4 min | 100 / 35 / 50 |

Elites: +60% HP, aura glow, +1 telegraphed attack. Each boss has a slow, readable telegraph (≥0.9 s) so a touch player can react.

## 10. Classes (hidden in-game until the Class Trial)
Each class has 3 branches with 4 nodes each (1–3 ranks per node, paid with skill points), an ultimate at Level 25, Evolution I at Level 50 and Evolution II at Level 75.

### 10.1 Arcanist — spells and relics
| Branch | Nodes |
|---|---|
| Glyphcraft | Arc Bolt (swipe, 1.6× SpellPower) → Rune Chain (bounces ×3) → Overglyph (+20% spell crit) → Sigil Mine (floor trap) |
| Relics | Relic Slot I → Relic Resonance (+10% per equipped relic) → Relic Slot II → Shatter Relic (consume for a burst) |
| Aether | Mana Well (+25% mana) → Phase Ward (mana shield) → Echo Cast (10% double cast) → Silence Field |
| **Ultimate** | **Starfall Codex** — draw a circle with a swipe. 8 meteors hit the area (6× SpellPower) |
| Weapons | Ash Wand → Lattice Staff → Orrery Focus (relic catalyst) |
| Evolution | I: **Runesovereign** (two spells at once). II: **Archon of Glyphs** (permanent glyph orbit) |

### 10.2 Gravecaller — bind defeated monsters
| Branch | Nodes |
|---|---|
| Binding | Soul Tether (hold on a corpse to recruit it, max 2) → Wider Tether (max 4) → Elite Binding → Boss Echo (one weakened boss) |
| Legion Craft | Shard Infusion (spend skill points to give minions +HP/ATK) → Gear Minions (equip items) → Evolve Minion (Shardling → Shardhound) |
| Command | Rally (swipe up, minions focus target) → Sacrifice (detonate minion) → Hollow Swap (swap places with minion = dodge) |
| **Ultimate** | **Grave Tide** — every minion turns into an empowered spectral form for 12 s |
| Weapons | Bone Lantern → Tether Scythe → Requiem Bell |
| Evolution | I: **Legion Warden** (+2 minion cap, shared HP). II: **Sovereign of Echoes** (minions keep boss skills) |

### 10.3 Warbreaker — heavy melee
| Branch | Nodes |
|---|---|
| Ruin | Heavy Swing (charged tap) → Quake Stomp (swipe down AoE) → Armor Crack (−defense) → Execution (×3 below 20% HP) |
| Fury | Rage meter → Bloodlust (+atk speed while raging) → Unstoppable (no stagger) |
| Iron | Thick Hide (+10% HP) → Second Wind → Juggernaut (block reflects 20%) |
| **Ultimate** | **Worldbreaker** — leap and slam. Splits the floor with a shockwave line (10× PhysicalPower) |
| Weapons | Iron Cleaver → Twin-Head Maul → Tectonic Greatblade |
| Evolution | I: **Titanborn**. II: **Calamity Fist** (back to fists, but each punch is an AoE) |

### 10.4 Nightstalker — speed, stealth, crits
| Branch | Nodes |
|---|---|
| Edge | Twin Slash (fast taps) → Bleed → Weak Point (crit ×+0.3) → Finisher Mark |
| Veil | Shadowveil (swipe: 3 s stealth, monsters lose you) → Ambush (+100% crit from stealth) → Smoke Step (dodge leaves decoy) |
| Tempo | Quickstep (−0.05 m dodge distance) → Afterimage (perfect dodge → free crit) → Haste |
| **Ultimate** | **Thousand Cuts Eclipse** — time slows. 12 auto-targeted crits |
| Weapons | Twin Kunai → Crescent Daggers → Eclipse Fangs |
| Evolution | I: **Duskblade**. II: **Night Absolute** (stealth on every perfect dodge) |

### 10.5 Aegis — tank, shields, counters
| Branch | Nodes |
|---|---|
| Bulwark | Tower Guard (+15% block) → Shield Bash (swipe forward) → Stalwart (block without stamina loss) |
| Counter | Parry (block within 0.2 s of a hit = stagger) → Riposte (parry → 2× hit) → Retribution Aura |
| Sanctum | Barrier Dome (place on floor) → Mend Pulse → Last Stand (survive at 1 HP once) |
| **Ultimate** | **Unbroken Bastion** — 8 s invulnerable wall. All blocked damage is stored and released |
| Weapons | Kite Shield + Short Sword → Bastion Wall → Aegis of Dawn |
| Evolution | I: **Bastion Lord**. II: **Eternal Rampart** (allies and minions share the shield) |

## 11. Class Trial (surprise milestone)
- **Trigger:** Level ≥ 10 **and** first C-rank Gate cleared. The next Gate the player opens is hijacked: the portal flickers white and black and the System window corrupts ("ERR—HIDDEN QUEST DETECTED").
- **Secrecy:** no class names, icons or strings ship in the base client's UI tables. Class data lives in a separate Addressables group, which is downloaded or loaded only when the trigger fires. Before then the System only says "Your potential is unwritten."
- **Design:** 5 crystal pillars rise around the player, one per discipline, each with a 45 s challenge:
  - Rune pillar: punch glowing glyphs in order (Arcanist)
  - Grave pillar: a defeated monster rises and the player chooses to "bind" it (Gravecaller)
  - Ruin pillar: break an armoured golem fast (Warbreaker)
  - Shadow pillar: dodge 6 strikes without being hit (Nightstalker)
  - Ward pillar: block a 10-hit combo (Aegis)
- **Recommendation:** the System tracks hidden playstyle stats (punch share, block share, dodge rate, potion use, stat distribution) and highlights one pillar. The player may choose any pillar they completed.
- **Outcome:** class chosen. Title "The Unwritten", class weapon, 3 skill points refunded into the new tree. The other four stay reachable much later through the Mastery layer.

## 12. Economy and items (slice and near term)
| Item | Effect | Source |
|---|---|---|
| Recovery Potion | +40% max HP, 3 s cooldown | Unlock grant (×1), E/D drops 25% |
| Mana Draught | +50% mana | D+ drops |
| Crystal Shard (E…CATACLYSM) | Crafting and minion upgrades | Every kill (slice: Glass Shard Fragment from Shardlings) |
| Gate Key | Re-enter a cleared rank | Quests |

## 13. Comfort rules (design constraints)
- Break reminder every 10 minutes. Gates are 8 minutes or less.
- The game saves when the app goes to the background (the OS pauses it).
- Telegraphs of at least 0.9 s, plus the Perception bonus; every hit can be dodged with the DODGE button or blocked.
- No strobing. The flashes in the portal-tear effect stay below 3 Hz.
