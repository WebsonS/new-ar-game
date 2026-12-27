using System;
using System.Collections.Generic;
using MonarkX.Logic;

namespace MonarkX.Core
{
    [Serializable]
    public class ItemStackData
    {
        public string itemId;
        public int count;
    }

    [Serializable]
    public class SaveData
    {
        public int version = SaveService.CurrentVersion;
        public int level = 1;
        public int xp;
        public StatBlock stats = StatBlock.Uniform(5);
        public int unspentStatPoints;
        public int skillPoints;
        public int totalKills;
        public bool potionsUnlocked;
        public bool skillPointsUnlocked;
        public bool introSeen;
        public bool tutorialDone;
        public string title = "The Nameless";
        public int highestRankCleared = -1;
        public int portalsCleared;                          // hall Gates cleared: monster tier and which Gate opens next
        public List<string> codex = new List<string>();     // monster ids whose codex entry is unlocked
        public List<ItemStackData> inventory = new List<ItemStackData>(); // weapons too: "weapon:<id>:<tier>" (MergeRules)
        public string equippedWeapon;                       // a weapon key, empty = bare fists (older saves)
        public string mapFog;                               // explored map cells (FogGrid.Save), empty = none yet
        public long savedAtUnix;

        public static SaveData FromRuntime(PlayerProgression p, Inventory inv, bool introSeen, int highestRankCleared,
            int portalsCleared = 0, IEnumerable<string> codex = null, string equippedWeapon = null)
        {
            var data = new SaveData
            {
                level = p.Level,
                xp = p.Xp,
                stats = p.Stats,
                unspentStatPoints = p.UnspentStatPoints,
                skillPoints = p.SkillPoints,
                totalKills = p.TotalKills,
                potionsUnlocked = p.PotionsUnlocked,
                skillPointsUnlocked = p.SkillPointsUnlocked,
                title = p.Title,
                introSeen = introSeen,
                highestRankCleared = highestRankCleared,
                portalsCleared = portalsCleared,
                equippedWeapon = equippedWeapon,
                savedAtUnix = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };
            if (codex != null) data.codex.AddRange(codex);
            foreach (var kv in inv.All) data.inventory.Add(new ItemStackData { itemId = kv.Key, count = kv.Value });
            return data;
        }

        public void ApplyTo(PlayerProgression p, Inventory inv)
        {
            p.Restore(level, xp, stats, unspentStatPoints, skillPoints, totalKills, potionsUnlocked,
                skillPointsUnlocked, title);
            inv.Clear();
            if (inventory == null) return;
            foreach (var s in inventory) inv.Add(s.itemId, s.count);
        }
    }
}
