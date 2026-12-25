using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using MonarkX.Data;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace MonarkX.EditorTools
{
    /// <summary>
    /// Menu: MonarkX → Import Boss and Arena Art.
    /// Configures Art/Shardmaw/Shardmaw.fbx (Generic rig, clips renamed to their take names, Idle/Stalk looping),
    /// builds an AnimatorController with one state per clip (the boss CrossFades by name from code, no transitions,
    /// no root motion), builds URP Lit materials from the PNGs next to each FBX, saves Shardmaw.prefab and
    /// Arena.prefab, and fills Data/ArtLibrary.asset + GameContent.art. Missing files fall back to placeholders.
    /// </summary>
    public static class ArtImporter
    {
        private const string ArtDir = "Assets/_Project/Art";
        private const string ArenaFbx = ArtDir + "/Arena/Arena.fbx";
        private const string ShardmawFbx = ArtDir + "/Shardmaw/Shardmaw.fbx";
        private const string DataDir = "Assets/_Project/Data";
        private const string MatDir = "Assets/_Project/Materials";

        private static readonly string[] LoopClips = { BossClips.Idle, BossClips.Stalk };
        private static readonly string[] RequiredClips =
            { "Idle", "Stalk", "Roar", "SwipeR", "SwipeL", "Combo3", "Slam", "Lunge", "ShardBurst", "Stagger", "Death" };

        [MenuItem("MonarkX/Import Boss and Arena Art", priority = 3)]
        public static void ImportMenu()
        {
            var content = AssetDatabase.LoadAssetAtPath<GameContent>(DataDir + "/GameContent.asset");
            if (!content)
            {
                EditorUtility.DisplayDialog("MonarkX", "Run MonarkX → Create Vertical Slice Scene first (it creates Data/GameContent.asset).", "OK");
                return;
            }
            EnsureBossData(content);
            ImportInto(content, true);
        }

        public static void ImportInto(GameContent content, bool showDialog)
        {
            var report = new StringBuilder();
            const string libPath = DataDir + "/ArtLibrary.asset";
            var lib = AssetDatabase.LoadAssetAtPath<ArtLibrary>(libPath);
            if (!lib)
            {
                lib = ScriptableObject.CreateInstance<ArtLibrary>();
                AssetDatabase.CreateAsset(lib, libPath);
            }
            lib.shardmawPrefab = ImportShardmaw(report);
            lib.arenaPrefab = ImportArena(report);
            EditorUtility.SetDirty(lib);
            content.art = lib;
            EditorUtility.SetDirty(content);
            AssetDatabase.SaveAssets();

            Debug.Log("[MonarkX] Art import\n" + report);
            if (showDialog) EditorUtility.DisplayDialog("MonarkX — Art import", report.ToString(), "OK");
        }

        /// <summary>Creates the boss / D-gate / particle-material assets that older GameContent assets lack.</summary>
        public static void EnsureBossData(GameContent content)
        {
            var e = content.startingGate;
            if (!e) return;
            if (!e.boss)
            {
                e.boss = LoadOrCreate($"{DataDir}/Boss_Shardmaw.asset", BossDefinition.CreateShardmaw);
                EditorUtility.SetDirty(e);
            }
            if (content.nextGates == null || content.nextGates.Length == 0)
            {
                var defaults = GameContent.CreateRuntimeDefaults(false);
                var d = defaults.nextGates[0];
                var azure = LoadOrCreate($"{DataDir}/Boss_AzureShardmaw.asset",
                    () => e.boss.CreateVariant(d.boss.id, d.boss.displayName, 1.6f, d.boss.crackColor, d.boss.xpReward));
                var gateD = LoadOrCreate($"{DataDir}/GateRank_D.asset", () => Object.Instantiate(d));
                gateD.name = "GateRank_D";
                gateD.boss = azure;
                EditorUtility.SetDirty(gateD);
                content.nextGates = new[] { gateD, e };
                EditorUtility.SetDirty(content);
            }
            if (content.materials && !content.materials.portalParticle)
            {
                content.materials.portalParticle = LoadOrCreate($"{MatDir}/MX_PortalParticle.mat",
                    () => MaterialLibrary.CreateParticle("MX_PortalParticle"));
                EditorUtility.SetDirty(content.materials);
            }
            AssetDatabase.SaveAssets();
        }

        private static T LoadOrCreate<T>(string path, System.Func<T> create) where T : Object
        {
            var existing = AssetDatabase.LoadAssetAtPath<T>(path);
            if (existing) return existing;
            var dir = Path.GetDirectoryName(path)?.Replace('\\', '/');
            if (!string.IsNullOrEmpty(dir) && !AssetDatabase.IsValidFolder(dir))
                AssetDatabase.CreateFolder(Path.GetDirectoryName(dir)?.Replace('\\', '/'), Path.GetFileName(dir));
            var obj = create();
            AssetDatabase.CreateAsset(obj, path);
            return obj;
        }

        // ---------------- Shardmaw ----------------

        private static GameObject ImportShardmaw(StringBuilder report)
        {
            if (!File.Exists(ShardmawFbx))
            {
                report.AppendLine($"• {ShardmawFbx} not found → the fight uses the procedural Shardmaw.");
                return null;
            }
            var imp = (ModelImporter)AssetImporter.GetAtPath(ShardmawFbx);
            imp.animationType = ModelImporterAnimationType.Generic;
            imp.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            imp.importAnimation = true;
            imp.materialImportMode = ModelImporterMaterialImportMode.None; // materials come from the PNGs below
            var clips = imp.defaultClipAnimations;
            foreach (var c in clips)
            {
                int bar = c.name.LastIndexOf('|'); // Blender exports "Armature|Idle"
                if (bar >= 0) c.name = c.name.Substring(bar + 1);
                c.loopTime = LoopClips.Contains(c.name);
            }
            imp.clipAnimations = clips;
            imp.SaveAndReimport();

            var dir = Path.GetDirectoryName(ShardmawFbx)?.Replace('\\', '/');
            var controller = BuildController(dir + "/Shardmaw.controller", report);
            var mat = BuildMaterial(dir, "Shardmaw", report);

            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ShardmawFbx);
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(model);
            PrefabUtility.UnpackPrefabInstance(inst, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            var anim = inst.GetComponent<Animator>();
            if (!anim) anim = inst.AddComponent<Animator>();
            anim.runtimeAnimatorController = controller;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            if (mat) ApplyMaterial(inst, mat);
            var prefab = PrefabUtility.SaveAsPrefabAsset(inst, dir + "/Shardmaw.prefab");
            Object.DestroyImmediate(inst);
            report.AppendLine($"• Shardmaw: prefab, controller ({clips.Length} clips) and material built.");
            return prefab;
        }

        private static AnimatorController BuildController(string path, StringBuilder report)
        {
            AssetDatabase.DeleteAsset(path); // rebuilt from the clips every time
            var ctrl = AnimatorController.CreateAnimatorControllerAtPath(path);
            var sm = ctrl.layers[0].stateMachine;
            var found = new HashSet<string>();
            foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(ShardmawFbx).OfType<AnimationClip>())
            {
                if (clip.name.StartsWith("__preview__") || !found.Add(clip.name)) continue;
                var state = sm.AddState(clip.name);
                state.motion = clip;
                if (clip.name == BossClips.Idle) sm.defaultState = state;
            }
            var missing = RequiredClips.Where(c => !found.Contains(c)).ToArray();
            if (missing.Length > 0)
                report.AppendLine($"• WARNING: Shardmaw.fbx has no clip named {string.Join(", ", missing)}. Those moves will freeze on the last pose.");
            return ctrl;
        }

        // ---------------- Arena ----------------

        private static GameObject ImportArena(StringBuilder report)
        {
            if (!File.Exists(ArenaFbx))
            {
                report.AppendLine($"• {ArenaFbx} not found → the procedural arena (DungeonShell) is used.");
                return null;
            }
            var imp = (ModelImporter)AssetImporter.GetAtPath(ArenaFbx);
            imp.animationType = ModelImporterAnimationType.None;
            imp.importAnimation = false;
            imp.materialImportMode = ModelImporterMaterialImportMode.None;
            imp.SaveAndReimport();

            var dir = Path.GetDirectoryName(ArenaFbx)?.Replace('\\', '/');
            var mat = BuildMaterial(dir, "Arena", report);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ArenaFbx);
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(model);
            PrefabUtility.UnpackPrefabInstance(inst, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            foreach (var col in inst.GetComponentsInChildren<Collider>()) Object.DestroyImmediate(col);
            if (mat) ApplyMaterial(inst, mat);
            var prefab = PrefabUtility.SaveAsPrefabAsset(inst, dir + "/Arena.prefab");
            Object.DestroyImmediate(inst);
            report.AppendLine("• Arena: prefab and material built.");
            return prefab;
        }

        // ---------------- materials ----------------

        /// <summary>URP Lit material from *_BaseColor / *_Normal / *_MetallicSmoothness / *_Emission / *_AO PNGs in dir.</summary>
        private static Material BuildMaterial(string dir, string name, StringBuilder report)
        {
            string baseMap = null, normal = null, metal = null, emission = null, emissionMask = null, ao = null;
            foreach (var file in Directory.GetFiles(dir, "*.png"))
            {
                var path = file.Replace('\\', '/');
                var n = Path.GetFileNameWithoutExtension(path).ToLowerInvariant();
                if (n.Contains("basecolor") || n.Contains("albedo")) baseMap = path;
                else if (n.Contains("normal")) normal = path;
                else if (n.Contains("metallic")) metal = path;
                else if (n.Contains("emissionmask")) emissionMask = path;
                else if (n.Contains("emission") || n.Contains("emissive")) emission = path;
                else if (n.EndsWith("_ao") || n.Contains("occlusion")) ao = path;
            }
            emission = emissionMask ?? emission; // a grey mask tints cleanly per boss (cyan / blue cracks)
            if (baseMap == null) report.AppendLine($"• WARNING: no *_BaseColor.png in {dir}.");

            ConfigureTexture(normal, TextureImporterType.NormalMap, false);
            ConfigureTexture(metal, TextureImporterType.Default, false);
            ConfigureTexture(ao, TextureImporterType.Default, false);
            ConfigureTexture(baseMap, TextureImporterType.Default, true);
            ConfigureTexture(emission, TextureImporterType.Default, true);

            var mat = new Material(MaterialLibrary.FindLitShader()) { name = name };
            MaterialLibrary.SetColor(mat, Color.white);
            SetTex(mat, baseMap, "_BaseMap", "_MainTex");
            if (SetTex(mat, normal, "_BumpMap")) mat.EnableKeyword("_NORMALMAP");
            if (SetTex(mat, metal, "_MetallicGlossMap"))
            {
                mat.EnableKeyword("_METALLICSPECGLOSSMAP");
                if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 1f);
                if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 1f);
            }
            if (SetTex(mat, ao, "_OcclusionMap")) mat.EnableKeyword("_OCCLUSIONMAP");
            if (SetTex(mat, emission, "_EmissionMap")) MaterialLibrary.SetEmission(mat, Color.white); // runtime tints it per boss

            var matPath = $"{dir}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        private static void ConfigureTexture(string path, TextureImporterType type, bool srgb)
        {
            if (path == null || !(AssetImporter.GetAtPath(path) is TextureImporter ti)) return;
            if (ti.textureType == type && ti.sRGBTexture == srgb) return;
            ti.textureType = type;
            ti.sRGBTexture = srgb;
            ti.SaveAndReimport();
        }

        private static bool SetTex(Material m, string path, params string[] props)
        {
            if (path == null) return false;
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (!tex) return false;
            bool any = false;
            foreach (var p in props)
                if (m.HasProperty(p))
                {
                    m.SetTexture(p, tex);
                    any = true;
                }
            return any;
        }

        private static void ApplyMaterial(GameObject root, Material mat)
        {
            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = Enumerable.Repeat(mat, Mathf.Max(1, r.sharedMaterials.Length)).ToArray();
        }
    }
}
