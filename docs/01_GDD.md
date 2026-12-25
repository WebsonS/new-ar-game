# MONARK X AR — Game Design Document (v0.1)

> Status: design draft. Nothing in this document has been tested on a device. All names, characters, monsters, UI and story are original.

## 1. Pitch
A mobile AR action RPG in which your real room becomes the battlefield. You start as a nobody with bare fists. A voice that calls itself **the System** chooses you, and Gates start tearing open in your home. Every fight, stat point and hidden trial pushes you up the ranks, from E to CATACLYSM, until you master every discipline.

| Pillar | Meaning in play |
|---|---|
| Your room is the dungeon | Portals anchor to your floor. Monsters walk across your carpet. You dodge by physically stepping. |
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
| # | Scene / state | What happens | Player input | Exit condition |
|---|---|---|---|---|
| 1 | **Intro — dream** | Black screen. Breathing audio. Faint dream text ("A tower of black glass…"). | none | about 5 s |
| 2 | **Intro — wake (real room)** | The eyelids (two black bars) open twice with blur, then fully open. The player's own room appears through the camera. **No System yet.** | none | about 4 s |
| 3 | **PlaneScan (quiet)** | Plain hint text, not the System: "Look down at the floor around you…" No plane visualiser, so the room looks normal. | move phone | floor plane found |
| 4 | **Safety** | Modal: clear 2×2 m, check the surroundings, no stairs or glass, take breaks. Button "My area is clear". | tap | confirm |
| 4a | **Reality break** | About 2.5 s of calm. Then a soft flicker (under 3 Hz), a low hum, glowing cracks spreading across the view, and a growing tremor. The current camera frame **shatters into glass shards** that fall away to black. | none | about 6 s |
| 4b | **Faint → wake in the Gate** | The eyes roll shut. While the screen is black, a **dungeon shell** is built around the real floor: obsidian pillars and walls 3.4 m out, a low ceiling, crystal veins and fog. There is no floor mesh, so the real floor and nearby objects stay visible, dimmed by 30%. The player wakes again with a shorter blink. | none | about 4 s |
| 5 | **System hello (first time)** | System: "…You are awake. Good." → "Player detected. You have been selected. You are inside a Gate. Survive, and you may leave." | tap to skip typing | auto |
| 6 | **PortalOpen** | 2 m ahead a vertical crack tears open, then widens into a 2.2 m Gate (pale-cyan, E-rank). Danger warning shown. Quest: **"Survival Quest: Defeat the intruders (0/3)"** with [Accept]. | tap Accept | accept |
| 7 | **Combat** | Monsters come out one at a time: Shardling → Glasshorn Skitter → Cinderjaw Whelp. Tutorial prompts on the first punch, block and telegraph. | tap, hold, swipe (shows Locked), step | 3 kills or HP 0 |
| 7a | Kill #1 | "+40 XP" | | |
| 7b | Kill #2 | **Unlock:** Inventory, Recovery Potion ×1 (button appears), Skill Points (+1) | | |
| 8 | **LevelUp** | Kill #3 → Level 2. Time freezes and the Status window opens. Allocate **3 stat points**. | +/− and Confirm | Confirm or Later |
| 9 | **Results** | "GATE CLEARED" with kills, XP, time and title "Gate Survivor". Buttons: Enter Again / Reset Progress. | tap | |

Returning players skip 4a and 4b and wake straight into the dungeon.

Failure path: HP reaches 0 → "You have fallen" → Results (failed) → Enter Again (full heal, same Gate).

### 3.2 Full game loop (after the slice)
`Home (System hub, 2D)` → `Gate board (pick a rank you have unlocked)` → `AR: scan → safety → portal` → `Waves → elite → boss` → `Rewards and Status` → `Home`.
Daily "System Quests" (offline, non-AR, push-ups or steps) give small XP so the game also works without a room.

## 4. Controls
| Input | Action | Notes |
|---|---|---|
| Tap | Punch (later: weapon light attack) | Aims from screen centre, 2.0 m reach, 25° aim assist cone, cooldown from AGI |
| Hold (≥0.25 s) | Block | Damage × (1 − BlockReduction) |
| Swipe | Skill (direction picks one of 4 slots later) | Locked in the slice |
| Physically step | Dodge | Telegraphed attacks lock your position when the wind-up starts. Moving more than DodgeDistance before the strike makes it miss. |
| Potion button | Drink potion | 40% max HP, 3 s cooldown |
| Editor | LMB = touch, WASD = step, RMB-drag = look, Space = block, Q = swipe, F = potion | |

## 5. Stats (exact effects)
Base at Level 1: all five stats = 5. **+3 free stat points per level** (full heal on level-up).

| Stat | Formula (implemented in `StatCoefficients` / `DerivedStats`) | Value at 5 |
|---|---|---|
| **Strength** | PhysicalPower = 4 + 2·STR | 14 |
| **Agility** | AttackCooldown = max(0.25, 0.8 − 0.02·AGI) s; DodgeDistance = max(0.30, 0.55 − 0.005·AGI) m; adds 0.5% crit per point | 0.70 s / 0.525 m |
| **Vitality** | MaxHP = 50 + 10·VIT + 5·(Level−1); Defense = VIT; BlockReduction = min(0.8, 0.4 + 0.01·VIT); out-of-combat HP regen 0.2·VIT/s (post-slice) | 100 HP / 5 / 45% |
| **Intelligence** | MaxMana = 20 + 8·INT; ManaRegen = 0.5 + 0.1·INT /s; SpellPower = 2·INT | 60 / 1.0/s / 10 |
| **Perception** | CritChance = min(0.6, 0.02 + 0.005·AGI + 0.01·PER); CritMultiplier = 1.5 + 0.01·PER; TelegraphBonus = min(0.3, 0.02·PER) s added to every enemy wind-up | 9.5% / 1.55× / +0.10 s |

## 6. Damage formula
```
mitigation = 100 / (100 + max(0, defense))
damage     = max(1, round( attackPower × skillMultiplier × variance(0.9–1.1)
                           × mitigation × (crit ? critMultiplier : 1)
                           × (blocked ? 1 − blockReduction : 1) ))
```
- Player punch: attackPower = PhysicalPower, skillMultiplier = 1.0. Later weapons add flat power and a multiplier.
- Spells: attackPower = SpellPower + weapon magic, multiplier per skill.
- Monster attack: attackPower = MonsterDef.attack × Rank.attackMultiplier. Target defense = player Defense.
- Rank gap (post-slice): if Gate rank is more than 1 above the player's cleared rank, monsters get +25% damage. The danger warning says so.
- Example: punch at STR 5 against a Shardling (def 2), no crit: 14 × 1 × 0.98 ≈ **14**. Shardling (atk 8) against player VIT 5, blocking: 8 × 0.952 × 0.55 ≈ **4**.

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

Monster XP = baseXp × Rank.xpMultiplier. E-rank mobs give 40, so the slice's 3 kills give 120 XP → Level 2 on kill #3.
The level cap is 100. Ranks expect roughly: E 1–5, D 5–12, C 12–22, B 22–35, A 35–50, S 50–65, SS 65–78, SSS 78–88, SSS++ 88–96, CATACLYSM 96–100.

## 8. Progression and unlock schedule
| Trigger | Unlock (System text keeps future content hidden) |
|---|---|
| Start | Fists, HUD (HP, XP, Level, Quest), title "The Nameless" |
| Kill #2 (total) | Inventory, Recovery Potion ×1, Skill Points (+1, then +1 per level) |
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
| **E** | Pale cyan `#7FE3FF` | "Low threat. Survival probable." | 1 portal, 1 mob at a time, learn punch, block and step | Shardling (hound), Glasshorn Skitter (fast beetle), Cinderjaw Whelp (tough lizard) | **Obsidian Maw** — a giant crystal head on the floor. Bite telegraphs and you step aside. Shard rain is blocked by holding block | 3–4 min | 1 / 1 / 1 |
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
| Crystal Shard (E…CATACLYSM) | Crafting and minion upgrades | Every kill |
| Gate Key | Re-enter a cleared rank | Quests |

## 13. Comfort and safety rules (design constraints)
- Safety screen before every AR session. Re-shown if the app was backgrounded for more than 5 minutes.
- Break reminder every 10 minutes. Gates are 8 minutes or less.
- Tracking lost → game pauses automatically.
- Stepping more than 1.5 m from the start position → "Stay inside your cleared area" warning.
- No required step longer than about 0.6 m. No backwards running. Telegraphs of at least 0.9 s, plus the Perception bonus.
- No strobing. The flashes in the portal-tear effect stay below 3 Hz.
