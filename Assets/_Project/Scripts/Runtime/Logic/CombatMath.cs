using System;

namespace MonarkX.Logic
{
    public struct DamageInput
    {
        public float AttackPower;
        public float SkillMultiplier;
        public int TargetDefense;
        public bool IsCrit;
        public float CritMultiplier;
        public bool Blocked;
        public float BlockReduction;
        /// <summary>Random variance factor, expected 0.9–1.1. Use 1 for deterministic results.</summary>
        public float Variance;

        public static DamageInput Basic(float attackPower, int targetDefense) => new DamageInput
        {
            AttackPower = attackPower,
            SkillMultiplier = 1f,
            TargetDefense = targetDefense,
            CritMultiplier = 1.5f,
            Variance = 1f
        };
    }

    /// <summary>Damage formula from docs/01_GDD.md §6.</summary>
    public static class CombatMath
    {
        public const float DefenseConstant = 100f;
        public const float VarianceMin = 0.9f;
        public const float VarianceMax = 1.1f;

        public static float Mitigation(int defense) => DefenseConstant / (DefenseConstant + Math.Max(0, defense));

        public static int ComputeDamage(in DamageInput i)
        {
            float variance = i.Variance <= 0f ? 1f : i.Variance;
            float mult = i.SkillMultiplier <= 0f ? 1f : i.SkillMultiplier;
            double dmg = i.AttackPower * mult * variance * Mitigation(i.TargetDefense);
            if (i.IsCrit) dmg *= Math.Max(1f, i.CritMultiplier);
            if (i.Blocked) dmg *= 1f - Clamp01(i.BlockReduction);
            return Math.Max(1, (int)Math.Round(dmg, MidpointRounding.AwayFromZero));
        }

        /// <summary>Maps a uniform roll in [0,1) to the variance range.</summary>
        public static float VarianceFromRoll(double roll01) =>
            (float)(VarianceMin + (VarianceMax - VarianceMin) * Clamp01((float)roll01));

        public static bool RollCrit(double roll01, float critChance) => roll01 < critChance;

        private static float Clamp01(float v) => v < 0f ? 0f : v > 1f ? 1f : v;
    }
}
