using System.Collections.Generic;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Data
{
    /// <summary>
    /// Points of interest in the dungeon hall, in hall space (origin = player start on the floor, +Z = the way they face).
    /// Read from DungeonHall_layout.json; every missing key keeps the default (matches the procedural hall).
    /// </summary>
    public class HallLayout
    {
        public Vector3 PlayerStart = Vector3.zero;
        public Vector3 Portal = new Vector3(0f, 0f, 4.5f);
        public List<Vector3> Lairs = new List<Vector3> { new Vector3(-8f, 0f, 14f), new Vector3(9f, 0f, 20f), new Vector3(0f, 0f, 28f) };
        public Vector3 BoundsMin = new Vector3(-12f, 0f, -4f);
        public Vector3 BoundsMax = new Vector3(12f, 6f, 32f);
        public Vector3? Throne;          // the far-end throne, when the art team's file has one
        public Vector3? Gate;            // set by AddCavern: the Gate stands at the cavern's far end
        public Vector3 HallMin, HallMax; // set by AddCavern: the hall's own bounds, before the cavern joined them (the map)

        // Optional, from the art team's file (0 / null = use the code defaults).
        public float PortalRingRadius;  // inner radius of a modelled portal ring; Portal.y is then the ring centre height
        public float PortalFloorY;      // top of the portal dais
        public Color? FogColor, Ambient;
        public float FogDensity;        // exponential-squared fog density
        public readonly List<HallLight> Lights = new List<HallLight>();

        public struct HallLight
        {
            public Vector3 Position;
            public Color Color;
            public float Range, Intensity;
        }

        public static HallLayout Parse(string json)
        {
            var l = new HallLayout();
            var root = MiniJson.Parse(json) as Dictionary<string, object>;
            if (root == null) return l;

            if (Find(root, out var start, "playerStart", "player_start", "start", "spawn")) l.PlayerStart = start;
            if (Find(root, out var portal, "portal", "portalPosition", "portal_position", "gate")) l.Portal = portal;
            if (Find(root, out var throne, "throne")) l.Throne = throne;
            var portalObj = MiniJson.Obj(root, "portal");
            l.PortalRingRadius = (float)MiniJson.Num(portalObj, "ringInnerRadius", 0);
            l.PortalFloorY = (float)MiniJson.Num(portalObj, "daisTopY", 0);

            var fog = MiniJson.Obj(root, "fog");
            if (TryColor(fog != null && fog.TryGetValue("color", out var fc) ? fc : null, out var fogColor)) l.FogColor = fogColor;
            l.FogDensity = (float)MiniJson.Num(fog, "density", 0);
            if (TryColor(root.TryGetValue("ambient", out var amb) ? amb : null, out var ambient)) l.Ambient = ambient;
            var lights = MiniJson.Arr(root, "lights");
            if (lights != null)
                foreach (var o in lights)
                    if (o is Dictionary<string, object> d && Find(d, out var lp, "position", "pos") &&
                        TryColor(d.TryGetValue("color", out var lc) ? lc : null, out var lcol))
                        l.Lights.Add(new HallLight
                        {
                            Position = lp, Color = lcol,
                            Range = (float)MiniJson.Num(d, "range", 5), Intensity = (float)MiniJson.Num(d, "intensity", 1)
                        });

            List<object> lairs = null;
            foreach (var k in new[] { "lairs", "lairCenters", "lair_centers", "lair_centres", "lairCentres" })
                if ((lairs = MiniJson.Arr(root, k)) != null) break;
            if (lairs != null)
            {
                var found = new List<Vector3>();
                foreach (var o in lairs)
                    if (TryVec(o, out var v)) found.Add(v);
                if (found.Count > 0) l.Lairs = found;
            }

            var b = MiniJson.Obj(root, "bounds");
            if (b != null)
            {
                if (Find(b, out var min, "min") && Find(b, out var max, "max"))
                {
                    l.BoundsMin = Vector3.Min(min, max);
                    l.BoundsMax = Vector3.Max(min, max);
                }
                else if (Find(b, out var size, "size"))
                {
                    var c = Find(b, out var center, "center", "centre") ? center : new Vector3(0f, size.y * 0.5f, size.z * 0.5f - 4f);
                    l.BoundsMin = c - size * 0.5f;
                    l.BoundsMax = c + size * 0.5f;
                }
            }
            return l;
        }

        private static bool Find(Dictionary<string, object> d, out Vector3 v, params string[] keys)
        {
            foreach (var k in keys)
                if (d.TryGetValue(k, out var o) && TryVec(o, out v)) return true;
            v = default;
            return false;
        }

        /// <summary>[x,y,z], {x,y,z} or an object with position / pos / center / centre.</summary>
        private static bool TryVec(object o, out Vector3 v)
        {
            if (MiniJson.Vec3(o, out var x, out var y, out var z))
            {
                v = new Vector3((float)x, (float)y, (float)z);
                return true;
            }
            if (o is Dictionary<string, object> d) return Find(d, out v, "position", "pos", "center", "centre", "location");
            v = default;
            return false;
        }

        private static bool TryColor(object o, out Color c)
        {
            c = default;
            if (!(o is List<object> l) || l.Count < 3 || !(l[0] is double r) || !(l[1] is double g) || !(l[2] is double b)) return false;
            c = new Color((float)r, (float)g, (float)b);
            return true;
        }

        /// <summary>
        /// Floor spot of the hall's Gate (and the boss's territory in its realm): the far end, in front of the throne dais,
        /// so the player walks past every lair first. The modelled ring near the start (Portal) stays empty.
        /// </summary>
        public Vector3 FarEnd => Gate ?? (Throne.HasValue
            ? new Vector3(Throne.Value.x, 0f, Throne.Value.z - 4.3f)
            : new Vector3((BoundsMin.x + BoundsMax.x) * 0.5f, 0f, BoundsMax.z - 6f));

        /// <summary>The big dungeon: the cavern's lairs join the hall's, the bounds grow to hold both, the Gate moves to its far end.</summary>
        public void AddCavern(CavernPlan plan)
        {
            Lairs.AddRange(plan.Lairs);
            HallMin = BoundsMin;
            HallMax = BoundsMax;
            BoundsMin = Vector3.Min(BoundsMin, plan.Min);
            BoundsMax = Vector3.Max(BoundsMax, plan.Max);
            Gate = plan.Gate;
        }

        /// <summary>Moves lairs closer than <paramref name="radius"/> to <paramref name="spot"/> aside and toward the start, so no monster camps on the Gate.</summary>
        public void ClearLairsAround(Vector3 spot, float radius)
        {
            for (int i = 0; i < Lairs.Count; i++)
            {
                var l = Lairs[i];
                if (new Vector2(l.x - spot.x, l.z - spot.z).sqrMagnitude >= radius * radius) continue;
                var moved = new Vector3(spot.x + (l.x <= spot.x ? -4.5f : 4.5f), l.y, spot.z - 4.5f);
                Lairs[i] = Clamp(moved, 2f);
            }
        }

        /// <summary>Clamps a hall-space point inside the bounds, <paramref name="margin"/> metres from the walls.</summary>
        public Vector3 Clamp(Vector3 p, float margin) => new Vector3(
            Mathf.Clamp(p.x, BoundsMin.x + margin, BoundsMax.x - margin), p.y,
            Mathf.Clamp(p.z, BoundsMin.z + margin, BoundsMax.z - margin));
    }
}
