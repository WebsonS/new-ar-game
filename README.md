# MONARK X — Vertical Slice

A first-person mobile action RPG (Android + iPhone), played in **landscape** with touch controls: a floating move stick on the left, drag to look on the right, and ATTACK / BLOCK / DODGE / POTION buttons. Unity 6 LTS, URP. There is **no AR**: no camera feed, no floor scan, no real-room movement.
You start as a nobody with bare fists, wake up inside a sealed dungeon, and the System starts giving orders.

> **Status: untested.** This code was written without Unity, so nothing here has been compiled, run in the Editor or run on a phone. Expect small fixes on the first import. Report console errors and they will be fixed.

## Docs
| File | Contents |
|---|---|
| `docs/01_GDD.md` | Story, scene flow, controls, all 10 Gate ranks, monsters and bosses, stat formulas, damage, XP table, classes, Class Trial |
| `docs/02_TechPlan.md` | Architecture, folders, save system, ScriptableObjects, input and camera, performance, **iOS from Windows** |
| `docs/03_BlenderAssets.md` | Poly and texture budgets, Blender → Unity pipeline (sculpt, retopo, bake, PBR, LOD, Rigify, FBX), animation and sound lists |

## What the slice contains
One loop: **wake up inside a sealed dungeon hall → first run: a short tutorial → roam the hall, fight its monsters and collect their weapons → walk into the portal at the far end when you feel ready → the boss realm (the boss lives at its far end) → boss → exit portal → back in the hall in front of a new portal, monsters one tier harder.**
1. **One wake-up** (about 9 s): fade from black, heartbeat and breathing, red light through closed eyelids, two heavy half-blinks, double vision, then sharp. You are **already inside the dungeon hall**.
2. **Dungeon hall** (about 24 × 36 m, `Art/DungeonHall/DungeonHall.fbx` or a procedural stand-in), whose far wall opens onto a **177 × 262 m cavern** of rock fields, pockets and 14 monster lairs. The System speaks (two short lines).
3. **Tutorial (first run only)**, in the start area, one thing at a time with a big card (animated icon, ≤ 6 words, a gold arrow pointing at the real button, big green ✓): move to a glowing spot → look around → ATTACK a training crystal 3× → hold BLOCK against a slow shard → DODGE out of a red circle → drink a potion → "Beat monsters. Get their weapons!". Nothing can hurt you; a SKIP button appears if a step takes over 25 s. It never tells you to go to the portal.
4. **Controls** (§3 below). Walls and pillars block you; you slide along them. A **minimap** (top-left, turns with you) always shows the Gate and a gold route to it; tap it (or M) for the full dungeon map with fog of war (GDD §3.7).
5. **Roaming monsters** (Vesk, Skrag, Whelp once imported, else Shardlings) at their lairs, 14–24 m in: they idle, sniff and wander, and ignore you until you come close or hit one. Only one fights you at a time; it gives up beyond 10 m. Souls movement: straight at you, stop at striking range, telegraph, strike, recover, sometimes step back. No circling. Kills drop their weapon and shards, give XP and a codex entry. Empty lairs refill after a while.
6. **Weapons**: the bag holds every weapon you collect; tap one to hold it (it is visible in your right hand). 5 of the same weapon and star merge into one of the next star.
7. **The Gate** (18.4 m tall) stands at the far end of the cavern; explore to find it. Walk into it: whiteout. When a monster attacks from the side or behind, the view swings to it (a red edge arrow if you are dragging the view).
8. **Boss realm**: the hall model again, recoloured in the Gate's colour. The **boss (3–3.5 m tall) lives in its territory at the far end**. It fights when you come within 8 m or hit it; run more than 14 m away and it walks home and slowly heals.
9. **Rewards**: XP, level-up stat allocation, Results, then an **exit portal**: walk into it to return.
10. **Back in the hall** in front of the portal. After a clear the next portal opens and every hall monster respawns ×1.35 HP and damage per clear ("Tier II"…).
11. **Comfort**: no flashing above 3 Hz, 10-minute break reminder.
12. **Save**: JSON (versioned, atomic, `.bak` fallback), including bag, held weapon, cleared Gates and codex. **EditMode tests**: formulas, progression, boss attack selection, poise, stamina, hit zones, aggro, leash, tier scaling, stick dead zone, look, dodge, loot, merge, timings / layout JSON, Souls movement, punch reach, the tutorial steps, the landscape HUD layout (no overlaps at 1920×1080, 20:9 and tablet).

## Project layout
```
Assets/_Project/Scripts/Runtime   MonarkX.Runtime.asmdef   (Core, Logic, Data, Gameplay, UI, Audio)
Assets/_Project/Scripts/Editor    MonarkX.Editor.asmdef    (MonarkX menu: scene builder, art import, phone build, delete save)
Assets/_Project/Tests/EditMode    MonarkX.Tests.EditMode.asmdef
Packages/manifest.json            URP 17.0.3, Input System 1.11.2, uGUI 2.0.0, Test Framework 1.4.5
```
No prefabs or fonts are needed. The UI is built at runtime with uGUI and the built-in `LegacyRuntime.ttf` font. Sounds are synthesized until you assign clips in `GameContent`.
Art is optional: `Art/Shardmaw/Shardmaw.fbx`, `Art/DungeonHall/DungeonHall.fbx` (+ `DungeonHall_layout.json`) and any monster `Art/<Name>/<Name>.fbx` (+ `README_timings.json`), all under `Assets/_Project`, with their PNG texture sets, are used once you run **MonarkX → Import Boss and Arena Art**. Without them the game uses a procedural Shardmaw and a procedural hall.

## 1. Install (Windows)
1. Install **Unity Hub**. Install **Unity 6 LTS (6000.0.x)** with these modules:
   - **Android Build Support** (including **OpenJDK** and **Android SDK & NDK Tools**)
   - **iOS Build Support** (generates the Xcode project; the build itself needs a Mac or cloud, see §6)
2. Clone this repo.

## 2. Open the project
1. Unity Hub → **Add → Add project from disk** → select the repo folder → open with 6000.0.x. Unity may change package versions to the ones verified for your editor patch; that is expected.
2. If asked "enable the new Input System backend?", click **Yes** (the editor restarts).
3. Menu **MonarkX → Create Vertical Slice Scene**. It sets up URP if the project has no pipeline asset, and generates:
   - `Assets/_Project/Data/*` (GameContent, PlayerConfig, XpCurve, Gate ranks, bosses, Recovery Potion, MaterialLibrary)
   - `Assets/_Project/Materials/*.mat` (URP materials, so the shaders are included in builds)
   - `Assets/_Project/Scenes/VerticalSlice.unity`: a light, a plain camera at eye height (1.65 m), the EventSystem and **MonarkX Bootstrap**. It is Build Settings index 0. (If the scene has no camera, the bootstrap creates one.)
4. Menu **MonarkX → Import Boss and Arena Art** (run it again whenever the FBX or PNGs change). It sets up the Shardmaw rig and clips, builds URP materials from the PNG sets, imports `DungeonHall.fbx` (`COL_*` meshes become colliders) and every other `Art/<Name>/<Name>.fbx` as a monster, and links everything into `GameContent`. A dialog lists anything missing; missing art falls back to the procedural versions.

## 3. Controls
The game is landscape only (it turns with the phone, left or right). The canvas is 1920×1080 (match 0.5) inside the safe area.
| Touch (phone) | Laptop (Editor) | Action |
|---|---|---|
| Floating stick: touch anywhere in the lower-left 45 % of the screen; the base appears under the thumb (radius 110) | W A S D | Move: dead zone, then proportional; full push runs (4 m/s) |
| Drag anywhere on the right side (several fingers at once are fine; a touch that starts on a button never turns the camera) | Right (or left) mouse drag | Look: 0.15°/px scaled by screen dpi, pitch ±70° |
| **ATTACK** (big, bottom-right corner); hold to keep attacking | Left click (without dragging) | Attack with the held weapon or fists |
| **BLOCK** (left of ATTACK); hold | Hold Space | Block |
| **DODGE** (above BLOCK) | Left Shift | Dash 2.2 m in 0.25 s along the stick (backward if the stick is idle); 20 stamina, 0.2 s invulnerable, 0.6 s cooldown |
| **POTION** (above ATTACK), shows the count | F | Drink a potion |
| **BAG** / **STATUS** (top right) | B | Bag (tap a tile to hold it, MERGE when you have 5) / stats |
| Minimap (top left, under the HP block) | M (Esc closes) | Full dungeon map: drag to pan, pinch / wheel to zoom; pauses unless you are in a fight |

Buttons shrink and brighten while pressed; a dark wedge shows their cooldown. They hide while combat is off (intro, menus).
HUD: status block top-left with the minimap under it, boss / target bar top-centre with loot cards under it, BAG and STATUS top-right with the quest under them, System messages in a band low in the centre (between the stick and the buttons), the tutorial card top-centre.

## 4. Test in the Editor
Open `Scenes/VerticalSlice.unity` and press Play. The Game view gets a **1920×1080 "MonarkX Phone (landscape)"** size; also try 2400×1080 (20:9). After the wake-up you stand in the dungeon hall. First run: do the tutorial card's steps. Then train: beat monsters, collect their weapons, merge them; walk into the portal at the far end when you feel ready.

Fight tips: stay about 2 m away, watch the cracks brighten and the red floor marker, press Shift (DODGE) just before the hit, then step in and attack 2–3 times during its recovery. Hold Space (BLOCK) for the blue (burst) marker. Tick **Reset Save On Start** on the bootstrap to see the first-run lines and the tutorial again.

Weapon check: kill a monster → a coloured gem floats to you, "+1 Hound's Fang" (or similar) card, the weapon appears in your right hand and swings with each attack. Press **B**: tiles with stars and counts; tap FISTS and back. Walk more than 12 m away and wait about 45 s: the lair has a monster again. Kill the same monster 5 times: a gold "!" on BAG, MERGE → one 2-star weapon in hand. Quit and Play again: bag and held weapon are kept.

**Tests:** *Window → General → Test Runner → EditMode → Run All*.
**Reset progress:** *MonarkX → Delete Save File*, or tick **Reset Save On Start**.

## 5. Build and test on an Android phone
1. Phone: *Settings → About phone → tap Build number 7×* → *Developer options → USB debugging ON*.
2. *File → Build Profiles* → **Android** → **Switch Platform**.
3. Menu **MonarkX → Build Android APK**. It applies the phone settings (also available alone as **MonarkX → Apply Android Phone Settings**: IL2CPP, ARM64, Android 7.0+ / API 24, landscape left and right with autorotation) and writes `Builds/MonarkX.apk`. The first build takes several minutes.
4. Install it: `adb install -r Builds/MonarkX.apk`, or copy the APK to the phone and open it. The package id stays `com.monarkx.ar` so an existing save on the phone is kept.
5. Logs: `adb logcat -s Unity`.

### Phone checklist
| # | Check | Expected |
|---|---|---|
| 1 | Launch | Landscape; turning the phone over flips the view; no camera permission prompt |
| 2 | Wake | Fade, heartbeat, red lids, two half-blinks, blur, then sharp: inside the hall |
| 3 | Tutorial | First run only: card with icon + ≤ 6 words and a gold arrow at the real control; each step waits until you do it; it never mentions the portal |
| 4 | Stick | Thumb in the lower left: the base appears under it, speed rises smoothly; looking with the other thumb at the same time works |
| 5 | Look | Dragging on the right turns smoothly; up/down stops at ±70°; pressing a button never turns the camera |
| 6 | Buttons | ATTACK (hold repeats), BLOCK (hold), DODGE (short dash, cooldown wedge), POTION (count); all reachable with the right thumb; nothing overlaps the bars, quest or messages |
| 7 | Walls | Walking or dodging into a wall or pillar stops you; you slide along it |
| 8 | Monsters | Idle at their lairs; fight only when you come close or hit one; only one at a time; a dodge through a swipe avoids the hit |
| 9 | Kill | Weapon and shards drop, "+1 <weapon>", the weapon is in your right hand; BAG shows it; 5 of one → MERGE |
| 10 | Portal / boss | Portal at the far end → boss realm; boss fights at 8 m; retreat 14 m and it goes home |
| 11 | Victory / death | Rewards → exit portal → back in the hall, monsters "Tier II". Death in the boss realm → in front of the same Gate |
| 12 | Persistence | Kill the app and relaunch: level, stats, bag, held weapon, cleared Gates kept |
| 13 | Perf | Smooth (about 60 fps), phone not hot after 5 min |

## 6. iOS build from Windows
Unity on Windows can **export** the Xcode project but cannot sign or compile it. Pick one option (details in `docs/02_TechPlan.md` §8):
1. **Unity Build Automation**: connect the repo, add an iOS target (Unity 6000.0.x), upload your Apple distribution certificate (.p12) and provisioning profile, build, then download the `.ipa` or send it to TestFlight.
2. **Codemagic**: Unity workflow plus automatic signing with an App Store Connect API key, then TestFlight.
3. **Cloud Mac** (MacinCloud / AWS EC2 Mac): on Windows, *Switch Platform → iOS → Build* (exports a folder). Copy it to the Mac, open `Unity-iPhone.xcodeproj`, set the signing Team, plug in the iPhone, Run.

iOS Player Settings: Target minimum iOS Version = 15.0, Architecture = ARM64, orientation landscape left and right. No camera permission is needed. TestFlight needs an Apple Developer account ($99/yr); a free account can sideload to your own device for 7 days through Xcode.

## 7. Known caveats
- Package versions in `manifest.json` are best-known values for Unity 6000.0. Unity may upgrade them.
- Look sensitivity is stored in PlayerPrefs (`monarkx_look_sensitivity`, default 0.15); there is no settings screen for it yet.
- The intro blur relies on URP Gaussian Depth of Field. If it does not blur on your device, the dark haze overlay still sells the effect.
- Bloom (`enableBloom`) needs post-processing on the camera. Turn it off if the frame rate drops.
- Boss death is a crumble into the floor. A Shader Graph dissolve comes later.
- Small monsters are scaled up at runtime (×1.8–2.3) so their heads reach eye level; their reach and speed scale with them.
- If an old `VerticalSlice.unity` misbehaves, run **MonarkX → Create Vertical Slice Scene** again.

## Debug POV switcher (development builds only)
A **POV** button sits at the top right in the Editor and in Development Builds (`GameBootstrap.showDebugPov`). Each tap moves to the next view: **First Person** (default), **Shoulder** (a placeholder hero 1.1 m ahead mirrors your movement; the boss targets the hero), **Chase Cam**, **Top Down**.

## Monster art: Obsidian Shardmaw (first pass)
`Art/Blender/shardmaw.py` builds the monster procedurally. Run `blender -b -P Art/Blender/shardmaw.py -- Art/Blender`, or pip `bpy` 5.0 with Python 3.11. It outputs `Shardmaw.blend` (not committed), `Shardmaw_LOD0.fbx` and `Shardmaw_preview.png`. This is a blockout, not the final model. Sculpting, retopology, bakes, rigging and LODs come next (see docs/03_BlenderAssets.md).

## Opening sequence
1. The view fades in from black and you wake up once (heartbeat, red eyelid glow, heavy blinks, double vision) **inside a sealed dungeon hall**.
2. The System speaks for the first time (two short lines). First run: the tutorial card teaches move, look, attack, block, dodge, potion, then "beat monsters, get their weapons".
3. Train on the hall monsters (their weapons go into your bag), then walk to the portal at the far end when ready: whiteout, the boss realm, the Gatekeeper waiting at its far end.

On a returning run the System welcomes you back instead.
