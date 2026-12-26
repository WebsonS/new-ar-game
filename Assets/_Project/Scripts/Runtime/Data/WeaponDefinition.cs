using System;
using UnityEngine;

namespace MonarkX.Data
{
    /// <summary>
    /// A weapon a hall monster drops (docs/01_GDD.md §3.6). Art: Art/Weapons/&lt;Name&gt;/&lt;Name&gt;.fbx + &lt;Name&gt;.json
    /// (id, name, monster, damageBonus, description, color) + T_&lt;Name&gt;_* PNGs, filled in by MonarkX → Import Boss and
    /// Arena Art. Model spec: grip pivot at the origin, blade along +Z, +Y = knuckle side, real metres.
    /// </summary>
    [Serializable]
    public class WeaponDefinition
    {
        public string id;
        public string displayName;
        [Tooltip("MonsterDefinition.id that drops it.")]
        public string monster;
        [Tooltip("Attack power added to a punch at 1 star (more per star, see MergeRules).")]
        public float baseDamageBonus = 4f;
        [Range(0f, 1f)] public float dropChance = 1f;
        [TextArea] public string description;
        [ColorUsage(false, true)] public Color color = new Color(0.4f, 0.8f, 1f) * 2f;
        [Tooltip("Optional imported model; empty = a glowing blade made from primitives.")]
        public GameObject prefab;

        /// <summary>Code-made defaults, named after each monster's loot in Art/&lt;Monster&gt;/&lt;Monster&gt;.json.</summary>
        public static WeaponDefinition[] Defaults() => new[]
        {
            new WeaponDefinition { id = "HoundsFang", displayName = "Hound's Fang", monster = "vesk", baseDamageBonus = 6f,
                description = "A shard fang torn from Vesk's mask. Quick and sharp.", color = new Color(0.35f, 0.7f, 1f) * 2.5f },
            new WeaponDefinition { id = "Wickhook", displayName = "Wickhook", monster = "skrag", baseDamageBonus = 4f,
                description = "Skrag's miner's hook. The caged ember still glows.", color = new Color(1f, 0.55f, 0.15f) * 2.5f },
            new WeaponDefinition { id = "Emberjaw", displayName = "Emberjaw", monster = "whelp", baseDamageBonus = 9f,
                description = "A dragon jawbone cleaver, still hot. Heavy.", color = new Color(1f, 0.3f, 0.12f) * 2.5f },
            new WeaponDefinition { id = "glass_shiv", displayName = "Glass Shiv", monster = "shardling", baseDamageBonus = 3f,
                description = "A splinter of a Shardling. It hums blue.", color = new Color(0.25f, 0.5f, 1f) * 2.5f },
        };
    }
}
