using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>Primitive builders for the procedural dungeon hall (used when the hall model is not imported).</summary>
    public static class DungeonShell
    {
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
