using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Data
{
    [CreateAssetMenu(menuName = "MonarkX/Player Config", fileName = "PlayerConfig")]
    public class PlayerConfig : ScriptableObject
    {
        [Header("Stats")]
        public StatBlock startingStats = StatBlock.Uniform(5);
        public StatCoefficients coefficients = new StatCoefficients();
        public string startingTitle = "The Nameless";

        [Header("Progression")]
        public int statPointsPerLevel = 3;
        public int skillPointsPerLevelAfterUnlock = 1;
        public int killsToUnlockPotions = 2;
        public int skillPointsGrantedOnUnlock = 1;
        public int potionsGrantedOnUnlock = 1;

        [Header("Punch")]
        [Tooltip("A punch only lands when the boss is within this flat distance of your body (m).")]
        public float punchReach = 1.4f;
        [Tooltip("…and roughly in front of you (degrees from where the phone points).")]
        public float punchFacingAngle = 40f;

        [Header("Stamina")]
        public float maxStamina = 100f;
        public float punchStaminaCost = 12f;
        public float staminaRegenPerSecond = 25f;
        public float staminaRegenDelay = 0.6f;

        [Header("Block")]
        [Tooltip("Damage removed by a held block (a fully blockable attack such as Shard Burst is removed entirely).")]
        public float blockDamageReduction = 0.8f;
        [Tooltip("Stamina per point of incoming damage, scaled by (1 - Vitality block stat).")]
        public float blockStaminaPerDamage = 2f;
        [Tooltip("Share of the damage still taken when the guard breaks (stamina ran out).")]
        public float guardBreakDamageFactor = 0.5f;
        public float guardBreakSeconds = 1.2f;

        [Header("Input")]
        public float holdToBlockSeconds = 0.25f;

        public ProgressionRules ToRules(XpCurve curve) => new ProgressionRules
        {
            StatPointsPerLevel = statPointsPerLevel,
            SkillPointsPerLevelAfterUnlock = skillPointsPerLevelAfterUnlock,
            KillsToUnlockPotions = killsToUnlockPotions,
            SkillPointsGrantedOnUnlock = skillPointsGrantedOnUnlock,
            MaxLevel = curve != null ? curve.maxLevel : 100,
            XpToNext = curve != null ? curve.XpToNext : (System.Func<int, int>)(l => XpMath.XpToNext(l))
        };
    }
}
