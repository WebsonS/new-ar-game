# MONARK X AR — Game Design Document (v0.1)

> Status: design draft. Nothing in this document has been tested on a device. All names, characters, monsters, UI and story are original.

## 1. Pitch
A mobile AR action RPG in which your real room becomes the battlefield. You start as a nobody with bare fists. A voice that calls itself **the System** chooses you, and Gates start tearing open in your home. Every fight, stat point and hidden trial pushes you up the ranks, from E to CATACLYSM, until you master every discipline.

| Pillar | Meaning in play |
|---|---|
| Your room becomes the dungeon | A sealed hall replaces your room, placed on your floor. You roam it with a stick and dodge by physically stepping. |
| Numbers you can feel | Every stat point changes something measurable: punch damage, cooldown, dodge distance, warning time. |
| Secrets in the System | The UI hides what you have not earned. Classes do not exist until the Class Trial reveals them. |
| Short, safe sessions | 3–8 minute Gates, a cleared 2×2 m area, break reminders, and a pause when tracking is lost. |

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
**Safety → one wake-up inside a sealed dungeon hall → roam (stick), fight roaming monsters if you choose → walk into the Gate 5–6 steps ahead → closed arena → boss → back in the hall in front of a new Gate, monsters one tier harder.**

| # | Scene / state | What happens | Player input | Exit condition |
|---|---|---|---|---|
| 1 | **Safety** (over the camera view) | Short screen: about 2×2 m clear, you travel with the on-screen stick, small real steps dodge, keep away from stairs / windows / roads, breaks every 10 min. | tap | confirm |
| 2 | **Floor** (quiet hint) | "Point your phone at the floor and move it slowly." Plain text, not the System. After 15 s without a floor plane the floor is assumed 1.45 m below the phone. | move phone | floor found |
| 3 | **Intro — the one wake-up** | The view fades to black. While it is black the **dungeon hall** is built around the player and the real room is switched off (no camera feed). Heartbeat and breathing, one dream line, red light through closed lids, two heavy half-blinks, double vision, focus: the player is **already inside the hall**. There is no second faint and no real-room wake. | none | about 9 s |
| 4 | **The System speaks** | "…You are awake. Good." → "Player detected. You have been selected." → "You are inside a sealed dungeon. A Gate has opened ahead of you." → how to move, that monsters only attack when you get close or strike first, walk into the Gate when ready. Returning players: "Welcome back". | tap to skip typing | auto |
| 5 | **Explore** (the hall) | A sealed stone hall about 24 × 36 m (§3.5). The Gate stands about 4.5 m ahead (5–6 steps). 2–3 roaming monsters live at lairs 14–28 m away. HUD: move stick, HP / stamina, compass arrow + distance to the Gate, target bar while a monster fights you. | stick, steps, tap, hold | walk into the Gate |
| 6 | **Gate** | Crossing the Gate's plane inside its rim → bright whiteout + rush of air. The hall is hidden and a **closed arena** is built around the player, facing the way they walked. | walk | crossing |
| 7 | **Boss fight** | **Shardmaw** (§3.2) exactly as before: physical stepping inside the arena (no stick), the arena boundary darkens past 1.3 m. | tap, hold, step | boss dies or HP 0 |
| 8 | **Rewards / LevelUp / Results** | XP, first-kill unlocks, level-up stat allocation, "GATE CLEARED". | | CONTINUE |
| 9 | **Back in the hall** | Whiteout, the arena is gone and the player stands 2.2 m in front of the Gate. After a clear: the next Gate (next `GateRankDefinition` in `GameContent`, cycling) tears open in the same place and every hall monster respawns **one tier harder (×1.35 HP and damage per cleared Gate)**. | | |

Failure paths: HP 0 against the boss → "You have fallen" → RETURN TO THE HALL (in front of the same Gate) or RESET PROGRESS. HP 0 in the hall → GET UP (full heal at the hall start, monsters back in their lairs) or RESET PROGRESS.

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

**Behaviour.** It keeps the player at **1.6–2.2 m** (approaches if further, backs off if closer, otherwise circles and changes direction every 2–4 s). After 1–2 s of stalking (0.6× that in phase 2) it picks an attack usable at the current distance, by weight, **never the same attack twice in a row**. It turns to track the player during the wind-up and **stops turning 0.35 s before each hit** (plus the player's Perception bonus), so a late step to the side makes it miss. The hit lands if the player's body (`PlayerTarget.Position`) is inside the attack's zone, measured from where the boss stood when it committed, at any moment of the active window. There are **no invincibility frames**: punching in front of it during an active window gets you hit.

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
| Arena boundary | Past **1.3 m** from the arena centre the screen darkens progressively, the System says "Return to the arena" and the boss pauses. At **1.7 m** it is nearly black. |

### 3.4 Full game loop (after the slice)
`Home (System hub, 2D)` → `Gate board (pick a rank you have unlocked)` → `AR: scan → safety → walk through the Gate` → `Arena boss (higher ranks: a short elite fight first)` → `Rewards and Status` → `More Gates or Home`.
Daily "System Quests" (offline, non-AR, push-ups or steps) give small XP so the game also works without a room.

### 3.5 The dungeon hall and its roaming monsters
**Hall.** `Art/DungeonHall/DungeonHall.fbx` (imported by MonarkX → Import Boss and Arena Art): origin = where the player stands on the floor, +Z = the way they face. `COL_*` meshes become MeshColliders with their renderers off; `T_<Set>_<Map>.png` sets become one URP material each; `DungeonHall_layout.json` gives the portal, lair centres, bounds, lights, fog and ambient. Without the art a procedural hall of the same size (walls, ceiling, pillar rows, rune circles at the lairs) is used. In AR the hall is placed on the detected floor where the player stands and fully hides the real room (opaque floor, walls and ceiling, camera feed off). It is not an ARAnchor: the stick moves the XR Origin, and anchors would travel with it.

**Movement.** On-screen stick, bottom left (floating: the base appears under the thumb), 18% dead zone, 2.2 m/s at full tilt in the direction the camera faces. Real steps still move the player (that is how you dodge). Every frame the whole move (steps + stick) is swept as a 0.25 m capsule against the hall's colliders, so nothing walks through walls or pillars. Look = the phone's orientation (laptop: right mouse drag). Tap = punch and hold = block anywhere that is not UI; touches that start on the stick never punch.

**Monsters (RPG discovery, nothing attacks automatically).** One monster per lair (`MonsterDefinition`, `GameContent.monsters`, cycled over the lairs).

| Rule | Value |
|---|---|
| Passive | Idles, sniffs (nose to the floor) and wanders to random points within **4 m** of its lair. Ignores the player. |
| Aggro | Only when the player comes within **4 m** (`aggroRadius`) or punches it, and only if it can take the hall's **aggro token**: one aggressive monster at a time, the others keep ignoring you. |
| Fight | Alert roar (hyper-armour), then the boss's Souls rules through the shared `Combatant` component: stalks at its preferred distance, telegraphs (cracks brighten, floor marker, sound), stops turning before each hit, hit zones, poise and stagger, your stamina and block. |
| Leash | More than **10 m** from its lair, or the player more than 10 m away: it gives the token back, walks home and heals to full. |
| Death | XP (× tier), loot dropped as glowing shards you walk over ("Obtained: X" from the System), codex entry unlocked on the first kill (BAG → Codex), kills count toward the Inventory/Potion unlock. |
| Tier | After each cleared Gate: HP, damage and poise × **1.35** per clear (×1.35, ×1.82, ×2.46…), XP × the same. The name shows "Tier II", "Tier III"… |

**Shardling** (the first roamer, `Monster_Shardling`). Personality: curious, skittish and territorial; it sniffs at glowing runes, hoards broken glass and circles warily before it commits. Backstory: splinters that break off a Shardmaw when it forces its way through a Gate, each guarding the patch of floor where it fell, waiting to grow back into the giant it came from. Model: the Shardmaw model at 0.45× (1.17 m) with blue cracks until its own model lands (`Art/<Name>/<Name>.fbx` + `README_timings.json`, clips Idle, Wander, Alert, Chase, attacks, Hit, Stagger, Death; set `modelName`).

| Stat (tier I) | Value | | Attack | Active (s) | Zone | Range used |
|---|---|---|---|---|---|---|
| HP | 60 | | Swipe R / L | 0.9–1.1 of 1.8 | arc r 1.5 m, its side + front | 0–1.4 m |
| Attack | 9 (≈9 per hit at VIT 5) | | Lunge (slides 1.1 m) | 0.8–1.1 of 2.0 | line 2.2 × 0.7 m, ×1.2 | 1.3–2.4 m |
| Defense / Poise | 1 / 25 (2 punches stagger) | | | | | |
| Move / wander | 1.1 / 0.45 m/s, keeps 1.1–1.5 m | | | | | |
| XP | 25 | | Loot | Glass Shard Fragment ×1–2 (100%), Recovery Potion (12%) | | |

A model's `README_timings.json` (`{"clips":{"Clip":{"length":s,"hits":[[a,b]],"zone":"arc|box|line|radial","range":m,"blockOnly":bool}}}`) overrides the matching attack rows at spawn, and clips with hits that the table lacks become new attacks.

## 4. Controls
| Input | Action | Notes |
|---|---|---|
| Tap | Punch (later: weapon light attack) | 1.4 m reach, 40° facing, 12 stamina, cooldown from AGI (§3.3) |
| Hold (≥0.25 s) | Block | −80% damage (−100% vs Shard Burst), costs stamina per hit (§3.3) |
| Swipe | Skill (direction picks one of 4 slots later) | Locked in the slice |
| Move stick (bottom left) | Walk through the hall, 2.2 m/s | Floating base, dead zone; touches on it never punch (§3.5). Disabled in the boss arena |
| Physically step | Dodge (and walk) | The boss stops turning just before each hit; step out of its zone (§3.2) |
| Potion button | Drink potion | 40% max HP, 3 s cooldown |
| Laptop | WASD or drag the on-screen stick = walk, LMB = touch, RMB-drag = look, Space = block, Q = swipe, F = potion | |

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
| **E** | Pale cyan `#7FE3FF` | "Low threat. Survival probable." | 1 Gate, walk through, closed arena, one boss: learn step, block, punish | (none in the slice) | **Shardmaw** (§3.2) — hunched black-glass giant. Swipes and slams are stepped out of, the shard burst is blocked, staggers are punished | 3–4 min | 1 / 1 / 1 |
| **D** | Verdant green `#3DFF8A` | "Moderate threat. Injury likely." | 2 waves, 2 mobs at once, first elite (glowing aura) | Thornback Crawler, Moss-Glass Stalker, Splinter Imp (ranged shard spit) | **Verdigris Matron** — spawns Imps. Kill the egg-crystals first | 4 min | 1.8 / 1.5 / 1.6 |
| **C** | Cobalt blue `#2F7BFF` (ice / lightning) | "Significant threat. Do not engage alone." | 2 portals (left and right). Spatial audio cues. Flanking | Frostfang Prowler, Volt Wisp (flying), Rimeshell Brute | **Stormcrown Drake** — blue crystalline dragon head with lightning cracks. Floor lines show the strike path, so step out of them | 5 min | 3.2 / 2.3 / 2.6 |
| **B** | Violet `#A35CFF` | "Severe threat. Survival not guaranteed." | Floor hazards (decal circles), casters behind melee | Hex Lantern (caster), Prism Knight, Gloom Moth | **The Faceted Warden** — reflects punches unless hit from the side (you walk around it) | 5–6 min | 5.5 / 3.5 / 4 |
| **A** | Amber `#FFB02E` | "Extreme threat. Bureau-level response required." | Verticality: flyers dive from above (look up). Mini-boss mid-Gate | Sunshard Harrier, Amber Golem, Cinder Acolyte | **Aurelion Pyre-Serpent** — gold-cracked serpent circling the room | 6 min | 9 / 5 / 6.5 |
| **S** | Lava red `#FF3B1F` | "Catastrophic threat. Evacuate surroundings." | Boss arena with 3 phases and a breather between phases | Magma Ravager, Ember Hound pack, Slag Priest | **Infernal Shard-Wyrm** — red lava-cracked obsidian dragon head (key art). Lava cracks spread on the floor and you stay off them | 7–8 min | 15 / 7.5 / 10 |
| **SS** | Blood crimson `#B0002A` | "Calamity class. Probability of death: high." | 3 portals, timed objectives (seal portals by holding block near them) | Crimson Reaver, Hemoshard Swarm, Choir Zealot (human) | **Hollow Choir Cantor** — human boss with crystal halo. Interrupt the chant with crits | 7 min | 24 / 11 / 15 |
| **SSS** | Royal gold `#FFD54A` | "Sovereign class. The System cannot calculate your survival." | "Corrupted room": crystal growth decals, room shrinks to 1.5×1.5 m safe zone | Gilded Colossus, Sovereign Hound, Crownless Knight | **The Gold-Eyed Sovereign** — gold-cracked dragon head with a crown of shards | 8 min | 38 / 16 / 22 |
| **SSS++** | Prismatic white (hue-cycling) | "ERROR. ERROR. Threat exceeds the scale." | Phases change element (red / blue / gold). Mirror of your class | Prism Revenant (all elements), Echo of Riven (your clone) | **Mirror Ascendant** — fights with your own build and skills | 8 min | 60 / 24 / 32 |
| **CATACLYSM** | Void black with ultraviolet `#7A00FF` rim | "CATACLYSM. There is no warning. There is only the end." | The whole room becomes the tower heart. Multi-phase with 2 breathers. Short AR segments with 2D interludes | Dawnless Spawn, fragments of every earlier boss | **Vel'Zahrun, the Last Dawn** — colossal obsidian dragon whose cracks cycle through every rank colour | 3 × 4 min | 100 / 35 / 50 |

Elites: +60% HP, aura glow, +1 telegraphed attack. Each boss has a slow, readable telegraph (≥0.9 s) because the player must physically move.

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

## 13. Comfort and safety rules (design constraints)
- Safety screen before every AR session. Re-shown if the app was backgrounded for more than 5 minutes.
- Break reminder every 10 minutes. Gates are 8 minutes or less.
- Tracking lost → game pauses automatically.
- In the arena, more than 1.3 m from its centre → the screen darkens, the System says "Return to the arena" and the boss pauses; nearly black at 1.7 m.
- Travel through the hall is done with the stick; real steps are only small dodges, so a 2×2 m cleared area is enough.
- No required step longer than about 0.6 m. No backwards running. Telegraphs of at least 0.9 s, plus the Perception bonus.
- No strobing. The flashes in the portal-tear effect stay below 3 Hz.
