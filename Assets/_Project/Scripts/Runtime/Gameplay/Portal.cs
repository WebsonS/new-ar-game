using System.Collections;
using MonarkX.Audio;
using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>Placeholder Gate: jagged emissive ring + dark core + orbiting shards + point light. "Tears" open.</summary>
    public class Portal : MonoBehaviour
    {
        private Transform _visual;
        private Transform _core;
        private Transform _shardOrbit;
        private Material _rim;
        private Material _coreMat;
        private Light _light;
        private Color _color;
        private float _radius;

        /// <summary>Where monsters emerge (slightly in front of the portal, on the floor).</summary>
        public Vector3 SpawnPoint => transform.position + transform.forward * 0.25f;

        public static Portal Create(Pose pose, Color hdrColor, MaterialLibrary mats, float height)
        {
            var root = new GameObject("Gate");
            root.transform.SetPositionAndRotation(pose.position, pose.rotation);
            var portal = root.AddComponent<Portal>();
            portal._color = hdrColor;
            portal._radius = height * 0.5f;

            portal._visual = new GameObject("Visual").transform;
            portal._visual.SetParent(root.transform, false);
            portal._visual.localPosition = new Vector3(0f, portal._radius, 0f);
            portal._visual.localScale = new Vector3(0.03f, 0.001f, 1f);

            portal._rim = new Material(mats.portalRim);
            MaterialLibrary.SetColor(portal._rim, hdrColor);
            MaterialLibrary.SetEmission(portal._rim, hdrColor * 1.5f);
            AddMesh(portal._visual, "Rim", ProceduralMeshes.Ring(portal._radius * 0.9f, portal._radius, 64, 0.12f), portal._rim);

            portal._coreMat = new Material(mats.portalCore);
            MaterialLibrary.SetEmission(portal._coreMat, hdrColor * 0.12f);
            portal._core = AddMesh(portal._visual, "Core", ProceduralMeshes.Disc(portal._radius * 0.92f, 48), portal._coreMat).transform;
            portal._core.localPosition = new Vector3(0f, 0f, -0.01f);

            var inner = new Material(mats.portalRim);
            MaterialLibrary.SetColor(inner, hdrColor);
            MaterialLibrary.SetEmission(inner, hdrColor * 0.6f);
            var swirl = AddMesh(portal._core, "Swirl", ProceduralMeshes.Ring(portal._radius * 0.35f, portal._radius * 0.42f, 32, 0.15f, 3), inner);
            swirl.transform.localPosition = new Vector3(0f, 0f, -0.01f);

            portal._shardOrbit = new GameObject("Shards").transform;
            portal._shardOrbit.SetParent(portal._visual, false);
            for (int i = 0; i < 10; i++)
            {
                var shard = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Object.Destroy(shard.GetComponent<Collider>());
                shard.name = "Shard" + i;
                shard.transform.SetParent(portal._shardOrbit, false);
                float a = i / 10f * Mathf.PI * 2f;
                float r = portal._radius * (1.08f + 0.08f * Mathf.Sin(i * 1.7f));
                shard.transform.localPosition = new Vector3(Mathf.Cos(a) * r, Mathf.Sin(a) * r, 0f);
                shard.transform.localRotation = Quaternion.Euler(45f, 30f * i, 45f);
                shard.transform.localScale = new Vector3(0.05f, 0.16f, 0.05f);
                shard.GetComponent<Renderer>().sharedMaterial = portal._rim;
            }

            var lightGo = new GameObject("GateLight");
            lightGo.transform.SetParent(root.transform, false);
            lightGo.transform.localPosition = new Vector3(0f, portal._radius, 0.5f);
            portal._light = lightGo.AddComponent<Light>();
            portal._light.type = LightType.Point;
            portal._light.color = new Color(Mathf.Clamp01(hdrColor.r / Mathf.Max(0.01f, hdrColor.maxColorComponent)),
                Mathf.Clamp01(hdrColor.g / Mathf.Max(0.01f, hdrColor.maxColorComponent)),
                Mathf.Clamp01(hdrColor.b / Mathf.Max(0.01f, hdrColor.maxColorComponent)));
            portal._light.range = 3.5f;
            portal._light.intensity = 0f;
            portal._light.shadows = LightShadows.None;
            return portal;
        }

        private static MeshRenderer AddMesh(Transform parent, string name, Mesh mesh, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return mr;
        }

        /// <summary>Crack appears (vertical line), then tears wide with an overshoot.</summary>
        public IEnumerator Open(AudioHub audio)
        {
            if (audio) audio.Play(Sfx.PortalTear);
            float t = 0f;
            const float crack = 0.7f;
            while (t < crack)
            {
                t += Time.deltaTime;
                float k = Mathf.SmoothStep(0f, 1f, t / crack);
                _visual.localScale = new Vector3(0.03f, k, 1f);
                _light.intensity = k * 1.0f;
                yield return null;
            }
            yield return new WaitForSeconds(0.25f);
            t = 0f;
            const float tear = 1.0f;
            while (t < tear)
            {
                t += Time.deltaTime;
                float k = EaseOutBack(Mathf.Clamp01(t / tear));
                _visual.localScale = new Vector3(Mathf.LerpUnclamped(0.03f, 1f, k), 1f, 1f);
                _light.intensity = 1f + k * 1.5f;
                yield return null;
            }
            _visual.localScale = Vector3.one;
        }

        public IEnumerator Close()
        {
            float t = 0f;
            const float d = 0.8f;
            var start = _visual.localScale;
            while (t < d)
            {
                t += Time.deltaTime;
                float k = Mathf.SmoothStep(0f, 1f, t / d);
                _visual.localScale = Vector3.Lerp(start, new Vector3(0.02f, 0f, 1f), k);
                _light.intensity = Mathf.Lerp(2.5f, 0f, k);
                yield return null;
            }
            Destroy(gameObject);
        }

        private void Update()
        {
            if (_core) _core.Rotate(0f, 0f, 40f * Time.deltaTime, Space.Self);
            if (_shardOrbit) _shardOrbit.Rotate(0f, 0f, -12f * Time.deltaTime, Space.Self);
            if (_rim)
            {
                float pulse = 1.2f + 0.3f * Mathf.Sin(Time.time * 2.2f); // < 3 Hz, no strobing
                MaterialLibrary.SetEmission(_rim, _color * pulse);
            }
        }

        private static float EaseOutBack(float x)
        {
            const float c1 = 1.70158f;
            const float c3 = c1 + 1f;
            return 1f + c3 * Mathf.Pow(x - 1f, 3f) + c1 * Mathf.Pow(x - 1f, 2f);
        }

        private void OnDestroy()
        {
            if (_rim) Destroy(_rim);
            if (_coreMat) Destroy(_coreMat);
        }
    }
}
