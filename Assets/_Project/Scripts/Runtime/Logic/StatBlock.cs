using System;

namespace MonarkX.Logic
{
    public enum StatType
    {
        Strength = 0,
        Agility = 1,
        Vitality = 2,
        Intelligence = 3,
        Perception = 4
    }

    /// <summary>The five primary stats. Plain serializable struct (JsonUtility + Unity inspector friendly).</summary>
    [Serializable]
    public struct StatBlock
    {
        public const int Count = 5;

        public int strength;
        public int agility;
        public int vitality;
        public int intelligence;
        public int perception;

        public StatBlock(int str, int agi, int vit, int intel, int per)
        {
            strength = str;
            agility = agi;
            vitality = vit;
            intelligence = intel;
            perception = per;
        }

        public static StatBlock Uniform(int value) => new StatBlock(value, value, value, value, value);

        public int Total => strength + agility + vitality + intelligence + perception;

        public int Get(StatType type)
        {
            switch (type)
            {
                case StatType.Strength: return strength;
                case StatType.Agility: return agility;
                case StatType.Vitality: return vitality;
                case StatType.Intelligence: return intelligence;
                case StatType.Perception: return perception;
                default: throw new ArgumentOutOfRangeException(nameof(type));
            }
        }

        public StatBlock With(StatType type, int value)
        {
            var copy = this;
            switch (type)
            {
                case StatType.Strength: copy.strength = value; break;
                case StatType.Agility: copy.agility = value; break;
                case StatType.Vitality: copy.vitality = value; break;
                case StatType.Intelligence: copy.intelligence = value; break;
                case StatType.Perception: copy.perception = value; break;
                default: throw new ArgumentOutOfRangeException(nameof(type));
            }
            return copy;
        }

        public StatBlock Add(StatType type, int delta) => With(type, Get(type) + delta);

        public static StatBlock operator +(StatBlock a, StatBlock b) =>
            new StatBlock(a.strength + b.strength, a.agility + b.agility, a.vitality + b.vitality,
                a.intelligence + b.intelligence, a.perception + b.perception);

        public override string ToString() =>
            $"STR {strength} AGI {agility} VIT {vitality} INT {intelligence} PER {perception}";
    }
}
