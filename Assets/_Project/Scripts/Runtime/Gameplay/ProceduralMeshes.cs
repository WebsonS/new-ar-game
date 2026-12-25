using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>Double-sided ring and disc meshes in the local XY plane (facing ±Z).</summary>
    public static class ProceduralMeshes
    {
        public static Mesh Ring(float innerRadius, float outerRadius, int segments, float jagged = 0f, int seed = 7)
        {
            var rng = new System.Random(seed);
            int vCount = (segments + 1) * 2;
            var verts = new Vector3[vCount * 2];
            var normals = new Vector3[vCount * 2];
            var uvs = new Vector2[vCount * 2];
            for (int i = 0; i <= segments; i++)
            {
                float a = i / (float)segments * Mathf.PI * 2f;
                var dir = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0f);
                float j = i == segments ? 0f : (float)rng.NextDouble() * jagged;
                verts[i * 2] = dir * innerRadius;
                verts[i * 2 + 1] = dir * (outerRadius + j);
                uvs[i * 2] = new Vector2(i / (float)segments, 0f);
                uvs[i * 2 + 1] = new Vector2(i / (float)segments, 1f);
            }
            return DoubleSided(verts, normals, uvs, vCount, segments);
        }

        public static Mesh Disc(float radius, int segments)
        {
            int vCount = (segments + 1) * 2;
            var verts = new Vector3[vCount * 2];
            var normals = new Vector3[vCount * 2];
            var uvs = new Vector2[vCount * 2];
            for (int i = 0; i <= segments; i++)
            {
                float a = i / (float)segments * Mathf.PI * 2f;
                var dir = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0f);
                verts[i * 2] = Vector3.zero;
                verts[i * 2 + 1] = dir * radius;
                uvs[i * 2] = new Vector2(0.5f, 0.5f);
                uvs[i * 2 + 1] = new Vector2(0.5f + dir.x * 0.5f, 0.5f + dir.y * 0.5f);
            }
            return DoubleSided(verts, normals, uvs, vCount, segments);
        }

        private static Mesh DoubleSided(Vector3[] verts, Vector3[] normals, Vector2[] uvs, int vCount, int segments)
        {
            for (int i = 0; i < vCount; i++)
            {
                verts[i + vCount] = verts[i];
                uvs[i + vCount] = uvs[i];
                normals[i] = Vector3.forward;   // first set is clockwise when seen from +Z
                normals[i + vCount] = Vector3.back;
            }
            var tris = new int[segments * 12];
            int t = 0;
            for (int i = 0; i < segments; i++)
            {
                int a = i * 2, b = i * 2 + 1, c = i * 2 + 2, d = i * 2 + 3;
                // side visible from +Z
                tris[t++] = a; tris[t++] = b; tris[t++] = c;
                tris[t++] = c; tris[t++] = b; tris[t++] = d;
                // side visible from -Z
                tris[t++] = a + vCount; tris[t++] = c + vCount; tris[t++] = b + vCount;
                tris[t++] = c + vCount; tris[t++] = d + vCount; tris[t++] = b + vCount;
            }
            var mesh = new Mesh { name = "ProcMesh" };
            mesh.vertices = verts;
            mesh.normals = normals;
            mesh.uv = uvs;
            mesh.triangles = tris;
            mesh.RecalculateBounds();
            return mesh;
        }
    }
}
