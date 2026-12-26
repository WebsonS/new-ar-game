using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using MonarkX.Data;
using MonarkX.Gameplay;
using MonarkX.Logic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace MonarkX.EditorTools
{
    /// <summary>
    /// Menu: MonarkX → Import Boss and Arena Art.
    /// Configures Art/Shardmaw/Shardmaw.fbx and every Art/&lt;Name&gt;/&lt;Name&gt;.fbx monster (Generic rig, clips renamed
    /// to their take names, locomotion clips looping), builds an AnimatorController per model with one state per clip
    /// (code CrossFades by name, no transitions, no root motion), builds URP Lit materials from the PNGs next to each
    /// FBX, imports Art/DungeonHall/DungeonHall.fbx (one material per T_&lt;Set&gt;_* texture set, COL_* meshes →
    /// MeshColliders with renderers off) and its layout JSON, saves the prefabs and fills Data/ArtLibrary.asset +
    /// GameContent.art. Missing files fall back to the procedural versions.
    /// </summary>
    public static class ArtImporter
    {
        private const string ArtDir = "Assets/_Project/Art";
        private const string ArenaFbx = ArtDir + "/Arena/Arena.fbx";
        private const string ShardmawFbx = ArtDir + "/Shardmaw/Shardmaw.fbx";
        private const string HallDir = ArtDir + "/DungeonHall";
        private const string HallFbx = HallDir + "/DungeonHall.fbx";
        private const string HallLayoutJson = HallDir + "/DungeonHall_layout.json";
        private const string DataDir = "Assets/_Project/Data";
        private const string MatDir = "Assets/_Project/Materials";

        private static readonly string[] LoopClips = { BossClips.Idle, BossClips.Stalk, "Wander", "Chase", "Sniff", "Rummage", "Gnaw" };
        private static readonly string[] RequiredClips =
            { "Idle", "Stalk", "Roar", "SwipeR", "SwipeL", "Combo3", "Slam", "Lunge", "ShardBurst", "Stagger", "Death" };
        private static readonly string[] MonsterClips = { "Idle", "Wander", "Alert", "Chase", "Hit", "Stagger", "Death" };
        private static readonly string[] NotMonsters = { "Shardmaw", "Arena", "DungeonHall", "Blender", "Weapons", "Hands" };
        private const string WeaponsDir = ArtDir + "/Weapons";
        private const string HandsFbx = ArtDir + "/Hands/Hands.fbx";
        private static readonly string[] HandClips =
            { "Idle", "PunchR", "PunchL", "Block", "Drink", "HoldIdle", "Swing1", "Swing2", "HoldBlock", "HoldDrink" };
        /// <summary>Folders holding a Gate boss (not a hall monster). Their FBX may carry several meshes (body + weapon).</summary>
        private static readonly string[] BossModels = { "Hask" };
        private static readonly string[] BossBaseClips = { "Idle", "Stalk", "Stagger", "Death" };
        private static readonly string[] MapSuffixes =
            { "BaseColor", "Albedo", "Normal", "MetallicSmoothness", "Metallic", "EmissionMask", "Emission", "Emissive", "AO", "Occlusion", "Roughness" };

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
            lib.dungeonHallPrefab = ImportHall(report);
            lib.dungeonHallLayout = AssetDatabase.LoadAssetAtPath<TextAsset>(HallLayoutJson);
            if (lib.dungeonHallPrefab && !lib.dungeonHallLayout)
                report.AppendLine($"• WARNING: {HallLayoutJson} not found → default layout (Gate 4.5 m ahead, three lairs).");
            lib.bosses = ImportBosses(report);
            lib.monsters = ImportMonsters(report);
            lib.weapons = ImportWeapons(report);
            lib.gripHand = ImportStaticModel($"{WeaponsDir}/GripHand", "GripHand", report);
            lib.potion = ImportStaticModel($"{WeaponsDir}/Potion", "Potion", report);
            lib.hands = File.Exists(HandsFbx) ? ImportAnimatedModel(HandsFbx, "Hands", HandClips, report, upright: false) : null;
            HookUpBosses(content, report);
            HookUpMonsters(content, lib.monsters, report);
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
            if (e.boss.name == "Boss_Shardmaw")
            {
                e.boss.attack = 18; // assets made by an older version keep their old numbers, so set the tuned ones here
                e.boss.stalkMin = 0.25f; // round 7: with 1-2 s pauses, standing still and tapping won
                e.boss.stalkMax = 0.6f;
                e.boss.poise = 110f; // round 8: staggers and roars gave a player who only taps too many free hits
                e.boss.maxHp = 450;
                e.boss.attacks = BossDefinition.DefaultAttacks(); // remade long-bodied model: reaches measured from the pivot
                e.boss.preferredMin = 2.7f;
                e.boss.preferredMax = 3.0f;
                EditorUtility.SetDirty(e.boss);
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
            if (content.monsters == null || content.monsters.Length == 0)
            {
                content.monsters = new[] { LoadOrCreate($"{DataDir}/Monster_Shardling.asset", MonsterDefinition.CreateShardling) };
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
            return ImportAnimatedModel(ShardmawFbx, "Shardmaw", RequiredClips, report);
        }

        /// <summary>Every Art/&lt;Name&gt;/&lt;Name&gt;.fbx that is not the boss, arena or hall: a monster model + its timings.</summary>
        private static ArtLibrary.MonsterArt[] ImportMonsters(StringBuilder report)
        {
            var list = new List<ArtLibrary.MonsterArt>();
            foreach (var folder in Directory.GetDirectories(ArtDir))
            {
                var name = Path.GetFileName(folder);
                var fbx = $"{ArtDir}/{name}/{name}.fbx";
                if (NotMonsters.Contains(name) || BossModels.Contains(name) || !File.Exists(fbx)) continue;
                var prefab = ImportAnimatedModel(fbx, name, MonsterClips, report, multiMaterial: true);
                var timings = AssetDatabase.LoadAssetAtPath<TextAsset>($"{ArtDir}/{name}/README_timings.json");
                if (!timings) report.AppendLine($"• {name}: no README_timings.json → its MonsterDefinition timings are used as they are.");
                list.Add(new ArtLibrary.MonsterArt { name = name, prefab = prefab, timings = timings });
            }
            if (list.Count == 0) report.AppendLine("• No monster models yet → hall monsters use the Shardmaw model scaled down (Shardling).");
            return list.ToArray();
        }

        /// <summary>
        /// Art/Weapons/&lt;Name&gt;/&lt;Name&gt;.json (id, name, monster, damageBonus, description, optional color [r,g,b] and
        /// dropChance) + optional &lt;Name&gt;.fbx (grip pivot at the origin, blade along +Z, +Y knuckle side, real metres) and
        /// T_&lt;Name&gt;_* PNGs. Each replaces the code default with the same id (WeaponDefinition.Defaults).
        /// </summary>
        private static WeaponDefinition[] ImportWeapons(StringBuilder report)
        {
            var list = new List<WeaponDefinition>();
            if (!Directory.Exists(WeaponsDir)) return list.ToArray();
            foreach (var folder in Directory.GetDirectories(WeaponsDir))
            {
                var name = Path.GetFileName(folder);
                var dir = $"{WeaponsDir}/{name}";
                var json = AssetDatabase.LoadAssetAtPath<TextAsset>($"{dir}/{name}.json");
                if (!json)
                {
                    if (name != "GripHand" && name != "Potion") report.AppendLine($"• Weapons/{name}: no {name}.json → skipped.");
                    continue;
                }
                var data = MiniJson.Parse(json.text) as Dictionary<string, object>;
                var id = MiniJson.Str(data, "id") ?? name.ToLowerInvariant();
                var w = WeaponDefinition.Defaults().FirstOrDefault(d => d.id == id) ?? new WeaponDefinition { id = id };
                w.displayName = MiniJson.Str(data, "name") ?? w.displayName ?? name;
                w.monster = MiniJson.Str(data, "monster") ?? w.monster;
                w.baseDamageBonus = (float)MiniJson.Num(data, "damageBonus", w.baseDamageBonus);
                w.dropChance = Mathf.Clamp01((float)MiniJson.Num(data, "dropChance", w.dropChance));
                w.description = MiniJson.Str(data, "description") ?? w.description;
                var rgb = MiniJson.Arr(data, "color");
                if (rgb != null && rgb.Count >= 3)
                    w.color = new Color(System.Convert.ToSingle(rgb[0]), System.Convert.ToSingle(rgb[1]), System.Convert.ToSingle(rgb[2])) * 2.5f;

                w.prefab = ImportStaticModel(dir, name, report);
                if (!w.prefab) report.AppendLine($"• Weapons/{name}: no {name}.fbx → a glowing placeholder blade in the hand.");
                list.Add(w);
                report.AppendLine($"• Weapon {w.displayName} ({w.id}) drops from {w.monster}, +{w.baseDamageBonus} power.");
            }
            return list.ToArray();
        }

        /// <summary>Unanimated FBX + its T_/M_ PNG material → prefab beside it (weapons, the grip hand). Null when there is no FBX.</summary>
        private static GameObject ImportStaticModel(string dir, string name, StringBuilder report)
        {
            var fbx = $"{dir}/{name}.fbx";
            if (!File.Exists(fbx)) return null;
            var imp = (ModelImporter)AssetImporter.GetAtPath(fbx);
            imp.animationType = ModelImporterAnimationType.None;
            imp.importAnimation = false;
            imp.materialImportMode = ModelImporterMaterialImportMode.None;
            imp.SaveAndReimport();
            var mat = BuildMaterial(dir, name, report);
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(fbx));
            PrefabUtility.UnpackPrefabInstance(inst, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            ApplyMaterial(inst, mat);
            var prefab = PrefabUtility.SaveAsPrefabAsset(inst, $"{dir}/{name}.prefab");
            Object.DestroyImmediate(inst);
            return prefab;
        }

        private static ArtLibrary.MonsterArt[] ImportBosses(StringBuilder report)
        {
            var list = new List<ArtLibrary.MonsterArt>();
            foreach (var name in BossModels)
            {
                var fbx = $"{ArtDir}/{name}/{name}.fbx";
                if (!File.Exists(fbx)) continue;
                var prefab = ImportAnimatedModel(fbx, name, BossBaseClips, report, multiMaterial: true);
                list.Add(new ArtLibrary.MonsterArt { name = name, prefab = prefab,
                    timings = AssetDatabase.LoadAssetAtPath<TextAsset>($"{ArtDir}/{name}/README_timings.json") });
            }
            return list.ToArray();
        }

        /// <summary>Builds Boss_&lt;Name&gt;.asset from &lt;Name&gt;.json + README_timings.json and puts it behind the D-rank Gate.</summary>
        private static void HookUpBosses(GameContent content, StringBuilder report)
        {
            foreach (var name in BossModels)
            {
                var dataJson = AssetDatabase.LoadAssetAtPath<TextAsset>($"{ArtDir}/{name}/{name}.json");
                var timings = AssetDatabase.LoadAssetAtPath<TextAsset>($"{ArtDir}/{name}/README_timings.json");
                if (!dataJson || !timings) continue;
                var data = MiniJson.Parse(dataJson.text) as Dictionary<string, object>;
                var stats = MiniJson.Obj(data, "stats");
                var clips = MiniJson.Obj(MiniJson.Parse(timings.text), "clips");
                float Len(string clip, float fallback) => (float)MiniJson.Num(MiniJson.Obj(clips, clip), "length", fallback);

                var boss = LoadOrCreate($"{DataDir}/Boss_{name}.asset", () => ScriptableObject.CreateInstance<BossDefinition>());
                boss.id = MiniJson.Str(data, "id") ?? name.ToLowerInvariant();
                boss.displayName = MiniJson.Str(data, "displayName") ?? name;
                boss.modelName = name;
                boss.maxHp = (int)MiniJson.Num(stats, "maxHp", boss.maxHp);
                boss.attack = (int)MiniJson.Num(stats, "attack", boss.attack);
                boss.defense = (int)MiniJson.Num(stats, "defense", boss.defense);
                boss.poise = (float)MiniJson.Num(stats, "poise", boss.poise);
                boss.height = (float)MiniJson.Num(data, "height", boss.height);
                boss.moveSpeed = (float)MiniJson.Num(MiniJson.Parse(timings.text) as Dictionary<string, object>, "stalkMetresPerSecond", 0.75);
                boss.phase2Threshold = (float)MiniJson.Num(data, "phase2At", boss.phase2Threshold);
                bool salute = clips != null && clips.ContainsKey("Salute");
                boss.introClip = salute ? "Salute" : BossClips.Roar;
                boss.introSeconds = Len(boss.introClip, BossClips.RoarSeconds);
                bool kneel = clips != null && clips.ContainsKey("Kneel");
                boss.staggerClip = kneel ? "Kneel" : BossClips.Stagger;
                boss.staggerSeconds = Len(boss.staggerClip, 1.5f);
                boss.deathSeconds = Len("Death", BossClips.DeathSeconds);
                // attack rows come from the timings file; OneToll and TwoTolls share a start, so equal weights make the pick random
                boss.attacks = AttackTimings.Apply(new BossAttack[0], timings.text);
                foreach (var a in boss.attacks)
                    if (a.clip == "ShoulderBar") a.lungeDistance = 1.0f; // in-place clip: the code slides him forward
                // round 8: Hask started only 4-7 attacks in 46-57 s. Fight from where two attacks land, pause less, close faster.
                var reach = boss.attacks.Select(x => x.maxRange).OrderByDescending(r => r).ToArray();
                if (reach.Length > 0)
                {
                    boss.preferredMax = reach[Mathf.Min(1, reach.Length - 1)];
                    boss.preferredMin = Mathf.Max(1.2f, boss.preferredMax - 0.8f);
                }
                boss.stalkMin = 0.25f;
                boss.stalkMax = 0.6f;
                boss.moveSpeed = Mathf.Max(boss.moveSpeed, 1.3f); // a slight foot slide beats a boss that never reaches you in a big room
                EditorUtility.SetDirty(boss);

                var gateD = AssetDatabase.LoadAssetAtPath<GateRankDefinition>($"{DataDir}/GateRank_D.asset");
                if (gateD && gateD.boss != boss)
                {
                    gateD.boss = boss;
                    EditorUtility.SetDirty(gateD);
                }
                report.AppendLine($"• {name}: Boss_{name}.asset ({boss.attacks.Length} attacks, intro {boss.introClip}, poise break {boss.staggerClip}) behind the D-rank Gate.");
            }
        }

        /// <summary>
        /// Remaps every FBX material slot to the PNG set whose name matches it best: M_Hask → T_Hask_*, Lychgate → Lychgate/T_Lychgate_*,
        /// M_Vesk_Fur → T_Vesk_Fur.png (alpha-clipped, two-sided cards). Sets come from the folder and its subfolders.
        /// </summary>
        private static void RemapSlots(string fbx, ModelImporter imp, string dir, StringBuilder report)
        {
            var sets = new Dictionary<string, Material>();
            foreach (var d in new[] { dir }.Concat(Directory.GetDirectories(dir).Select(x => x.Replace('\\', '/'))))
            {
                foreach (var kv in BuildMaterialSets(d, report, _ => 5f)) sets[kv.Key] = kv.Value;
                foreach (var file in Directory.GetFiles(d, "*_Fur.png"))
                {
                    var tex = file.Replace('\\', '/');
                    var key = Path.GetFileNameWithoutExtension(tex).Substring(2); // "Vesk_Fur"
                    var fur = CreateLit(key, tex, null, null, null, null);
                    if (fur.HasProperty("_Smoothness")) fur.SetFloat("_Smoothness", 0.15f); // matte fur
                    fur.SetFloat("_AlphaClip", 1f);
                    fur.SetFloat("_Cutoff", 0.5f);
                    fur.EnableKeyword("_ALPHATEST_ON");
                    fur.SetFloat("_Cull", 0f); // both sides
                    fur.doubleSidedGI = true;
                    var matPath = $"{d}/M_{key}.mat";
                    var existing = AssetDatabase.LoadAssetAtPath<Material>(matPath);
                    if (existing) { existing.CopyPropertiesFromMaterial(fur); existing.shaderKeywords = fur.shaderKeywords; Object.DestroyImmediate(fur); fur = existing; }
                    else AssetDatabase.CreateAsset(fur, matPath);
                    sets[key] = fur;
                }
            }
            bool changed = false;
            foreach (var slot in AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<Material>())
            {
                var match = MatchSet(sets, slot.name);
                if (!match) { report.AppendLine($"• WARNING: {Path.GetFileName(fbx)} slot '{slot.name}' matched no PNG set."); continue; }
                imp.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), slot.name), match);
                changed = true;
            }
            if (changed) imp.SaveAndReimport();
        }

        /// <summary>Monster_&lt;Name&gt;.asset from &lt;Name&gt;.json + timings. Real monsters replace the Shardling stand-in in the hall.</summary>
        private static void HookUpMonsters(GameContent content, ArtLibrary.MonsterArt[] arts, StringBuilder report)
        {
            var defs = new List<MonsterDefinition>();
            foreach (var art in arts)
            {
                var dataJson = AssetDatabase.LoadAssetAtPath<TextAsset>($"{ArtDir}/{art.name}/{art.name}.json");
                if (!art.prefab || !dataJson || !art.timings) continue;
                var data = MiniJson.Parse(dataJson.text) as Dictionary<string, object>;
                var stats = MiniJson.Obj(data, "stats");
                var clips = MiniJson.Obj(MiniJson.Parse(art.timings.text), "clips");
                float Len(string clip, float fb) => (float)MiniJson.Num(MiniJson.Obj(clips, clip), "length", fb);
                float Speed(string clip, float fb) => (float)MiniJson.Num(MiniJson.Obj(clips, clip), "ground_speed", fb);

                var m = LoadOrCreate($"{DataDir}/Monster_{art.name}.asset", MonsterDefinition.CreateShardling);
                m.id = MiniJson.Str(data, "id") ?? art.name.ToLowerInvariant();
                m.displayName = MiniJson.Str(data, "name") ?? art.name;
                m.personality = MiniJson.Str(data, "personality") ?? m.personality;
                m.backstory = MiniJson.Str(data, "backstory") ?? m.backstory;
                m.modelName = art.name;
                m.height = (float)MiniJson.Num(data, "height_m", m.height);
                m.maxHp = (int)MiniJson.Num(stats, "maxHealth", MiniJson.Num(stats, "maxHp", m.maxHp));
                m.defense = (int)MiniJson.Num(stats, "defense", m.defense);
                m.poise = (float)MiniJson.Num(stats, "posture", MiniJson.Num(stats, "poise", m.poise));
                m.xpReward = (int)MiniJson.Num(stats, "xp", m.xpReward);
                m.aggroRadius = Mathf.Min(4f, (float)MiniJson.Num(stats, "aggroRadius", m.aggroRadius)); // one at a time in a 24 m hall
                m.wanderSpeed = Speed("Wander", m.wanderSpeed);
                m.moveSpeed = Speed("Chase", m.moveSpeed); // matches the paw cycle, so feet don't slide
                m.alertSeconds = Len("Alert", m.alertSeconds);
                m.staggerSeconds = Len("Stagger", m.staggerSeconds);
                m.deathSeconds = Len("Death", m.deathSeconds);
                m.attacks = AttackTimings.Apply(new BossAttack[0], art.timings.text);
                // laptop rounds: a dodging bot beat every hall monster without losing HP → hit harder, wait less, break slower
                m.attack = Mathf.Max(m.attack, 14);
                m.poise *= 1.3f;
                m.stalkMin = 0.3f; // round 8: Skrag died in 3-4 s having started 0-1 attacks
                m.stalkMax = 0.7f;
                m.maxHp = Mathf.RoundToInt(m.maxHp * 1.5f);
                foreach (var a in m.attacks)
                {
                    // in-place clips: follow the clip's own per-frame forward travel so feet don't slide
                    var rm = MiniJson.Obj(MiniJson.Obj(clips, a.clip), "root_motion_forward");
                    var metres = MiniJson.Arr(rm, "metres");
                    a.rootMotion = metres != null ? metres.Select(v => System.Convert.ToSingle(v)).ToArray() : null;
                    a.rootMotionFps = (float)MiniJson.Num(rm, "fps", 30);
                    a.lungeDistance = Mathf.Max(0f, (float)MiniJson.Num(rm, "total", 0));
                    // the timings give the hand's reach; the thrown ash cloud carries much further
                    if (a.clip.Contains("AshThrow"))
                        foreach (var h in a.hits) h.zone = AttackTimings.Zone("line", 2.4f, h.zone);
                    if (a.clip.Contains("EmberCough")) // the ember breath carries well past the head's reach
                        foreach (var h in a.hits) h.zone = AttackTimings.Zone("line", 4.5f, h.zone);
                    foreach (var h in a.hits) // 2–3 frame windows: keep at least 0.1 s so a slow frame can't skip them
                        if (h.end - h.start < 0.1f) h.end = h.start + 0.1f;
                }
                // Timings measure reach to the hand or jaw; the player is a point, so add a body radius. An attack may start
                // anywhere its hit reaches, and the monster fights from where at least two of its attacks can land.
                foreach (var a in m.attacks)
                {
                    foreach (var h in a.hits)
                    {
                        var z = h.zone;
                        z.range += 0.3f;
                        h.zone = z;
                    }
                    a.maxRange = a.hits.Max(h => h.zone.range) * 0.9f;
                }
                // the monster thread measured where each attack should start (root to player) on the real-size models
                if (MiniJson.Arr(data, "attacks") is IEnumerable<object> rows)
                    foreach (var row in rows.OfType<Dictionary<string, object>>())
                    {
                        var a = m.attacks.FirstOrDefault(x => x.clip == MiniJson.Str(row, "clip"));
                        float start = (float)MiniJson.Num(row, "start_distance", MiniJson.Num(row, "stop_at", 0));
                        if (a == null || start <= 0f) continue;
                        // never start further out than the hit reaches (reach already has +0.3 body radius), unless it lunges in
                        float reach = a.hits.Max(h => h.zone.range) - 0.3f;
                        a.maxRange = a.lungeDistance > 0.5f ? start : Mathf.Min(start, reach - 0.2f);
                    }
                // body radius for hall collision and how close it may stand (Vesk's head reaches far forward)
                m.bodyRadius = (float)MiniJson.Num(data, "body_radius_m",
                    art.name == "Vesk" ? 0.8 : art.name == "Whelp" ? 0.75 : art.name == "Skrag" ? 0.45 : 0.35);
                var reaches = m.attacks.Select(a => a.maxRange).OrderByDescending(r => r).ToArray();
                if (reaches.Length > 0)
                {
                    m.preferredMax = reaches[Mathf.Min(1, reaches.Length - 1)]; // at least two attacks can land from here
                    m.preferredMin = Mathf.Max(m.bodyRadius * 2.5f, m.preferredMax - 0.6f);
                    if (m.preferredMin > m.preferredMax - 0.2f) m.preferredMax = m.preferredMin + 0.2f;
                }
                // what it does while it hasn't noticed the player (Skrag sorts loot, the Whelp gnaws)
                // Monster_*.asset starts as a Shardling copy with Shardmaw clip names: use the model's own
                string Has(string clip, string fb) => clips != null && clips.ContainsKey(clip) ? clip : fb;
                m.wanderClip = Has("Wander", "Idle");
                m.chaseClip = Has("Chase", m.wanderClip);
                m.alertClip = Has("Alert", "");
                m.hitClip = Has("Hit", "");
                m.staggerClip = Has("Stagger", "");
                m.deathClip = Has("Death", "");
                m.combatIdleClip = Has("CombatIdle", "");
                m.backStepClip = Has("BackStep", "");
                m.idleClip = new[] { "Rummage", "Gnaw" }.FirstOrDefault(c => clips != null && clips.ContainsKey(c)) ?? "Idle";
                EditorUtility.SetDirty(m);
                defs.Add(m);
                report.AppendLine($"• {art.name}: Monster_{art.name}.asset ({m.attacks.Length} attacks) roams the hall.");
            }
            if (defs.Count == 0) return;
            content.monsters = defs.ToArray();
            EditorUtility.SetDirty(content);
        }

        private static GameObject ImportAnimatedModel(string fbx, string name, string[] requiredClips, StringBuilder report, bool multiMaterial = false, bool upright = true)
        {
            var dir = Path.GetDirectoryName(fbx)?.Replace('\\', '/');
            var timings = AssetDatabase.LoadAssetAtPath<TextAsset>(dir + "/README_timings.json");
            var clipInfo = MiniJson.Obj(MiniJson.Parse(timings ? timings.text : null), "clips");

            var imp = (ModelImporter)AssetImporter.GetAtPath(fbx);
            imp.animationType = ModelImporterAnimationType.Generic;
            imp.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            imp.importAnimation = true;
            // single-material models: materials come from the PNGs below. Multi-slot models (body + weapon, body + fur)
            // keep their slot names so each slot can be remapped to the matching PNG set.
            imp.materialImportMode = multiMaterial ? ModelImporterMaterialImportMode.ImportStandard : ModelImporterMaterialImportMode.None;
            var clips = imp.defaultClipAnimations;
            foreach (var c in clips)
            {
                int bar = c.name.LastIndexOf('|'); // Blender exports "Armature|Idle"
                if (bar >= 0) c.name = c.name.Substring(bar + 1);
                c.loopTime = LoopClips.Contains(c.name) || MiniJson.Bool(MiniJson.Obj(clipInfo, c.name), "loop", false);
            }
            imp.clipAnimations = clips;
            imp.SaveAndReimport();

            var controller = BuildController(fbx, $"{dir}/{name}.controller", requiredClips, report);
            var mat = multiMaterial ? null : BuildMaterial(dir, name, report);
            if (multiMaterial) RemapSlots(fbx, imp, dir, report);

            var model = AssetDatabase.LoadAssetAtPath<GameObject>(fbx);
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(model);
            PrefabUtility.UnpackPrefabInstance(inst, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            var anim = inst.GetComponent<Animator>();
            if (!anim) anim = inst.AddComponent<Animator>();
            if (upright) StandUpright(inst, fbx, report); // the camera-space arms sit below their origin on purpose
            anim.runtimeAnimatorController = controller;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            if (mat) ApplyMaterial(inst, mat);
            var prefab = PrefabUtility.SaveAsPrefabAsset(inst, $"{dir}/{name}.prefab");
            Object.DestroyImmediate(inst);
            report.AppendLine($"• {name}: prefab, controller ({clips.Length} clips) and material built.");
            return prefab;
        }

        /// <summary>
        /// Some Blender exports come in lying face down (Z-up armature): most of the Idle pose is then under the floor.
        /// Turns such a model upright by rotating its root, which no clip animates.
        /// </summary>
        private static void StandUpright(GameObject inst, string fbx, StringBuilder report)
        {
            var idle = AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<AnimationClip>().FirstOrDefault(c => c.name == BossClips.Idle);
            if (!idle) return;
            var probe = Object.Instantiate(inst);
            idle.SampleAnimation(probe, 0f);
            float min = float.MaxValue, max = float.MinValue;
            foreach (var smr in probe.GetComponentsInChildren<SkinnedMeshRenderer>())
            {
                var mesh = new Mesh();
                smr.BakeMesh(mesh, true);
                foreach (var v in mesh.vertices)
                {
                    float y = smr.transform.TransformPoint(v).y;
                    min = Mathf.Min(min, y);
                    max = Mathf.Max(max, y);
                }
                Object.DestroyImmediate(mesh);
            }
            Object.DestroyImmediate(probe);
            if (min > -0.25f * (max - min)) return;
            inst.transform.localRotation = Quaternion.Euler(-90f, 0f, 0f);
            report.AppendLine($"• {inst.name}: model was lying face down; turned upright.");
        }

        private static AnimatorController BuildController(string fbx, string path, string[] requiredClips, StringBuilder report)
        {
            AssetDatabase.DeleteAsset(path); // rebuilt from the clips every time
            var ctrl = AnimatorController.CreateAnimatorControllerAtPath(path);
            var sm = ctrl.layers[0].stateMachine;
            var found = new HashSet<string>();
            foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(fbx).OfType<AnimationClip>())
            {
                if (clip.name.StartsWith("__preview__") || !found.Add(clip.name)) continue;
                var state = sm.AddState(clip.name);
                state.motion = clip;
                if (clip.name == BossClips.Idle) sm.defaultState = state;
            }
            var missing = requiredClips.Where(c => !found.Contains(c)).ToArray();
            if (missing.Length > 0)
                report.AppendLine($"• WARNING: {Path.GetFileName(fbx)} has no clip named {string.Join(", ", missing)}. Those moves will freeze on the last pose.");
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

        // ---------------- Dungeon hall ----------------

        private static GameObject ImportHall(StringBuilder report)
        {
            if (!File.Exists(HallFbx))
            {
                report.AppendLine($"• {HallFbx} not found → the procedural dungeon hall is used.");
                return null;
            }
            var imp = (ModelImporter)AssetImporter.GetAtPath(HallFbx);
            imp.animationType = ModelImporterAnimationType.None;
            imp.importAnimation = false;
            imp.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription; // keeps the FBX slot names
            imp.isReadable = true; // DungeonHall cuts the old portal ring out of the joined prop mesh at load
            imp.SaveAndReimport();

            // One URP material per T_<Set>_<Map>.png set; FBX material slots are remapped to the set with the closest name.
            var layoutAsset = AssetDatabase.LoadAssetAtPath<TextAsset>(HallLayoutJson);
            var layoutMats = MiniJson.Obj(MiniJson.Parse(layoutAsset ? layoutAsset.text : null), "materials");
            var sets = BuildMaterialSets(HallDir, report, setName =>
            {
                if (layoutMats == null) return 0f;
                foreach (var entry in layoutMats) // the layout names sets without the "DungeonHall_" prefix
                    if (setName == entry.Key || setName.EndsWith("_" + entry.Key)) return (float)MiniJson.Num(entry.Value, "emissionIntensity", 0);
                return 0f;
            });
            var slotNames = new HashSet<string>(AssetDatabase.LoadAllAssetsAtPath(HallFbx).OfType<Material>().Select(m => m.name));
            foreach (var kv in imp.GetExternalObjectMap())
                if (kv.Key.type == typeof(Material)) slotNames.Add(kv.Key.name);
            foreach (var slot in slotNames)
            {
                var m = MatchSet(sets, slot);
                if (m) imp.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), slot), m);
            }
            imp.SaveAndReimport();

            var model = AssetDatabase.LoadAssetAtPath<GameObject>(HallFbx);
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(model);
            PrefabUtility.UnpackPrefabInstance(inst, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            DungeonHall.SetupColliders(inst);
            int colliders = inst.GetComponentsInChildren<MeshCollider>(true).Length;
            // Slots that matched no set: try the object's own name, so "Floor_01" still gets the floor set.
            var built = new HashSet<Material>(sets.Values);
            foreach (var r in inst.GetComponentsInChildren<Renderer>(true))
            {
                if (!r.enabled) continue;
                var mats = r.sharedMaterials;
                var byName = MatchSet(sets, r.name);
                for (int i = 0; i < mats.Length; i++)
                    if ((!mats[i] || !built.Contains(mats[i])) && byName) mats[i] = byName;
                r.sharedMaterials = mats;
            }
            var prefab = PrefabUtility.SaveAsPrefabAsset(inst, HallDir + "/DungeonHall.prefab");
            Object.DestroyImmediate(inst);
            report.AppendLine($"• DungeonHall: prefab, {sets.Count} material set(s), {colliders} COL_* collider(s).");
            if (colliders == 0) report.AppendLine("• WARNING: DungeonHall.fbx has no COL_* meshes → only the layout bounds stop the player.");
            return prefab;
        }

        /// <summary>T_&lt;Set&gt;_&lt;Map&gt;.png files grouped by set → one saved URP Lit material each (M_&lt;Set&gt;.mat, edited in place), emission scaled per set.</summary>
        private static Dictionary<string, Material> BuildMaterialSets(string dir, StringBuilder report, System.Func<string, float> emissionIntensity)
        {
            var groups = new Dictionary<string, Dictionary<string, string>>();
            foreach (var file in Directory.GetFiles(dir, "*.png"))
            {
                var path = file.Replace('\\', '/');
                var n = Path.GetFileNameWithoutExtension(path);
                if (n.StartsWith("T_", System.StringComparison.OrdinalIgnoreCase)) n = n.Substring(2);
                var suffix = MapSuffixes.FirstOrDefault(m => n.EndsWith("_" + m, System.StringComparison.OrdinalIgnoreCase));
                if (suffix == null) continue;
                var set = n.Substring(0, n.Length - suffix.Length - 1);
                if (!groups.TryGetValue(set, out var maps)) groups[set] = maps = new Dictionary<string, string>();
                maps[suffix.ToLowerInvariant()] = path;
            }
            var result = new Dictionary<string, Material>();
            foreach (var g in groups)
            {
                string Get(params string[] keys) => keys.Select(k => g.Value.TryGetValue(k.ToLowerInvariant(), out var v) ? v : null).FirstOrDefault(v => v != null);
                var mat = CreateLit(g.Key, Get("BaseColor", "Albedo"), Get("Normal"), Get("MetallicSmoothness", "Metallic"),
                    Get("EmissionMask", "Emission", "Emissive"), Get("AO", "Occlusion"));
                float glow = emissionIntensity(g.Key);
                if (glow > 0f && mat.HasProperty("_EmissionMap") && mat.GetTexture("_EmissionMap")) MaterialLibrary.SetEmission(mat, Color.white * glow);
                var matPath = $"{dir}/M_{g.Key}.mat";
                var existing = AssetDatabase.LoadAssetAtPath<Material>(matPath);
                if (existing)
                {
                    existing.shader = mat.shader;
                    existing.CopyPropertiesFromMaterial(mat); // same asset, so remaps made earlier stay valid
                    existing.shaderKeywords = mat.shaderKeywords;
                    EditorUtility.SetDirty(existing);
                    Object.DestroyImmediate(mat);
                    mat = existing;
                }
                else AssetDatabase.CreateAsset(mat, matPath);
                result[g.Key] = mat;
            }
            if (result.Count == 0) report.AppendLine($"• WARNING: no T_<Set>_BaseColor.png in {dir}.");
            return result;
        }

        /// <summary>The set whose name best matches a material slot or object name (exact, contains, or its last word).</summary>
        private static Material MatchSet(Dictionary<string, Material> sets, string name)
        {
            string Norm(string x) => new string((x ?? "").ToLowerInvariant().Where(char.IsLetterOrDigit).ToArray());
            var n = Norm(name);
            if (n.Length == 0) return null;
            Material best = null;
            int bestScore = 0;
            foreach (var kv in sets)
            {
                var full = Norm(kv.Key);
                var last = Norm(kv.Key.Split('_').Last());
                int score = n == full ? 1000
                    : full.Length > 0 && (n.Contains(full) || full.Contains(n)) ? 100 + Mathf.Min(n.Length, full.Length)
                    : last.Length > 1 && n.Contains(last) ? last.Length : 0;
                if (score > bestScore)
                {
                    bestScore = score;
                    best = kv.Value;
                }
            }
            return best;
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

            var mat = CreateLit(name, baseMap, normal, metal, emission, ao);

            var matPath = $"{dir}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        /// <summary>URP Lit material from texture paths (any may be null). Not saved.</summary>
        private static Material CreateLit(string name, string baseMap, string normal, string metal, string emission, string ao)
        {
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
                if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.55f); // round 8: fur and stone blew out to white up close at 1.0
                if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 1f);
            }
            if (SetTex(mat, ao, "_OcclusionMap")) mat.EnableKeyword("_OCCLUSIONMAP");
            if (SetTex(mat, emission, "_EmissionMap")) MaterialLibrary.SetEmission(mat, Color.white); // runtime tints it per boss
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
