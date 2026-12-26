using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Data
{
    /// <summary>Animation state / clip names the boss uses besides its attack table (must match the FBX takes).</summary>
    public static class BossClips
    {
        public const string Idle = "Idle";
        public const string Stalk = "Stalk";
        public const string Roar = "Roar";
        public const string Stagger = "Stagger";
        public const string Death = "Death";
        public const float RoarSeconds = 2.5f;
        public const float DeathSeconds = 3.0f;
    }

    /// <summary>A Gate boss: stats, movement, look and its attack table (see docs/01_GDD.md §3.3).</summary>
    [CreateAssetMenu(menuName = "MonarkX/Boss Definition", fileName = "Boss")]
    public class BossDefinition : ScriptableObject
    {
        public string id = "shardmaw";
        public string displayName = "Shardmaw";
        [TextArea] public string description;

        [Header("Stats")]
        public int maxHp = 380;
        public int defense = 4;
        [Tooltip("Base attack power. Each hit multiplies it by its damageMultiplier and the Gate's attackMultiplier.")]
        public int attack = 18; // laptop round 6: a dodging bot won with 17/105 HP left; first boss should be beatable
        public float poise = 60f;
        public float poiseRegenPerSecond = 12f;
        public float poiseRegenDelay = 1.5f;
        public float staggerSeconds = 1.5f;
        public int xpReward = 100;

        [Header("Movement")]
        public float moveSpeed = 0.75f;
        public float turnSpeed = 150f;
        [Tooltip("The boss keeps the player between these distances (m) while it stalks.")]
        public float preferredMin = 1.6f;
        public float preferredMax = 2.2f;
        public float stalkMin = 0.4f;
        public float stalkMax = 0.9f;

        [Header("Phase 2")]
        [Range(0f, 1f)] public float phase2Threshold = 0.5f;
        public float phase2Speed = 1.25f;

        [Header("Model and clips")]
        [Tooltip("Art/<modelName>/<modelName>.fbx. Falls back to the Shardmaw model if it isn't imported.")]
        public string modelName = "Shardmaw";
        public string introClip = BossClips.Roar;
        public float introSeconds = BossClips.RoarSeconds;
        [Tooltip("Clip played on a poise break (Hask kneels).")]
        public string staggerClip = BossClips.Stagger;
        public float deathSeconds = BossClips.DeathSeconds;

        [Header("Look")]
        [ColorUsage(false, true)] public Color crackColor = new Color(0.5f, 0.89f, 1f) * 3f;
        public float height = 2.6f;
        [Tooltip("Multiplies the baked base colour: the reference look is near-black obsidian / dark iron.")]
        [Range(0.1f, 1f)] public float bodyTint = 0.45f;

        [Header("Attacks")]
        public BossAttack[] attacks;

        private void OnEnable()
        {
            if (attacks == null || attacks.Length == 0) attacks = DefaultAttacks(); // assets made from the Create menu
        }

        /// <summary>E-rank Shardmaw. Timings match the clips in Art/Shardmaw/Shardmaw.fbx.</summary>
        public static BossDefinition CreateShardmaw()
        {
            var b = CreateInstance<BossDefinition>();
            b.name = "Boss_Shardmaw";
            b.description = "A hunched giant of black glass. Its cracks flare before every blow.";
            b.attacks = DefaultAttacks();
            b.preferredMin = 2.9f; // a step further back: up close the whole screen was black body
            b.preferredMax = 3.2f;
            return b;
        }

        /// <summary>Same moveset, scaled stats and a different crack colour.</summary>
        public BossDefinition CreateVariant(string variantId, string variantName, float statMultiplier, Color crack, int xp)
        {
            var v = Instantiate(this);
            v.name = "Boss_" + variantName.Replace(" ", "");
            v.id = variantId;
            v.displayName = variantName;
            v.maxHp = Mathf.RoundToInt(maxHp * statMultiplier);
            v.attack = Mathf.RoundToInt(attack * statMultiplier);
            v.defense = Mathf.RoundToInt(defense * statMultiplier);
            v.poise = poise * statMultiplier;
            v.crackColor = crack;
            v.xpReward = xp;
            return v;
        }

        public static BossAttack[] DefaultAttacks()
        {
            // Ranges in 2.6 m data units (the game scales them ~1.2). The remade Shardmaw is long: its muzzle is 2.23 m ahead of
            // the pivot, so every reach is measured from the pivot and the player is kept 2.7-3.0 m away (not in its mouth).
            var swipeR = HitZone.Arc(2.8f, -15f, 110f); // the boss's right side and front
            var swipeL = HitZone.Arc(2.8f, -110f, 15f);
            var smash = HitZone.Box(3.1f, 1.3f);
            return new[]
            {
                new BossAttack
                {
                    clip = "SwipeR", duration = 1.8f, minRange = 0f, maxRange = 2.8f, weight = 3f,
                    hits = new[] { new HitWindow(0.9f, 1.1f, 1f, swipeR) }
                },
                new BossAttack
                {
                    clip = "SwipeL", duration = 1.8f, minRange = 0f, maxRange = 2.8f, weight = 3f,
                    hits = new[] { new HitWindow(0.9f, 1.1f, 1f, swipeL) }
                },
                new BossAttack
                {
                    clip = "Slam", duration = 3.0f, minRange = 1.6f, maxRange = 3.0f, weight = 2f, hyperArmorFrom = 1.0f,
                    hits = new[] { new HitWindow(1.6f, 1.8f, 1.4f, HitZone.Box(3.1f, 1.2f)) }
                },
                new BossAttack
                {
                    clip = "Lunge", duration = 2.0f, minRange = 2.6f, maxRange = 4.2f, weight = 2f, lungeDistance = 1.6f,
                    hits = new[] { new HitWindow(0.8f, 1.1f, 1.2f, HitZone.Line(3.3f, 0.9f)) }
                },
                new BossAttack
                {
                    clip = "Combo3", duration = 3.4f, minRange = 0f, maxRange = 2.8f, weight = 3f, phase2Only = true,
                    trackLead = 0.3f, hyperArmorFrom = 1.45f,
                    hits = new[]
                    {
                        new HitWindow(0.75f, 0.9f, 0.7f, swipeL), // left hand first (matches the clip)
                        new HitWindow(1.3f, 1.45f, 0.7f, swipeR),
                        new HitWindow(2.3f, 2.5f, 1.3f, smash) // delayed: most players panic-step early
                    }
                },
                new BossAttack
                {
                    clip = "ShardBurst", duration = 2.4f, minRange = 0f, maxRange = 2.8f, weight = 2f, phase2Only = true,
                    hyperArmorFrom = 0.4f,
                    hits = new[] { new HitWindow(1.2f, 1.5f, 1.5f, HitZone.Radial(3.0f), true) } // covers the arena: block it
                },
            };
        }
    }
}
