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
        public ItemDefinition potion;
        public MaterialLibrary materials;

        [Header("Optional audio (silent / procedural if empty)")]
        public AudioClip breathing;
        public AudioClip portalTear;
        public AudioClip punchHit;
        public AudioClip punchWhiff;
        public AudioClip telegraph;
        public AudioClip playerHurt;
        public AudioClip levelUp;
        public AudioClip systemChime;

        public void EnsureComplete()
        {
            var d = CreateRuntimeDefaults(false);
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

            var shardling = Monster("shardling", "Shardling", MonsterShape.Hound, 40, 8, 2, 0.6f, 1.2f, 40,
                "A crystal hound no bigger than a dog. Its cracks glow when it is about to bite.");
            var skitter = Monster("glasshorn_skitter", "Glasshorn Skitter", MonsterShape.Beetle, 32, 6, 1, 0.9f, 1.0f, 40,
                "A fast beetle of obsidian glass with a single horn.");
            var whelp = Monster("cinderjaw_whelp", "Cinderjaw Whelp", MonsterShape.Lizard, 55, 10, 4, 0.5f, 1.4f, 40,
                "A squat crystal lizard with a heavy jaw. Slow, but it hits hard.");

            var gate = CreateInstance<GateRankDefinition>();
            gate.name = "GateRank_E";
            gate.rank = GateRank.E;
            gate.displayName = "E-Rank Gate";
            gate.portalColor = new Color(0.5f, 0.89f, 1f) * 2.5f;
            gate.dangerWarning = "Threat level: LOW. Survival probable.";
            gate.recommendedLevel = 1;
            gate.spawnSequence = new[] { shardling, skitter, whelp };
            gate.maxSimultaneous = 1;
            gate.spawnInterval = 1.5f;
            c.startingGate = gate;

            c.materials = CreateInstance<MaterialLibrary>();
            c.materials.name = "MaterialLibrary";
            if (fillMaterials) c.materials.FillMissing();
            return c;
        }

        private static MonsterDefinition Monster(string id, string name, MonsterShape shape, int hp, int atk, int def,
            float speed, float windup, int xp, string desc)
        {
            var m = CreateInstance<MonsterDefinition>();
            m.name = "Monster_" + name.Replace(" ", "");
            m.id = id;
            m.displayName = name;
            m.shape = shape;
            m.maxHp = hp;
            m.attack = atk;
            m.defense = def;
            m.moveSpeed = speed;
            m.windupSeconds = windup;
            m.xpReward = xp;
            m.description = desc;
            return m;
        }
    }
}
