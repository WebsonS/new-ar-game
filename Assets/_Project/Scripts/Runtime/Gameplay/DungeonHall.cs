using System.Collections.Generic;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The sealed dungeon hall the player wakes up in. Origin = where the player stands, on the floor, +Z = the way
    /// they face. Uses the imported DungeonHall prefab (COL_* children are its colliders) and its layout JSON, else a
    /// procedural hall with the same layout. Opaque floor, walls and ceiling: nothing of the real room shows.
    /// Movement inside it (player and monsters) goes through Slide, which collides with the hall's own colliders.
    /// </summary>
    public class DungeonHall : MonoBehaviour
    {
        private const float StandHeight = 0.35f; // capsule bottom above the floor, so floor colliders never block
        private const float Skin = 0.02f;
        private static readonly RaycastHit[] Hits = new RaycastHit[24];

        private const float CavernFog = 0.032f; // exp² fog: gone by ~60 m, so the 90 m far clip and cell pop-in never show
        private Material _stone, _glow, _crystal;
        private bool _openFarWall;
        private readonly List<Mesh> _cutMeshes = new List<Mesh>();
        private readonly System.Collections.Generic.List<Material> _tinted = new System.Collections.Generic.List<Material>();
        private Color? _tint;

        public HallLayout Layout { get; private set; }
        public Transform MonsterRoot { get; private set; }
        /// <summary>The cavern beyond the far wall (the player's hall only).</summary>
        public Cavern Cavern { get; private set; }
        public readonly AggroToken Aggro = new AggroToken();
        public float FloorY => transform.position.y;

        public Vector3 ToWorld(Vector3 local)
        {
            var p = transform.TransformPoint(local);
            p.y = FloorY;
            return p;
        }

        /// <param name="realmTint">Set for a boss realm: the same hall model, its cracks, lights and fog in the Gate's colour.</param>
        /// <param name="cavern">The player's hall: its far wall opens onto the big cavern (CavernPlan), where the Gate stands.</param>
        public static DungeonHall Create(Vector3 floorPos, Vector3 facing, ArtLibrary art, MaterialLibrary mats, Color? realmTint = null,
            bool cavern = false)
        {
            facing.y = 0f;
            if (facing.sqrMagnitude < 0.0001f) facing = Vector3.forward;
            var go = new GameObject("DungeonHall");
            go.transform.SetPositionAndRotation(floorPos, Quaternion.LookRotation(facing.normalized, Vector3.up));
            var hall = go.AddComponent<DungeonHall>();
            if (realmTint.HasValue) go.name = "BossRealm";
            hall._tint = realmTint;
            hall.Layout = art && art.dungeonHallLayout ? HallLayout.Parse(art.dungeonHallLayout.text) : new HallLayout();
            hall.Layout.ClearLairsAround(hall.Layout.FarEnd, 4f); // the Gate (and the boss's territory) sits at the far end
            hall._openFarWall = cavern;

            Material floor = null, rock = null;
            if (art && art.dungeonHallPrefab)
            {
                var inst = Instantiate(art.dungeonHallPrefab, go.transform, false);
                SetupColliders(inst);
                hall.CutModel(inst);
                foreach (var r in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    if (!floor && r.name.Contains("FloorA")) floor = r.sharedMaterial;
                    if (!rock && r.name.Contains("WallsSide")) rock = r.sharedMaterial;
                }
            }
            else hall.BuildProcedural(mats);

            hall.MonsterRoot = new GameObject("Monsters").transform;
            hall.MonsterRoot.SetParent(go.transform, false);
            hall.AddLights(); // before the cavern's lairs join the layout: the procedural hall lights each of its lairs
            if (cavern) hall.BuildCavern(floor, rock, mats);
            if (realmTint.HasValue) hall.Retint(realmTint.Value);
            DungeonAtmosphere.Push();
            hall.ApplyAtmosphere();
            return hall;
        }

        /// <summary>
        /// The hall model still has the stone ring, its dais and seal, the two obelisks and their crystals at the old portal
        /// spot 4.5 m from the start. The real Gate opens elsewhere, so all of it goes: the export joins every prop into one
        /// mesh per group, so cut every non-floor/wall/ceiling triangle within 3.6 m of that spot, and drop its colliders.
        /// With the cavern, the far wall also gets a doorway (DoorWidth × DoorHeight) and the throne and its dais in front of
        /// it go too (the Cavern adds jambs, a lintel, a floor patch and the remaining wall colliders).
        /// </summary>
        private void CutModel(GameObject inst)
        {
            var spot = new Vector2(Layout.Portal.x, Layout.Portal.z);
            const float radius = 3.6f, top = 5.5f;
            float wallZ = Layout.BoundsMax.z, halfDoor = CavernPlan.DoorWidth * 0.5f;
            foreach (var t in inst.GetComponentsInChildren<Transform>(true))
                if (t.name.StartsWith("COL_Obelisk_") || t.name.StartsWith("COL_PortalRing_") ||
                    (_openFarWall && (t.name == "COL_Wall_Far" || t.name.StartsWith("COL_Throne"))))
                    t.gameObject.SetActive(false);

            bool InZone(Vector3 p, string n)
            {
                if (n.Contains("Ceiling")) return false;
                bool shell = n.Contains("Floor") || n.Contains("Wall");
                if (!shell && p.y < top && (new Vector2(p.x, p.z) - spot).sqrMagnitude < radius * radius) return true;
                if (!_openFarWall) return false;
                if (n.Contains("Wall")) return Mathf.Abs(p.x) < halfDoor && p.y < CavernPlan.DoorHeight && p.z > wallZ - 1.5f && p.z < wallZ + 2.5f;
                return Mathf.Abs(p.x) < 4.25f && p.z > 27.2f && p.y < 7f; // throne + dais (floor included: the Cavern lays a patch)
            }

            foreach (var mf in inst.GetComponentsInChildren<MeshFilter>(true))
            {
                string n = mf.name;
                if (n.StartsWith("COL_")) continue;
                var src = mf.sharedMesh;
                if (!src || !src.isReadable) continue;
                var verts = src.vertices;
                var inZone = new bool[verts.Length];
                bool any = false;
                for (int v = 0; v < verts.Length; v++)
                {
                    inZone[v] = InZone(transform.InverseTransformPoint(mf.transform.TransformPoint(verts[v])), n);
                    any |= inZone[v];
                }
                if (!any) continue;
                var mesh = Instantiate(src);
                for (int sub = 0; sub < mesh.subMeshCount; sub++)
                {
                    var tris = mesh.GetTriangles(sub);
                    var keep = new List<int>(tris.Length);
                    for (int k = 0; k < tris.Length; k += 3)
                        if (!(inZone[tris[k]] && inZone[tris[k + 1]] && inZone[tris[k + 2]]))
                            keep.AddRange(new[] { tris[k], tris[k + 1], tris[k + 2] });
                    mesh.SetTriangles(keep, sub);
                }
                mf.sharedMesh = mesh;
                _cutMeshes.Add(mesh);
            }
        }

        /// <summary>The big dungeon: the cavern's lairs and bounds join the layout, the Gate moves to its far end.</summary>
        private void BuildCavern(Material floor, Material rock, MaterialLibrary mats)
        {
            var plan = CavernPlan.Generate(Layout.BoundsMax.z);
            Layout.AddCavern(plan);
            Layout.FogDensity = CavernFog;
            Layout.Ambient = (Layout.Ambient ?? new Color(0.12f, 0.13f, 0.17f)) * 1.6f; // no lights out there: rock shapes read by ambient
            _crystal = new Material(mats.monsterGlow);
            var glow = new Color(0.35f, 0.75f, 1f) * 2.4f;
            MaterialLibrary.SetColor(_crystal, glow);
            MaterialLibrary.SetEmission(_crystal, glow);
            if (!_stone) _stone = MaterialLibrary.CreateLit("MX_CavernStone", new Color(0.1f, 0.1f, 0.12f), 0f, 0.35f, Color.black);
            Cavern = Cavern.Build(transform, plan, floor ? floor : _stone, rock ? rock : _stone, _crystal);
        }

        /// <summary>COL_* meshes become MeshColliders with their renderers removed (also done by the importer).</summary>
        public static void SetupColliders(GameObject root)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
            {
                if (!t.name.StartsWith("COL_", System.StringComparison.OrdinalIgnoreCase)) continue;
                var mf = t.GetComponent<MeshFilter>();
                if (mf && mf.sharedMesh && !t.GetComponent<Collider>()) t.gameObject.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh;
                var r = t.GetComponent<Renderer>();
                if (r) r.enabled = false;
            }
        }

        private void OnEnable()
        {
            if (Layout != null) ApplyAtmosphere(); // back from an arena, which applied its own fog
        }

        private void ApplyAtmosphere()
        {
            var fog = Layout.FogColor ?? new Color(0.015f, 0.02f, 0.035f);
            var ambient = Layout.Ambient ?? new Color(0.12f, 0.13f, 0.17f);
            if (_tint.HasValue)
            {
                fog = Color.Lerp(fog, Normalised(_tint.Value) * 0.06f, 0.7f);
                ambient = Color.Lerp(ambient, Normalised(_tint.Value) * 0.12f, 0.5f);
            }
            DungeonAtmosphere.Apply(fog, 8f, 34f, ambient, Layout.FogDensity);
        }

        /// <summary>Boss realm look: every glowing crack and every light takes the Gate's colour (instanced materials).</summary>
        private void Retint(Color tint)
        {
            var c = Normalised(tint);
            foreach (var r in GetComponentsInChildren<Renderer>(true))
            foreach (var m in r.materials)
            {
                _tinted.Add(m);
                if (!m.HasProperty("_EmissionColor")) continue;
                var e = m.GetColor("_EmissionColor");
                if (e.maxColorComponent > 0.001f) m.SetColor("_EmissionColor", c * e.maxColorComponent);
            }
            foreach (var l in GetComponentsInChildren<Light>(true)) l.color = Color.Lerp(l.color, c, 0.75f);
        }

        private static Color Normalised(Color c)
        {
            float m = Mathf.Max(0.01f, c.maxColorComponent);
            return new Color(c.r / m, c.g / m, c.b / m);
        }

        /// <summary>
        /// Moves a body standing on the floor from <paramref name="from"/> toward <paramref name="to"/> (flat), sliding
        /// along the hall's colliders, and keeps it inside the layout bounds. Returns the reachable floor position.
        /// </summary>
        public Vector3 Slide(Vector3 from, Vector3 to, float radius)
        {
            float y = FloorY;
            var pos = new Vector3(from.x, y, from.z);
            var delta = new Vector3(to.x - from.x, 0f, to.z - from.z);
            for (int iter = 0; iter < 3 && delta.sqrMagnitude > 1e-8f; iter++)
            {
                float dist = delta.magnitude;
                var dir = delta / dist;
                var p1 = pos + Vector3.up * (StandHeight + radius);
                var p2 = pos + Vector3.up * Mathf.Max(StandHeight + radius + 0.1f, 1.7f);
                int n = Physics.CapsuleCastNonAlloc(p1, p2, radius, dir, Hits, dist + Skin, ~0, QueryTriggerInteraction.Ignore);
                float best = float.MaxValue;
                var normal = Vector3.zero;
                for (int i = 0; i < n; i++)
                {
                    var h = Hits[i];
                    // distance 0 = already overlapping at the start: ignore so a body can always walk out
                    if (h.distance <= 0f || !h.collider || !h.collider.transform.IsChildOf(transform)) continue;
                    if (h.distance < best)
                    {
                        best = h.distance;
                        normal = h.normal;
                    }
                }
                if (best == float.MaxValue)
                {
                    pos += delta;
                    break;
                }
                float travel = Mathf.Max(0f, best - Skin);
                pos += dir * travel;
                normal.y = 0f;
                if (normal.sqrMagnitude < 1e-6f) break;
                normal.Normalize();
                var rest = delta - dir * travel;
                delta = rest - Vector3.Dot(rest, normal) * normal;
            }
            var local = Layout.Clamp(transform.InverseTransformPoint(pos), radius);
            pos = transform.TransformPoint(local);
            pos.y = y;
            return pos;
        }

        // ---------------- look ----------------

        private void AddLights()
        {
            const int maxLights = 16; // mobile forward rendering budget
            if (Layout.Lights.Count > 0)
            {
                for (int i = 0; i < Layout.Lights.Count && i < maxLights; i++)
                {
                    var l = Layout.Lights[i];
                    if ((l.Position - Layout.Portal).sqrMagnitude < 4f) continue; // the old portal dais glow (ring is hidden)
                    AddLight(l.Position, l.Color, Mathf.Clamp(l.Intensity, 0.3f, 3f), l.Range);
                }
                return;
            }
            var cold = new Color(0.45f, 0.65f, 1f);
            foreach (var lair in Layout.Lairs) AddLight(lair + Vector3.up * 3.2f, cold, 1.6f, 9f);
            AddLight(Layout.PlayerStart + new Vector3(0f, 3f, 1.5f), new Color(1f, 0.6f, 0.35f), 1.1f, 7f);
            var mid = (Layout.BoundsMin + Layout.BoundsMax) * 0.5f;
            AddLight(new Vector3(mid.x, 4.5f, mid.z), new Color(0.6f, 0.55f, 0.8f), 1.0f, 16f);
        }

        private void AddLight(Vector3 local, Color c, float intensity, float range)
        {
            var go = new GameObject("HallLight");
            go.transform.SetParent(transform, false);
            go.transform.localPosition = local;
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = c;
            l.intensity = intensity;
            l.range = range;
            l.shadows = LightShadows.None;
        }

        /// <summary>
        /// Fallback hall built from the arena kit: stone floor slab, four walls and a ceiling (all solid), two rows of
        /// pillars, glowing veins, rune circles at each lair, a rune path to the far-end Gate and rubble. Matches the default HallLayout.
        /// </summary>
        private void BuildProcedural(MaterialLibrary mats)
        {
            _stone = MaterialLibrary.CreateLit("MX_HallStone", new Color(0.1f, 0.1f, 0.12f), 0f, 0.35f, Color.black);
            _glow = new Material(mats.monsterGlow);
            var glowColor = new Color(0.35f, 0.6f, 1f) * 2.2f;
            MaterialLibrary.SetColor(_glow, glowColor);
            MaterialLibrary.SetEmission(_glow, glowColor);

            var t = transform;
            var min = Layout.BoundsMin;
            var max = Layout.BoundsMax;
            var size = max - min;
            var c = (min + max) * 0.5f;
            float h = Mathf.Max(4f, size.y);
            const float wall = 0.6f;

            DungeonShell.Block(t, _stone, new Vector3(c.x, -0.05f, c.z), new Vector3(size.x + 1f, 0.1f, size.z + 1f));
            DungeonShell.Block(t, _stone, new Vector3(c.x, h + 0.05f, c.z), new Vector3(size.x + 1f, 0.1f, size.z + 1f));
            DungeonShell.Block(t, _stone, new Vector3(min.x - wall * 0.5f, h * 0.5f, c.z), new Vector3(wall, h, size.z + 2f * wall), solid: true);
            DungeonShell.Block(t, _stone, new Vector3(max.x + wall * 0.5f, h * 0.5f, c.z), new Vector3(wall, h, size.z + 2f * wall), solid: true);
            DungeonShell.Block(t, _stone, new Vector3(c.x, h * 0.5f, min.z - wall * 0.5f), new Vector3(size.x, h, wall), solid: true);
            if (_openFarWall) // a doorway onto the cavern; the Cavern's own colliders close the wall either side of it
                foreach (var side in new[] { -1f, 1f })
                {
                    float w = (size.x - CavernPlan.DoorWidth) * 0.5f;
                    DungeonShell.Block(t, _stone, new Vector3(c.x + side * (CavernPlan.DoorWidth * 0.5f + w * 0.5f), h * 0.5f, max.z + wall * 0.5f), new Vector3(w, h, wall));
                }
            else DungeonShell.Block(t, _stone, new Vector3(c.x, h * 0.5f, max.z + wall * 0.5f), new Vector3(size.x, h, wall), solid: true);

            var rng = new System.Random(77);
            float R(float a, float b) => a + (float)rng.NextDouble() * (b - a);

            // Pillar rows, kept away from the lairs, the portal and the start.
            for (float z = min.z + 8f; z < max.z - 2f; z += 6f)
            foreach (var x in new[] { c.x - size.x * 0.22f, c.x + size.x * 0.22f })
            {
                var p = new Vector3(x, h * 0.5f, z);
                if (TooClose(p, 2.5f)) continue;
                var pillar = DungeonShell.Block(t, _stone, p, new Vector3(0.9f, h, 0.9f), solid: true);
                pillar.localRotation = Quaternion.Euler(0f, 45f, 0f);
                var face = Quaternion.Euler(0f, 45f, 0f) * new Vector3(0f, 0f, -0.46f); // the face toward the start
                var vein = DungeonShell.Block(t, _glow, p + face + new Vector3(0f, R(-0.8f, 0.8f), 0f), new Vector3(0.06f, R(0.8f, 1.8f), 0.03f));
                vein.localRotation = Quaternion.Euler(0f, 45f, R(-20f, 20f));
            }

            // Wall veins and rubble along the long walls.
            for (float z = min.z + 1.5f; z < max.z - 1f; z += 2.3f)
            foreach (var side in new[] { -1f, 1f })
            {
                float x = side < 0f ? min.x + 0.01f : max.x - 0.01f;
                if (rng.NextDouble() < 0.6)
                {
                    var v = DungeonShell.Block(t, _glow, new Vector3(x, R(0.6f, h - 1f), z), new Vector3(0.03f, R(0.6f, 1.6f), R(0.04f, 0.08f)));
                    v.localRotation = Quaternion.Euler(R(-30f, 30f), 0f, 0f);
                }
                var rubble = DungeonShell.Block(t, _stone, new Vector3(x - side * R(0.3f, 0.8f), 0.12f, z + R(-0.8f, 0.8f)), Vector3.one * R(0.15f, 0.45f));
                rubble.localRotation = Quaternion.Euler(R(0, 90), R(0, 90), R(0, 90));
            }

            // Rune circles mark the lairs; a faint path of runes leads from the start toward the Gate.
            int seed = 1;
            foreach (var lair in Layout.Lairs)
            {
                DungeonShell.Rune(t, _glow, 2.6f, 2.68f, seed++, lair);
                DungeonShell.Rune(t, _glow, 1.2f, 1.24f, seed++, lair);
            }
            var gate = Layout.FarEnd;
            for (float k = 1.2f; k < gate.z - 1.2f; k += 1.1f)
                DungeonShell.Rune(t, _glow, 0.12f, 0.16f, seed++, Vector3.Lerp(Layout.PlayerStart, gate, k / Mathf.Max(0.1f, gate.z)));

            // Stalactites.
            for (int i = 0; i < 40; i++)
            {
                var s = DungeonShell.Block(t, _stone, new Vector3(R(min.x + 1f, max.x - 1f), h - 0.3f, R(min.z + 1f, max.z - 1f)),
                    new Vector3(0.2f, R(0.4f, 1.1f), 0.2f));
                s.localRotation = Quaternion.Euler(R(-8, 8), R(0, 90), R(-8, 8));
            }
        }

        private bool TooClose(Vector3 p, float r)
        {
            var flat = new Vector3(p.x, 0f, p.z);
            if ((flat - Layout.FarEnd).sqrMagnitude < r * r || (flat - Layout.PlayerStart).sqrMagnitude < r * r) return true;
            foreach (var l in Layout.Lairs)
                if ((flat - new Vector3(l.x, 0f, l.z)).sqrMagnitude < r * r) return true;
            return false;
        }

        private void OnDestroy()
        {
            foreach (var m in _tinted)
                if (m) Destroy(m);
            if (_stone) Destroy(_stone);
            if (_glow) Destroy(_glow);
            if (_crystal) Destroy(_crystal);
            foreach (var m in _cutMeshes)
                if (m) Destroy(m);
            DungeonAtmosphere.Pop();
        }
    }
}
