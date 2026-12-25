using UnityEditor;
using UnityEditor.XR.ARCore;
using UnityEditor.XR.ARKit;
using UnityEngine;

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
            var kit = ARKitSettings.GetOrCreateSettings();
            if (kit.requirement != ARKitSettings.Requirement.Required)
            {
                kit.requirement = ARKitSettings.Requirement.Required;
                EditorUtility.SetDirty(kit);
                Debug.Log("[MonarkX] ARKit requirement set to Required.");
            }
            AssetDatabase.SaveAssets();
        }
    }
}
