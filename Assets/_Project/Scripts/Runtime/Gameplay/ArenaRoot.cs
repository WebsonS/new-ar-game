using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The closed boss arena, centred on the player's floor position and facing the way they walked in
    /// (entrance behind them at -Z). Uses the imported Arena prefab when present, else DungeonShell.
    /// Owns the arena lighting; fog and ambient go through DungeonAtmosphere.
    /// </summary>
    public class ArenaRoot : MonoBehaviour
    {
        public const float ClearRadius = 2.2f;

        private Material _glow;

        public Vector3 Center => transform.position;
        public Vector3 Forward => transform.forward;

        public static ArenaRoot Create(Vector3 floorCenter, Vector3 facing, ArtLibrary art, MaterialLibrary mats, Color rankColor, float scale = 1f)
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

            go.transform.localScale = Vector3.one * scale;

            // Light: a dim rank-coloured key from above plus two warm fills, so the boss reads against the walls.
            AddLight(go.transform, new Vector3(0f, 2.9f, 0f), Normalised(rankColor), 1.4f, 5f * scale);
            AddLight(go.transform, new Vector3(-1.8f, 2.2f, 1.2f), new Color(1f, 0.55f, 0.3f), 0.9f, 4f * scale);
            AddLight(go.transform, new Vector3(1.8f, 2.2f, -1.2f), new Color(1f, 0.55f, 0.3f), 0.9f, 4f * scale);

            DungeonAtmosphere.Push();
            DungeonAtmosphere.Apply(Color.Lerp(Color.black, Normalised(rankColor), 0.08f), 2.5f * scale, 9f * scale, new Color(0.09f, 0.1f, 0.14f));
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
            DungeonAtmosphere.Pop();
        }
    }
}
