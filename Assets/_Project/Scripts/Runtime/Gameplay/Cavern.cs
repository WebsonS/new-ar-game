using System.Collections.Generic;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The cavern behind the hall's far wall, built from a CavernPlan under the hall (so DungeonHall.Slide collides with it).
    /// Mobile budget: a handful of shared procedural meshes (rocks, rock spires, crystal clusters, ~80 tris each), statically
    /// batched per 40 m cell; cells switch on and off by distance to the viewer (CullRules); colliders live in one always-on
    /// root so a sleeping cell never lets anything walk through it. No lights of its own: emissive crystals + fog.
    /// </summary>
    public class Cavern : MonoBehaviour
    {
        /// <summary>Whose distance switches cells (the camera).</summary>
        public Transform Viewer;
        /// <summary>The plan it was built from (the map paints it).</summary>
        public CavernPlan Plan { get; private set; }

        private GameObject[] _cells;
        private Vector3[] _centres; // hall space
        private readonly List<Object> _owned = new List<Object>();
        private float _nextCull;

        public static Cavern Build(Transform hall, CavernPlan plan, Material floor, Material rock, Material glow)
        {
            var go = new GameObject("Cavern");
            go.transform.SetParent(hall, false);
            var c = go.AddComponent<Cavern>();
            c.Plan = plan;
            var solid = new GameObject("Colliders").transform;
            solid.SetParent(go.transform, false);

            int nx = Mathf.CeilToInt(CavernPlan.Width / CullRules.CellSize), nz = Mathf.CeilToInt(CavernPlan.Length / CullRules.CellSize);
            c._cells = new GameObject[nx * nz];
            c._centres = new Vector3[nx * nz];
            for (int z = 0; z < nz; z++)
            for (int x = 0; x < nx; x++)
            {
                var cell = new GameObject($"Cell_{x}_{z}");
                cell.transform.SetParent(go.transform, false);
                var min = plan.Min + new Vector3(x * CullRules.CellSize, 0f, z * CullRules.CellSize);
                var max = Vector3.Min(min + new Vector3(CullRules.CellSize, 0f, CullRules.CellSize), plan.Max);
                c.Add(cell.transform, "Floor", c.Own(Quad(min, max)), floor, Vector3.zero, Quaternion.identity, Vector3.one);
                c._cells[z * nx + x] = cell;
                c._centres[z * nx + x] = (min + max) * 0.5f;
            }

            var rocks = new[] { c.Own(Rock(11)), c.Own(Rock(23)), c.Own(Rock(37)) };
            var spire = c.Own(Spire(5));
            var crystal = c.Own(Crystals(9));
            int i = 0;
            foreach (var p in plan.Pieces)
            {
                var (cx, cz) = CullRules.CellOf(p.Position, plan.Min);
                var cell = c._cells[Mathf.Clamp(cz, 0, nz - 1) * nx + Mathf.Clamp(cx, 0, nx - 1)].transform;
                var mesh = p.Kind == CavernPlan.Kind.Rock ? rocks[i++ % rocks.Length] : p.Kind == CavernPlan.Kind.Pillar ? spire : crystal;
                var mat = p.Kind == CavernPlan.Kind.Crystal ? glow : rock;
                float sink = p.Kind == CavernPlan.Kind.Rock ? -0.25f * p.Height : 0f; // rocks sit half buried
                c.Add(cell, p.Kind.ToString(), mesh, mat, p.Position + new Vector3(0f, sink, 0f), Quaternion.Euler(0f, p.Yaw, 0f),
                    new Vector3(p.Radius, p.Height, p.Radius));
                if (!p.Solid) continue;
                var col = new GameObject("Col").AddComponent<CapsuleCollider>();
                col.transform.SetParent(solid, false);
                col.transform.localPosition = p.Position + Vector3.up * 2f;
                col.radius = p.Radius * 0.8f;
                col.height = Mathf.Max(4f, p.Radius * 2f);
            }

            // The doorway: rock jambs and a lintel hide the cut edges of the hall's far wall; a floor patch replaces the
            // throne dais that stood in front of it.
            var door = plan.Door;
            float jamb = CavernPlan.DoorWidth * 0.5f + 0.6f;
            foreach (var s in new[] { -1f, 1f })
            {
                c.Add(go.transform, "DoorJamb", spire, rock, door + new Vector3(s * jamb, 0f, 0.6f), Quaternion.Euler(0f, s * 30f, 0f), new Vector3(1.3f, 11f, 1.3f));
                AddBox(solid, door + new Vector3(s * jamb, 2f, 0.6f), new Vector3(1.6f, 4f, 1.6f));
                // what is left of the far wall, now that its own collider is off
                float inner = CavernPlan.DoorWidth * 0.5f, outer = 13.5f;
                AddBox(solid, door + new Vector3(s * (inner + outer) * 0.5f, 4f, 0.5f), new Vector3(outer - inner, 8f, 1f));
            }
            c.Add(go.transform, "DoorLintel", rocks[0], rock, door + new Vector3(0f, CavernPlan.DoorHeight + 0.1f, 1.2f), Quaternion.identity,
                new Vector3(CavernPlan.DoorWidth * 0.65f, 3f, 2f));
            c.Add(go.transform, "Doorstep", c.Own(Quad(door + new Vector3(-4.3f, -0.004f, -4.4f), door + new Vector3(4.3f, -0.004f, 0f))), floor,
                Vector3.zero, Quaternion.identity, Vector3.one);

            // the outer wall, solid all round (the back edge leaves the hall itself out)
            var size = plan.Max - plan.Min;
            var mid = (plan.Min + plan.Max) * 0.5f;
            AddBox(solid, new Vector3(mid.x, 4f, plan.Max.z + 1f), new Vector3(size.x + 4f, 8f, 2f));
            AddBox(solid, new Vector3(plan.Min.x - 1f, 4f, mid.z), new Vector3(2f, 8f, size.z + 4f));
            AddBox(solid, new Vector3(plan.Max.x + 1f, 4f, mid.z), new Vector3(2f, 8f, size.z + 4f));
            float back = (size.x * 0.5f - 13.5f);
            foreach (var s in new[] { -1f, 1f })
                AddBox(solid, new Vector3(s * (13.5f + back * 0.5f), 4f, plan.Min.z - 0.5f), new Vector3(back, 8f, 1f));

            foreach (var cell in c._cells) StaticBatchingUtility.Combine(cell);
            return c;
        }

        private Mesh Own(Mesh m)
        {
            _owned.Add(m);
            return m;
        }

        private void Add(Transform parent, string name, Mesh mesh, Material mat, Vector3 pos, Quaternion rot, Vector3 scale)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localRotation = rot;
            go.transform.localScale = scale;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.receiveShadows = false;
        }

        private static void AddBox(Transform parent, Vector3 centre, Vector3 size)
        {
            var b = new GameObject("Wall").AddComponent<BoxCollider>();
            b.transform.SetParent(parent, false);
            b.transform.localPosition = centre;
            b.size = size;
        }

        private void Update()
        {
            if (!Viewer || Time.unscaledTime < _nextCull) return;
            _nextCull = Time.unscaledTime + 0.25f;
            var v = transform.InverseTransformPoint(Viewer.position);
            for (int i = 0; i < _cells.Length; i++)
            {
                bool on = _cells[i].activeSelf;
                bool want = CullRules.CellActive(CavernPlan.Flat(_centres[i] - v), on);
                if (want != on) _cells[i].SetActive(want);
            }
        }

        private void OnDestroy()
        {
            foreach (var o in _owned)
                if (o) Destroy(o);
        }

        // ---------------- meshes (unit size: radius 1, height 1; scaled per piece) ----------------

        /// <summary>Floor quad between two corners (y of <paramref name="a"/>), UVs tiled every 4 m.</summary>
        private static Mesh Quad(Vector3 a, Vector3 b)
        {
            var m = new Mesh { name = "CavernFloor" };
            m.vertices = new[] { new Vector3(a.x, a.y, a.z), new Vector3(a.x, a.y, b.z), new Vector3(b.x, a.y, b.z), new Vector3(b.x, a.y, a.z) };
            m.uv = new[] { new Vector2(a.x, a.z) / 4f, new Vector2(a.x, b.z) / 4f, new Vector2(b.x, b.z) / 4f, new Vector2(b.x, a.z) / 4f };
            m.triangles = new[] { 0, 1, 2, 0, 2, 3 };
            return Finish(m);
        }

        /// <summary>A lumpy boulder: an icosphere (80 tris) pushed in and out at random, flat bottom at y = 0, top at y = 1.</summary>
        private static Mesh Rock(int seed)
        {
            var rng = new System.Random(seed);
            float t = (1f + Mathf.Sqrt(5f)) * 0.5f;
            var v = new List<Vector3>
            {
                new Vector3(-1, t, 0), new Vector3(1, t, 0), new Vector3(-1, -t, 0), new Vector3(1, -t, 0),
                new Vector3(0, -1, t), new Vector3(0, 1, t), new Vector3(0, -1, -t), new Vector3(0, 1, -t),
                new Vector3(t, 0, -1), new Vector3(t, 0, 1), new Vector3(-t, 0, -1), new Vector3(-t, 0, 1)
            };
            int[] f =
            {
                0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8,
                3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1
            };
            var tris = new List<int>();
            var mid = new Dictionary<long, int>();
            int Mid(int a, int b)
            {
                long key = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                if (mid.TryGetValue(key, out int i)) return i;
                v.Add((v[a] + v[b]) * 0.5f);
                return mid[key] = v.Count - 1;
            }
            for (int k = 0; k < f.Length; k += 3)
            {
                int a = f[k], b = f[k + 1], c = f[k + 2], ab = Mid(a, b), bc = Mid(b, c), ca = Mid(c, a);
                tris.AddRange(new[] { a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca });
            }
            var verts = new Vector3[v.Count];
            var uv = new Vector2[v.Count];
            for (int i = 0; i < v.Count; i++)
            {
                var n = v[i].normalized * (0.8f + 0.35f * (float)rng.NextDouble());
                verts[i] = new Vector3(n.x, 0.35f + n.y * (n.y >= 0f ? 0.6f : 0.3f), n.z); // squat: bottom near y = 0, top near 1
                uv[i] = new Vector2(n.x + n.z, n.y) * 1.5f;
            }
            var m = new Mesh { name = "CavernRock", vertices = verts, uv = uv, triangles = tris.ToArray() };
            return Finish(m);
        }

        /// <summary>A rough rock spire: 8 sides, 3 tapering rings, base radius 1 at y = 0, a blunt tip at y = 1 (≈56 tris).</summary>
        private static Mesh Spire(int seed)
        {
            var rng = new System.Random(seed);
            const int sides = 8;
            float[] ringY = { 0f, 0.45f, 0.8f }, ringR = { 1f, 0.7f, 0.4f };
            var verts = new List<Vector3>();
            var uv = new List<Vector2>();
            for (int r = 0; r < ringY.Length; r++)
            for (int s = 0; s <= sides; s++)
            {
                float a = s % sides / (float)sides * Mathf.PI * 2f;
                float k = ringR[r] * (0.85f + 0.3f * (float)rng.NextDouble());
                verts.Add(new Vector3(Mathf.Cos(a) * k, ringY[r], Mathf.Sin(a) * k));
                uv.Add(new Vector2(s / (float)sides * 3f, ringY[r] * 4f));
            }
            verts.Add(new Vector3(0f, 1f, 0f));
            uv.Add(new Vector2(1.5f, 4f));
            int tip = verts.Count - 1, row = sides + 1;
            var tris = new List<int>();
            for (int r = 0; r < ringY.Length - 1; r++)
            for (int s = 0; s < sides; s++)
            {
                int a = r * row + s, b = a + 1, c = a + row, d = c + 1;
                tris.AddRange(new[] { a, c, b, b, c, d });
            }
            for (int s = 0; s < sides; s++)
            {
                int a = (ringY.Length - 1) * row + s;
                tris.AddRange(new[] { a, tip, a + 1 });
            }
            var m = new Mesh { name = "CavernSpire", vertices = verts.ToArray(), uv = uv.ToArray(), triangles = tris.ToArray() };
            return Finish(m);
        }

        /// <summary>Five leaning hexagonal crystal spikes from one base (≈90 tris), radius ~1, height ~1.</summary>
        private static Mesh Crystals(int seed)
        {
            var rng = new System.Random(seed);
            var verts = new List<Vector3>();
            var tris = new List<int>();
            for (int k = 0; k < 5; k++)
            {
                float yaw = k * 72f + (float)rng.NextDouble() * 30f, lean = k == 0 ? 0f : 18f + (float)rng.NextDouble() * 22f;
                var rot = Quaternion.Euler(0f, yaw, 0f) * Quaternion.Euler(lean, 0f, 0f);
                var at = k == 0 ? Vector3.zero : Quaternion.Euler(0f, yaw, 0f) * Vector3.forward * 0.35f;
                float h = k == 0 ? 1f : 0.5f + 0.35f * (float)rng.NextDouble(), w = k == 0 ? 0.28f : 0.18f;
                int b = verts.Count;
                for (int s = 0; s < 6; s++)
                {
                    float a = s / 6f * Mathf.PI * 2f;
                    verts.Add(at + rot * new Vector3(Mathf.Cos(a) * w, 0f, Mathf.Sin(a) * w));
                    verts.Add(at + rot * new Vector3(Mathf.Cos(a) * w, h * 0.75f, Mathf.Sin(a) * w));
                }
                verts.Add(at + rot * new Vector3(0f, h, 0f));
                int tip = verts.Count - 1;
                for (int s = 0; s < 6; s++)
                {
                    int lo = b + s * 2, hi = lo + 1, lo2 = b + (s + 1) % 6 * 2, hi2 = lo2 + 1;
                    tris.AddRange(new[] { lo, hi, lo2, lo2, hi, hi2, hi, tip, hi2 });
                }
            }
            var m = new Mesh { name = "CavernCrystals", vertices = verts.ToArray(), triangles = tris.ToArray(), uv = new Vector2[verts.Count] };
            return Finish(m);
        }

        private static Mesh Finish(Mesh m)
        {
            m.RecalculateNormals();
            m.RecalculateTangents();
            m.RecalculateBounds();
            return m;
        }
    }
}
