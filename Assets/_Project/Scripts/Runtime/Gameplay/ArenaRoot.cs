using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The closed boss arena, centred on the player's floor position and facing the way they walked in
    /// (entrance behind them at -Z). Uses the imported Arena prefab when present, else DungeonShell.
    /// Owns the arena lighting, fog and ambient and restores them when destroyed.
    /// </summary>
    public class ArenaRoot : MonoBehaviour
    {
        public const float ClearRadius = 2.2f;

        private Material _glow;

        // Render settings from before the first arena; restored when the last one is gone (destroy is deferred,
        // so an old arena can outlive the frame its replacement was built in).
        private static int _live;
        private static bool _prevFog;
        private static Color _prevFogColor, _prevAmbient;
        private static FogMode _prevFogMode;
        private static float _prevStart, _prevEnd;
        private static UnityEngine.Rendering.AmbientMode _prevAmbientMode;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => _live = 0;

        public Vector3 Center => transform.position;
        public Vector3 Forward => transform.forward;

        public static ArenaRoot Create(Vector3 floorCenter, Vector3 facing, ArtLibrary art, MaterialLibrary mats, Color rankColor)
        {
            facing.y = 0f;
            if (facing.sqrMagnitude < 0.0001f) facing = Vector3.forward;
            var go = new GameObject("Arena");
            go.transform.SetPositionAndRotation(floorCenter, Quaternion.LookRotation(facing.normalized, Vector3.up));
            var arena = go.AddComponent<ArenaRoot>();

            if (art && art.arenaPrefab)
                Instantiate(art.arenaPrefab, go.transform, false);
            else
            {
                arena._glow = new Material(mats.monsterGlow);
                MaterialLibrary.SetColor(arena._glow, rankColor);
                MaterialLibrary.SetEmission(arena._glow, rankColor * 0.8f);
                DungeonShell.Build(go.transform, mats.monsterBody, arena._glow);
            }

            // Light: a dim rank-coloured key from above plus two warm fills, so the boss reads against the walls.
            AddLight(go.transform, new Vector3(0f, 2.9f, 0f), Normalised(rankColor), 1.4f, 5f);
            AddLight(go.transform, new Vector3(-1.8f, 2.2f, 1.2f), new Color(1f, 0.55f, 0.3f), 0.9f, 4f);
            AddLight(go.transform, new Vector3(1.8f, 2.2f, -1.2f), new Color(1f, 0.55f, 0.3f), 0.9f, 4f);

            if (_live++ == 0)
            {
                _prevFog = RenderSettings.fog;
                _prevFogColor = RenderSettings.fogColor;
                _prevFogMode = RenderSettings.fogMode;
                _prevStart = RenderSettings.fogStartDistance;
                _prevEnd = RenderSettings.fogEndDistance;
                _prevAmbientMode = RenderSettings.ambientMode;
                _prevAmbient = RenderSettings.ambientLight;
            }
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = Color.Lerp(Color.black, Normalised(rankColor), 0.08f);
            RenderSettings.fogStartDistance = 2.5f;
            RenderSettings.fogEndDistance = 9f;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.09f, 0.1f, 0.14f);
            return arena;
        }

        /// <summary>A point on the floor ring around the centre, angle in degrees from the arena's forward.</summary>
        public Vector3 PointAt(float angleDeg, float radius) =>
            Center + Quaternion.AngleAxis(angleDeg, Vector3.up) * Forward * radius;

        private static void AddLight(Transform parent, Vector3 localPos, Color color, float intensity, float range)
        {
            var go = new GameObject("ArenaLight");
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = color;
            l.intensity = intensity;
            l.range = range;
            l.shadows = LightShadows.None;
        }

        private static Color Normalised(Color c)
        {
            float m = Mathf.Max(0.01f, c.maxColorComponent);
            return new Color(c.r / m, c.g / m, c.b / m);
        }

        private void OnDestroy()
        {
            if (_glow) Destroy(_glow);
            if (--_live > 0) return;
            _live = 0;
            RenderSettings.fog = _prevFog;
            RenderSettings.fogColor = _prevFogColor;
            RenderSettings.fogMode = _prevFogMode;
            RenderSettings.fogStartDistance = _prevStart;
            RenderSettings.fogEndDistance = _prevEnd;
            RenderSettings.ambientMode = _prevAmbientMode;
            RenderSettings.ambientLight = _prevAmbient;
        }
    }
}
