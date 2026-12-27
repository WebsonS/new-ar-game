using System;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MonarkX.EditorTools
{
    /// <summary>
    /// Whenever the game scene is open: Game view in a landscape phone shape (1920 × 1080), maximized on Play.
    /// Unity has no public API for this, so it uses reflection and only warns if an editor update breaks it.
    /// </summary>
    [InitializeOnLoad]
    public static class LaptopGameView
    {
        private const int Width = 1920, Height = 1080;
        private const BindingFlags Any = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance |
                                         BindingFlags.Static | BindingFlags.FlattenHierarchy;

        static LaptopGameView()
        {
            if (Application.isBatchMode) return;
            EditorApplication.delayCall += () => ApplyIfPreview(SceneManager.GetActiveScene());
            EditorSceneManager.sceneOpened += (scene, _) => ApplyIfPreview(scene);
        }

        private static void ApplyIfPreview(Scene scene)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode || scene.path != PhoneBuild.Scene) return;
            try { Apply(); }
            catch (Exception e) { Debug.LogWarning($"[MonarkX] Could not set up the Game view: {e.Message}"); }
        }

        private static void Apply()
        {
            var asm = typeof(EditorWindow).Assembly;
            var viewType = asm.GetType("UnityEditor.GameView", true);
            var view = EditorWindow.GetWindow(viewType);
            viewType.GetProperty("selectedSizeIndex", Any).SetValue(view, LandscapeSizeIndex(asm));

            var behavior = viewType.GetProperty("enterPlayModeBehavior", Any);
            behavior.SetValue(view, Enum.Parse(behavior.PropertyType, "PlayMaximized"));
            view.Repaint();
        }

        private static int LandscapeSizeIndex(Assembly asm)
        {
            var sizesType = asm.GetType("UnityEditor.GameViewSizes", true);
            var sizes = typeof(ScriptableSingleton<>).MakeGenericType(sizesType).GetProperty("instance").GetValue(null);
            var group = sizesType.GetProperty("currentGroup", Any).GetValue(sizes);
            var groupType = group.GetType();
            var sizeType = asm.GetType("UnityEditor.GameViewSize", true);
            int Count() => (int)groupType.GetMethod("GetTotalCount", Any).Invoke(group, null);

            var get = groupType.GetMethod("GetGameViewSize", Any);
            for (int i = 0; i < Count(); i++)
            {
                var size = get.Invoke(group, new object[] { i });
                if ((int)sizeType.GetProperty("width", Any).GetValue(size) == Width &&
                    (int)sizeType.GetProperty("height", Any).GetValue(size) == Height) return i;
            }

            var kind = Enum.Parse(asm.GetType("UnityEditor.GameViewSizeType", true), "FixedResolution");
            groupType.GetMethod("AddCustomSize", Any).Invoke(group,
                new[] { Activator.CreateInstance(sizeType, kind, Width, Height, "MonarkX Phone (landscape)") });
            return Count() - 1;
        }
    }
}
