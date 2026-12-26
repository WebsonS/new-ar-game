using System.Collections;
using MonarkX.AR;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using MonarkX.UI;
using Unity.XR.CoreUtils;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.XR.ARFoundation;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Scene entry point. Resolves AR components (or builds the no-AR fallback), creates services and the
    /// runtime UI, then starts the GameDirector. The only component the scene needs besides AR Foundation.
    /// </summary>
    [DefaultExecutionOrder(-100)]
    public class GameBootstrap : MonoBehaviour
    {
        [Header("Data (optional – runtime defaults are used if empty)")]
        public GameContent content;

        [Header("AR (auto-found if empty)")]
        public ARSession arSession;
        public XROrigin xrOrigin;
        public ARRaycastManager raycastManager;
        public ARPlaneManager planeManager;
        public ARAnchorManager anchorManager;
        public Camera arCamera;

        [Header("Options")]
        [Tooltip("Skip AR entirely (Editor testing without XR Simulation).")]
        public bool forceNoAR;
        [Tooltip("Allow the no-AR fallback in player builds (development only).")]
        public bool allowFallbackInBuilds;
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

            ResolveReferences();
            EnsureEventSystem();
            EnsureDirectionalLight();

            bool arMode = false;
            yield return DetermineArMode(result => arMode = result);

            if (!arMode && !Application.isEditor && !allowFallbackInBuilds)
            {
                ShowFatal("AR is not supported on this device (ARCore / ARKit required).");
                yield break;
            }
            GameObject fallbackGround = null;
            if (!arMode) fallbackGround = SetupFallback();

            bool bloom = enableBloom && SetupBloom(arCamera);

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
            var safety = gameObject.AddComponent<SessionSafety>();
            safety.Init(arCamera, arMode);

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
            var intro = IntroSequence.Build(introCanvas.transform, audio, arCamera);
            var fxCanvas = UIFactory.CreateCanvas("ScreenFxCanvas", 35);
            var fx = ScreenFx.Build(fxCanvas.transform);

            // Player
            var input = gameObject.AddComponent<GestureInput>();
            input.enabled = false;
            input.StickHeld = () => hud.Stick.IsHeld; // no skill swipes while a thumb steers
            var player = gameObject.AddComponent<PlayerCombat>();
            player.GripHand = content.art ? content.art.gripHand : null;
            player.HandsPrefab = content.art ? content.art.hands : null;
            player.PotionPrefab = content.art ? content.art.potion : null;
            player.Init(content.player, progression, inventory, content.potion, audio, arCamera, input, content.materials.fist);

            if (showDebugPov && (Application.isEditor || Debug.isDebugBuild))
                DebugPovSwitcher.Create(hudCanvas.transform, arCamera, player, content.materials.fist);

            // The stick moves the XR Origin in AR (the tracked camera travels with it), or the camera itself without AR.
            var rig = arMode && xrOrigin ? xrOrigin.transform : arCamera.transform;
            var locomotion = PlayerLocomotion.Create(gameObject, arCamera, rig, () => hud.Stick.Value);

            var boundary = ArenaBoundary.Create(arCamera);
            var placement = new ARPlacement(raycastManager, planeManager, arCamera, !arMode, 0f);

            var director = gameObject.AddComponent<GameDirector>();
            director.Init(new GameServices
            {
                Content = content,
                Camera = arCamera,
                ArMode = arMode,
                KeepPostProcessing = bloom,
                Placement = placement,
                Save = save,
                Progression = progression,
                Inventory = inventory,
                Audio = audio,
                Safety = safety,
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
                Boundary = boundary,
                Tutorial = tutorial,
                CameraBackground = arMode ? arCamera.GetComponent<ARCameraBackground>() : null,
                FallbackGround = fallbackGround
            });
            Debug.Log($"[MonarkX] Bootstrap complete. AR mode: {arMode}. Save: {save.FilePath}");
            yield return director.Run();
        }

        private void ResolveReferences()
        {
            if (!arSession) arSession = FindAnyObjectByType<ARSession>();
            if (!xrOrigin) xrOrigin = FindAnyObjectByType<XROrigin>();
            if (xrOrigin)
            {
                if (!raycastManager) raycastManager = xrOrigin.GetComponent<ARRaycastManager>();
                if (!planeManager) planeManager = xrOrigin.GetComponent<ARPlaneManager>();
                if (!anchorManager) anchorManager = xrOrigin.GetComponent<ARAnchorManager>();
                if (!arCamera) arCamera = xrOrigin.Camera;
            }
            if (!arCamera) arCamera = Camera.main;
            if (!arCamera)
            {
                var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
                arCamera = camGo.AddComponent<Camera>();
                camGo.AddComponent<AudioListener>();
            }
            arCamera.nearClipPlane = 0.05f;
            arCamera.farClipPlane = 30f;
        }

        private IEnumerator DetermineArMode(System.Action<bool> result)
        {
            if (forceNoAR || !arSession || !xrOrigin || !raycastManager || !planeManager)
            {
                result(false);
                yield break;
            }
            if (ARSession.state == ARSessionState.None || ARSession.state == ARSessionState.CheckingAvailability)
                yield return ARSession.CheckAvailability();
            if (ARSession.state == ARSessionState.NeedsInstall)
                yield return ARSession.Install();
            result(ARSession.state != ARSessionState.Unsupported && ARSession.state != ARSessionState.NeedsInstall &&
                   ARSession.state != ARSessionState.None);
        }

        private GameObject SetupFallback()
        {
            Debug.Log("[MonarkX] Running without AR (Editor fallback rig). WASD or the on-screen stick = walk, RMB = look, LMB = touch.");
            if (arSession) arSession.enabled = false;
            if (planeManager) planeManager.enabled = false;
            var background = arCamera.GetComponent<ARCameraBackground>();
            if (background) background.enabled = false;
            var manager = arCamera.GetComponent<ARCameraManager>();
            if (manager) manager.enabled = false;
            var tpd = arCamera.GetComponent<UnityEngine.InputSystem.XR.TrackedPoseDriver>();
            if (tpd) tpd.enabled = false;
            return EditorFallbackRig.Create(arCamera, content.materials.ground).Ground;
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

        private static void ShowFatal(string message)
        {
            var canvas = UIFactory.CreateCanvas("FatalCanvas", 100);
            var bg = UIFactory.CreateImage(canvas.transform, "Bg", Color.black, true);
            UIFactory.Stretch(bg.rectTransform);
            var t = UIFactory.Label(canvas.transform, "Msg", "[ SYSTEM ]\n\n" + message, 44, TextAnchor.MiddleCenter, UIFactory.SystemBlue);
            UIFactory.Stretch(t.rectTransform, 80);
            Debug.LogError("[MonarkX] " + message);
        }
    }
}
