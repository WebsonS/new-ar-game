using System.Collections.Generic;
using UnityEngine;

namespace MonarkX.Core
{
    /// <summary>Reference-counted pause: time is frozen while any reason is active (level-up, status, tracking lost).</summary>
    public static class PauseService
    {
        private static readonly HashSet<string> Reasons = new HashSet<string>();

        public static bool IsPaused => Reasons.Count > 0;

        public static void Pause(string reason)
        {
            Reasons.Add(reason);
            Time.timeScale = 0f;
        }

        public static void Resume(string reason)
        {
            Reasons.Remove(reason);
            if (Reasons.Count == 0) Time.timeScale = 1f;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        public static void Reset()
        {
            Reasons.Clear();
            Time.timeScale = 1f;
        }
    }
}
