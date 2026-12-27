using System;
using System.Collections.Generic;
using UnityEngine;

namespace MonarkX.Logic
{
    /// <summary>
    /// Seeded plan of the cavern behind the hall's far wall, in hall space (metres, origin = player start, +Z = into the
    /// dungeon). A winding path runs from the doorway to the Gate at the far end; lairs sit in pockets beside it, each joined
    /// to the path by a clear spur; rock fields shaped by noise make ridges and dead ends everywhere else; a ring of tall
    /// rocks closes it in. Same seed → same cavern. (docs/01_GDD.md §3.5)
    /// </summary>
    public class CavernPlan
    {
        public enum Kind { Rock, Pillar, Crystal }

        public struct Piece
        {
            public Vector3 Position; // on the floor
            public Kind Kind;
            public float Radius, Height, Yaw;
            public bool Solid;       // has a collider
        }

        public const float Width = 177f, Length = 262f;  // half of 250×370 (owner, 2026-12-27)
        public const float DoorWidth = 8f, DoorHeight = 6f;
        public const float PathHalfWidth = 5f, SpurHalfWidth = 3f, PocketRadius = 7f, GateClear = 26f, DoorClear = 14f;
        public const int DefaultSeed = 1207, DefaultLairs = 14;

        public Vector3 Min, Max;  // floor rectangle (y = 0)
        public Vector3 Door;      // middle of the doorway, on the hall's far wall line
        public Vector3 Gate;      // floor spot of the Gate
        public readonly List<Vector3> Path = new List<Vector3>();
        public readonly List<Vector3> Lairs = new List<Vector3>();
        public readonly List<(Vector3 a, Vector3 b)> Spurs = new List<(Vector3, Vector3)>(); // lair → path
        public readonly List<Piece> Pieces = new List<Piece>();

        public static CavernPlan Generate(float doorZ, int seed = DefaultSeed, int lairCount = DefaultLairs)
        {
            var p = new CavernPlan();
            var rng = new System.Random(seed);
            float R(float a, float b) => a + (float)rng.NextDouble() * (b - a);

            p.Door = new Vector3(0f, 0f, doorZ);
            p.Min = new Vector3(-Width * 0.5f, 0f, doorZ);
            p.Max = new Vector3(Width * 0.5f, 0f, doorZ + Length);
            p.Gate = new Vector3(R(-40f, 40f), 0f, p.Max.z - 24f);

            // the path: out of the door, swinging side to side, straight onto the Gate for its last 30 m
            p.Path.Add(p.Door);
            p.Path.Add(p.Door + new Vector3(0f, 0f, 12f));
            const int bends = 7;
            float side = rng.NextDouble() < 0.5 ? -1f : 1f;
            float z0 = doorZ + 12f, z1 = p.Gate.z - 30f;
            for (int i = 1; i <= bends; i++, side = -side)
                p.Path.Add(new Vector3(side * R(0.12f, 0.36f) * Width, 0f, Mathf.Lerp(z0, z1, i / (bends + 1f))));
            p.Path.Add(new Vector3(p.Gate.x, 0f, z1));
            p.Path.Add(p.Gate);

            // lairs in pockets beside the path, alternating sides, never near the door or the Gate
            for (int i = 0; i < lairCount; i++)
            {
                var at = PointAlong(p.Path, 0.06f + 0.82f * (i + 0.5f) / lairCount, out var tangent);
                var normal = new Vector3(tangent.z, 0f, -tangent.x) * (i % 2 == 0 ? 1f : -1f);
                // where the path bends, pockets from two stretches can meet: take the first spot with room, else the roomiest
                Vector3 lair = default;
                float room = -1f;
                for (int k = 0; k < 24 && room < 2f * PocketRadius; k++)
                {
                    var spot = p.Clamp(at + normal * (k % 2 == 0 ? 1f : -1f) * R(10f, 20f), 10f);
                    float nearest = float.MaxValue;
                    foreach (var other in p.Lairs) nearest = Mathf.Min(nearest, Flat(other - spot));
                    if (nearest <= room) continue;
                    room = nearest;
                    lair = spot;
                }
                p.Lairs.Add(lair);
                p.Spurs.Add((lair, at));
            }

            // rock fields: jittered grid kept where the noise is high (ridges and clumps), off every corridor
            float ox = R(0f, 1000f), oz = R(0f, 1000f);
            const float step = 8f;
            for (float z = p.Min.z + 4f; z < p.Max.z - 4f; z += step)
            for (float x = p.Min.x + 4f; x < p.Max.x - 4f; x += step)
            {
                var c = new Vector3(x + R(-3f, 3f), 0f, z + R(-3f, 3f));
                float n = Mathf.PerlinNoise((c.x + ox) / 55f, (c.z + oz) / 28f);
                bool crystal = rng.NextDouble() < 0.08;
                if (n < 0.47f && !crystal) continue;
                var piece = crystal
                    ? new Piece { Kind = Kind.Crystal, Radius = R(0.8f, 2f) }
                    : n > 0.68f
                        ? new Piece { Kind = Kind.Pillar, Radius = R(1.5f, 3f), Height = R(9f, 20f) }
                        : new Piece { Kind = Kind.Rock, Radius = R(2f, 4.5f) };
                piece.Position = c;
                piece.Yaw = R(0f, 360f);
                if (piece.Kind == Kind.Rock) piece.Height = piece.Radius * R(0.5f, 1.2f);
                if (piece.Kind == Kind.Crystal) piece.Height = piece.Radius * R(1.2f, 2f);
                piece.Solid = piece.Radius >= 1.2f;
                if (p.Blocks(piece.Position, piece.Radius)) continue;
                p.Pieces.Add(piece);
            }

            // glowing landmarks: two crystals at the rim of every pocket, small ones along the path every ~25 m
            foreach (var lair in p.Lairs)
                for (int k = 0; k < 2; k++)
                {
                    var at = lair + Quaternion.Euler(0f, R(0f, 360f), 0f) * Vector3.forward * (PocketRadius - 1f);
                    p.Pieces.Add(new Piece { Position = at, Kind = Kind.Crystal, Radius = R(0.6f, 1f), Height = R(1.2f, 2f), Yaw = R(0f, 360f) });
                }
            float total = PathLength(p.Path);
            for (float d = 20f; d < total - 20f; d += 25f)
            {
                var at = PointAlong(p.Path, d / total, out var tangent);
                var normal = new Vector3(tangent.z, 0f, -tangent.x);
                p.Pieces.Add(new Piece
                {
                    Position = at + normal * (PathHalfWidth - 0.5f) * (rng.NextDouble() < 0.5 ? -1f : 1f),
                    Kind = Kind.Crystal, Radius = 0.4f, Height = R(0.7f, 1.1f), Yaw = R(0f, 360f)
                });
            }

            // the wall: overlapping tall rocks along the edge (the back edge leaves the hall and its doorway free)
            const float wallStep = 6f;
            for (float x = p.Min.x; x <= p.Max.x; x += wallStep)
            {
                p.AddWallRock(new Vector3(x, 0f, p.Max.z), R);
                if (Mathf.Abs(x) >= DoorWidth * 0.5f + 6f) p.AddWallRock(new Vector3(x, 0f, p.Min.z), R, true);
            }
            for (float z = p.Min.z; z <= p.Max.z; z += wallStep)
            {
                p.AddWallRock(new Vector3(p.Min.x, 0f, z), R);
                p.AddWallRock(new Vector3(p.Max.x, 0f, z), R);
            }
            return p;
        }

        /// <param name="inward">Back edge: the whole rock stands in the cavern, so none of it pokes through the hall's far wall.</param>
        private void AddWallRock(Vector3 at, Func<float, float, float> r, bool inward = false)
        {
            float radius = r(3f, 5f);
            if (inward) at.z += radius + 1f;
            Pieces.Add(new Piece { Position = at, Kind = Kind.Pillar, Radius = radius, Height = r(12f, 24f), Yaw = r(0f, 360f), Solid = true });
        }

        /// <summary>True if a body of <paramref name="radius"/> at <paramref name="p"/> would stand in the path, a spur, a pocket, the door or the Gate's clearing.</summary>
        public bool Blocks(Vector3 p, float radius)
        {
            if (Flat(p - Gate) < GateClear + radius || Flat(p - Door) < DoorClear + radius) return true;
            for (int i = 1; i < Path.Count; i++)
                if (SegmentDistance(p, Path[i - 1], Path[i]) < PathHalfWidth + radius) return true;
            foreach (var (a, b) in Spurs)
                if (SegmentDistance(p, a, b) < SpurHalfWidth + radius) return true;
            foreach (var l in Lairs)
                if (Flat(p - l) < PocketRadius + radius) return true;
            return false;
        }

        public bool Contains(Vector3 p, float margin = 0f) =>
            p.x >= Min.x + margin && p.x <= Max.x - margin && p.z >= Min.z + margin && p.z <= Max.z - margin;

        public Vector3 Clamp(Vector3 p, float margin) =>
            new Vector3(Mathf.Clamp(p.x, Min.x + margin, Max.x - margin), p.y, Mathf.Clamp(p.z, Min.z + margin, Max.z - margin));

        public static float Flat(Vector3 v) => Mathf.Sqrt(v.x * v.x + v.z * v.z);

        /// <summary>Flat distance from <paramref name="p"/> to the segment a–b.</summary>
        public static float SegmentDistance(Vector3 p, Vector3 a, Vector3 b)
        {
            var ab = new Vector2(b.x - a.x, b.z - a.z);
            var ap = new Vector2(p.x - a.x, p.z - a.z);
            float t = ab.sqrMagnitude > 1e-6f ? Mathf.Clamp01(Vector2.Dot(ap, ab) / ab.sqrMagnitude) : 0f;
            return (ap - ab * t).magnitude;
        }

        public static float PathLength(List<Vector3> line)
        {
            float d = 0f;
            for (int i = 1; i < line.Count; i++) d += Flat(line[i] - line[i - 1]);
            return d;
        }

        /// <summary>The point at fraction <paramref name="t"/> (0..1) of the polyline's length, and the flat direction there.</summary>
        public static Vector3 PointAlong(List<Vector3> line, float t, out Vector3 tangent)
        {
            float want = Mathf.Clamp01(t) * PathLength(line);
            tangent = Vector3.forward;
            for (int i = 1; i < line.Count; i++)
            {
                var seg = line[i] - line[i - 1];
                seg.y = 0f;
                float len = seg.magnitude;
                if (len < 1e-4f) continue;
                tangent = seg / len;
                if (want <= len) return line[i - 1] + tangent * want;
                want -= len;
            }
            return line[line.Count - 1];
        }
    }

    /// <summary>What is switched on around the player in the big dungeon (mobile budget).</summary>
    public static class CullRules
    {
        public const float CellSize = 40f;
        public const float CellOn = 88f, CellOff = 96f;      // cell centre distance: far clip 90 m behind fog + half a cell diagonal
        public const float MonsterOn = 45f, MonsterOff = 50f; // farther monsters sleep (no Update, renderers off)

        /// <summary>Hysteresis: switches on inside <paramref name="on"/>, off beyond <paramref name="off"/>, else keeps its state.</summary>
        public static bool Active(float distance, bool wasActive, float on, float off) =>
            wasActive ? distance <= off : distance <= on;

        public static bool CellActive(float distance, bool wasActive) => Active(distance, wasActive, CellOn, CellOff);
        public static bool MonsterActive(float distance, bool wasActive) => Active(distance, wasActive, MonsterOn, MonsterOff);

        /// <summary>Cell column/row of a point, counted from <paramref name="min"/>.</summary>
        public static (int x, int z) CellOf(Vector3 p, Vector3 min) =>
            (Mathf.FloorToInt((p.x - min.x) / CellSize), Mathf.FloorToInt((p.z - min.z) / CellSize));
    }

    /// <summary>
    /// Never oblivious to who is attacking: when an attack starts (or lands) more than TurnFrom degrees off the view, the
    /// camera swings to the attacker over TurnSeconds, unless the player is dragging the look control right now.
    /// </summary>
    public static class FaceRules
    {
        public const float TurnFrom = 30f, TurnSeconds = 0.25f, PitchShare = 0.5f, DragGrace = 0.2f;

        /// <summary>Signed degrees (−180, 180] to add to <paramref name="yaw"/> to look along the flat direction (dx, dz). Yaw 0 = +Z, 90 = +X.</summary>
        public static float YawDelta(float yaw, float dx, float dz)
        {
            float want = (float)(Math.Atan2(dx, dz) * 180.0 / Math.PI);
            float d = (want - yaw) % 360f;
            if (d > 180f) d -= 360f;
            else if (d <= -180f) d += 360f;
            return d;
        }

        public static bool ShouldTurn(float yawDelta, bool dragging) => !dragging && Math.Abs(yawDelta) > TurnFrom;

        /// <summary>Camera pitch (positive = down) that looks from eye height at a point <paramref name="flat"/> metres away.</summary>
        public static float PitchTo(float eyeY, float targetY, float flat) =>
            Math.Max(-LookMath.MaxPitch, Math.Min(LookMath.MaxPitch, (float)(Math.Atan2(eyeY - targetY, Math.Max(0.1f, flat)) * 180.0 / Math.PI)));

        /// <summary>Smooth 0→1 progress of the swing after <paramref name="seconds"/>.</summary>
        public static float Progress(float seconds)
        {
            float t = Math.Max(0f, Math.Min(1f, seconds / TurnSeconds));
            return t * t * (3f - 2f * t);
        }
    }
}
