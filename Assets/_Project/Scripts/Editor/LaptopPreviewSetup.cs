using System.IO;
using MonarkX.Gameplay;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MonarkX.EditorTools
{
    /// <summary>Menu: MonarkX → Create Laptop Preview Scene. A copy of the slice scene that plays without AR.</summary>
    public static class LaptopPreviewSetup
    {
        private const string UrpDir = "Assets/_Project/Rendering";
        private const string SlicePath = "Assets/_Project/Scenes/VerticalSlice.unity";
        public const string PreviewPath = "Assets/_Project/Scenes/LaptopPreview.unity";

        [MenuItem("MonarkX/Create Laptop Preview Scene (No AR)", priority = 1)]
        public static void Create()
        {
            EnsureUrp(); // before the scene builder, so its materials pick URP shaders
            VerticalSliceSceneBuilder.CreateScene();
            var scene = EditorSceneManager.OpenScene(SlicePath);
            Object.FindFirstObjectByType<GameBootstrap>().forceNoAR = true;
            EditorSceneManager.SaveScene(scene, PreviewPath);
        }

        [MenuItem("MonarkX/Open Laptop Preview Scene", priority = 2)]
        public static void Open() => EditorSceneManager.OpenScene(PreviewPath);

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
    }
}
