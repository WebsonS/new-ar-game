# MONARK X — Technical Plan

> Engine: Unity 6 LTS (6000.0.x), URP, Input System, uGUI. First-person, landscape, touch controls; no AR. Untested on device.

## 1. Folder structure
```
Assets/_Project/
  Scripts/
    Runtime/                 MonarkX.Runtime.asmdef
      Core/                  EventBus, GameEvents, GameStateMachine, PauseService, SaveData, SaveService
      Logic/                 Pure C#: stats, CombatMath, XpMath, PlayerProgression, Inventory, MergeRules, BossCombat, ControlRules (dash, look, move), ScreenLayout, TutorialMachine
      Data/                  ScriptableObjects: PlayerConfig, XpCurve, MonsterDefinition, BossDefinition, GateRankDefinition, ItemDefinition, WeaponDefinition, ArtLibrary, MaterialLibrary, GameContent
      Gameplay/              GameBootstrap, GameDirector (+ .Tutorial), PlayerRig (camera + look), PlayerLocomotion (stick + dash), PlayerCombat, Combatant, BossController, MonsterController, DungeonHall, Portal, FirstPersonHands, LootPickup, procedural meshes
      UI/                    UIFactory, SafeAreaFitter, HudView, TouchControls (ActionButton, LookZone), VirtualStick, TutorialCard, BagPanel, SystemWindow, IntroSequence, IntroBlur, PromptPanel, StatAllocationPanel, ScreenFx
      Audio/                 AudioHub, ProceduralAudio
    Editor/                  MonarkX.Editor.asmdef — scene builder, art importer, PhoneBuild (APK), LaptopGameView, save tools
  Tests/EditMode/            MonarkX.Tests.EditMode.asmdef — NUnit tests for pure logic and layout
  Art/                       DungeonHall, monsters, hands, weapons (FBX + PNG); Blender scripts live in Art/Blender at the repo root
  Data/                      Generated SO assets
  Materials/                 Generated URP materials (so the shaders are included in builds)
  Rendering/                 URP asset and renderer
  Scenes/                    VerticalSlice.unity (generated)
```

## 2. Architecture
```
GameBootstrap (scene entry)
 ├─ uses the scene camera (or creates one), makes it the PlayerRig at eye height 1.65 m
 ├─ creates services: SaveService, PlayerProgression, Inventory, AudioHub
 ├─ builds UI at runtime (UIFactory): HUD with touch controls, SystemWindow, Intro, panels
 ├─ wires input: stick + WASD → PlayerLocomotion; LookZone drag / RMB → PlayerRig.Look; ATTACK / BLOCK / DODGE / POTION → PlayerCombat
 └─ GameDirector (coroutine flow, owns GameStateMachine)
       None → Intro → Explore (hall, portal) → Combat (boss realm) ⇄ LevelUp → Results → Explore
```
| Layer | Rule |
|---|---|
| Logic (pure C#) | No UnityEngine types except `[Serializable]` and math structs. Fully unit-tested. Formulas live here only. |
| Data (SO) | Designers tune numbers. Runtime falls back to `GameContent.CreateRuntimeDefaults()` if nothing is assigned. |
| Gameplay (MonoBehaviours) | Read Data, call Logic, publish events. No UI references except through events or the Director. |
| UI | Subscribes to `EventBus`. Never mutates game state directly. Buttons call Director or service methods. |
| EventBus | `EventBus.Publish<T>(struct)` / `Subscribe<T>` / `Unsubscribe<T>`. Cleared on `SubsystemRegistration` so it works with domain reload disabled. |

**State machine:** `GameStateMachine` (pure) with an explicit transition table. Invalid transitions return false and are logged. `StateChangedEvent` is published on every change.

**Pausing:** `PauseService` is reference-counted by reason (levelup, status, inventory) and sets `Time.timeScale`. All UI animation uses unscaled time.

## 3. Save system
- File: `Application.persistentDataPath/monarkx_save.json` (`JsonUtility`, pretty print).
- `SaveData.version` (current **1**). `SaveService.Migrate()` upgrades older versions step by step. Unknown future versions are refused and backed up.
- Atomic write: write `*.tmp`, then replace. The previous file is kept as `*.bak`. A corrupt file is moved to `*.corrupt` and loading falls back to `.bak`.
- Saved on: kill, level-up, stat confirm, Results, `OnApplicationPause(true)`, quit.
- Contents: level, xp, stats, unspent points, skill points, kills, unlock flags, inventory stacks, title, introSeen, highestRankCleared, savedAtUnix.
- Later: cloud save (Unity Cloud Save or Play Games / Game Center), with a server-validated economy if monetised.

## 4. Data-driven stats (ScriptableObjects)
| SO | Key fields |
|---|---|
| `PlayerConfig` | startingStats (StatBlock), `StatCoefficients` (every formula constant), statPointsPerLevel = 3, skillPointsPerLevel = 1, killsToUnlockPotions = 2, potionsGrantedOnUnlock = 1, punch range / radius / aim assist, hold time, startingTitle |
| `XpCurve` | a = 80, exponent = 1.5, perLevel = 20, maxLevel = 100 → `XpMath.XpToNext` |
| `MonsterDefinition` | id, name, hp, attack, defense, moveSpeed, attackRange, windup, recover, xp, scale, colours |
| `GateRankDefinition` | rank enum, portal colour, HP / ATK / XP multipliers, recommended level, danger warning, monster list, boss, spawn interval, max simultaneous |
| `ItemDefinition` | id, name, kind, healPercent, manaPercent, cooldown |
| `GameContent` | root reference that the bootstrap reads |
| `MaterialLibrary` | URP materials generated by the editor script (keeps shaders in the build) |

Editor: **MonarkX → Create Vertical Slice Scene** generates all assets under `Assets/_Project/Data`.

## 5. Input and camera
- **Landscape** left and right with autorotation (`PhoneBuild`). CanvasScaler 1920×1080, match 0.5, inside `SafeAreaFitter`; `ScreenLayout` gives every HUD rect (pure functions, bottom-left origin) and is re-applied when the screen size changes.
- **uGUI + EventSystem with `InputSystemUIInputModule`**: every control is a uGUI element, so multitouch comes per pointer id. `LookZone` is a transparent full-screen image behind everything; a touch that starts on a button is consumed by that button and never reaches it.
- **Move**: `VirtualStick` (floating, zone = lower-left 45 % × 55 %, radius 110) plus WASD, clamped to 1. `MoveRules`: dead zone, proportional to 2.2 m/s, run 4 m/s from 90 %. `PlayerLocomotion` moves the camera along its flattened forward and sweeps against the hall colliders.
- **Look**: `LookMath.DegreesPerPixel(0.15, dpi)` = 0.15 × 400 / dpi, yaw wraps, pitch clamped ±70°. Sensitivity in PlayerPrefs `monarkx_look_sensitivity`.
- **Dodge**: `DashRules` 2.2 m over 0.25 s ease-out, invulnerable 0.2 s (`PlayerCombat.IsInvulnerable`, checked by `Combatant` at hit time together with the hit zone), 0.6 s cooldown, 20 stamina.
- **Camera**: perspective, FOV = max(60°, vertical FOV for 95° horizontal at the current aspect), near 0.05, far 45, solid black clear.
- **Laptop**: WASD, right-mouse drag look, left click attack, Space block, Left Shift dodge, F potion, B bag.

## 6. Performance targets (mid-range: Pixel 6a / Galaxy A54 / iPhone 11)
| Metric | Target |
|---|---|
| Frame rate | 60 fps (30 fps fallback mode) |
| Draw calls | < 120 (SRP Batcher on, GPU instancing for mobs) |
| Triangles on screen | < 150k |
| Texture memory | < 250 MB, ASTC 6×6 (4×4 for hero face) |
| Shader variants | URP Lit plus 3 custom Shader Graphs (emissive crack, portal, dissolve) |
| Post-processing | Bloom (low, no high-quality filtering). Intro DoF only during the intro |
| Physics | Raycasts and sphere-casts only, no rigidbody sim |
| Session | ≤ 8 min per Gate. Thermal: `Application.targetFrameRate` drops to 30 if `ThermalStatus` gets high (Adaptive Performance, later) |

## 7. Build plan — Android (from Windows)
Unity Hub → Unity 6000.0 LTS with **Android Build Support (OpenJDK, SDK & NDK)**. Menu **MonarkX → Build Android APK** applies the phone settings (**Apply Android Phone Settings**: IL2CPP, ARM64, min API 24, landscape left/right) and writes `Builds/MonarkX.apk`; install with `adb install -r`. The package id stays `com.monarkx.ar` so existing saves survive. The README has the steps.

## 8. Build plan — iOS from Windows
Unity can **generate** the Xcode project on Windows (iOS Build Support module) but cannot compile or sign it. Options:

| Option | How | Cost / notes |
|---|---|---|
| **A. Unity Build Automation (Unity DevOps)** (recommended) | Connect the git repo, add an iOS target, upload the Apple **.p12 distribution certificate + provisioning profile**, build → `.ipa` → TestFlight upload (App Store Connect API key) | Pay-as-you-go macOS minutes |
| B. Codemagic | `codemagic.yaml` with a Unity workflow: `unity -batchmode -buildTarget iOS -executeMethod …` then `xcode-project build-ipa`. Automatic code signing with an App Store Connect API key | Free tier minutes on Mac mini M2 |
| C. Cloud Mac (MacinCloud / AWS EC2 Mac / Scaleway) | Remote desktop. Copy the generated Xcode project, open it in Xcode, set Team, Archive → TestFlight | Hourly rental |
| D. A borrowed or second-hand Mac | Same as C, locally | One-off |

Requirements: Apple Developer Program ($99/yr); Bundle ID `com.<you>.monarkx`; min iOS 15; landscape left and right; Architecture ARM64; no camera permission; signing as *Automatic* with your Team ID. Test through TestFlight on the iPhone.

## 9. Testing strategy
- EditMode NUnit (`Tests/EditMode`): formulas, XP, progression, state machine, save round-trip, boss and monster rules, merge, dash / look / stick dead zone, HUD layout at 1920×1080, 20:9 and 4:3 (no overlaps, big thumb targets).
- Editor: Play in `VerticalSlice.unity` with the "MonarkX Phone (landscape)" Game view size and the laptop keys.
- Device: the README checklist on one Android phone (and an iPhone when available).

## 10. Next stages
1. Feedback pass on the slice (feel, timing, telegraph readability).
2. Real models (Shardling, hero arms) replace the placeholders. Shader Graph crack, dissolve and portal.
3. E-rank boss "Obsidian Maw", Gate board, D-rank.
4. More weapons, first skills on their own buttons, a settings screen (look sensitivity, left-handed layout).
5. Class Trial (Addressables-gated).
