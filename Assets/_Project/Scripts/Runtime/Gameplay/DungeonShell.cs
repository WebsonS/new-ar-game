using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Procedural fallback arena (used when Art/Arena/Arena.fbx is not imported): a closed obsidian chamber with an
    /// opaque floor, walls all round at 2.7 m (clear radius 2.2 m), a low ceiling, glowing rune circles and crystal
    /// veins, and a sealed archway at -Z where the player came in. Nothing of the real room shows through.
    /// </summary>
    public static class DungeonShell
    {
        public const float WallRadius = 2.7f;
        public const float Height = 3.2f;
        private const int Segments = 24;

        public static void Build(Transform parent, Material stone, Material glow)
        {
            var rng = new System.Random(1234);
            float R(float a, float b) => a + (float)rng.NextDouble() * (b - a);

            // Floor: one opaque slab, plus rune rings marking the fighting circle.
            var floor = Block(parent, stone, new Vector3(0f, -0.05f, 0f), Vector3.one, PrimitiveType.Cylinder);
            floor.localScale = new Vector3(WallRadius * 2f + 0.6f, 0.05f, WallRadius * 2f + 0.6f);
            Rune(parent, glow, 2.05f, 2.1f, 0);
            Rune(parent, glow, 1.25f, 1.28f, 3);
            Rune(parent, glow, 0.35f, 0.38f, 5);

            for (int i = 0; i < Segments; i++)
            {
                float ang = (i + 0.5f) * Mathf.PI * 2f / Segments;
                var dir = new Vector3(Mathf.Sin(ang), 0f, Mathf.Cos(ang));
                bool entrance = Mathf.Abs(Mathf.DeltaAngle(ang * Mathf.Rad2Deg, 180f)) < 360f / Segments;
                var w = Block(parent, stone, dir * (WallRadius + 0.2f) + Vector3.up * Height * 0.5f,
                    new Vector3(2f * Mathf.PI * (WallRadius + 0.2f) / Segments + 0.12f, Height, 0.4f));
                w.localRotation = Quaternion.LookRotation(-dir);

                if (entrance)
                {
                    // Sealed archway: a recessed glowing slab between two tall pillars.
                    var seal = Block(parent, glow, dir * (WallRadius - 0.02f) + Vector3.up * 1.15f, new Vector3(1.1f, 2.3f, 0.04f));
                    seal.localRotation = Quaternion.LookRotation(-dir);
                    continue;
                }
                if (i % 3 == 0)
                {
                    var p = Block(parent, stone, dir * (WallRadius - 0.1f) + Vector3.up * Height * 0.5f,
                        new Vector3(R(0.45f, 0.6f), Height, R(0.45f, 0.6f)));
                    p.localRotation = Quaternion.LookRotation(-dir) * Quaternion.Euler(0f, 45f, 0f);
                }
                if (i % 2 == 1)
                {
                    var v = Block(parent, glow, dir * (WallRadius - 0.01f) + Vector3.up * R(0.5f, 2.4f),
                        new Vector3(R(0.03f, 0.06f), R(0.5f, 1.3f), 0.03f));
                    v.localRotation = Quaternion.LookRotation(-dir) * Quaternion.Euler(0f, 0f, R(-35f, 35f));
                }
                var rubble = Block(parent, stone, dir * (WallRadius - 0.35f) + Vector3.up * 0.1f, Vector3.one * R(0.12f, 0.3f));
                rubble.localRotation = Quaternion.Euler(R(0, 90), R(0, 90), R(0, 90));
            }
            // Pillars either side of the entrance.
            foreach (var side in new[] { -1f, 1f })
            {
                var pos = new Vector3(side * 0.75f, Height * 0.5f, -(WallRadius - 0.15f));
                Block(parent, stone, pos, new Vector3(0.45f, Height, 0.45f));
            }

            var ceil = Block(parent, stone, Vector3.up * (Height + 0.05f), Vector3.one, PrimitiveType.Cylinder);
            ceil.localScale = new Vector3(WallRadius * 2f + 1f, 0.05f, WallRadius * 2f + 1f);
            for (int i = 0; i < 12; i++)
            {
                var pos = new Vector3(R(-2.2f, 2.2f), Height - 0.3f, R(-2.2f, 2.2f));
                var s = Block(parent, stone, pos, new Vector3(0.12f, R(0.3f, 0.7f), 0.12f));
                s.localRotation = Quaternion.Euler(R(-10, 10), R(0, 90), R(-10, 10));
            }
        }

        internal static void Rune(Transform parent, Material glow, float inner, float outer, int seed, Vector3 center = default)
        {
            var go = new GameObject("Rune");
            go.transform.SetParent(parent, false);
            go.transform.localPosition = center + new Vector3(0f, 0.01f, 0f);
            go.transform.localRotation = Quaternion.Euler(90f, 0f, 0f); // ring meshes are built in XY
            go.AddComponent<MeshFilter>().sharedMesh = ProceduralMeshes.Ring(inner, outer, 72, 0.02f, seed);
            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = glow;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        /// <summary>A primitive block. <paramref name="solid"/> keeps its collider (the hall's walls and pillars block movement).</summary>
        internal static Transform Block(Transform parent, Material mat, Vector3 localPos, Vector3 scale,
            PrimitiveType type = PrimitiveType.Cube, bool solid = false)
        {
            var go = GameObject.CreatePrimitive(type);
            if (!solid) Object.Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localScale = scale;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go.transform;
        }
    }
}
