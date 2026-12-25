using MonarkX.UI;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The dungeon the player wakes up in, built AROUND the real room: obsidian pillars and walls in a ring
    /// beyond the 2×2 m play space, a low ceiling, glowing crystal veins and fog. There is no floor mesh,
    /// so the real floor and anything close to the player stay visible (safety), only dimmed.
    /// </summary>
    public class DungeonShell : MonoBehaviour
    {
        public const float Radius = 3.4f;
        public const float Height = 3.2f;
        private bool _prevFog;
        private Color _prevFogColor;
        private FogMode _prevFogMode;
        private float _prevStart, _prevEnd;

        public static DungeonShell Create(Vector3 floorCenter, Material stone, Material glow, Color rankColor)
        {
            var root = new GameObject("DungeonShell");
            root.transform.position = floorCenter;
            var shell = root.AddComponent<DungeonShell>();
            var rng = new System.Random(1234);
            float R(float a, float b) => a + (float)rng.NextDouble() * (b - a);

            const int segments = 16;
            for (int i = 0; i < segments; i++)
            {
                float ang = i * Mathf.PI * 2f / segments;
                var dir = new Vector3(Mathf.Sin(ang), 0f, Mathf.Cos(ang));
                // pillar
                var p = Block(root.transform, stone, dir * Radius + Vector3.up * Height * 0.5f,
                    new Vector3(R(0.5f, 0.8f), Height + R(0f, 0.6f), R(0.5f, 0.8f)));
                p.rotation = Quaternion.LookRotation(-dir) * Quaternion.Euler(R(-4f, 4f), R(0f, 40f), R(-4f, 4f));
                // wall slab between pillars, slightly further out
                float mid = ang + Mathf.PI / segments;
                var mdir = new Vector3(Mathf.Sin(mid), 0f, Mathf.Cos(mid));
                var w = Block(root.transform, stone, mdir * (Radius + 0.35f) + Vector3.up * Height * 0.5f,
                    new Vector3(2f * Mathf.PI * (Radius + 0.35f) / segments + 0.2f, Height, 0.25f));
                w.rotation = Quaternion.LookRotation(-mdir);
                // glowing crystal vein on every other slab
                if (i % 2 == 0)
                {
                    var v = Block(root.transform, glow, mdir * (Radius + 0.2f) + Vector3.up * R(0.6f, 2.4f),
                        new Vector3(R(0.04f, 0.08f), R(0.6f, 1.4f), 0.05f));
                    v.rotation = Quaternion.LookRotation(-mdir) * Quaternion.Euler(0, 0, R(-35f, 35f));
                }
                // fallen rubble at the wall base (outside the play space)
                var r = Block(root.transform, stone, dir * (Radius - 0.5f) + Vector3.up * 0.12f,
                    Vector3.one * R(0.15f, 0.35f));
                r.rotation = Quaternion.Euler(R(0, 90), R(0, 90), R(0, 90));
            }
            // ceiling: a low flat disc with hanging stalactite shards
            var ceil = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            Object.Destroy(ceil.GetComponent<Collider>());
            ceil.transform.SetParent(root.transform, false);
            ceil.transform.localPosition = Vector3.up * (Height + 0.1f);
            ceil.transform.localScale = new Vector3(Radius * 2.4f, 0.1f, Radius * 2.4f);
            ceil.GetComponent<Renderer>().sharedMaterial = stone;
            for (int i = 0; i < 10; i++)
            {
                var pos = new Vector3(R(-2.5f, 2.5f), Height - 0.25f, R(-2.5f, 2.5f));
                var s = Block(root.transform, stone, pos, new Vector3(0.12f, R(0.4f, 0.8f), 0.12f));
                s.rotation = Quaternion.Euler(R(-10, 10), R(0, 90), R(-10, 10));
            }

            // gloom: dims the real floor/room so it reads as "inside", but keeps it visible for safety
            var gloomCanvas = UIFactory.CreateCanvas("DungeonGloom", 5, root.transform);
            var gloom = UIFactory.CreateImage(gloomCanvas.transform, "Gloom", new Color(0.02f, 0.01f, 0.02f, 0.3f));
            UIFactory.Stretch(gloom.rectTransform);

            // fog hides the seams and makes walls fade into darkness (does not affect the camera feed)
            shell._prevFog = RenderSettings.fog;
            shell._prevFogColor = RenderSettings.fogColor;
            shell._prevFogMode = RenderSettings.fogMode;
            shell._prevStart = RenderSettings.fogStartDistance;
            shell._prevEnd = RenderSettings.fogEndDistance;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = Color.Lerp(Color.black, rankColor, 0.15f);
            RenderSettings.fogStartDistance = 1.5f;
            RenderSettings.fogEndDistance = 7f;
            return shell;
        }

        private static Transform Block(Transform parent, Material mat, Vector3 localPos, Vector3 scale)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Object.Destroy(go.GetComponent<Collider>()); // never blocks punches or raycasts
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localScale = scale;
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go.transform;
        }

        private void OnDestroy()
        {
            RenderSettings.fog = _prevFog;
            RenderSettings.fogColor = _prevFogColor;
            RenderSettings.fogMode = _prevFogMode;
            RenderSettings.fogStartDistance = _prevStart;
            RenderSettings.fogEndDistance = _prevEnd;
        }
    }
}
