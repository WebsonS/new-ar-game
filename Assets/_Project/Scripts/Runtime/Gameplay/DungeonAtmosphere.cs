using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Fog and ambient of the dungeon spaces (hall, arena). The first Push saves the app's render settings; the last
    /// Pop restores them (destroy is deferred, so an old space can outlive the frame its replacement was built in).
    /// </summary>
    public static class DungeonAtmosphere
    {
        private static int _live;
        private static bool _prevFog;
        private static Color _prevFogColor, _prevAmbient;
        private static FogMode _prevFogMode;
        private static float _prevStart, _prevEnd, _prevDensity;
        private static UnityEngine.Rendering.AmbientMode _prevAmbientMode;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => _live = 0;

        public static void Push()
        {
            if (_live++ > 0) return;
            _prevFog = RenderSettings.fog;
            _prevFogColor = RenderSettings.fogColor;
            _prevFogMode = RenderSettings.fogMode;
            _prevStart = RenderSettings.fogStartDistance;
            _prevEnd = RenderSettings.fogEndDistance;
            _prevDensity = RenderSettings.fogDensity;
            _prevAmbientMode = RenderSettings.ambientMode;
            _prevAmbient = RenderSettings.ambientLight;
        }

        /// <summary>Linear fog from start to end, or exponential-squared when <paramref name="density"/> &gt; 0.</summary>
        public static void Apply(Color fog, float start, float end, Color ambient, float density = 0f)
        {
            RenderSettings.fog = true;
            RenderSettings.fogMode = density > 0f ? FogMode.ExponentialSquared : FogMode.Linear;
            RenderSettings.fogDensity = density;
            RenderSettings.fogColor = fog;
            RenderSettings.fogStartDistance = start;
            RenderSettings.fogEndDistance = end;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = ambient;
        }

        public static void Pop()
        {
            if (--_live > 0) return;
            _live = 0;
            RenderSettings.fog = _prevFog;
            RenderSettings.fogColor = _prevFogColor;
            RenderSettings.fogMode = _prevFogMode;
            RenderSettings.fogStartDistance = _prevStart;
            RenderSettings.fogEndDistance = _prevEnd;
            RenderSettings.fogDensity = _prevDensity;
            RenderSettings.ambientMode = _prevAmbientMode;
            RenderSettings.ambientLight = _prevAmbient;
        }
    }
}
