using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.XR.Management;
using UnityEditor.XR.Management.Metadata;
using UnityEngine;
using UnityEngine.XR.Management;

namespace MonarkX.EditorTools
{
    /// <summary>
    /// One menu item (or -executeMethod MonarkX.EditorTools.PhoneBuild.BuildAndroid) that sets every Android setting the
    /// AR game needs and writes Builds/MonarkX.apk: ARCore loader on, IL2CPP + ARM64, Android 7.0+ (API 24), OpenGL ES 3,
    /// portrait, the one scene, and the runtime-made shaders kept in the build.
    /// </summary>
    public static class PhoneBuild
    {
        public const string Scene = "Assets/_Project/Scenes/VerticalSlice.unity";
        public const string ApkPath = "Builds/MonarkX.apk";
        private const string KeepDir = "Assets/_Project/Resources/ShaderKeep";

        [MenuItem("MonarkX/Build Android APK", priority = 40)]
        public static void BuildAndroid()
        {
            // Optional SDK folder (Unity's own SDK can lack CMake 3.22.1): env MONARKX_ANDROID_SDK or -androidSdk <path>
            string sdk = System.Environment.GetEnvironmentVariable("MONARKX_ANDROID_SDK");
            var args = System.Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
                if (args[i] == "-androidSdk") sdk = args[i + 1];
            if (!string.IsNullOrEmpty(sdk) && Directory.Exists(sdk))
            {
                EditorPrefs.SetBool("SdkUseEmbedded", false); // otherwise Unity keeps its own bundled SDK
                EditorPrefs.SetString("AndroidSdkRoot", sdk);
                Debug.Log($"[MonarkX] Android SDK: {sdk}");
            }
            // Test builds: Gradle "debug" type skips the release lint pass (it filled a 6 GB disk); add -release for a store build.
            EditorUserBuildSettings.androidBuildType = System.Array.IndexOf(args, "-release") >= 0 ? AndroidBuildType.Release : AndroidBuildType.Debug;
            ConfigureAndroid();
            Directory.CreateDirectory("Builds");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { Scene },
                locationPathName = ApkPath,
                target = BuildTarget.Android,
                options = BuildOptions.None,
            });
            var s = report.summary;
            Debug.Log($"[MonarkX] Android build {s.result}: {Path.GetFullPath(ApkPath)} ({s.totalSize / (1024 * 1024)} MB, {s.totalErrors} errors)");
            if (Application.isBatchMode) EditorApplication.Exit(s.result == BuildResult.Succeeded ? 0 : 1);
        }

        [MenuItem("MonarkX/Apply Android Phone Settings", priority = 41)]
        public static void ConfigureAndroid()
        {
            ArRequirementSetup.Apply(); // ARCore + ARKit Required, AR background renderer feature
            var android = NamedBuildTarget.Android;
            PlayerSettings.SetApplicationIdentifier(android, "com.monarkx.ar");
            PlayerSettings.SetScriptingBackend(android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel24; // ARCore Required needs 7.0+
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { UnityEngine.Rendering.GraphicsDeviceType.OpenGLES3 });
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.Portrait;
            PlayerSettings.iOS.cameraUsageDescription = "The game shows your room through the camera and places the dungeon on your floor.";
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(Scene, true) };
            EnableArCoreLoader();
            KeepRuntimeShaders();
            CompressTextures();
            AssetDatabase.SaveAssets();
            Debug.Log("[MonarkX] Android phone settings applied.");
        }

        /// <summary>XR Plug-in Management: Android uses the ARCore loader and starts it with the app.</summary>
        private static void EnableArCoreLoader()
        {
            EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out XRGeneralSettingsPerBuildTarget perTarget);
            if (!perTarget)
            {
                perTarget = ScriptableObject.CreateInstance<XRGeneralSettingsPerBuildTarget>();
                Directory.CreateDirectory("Assets/XR");
                AssetDatabase.CreateAsset(perTarget, "Assets/XR/XRGeneralSettingsPerBuildTarget.asset");
                EditorBuildSettings.AddConfigObject(XRGeneralSettings.k_SettingsKey, perTarget, true);
            }
            var settings = perTarget.SettingsForBuildTarget(BuildTargetGroup.Android);
            if (!settings)
            {
                settings = ScriptableObject.CreateInstance<XRGeneralSettings>();
                settings.name = "Android Settings";
                perTarget.SetSettingsForBuildTarget(BuildTargetGroup.Android, settings);
                AssetDatabase.AddObjectToAsset(settings, perTarget);
            }
            if (!settings.Manager)
            {
                var manager = ScriptableObject.CreateInstance<XRManagerSettings>();
                manager.name = "Android Providers";
                settings.Manager = manager;
                AssetDatabase.AddObjectToAsset(manager, perTarget);
            }
            settings.InitManagerOnStart = true;
            XRPackageMetadataStore.AssignLoader(settings.Manager, "UnityEngine.XR.ARCore.ARCoreLoader", BuildTargetGroup.Android);
            EditorUtility.SetDirty(perTarget);
        }

        /// <summary>
        /// ASTC on Android with size caps (sharedassets was 280 MB uncompressed). Things seen up close stay at 2048:
        /// hands, monsters, bosses. Weapons and the potion 1024, the hall and everything else 1024.
        /// </summary>
        private static void CompressTextures()
        {
            EditorUserBuildSettings.androidBuildSubtarget = MobileTextureSubtarget.ASTC;
            foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/_Project/Art" }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) continue;
                bool close = path.Contains("/Hands/") || path.Contains("/Shardmaw/") || path.Contains("/Hask/") ||
                             path.Contains("/Vesk/") || path.Contains("/Skrag/") || path.Contains("/Whelp/");
                var want = new TextureImporterPlatformSettings
                {
                    name = "Android", overridden = true, maxTextureSize = close ? 2048 : 1024,
                    format = TextureImporterFormat.ASTC_6x6, compressionQuality = 50,
                };
                var have = ti.GetPlatformTextureSettings("Android");
                if (have.overridden && have.maxTextureSize == want.maxTextureSize && have.format == want.format) continue;
                ti.SetPlatformTextureSettings(want);
                ti.SaveAndReimport();
            }
        }

        /// <summary>Materials made in code use Shader.Find; a material in Resources keeps each of those shaders in the build.</summary>
        private static void KeepRuntimeShaders()
        {
            Directory.CreateDirectory(KeepDir);
            foreach (var name in new[] { "Universal Render Pipeline/Lit", "Universal Render Pipeline/Unlit",
                                         "Universal Render Pipeline/Particles/Unlit" })
            {
                var shader = Shader.Find(name);
                if (!shader) continue;
                var path = $"{KeepDir}/Keep_{name.Replace('/', '_').Replace(' ', '_')}.mat";
                if (AssetDatabase.LoadAssetAtPath<Material>(path)) continue;
                var m = new Material(shader);
                if (name.EndsWith("/Lit")) { m.EnableKeyword("_EMISSION"); m.EnableKeyword("_NORMALMAP"); }
                AssetDatabase.CreateAsset(m, path);
            }
        }
    }
}
