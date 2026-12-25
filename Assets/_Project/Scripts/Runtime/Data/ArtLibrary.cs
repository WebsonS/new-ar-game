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
    }
}
