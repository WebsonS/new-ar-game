# MONARK X AR — Vertical Slice

A mobile AR action RPG (Android + iPhone). Unity 6 LTS, URP, AR Foundation 6.
You start as a nobody with bare fists, wake up inside a sealed dungeon, and the System starts giving orders.

> **Status: untested.** This code was written without Unity, so nothing here has been compiled, run in the Editor or run on a phone. Expect small fixes on the first import. Report console errors and they will be fixed.

## Docs
| File | Contents |
|---|---|
| `docs/01_GDD.md` | Story, scene flow, all 10 Gate ranks, monsters and bosses, stat formulas, damage, XP table, classes, Class Trial |
| `docs/02_TechPlan.md` | Architecture, folders, save system, ScriptableObjects, AR flow and safety, performance, **iOS from Windows** |
| `docs/03_BlenderAssets.md` | Poly and texture budgets, Blender → Unity pipeline (sculpt, retopo, bake, PBR, LOD, Rigify, FBX), animation and sound lists |

## What the slice contains
One loop: **safety → wake up inside a sealed dungeon hall → first run: a short tutorial → roam the hall, fight its monsters if you want → walk into the portal at the far end → the boss realm (a big room; the boss lives at its far end) → boss → exit portal → back in the hall in front of a new portal, monsters one tier harder.**
1. **Safety screen** (short, over the camera view) and a quiet floor scan.
2. **One wake-up** (about 9 s): the view fades to black, heartbeat and breathing, red light through closed eyelids, two heavy half-blinks, double vision, then sharp. You are **already inside the dungeon hall**: there is no real-room wake and no second faint.
3. **Dungeon hall** (about 24 × 36 m, `Art/DungeonHall/DungeonHall.fbx` or a procedural stand-in): opaque floor, walls and ceiling, no camera feed. The System speaks (two short lines).
4. **Tutorial (first run only)**, in the start area, one thing at a time with a big card (animated icon, ≤ 6 words, big green ✓): move to a glowing spot → look around → punch a training crystal 3× → hold to block a slow shard → step out of a red circle → drink a potion (this unlocks potions and Skill Points) → "Beat monsters. Get their weapons!". Nothing can hurt you; a SKIP button appears if a step takes over 25 s.
5. **Move**: on-screen **stick** bottom left (2.2 m/s, dead zone, the base appears under your thumb). Real steps still count, for dodging. Walls and pillars block both. Compass arrow at the top points to the portal.
6. **Roaming monsters** (Vesk, Skrag, Whelp once imported, else Shardlings) at their lairs, 14–24 m in: they idle, sniff and wander, and ignore you until you come close or punch one. Only one fights you at a time; it gives up beyond 10 m. They are scaled so their head or chest is at your eye level (≥ 1.6 m). Souls movement: they come straight at you, stop at striking range facing you, telegraph, strike, recover, sometimes step back. No circling; they turn slowly enough to get behind. Kills drop loot you walk over, give XP and a codex entry (BAG).
7. **The portal** stands at the **far end** of the hall, in front of the throne (about 26 m from the start), so you pass every lair on the way. Walk into it: whiteout.
8. **Boss realm**: the same hall model again, recoloured in the Gate's colour, no monsters. You start at one end; the **boss (3–3.5 m tall) lives in its territory at the far end**, idling, patrolling and roaming. It fights when you come within 8 m or hit it; run more than 14 m from its territory and it walks home and slowly heals. Move with the stick / WASD as in the hall.
9. **Rewards**: XP, level-up stat allocation, Results, then an **exit portal** opens: walk into it to return.
10. **Back in the hall** in front of the portal. After a clear the next portal opens (D-rank Azure Shardmaw / Hask, then E again…) and every hall monster respawns ×1.35 HP and damage per clear ("Tier II"…).
11. **Comfort and safety**: no flashing above 3 Hz, 10-minute break reminder, auto-pause when AR tracking is lost; in a boss fight in AR, walking more than 1.3 m of **real** steps from where the fight started darkens the screen (1.7 m pauses the boss). The stick never trips it.
12. **Save**: JSON (versioned, atomic, `.bak` fallback), including cleared Gates and codex. **EditMode tests**: formulas, progression, boss attack selection, poise, stamina, hit zones, aggro token, leash, tier scaling, stick dead zone, loot, timings / layout JSON, boss territory and leash, Souls movement, body scale, punch reach, swipe gating, the tutorial steps, the HUD layout (portrait and landscape).

## Project layout
```
Assets/_Project/Scripts/Runtime   MonarkX.Runtime.asmdef   (Core, Logic, Data, AR, Gameplay, UI, Audio)
Assets/_Project/Scripts/Editor    MonarkX.Editor.asmdef    (MonarkX menu: scene builder, delete save)
Assets/_Project/Tests/EditMode    MonarkX.Tests.EditMode.asmdef
Packages/manifest.json            AR Foundation / ARCore / ARKit 6.0.3, URP 17.0.3, Input System 1.11.2, uGUI 2.0.0
```
No prefabs or fonts are needed. The UI is built at runtime with uGUI and the built-in `LegacyRuntime.ttf` font. Sounds are synthesized until you assign clips in `GameContent`.
Art is optional: `Art/Shardmaw/Shardmaw.fbx`, `Art/Arena/Arena.fbx`, `Art/DungeonHall/DungeonHall.fbx` (+ `DungeonHall_layout.json`) and any monster `Art/<Name>/<Name>.fbx` (+ `README_timings.json`), all under `Assets/_Project`, with their PNG texture sets, are used once you run **MonarkX → Import Boss and Arena Art**. Without them the game uses a procedural Shardmaw, a procedural obsidian arena and a procedural hall; hall monsters use the Shardmaw model scaled to 0.45 with blue cracks.

## 1. Install (Windows)
1. Install **Unity Hub**. Install **Unity 6 LTS (6000.0.x)** with these modules:
   - **Android Build Support** (including **OpenJDK** and **Android SDK & NDK Tools**)
   - **iOS Build Support** (generates the Xcode project; the build itself needs a Mac or cloud, see §6)
   - Windows Build Support (IL2CPP) is optional
2. Clone this repo.

## 2. Open the project
1. Unity Hub → **Add → Add project from disk** → select the repo folder → open with 6000.0.x.
   Unity creates `ProjectSettings/` and resolves `Packages/manifest.json`. **Unity may change package versions** to the ones verified for your exact editor patch. That is expected. If a version cannot be resolved, open *Window → Package Manager* and install the newest **6.0.x** of AR Foundation, Google ARCore XR Plugin and Apple ARKit XR Plugin.
2. If asked "enable the new Input System backend?", click **Yes** (the editor restarts). Or set *Project Settings → Player → Other Settings → Active Input Handling* = **Input System Package (New)** (or *Both*).
3. **Set up URP** (skip if your project already uses a URP asset):
   1. *Project window → Create → Rendering → URP Asset (with Universal Renderer)*. This creates `New Universal Render Pipeline Asset` and `..._Renderer`.
   2. *Project Settings → Graphics → Default Render Pipeline* = that asset. Also set *Project Settings → Quality* → each level's *Render Pipeline Asset* = that asset (or leave it empty so the Graphics default is used).
   3. Select the **Renderer** asset → **Add Renderer Feature → AR Background Renderer Feature**. **Without this the camera feed is black.** The project now adds it automatically when it opens; menu **MonarkX → Add AR Background Renderer Feature** forces it.
   4. Optional for glow: on the URP asset, enable **HDR** (Quality section).
   *Alternative:* create a new project from the Unity Hub **"AR Mobile"** template (URP and AR are already configured), then copy `Assets/_Project` and the `com.unity.test-framework` line from this manifest into it.
4. **XR Plug-in Management** (*Project Settings → XR Plug-in Management*):
   - **Android tab**: tick **Google ARCore**.
   - **iOS tab**: tick **Apple ARKit**.
   - **Windows / Editor tab**: tick **XR Simulation** if you want simulated AR in the Editor (optional, see §3).
   - Under *XR Plug-in Management → Google ARCore*: Requirement = **Required**. Under *Apple ARKit*: Requirement = **Required**. The project sets both automatically when it opens (menu **MonarkX → Set AR Required** forces it again).
5. Menu **MonarkX → Create Vertical Slice Scene**. This generates:
   - `Assets/_Project/Data/*` (GameContent, PlayerConfig, XpCurve, GateRank_E, GateRank_D, Boss_Shardmaw, Boss_AzureShardmaw, Recovery Potion, MaterialLibrary)
   - `Assets/_Project/Materials/*.mat` (URP materials, so the shaders are included in builds)
   - `Assets/_Project/Prefabs/ARPlane_MonarkX.prefab`
   - `Assets/_Project/Scenes/VerticalSlice.unity` with AR Session, XR Origin (Mobile AR) (camera + ARCameraManager + ARCameraBackground + TrackedPoseDriver), ARRaycastManager, ARPlaneManager, ARAnchorManager, EventSystem and **MonarkX Bootstrap**. The scene is added to Build Settings as index 0.
   If you created the URP asset *after* running this menu, delete `Assets/_Project/Materials` and `Assets/_Project/Data`, then run it again so the materials use URP shaders.
6. Menu **MonarkX → Import Boss and Arena Art** (run it again whenever the FBX or PNGs change). It:
   - sets `Shardmaw.fbx` to a **Generic** rig, renames its takes to `Idle`, `Stalk`, `Roar`, `SwipeR`, `SwipeL`, `Combo3`, `Slam`, `Lunge`, `ShardBurst`, `Stagger`, `Death` (Idle and Stalk loop) and builds `Shardmaw.controller` with one state per clip (code cross-fades by name; no transitions, no root motion);
   - builds URP Lit materials from the `*_BaseColor`, `*_Normal`, `*_MetallicSmoothness`, `*_Emission(Mask)`, `*_AO` PNGs next to each FBX;
   - imports `DungeonHall.fbx`: one URP material per `T_<Set>_<Map>.png` set (FBX material slots remapped by name, emission from the layout JSON), `COL_*` meshes → MeshColliders with renderers off, `DungeonHall.prefab`; links `DungeonHall_layout.json`;
   - imports every other `Art/<Name>/<Name>.fbx` as a monster (Generic rig, one Animator state per clip, Idle/Wander/Chase loop) with its `README_timings.json`. To use one, create a *MonarkX → Monster Definition* asset with `Model Name` = `<Name>` and add it to `GameContent → Monsters`;
   - saves `Shardmaw.prefab` and `Arena.prefab`, creates `Data/ArtLibrary.asset`, `Boss_Shardmaw`, `Boss_AzureShardmaw`, `GateRank_D`, `Monster_Shardling` if missing, and links them into `GameContent`.
   A dialog lists anything missing (for example a clip name). Missing art falls back to the procedural versions.

## 3. Test in the Editor
**Option A — No-AR fallback (fastest):** select **MonarkX Bootstrap** → tick **Force No AR** (or use *MonarkX → Create Laptop Preview Scene*) → Play.
Confirm the safety screen; after the wake-up you stand in the dungeon hall. First run: do the tutorial card's steps. Then train: beat monsters, collect their weapons, merge them; walk into the portal at the far end (about 26 m) when you feel ready.
| Input | Action |
|---|---|
| W A S D, or drag the on-screen stick (bottom left) | Walk (through the hall, into Gates) and step (out of hit zones) |
| Left or right mouse drag | Look |
| Left mouse click (without moving) | Tap (punch; lands when the body is within 1.4 m, at any height; the crosshair turns red when it would land) |
| Left mouse hold (still) / Space | Block |
| Q | Skill swipe (locked in the slice; a friendly line at most every 30 s) |
| F | Potion |
| B | Bag (weapons: tap a tile to hold it, MERGE when you have 5; B or Esc closes) |

Fight tips to check the design: stay ~2 m away, watch the cracks brighten and the red floor marker, press A or D for half a second just before the hit, then W in and click 2–3 times during its recovery, S back out. Hold Space for the blue (burst) marker. Tick **Reset Save On Start** to see the first-run lines and the tutorial again.

Layout check: in the Game view try **1080×1920 Portrait** and **1920×1080 Landscape**. System messages always appear in one band above the control hints and below the crosshair, never over the HP / stamina / level / quest / boss bars or buttons.

**Option B — XR Simulation:** untick Force No AR. Enable *XR Plug-in Management → Windows, Mac, Linux → XR Simulation*. Pick an environment in *Window → XR → AR Foundation → XR Environment*. Play, then use the simulation camera controls (RMB + WASD) to scan the floor.

Weapon check (laptop): kill a monster near its lair → a coloured gem floats to you, "+1 Hound's Fang" (or Wickhook / Anvil Knuckles) card, the weapon appears in your right hand and swings with each click; damage numbers are higher. Press **B**: tiles with stars and "x1"; tap FISTS and back. Walk more than 12 m away and wait 45 s: the lair has a monster again. To test MERGE quickly, kill the same monster 5 times (or set `MergeRules.MergeCount` lower): a gold "!" on BAG, MERGE → one 2-star weapon in hand. Quit and Play again: bag and held weapon are kept.

**Tests:** *Window → General → Test Runner → EditMode → Run All*.
**Reset progress:** *MonarkX → Delete Save File*, or tick **Reset Save On Start** on the bootstrap.

## 4. Build and test on an Android phone
1. Phone: *Settings → About phone → tap Build number 7×* → *Developer options → USB debugging ON*. Install **Google Play Services for AR** from the Play Store (ARCore-supported device list: developers.google.com/ar/devices).
2. *File → Build Profiles* (Build Settings) → **Android** → **Switch Platform**.
3. *Player Settings → Android*:
   - Other Settings: **Scripting Backend = IL2CPP**, **Target Architectures = ARM64 only** (untick ARMv7), **Minimum API Level = 24** or higher (Android 7.0), Target API = Automatic (highest).
   - **Graphics APIs**: untick *Auto Graphics API*. Use **Vulkan** and **OpenGLES3**. If the camera background is black or flickers, move **OpenGLES3** to the top.
   - Package Name: `com.<yourname>.monarkx`.
   - Resolution: Default Orientation = **Portrait**.
4. Connect the phone by USB, allow debugging, then **Build And Run**. The first build takes several minutes.
5. Logs: `adb logcat -s Unity` (adb is inside the Unity Android module: `...\Editor\Data\PlaybackEngines\AndroidPlayer\SDK\platform-tools`).

## 5. Test checklist (run on the phone)
| # | Check | Expected |
|---|---|---|
| 1 | Launch | Camera view with a short safety screen |
| 2 | Floor | Quiet hint to point at the floor; continues within about 10 s (15 s at most) |
| 3 | Wake | Fade to black, heartbeat, red lids, two half-blinks, blur that swims, then sharp: you are **inside the dungeon hall**, no camera feed anywhere, no second faint |
| 4 | System | Two short lines, in the band above the control hints (never over the bars) |
| 4b | Tutorial | First run only: card with icon + ≤ 6 words; each step waits until you do it, then a big ✓: walk to the glowing spot, turn around, punch the crystal 3×, hold while the shard arrives, step out of the red circle, tap the throbbing POTION, "Beat monsters. Get their weapons!" |
| 5 | Stick | Thumb bottom left: the base appears under it, walking speed rises smoothly from the dead zone; tapping with another finger at the same time still punches; touching the stick never punches |
| 6 | Walls | Walking (stick or real steps) into a wall or pillar stops you; you slide along it |
| 7 | Compass | Faint arrow at the top points at the portal (far end, about 26 m) with its distance; no repeated "go to the portal" lines; quest says TRAIN |
| 8 | Monsters | Monsters at their lairs idle, sniff and wander, heads/chests at eye level; they ignore you until you come close or punch one; only one fights at a time; target bar with its name at the top. When fighting: straight at you, stop, telegraph, strike, recover; never circling. Punching anywhere on the body lands (spark); a miss shows a grey puff. Taps and stick drags never say "LOCKED" |
| 9 | Leash | Run more than 10 m away: it turns back, walks home, the bar disappears |
| 10 | Kill | Its weapon and shards drop as glowing gems that float to you; big "+1 <weapon>" card; first weapon goes into the right hand and swings with each punch; BAG (bag picture, or B) shows tiles with stars and counts, tap to hold; 5 of one → gold "!" and MERGE; BOOK shows items and the codex |
| 10b | Farming | Walk > 12 m from an emptied lair: after about 45 s its monster is back |
| 11 | Portal | At the far end in front of the throne; walking into it → white flash → the boss realm (same hall, Gate-coloured) |
| 12 | Boss | You start far from it; compass says BOSS; it idles/patrols/roars at the far end; at 8 m (or when hit) it roars and fights (telegraphs, stagger, phase 2, block the burst); retreat 14 m and it walks home and heals; stick works; real steps beyond 1.3 m darken the screen |
| 13 | Victory | Rewards, LEVEL UP, GATE CLEARED, then an EXIT portal opens: walk in → back in the hall 2.2 m in front of a new (green, D-rank) portal; monsters show "Tier II" and hit harder |
| 14 | Death (boss) | "YOU HAVE FALLEN" → RETURN TO THE HALL puts you in front of the same Gate |
| 15 | Death (hall) | "YOU HAVE FALLEN" → GET UP puts you back at the start, monsters reset |
| 16 | Persistence | Kill the app and relaunch: level, stats, items, codex, cleared Gates (tier) are kept; "Welcome back" |
| 17 | Perf | Smooth (about 60 fps) in the hall, phone not hot after 5 min |

## 6. iOS build from Windows
Unity on Windows can **export** the Xcode project but cannot sign or compile it. Pick one option (details in `docs/02_TechPlan.md` §8):
1. **Unity Build Automation** (recommended): connect the repo, add an iOS target (Unity 6000.0.x), upload your Apple **distribution certificate (.p12)** and **provisioning profile**, build, then download the `.ipa` or send it to TestFlight.
2. **Codemagic**: Unity workflow plus automatic signing with an App Store Connect API key, then TestFlight.
3. **Cloud Mac** (MacinCloud / AWS EC2 Mac): on Windows, *Switch Platform → iOS → Build* (exports a folder). Copy it to the Mac, open `Unity-iPhone.xcodeproj`, *Signing & Capabilities → Team*, plug in the iPhone, Run. Or *Product → Archive → TestFlight*.

iOS Player Settings: **Camera Usage Description** = "MONARK X uses the camera to place Gates in your room." (required, or the app crashes), **Target minimum iOS Version = 15.0**, Architecture = ARM64, *XR Plug-in Management → iOS → Apple ARKit* ticked, ARKit Requirement = Required. You need an Apple Developer account ($99/yr) for TestFlight. A free account can sideload to your own device for 7 days through Xcode.

## 7. Known caveats
- Package versions in `manifest.json` (AR Foundation 6.0.3, URP 17.0.3, Input System 1.11.2, XR Management 4.5.0, Test Framework 1.4.5) are best-known values for Unity 6000.0. Unity may upgrade them.
- The TrackedPoseDriver bindings are `<HandheldARInputDevice>/devicePosition|deviceRotation` plus `<XRHMD>/centerEye*`. If the camera does not move on device, delete the camera's TrackedPoseDriver and re-create the XR Origin through *GameObject → XR → XR Origin (Mobile AR)*, then re-assign it on the bootstrap.
- The intro blur relies on URP Gaussian Depth of Field over the AR background. If it does not blur on your device, the dark haze overlay still sells the effect.
- Bloom (`enableBloom`) needs post-processing on the camera. Turn it off if the frame rate drops.
- Boss death is a crumble into the floor. A Shader Graph dissolve comes later.
- The hall is not an ARAnchor (the stick moves the XR Origin, and anchors would move with it), so on a long session tracking drift can slowly shift it. It is fully virtual, so drift is not visible against the room.
- Until monster models land, Shardlings are the Shardmaw model scaled to 1.6 m and reuse its clips (Stalk for walking, Roar for alert); there is no Hit reaction clip.
- Small monsters are scaled up at runtime (Vesk 0.9 m → 1.6 m, Whelp 0.69 m → 1.6 m, ×1.8–2.3), and their attack reach and walk speed scale with them; the art team's files keep the real sizes.
- The hall model's stone portal ring near the start is now empty: the portal opens at the far end. The lair that sat in front of the throne is moved 4.5 m aside and toward the start in code (`HallLayout.ClearLairsAround`).

## Next stage (awaiting your approval)
Playtest the boss loop (does Shardmaw feel fair and hard?), then tune numbers in `Boss_Shardmaw.asset` and `PlayerConfig.asset`. After that: the hero model for the third-person POVs and a second boss with its own moveset.

## Debug POV switcher (development builds only)
A **POV** button sits at the top right in the Editor and in Development Builds (`GameBootstrap.showDebugPov`). Each tap moves to the next view:
- **First Person**: the phone is your eyes (default).
- **Shoulder (AR)**: a placeholder hero stands 1.1 m ahead of the phone and mirrors your movement. The boss targets the hero, its hit zones test the hero, punches start from the hero, and the hero walks into Gates.
- **Chase Cam** / **Top Down**: a virtual camera renders full screen with no camera feed. Only use these in a cleared area.

Physical dodging works in every view. The AR step boundary always measures the phone's real movement, not the hero.

## Monster art: Obsidian Shardmaw (first pass)
`Art/Blender/shardmaw.py` builds the monster procedurally. Run `blender -b -P Art/Blender/shardmaw.py -- Art/Blender`, or pip `bpy` 5.0 with Python 3.11. It outputs `Shardmaw.blend`, `Shardmaw_LOD0.fbx` and `Shardmaw_preview.png`. This is a blockout, not the final model. Sculpting, retopology, bakes, rigging and LODs come next (see docs/03_BlenderAssets.md).

## Players install only the game
ARCore and ARKit are both set to **Required**.
- **Android:** the Play Store only offers the game to ARCore-certified phones and installs *Google Play Services for AR* automatically with it. Most such phones already have it. Players never install anything by hand. When you sideload an APK while testing, the game asks to install it on first launch through ARCore's built-in prompt.
- **iPhone:** ARKit is part of iOS. The App Store hides the game from devices that can't run it.

## Opening sequence
1. A short safety screen over the camera view, then a quiet hint to point at the floor.
2. The view fades to black and you wake up once (heartbeat, red eyelid glow, heavy blinks, double vision) **already inside a sealed dungeon hall**. The real room is gone.
3. The System speaks for the first time (two short lines). First run: the tutorial card teaches move, look, punch, block, dodge, potion, then "beat monsters, get their weapons".
4. Train on the hall monsters (their weapons go into your bag), then walk to the portal at the far end when ready: whiteout, the boss realm, the Gatekeeper waiting at its far end.

On a returning run the System welcomes you back instead.
