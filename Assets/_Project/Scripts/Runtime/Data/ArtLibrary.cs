using System;
using UnityEngine;

namespace MonarkX.Data
{
    /// <summary>
    /// Imported art, filled by the editor menu MonarkX → Import Boss and Arena Art.
    /// Any empty slot falls back to procedural placeholders at runtime.
    /// </summary>
    [CreateAssetMenu(menuName = "MonarkX/Art Library", fileName = "ArtLibrary")]
    public class ArtLibrary : ScriptableObject
    {
        [Tooltip("Arena model. Origin = floor centre, entrance at -Z, clear radius 2.2 m.")]
        public GameObject arenaPrefab;
        [Tooltip("Shardmaw model with an Animator whose states are named after the clips (Idle, Stalk, Roar, SwipeR…).")]
        public GameObject shardmawPrefab;

        [Tooltip("Sealed dungeon hall (~24 × 36 m). Origin = player start on the floor facing +Z. COL_* children carry MeshColliders, renderers off.")]
        public GameObject dungeonHallPrefab;
        [Tooltip("DungeonHall_layout.json: portal, lair centres, bounds (hall space).")]
        public TextAsset dungeonHallLayout;

        [Tooltip("Other bosses: Art/<Name>/<Name>.fbx imported with their own Animator and materials.")]
        public MonsterArt[] bosses = new MonsterArt[0];

        /// <summary>The boss model named modelName, else the Shardmaw.</summary>
        public GameObject BossPrefab(string modelName)
        {
            if (bosses != null)
                foreach (var b in bosses)
                    if (b != null && b.prefab && b.name == modelName) return b.prefab;
            return shardmawPrefab;
        }

        [Tooltip("Monster models: Art/<Name>/<Name>.fbx with an Animator (one state per clip) and README_timings.json.")]
        public MonsterArt[] monsters = new MonsterArt[0];

        [Tooltip("Monster weapons: Art/Weapons/<Name>/<Name>.fbx + <Name>.json. They replace the code defaults with the same id.")]
        public WeaponDefinition[] weapons = new WeaponDefinition[0];
        [Tooltip("Art/Weapons/GripHand: gloved right hand closed round any weapon grip (same pivot, no offset).")]
        public GameObject gripHand;
        [Tooltip("Art/Hands: rigged first-person arms (replace the capsule fists) and Art/Weapons/Potion for the drink.")]
        public GameObject hands, potion;

        [Serializable]
        public class MonsterArt
        {
            public string name;
            public GameObject prefab;
            public TextAsset timings;
        }

        public MonsterArt FindMonster(string modelName)
        {
            if (string.IsNullOrEmpty(modelName) || monsters == null) return null;
            foreach (var m in monsters)
                if (m != null && m.prefab && string.Equals(m.name, modelName, StringComparison.OrdinalIgnoreCase)) return m;
            return null;
        }
    }
}
