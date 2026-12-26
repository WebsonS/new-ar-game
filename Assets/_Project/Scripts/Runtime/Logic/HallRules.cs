using System;
using System.Collections.Generic;

namespace MonarkX.Logic
{
    /// <summary>
    /// Only one hall monster may fight the player at a time. A monster must hold the token to be aggressive;
    /// the others keep doing their own thing and ignore the player.
    /// </summary>
    public class AggroToken
    {
        public const int None = -1;
        public int Holder { get; private set; } = None;
        public bool IsFree => Holder == None;

        /// <summary>True if <paramref name="id"/> now holds the token (it may already have held it).</summary>
        public bool TryAcquire(int id)
        {
            if (Holder != None && Holder != id) return false;
            Holder = id;
            return true;
        }

        public void Release(int id)
        {
            if (Holder == id) Holder = None;
        }

        public bool IsHeldBy(int id) => Holder == id;
    }

    /// <summary>Roaming-monster rules (docs/01_GDD.md §3.5).</summary>
    public static class MonsterRules
    {
        public const float AggroRadius = 4f;
        public const float LeashRadius = 10f;
        public const float WanderRadius = 4f;

        /// <summary>A passive monster turns on the player when they come close or punch it, and only with the token.</summary>
        public const float SightRadius = 4f;  // webson: monsters attacked from too far, even when he wasn't in front of them
        public const float TouchRadius = 1.8f; // this close it notices you from any side

        public static bool ShouldAggro(float distanceToPlayer, bool wasPunched, bool tokenAvailable, float aggroRadius = AggroRadius,
            bool inFront = true, bool calm = false) =>
            tokenAvailable && (wasPunched ||
                               (!calm && (distanceToPlayer <= TouchRadius || (inFront && distanceToPlayer <= aggroRadius))));

        /// <summary>An aggressive monster gives up and walks home when dragged too far from its lair or the player runs away.</summary>
        public static bool ShouldLeash(float distanceFromLair, float distanceToPlayer, float leashRadius = LeashRadius) =>
            distanceFromLair > leashRadius || distanceToPlayer > leashRadius;

        public const float RespawnSeconds = 45f;
        public const float RespawnMinDistance = 12f;

        /// <summary>An empty lair fills again after RespawnSeconds, but never while the player is near enough to see it pop in.</summary>
        public static bool ShouldRespawn(float secondsEmpty, float playerDistanceToLair) =>
            secondsEmpty >= RespawnSeconds && playerDistanceToLair > RespawnMinDistance;

        /// <summary>HP and damage multiplier of hall monsters after <paramref name="portalsCleared"/> cleared Gates (×1.35 per clear).</summary>
        public static float TierMultiplier(int portalsCleared, float perClear = 1.35f) =>
            (float)Math.Pow(perClear, Math.Max(0, portalsCleared));

        /// <summary>Roman numeral tier label (I for no clears).</summary>
        public static string TierLabel(int portalsCleared)
        {
            int n = Math.Max(0, portalsCleared) + 1;
            string[] r = { "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X" };
            return n <= r.Length ? r[n - 1] : n.ToString();
        }
    }

    /// <summary>Virtual move stick maths.</summary>
    public static class StickMath
    {
        /// <summary>
        /// Thumb offset from the stick centre (any unit) → move input with length 0..1. Inside the dead zone
        /// (fraction of the radius) it is zero; beyond it the length is rescaled so movement starts smoothly from 0.
        /// </summary>
        public static void Map(float dx, float dy, float radius, float deadZone, out float x, out float y)
        {
            x = y = 0f;
            if (radius <= 0f) return;
            float nx = dx / radius, ny = dy / radius;
            float len = (float)Math.Sqrt(nx * nx + ny * ny);
            if (len <= deadZone || len < 1e-6f) return;
            float scaled = Math.Min(1f, (len - deadZone) / Math.Max(1e-6f, 1f - deadZone));
            x = nx / len * scaled;
            y = ny / len * scaled;
        }
    }

    [Serializable]
    public class LootEntry
    {
        public string itemId = "shard_fragment";
        public string displayName = "Shard Fragment";
        [UnityEngine.Range(0f, 1f)] public float chance = 1f;
        public int min = 1;
        public int max = 1;
    }

    public static class LootTable
    {
        /// <summary>Rolls every entry once. <paramref name="roll01"/> returns uniform numbers in [0, 1).</summary>
        public static List<(LootEntry entry, int count)> Roll(IEnumerable<LootEntry> table, Func<double> roll01)
        {
            var drops = new List<(LootEntry, int)>();
            if (table == null) return drops;
            foreach (var e in table)
            {
                if (e == null || string.IsNullOrEmpty(e.itemId) || roll01() >= e.chance) continue;
                int lo = Math.Max(1, e.min), hi = Math.Max(lo, e.max);
                int n = lo + (int)Math.Floor(roll01() * (hi - lo + 1));
                drops.Add((e, Math.Min(hi, n)));
            }
            return drops;
        }
    }
}
