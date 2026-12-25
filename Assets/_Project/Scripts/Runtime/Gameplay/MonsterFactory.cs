using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Builds placeholder "obsidian crystal" monsters from primitives: dark glossy body,
    /// emissive shard spikes and eyes tinted with the Gate rank colour. Replaced by Blender models later.
    /// </summary>
    public static class MonsterFactory
    {
        public static MonsterController Spawn(MonsterDefinition def, GateRankDefinition rank, MaterialLibrary mats,
            Vector3 position, Quaternion rotation, PlayerCombat player, Camera cam, float floorY)
        {
            var root = new GameObject("Monster_" + def.displayName);
            root.transform.SetPositionAndRotation(position, rotation);

            var model = new GameObject("Model").transform;
            model.SetParent(root.transform, false);
            model.localScale = Vector3.one * def.scale;

            var glow = new Material(mats.monsterGlow);
            MaterialLibrary.SetColor(glow, rank.portalColor);
            MaterialLibrary.SetEmission(glow, rank.portalColor);
            var body = mats.monsterBody;

            switch (def.shape)
            {
                case MonsterShape.Beetle: BuildBeetle(model, body, glow); break;
                case MonsterShape.Lizard: BuildLizard(model, body, glow); break;
                default: BuildHound(model, body, glow); break;
            }

            var col = root.AddComponent<CapsuleCollider>();
            col.center = new Vector3(0f, 0.4f * def.scale, 0f);
            col.height = 0.8f * def.scale;
            col.radius = 0.35f * def.scale;
            col.direction = 1;

            // HP bar (two unlit quads, billboarded by the controller)
            var bar = new GameObject("HPBar").transform;
            bar.SetParent(root.transform, false);
            bar.localPosition = new Vector3(0f, 1.0f * def.scale, 0f);
            var bg = Part(PrimitiveType.Quad, bar, Vector3.zero, Vector3.zero, new Vector3(0.5f, 0.06f, 1f), mats.unlitBar);
            var bgMat = new Material(mats.unlitBar);
            MaterialLibrary.SetColor(bgMat, new Color(0f, 0f, 0f, 1f));
            bg.GetComponent<Renderer>().sharedMaterial = bgMat;
            var fill = Part(PrimitiveType.Quad, bar, new Vector3(0f, 0f, -0.002f), Vector3.zero, new Vector3(0.48f, 0.045f, 1f), mats.unlitBar);
            var fillMat = new Material(mats.unlitBar);
            MaterialLibrary.SetColor(fillMat, new Color(0.9f, 0.2f, 0.25f, 1f));
            fill.GetComponent<Renderer>().sharedMaterial = fillMat;

            var controller = root.AddComponent<MonsterController>();
            controller.Init(def, rank, player, cam, floorY, model, glow, bar, fill.transform);
            return controller;
        }

        private static void BuildHound(Transform m, Material body, Material glow)
        {
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.42f, 0f), new Vector3(0f, 0f, 45f), new Vector3(0.3f, 0.3f, 0.7f), body);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.6f, 0.42f), new Vector3(10f, 0f, 45f), new Vector3(0.24f, 0.24f, 0.36f), body);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.5f, 0.6f), new Vector3(-15f, 0f, 0f), new Vector3(0.14f, 0.06f, 0.22f), body); // jaw
            foreach (var x in new[] { -0.14f, 0.14f })
            foreach (var z in new[] { -0.25f, 0.25f })
                Part(PrimitiveType.Cube, m, new Vector3(x, 0.17f, z), new Vector3(0f, 0f, x > 0 ? -8f : 8f), new Vector3(0.07f, 0.34f, 0.07f), body);
            Spikes(m, glow, 5, 0.6f, -0.3f, 0.3f, 0.28f);
            Eyes(m, glow, 0.66f, 0.58f, 0.07f);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.8f, 0.36f), new Vector3(-35f, 0f, 0f), new Vector3(0.04f, 0.2f, 0.04f), glow); // horn
        }

        private static void BuildBeetle(Transform m, Material body, Material glow)
        {
            Part(PrimitiveType.Sphere, m, new Vector3(0f, 0.3f, 0f), Vector3.zero, new Vector3(0.55f, 0.32f, 0.7f), body);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.32f, 0.38f), new Vector3(0f, 0f, 45f), new Vector3(0.18f, 0.18f, 0.2f), body);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.5f, 0.55f), new Vector3(-50f, 0f, 0f), new Vector3(0.06f, 0.06f, 0.45f), glow); // glass horn
            for (int i = 0; i < 3; i++)
            foreach (var side in new[] { -1f, 1f })
                Part(PrimitiveType.Cube, m, new Vector3(0.3f * side, 0.12f, -0.2f + i * 0.2f), new Vector3(0f, 0f, 40f * side), new Vector3(0.04f, 0.26f, 0.04f), body);
            Spikes(m, glow, 3, 0.45f, -0.2f, 0.15f, 0.2f);
            Eyes(m, glow, 0.38f, 0.48f, 0.06f);
        }

        private static void BuildLizard(Transform m, Material body, Material glow)
        {
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.32f, 0f), new Vector3(0f, 0f, 45f), new Vector3(0.36f, 0.36f, 0.8f), body);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.42f, 0.55f), new Vector3(0f, 0f, 45f), new Vector3(0.3f, 0.3f, 0.42f), body);
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.26f, 0.62f), new Vector3(-8f, 0f, 0f), new Vector3(0.3f, 0.08f, 0.36f), body); // heavy jaw
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.25f, -0.6f), new Vector3(-12f, 0f, 45f), new Vector3(0.12f, 0.12f, 0.5f), body); // tail
            foreach (var x in new[] { -0.22f, 0.22f })
            foreach (var z in new[] { -0.25f, 0.3f })
                Part(PrimitiveType.Cube, m, new Vector3(x, 0.12f, z), Vector3.zero, new Vector3(0.1f, 0.24f, 0.1f), body);
            Spikes(m, glow, 6, 0.55f, -0.45f, 0.45f, 0.24f);
            Eyes(m, glow, 0.5f, 0.6f, 0.11f);
            // glowing jaw crack
            Part(PrimitiveType.Cube, m, new Vector3(0f, 0.31f, 0.7f), Vector3.zero, new Vector3(0.26f, 0.015f, 0.2f), glow);
        }

        private static void Spikes(Transform m, Material glow, int count, float y, float zFrom, float zTo, float height)
        {
            for (int i = 0; i < count; i++)
            {
                float t = count == 1 ? 0.5f : i / (float)(count - 1);
                float z = Mathf.Lerp(zFrom, zTo, t);
                float h = height * (0.7f + 0.3f * Mathf.Sin(t * Mathf.PI));
                Part(PrimitiveType.Cube, m, new Vector3(0f, y + h * 0.35f, z), new Vector3(-30f, 0f, 45f),
                    new Vector3(0.05f, h, 0.05f), glow);
            }
        }

        private static void Eyes(Transform m, Material glow, float y, float z, float halfSpacing)
        {
            foreach (var x in new[] { -halfSpacing, halfSpacing })
                Part(PrimitiveType.Sphere, m, new Vector3(x, y, z), Vector3.zero, new Vector3(0.05f, 0.035f, 0.05f), glow);
        }

        private static GameObject Part(PrimitiveType type, Transform parent, Vector3 pos, Vector3 euler, Vector3 scale, Material mat)
        {
            var go = GameObject.CreatePrimitive(type);
            var c = go.GetComponent<Collider>();
            if (c) Object.Destroy(c);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localRotation = Quaternion.Euler(euler);
            go.transform.localScale = scale;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go;
        }
    }
}
