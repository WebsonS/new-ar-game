using System;

namespace MonarkX.Logic
{
    /// <summary>Every constant used by the stat formulas (see docs/01_GDD.md §5). Tunable via PlayerConfig.</summary>
    [Serializable]
    public class StatCoefficients
    {
        // Vitality
        public int hpBase = 50;
        public int hpPerVitality = 10;
        public int hpPerLevel = 5;
        public int defensePerVitality = 1;
        public float blockBase = 0.40f;
        public float blockPerVitality = 0.01f;
        public float blockMax = 0.80f;
        public float hpRegenPerVitality = 0.2f;

        // Intelligence
        public int manaBase = 20;
        public int manaPerIntelligence = 8;
        public float manaRegenBase = 0.5f;
        public float manaRegenPerIntelligence = 0.1f;
        public int spellPowerPerIntelligence = 2;

        // Strength
        public int powerBase = 4;
        public int powerPerStrength = 2;

        // Agility
        public float cooldownBase = 0.80f;
        public float cooldownPerAgility = 0.02f;
        public float cooldownMin = 0.25f;
        public float dodgeDistanceBase = 0.55f;
        public float dodgeDistancePerAgility = 0.005f;
        public float dodgeDistanceMin = 0.30f;

        // Crit (Agility + Perception)
        public float critBase = 0.02f;
        public float critPerAgility = 0.005f;
        public float critPerPerception = 0.01f;
        public float critMax = 0.60f;
        public float critMultiplierBase = 1.5f;
        public float critMultiplierPerPerception = 0.01f;

        // Perception
        public float telegraphPerPerception = 0.02f;
        public float telegraphMax = 0.30f;

        public static StatCoefficients Default => new StatCoefficients();
    }

    /// <summary>Values derived from a StatBlock + level. Pure function of its inputs.</summary>
    public readonly struct DerivedStats
    {
        public readonly int MaxHp;
        public readonly int MaxMana;
        public readonly float ManaRegenPerSecond;
        public readonly float HpRegenPerSecondOutOfCombat;
        public readonly int PhysicalPower;
        public readonly int SpellPower;
        public readonly int Defense;
        public readonly float AttackCooldown;
        public readonly float CritChance;
        public readonly float CritMultiplier;
        public readonly float BlockReduction;
        public readonly float DodgeDistance;
        public readonly float TelegraphBonus;

        private DerivedStats(int maxHp, int maxMana, float manaRegen, float hpRegen, int physicalPower, int spellPower,
            int defense, float attackCooldown, float critChance, float critMultiplier, float blockReduction,
            float dodgeDistance, float telegraphBonus)
        {
            MaxHp = maxHp;
            MaxMana = maxMana;
            ManaRegenPerSecond = manaRegen;
            HpRegenPerSecondOutOfCombat = hpRegen;
            PhysicalPower = physicalPower;
            SpellPower = spellPower;
            Defense = defense;
            AttackCooldown = attackCooldown;
            CritChance = critChance;
            CritMultiplier = critMultiplier;
            BlockReduction = blockReduction;
            DodgeDistance = dodgeDistance;
            TelegraphBonus = telegraphBonus;
        }

        public static DerivedStats Compute(StatBlock s, int level, StatCoefficients c = null)
        {
            c ??= StatCoefficients.Default;
            level = Math.Max(1, level);

            int maxHp = c.hpBase + c.hpPerVitality * s.vitality + c.hpPerLevel * (level - 1);
            int maxMana = c.manaBase + c.manaPerIntelligence * s.intelligence;
            float manaRegen = c.manaRegenBase + c.manaRegenPerIntelligence * s.intelligence;
            float hpRegen = c.hpRegenPerVitality * s.vitality;
            int power = c.powerBase + c.powerPerStrength * s.strength;
            int spell = c.spellPowerPerIntelligence * s.intelligence;
            int defense = c.defensePerVitality * s.vitality;
            float cooldown = Math.Max(c.cooldownMin, c.cooldownBase - c.cooldownPerAgility * s.agility);
            float crit = Math.Min(c.critMax, c.critBase + c.critPerAgility * s.agility + c.critPerPerception * s.perception);
            float critMult = c.critMultiplierBase + c.critMultiplierPerPerception * s.perception;
            float block = Math.Min(c.blockMax, c.blockBase + c.blockPerVitality * s.vitality);
            float dodge = Math.Max(c.dodgeDistanceMin, c.dodgeDistanceBase - c.dodgeDistancePerAgility * s.agility);
            float telegraph = Math.Min(c.telegraphMax, c.telegraphPerPerception * s.perception);

            return new DerivedStats(maxHp, maxMana, manaRegen, hpRegen, power, spell, defense, cooldown, crit,
                critMult, block, dodge, telegraph);
        }

        /// <summary>Short human readable description of what one stat currently does (used by the Status panel).</summary>
        public string Describe(StatType type)
        {
            switch (type)
            {
                case StatType.Strength: return $"Punch power {PhysicalPower}";
                case StatType.Agility: return $"Cooldown {AttackCooldown:0.00}s · Dodge {DodgeDistance:0.00}m";
                case StatType.Vitality: return $"HP {MaxHp} · Def {Defense} · Block {BlockReduction:P0}";
                case StatType.Intelligence: return $"Mana {MaxMana} · Regen {ManaRegenPerSecond:0.0}/s";
                case StatType.Perception: return $"Crit {CritChance:P1} x{CritMultiplier:0.00} · Warn +{TelegraphBonus:0.00}s";
                default: return string.Empty;
            }
        }
    }
}
