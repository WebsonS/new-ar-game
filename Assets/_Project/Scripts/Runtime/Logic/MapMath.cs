using System;
using System.Collections.Generic;
using UnityEngine;

namespace MonarkX.Logic
{
    /// <summary>
    /// The dungeon map's maths (docs/01_GDD.md §3.7). Everything is in hall space flattened to a Vector2: x = hall x,
    /// y = hall z (+ = deeper into the dungeon, the map's "north").
    /// </summary>
    public static class MapMath
    {
        public const float RadarMetres = 60f, RadarMetresFast = 85f; // minimap radius in metres (zooms out while running)
        public const float EnemyMetres = 25f;                          // red dots: aggressive, or closer than this
        public const float RouteStep = 2f;                             // the route is rebuilt after this much movement

        /// <summary>Hall-space offset → radar offset, heading-up: the player's yaw (0 = +Z, 90 = +X) points up the radar.</summary>
        public static Vector2 HeadingUp(Vector2 offset, float yawDeg)
        {
            float a = yawDeg * Mathf.Deg2Rad, c = Mathf.Cos(a), s = Mathf.Sin(a);
            return new Vector2(offset.x * c - offset.y * s, offset.x * s + offset.y * c);
        }

        /// <summary>Yaw (0 = +Z, 90 = +X) of a flat direction.</summary>
        public static float YawOf(Vector2 dir) => Mathf.Atan2(dir.x, dir.y) * Mathf.Rad2Deg;

        /// <summary>A point as 0..1 across the map rectangle (not clamped).</summary>
        public static Vector2 ToUv(Vector2 p, Vector2 min, Vector2 max) =>
            new Vector2((p.x - min.x) / Mathf.Max(1e-4f, max.x - min.x), (p.y - min.y) / Mathf.Max(1e-4f, max.y - min.y));

        /// <summary>GTA blip at the edge: a radar offset farther than <paramref name="radius"/> sits on the rim, pointing the same way.</summary>
        public static Vector2 ClampToRim(Vector2 v, float radius, out bool clamped)
        {
            clamped = v.sqrMagnitude > radius * radius;
            return clamped ? v.normalized * radius : v;
        }

        public static Vector2 Closest(Vector2 p, Vector2 a, Vector2 b)
        {
            var ab = b - a;
            float t = ab.sqrMagnitude > 1e-6f ? Mathf.Clamp01(Vector2.Dot(p - a, ab) / ab.sqrMagnitude) : 0f;
            return a + ab * t;
        }

        /// <summary>
        /// GPS route into <paramref name="into"/>: from the player onto the nearest point of <paramref name="path"/>, along it
        /// to its end, then to <paramref name="goal"/>. No path (boss realm): a straight line.
        /// </summary>
        public static void Route(Vector2 from, IList<Vector2> path, Vector2 goal, List<Vector2> into)
        {
            into.Clear();
            into.Add(from);
            if (path == null || path.Count < 2)
            {
                into.Add(goal);
                return;
            }
            int next = 1;
            float best = float.MaxValue;
            var onPath = path[0];
            for (int i = 1; i < path.Count; i++)
            {
                var q = Closest(from, path[i - 1], path[i]);
                float d = (q - from).sqrMagnitude;
                if (d >= best) continue;
                best = d;
                next = i;
                onPath = q;
            }
            into.Add(onPath);
            for (int i = next; i < path.Count; i++) into.Add(path[i]);
            if ((into[into.Count - 1] - goal).sqrMagnitude > 0.25f) into.Add(goal);
        }
    }

    /// <summary>Fog of war: a coarse grid over the map; cells within RevealMetres of the player are seen for good.</summary>
    public class FogGrid
    {
        public const float Cell = 4f, RevealMetres = 20f;
        public readonly int W, H;
        public readonly Vector2 Min;
        private readonly bool[] _seen;

        public FogGrid(Vector2 min, Vector2 max)
        {
            Min = min;
            W = Mathf.Max(1, Mathf.CeilToInt((max.x - min.x) / Cell));
            H = Mathf.Max(1, Mathf.CeilToInt((max.y - min.y) / Cell));
            _seen = new bool[W * H];
        }

        public bool Seen(int x, int y) => x >= 0 && y >= 0 && x < W && y < H && _seen[y * W + x];

        /// <summary>Reveals every cell whose centre is within <paramref name="radius"/> of <paramref name="p"/>; true if any was new.</summary>
        public bool Reveal(Vector2 p, float radius = RevealMetres)
        {
            bool changed = false;
            int x0 = Mathf.Max(0, Mathf.FloorToInt((p.x - radius - Min.x) / Cell)), x1 = Mathf.Min(W - 1, Mathf.FloorToInt((p.x + radius - Min.x) / Cell));
            int y0 = Mathf.Max(0, Mathf.FloorToInt((p.y - radius - Min.y) / Cell)), y1 = Mathf.Min(H - 1, Mathf.FloorToInt((p.y + radius - Min.y) / Cell));
            for (int y = y0; y <= y1; y++)
            for (int x = x0; x <= x1; x++)
            {
                var centre = Min + new Vector2((x + 0.5f) * Cell, (y + 0.5f) * Cell);
                if (_seen[y * W + x] || (centre - p).sqrMagnitude > radius * radius) continue;
                _seen[y * W + x] = changed = true;
            }
            return changed;
        }

        /// <summary>Bit-packed, base64 (for SaveData.mapFog).</summary>
        public string Save()
        {
            var bytes = new byte[(_seen.Length + 7) / 8];
            for (int i = 0; i < _seen.Length; i++)
                if (_seen[i]) bytes[i >> 3] |= (byte)(1 << (i & 7));
            return Convert.ToBase64String(bytes);
        }

        /// <summary>Restores Save(); anything that does not fit this grid (another map size, garbage) is ignored.</summary>
        public void Load(string saved)
        {
            if (string.IsNullOrEmpty(saved)) return;
            byte[] bytes;
            try { bytes = Convert.FromBase64String(saved); }
            catch (FormatException) { return; }
            if (bytes.Length != (_seen.Length + 7) / 8) return;
            for (int i = 0; i < _seen.Length; i++) _seen[i] = (bytes[i >> 3] & (1 << (i & 7))) != 0;
        }
    }
}
