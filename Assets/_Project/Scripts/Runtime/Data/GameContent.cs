using UnityEngine;

namespace MonarkX.Data
{
    /// <summary>Root data asset read by GameBootstrap. Use CreateRuntimeDefaults() when nothing is assigned.</summary>
    [CreateAssetMenu(menuName = "MonarkX/Game Content", fileName = "GameContent")]
    public class GameContent : ScriptableObject
    {
        public PlayerConfig player;
        public XpCurve xpCurve;
        public GateRankDefinition startingGate;
        [Tooltip("Gates that open in the hall after each cleared Gate, in order (then the cycle repeats).")]
        public GateRankDefinition[] nextGates;
        [Tooltip("Roaming hall monsters, one per lair (cycled when there are more lairs).")]
        public MonsterDefinition[] monsters;
        public ItemDefinition potion;
        public MaterialLibrary materials;
        [Tooltip("Imported models. Filled by MonarkX → Import Boss and Arena Art. Empty = procedural placeholders.")]
        public ArtLibrary art;

        [Header("Optional audio (silent / procedural if empty)")]
        public AudioClip breathing;
        public AudioClip portalTear;
        public AudioClip punchHit;
        public AudioClip punchWhiff;
        public AudioClip telegraph;
        public AudioClip playerHurt;
        public AudioClip levelUp;
        public AudioClip systemChime;

        [System.NonSerialized] private GameContent _defaults;

        private GameContent Defaults => _defaults ? _defaults : (_defaults = CreateRuntimeDefaults(false));

        /// <summary>The gate's boss, or the default Shardmaw when the asset has none (older data assets).</summary>
        public BossDefinition BossFor(GateRankDefinition gate) =>
            gate && gate.boss ? gate.boss : Defaults.startingGate.boss;

        /// <summary>Gates offered after a victory. Falls back to [D-rank Azure Shardmaw, the starting gate].</summary>
        public GateRankDefinition[] NextGates =>
            nextGates != null && nextGates.Length > 0 ? nextGates : new[] { Defaults.nextGates[0], startingGate };

        /// <summary>Different Gates before the first one comes round again.</summary>
        public int GateCount
        {
            get
            {
                var seen = new System.Collections.Generic.HashSet<GateRankDefinition> { startingGate };
                foreach (var g in NextGates)
                    if (g) seen.Add(g);
                return Mathf.Max(1, seen.Count);
            }
        }

        /// <summary>The hall's Gate after <paramref name="cleared"/> clears: starting Gate, then nextGates, cycling.</summary>
        public GateRankDefinition GateAfter(int cleared)
        {
            var list = new System.Collections.Generic.List<GateRankDefinition> { startingGate };
            foreach (var g in NextGates)
                if (g && !list.Contains(g)) list.Add(g);
            return list[((cleared % list.Count) + list.Count) % list.Count];
        }

        [System.NonSerialized] private WeaponDefinition[] _weapons;

        /// <summary>Imported weapons (ArtLibrary) plus the code defaults whose id none of them uses.</summary>
        public WeaponDefinition[] Weapons
        {
            get
            {
                if (_weapons != null) return _weapons;
                var list = new System.Collections.Generic.List<WeaponDefinition>();
                if (art && art.weapons != null)
                    foreach (var w in art.weapons)
                        if (w != null && !string.IsNullOrEmpty(w.id)) list.Add(w);
                foreach (var d in WeaponDefinition.Defaults())
                    if (!list.Exists(w => w.id == d.id)) list.Add(d);
                return _weapons = list.ToArray();
            }
        }

        public WeaponDefinition Weapon(string weaponId) => System.Array.Find(Weapons, w => w.id == weaponId);

        public WeaponDefinition WeaponFor(string monsterId) => System.Array.Find(Weapons, w => string.Equals(w.monster, monsterId, System.StringComparison.OrdinalIgnoreCase));

        /// <summary>Display name of an inventory item id (potion, weapon or any monster loot), else the id.</summary>
        public string ItemName(string itemId)
        {
            if (Logic.MergeRules.TryParse(itemId, out var weaponId, out _))
                return Weapon(weaponId)?.displayName ?? weaponId;
            if (potion && potion.id == itemId) return potion.displayName;
            foreach (var m in Monsters)
            {
                if (!m || m.loot == null) continue;
                foreach (var e in m.loot)
                    if (e != null && e.itemId == itemId) return e.displayName;
            }
            return itemId;
        }

        public MonsterDefinition[] Monsters => monsters != null && monsters.Length > 0 ? monsters : Defaults.monsters;

        public void EnsureComplete()
        {
            var d = Defaults;
            if (!player) player = d.player;
            if (!xpCurve) xpCurve = d.xpCurve;
            if (!startingGate) startingGate = d.startingGate;
            if (!potion) potion = d.potion;
            if (monsters == null || monsters.Length == 0) monsters = d.monsters;
            if (!materials) materials = d.materials;
            materials.FillMissing();
        }

        public static GameContent CreateRuntimeDefaults(bool fillMaterials = true)
        {
            var c = CreateInstance<GameContent>();
            c.name = "GameContent";
            c.player = CreateInstance<PlayerConfig>();
            c.player.name = "PlayerConfig";
            c.xpCurve = CreateInstance<XpCurve>();
            c.xpCurve.name = "XpCurve";

            c.potion = CreateInstance<ItemDefinition>();
            c.potion.name = "Item_RecoveryPotion";

            var shardmaw = BossDefinition.CreateShardmaw();
            var azure = shardmaw.CreateVariant("shardmaw_azure", "Azure Shardmaw", 1.6f,
                new Color(0.2f, 0.45f, 1f) * 4f, 180);

            var gate = CreateInstance<GateRankDefinition>();
            gate.name = "GateRank_E";
            gate.rank = GateRank.E;
            gate.displayName = "E-Rank Gate";
            gate.portalColor = new Color(0.5f, 0.89f, 1f) * 2.5f;
            gate.dangerWarning = "Threat level: LOW. Survival probable.";
            gate.recommendedLevel = 1;
            gate.boss = shardmaw;
            c.startingGate = gate;

            var gateD = CreateInstance<GateRankDefinition>();
            gateD.name = "GateRank_D";
            gateD.rank = GateRank.D;
            gateD.displayName = "D-Rank Gate";
            gateD.portalColor = new Color(0.24f, 1f, 0.54f) * 2.5f;
            gateD.dangerWarning = "Threat level: MODERATE. Injury likely.";
            gateD.recommendedLevel = 2;
            gateD.boss = azure; // the variant already carries the 1.6x stats, so the gate multipliers stay at 1
            c.nextGates = new[] { gateD, gate };
            c.monsters = new[] { MonsterDefinition.CreateShardling() };

            c.materials = CreateInstance<MaterialLibrary>();
            c.materials.name = "MaterialLibrary";
            if (fillMaterials) c.materials.FillMissing();
            return c;
        }
    }
}
