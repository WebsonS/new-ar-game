# MONARK X AR — Vertical Slice

A mobile AR action RPG (Android + iPhone). Unity 6 LTS, URP, AR Foundation 6.
You start as a nobody with bare fists, a Gate tears open in your room, and the System starts giving orders.

> **Status: untested.** This code was written without Unity, so nothing here has been compiled, run in the Editor or run on a phone. Expect small fixes on the first import. Report console errors and they will be fixed.

## Docs
| File | Contents |
|---|---|
| `docs/01_GDD.md` | Story, scene flow, all 10 Gate ranks, monsters and bosses, stat formulas, damage, XP table, classes, Class Trial |
| `docs/02_TechPlan.md` | Architecture, folders, save system, ScriptableObjects, AR flow and safety, performance, **iOS from Windows** |
| `docs/03_BlenderAssets.md` | Poly and texture budgets, Blender → Unity pipeline (sculpt, retopo, bake, PBR, LOD, Rigify, FBX), animation and sound lists |

## What the slice contains
One smaller, polished loop: **wake up → a Gate tears open → walk through it → closed arena → one boss → victory → two new Gates.**
1. **Wake-up** (about 8 s): heartbeat and breathing, red light through closed eyelids, a soft almond-shaped eye opening with an eyelash fringe, two heavy half-blinks, the room swimming in and out of focus, then sharp.
2. **Plane scan** and **safety screen** (2×2 m plus a clear 3 m path ahead).
3. **Reality break** (first run): the room flickers, cracks and shatters; you faint.
4. **Wake again in your room** with a huge Gate (2.6 m, swirling rings, particles, light) torn open about 2.6 m ahead. The System speaks for the first time: walk through it.
5. **Walk into the Gate** (phone: physically; laptop: WASD). Whiteout and a rush of air, then a **closed arena** surrounds you: opaque floor, walls, ceiling, no real room. Leave its centre by more than 1.3 m and the screen darkens and the boss waits.
6. **Boss: Shardmaw** (Souls-style, see `docs/01_GDD.md` §3.2). Keeps 1.6–2.2 m away, circles, telegraphs with glowing cracks, a floor marker and sound, commits shortly before each hit. Swipes, Slam, Lunge; at 50% HP it roars and adds Combo3 (delayed smash) and Shard Burst (must block). Punches drain poise: 4 punches stagger it for 1.5 s, and punches crit ×2 while it staggers. Hit hard: about 5 unanswered hits kill you.
7. **Player**: HP, **stamina** (punch 12, block costs stamina per hit, regen 25/s), tap = punch (only up close, 1.4 m), hold = block (−80%, −100% vs Shard Burst), step = dodge. Boss bar with delayed damage chip at the top.
8. **Rewards**: +100 XP → Level 2, first kill unlocks Inventory, Recovery Potion ×1 and Skill Points, stat allocation, Results.
9. **More Gates**: a green D-rank Gate (Azure Shardmaw, blue cracks, 1.6× stats) and a cyan E-rank Gate (rematch) open in the arena. Walk into one.
10. **Comfort and safety**: no flashing above 3 Hz, 10-minute break reminder, auto-pause when AR tracking is lost, arena boundary darkening.
11. **Save**: JSON (versioned, atomic, `.bak` fallback). **EditMode tests**: formulas, progression, boss attack selection, poise, stamina, hit zones.

## Project layout
```
Assets/_Project/Scripts/Runtime   MonarkX.Runtime.asmdef   (Core, Logic, Data, AR, Gameplay, UI, Audio)
Assets/_Project/Scripts/Editor    MonarkX.Editor.asmdef    (MonarkX menu: scene builder, delete save)
Assets/_Project/Tests/EditMode    MonarkX.Tests.EditMode.asmdef
Packages/manifest.json            AR Foundation / ARCore / ARKit 6.0.3, URP 17.0.3, Input System 1.11.2, uGUI 2.0.0
```
No prefabs or fonts are needed. The UI is built at runtime with uGUI and the built-in `LegacyRuntime.ttf` font. Sounds are synthesized until you assign clips in `GameContent`.
Art is optional: `Assets/_Project/Art/Shardmaw/Shardmaw.fbx` and `Assets/_Project/Art/Arena/Arena.fbx` (with their PNG texture sets) are used once you run **MonarkX → Import Boss and Arena Art**. Without them the game uses a procedural Shardmaw with the same animation timings and a procedural obsidian arena.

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
   - saves `Shardmaw.prefab` and `Arena.prefab`, creates `Data/ArtLibrary.asset`, `Boss_Shardmaw`, `Boss_AzureShardmaw`, `GateRank_D` if missing, and links them into `GameContent`.
   A dialog lists anything missing (for example a clip name). Missing art falls back to the procedural versions.

## 3. Test in the Editor
**Option A — No-AR fallback (fastest):** select **MonarkX Bootstrap** → tick **Force No AR** (or use *MonarkX → Create Laptop Preview Scene*) → Play.
A grey floor appears at y = 0 with the camera at 1.5 m. After the wake-up and the safety screen, the Gate opens 2.6 m ahead: **hold W to walk into it.**
| Input | Action |
|---|---|
| W A S D | Walk (into Gates) and step (out of hit zones) |
| Right mouse drag | Look |
| Left mouse click | Tap (punch; only lands within 1.4 m) |
| Left mouse hold / Space | Block |
| Left mouse drag / Q | Swipe |
| F | Potion |

Fight tips to check the design: stay ~1.8 m away, watch the cracks brighten and the red floor marker, press A or D for half a second just before the hit, then W in and click 2–3 times during its recovery, S back out. Hold Space for the blue (burst) marker. Tick **Reset Save On Start** to see the first-run tutorial again.

**Option B — XR Simulation:** untick Force No AR. Enable *XR Plug-in Management → Windows, Mac, Linux → XR Simulation*. Pick an environment in *Window → XR → AR Foundation → XR Environment*. Play, then use the simulation camera controls (RMB + WASD) to scan the floor.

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
| 1 | Launch | Black screen, heartbeat, breathing, one dream line, red glow through closed lids |
| 2 | Wake | Almond eye opening with lashes, two heavy half-blinks, blurry room that swims in and out of focus, then sharp (about 8 s) |
| 3 | Scan / Safety | "Floor confirmed" within about 10 s, then the safety modal |
| 4 | Reality break | Flicker, cracks, the view shatters, eyes roll shut |
| 5 | Gate | Wake again in your room; a 2.6 m swirling Gate with particles and light stands about 2.6 m ahead and stays put when you move. The System speaks for the first time |
| 6 | Walk through | Walking through it → white flash and rush sound → you stand in a closed stone arena, no camera feed visible anywhere |
| 7 | Boundary | Step more than 1.3 m from where you arrived → screen darkens, "Return to the arena", the boss freezes; nearly black at 1.7 m |
| 8 | Boss intro | Shardmaw rises from the floor about 1.8 m ahead and roars. Boss bar with name at the top |
| 9 | Standing still | Tapping from where you stand shows "TOO FAR"; its attacks hit you (about 21 each); about 5 hits kill you |
| 10 | Dodge | When it winds up a swipe, one step to the side or back → "DODGED" |
| 11 | Punish | After a slam or lunge, step in and punch: numbers appear, the bar drops, a pale chip drains after it |
| 12 | Stagger | About 4 quick punches → "STAGGERED", punches show CRITICAL for 1.5 s |
| 13 | Stamina | Mashing empties the green bar → "NO STAMINA"; it refills after a short pause |
| 14 | Phase 2 | At half HP it roars ("ENRAGED"), moves faster, adds a 3-hit combo and a burst with a blue marker: holding block shows "BLOCKED" with no damage |
| 15 | Guard break | Blocking several hits in a row with low stamina → "GUARD BROKEN" |
| 16 | Victory | Death and crumble, +100 XP, unlocks (Inventory, Potion, Skill Points), LEVEL UP, Status window, GATE CLEARED |
| 17 | More Gates | CONTINUE → a green and a cyan Gate open in the arena with labels; walking into the green one → new arena, Azure Shardmaw with blue cracks |
| 18 | Death | "YOU HAVE FALLEN" → ENTER AGAIN restarts the same boss |
| 19 | Persistence | Kill the app and relaunch: level, stats and potions are kept; the wake-up skips the faint |
| 20 | Perf | Smooth (about 60 fps), phone not hot after 5 min |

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
- The first Gate is 2.6 m ahead, so the player walks about 2.6 m before the arena; the safety screen asks for that path.

## Next stage (awaiting your approval)
Playtest the boss loop (does Shardmaw feel fair and hard?), then tune numbers in `Boss_Shardmaw.asset` and `PlayerConfig.asset`. After that: the hero model for the third-person POVs and a second boss with its own moveset.

## Debug POV switcher (development builds only)
A **POV** button sits at the top right in the Editor and in Development Builds (`GameBootstrap.showDebugPov`). Each tap moves to the next view:
- **First Person**: the phone is your eyes (default).
- **Shoulder (AR)**: a placeholder hero stands 1.1 m ahead of the phone and mirrors your movement. The boss targets the hero, its hit zones test the hero, punches start from the hero, and the hero walks into Gates.
- **Chase Cam** / **Top Down**: a virtual camera renders full screen with no camera feed. Only use these in a cleared area.

Physical dodging works in every view. The arena boundary always measures the phone, not the hero.

## Monster art: Obsidian Shardmaw (first pass)
`Art/Blender/shardmaw.py` builds the monster procedurally. Run `blender -b -P Art/Blender/shardmaw.py -- Art/Blender`, or pip `bpy` 5.0 with Python 3.11. It outputs `Shardmaw.blend`, `Shardmaw_LOD0.fbx` and `Shardmaw_preview.png`. This is a blockout, not the final model. Sculpting, retopology, bakes, rigging and LODs come next (see docs/03_BlenderAssets.md).

## Players install only the game
ARCore and ARKit are both set to **Required**.
- **Android:** the Play Store only offers the game to ARCore-certified phones and installs *Google Play Services for AR* automatically with it. Most such phones already have it. Players never install anything by hand. When you sideload an APK while testing, the game asks to install it on first launch through ARCore's built-in prompt.
- **iPhone:** ARKit is part of iOS. The App Store hides the game from devices that can't run it.

## Opening sequence (first run)
1. You wake up in your real room (heartbeat, red eyelid glow, heavy blinks, double vision).
2. Quiet hints, not the System, ask you to scan the floor. Then the safety screen.
3. After a few calm seconds the room flickers, hums and cracks, then the camera view shatters like glass and you faint.
4. You wake again in the same room. A Gate has torn open about 2.6 m ahead.
5. The System speaks for the first time and tells you to walk through it.
6. You walk through: whiteout, and you stand in a closed arena with the Gatekeeper.

On a returning run, the game skips the break: the Gate tears open in front of you and the System welcomes you back.
