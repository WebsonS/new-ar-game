using UnityEditor;
using UnityEditor.XR.ARCore;
using UnityEditor.XR.ARKit;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.XR.ARFoundation;

namespace MonarkX.EditorTools
{
    /// <summary>
    /// Marks AR as REQUIRED on both platforms. Android: the Play Store lists the game only for ARCore phones and
    /// installs "Google Play Services for AR" automatically with it, so players never install anything by hand.
    /// iOS: ARKit is part of iOS, and the App Store hides the game from devices without it.
    /// Runs on every editor load; also available as MonarkX/Set AR Required.
    /// </summary>
    [InitializeOnLoad]
    public static class ArRequirementSetup
    {
        static ArRequirementSetup() => EditorApplication.delayCall += Apply;

        [MenuItem("MonarkX/Set AR Required (ARCore + ARKit)")]
        public static void Apply()
        {
            var core = ARCoreSettings.GetOrCreateSettings();
            if (core.requirement != ARCoreSettings.Requirement.Required)
            {
                core.requirement = ARCoreSettings.Requirement.Required;
                EditorUtility.SetDirty(core);
                Debug.Log("[MonarkX] ARCore requirement set to Required.");
            }
            if (core.depth != ARCoreSettings.Requirement.Optional) // no occlusion yet: don't hide the game from phones without depth
            {
                core.depth = ARCoreSettings.Requirement.Optional;
                EditorUtility.SetDirty(core);
            }
            var kit = ARKitSettings.GetOrCreateSettings();
            if (kit.requirement != ARKitSettings.Requirement.Required)
            {
                kit.requirement = ARKitSettings.Requirement.Required;
                EditorUtility.SetDirty(kit);
                Debug.Log("[MonarkX] ARKit requirement set to Required.");
            }
            EnsureArBackgroundFeature();
            AssetDatabase.SaveAssets();
        }

        /// <summary>Without the AR Background Renderer Feature, URP draws a black screen instead of the camera
        /// feed on device. Adds it to every UniversalRendererData asset in the project that lacks it.</summary>
        [MenuItem("MonarkX/Add AR Background Renderer Feature")]
        public static void EnsureArBackgroundFeature()
        {
            foreach (var guid in AssetDatabase.FindAssets("t:UniversalRendererData"))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                if (!path.StartsWith("Assets/")) continue;
                var data = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(path);
                if (!data || data.rendererFeatures.Any(f => f is ARBackgroundRendererFeature)) continue;

                var feature = ScriptableObject.CreateInstance<ARBackgroundRendererFeature>();
                feature.name = "ARBackgroundRendererFeature";
                AssetDatabase.AddObjectToAsset(feature, data);
                AssetDatabase.TryGetGUIDAndLocalFileIdentifier(feature, out _, out long localId);

                // Same bookkeeping URP's renderer-data inspector does when you press "Add Renderer Feature".
                var so = new SerializedObject(data);
                var list = so.FindProperty("m_RendererFeatures");
                var map = so.FindProperty("m_RendererFeatureMap");
                list.arraySize++;
                list.GetArrayElementAtIndex(list.arraySize - 1).objectReferenceValue = feature;
                map.arraySize++;
                map.GetArrayElementAtIndex(map.arraySize - 1).longValue = localId;
                so.ApplyModifiedProperties();
                EditorUtility.SetDirty(data);
                Debug.Log($"[MonarkX] Added AR Background Renderer Feature to {path}.");
            }
        }
    }
}
