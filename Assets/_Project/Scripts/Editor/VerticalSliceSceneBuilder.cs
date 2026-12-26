using System.IO;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Gameplay;
using Unity.XR.CoreUtils;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.UI;
using UnityEngine.InputSystem.XR;
using UnityEngine.SceneManagement;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace MonarkX.EditorTools
{
    /// <summary>Menu: MonarkX → Create Vertical Slice Scene. Generates data assets, materials, plane prefab and the scene.</summary>
    public static class VerticalSliceSceneBuilder
    {
        private const string Root = "Assets/_Project";
        private const string DataDir = Root + "/Data";
        private const string MatDir = Root + "/Materials";
        private const string PrefabDir = Root + "/Prefabs";
        private const string SceneDir = Root + "/Scenes";
        private const string ScenePath = SceneDir + "/VerticalSlice.unity";

        [MenuItem("MonarkX/Create Vertical Slice Scene", priority = 0)]
        public static void CreateScene()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            EnsureFolders();
            var content = CreateOrLoadContent();
            var planePrefab = CreatePlanePrefab(content.materials);

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Light
            var lightGo = new GameObject("Directional Light");
            var light = lightGo.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.1f;
            light.shadows = LightShadows.None;
            lightGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);

            // AR Session
            var sessionGo = new GameObject("AR Session");
            var session = sessionGo.AddComponent<ARSession>();
            sessionGo.AddComponent<ARInputManager>();

            // XR Origin (Mobile AR)
            var originGo = new GameObject("XR Origin (Mobile AR)");
            var origin = originGo.AddComponent<XROrigin>();
            var offset = new GameObject("Camera Offset");
            offset.transform.SetParent(originGo.transform, false);
            var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
            camGo.transform.SetParent(offset.transform, false);
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = Color.black;
            cam.nearClipPlane = 0.05f;
            cam.farClipPlane = 30f;
            camGo.AddComponent<AudioListener>();
            camGo.AddComponent<ARCameraManager>();
            camGo.AddComponent<ARCameraBackground>();
            ConfigureTrackedPoseDriver(camGo.AddComponent<TrackedPoseDriver>());
            origin.Camera = cam;
            origin.CameraFloorOffsetObject = offset;

            var raycast = originGo.AddComponent<ARRaycastManager>();
            var planes = originGo.AddComponent<ARPlaneManager>();
            planes.planePrefab = planePrefab;
            planes.requestedDetectionMode = PlaneDetectionMode.Horizontal;
            var anchors = originGo.AddComponent<ARAnchorManager>();

            // UI event system (Input System)
            var es = new GameObject("EventSystem", typeof(EventSystem));
            es.AddComponent<InputSystemUIInputModule>();

            // Bootstrap
            var bootGo = new GameObject("MonarkX Bootstrap");
            var boot = bootGo.AddComponent<GameBootstrap>();
            boot.content = content;
            boot.arSession = session;
            boot.xrOrigin = origin;
            boot.raycastManager = raycast;
            boot.planeManager = planes;
            boot.anchorManager = anchors;
            boot.arCamera = cam;

            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AddSceneToBuildSettings(ScenePath);
            AssetDatabase.SaveAssets();
            Selection.activeObject = bootGo;
            Debug.Log($"[MonarkX] Created {ScenePath}. Make sure your URP Renderer has the 'AR Background Renderer Feature'.");
        }

        [MenuItem("MonarkX/Delete Save File", priority = 20)]
        public static void DeleteSave()
        {
            if (!EditorUtility.DisplayDialog("Delete save?", "Start this project copy's game from Level 1?\nThe old save is kept in save_backups.",
                    "Delete", "Cancel")) return;
            SaveService.CreateDefault().Delete(); // moved into save_backups, never destroyed
            Debug.Log($"[MonarkX] Save moved to {Application.persistentDataPath}/save_backups");
        }

        [MenuItem("MonarkX/Open Save Folder", priority = 21)]
        public static void OpenSaveFolder() => EditorUtility.RevealInFinder(Application.persistentDataPath);

        private static void ConfigureTrackedPoseDriver(TrackedPoseDriver tpd)
        {
            var pos = new InputAction("Position", InputActionType.Value, expectedControlType: "Vector3");
            pos.AddBinding("<HandheldARInputDevice>/devicePosition");
            pos.AddBinding("<XRHMD>/centerEyePosition");
            var rot = new InputAction("Rotation", InputActionType.Value, expectedControlType: "Quaternion");
            rot.AddBinding("<HandheldARInputDevice>/deviceRotation");
            rot.AddBinding("<XRHMD>/centerEyeRotation");
            tpd.positionInput = new InputActionProperty(pos);
            tpd.rotationInput = new InputActionProperty(rot);
            tpd.trackingType = TrackedPoseDriver.TrackingType.RotationAndPosition;
            tpd.updateType = TrackedPoseDriver.UpdateType.UpdateAndBeforeRender;
        }

        private static void EnsureFolders()
        {
            foreach (var dir in new[] { DataDir, MatDir, PrefabDir, SceneDir })
                if (!AssetDatabase.IsValidFolder(dir))
                {
                    var parent = Path.GetDirectoryName(dir)?.Replace('\\', '/');
                    AssetDatabase.CreateFolder(parent, Path.GetFileName(dir));
                }
        }

        private static GameContent CreateOrLoadContent()
        {
            const string contentPath = DataDir + "/GameContent.asset";
            var existing = AssetDatabase.LoadAssetAtPath<GameContent>(contentPath);
            if (existing && existing.materials && existing.materials.monsterBody)
            {
                ArtImporter.EnsureBossData(existing); // older content assets predate bosses
                if (!existing.art) ArtImporter.ImportInto(existing, false);
                return existing;
            }

            var c = GameContent.CreateRuntimeDefaults(true);
            var m = c.materials;
            foreach (var mat in new[] { m.monsterBody, m.monsterGlow, m.portalRim, m.portalCore, m.fist, m.unlitBar, m.ground, m.planeFill, m.portalParticle })
                AssetDatabase.CreateAsset(mat, $"{MatDir}/{mat.name}.mat");
            AssetDatabase.CreateAsset(m, $"{DataDir}/MaterialLibrary.asset");
            AssetDatabase.CreateAsset(c.player, $"{DataDir}/PlayerConfig.asset");
            AssetDatabase.CreateAsset(c.xpCurve, $"{DataDir}/XpCurve.asset");
            AssetDatabase.CreateAsset(c.potion, $"{DataDir}/Item_RecoveryPotion.asset");
            AssetDatabase.CreateAsset(c.startingGate.boss, $"{DataDir}/{c.startingGate.boss.name}.asset");
            AssetDatabase.CreateAsset(c.startingGate, $"{DataDir}/GateRank_E.asset");
            foreach (var g in c.nextGates)
            {
                if (g == c.startingGate) continue;
                AssetDatabase.CreateAsset(g.boss, $"{DataDir}/{g.boss.name}.asset");
                AssetDatabase.CreateAsset(g, $"{DataDir}/{g.name}.asset");
            }
            foreach (var mon in c.monsters)
                AssetDatabase.CreateAsset(mon, $"{DataDir}/{mon.name}.asset");
            if (existing) AssetDatabase.DeleteAsset(contentPath);
            AssetDatabase.CreateAsset(c, contentPath);
            AssetDatabase.SaveAssets();
            ArtImporter.ImportInto(c, false);
            return c;
        }

        private static GameObject CreatePlanePrefab(MaterialLibrary mats)
        {
            const string path = PrefabDir + "/ARPlane_MonarkX.prefab";
            var existing = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (existing) return existing;

            var go = new GameObject("ARPlane_MonarkX");
            go.AddComponent<ARPlane>();
            go.AddComponent<MeshFilter>();
            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = mats.planeFill;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var line = go.AddComponent<LineRenderer>();
            line.widthMultiplier = 0.006f;
            line.loop = true;
            line.useWorldSpace = false;
            line.sharedMaterial = mats.unlitBar;
            line.startColor = line.endColor = new Color(0.5f, 0.89f, 1f);
            go.AddComponent<ARPlaneMeshVisualizer>();
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, path);
            Object.DestroyImmediate(go);
            return prefab;
        }

        private static void AddSceneToBuildSettings(string path)
        {
            var scenes = EditorBuildSettings.scenes;
            foreach (var s in scenes)
                if (s.path == path) return;
            var list = new System.Collections.Generic.List<EditorBuildSettingsScene> { new EditorBuildSettingsScene(path, true) };
            list.AddRange(scenes);
            EditorBuildSettings.scenes = list.ToArray();
        }
    }
}
