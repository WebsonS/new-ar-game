using System.IO;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Gameplay;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MonarkX.EditorTools
{
    /// <summary>
    /// Menu: MonarkX → Create Vertical Slice Scene. Makes sure URP is set up, generates the data assets and materials,
    /// and writes the scene: a light, a plain camera, the EventSystem and the bootstrap (it builds everything else).
    /// </summary>
    public static class VerticalSliceSceneBuilder
    {
        private const string Root = "Assets/_Project";
        private const string DataDir = Root + "/Data";
        private const string MatDir = Root + "/Materials";
        private const string UrpDir = Root + "/Rendering";
        private const string SceneDir = Root + "/Scenes";
        private const string ScenePath = SceneDir + "/VerticalSlice.unity";

        [MenuItem("MonarkX/Create Vertical Slice Scene", priority = 0)]
        public static void CreateScene()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            EnsureUrp(); // before the content, so its materials pick URP shaders
            EnsureFolders();
            var content = CreateOrLoadContent();

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Light
            var lightGo = new GameObject("Directional Light");
            var light = lightGo.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.1f;
            light.shadows = LightShadows.None;
            lightGo.transform.rotation = Quaternion.Euler(50f, -30f, 0f);

            // Player camera (the bootstrap turns it into the first-person rig at eye height)
            var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
            camGo.transform.position = new Vector3(0f, PlayerRig.EyeHeight, 0f);
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = Color.black;
            cam.nearClipPlane = 0.05f;
            cam.farClipPlane = 45f;
            camGo.AddComponent<AudioListener>();

            // UI event system (Input System)
            var es = new GameObject("EventSystem", typeof(EventSystem));
            es.AddComponent<InputSystemUIInputModule>();

            // Bootstrap
            var bootGo = new GameObject("MonarkX Bootstrap");
            var boot = bootGo.AddComponent<GameBootstrap>();
            boot.content = content;
            boot.playerCamera = cam;

            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AddSceneToBuildSettings(ScenePath);
            AssetDatabase.SaveAssets();
            Selection.activeObject = bootGo;
            Debug.Log($"[MonarkX] Created {ScenePath}. Press Play: WASD walk, right-drag look, click attack, Space block, Shift dodge.");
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

        private static void EnsureUrp()
        {
            if (GraphicsSettings.defaultRenderPipeline) return;
            Directory.CreateDirectory(UrpDir);
            AssetDatabase.Refresh();
            var data = ScriptableObject.CreateInstance<UniversalRendererData>();
            data.postProcessData = AssetDatabase.LoadAssetAtPath<PostProcessData>(
                "Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.asset");
            AssetDatabase.CreateAsset(data, UrpDir + "/URP_Renderer.asset");
            var urp = UniversalRenderPipelineAsset.Create(data);
            AssetDatabase.CreateAsset(urp, UrpDir + "/URP_Asset.asset");
            GraphicsSettings.defaultRenderPipeline = urp;
            AssetDatabase.SaveAssets();
        }

        private static void EnsureFolders()
        {
            foreach (var dir in new[] { DataDir, MatDir, SceneDir })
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
