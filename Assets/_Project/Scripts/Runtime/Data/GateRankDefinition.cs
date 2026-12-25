using UnityEngine;

namespace MonarkX.Data
{
    public enum GateRank { E, D, C, B, A, S, SS, SSS, SSSPlusPlus, Cataclysm }

    [CreateAssetMenu(menuName = "MonarkX/Gate Rank", fileName = "GateRank")]
    public class GateRankDefinition : ScriptableObject
    {
        public GateRank rank = GateRank.E;
        public string displayName = "E-Rank Gate";
        [ColorUsage(false, true)] public Color portalColor = new Color(0.5f, 0.89f, 1f) * 2.5f;
        [TextArea] public string dangerWarning = "Threat level: LOW. Survival probable.";
        public int recommendedLevel = 1;

        [Header("Multipliers")]
        public float hpMultiplier = 1f;
        public float attackMultiplier = 1f;
        public float xpMultiplier = 1f;

        [Header("Encounter")]
        [Tooltip("Spawned in order, one entry = one monster.")]
        public MonsterDefinition[] spawnSequence;
        public MonsterDefinition boss;
        public int maxSimultaneous = 1;
        public float spawnInterval = 1.5f;
        public float portalHeight = 2.2f;
    }
}
