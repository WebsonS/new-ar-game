using UnityEngine;

namespace MonarkX.Data
{
    public enum MonsterShape { Hound, Beetle, Lizard }

    [CreateAssetMenu(menuName = "MonarkX/Monster Definition", fileName = "Monster")]
    public class MonsterDefinition : ScriptableObject
    {
        public string id = "shardling";
        public string displayName = "Shardling";
        [TextArea] public string description;
        public MonsterShape shape = MonsterShape.Hound;

        [Header("Combat")]
        public int maxHp = 40;
        public int attack = 8;
        public int defense = 2;
        public float moveSpeed = 0.6f;
        [Tooltip("Horizontal distance to the camera at which it stops and attacks (m).")]
        public float attackRange = 1.2f;
        [Tooltip("Telegraph duration before the strike (s). Player Perception adds to this.")]
        public float windupSeconds = 1.2f;
        public float recoverSeconds = 1.3f;
        public int xpReward = 40;

        [Header("Look")]
        public float scale = 1f;
        public Color bodyColor = new Color(0.04f, 0.04f, 0.06f);
    }
}
