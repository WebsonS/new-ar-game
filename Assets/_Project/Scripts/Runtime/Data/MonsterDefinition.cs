using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Data
{
    /// <summary>
    /// A roaming hall monster (docs/01_GDD.md §3.5): lore, look, animation state names, stats, movement, attack table
    /// (same Souls rules and data as a boss) and loot. Model: Art/&lt;modelName&gt;/&lt;modelName&gt;.fbx once
    /// MonarkX → Import Boss and Arena Art has run; until then the Shardmaw model, scaled down and tinted.
    /// </summary>
    [CreateAssetMenu(menuName = "MonarkX/Monster Definition", fileName = "Monster")]
    public class MonsterDefinition : ScriptableObject
    {
        public string id = "shardling";
        public string displayName = "Shardling";
        [TextArea(2, 4)] public string personality;
        [TextArea(3, 6)] public string backstory;
        [Tooltip("Codex text unlocked by the first kill.")]
        [TextArea(3, 6)] public string codexEntry;

        [Header("Model")]
        [Tooltip("Folder and FBX name under Assets/_Project/Art. Empty or not imported = Shardmaw model scaled to Height.")]
        public string modelName;
        public float height = 1.17f;
        [ColorUsage(false, true)] public Color crackColor = new Color(0.25f, 0.5f, 1f) * 3f;

        [Header("Animator states (empty = skip)")]
        public string idleClip = "Idle";
        public string wanderClip = "Wander";
        public string alertClip = "Alert";
        public string chaseClip = "Chase";
        public string hitClip = "Hit";
        public string staggerClip = "Stagger";
        public string deathClip = "Death";
        public float alertSeconds = 1.2f;
        public float deathSeconds = 2.5f;

        [Header("Stats (tier 1; ×1.35 per cleared Gate)")]
        public int maxHp = 60;
        public int attack = 9;
        public int defense = 1;
        public float poise = 25f;
        public float poiseRegenPerSecond = 10f;
        public float poiseRegenDelay = 1.2f;
        public float staggerSeconds = 1.2f;
        public int xpReward = 25;

        [Header("Movement")]
        public float moveSpeed = 1.1f;
        public float wanderSpeed = 0.45f;
        public float turnSpeed = 220f;
        public float aggroRadius = MonsterRules.AggroRadius;
        public float preferredMin = 1.1f;
        [Tooltip("Body radius in metres: hall collision, and it never stands closer than 2.5× this.")]
        public float bodyRadius = 0.35f;
        [Tooltip("Squared-up wait between attacks, and the hop away. Empty = idle / walk clip.")]
        public string combatIdleClip = "", backStepClip = "";
        public float preferredMax = 1.5f;
        public float stalkMin = 0.8f;
        public float stalkMax = 1.6f;

        [Header("Attacks (timings are overridden by the model's README_timings.json when present)")]
        public BossAttack[] attacks;

        [Header("Loot")]
        public LootEntry[] loot;

        /// <summary>Shardling: a splinter of a Shardmaw, played by the Shardmaw model at 0.45× with blue cracks.</summary>
        public static MonsterDefinition CreateShardling()
        {
            var m = CreateInstance<MonsterDefinition>();
            m.name = "Monster_Shardling";
            m.modelName = "";
            m.personality = "Curious, skittish and territorial. It sniffs at glowing runes, hoards broken glass and circles warily before it commits.";
            m.backstory = "When a Shardmaw forces its way through a Gate, splinters of its glass body break off and wake on their own. " +
                          "Each Shardling guards the patch of floor where it fell, waiting to grow back into the giant it came from.";
            m.codexEntry = "SHARDLING — E-rank roamer.\nFights only when you come within about 4 m of its lair or strike it. " +
                           "Telegraphs with brightening cracks: step aside from its claw swipes, sidestep its lunge, punish the recovery.";
            m.wanderClip = "Stalk";
            m.chaseClip = "Stalk";
            m.alertClip = "Roar";
            m.hitClip = "";
            m.alertSeconds = 1.3f;
            m.deathSeconds = 3.0f;
            var swipeR = HitZone.Arc(1.5f, -15f, 110f);
            var swipeL = HitZone.Arc(1.5f, -110f, 15f);
            m.attacks = new[]
            {
                new BossAttack { clip = "SwipeR", duration = 1.8f, maxRange = 1.4f, weight = 3f, hits = new[] { new HitWindow(0.9f, 1.1f, 1f, swipeR) } },
                new BossAttack { clip = "SwipeL", duration = 1.8f, maxRange = 1.4f, weight = 3f, hits = new[] { new HitWindow(0.9f, 1.1f, 1f, swipeL) } },
                new BossAttack
                {
                    clip = "Lunge", duration = 2.0f, minRange = 1.3f, maxRange = 2.4f, weight = 2f, lungeDistance = 1.1f,
                    hits = new[] { new HitWindow(0.8f, 1.1f, 1.2f, HitZone.Line(2.2f, 0.7f)) }
                },
            };
            m.loot = new[]
            {
                new LootEntry { itemId = "shard_fragment", displayName = "Glass Shard Fragment", chance = 1f, min = 1, max = 2 },
                new LootEntry { itemId = "potion_recovery", displayName = "Recovery Potion", chance = 0.12f },
            };
            return m;
        }
    }
}
