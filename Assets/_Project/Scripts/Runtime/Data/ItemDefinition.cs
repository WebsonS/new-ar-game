using UnityEngine;

namespace MonarkX.Data
{
    public enum ItemKind { Consumable, Material, Key }

    [CreateAssetMenu(menuName = "MonarkX/Item Definition", fileName = "Item")]
    public class ItemDefinition : ScriptableObject
    {
        public string id = "potion_recovery";
        public string displayName = "Recovery Potion";
        [TextArea] public string description = "Restores 40% of max HP.";
        public ItemKind kind = ItemKind.Consumable;
        [Range(0f, 1f)] public float healPercent = 0.4f;
        [Range(0f, 1f)] public float manaPercent;
        public float cooldownSeconds = 3f;
    }
}
