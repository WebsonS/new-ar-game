using System;

namespace MonarkX.Logic
{
    public struct ProgressionRules
    {
        public int StatPointsPerLevel;
        public int SkillPointsPerLevelAfterUnlock;
        public int KillsToUnlockPotions;
        public int SkillPointsGrantedOnUnlock;
        public int MaxLevel;
        public Func<int, int> XpToNext;

        public static ProgressionRules Default => new ProgressionRules
        {
            StatPointsPerLevel = 3,
            SkillPointsPerLevelAfterUnlock = 1,
            KillsToUnlockPotions = 2,
            SkillPointsGrantedOnUnlock = 1,
            MaxLevel = 100,
            XpToNext = l => XpMath.XpToNext(l)
        };
    }

    public struct KillResult
    {
        public int TotalKills;
        /// <summary>True only on the kill that unlocks potions + skill points.</summary>
        public bool UnlockedPotionsAndSkillPoints;
    }

    /// <summary>Level, XP, stat/skill points, kills and unlock flags. Pure C#.</summary>
    public class PlayerProgression
    {
        private readonly ProgressionRules _rules;

        public int Level { get; private set; } = 1;
        public int Xp { get; private set; }
        public int UnspentStatPoints { get; private set; }
        public int SkillPoints { get; private set; }
        public int TotalKills { get; private set; }
        public bool PotionsUnlocked { get; private set; }
        public bool SkillPointsUnlocked { get; private set; }
        public StatBlock Stats { get; private set; }
        public string Title { get; set; }

        public event Action<int, int> LeveledUp; // newLevel, statPointsGained

        public PlayerProgression(StatBlock startingStats, ProgressionRules rules, string startingTitle = "The Nameless")
        {
            _rules = rules;
            if (_rules.XpToNext == null) _rules.XpToNext = l => XpMath.XpToNext(l);
            if (_rules.MaxLevel <= 0) _rules.MaxLevel = 100;
            Stats = startingStats;
            Title = startingTitle;
        }

        public int XpToNext => _rules.XpToNext(Level);
        public bool IsMaxLevel => Level >= _rules.MaxLevel;

        /// <summary>Adds XP and returns the number of levels gained.</summary>
        public int AddXp(int amount)
        {
            if (amount <= 0 || IsMaxLevel) return 0;
            Xp += amount;
            int gained = 0;
            while (!IsMaxLevel && Xp >= XpToNext)
            {
                Xp -= XpToNext;
                Level++;
                gained++;
                UnspentStatPoints += _rules.StatPointsPerLevel;
                if (SkillPointsUnlocked) SkillPoints += _rules.SkillPointsPerLevelAfterUnlock;
                LeveledUp?.Invoke(Level, _rules.StatPointsPerLevel);
            }
            if (IsMaxLevel) Xp = 0;
            return gained;
        }

        public KillResult RegisterKill()
        {
            TotalKills++;
            bool unlockNow = TotalKills >= _rules.KillsToUnlockPotions && UnlockPotionsAndSkillPoints();
            return new KillResult { TotalKills = TotalKills, UnlockedPotionsAndSkillPoints = unlockNow };
        }

        /// <summary>Unlocks Inventory, potions and skill points (a boss kill does this at once). True only the first time.</summary>
        public bool UnlockPotionsAndSkillPoints()
        {
            if (PotionsUnlocked) return false;
            PotionsUnlocked = true;
            SkillPointsUnlocked = true;
            SkillPoints += _rules.SkillPointsGrantedOnUnlock;
            return true;
        }

        /// <summary>Applies a batch allocation (all values ≥ 0). Fails without changes if it costs more than available.</summary>
        public bool ApplyAllocation(StatBlock delta)
        {
            if (delta.strength < 0 || delta.agility < 0 || delta.vitality < 0 || delta.intelligence < 0 ||
                delta.perception < 0) return false;
            int cost = delta.Total;
            if (cost == 0) return true;
            if (cost > UnspentStatPoints) return false;
            Stats += delta;
            UnspentStatPoints -= cost;
            return true;
        }

        public DerivedStats Derived(StatCoefficients c) => DerivedStats.Compute(Stats, Level, c);

        public void Restore(int level, int xp, StatBlock stats, int unspent, int skillPoints, int kills,
            bool potionsUnlocked, bool skillPointsUnlocked, string title)
        {
            Level = Math.Max(1, level);
            Xp = Math.Max(0, xp);
            Stats = stats;
            UnspentStatPoints = Math.Max(0, unspent);
            SkillPoints = Math.Max(0, skillPoints);
            TotalKills = Math.Max(0, kills);
            PotionsUnlocked = potionsUnlocked;
            SkillPointsUnlocked = skillPointsUnlocked;
            if (!string.IsNullOrEmpty(title)) Title = title;
        }
    }
}
