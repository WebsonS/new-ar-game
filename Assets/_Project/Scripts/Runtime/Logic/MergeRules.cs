using System.Collections.Generic;

namespace MonarkX.Logic
{
    /// <summary>
    /// Monster weapons in the bag (docs/01_GDD.md §3.6). A weapon stack is an Inventory entry keyed "weapon:&lt;id&gt;:&lt;tier&gt;",
    /// so stacking and saving reuse Inventory and SaveData as they are. MergeCount copies of tier t become one of tier t+1.
    /// Tier 0 = 1 star (as dropped) … MaxTier = 5 stars.
    /// </summary>
    public static class MergeRules
    {
        public const int MergeCount = 5;
        public const int MaxTier = 4;
        public const float BonusPerTier = 0.6f;
        private const string Prefix = "weapon:";

        public static string Key(string weaponId, int tier) => $"{Prefix}{weaponId}:{tier}";

        public static bool IsWeapon(string key) => key != null && key.StartsWith(Prefix);

        public static bool TryParse(string key, out string weaponId, out int tier)
        {
            weaponId = null;
            tier = 0;
            if (!IsWeapon(key)) return false;
            int colon = key.LastIndexOf(':');
            if (colon <= Prefix.Length || !int.TryParse(key.Substring(colon + 1), out tier)) return false;
            weaponId = key.Substring(Prefix.Length, colon - Prefix.Length);
            return tier >= 0 && tier <= MaxTier;
        }

        /// <summary>Attack power a weapon adds to a punch.</summary>
        public static float Bonus(float baseBonus, int tier) => baseBonus * (1f + BonusPerTier * tier);

        public static bool CanMerge(Inventory inv, string key) =>
            TryParse(key, out _, out int tier) && tier < MaxTier && inv.Count(key) >= MergeCount;

        /// <summary>Turns MergeCount of <paramref name="key"/> into one of the next tier. Returns the new key, or null.</summary>
        public static string Merge(Inventory inv, string key)
        {
            if (!CanMerge(inv, key) || !TryParse(key, out var id, out int tier)) return null;
            inv.TryRemove(key, MergeCount);
            var up = Key(id, tier + 1);
            inv.Add(up);
            return up;
        }

        /// <summary>Every weapon stack in the bag, best first (higher tier, then id).</summary>
        public static List<string> Stacks(Inventory inv)
        {
            var list = new List<string>();
            foreach (var kv in inv.All)
                if (kv.Value > 0 && TryParse(kv.Key, out _, out _)) list.Add(kv.Key);
            list.Sort((a, b) =>
            {
                TryParse(a, out var ia, out int ta);
                TryParse(b, out var ib, out int tb);
                return ta != tb ? tb.CompareTo(ta) : string.CompareOrdinal(ia, ib);
            });
            return list;
        }
    }
}
