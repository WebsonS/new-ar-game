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
        public float punchRange = 2.0f;
        public float punchRadius = 0.2f;
        public float aimAssistAngle = 25f;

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
