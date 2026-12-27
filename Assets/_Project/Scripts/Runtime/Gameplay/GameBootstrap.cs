using System.Collections;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using MonarkX.UI;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.Serialization;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Scene entry point: finds (or makes) the camera and turns it into the first-person PlayerRig, creates services, the
    /// runtime UI and the touch controls, then starts the GameDirector. The only component the scene needs. Components an
    /// older AR scene still carries (XR Origin, AR Session…) show up as missing scripts and are ignored.
    /// </summary>
    [DefaultExecutionOrder(-100)]
    public class GameBootstrap : MonoBehaviour
    {
        [Header("Data (optional – runtime defaults are used if empty)")]
        public GameContent content;

        [Tooltip("The player's eyes (Camera.main or a new camera if empty).")]
        [FormerlySerializedAs("arCamera")]
        public Camera playerCamera;

        [Header("Options")]
        [Tooltip("Global bloom so emissive cracks glow. Costs some GPU on mobile.")]
        public bool enableBloom = true;
        [Tooltip("Delete the save file on start (repeatable first-run testing).")]
        public bool resetSaveOnStart;
        [Tooltip("Show the debug POV button (first person / shoulder / chase / top-down).")]
        public bool showDebugPov = true;

        private IEnumerator Start()
        {
            Application.targetFrameRate = 60;
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            PauseService.Reset();

            if (!content) content = GameContent.CreateRuntimeDefaults();
            else content.EnsureComplete();

            var cam = SetupCamera();
            var rig = PlayerRig.Create(cam);
            EnsureEventSystem();
            EnsureDirectionalLight();

            bool bloom = enableBloom && SetupBloom(cam);

            // Services
            var save = SaveService.CreateDefault();
            if (resetSaveOnStart)
            {
                Debug.LogWarning("[MonarkX] Reset Save On Start is ON: the save was moved to save_backups. Turn it off to keep progress.");
                save.Delete();
            }
            var progression = new PlayerProgression(content.player.startingStats, content.player.ToRules(content.xpCurve),
                content.player.startingTitle);
            var inventory = new Inventory();
            var audio = new GameObject("AudioHub").AddComponent<AudioHub>();
            audio.Init(content);

            // UI: separate canvases so draw order is fixed: HUD < tutorial card < System messages < modals < screen fx < intro.
            var hudCanvas = UIFactory.CreateCanvas("HUDCanvas", 10);
            var modalCanvas = UIFactory.CreateCanvas("ModalCanvas", 33); // above the System window (30) so it never hides the stat rows
            var systemCanvas = UIFactory.CreateCanvas("SystemCanvas", 30);
            var introCanvas = UIFactory.CreateCanvas("IntroCanvas", 40);
            var tutorial = TutorialCard.Build(UIFactory.CreateCanvas("TutorialCanvas", 29).transform); // above the HUD, below the System messages
            var hud = HudView.Build(hudCanvas.transform);
            var stats = StatAllocationPanel.Build(modalCanvas.transform);
            var inventoryPrompt = PromptPanel.Build(modalCanvas.transform, "InventoryPrompt");
            var bag = BagPanel.Build(modalCanvas.transform);
            var prompt = PromptPanel.Build(modalCanvas.transform, "Prompt");
            var system = SystemWindow.Build(systemCanvas.transform, audio);
            var intro = IntroSequence.Build(introCanvas.transform, audio, cam);
            var fxCanvas = UIFactory.CreateCanvas("ScreenFxCanvas", 35);
            var fx = ScreenFx.Build(fxCanvas.transform);

            // Player
            var player = gameObject.AddComponent<PlayerCombat>();
            player.GripHand = content.art ? content.art.gripHand : null;
            player.HandsPrefab = content.art ? content.art.hands : null;
            player.PotionPrefab = content.art ? content.art.potion : null;
            player.Init(content.player, progression, inventory, content.potion, audio, cam, content.materials.fist);

            if (showDebugPov && (Application.isEditor || Debug.isDebugBuild))
                DebugPovSwitcher.Create(hudCanvas.transform, cam, player, content.materials.fist);

            // Touch controls: stick (or WASD) walks, a drag on free screen looks, the buttons fight.
            System.Func<Vector2> move = () => Vector2.ClampMagnitude(hud.Stick.Value + PlayerRig.KeyboardMove, 1f);
            var locomotion = PlayerLocomotion.Create(gameObject, cam, move);
            player.Locomotion = locomotion;
            hud.Look.Dragged += rig.Look;
            rig.Threat = hud.SetThreat;
            hud.Look.Clicked += () => { player.SetAttackHeld(true); player.SetAttackHeld(false); }; // laptop: click = attack
            hud.Attack.Pressed += () => player.SetAttackHeld(true);
            hud.Attack.Released += () => player.SetAttackHeld(false);
            hud.Block.Pressed += () => player.SetBlockHeld(true);
            hud.Block.Released += () => player.SetBlockHeld(false);
            hud.Dodge.Pressed += () => player.TryDodge(move());
            hud.Attack.Cooldown = () => player.AttackCooldown01;
            hud.Dodge.Cooldown = () => player.DodgeCooldown01;
            player.CombatEnabledChanged += hud.SetActionsVisible;

            var director = gameObject.AddComponent<GameDirector>();
            director.Init(new GameServices
            {
                Content = content,
                Camera = cam,
                KeepPostProcessing = bloom,
                Save = save,
                Progression = progression,
                Inventory = inventory,
                Audio = audio,
                Player = player,
                Locomotion = locomotion,
                Hud = hud,
                System = system,
                Intro = intro,
                Fx = fx,
                Prompt = prompt,
                InventoryPrompt = inventoryPrompt,
                Bag = bag,
                Stats = stats,
                Tutorial = tutorial
            });
            Debug.Log($"[MonarkX] Bootstrap complete. Save: {save.FilePath}. Laptop: WASD walk, right-drag look, click attack, Space block, Shift dodge, F potion, B bag.");
            yield return director.Run();
        }

        /// <summary>
        /// The scene's camera (or a new one), standing free at the scene root: an old AR scene parents it under an XR
        /// Origin and may drive it with a TrackedPoseDriver, both of which are switched off here.
        /// </summary>
        private Camera SetupCamera()
        {
            if (!playerCamera) playerCamera = Camera.main;
            if (!playerCamera)
            {
                var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
                playerCamera = camGo.AddComponent<Camera>();
            }
            if (!playerCamera.GetComponent<AudioListener>()) playerCamera.gameObject.AddComponent<AudioListener>();
            foreach (var b in playerCamera.GetComponents<Behaviour>())
                if (b && b.GetType().Name == "TrackedPoseDriver") b.enabled = false; // by name: no XR assembly needed
            playerCamera.transform.SetParent(null, true);
            playerCamera.nearClipPlane = 0.05f;
            playerCamera.farClipPlane = 45f;
            return playerCamera;
        }

        private static bool SetupBloom(Camera cam)
        {
            if (!(GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset) || !cam) return false;
            cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var bloom = profile.Add<Bloom>(true);
            bloom.threshold.Override(0.9f);
            bloom.intensity.Override(0.8f);
            bloom.scatter.Override(0.6f);
            bloom.highQualityFiltering.Override(false);
            var go = new GameObject("GlobalVolume_Bloom");
            var volume = go.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.sharedProfile = profile;
            return true;
        }

        private static void EnsureEventSystem()
        {
            if (EventSystem.current || FindAnyObjectByType<EventSystem>()) return;
            var go = new GameObject("EventSystem", typeof(EventSystem));
            go.AddComponent<InputSystemUIInputModule>();
        }

        private static void EnsureDirectionalLight()
        {
            foreach (var l in FindObjectsByType<Light>(FindObjectsSortMode.None))
                if (l.type == LightType.Directional) return;
            var go = new GameObject("Directional Light");
            var light = go.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.1f;
            light.shadows = LightShadows.None;
            go.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        }
    }
}
