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
1. **Wake-up intro**: black screen, procedural breathing, dream lines, eyelids blink open (two black bars), blur (URP Gaussian DoF volume plus a dark haze fallback), camera feed revealed.
2. **System window**: floating panel with typewriter text and a message queue. Tap to skip.
3. **Plane scan** (floor = lowest horizontal plane ≥ 0.5 m²) → **Safety screen** (2×2 m, surroundings, breaks).
4. **Portal**: a crack tears open 2 m ahead on the floor (pale-cyan E-rank Gate, anchored with `ARAnchor`). Danger warning, then the Survival Quest with **[ACCEPT]**.
5. **E-rank fight with fists** against 3 monsters, one at a time: Shardling → Glasshorn Skitter → Cinderjaw Whelp (placeholder obsidian bodies with emissive cyan spikes and eyes).
   - **Tap** = punch (screen-centre sphere-cast, 2 m reach, 25° aim assist, cooldown from AGI)
   - **Hold** = block (damage × (1 − BlockReduction))
   - **Swipe** = skill → System says *Locked*
   - **Step** = dodge. Monsters telegraph by pulling back and glowing brighter and faster. Your phone's position is recorded when the wind-up starts. Moving ≥ DodgeDistance (0.525 m at start) before the strike makes it miss.
   - A critical hit during a wind-up staggers the monster.
6. **Progression**: +40 XP per kill. **Kill #2 unlocks Inventory, Recovery Potion ×1 (POTION button appears) and Skill Points (+1).** Kill #3 → **Level 2** → time freezes → **Status window: allocate 3 stat points** with a live preview of every derived value.
7. **Results**: Gate Cleared (title *Gate Survivor*) or Fallen → Enter Again / Reset Progress.
8. **Comfort and safety**: 10-minute break reminder, "stay in your clear area" warning beyond 1.5 m, auto-pause when AR tracking is lost.
9. **Save**: JSON (versioned, atomic, `.bak` fallback) in `Application.persistentDataPath`.
10. **EditMode tests**: stat formulas, damage, XP table, progression unlocks, state machine, save round-trip.

Rules implemented (from the GDD): **3 stat points per level**. **Potions + skill points unlock on the 2nd kill** (+1 potion, +1 skill point, then +1 skill point per level).

## Project layout
```
Assets/_Project/Scripts/Runtime   MonarkX.Runtime.asmdef   (Core, Logic, Data, AR, Gameplay, UI, Audio)
Assets/_Project/Scripts/Editor    MonarkX.Editor.asmdef    (MonarkX menu: scene builder, delete save)
Assets/_Project/Tests/EditMode    MonarkX.Tests.EditMode.asmdef
Packages/manifest.json            AR Foundation / ARCore / ARKit 6.0.3, URP 17.0.3, Input System 1.11.2, uGUI 2.0.0
```
No prefabs, fonts or art are needed. The UI is built at runtime with uGUI and the built-in `LegacyRuntime.ttf` font. Monsters and the portal are primitives and procedural meshes. Sounds are synthesized until you assign clips in `GameContent`.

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
   - `Assets/_Project/Data/*` (GameContent, PlayerConfig, XpCurve, GateRank_E, 3 MonsterDefinitions, Recovery Potion, MaterialLibrary)
   - `Assets/_Project/Materials/*.mat` (URP materials, so the shaders are included in builds)
   - `Assets/_Project/Prefabs/ARPlane_MonarkX.prefab`
   - `Assets/_Project/Scenes/VerticalSlice.unity` with AR Session, XR Origin (Mobile AR) (camera + ARCameraManager + ARCameraBackground + TrackedPoseDriver), ARRaycastManager, ARPlaneManager, ARAnchorManager, EventSystem and **MonarkX Bootstrap**. The scene is added to Build Settings as index 0.
   If you created the URP asset *after* running this menu, delete `Assets/_Project/Materials` and `Assets/_Project/Data`, then run it again so the materials use URP shaders.

## 3. Test in the Editor
**Option A — No-AR fallback (fastest):** select **MonarkX Bootstrap** → tick **Force No AR** → Play.
A grey floor appears at y = 0 with the camera at 1.5 m.
| Input | Action |
|---|---|
| Left mouse click | Tap (punch) |
| Left mouse hold | Block |
| Left mouse drag | Swipe |
| WASD | Step (dodge) |
| Right mouse drag | Look |
| Space | Block |
| Q | Swipe |
| F | Potion |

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
| 1 | Launch | Black screen, breathing audio, two dream lines |
| 2 | Wake | Eyelids blink twice, blurry camera feed sharpens. The System says "…You are awake. Good." |
| 3 | Scan | Cyan plane overlay on the floor. "Floor confirmed" within about 10 s in a well-lit room |
| 4 | Safety | Modal with the 2×2 m rules. Nothing proceeds until "MY AREA IS CLEAR" |
| 5 | Portal | Vertical crack 2 m ahead, tears wide (about 2.2 m tall), stands on the floor, stays put when you walk around |
| 6 | Quest | Danger warning, then the quest with ACCEPT. The HUD appears (Lv 1, HP 100/100, MP 60/60, XP 0/100) |
| 7 | Spawn | Shardling emerges from the portal and walks to about 1.2 m from you |
| 8 | Punch | Tap: fist jab, damage number, HP bar above the monster drops. About 3 punches kill a Shardling |
| 9 | Telegraph | The monster pulls back and glows faster, "STEP ASIDE!" shows. Stepping about 0.5–0.6 m sideways → "DODGED" |
| 10 | Block | Hold your finger down: "BLOCKING", hits show "BLOCKED −4" instead of about −8 |
| 11 | Swipe | "Skill: [LOCKED]" |
| 12 | Kill #2 | "New functions unlocked", POTION x1 and BAG buttons appear. Potion heals 40% |
| 13 | Kill #3 | LEVEL UP. Time freezes. Status window with 3 points. +/− preview updates HP / crit / cooldown. CONFIRM |
| 14 | Results | GATE CLEARED, title "Gate Survivor", Enter Again opens a new portal |
| 15 | Death | Let monsters hit you → "YOU HAVE FALLEN", progress kept |
| 16 | Persistence | Kill the app and relaunch: level, stats and potions are kept |
| 17 | Safety | Walk more than 1.5 m from start → warning. Cover the camera → "Tracking lost", game pauses |
| 18 | Perf | Stays smooth (about 60 fps). Phone not hot after 5 min |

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
- Death effect is a scale-out placeholder. A Shader Graph dissolve comes with the art pass.

## Next stage (awaiting your approval)
Feedback on the slice's feel, then replace the placeholders with Blender models (Shardling + FP arms), and add the E-rank boss **Obsidian Maw**.

## Debug POV switcher (development builds only)
A **POV** button sits at the top right in the Editor and in Development Builds (`GameBootstrap.showDebugPov`). Each tap moves to the next view:
- **First Person**: the phone is your eyes (default).
- **Shoulder (AR)**: a placeholder hero stands 1.1 m ahead of the phone and mirrors your movement. Monsters chase the hero and punches start from the hero.
- **Chase Cam** / **Top Down**: a virtual camera renders full screen with no camera feed. Only use these in a cleared area.

Physical dodging works in every view.

## Monster art: Obsidian Shardmaw (first pass)
`Art/Blender/shardmaw.py` builds the monster procedurally. Run `blender -b -P Art/Blender/shardmaw.py -- Art/Blender`, or pip `bpy` 5.0 with Python 3.11. It outputs `Shardmaw.blend`, `Shardmaw_LOD0.fbx` and `Shardmaw_preview.png`. This is a blockout, not the final model. Sculpting, retopology, bakes, rigging and LODs come next (see docs/03_BlenderAssets.md).

## Players install only the game
ARCore and ARKit are both set to **Required**.
- **Android:** the Play Store only offers the game to ARCore-certified phones and installs *Google Play Services for AR* automatically with it. Most such phones already have it. Players never install anything by hand. When you sideload an APK while testing, the game asks to install it on first launch through ARCore's built-in prompt.
- **iPhone:** ARKit is part of iOS. The App Store hides the game from devices that can't run it.

## Opening sequence (first run)
1. You wake up in your real room (black screen, breathing, blinks).
2. Quiet hints, not the System, ask you to scan the floor. Then the safety screen.
3. After a few calm seconds the room flickers, hums and cracks, then the camera view shatters like glass and you faint.
4. You wake in a dungeon built around your real floor: obsidian pillars, walls, a low ceiling and fog sit about 3.4 m away, outside your 2 × 2 m space. The floor and anything near you stay visible, slightly dimmed.
5. The System speaks for the first time, and the gate rift opens inside the dungeon.

On a returning run, the game skips the break and goes straight into the dungeon.
