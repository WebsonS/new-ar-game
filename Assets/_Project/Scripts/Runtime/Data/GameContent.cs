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
        [Tooltip("Gates that open after a boss falls (two portals, one per entry).")]
        public GateRankDefinition[] nextGates;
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

        public void EnsureComplete()
        {
            var d = Defaults;
            if (!player) player = d.player;
            if (!xpCurve) xpCurve = d.xpCurve;
            if (!startingGate) startingGate = d.startingGate;
            if (!potion) potion = d.potion;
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

            c.materials = CreateInstance<MaterialLibrary>();
            c.materials.name = "MaterialLibrary";
            if (fillMaterials) c.materials.FillMissing();
            return c;
        }
    }
}
