using System;

namespace MonarkX.Logic
{
    /// <summary>XP curve: XpToNext(L) = round(a * L^exponent + perLevel * L). Defaults a=80, exp=1.5, perLevel=20.</summary>
    public static class XpMath
    {
        public const float DefaultA = 80f;
        public const float DefaultExponent = 1.5f;
        public const float DefaultPerLevel = 20f;

        public static int XpToNext(int level, float a = DefaultA, float exponent = DefaultExponent,
            float perLevel = DefaultPerLevel)
        {
            level = Math.Max(1, level);
            return (int)Math.Round(a * Math.Pow(level, exponent) + perLevel * level, MidpointRounding.AwayFromZero);
        }

        /// <summary>Total XP needed to go from level 1 to reach <paramref name="level"/>.</summary>
        public static int CumulativeXpForLevel(int level, float a = DefaultA, float exponent = DefaultExponent,
            float perLevel = DefaultPerLevel)
        {
            int total = 0;
            for (int l = 1; l < level; l++) total += XpToNext(l, a, exponent, perLevel);
            return total;
        }

        public static int MonsterXp(int baseXp, float rankXpMultiplier) =>
            Math.Max(1, (int)Math.Round(baseXp * Math.Max(0f, rankXpMultiplier), MidpointRounding.AwayFromZero));
    }
}
